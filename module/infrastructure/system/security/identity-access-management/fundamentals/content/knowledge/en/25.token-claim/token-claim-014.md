# Never Trust Unverified Claims

A **claim** is a statement asserted by a party about a subject or token context—such as who the user is, which API the token is intended for, or what permission scope the caller holds. When a claim arrives in an application from a request, the application cannot treat that assertion as truth merely because it can read it.

A core IAM principle is: **only use claims for authentication and authorization after the token has been verified against the right trust source, token type, and usage context**. Even after that step, the application must still evaluate policy to decide whether the specific operation is allowed.

For example, a payments API receives a token with a `role` field holding `ADMIN`. The first question is not "what can ADMIN do?"—it is "who issued this information, has the token been modified, and is it actually intended for the payments API?" Skipping those questions can turn caller-supplied data into administrative privileges.

## 1. Reading Data Does Not Establish Trust

With a common JWS compact-signed JWT, tools can Base64url-decode the header and payload to display JSON. Doing so requires no knowledge of the signing key and does not prove the signature is valid.

Three actions serve different purposes:

| Action performed | What is obtained | Insufficient to conclude |
|---|---|---|
| Decode or parse token | Reads structure and data values | Data was issued by a trusted party |
| Verify token per contract | Confirms conditions to accept token in configured context | Caller may perform every operation |
| Evaluate access rights | Decides for a specific action and resource | Permission holds for other resources or other times |

A JWT decoding website can render a clean payload yet has no idea which issuers, audiences, or permissions an organization's API must accept. Never paste production tokens into public tools just to inspect claims; tokens can be credentials and contain personal data.

Signing also does not automatically encrypt the payload. For tokens that are signed without encryption, it is normal for any holder to read the claims. Protecting integrity and protecting data confidentiality are two separate requirements that must be designed separately.

## 2. Example of Forged Claims in a Payments API

Suppose the API receives a payload shaped like this:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "https://payments-api.example.com",
  "role": "ADMIN",
  "tenant_id": "tenant-7"
}
```

This is illustrative data, not a complete token. A caller can write JSON containing all those values themselves. Proper shape and a familiar issuer name do not prove the caller has any relationship with that issuer.

If the API merely decodes it, reads `role`, and unlocks refund features, it has bypassed the trust boundary. Someone without the issuing key can craft data resembling an administrator account; the API itself is what makes that forged data effective.

If the payload of a signed token is modified, the integrity verification mechanism must detect and reject it. However, the application must also check the right issuing source and token purpose: a token validly signed by a test environment must still not be accepted by default at a production API.

In this example, `role` and `tenant_id` are custom claims of the application contract. No universal JWT rule turns every field named `role` into an internal role or gives `ADMIN` across all issuers the same privileges.

## 3. Building the Verification Context Before Processing Requests

The API must know acceptance criteria from trusted configuration or managed sources. Never let the token itself dictate the full set of criteria it must pass.

For the payments API, a deployment contract might specify:

```text
Accepted issuer: organization's production identity provider
Expected audience: production payments API
Token type: access token per agreed profile
Algorithms and key types: set configured for that issuer
Key source: managed source bound to the issuer
Required claims: per profile and API policy
Permission rules: scope, tenant, and payment operation policies
```

This is an example of managed configuration, not a standard schema. It must be established before untrusted requests are evaluated.

JWT validation practice must bind algorithm, key, issuer, audience, and appropriate token type, while preventing tokens from one context from substituting into another. Foundational principles are presented in [RFC 8725, Section 3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

In multi-issuer systems, the verifier sometimes needs to inspect `iss` or `kid` upfront to select configuration. That pre-read data is strictly a lookup hint within the allowed configuration set. It must not yet be used to create a principal, choose an authorized tenant, or enable business features.

For instance, an `iss` value absent from the approved partner list must never become a URL the API fetches to register a new issuer. Likewise, `kid` is not a file path or query string under caller control.

## 4. A Processing Flow with Clear Boundaries

```mermaid
flowchart TD
    A[Receive token from request] --> B[Validate format and input bounds]
    B --> C[Select config from trusted source]
    C --> D[Verify cryptography and token conditions]
    D --> E{All required checks pass?}
    E -- No --> F[Reject; do not create principal]
    E -- Yes --> G[Build context from verified claims]
    G --> H[Evaluate permissions for action and resource]
    H --> I{Policy permits?}
    I -- No --> J[Deny operation]
    I -- Yes --> K[Execute operation]
```

The illustrative flow can be implemented by a library or middleware via a high-level call. You do not need to write each cryptographic check by hand. What must be guaranteed is that incomplete results never reach business logic.

One way to express this in pseudocode:

```text
handleRequest(request):
    rawToken = readBearerToken(request)
    verifiedToken = tokenVerifier.verify(rawToken, trustedApiPolicy)
    accessContext = accessMapper.fromVerifiedToken(verifiedToken)
    resource = loadRequestedResource(request)
    authorization.requireAllowed(accessContext, request.action, resource)
    return executeAction(resource)
```

If `verify` fails, the flow terminates via error handling. Never catch the exception and continue using `decode(rawToken)`. Also do not let the mapper accept arbitrary JSON in a variable named `verifiedToken` without ensuring it passed through the verifier.

Type design can separate `RawToken`, `UnverifiedClaims`, and `VerifiedAccessToken`. This is a software design safeguard against misusing data, not a cryptographic substitute for verifying tokens.

## 5. Conditions That Must Be Verified

The check set depends on token type and profile. Common condition groups include:

| Check group | Meaning for the payments API |
|---|---|
| Integrity and source authenticity | Signature or appropriate protection verified with trusted keys |
| Issuer | Token originates from an issuer accepted by the API |
| Audience | Token's intended recipient matches the handling API |
| Token type | Avoids mixing up ID tokens, access tokens, or single-purpose tokens |
| Time | Token is within its validity window under applicable conditions |
| Claim structure | Required fields are present with valid types and values |
| Identity mapping | Subject is resolved within the corresponding issuer context |
| Additional state | Revocation or other usage bindings checked if contract requires |

In JWTs, `exp`, `nbf`, and `iat` have distinct functions. `exp` bounds the acceptance deadline; `nbf` defines when usage may begin; `iat` records issuance time and does not replace expiration. These time claims use NumericDate in seconds, not typical millisecond timestamps. See [RFC 7519, Sections 2 and 4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

This does not mean every claim registered in RFC 7519 is mandatory in every JWT. The application profile defines which fields are required. For instance, an API using JWT access tokens per RFC 9068 must enforce that profile's requirements, including token type, issuer, audience, signature, and expiration checks. See [RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

In the payments API example, if the contract requires tenant and that claim is missing or wrong-typed, the application must treat it as non-conforming data. Never replace a missing tenant with a broad-privilege default tenant; never replace a missing role with an admin role just to keep features working.

Allowed clock skew must also be configured with bounded limits. Never widen acceptance windows until long-expired tokens remain usable merely to reduce error alerts.

## 6. Verification Keys Must Not Be Chosen by the Token Itself

Suppose a token declares a URL looking like a public key source. If the API downloads keys from any URL supplied in a token and verifies with that key, a sender can supply both content and key so verification passes. Such a match does not establish trust with the production issuer the API actually intends to trust.

Designs must tie issuers to approved key configurations. The `kid` header helps select a key within that context; it does not prove the key itself is trustworthy. Automatically following arbitrary `jku` or `x5u` URLs can also cause the server to fetch unintended addresses; this warning appears in [RFC 8725, Section 3.10](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.10).

In payments API operations, key rotation procedures should be tested beforehand. When encountering a new `kid`, the verifier can refresh the key set from the configured source under bounded rules. Never fall back to accepting unverified tokens just because a key was not found.

Algorithms must also match the key type and chosen policy. On a connection requiring signed access tokens, the API must never accept `alg: none` at the sender's request. Never treat an asymmetric public key as a shared secret for MAC just because the header requests it.

If using a shared secret for a permitted mechanism, manage that secret within proper boundaries. Never place it in public JavaScript code where every browser can inspect it; any party holding a shared secret can also forge valid MACs.

## 7. Verified Claims Still Require Proper Authority and Semantics

A valid signature indicates data was protected by the right key. It does not prove every attribute inside is valid authorization grounds for the API's business logic.

Suppose an organization lets users self-edit their profile, including a field named `job_title`. The authorization server includes that field in a validly signed token. If the API sees `job_title = Finance Director` and grants refund-approval permission, the API has mistaken a self-asserted attribute for an approved authorization decision.

This example highlights two distinct questions:

- Does the claim belong to a verified token?
- Is the authoritative source of that claim permitted to govern the permission in question?

For sensitive permissions, the contract must specify which claims originate from administrator-controlled data or authorization systems. The IAM team must know who may edit source data, the approval workflow, and its effect on issued tokens.

Even with a validly sourced role, the payments API must still evaluate tenant, data scope, transaction status, and monetary limits. A token with a finance-staff role in tenant 7 does not allow approving refunds in tenant 8.

A mapping contract must also define the issuer–subject relationship. Two issuers can issue `sub = user-42` for two different people. Never merge identities or privileges solely by matching identical subject strings.

## 8. Do Not Misplace Trust Through Frontends or Gateways

A frontend may read token info for UI rendering per application design, yet the user controls the client execution environment. Showing or hiding an admin button in the frontend never replaces API-side decisions.

In the example, the screen may display a "Refund" button based on the received session context. When the refund request reaches the API, the API still verifies credentials and applies policy. Never accept an `isAdmin: true` field in the request body as proof the caller was vetted by the frontend.

With a gateway, a trusted component may verify tokens and forward identity context. Downstream services should only trust that context when the architecture guarantees sender identity, integrity, and stripping of spoofed external headers. A header named `X-User-Role` is not automatically trustworthy just because the gateway uses that same name.

Consider what happens if a client calls a downstream service directly and supplies its own permission header. If the service accepts that call as an internal request, accurate verification at the gateway no longer protects the flow. Network boundaries and inter-service authentication must match the designed trust model.

## 9. Opaque Tokens and Introspection Results

Not every access token carries readable claims for the API. With opaque tokens, the API uses an agreed verification or lookup mechanism; never turn an arbitrary string into JSON and guess permissions.

OAuth Token Introspection allows a resource server to query token status and details at the authorization server. The response includes `active` and may include scope and related attributes. The endpoint, transport, and caller authorization must be protected; this is a trusted exchange, not client-provided JSON. See [RFC 7662, Section 2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2).

If a client attaches an object resembling an introspection response with `active: true`, that object carries none of the authority of a response received from the trusted endpoint. Validation must apply to the exact token of the current request, without reusing another token's result by mistake.

Caching lookup results also introduces delay when status changes. Cache duration, token lifetime, and revocation requirements must be designed together. When the lookup service is unavailable, never substitute a default permission set to continue sensitive operations.

## 10. Verification Does Not Mean Permissions Are Always Fresh

A token with a valid signature that is unexpired can contain a role granted before a user transferred departments. If the API only verifies tokens locally, it does not automatically know permissions in the source system just changed.

For example, at 09:00 Mai receives a token allowing refund requests; at 09:05 that permission is removed. The system must determine how long issued access tokens will remain accepted and whether the operation requires evaluating current state additionally. That is a permission-lifecycle problem, not an error signature verification can solve on its own.

Likewise, holding a valid bearer token does not always prove the sender is the original subject. Protecting tokens from theft, scoping privileges, bounding lifetimes, and sender-binding mechanisms when applicable must still be addressed in IAM design.

When permission changes must take effect quickly, the design team must pick an appropriate revocation, lookup, or policy evaluation mechanism and understand its latency. Never treat the presence of `jti` as proof a token has not been replayed or has been checked for revocation; an identifier field only helps when a mechanism actually uses it.

## 11. Verification Scenarios During Integration

The following scenarios apply to the illustrative payments API and must be adapted to the actual profile:

| Scenario | Expected behavior |
|---|---|
| Role altered in payload while keeping old signature | Rejected at token verification step |
| Token validly signed by an untrusted issuer | Does not establish an accepted principal at the API |
| Correct issuer but audience belongs to another API | Rejected per recipient contract |
| ID token sent to an endpoint requiring an access token | Not accepted merely due to similar JWT shape |
| Expired or not yet valid | Handled per time conditions and configured skew |
| Required claim missing or wrong type | Not mapped to broader default permissions |
| Header specifies an arbitrary key source | Does not automatically fetch and trust sender-chosen source |
| Unable to fetch new verification keys | Does not bypass verification to continue |
| Valid token but data belongs to another tenant | Denied at the resource policy layer |
| Client supplies role via body or header | Not treated as verified context |
| Permission claim sourced from self-editable profile attribute | Not used as basis for out-of-contract privilege |
| Permission just removed in source system | Effect matches token lifecycle and authorization design |

Logs should distinguish format errors, verification failures, and permission denials using appropriate internal reason codes. Never log full tokens, secrets, or sensitive claims in routine logs. Client error responses also do not need to reveal key-configuration details or internal identities.

A reliable design maintains a clear chain of responsibility: which source is authorized to assert facts, which component verifies them, how facts map into identity, and which policy permits the operation. Claims become authorization inputs only after passing through that chain, never the moment a library parses JSON.
