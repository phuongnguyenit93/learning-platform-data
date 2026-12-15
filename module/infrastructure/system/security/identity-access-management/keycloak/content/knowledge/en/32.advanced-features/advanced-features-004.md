# JWT Authorization Grant and Trust Establishment Conditions

## Objectives and Scope

A service already holds a JWT issued by identity system A and needs to call an API in domain B. Copying that JWT straight into B may not be valid: B has its own issuer, audience, users, and authorization policies. **JWT Authorization Grant** allows a client to present a JWT assertion to an authorization server to obtain an access token, but it operates safely only when the parties have established an explicit trust relationship.

What needs to be proven is not merely "the signature is valid." B must also know who is allowed to make statements about the subject, whether the assertion is intended for B, which client may use that relationship, and what permissions the output token may carry.

After this lesson, you will be able to:

- Explain the role of a JWT assertion in an authorization grant.
- Distinguish a grant assertion from a JWT used for client authentication.
- Identify conditions on issuer, keys, audience, subject, timestamps, and replay.
- Design trust per client, IdP, and realm instead of accepting every signed JWT.
- Control scopes, audiences, and permissions in the output token.
- Verify rejection cases before operating across domains or tenants.

This content belongs to the **Advanced Features** chapter, applying Keycloak as a centralized identity platform with OIDC, federation, users, roles/groups, authorization, and multiple tenants. Examples are independent of application language/framework. Configuration and feature status must be verified against the exact release in use.

## 1. What Does JWT Authorization Grant Solve?

### 1.1. An Assertion Is Input to a Token-Issuance Decision

The OAuth assertion framework distinguishes using an assertion as an authorization grant from using an assertion for client authentication. The JWT profile describes how to carry that data in a JWT; see [RFC 7521](https://www.rfc-editor.org/rfc/rfc7521) and [RFC 7523](https://www.rfc-editor.org/rfc/rfc7523).

In the grant studied here, the client sends:

```text
grant_type = urn:ietf:params:oauth:grant-type:jwt-bearer
assertion  = <JWT assertion>
scope      = <requested scope, if any>
```

An assertion is evidence under an agreed trust relationship, not an order forcing the authorization server to grant every permission written in the payload.

### 1.2. Participating Parties

| Party | Responsibility |
|---|---|
| Issuer A | Issues and signs assertions with accurate subject, recipient, and policy |
| Requester client | Obtains a valid assertion, protects it, and sends requests under an allowed client identity |
| Keycloak B | Verifies client, trust, assertion, identity link, and token issuance policy |
| API in B | Verifies output access token and enforces permissions on resources |
| Trust operator | Manages issuers, keys, links, limits, and relationship revocation |

The client may receive the assertion from another valid workflow; do not assume it owns the issuer's signing key. How the assertion is obtained at A must be designed and verified separately.

```mermaid
sequenceDiagram
    participant A as Issuer A
    participant C as Requester client
    participant B as Keycloak B
    participant API as API in B
    A-->>C: Assertion signed for B under trust
    C->>B: Client auth + JWT authorization grant
    B->>B: Verifies assertion, subject link, and policy
    B-->>C: Access token from B if passed
    C->>API: Access token from B
    API->>API: Verifies token and resource permissions
```

There is no browser consent/MFA step at B in this diagram. Any business requirement needing direct user participation must be addressed with an appropriate flow or a clearly designed assurance trust policy.

## 2. Distinguishing from Similarly Named Mechanisms

### 2.1. Grant Assertion vs. Client Assertion

| Mechanism | Question answered | Key parameters |
|---|---|---|
| JWT Authorization Grant | Based on what evidence should an access token be issued for the subject under trust? | `grant_type=...jwt-bearer`, `assertion` |
| JWT client authentication | Which client is calling the token endpoint? | `client_assertion_type`, `client_assertion` |
| Client credentials grant | Client requests a token under its own identity/permissions | `grant_type=client_credentials` |
| Token exchange | Converts an input token to another token via the exchange mechanism | `grant_type=...token-exchange`, `subject_token` |

RFC 7523 defines both roles for JWTs. Both can appear in the same request if client authentication is configured to use JWTs, yet they remain two distinct purposes and two separate verification sets.

Do not put a user assertion into `client_assertion` expecting it to act as a grant. Do not treat successful client authentication as proof that the subject has been accepted.

### 2.2. A Token in JWT Format May Not Be Usable

Access tokens, ID tokens, and dedicated assertions may all be JWTs, yet they differ in recipient and meaning. A token intended for application X does not automatically serve as evidence for issuing a token at B.

JWT BCP guidance requires avoiding confusion across JWT types and validating issuer, subject, audience, and algorithms in context; see [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725).

Do not take a browser ID token and try submitting it to arbitrary authorization servers. If a provider has a specific integration pattern, evaluate and configure that provider's exact profile rather than generalizing.

### 2.3. Not Identical to All Forms of Token Exchange

Keycloak provides separate documentation for Standard Token Exchange and its release-specific limitations; see [Configuring and using token exchange](https://www.keycloak.org/securing-apps/token-exchange). Do not assume switching from `subject_token` to `assertion` preserves every behavior of an older exchange path.

Likewise, extended identity assertion/identity chaining mechanisms have their own specifications and features. Similar names do not prove identical support status, request parameters, or permission models.

## 3. Trust Is a Scoped Policy

### 3.1. "Trusting an Issuer" Must Specify What Is Trusted

A trust agreement should answer:

```text
Which exact issuer is accepted?
Who controls the keys and assertion issuance mechanism?
Which clients may present assertions from that issuer?
Which subjects may be represented and how are they mapped?
Which authorization server must the assertion target?
What are the lifetime, clock skew, and replay-protection rules?
What are the maximum output scopes, audiences, and permissions?
Who can modify or revoke the trust?
How is verification handled during key rotation or source incidents?
```

An issuer with a valid signature may still fall outside the trust scope of the calling client or tenant. For example, an issuer dedicated to partner A must not be able to mint permissions for partner B's users merely by setting a different tenant claim.

### 3.2. Design Matrix Template

| Component | Hypothetical policy example |
|---|---|
| Issuer | `https://issuer-a.example.test` |
| Receiving realm | `resource-domain` on Keycloak B |
| Requester | Confidential backend `orders-bridge` |
| Subject | Immutable ID at A already linked to the right user at B |
| Assertion audience | Finalized issuer identifier of realm B |
| Maximum permissions | Approved order-reading flows only |
| Timing | Short chosen and verified window |
| Replay | Unique assertion ID and suitable one-time mechanism |
| Governance | Trust owners on both sides, revisions, and revocation procedure |

This is a decision template, not a Keycloak configuration schema. All sensitive values such as private keys and client secrets must be managed in separate stores with appropriate access control.

## 4. Keycloak-Specific Configuration Conditions

Per current documentation, the requester must be a confidential client; JWT Authorization Grant must be enabled on both client and IdP, along with an IdP allowlist on the client. `sub` is an external ID, and the local user must be pre-linked to the IdP. Trust uses an OIDC IdP or the JWT Authorization Grant type. See [Keycloak JWT Authorization Grant](https://www.keycloak.org/securing-apps/jwt-authorization-grant).

Release notes record JWT Authorization Grant moving from preview to supported in Keycloak 26.6; see [Keycloak 26.6.0 released](https://www.keycloak.org/2026/04/keycloak-2660-released). This is a historical milestone, not a substitute for checking the exact release, provider, and configuration your organization runs.

### 4.1. Client Side

Verify client capabilities and allowlists against the guide for your exact release.

Grant access only to clients that need it. If a backend serves multiple tenants, do not put every IdP into the allowlist and rely solely on a request-supplied tenant field for isolation.

A confidential client must protect its authentication credentials/keys. Do not embed a client secret in an SPA or mobile app as a way to make the app "confidential." If the architecture requires an intermediate backend, that backend is responsible for protecting both the client identity and assertions.

### 4.2. IdP/Trust Side

Identify the issuer and managed public key/JWKS source; select algorithms, lifetimes, skew, and reuse rules by design. Effective values must be verified on the exact release.

Do not enable the grant simply because an IdP already exists for browser login. This adds a non-interactive token issuance path and requires an explicit authorization decision.

Test every allowed client–IdP pair rather than trying one valid request and concluding the entire realm is safe.

### 4.3. User Link Side

A link must connect the external identity to the authoritative local user. Do not replace it with arbitrary matching by email or username.

Two issuers can assign the same `sub` string to two different people. An email address can change, be recycled, or lack the verification level required by the organization. Therefore, link management must retain both the issuer/provider source and the semantic subject identifier.

If no link exists yet, complete the designed provisioning/linking workflow. Never auto-create new users or auto-link to privileged accounts just to make a grant request succeed.

## 5. Layered Assertion Verification

### 5.1. Issuer and Keys

`iss` must match the configured trusted source. A public key is meaningful only when you know which issuer it belongs to and where it was retrieved from.

With JWKS, protect the key-retrieval path: managed endpoint, valid TLS/trust, and appropriate refresh policy. Never accept an arbitrary key URL from a request and treat keys fetched from it as proof of trust.

`kid` helps select a key within an already-trusted source; it does not verify the issuer by itself. Decoding a JWT and seeing `alg`/`kid` is not signature verification.

Select an algorithm set aligned with policy and product support, checking consistency with the key type. Never accept `alg=none` on an assertion path requiring signatures. Do not widen accepted algorithms merely to clear an error on a test request.

### 5.2. Audience and Target Address

Audience specifies where the assertion is permitted to be used. It differs from the audience of the final access token intended for an API.

RFC 10070, published in November 2026, updates RFC 7523: an authorization grant may identify the authorization server by its issuer identifier or token endpoint URL; client authentication has stricter audience requirements of its own. See [RFC 10070, section updating RFC 7523](https://datatracker.ietf.org/doc/html/rfc10070#section-4).

Keycloak currently requires the assertion audience to be a single value for this grant. Our example chooses realm B's issuer identifier. Do not use a pod's internal URL merely because traffic traversed that pod; the value must match the agreed identifier between parties.

Check hostnames, proxies, and environment metadata. An assertion intended for staging or another realm must be rejected in production or the current realm.

### 5.3. Subject and Identity Status

Verify the subject against trust, link, and local policy. "The issuer says the user is U" does not mean U is allowed to do everything in B.

Test scenarios where the user is disabled, the link is removed, or local permissions are revoked. Do not assume state in A and B stays synchronized instantaneously; know which source is authoritative for each decision.

If business rules require MFA or a specific assurance level at A, define the corresponding claim/profile and verification policy. The grant does not re-run a browser MFA flow at B. Trusting an assurance claim also requires knowing how the issuer produced it.

### 5.4. Timing and Replay

`exp`, along with `nbf`/`iat` when used, defines the acceptance window per profile/policy. Short lifetimes shrink the exposure window of an assertion, but do not replace access control and replay protection.

If choosing a one-time assertion policy, define the assertion ID, duplicate-detection mechanism, and state retention window. Do not treat the presence of `jti` as making a token single-use on its own: a recording/checking mechanism with suitable scope is required.

Test replay across nodes and across state transitions that the topology must support. Do not promise protection survives restarts or failovers without evidence and test results.

## 6. Example Request and Claims

### 6.1. Illustrative Claims

```json
{
  "iss": "https://issuer-a.example.test",
  "sub": "external-user-742",
  "aud": "https://sso-b.example.test/realms/resource-domain",
  "iat": 1796025600,
  "exp": 1796025720,
  "jti": "assertion-example-unique-742",
  "scope": "orders.read"
}
```

Timestamps and IDs are dummy values for reading structure—do not use them verbatim in live requests. The issuer must generate fresh timestamps and IDs per policy; an expired or already-used assertion must not be recycled just to repeat a test.

Illustrative header:

```json
{
  "alg": "ES256",
  "kid": "issuer-a-signing-example"
}
```

Algorithms and keys must be supported and approved by both sides. Unsigned JSON is not an assertion. The client must never edit `aud`, `sub`, or scope and assume the old signature remains valid; nor may it re-sign with a client key claiming to be issuer A unless trust allows it.

### 6.2. Request to the Token Endpoint

```http
POST /realms/resource-domain/protocol/openid-connect/token HTTP/1.1
Host: sso-b.example.test
Authorization: Basic <base64-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion=<signed-and-url-encoded-JWT>&scope=orders.read
```

This is a sample HTTPS request with placeholders, not runnable credentials. Basic in the example is one configured client-authentication option; Basic base64 encoding is not encryption, so TLS remains essential. Never write real Authorization headers or assertions into logs or shared files.

If the client uses another supported method, replace the authentication part per configuration. The `assertion` part of the authorization grant retains its separate role.

### 6.3. Outputs to Verify

When accepted, Keycloak issues an access token under B's policy. Current guidance states this grant does not issue a refresh token and creates a transient session.

Do not build clients expecting a refresh token for long-lived access. Obtaining tokens later requires a mechanism to acquire a fresh, valid, authorized assertion, or choosing another flow suitable for the business need.

Inspect the output token for issuer, local subject, audience, scopes/roles, and lifetime. Then test the target API. Successful token issuance does not prove the API enforces tenant or object-level authorization.

## 7. Preventing Unintended Privilege Expansion

### 7.1. Validating an Assertion Differs from Deciding Permissions

An issuer may confirm the subject accurately yet have no authority to decide every role in B. Design must specify which claims identify the subject, which constrain permissions, and which must not be trusted as permission sources.

For instance, an assertion may serve only order reading. If default client scopes/mappers or role mappings at B grant write permissions in the token, a valid JWT does not make that outcome compliant with design.

Audit all sources that can shape the token: local permissions, client scopes, mappers, default scopes, requested scope, audience, and related policies. Do not assume an external `scope` automatically acts as a permission ceiling without an enforcement mechanism.

### 7.2. Policies Must Be Configured and Verified

When using policies to restrict scopes or validate claims, verify which conditions actually apply to your client, IdP, and request.

Do not merely see a policy name listed and conclude every request is bounded. Test a requested scope outside the permitted set and a missing required claim; the outcome must be rejection as designed.

For output audience, ensure tokens target only approved APIs. Assertion `aud=B` does not imply the resulting access token should be accepted by every API in B.

### 7.3. Mental Constraint Pattern

You can express the intent as:

```text
Granted permissions
do not exceed what trust allows for issuer/client/subject
and what local policy permits
and what the target resource accepts by design.
```

This is an architectural requirement, not a formula Keycloak automatically enforces on every claim. Intent must be translated into configuration, suitable mappers/policies, and concrete permission tests.

## 8. Compatibility Exceptions Requiring Separate Review

### 8.1. Custom Audience Is Not a Default Fix

Some integrations demand an audience different from the example profile. If design requires an exception, evaluate it as a change in trust scope.

Before granting an exception, document why that token cannot be issued for the standard audience, which client/IdP is allowed, and what prevents a token meant for another app from being replayed to obtain tokens at B.

Do not add every observed audience to the allowlist. That expands trust rather than merely changing a string to make a request pass.

### 8.2. Reuse Changes the Risk Window

Allowing reuse of the same assertion may accommodate a provider limitation, yet it alters replay exposure. Weigh lifetime, client authentication, transport/storage protection, and revocation capability.

Do not disable anti-reuse just so a client can retry without managing fresh assertions. On request timeout, handle uncertain outcomes with designed mechanisms; unbounded retries with the same bearer assertion are not a safe general rule.

### 8.3. Do Not Generalize from One Provider to All Providers

An ID token from a provider with its own profile does not grant permission to accept all ID tokens as assertions. Each trust must specify issuer, audience, subject link, lifetime, and compatibility bounds.

If a provider lacks a claim or behavior required by mandatory policy, adjust the design, add an appropriate mechanism, or decline that trust. Never fill in claim values on the requester side after the token has been signed.

## 9. Operating Keys, Trust, and Revocation

### 9.1. Rotation Must Be Tested Ahead of Time

A key rotation plan needs to know when the issuer begins signing with the new key, key distribution/cache windows, and how long old assertions remain accepted under policy.

Test unseen `kid` values, unreachable JWKS endpoints, untrusted keys, and multi-node request handling. Never treat a JWKS fetch failure as a reason to accept an unverified assertion.

Issuer A's assertion signing keys and client authentication credentials at B have separate lifecycles. Rotating one side does not rotate the whole trust relationship.

### 9.2. Revoking Trust and Issued Access Tokens

Disabling a client/IdP or removing a trust relationship can block future token issuances per configured mechanism. It does not retroactively invalidate tokens already sent to APIs.

If issued output tokens must be stopped, examine where APIs validate tokens, token lifetimes, revocation/status mechanisms, and consumer caches/trust. Never promise that turning off a grant immediately revokes tokens at APIs performing local JWT verification.

Compromise runbooks must cover issuer keys, client credentials, subject links, local permissions, and access tokens issued within the impact window.

### 9.3. Enough Observability to Investigate

Retain appropriate metadata: timestamp, realm/client/IdP, outcome, normalized error code, and correlation reference when allowed. Track signature, audience, subject-link, timing, and replay errors per data-source capability.

Never log complete assertions/access tokens, private keys, or secrets. Nor treat every error description string as a stable contract; check release event schemas and redact sensitive data before forwarding to a SIEM.

Admin changes to trust, key sources, allowlists, and policies require clear ownership and auditing. A minor change to audience or mappers can widen permission scope substantially.

## 10. Trust Condition Test Matrix

| Scenario | Expected by design |
|---|---|
| Valid client, issuer, subject link, and assertion | Issues token strictly within selected scope |
| Client not allowed to use that IdP | Rejected |
| Invalid signature or key outside trusted source | Rejected |
| Different issuer despite identical subject name | Rejected unless separate trust exists |
| Audience for wrong realm/environment | Rejected |
| Multiple audiences outside Keycloak's accepted profile | Rejected |
| Expired, not yet valid, or clock skew beyond policy | Rejected |
| Missing ID or replay when one-time required | Rejected per policy |
| Unlinked subject or link altered against policy | Not mapped to another account to grant permissions |
| Requested scope exceeds designed ceiling | Rejected or constrained by chosen mechanism |
| User/local permissions revoked | Stops issuing out-of-policy capabilities |
| Key rotation/JWKS error | Behavior obeys policy, never skips verification |
| Issued token sent to API with wrong audience/tenant | Rejected by API |

Use test data issued by a test issuer in an environment you are authorized to test. A manually edited token payload no longer has a valid signature; it only tests signature failure, which is insufficient to test an invalid claim validly signed by the issuer.

Generate invalid-condition test assertions via controlled test issuers/keys to isolate each verification layer properly. Never test by weakening production configuration.

## 11. Design Exercise

A backend wants to present any JWT from a partner to request a read/write token for all tenants. The initial proposal verifies signatures using a JWKS URL taken from the request, matches users by email, accepts multiple audiences, and enables reuse to simplify retries.

**Task:** Identify the missing trust boundaries and redesign for minimal scope.

**Analysis approach:**

1. Pin the issuer and key source in admin configuration; never let the request choose where trust is anchored.
2. Permit only approved confidential clients to use the corresponding IdP/trust.
3. Enforce source-qualified subject linking; never auto-match emails to privileged accounts.
4. Choose an audience targeting the exact authorization server and reject other environments/realms.
5. Configure lifetime/skew/replay per provider capability and requirements, without dropping protections to mask retry flaws.
6. Restrict local scopes/audiences/roles by tenant and business function; verify default scopes/mappers as well.
7. Test output tokens at the API across read/write, insufficient-permission, and cross-tenant scenarios.
8. Prepare rotation, trust revocation, auditing, and incident runbooks for compromised issuer/client credentials.

A production-ready JWT authorization grant relationship must specify who may issue assertions, who may present them, which subjects are mapped, which recipients are valid, and how output permissions are bounded. A signature is one piece of evidence in that chain; trust is complete only when the remaining constraints and tests are verified as well.