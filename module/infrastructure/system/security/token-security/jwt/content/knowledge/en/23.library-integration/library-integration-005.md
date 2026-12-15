# Separating Issuance, Verification, and Authorization Decisions

## 1. Why Separate the Three Processes?

When integrating a JWT library into a system, a common design flaw is lumping every operation into a single step called "JWT processing." The application receives a token string, decodes the payload, checks the signature, and uses the claims to allow the request. This approach overlooks three distinct security responsibilities:

1. **Issuance:** deciding whether to issue a credential, to whom, for which resource, with what permissions, and for how long; then constructing and signing the token.
2. **Verification:** checking whether the received credential was issued by a trusted source, intended for the right recipient, of the right token type, and still valid.
3. **Authorization:** deciding whether the verified subject/client is permitted to perform a specific action on a specific resource in the current context.

The three steps are connected, not interchangeable. A validly signed token is not necessarily issued for the receiving API. A valid access token does not necessarily carry the required scope. A token with the right scope is not necessarily permitted to access a record belonging to another tenant or user.

**The JWT library handles cryptographic operations and format processing; the application and security policy remain responsible for credential issuance and access control decisions.**

This article falls under general **Security - JSON Web Token (JWT)** and focuses on structuring and integrating issuance, verification, and authorization components, independent of programming language or framework.

## 2. Three Responsibilities and Trust Boundaries

| Process | Question to Answer | Primary Inputs | Output |
| --- | --- | --- | --- |
| Issuance | Should a token be issued, and what permissions does it represent? | Verified identity, client, grant, resource, consent, and issuance policy | Signed JWT or token response |
| Verification | Is the token trustworthy and used in the right context? | Received token, issuer config, audience, profile, and trusted keys | Verified principal/claims or verification error |
| Authorization | Is the principal permitted to perform this action? | Verified principal, action, resource, context, and policy | Allow or deny |

Conceptual diagram:

~~~mermaid
flowchart LR
    subgraph AS["Authorization Server / Issuer"]
        A["Verify client, grant, subject"]
        B["Evaluate issuance policy"]
        C["Build claims and sign JWT"]
        A --> B --> C
    end
    C -->|"Access token"| T["Client"]
    T -->|"Bearer token"| V["Resource Server"]
    subgraph RS["Resource Server"]
        V --> D["Verify token"]
        D --> E["Create verified principal"]
        E --> F["Evaluate policy on action/resource"]
        F --> G["Allow or deny"]
    end
~~~

The issuer is responsible for issuing credentials. The resource server is responsible for verifying credentials and enforcing policies on the resources it protects. The client transmits the token per protocol and safeguards it; the client never unilaterally decides that claims in the payload are trustworthy.

## 3. Token Issuance Process

### 3.1. Issuance Is a Security Decision

A JWT signing library does not know whether a user logged in validly, which scopes a client is allowed to request, which resources were approved, or what authorization policies the organization enforces. It can only produce a signature over data supplied by the application.

Therefore, before calling JWT creation functions, the issuing component must:

1. Authenticate the identity or client per the active protocol.
2. Verify the authorization grant and relevant consent/policy conditions.
3. Determine the subject represented by the token.
4. Determine the client requesting the token.
5. Determine the audience/resource permitted to receive the token.
6. Compute scopes/permissions from an authoritative policy.
7. Select the appropriate token type/profile and lifetime.
8. Construct claims from verified data, then sign with the issuing key.

Never accept client-supplied roles, scopes, tenants, or subjects verbatim and copy them into the token. Client request data is merely input to be evaluated; granted permissions must originate from authoritative policies and data sources.

### 3.2. Separating Issuance Decisions from Signing Operations

A logical structure may include:

- **Grant evaluator:** determines whether the request qualifies for token issuance.
- **Claims builder:** constructs the claim set per profile and policy outcome.
- **Signing component:** selects the configured key/algorithm and signs the content.
- **Token response builder:** returns `access_token`, `token_type`, `expires_in`, and `scope` per protocol.

This flow avoids turning the signing library into a place that guesses permissions. If policy rejects the request, never mint a token hoping the resource server will reject it later.

### 3.3. Claims Must Follow the Contract

For JWT access tokens, claims depend on the profile. For example, RFC 9068 defines the JWT Access Token profile with core claims such as issuer, subject, audience, `client_id`, issued-at time, expiration time, and token ID. A system may add extension claims like `scope` or `tenant`, but must define consistent semantics and data types.

Illustrative payload example:

~~~json
{
  "iss": "https://authorization.example.org",
  "sub": "account-42",
  "aud": "https://api.example.org/orders",
  "client_id": "shopping-client",
  "iat": 1893456000,
  "exp": 1893456900,
  "jti": "at-7f31",
  "scope": "orders:read"
}
~~~

This is an illustrative Claims Set, not a signed token. The issuer must ensure claims conform to the profile, authoritative data, and selected lifetime.

### 3.4. Never Let the Library Choose Key Policy

The issuing component must obtain keys from trusted configuration or a key management system. Never take secrets from a request, hardcode keys in source code, or use library defaults in production.

With asymmetric signatures, the private key stays solely at the issuer or an authorized signing service. With HMAC, every party holding the secret can sign; restrict the number of components provisioned with the secret. Algorithms must be selected from the system allowlist, never from untrusted client-supplied data.

## 4. Token Verification Process

### 4.1. Decoding Is Not Verification

Many libraries provide `decode`/`parse` functions to split header and payload. This operation merely reads the token structure; it does not prove the signature is valid, the issuer is trusted, or the audience matches.

Never use claims from the payload before verification completes. In particular, never extract `sub`, `role`, `scope`, or `tenant` from an unverified JWT to query sensitive data or make access decisions.

### 4.2. Verification Pipeline

The resource server needs an explicit verification pipeline:

~~~mermaid
flowchart TD
    A["Receive token"] --> B["Bound size and parse structure"]
    B --> C["Identify supported token type/profile"]
    C --> D["Select issuer and key from trusted configuration"]
    D --> E["Enforce algorithm allowlist"]
    E --> F["Verify signature or MAC"]
    F --> G["Check issuer, audience, and required claims"]
    G --> H["Check exp, nbf, iat, and time rules"]
    H --> I["Check status / sender constraint if required"]
    I --> J["Create verified principal"]
    J --> K["Proceed to authorization step"]
~~~

A library may bundle some steps into one high-level verification API. Even so, the application must still configure the right issuer, audience, algorithms, profile, key source, and extra conditions. A function returning "valid" is meaningful only within the scope of the configuration passed to it.

### 4.3. Core Checks

| Check | Purpose | If Omitted |
| --- | --- | --- |
| Token type/profile | Prevent confusing ID tokens, access tokens, or assertions | Cross-token confusion |
| Algorithm allowlist | Restrict permitted algorithms | Insecure or wrong-type algorithms may be accepted |
| Signature/MAC | Verify integrity and issuing key | Claims can be tampered with or forged |
| Issuer | Trust only configured issuing sources | Tokens from untrusted sources accepted |
| Audience | Bind token to the intended API/resource | Tokens for another API misused |
| Expiration and timestamps | Bound acceptance window | Stale tokens usable longer than intended |
| Required claims | Ensure token satisfies profile | Tokens missing critical semantics accepted |
| Revocation/sender constraint | Enforce status and extra bindings when needed | Difficult to stop stolen tokens or replayed proofs |

### 4.4. Key Sources Must Be Trusted

For asymmetric signatures, the resource server typically fetches public keys from JWKS or a configured key store. The issuer must be determined beforehand; never take a URL from the token header and fetch keys from an arbitrary location. The `kid` header only selects a key within a trusted key set.

For HMAC, the verifier needs the same secret as the issuer. That means the verifier can create signatures too. When multiple resource servers exist, consider asymmetric signatures so verifiers need only public keys and hold no issuance capability.

### 4.5. Successful Verification Produces a Trusted Principal

Once all checks pass, the resource server can construct a principal or security context holding the subject, client, issuer, audience, scopes, and required claims. This data is considered verified within the configured profile and policy.

The principal is not an indiscriminate copy of the entire payload. Include only fields required for authorization and auditing. Avoid passing raw tokens down through business layers without a clear reason.

## 5. Authorization Decision Process

### 5.1. A Valid Token Does Not Mean Every Action Is Allowed

Verification answers whether the credential is trustworthy in the API's context. Authorization answers whether the principal is allowed to perform a specific action on a specific resource.

For example, an access token containing:

~~~json
{
  "sub": "account-42",
  "aud": "orders-api",
  "scope": "orders:read"
}
~~~

The token may be valid for the orders API and carry the order-reading scope. Yet a request to read another account's order must still be denied because the principal does not own the resource or belong to an authorized tenant.

### 5.2. Authorization Needs More Than Token Claims

Decisions may combine:

- **Principal:** verified subject/client.
- **Action:** operations such as read, create, update, approve, or delete.
- **Resource:** specific record, order, account, tenant, or object.
- **Claims:** scopes, roles, tenant, or attributes issued per contract.
- **Current state:** account status, newly revoked permissions, resource state.
- **Context:** time, authentication level, device, or business rules if required by policy.

Never assume all permissions can be frozen inside a JWT. Permissions that change frequently or require immediate revocation may need to be checked against current authoritative state.

### 5.3. Scope, Role, and Permission Are Not Synonymous

| Concept | Typical Role |
| --- | --- |
| Scope | Extent of access granted to a client in an OAuth token |
| Role | Group of responsibilities/privileges assigned to a subject in an application domain |
| Permission | Specific right on an action or resource type |
| Resource ownership | Subject's relationship to a resource, e.g., owner or tenant member |

The names and semantics of these values must be defined in the contract. There is no universal rule that scope `orders:read` automatically equates to role `ADMIN` or permission to read every record.

### 5.4. Decision Examples

| Request | Verified Token | Policy Check | Outcome |
| --- | --- | --- | --- |
| Read order belonging to `account-42` | Correct audience, `orders:read` scope | Subject is owner | Allow |
| Read order belonging to `account-99` | Correct audience, `orders:read` scope | Subject is not owner, no sharing right | Deny |
| Delete order | Correct audience, only `orders:read` | Missing `orders:delete` permission | Deny |
| Call payments API with `orders-api` audience token | Valid signature but wrong audience | Do not evaluate business policy | Reject token |
| Call API with expired token | Fails verification | Do not evaluate policy | Reject token |

## 6. Contract Between Issuer and Resource Server

Component separation only works when the issuer and resource server agree on a token contract.

The contract should define:

1. Issuer Identifier and how metadata/JWKS are trusted.
2. Token type/profile issued.
3. Algorithms and key management/rotation procedures.
4. Audience/resource identifiers.
5. Mandatory claims, data types, and semantics.
6. Granted scopes/permissions and how they map.
7. Token lifetime, clock skew, and acceptance window.
8. Handling of revocation, introspection, or sender constraints if applicable.
9. Error behavior when tokens are invalid, permissions are lacking, or status services are unavailable.

Individual APIs should not guess the semantics of custom claims. For example, a `tenant` claim might mean the tenant selected by the subject, the tenant the client can access, or the resource's tenant. Without an explicit definition, two resource servers may make contradictory decisions on the same token.

## 7. Organizing Libraries and Integration Components

An application may use the same JOSE/JWT library across multiple operations, yet should separate configuration and usage privileges by role.

| Logical Component | Library Operations | Required Privileges/Secrets |
| --- | --- | --- |
| Token issuer | Build headers/claims, sign JWS or encrypt JWE | Private signing key or HMAC secret; issuance rights |
| Token verifier | Parse and verify signature, claims, profile | Public verification key or HMAC secret; no token-minting rights needed |
| Authorization evaluator | Evaluate principal/action/resource/context | Policies and permission data; typically needs no signing key |
| Key provider | Supply keys matching issuer, purpose, and version | Key-read access per least privilege |
| Revocation/status provider | Query status or introspection when needed | Access to authoritative status source |

### 7.1. Never Share Signing Authority with Every Verifier

If every resource server holds a private key or signing HMAC secret, a compromised API can mint forged tokens for other APIs trusting that same key.

In multi-verifier architectures:

- Prefer asymmetric signatures where appropriate.
- Keep private keys exclusively at the issuer or dedicated signing service.
- Provision resource servers with only the public keys needed to verify.
- Isolate keys by environment, issuer, and trust domain.
- Never grant broader key-management service access than needed.

### 7.2. Separating Issuance and Verification Configurations

Issuer and verifier have distinct configurations:

| Issuance Configuration | Verification Configuration |
| --- | --- |
| Permitted signing algorithm | Verification algorithm allowlist |
| Signing key/private key | Trusted public keys or HMAC secret |
| Issuer claim | Expected issuer |
| Issued audience | Expected audience |
| Claims builder and token lifetime | Required claims and time validation |
| Issued token type/profile | Accepted token type/profile |

Never use one shared default configuration across all services. Each resource server requires its specific audience and profile.

### 7.3. The Authorization Evaluator Does Not Need to Know How to Sign JWTs

The authorization component should receive the verified principal along with action/resource/context data. It does not need private keys, HMAC secrets, or JWT creation functions.

This design limits blast radius if the policy engine or business module is compromised. It also enables testing authorization policies independently of the JOSE library.

## 8. Pseudocode for the Three Independent Steps

Below is language-neutral pseudocode illustrating responsibility boundaries rather than a specific library API.

### 8.1. Issuance

~~~text
grant = evaluate_grant(
    authenticated_subject,
    authenticated_client,
    requested_resource,
    requested_scope
)

if grant.denied:
    reject_token_request()

claims = build_access_token_claims(
    issuer = configured_issuer,
    subject = grant.subject,
    audience = grant.resource,
    client_id = grant.client_id,
    scope = grant.approved_scope,
    issued_at = now(),
    expires_at = grant.expiry,
    token_id = generate_unique_id()
)

token = jwt_sign(claims, configured_signing_key, allowed_algorithm)
return token_response(token, grant.expiry, grant.approved_scope)
~~~

Key point: the grant evaluator decides granted permissions before the claims builder creates the token. The signing function never decides subject or scope itself.

### 8.2. Verification

~~~text
verified = jwt_verify(
    token,
    trusted_keys_for_configured_issuer,
    allowed_algorithms,
    expected_issuer,
    expected_audience,
    required_token_profile
)

if not verified.valid:
    reject_as_invalid_credential()

principal = create_verified_principal(
    issuer = verified.issuer,
    subject = verified.subject,
    client = verified.client_id,
    scopes = verified.scopes,
    claims = selected_verified_claims
)
~~~

Configuration parameters must come from trusted sources. Never take expected issuer, audience, or algorithm allowlist from the token being verified.

### 8.3. Authorization

~~~text
decision = authorization_policy.evaluate(
    principal = principal,
    action = request.action,
    resource = loaded_resource,
    context = current_security_context
)

if decision.allowed:
    execute_business_operation()
else:
    deny_access()
~~~

Resources must be loaded and checked in a manner that avoids unauthorized side effects before policy decides. Never trust client-supplied resource IDs or tenant IDs without cross-checking authoritative data.

## 9. Error Handling and Distinguishing 401 from 403

Separating verification from authorization yields clear error responses:

| Scenario | Stage | Common HTTP Outcome |
| --- | --- | --- |
| Missing token on endpoint requiring authentication | Authentication | `401 Unauthorized` |
| Invalid signature, expired token, wrong issuer/audience, or wrong type | Verification | `401 Unauthorized` |
| Valid token but missing scope per bearer contract | Authorization | `403 Forbidden`, optionally with `insufficient_scope` |
| Valid token but subject lacks permission on resource | Authorization | `403 Forbidden`, or response avoiding resource existence disclosure per policy |
| Valid token but account status is locked | Authorization/current-state policy | Deny per policy; may require re-authentication |

Never return details about keys, internal issuer configs, or sensitive reasons to untrusted clients. Internal logs can record error codes, request IDs, and failure stages, but never raw tokens.

## 10. Common Integration Pitfalls

1. **Decoding and trusting claims:** parsing the payload without verifying signature, issuer, and audience.
2. **Letting the signing library decide permissions:** placing request-supplied roles/scopes straight into tokens.
3. **Verifying the signature and allowing everything:** mistaking a valid token for unrestricted access rights.
4. **Skipping audience checks:** accepting tokens intended for another API.
5. **Sharing an HMAC secret across many services:** any verifier can become an issuer if the secret leaks.
6. **Using one validator for all JWT types:** confusing ID tokens, access tokens, and assertions.
7. **Fetching JWKS URLs from tokens:** letting untrusted input dictate key sources.
8. **Inconsistent claims contracts:** the same claim interpreted differently across APIs.
9. **Treating scope as per-record permission:** ignoring ownership, tenant, and resource state.
10. **Freezing all permissions in tokens for too long:** permission changes fail to take effect until token expiry.
11. **Passing raw tokens to the authorization evaluator:** causing business logic to decode or verify inconsistently.
12. **Returning generic errors for all cases:** making it hard to distinguish invalid credentials from insufficient permissions and hurting operations.
13. **Lacking revocation controls when needed:** compromised tokens or revoked permissions continue working until `exp`.

## 11. Integration Checklist

### Issuance

- [ ] Subject and client identities are verified before issuing tokens.
- [ ] Grant evaluator checks resource, scope, consent, and policy.
- [ ] Claims are constructed from authoritative data, not taken verbatim from clients.
- [ ] Issuer, audience, token type, timestamps, and claims conform to the profile.
- [ ] Signing algorithm and key originate from trusted configuration.
- [ ] Only the issuer/signing service holds private keys or HMAC secrets.

### Verification

- [ ] Claims are never used before verifying the token.
- [ ] Size limits and structural token checks are enforced.
- [ ] Algorithm allowlist is configured.
- [ ] Keys are selected from trusted issuer/JWKS/key store.
- [ ] Signature/MAC, issuer, audience, token type, and required claims are validated.
- [ ] `exp`, `nbf`, `iat`, and clock skew are checked.
- [ ] Status, revocation, or sender constraints are checked if required.
- [ ] Principal contains only verified and necessary claims.

### Authorization

- [ ] Policy receives verified principal, action, resource, and context.
- [ ] Scopes/roles/permissions have explicitly defined semantics.
- [ ] Ownership, tenant, and resource state are checked.
- [ ] Rapidly changing permissions are verified against current state sources when needed.
- [ ] Default decision is deny when policy or permission data is indeterminate.
- [ ] Signing keys are never supplied to the authorization evaluator.

### Operations

- [ ] Issuer and verifier maintain separate configurations.
- [ ] Key rotation and revocation processes are established.
- [ ] Versioned claims and audience contracts are maintained.
- [ ] Tests cover invalid signatures, wrong issuer/audience, expiration, wrong profile, and missing permissions.
- [ ] Logs distinguish verification failures from authorization denials without recording tokens.
- [ ] Monitoring covers JWKS errors, revocation stores, and policy sources.

## 12. Conclusion

Secure JWT integration requires separating **issuance, verification, and authorization decisions**. The issuer validates grants and issuance policies before constructing claims and signing tokens. The resource server verifies tokens against issuer, audience, token type, signature, and timestamps before creating a trusted principal. The authorization evaluator uses that principal along with action, resource, context, and policy to decide allow or deny.

A JWT library supplies JOSE/JWT operations; it does not know who should be granted rights or whether a user may read a specific resource. Separating responsibilities limits each component's privileges, reduces signing key sharing, clarifies inter-service contracts, and allows independent testing of each layer.

**A valid token is a prerequisite for evaluating permissions; it is not an access grant.**

## Further Reading on Standards

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format and registered claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS signing and signature verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): contextual JWT verification and token confusion prevention.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and validation rules.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of authorization server, client, access token, and resource server.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer tokens and error handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token status.
- [NIST SP 800-162 — Guide to Attribute Based Access Control (ABAC)](https://csrc.nist.gov/pubs/sp/800/162/upd2/final): permission decision models based on subject, resource, action, and environment attributes.
