# Authorization for Token Exchange

## 1. Objectives and context

When a service receives an access token and needs to call another service, **it cannot automatically swap the old token for a new token**. A validly signed token only proves that the token was issued by a trusted party and has not been altered; it **does not prove that the holder is authorized to exchange the token**, permitted to act on behalf of the user, or permitted to access the target API.

**Authorization for Token Exchange** is the decision made by the **Authorization Server (AS)**—often acting as a **Security Token Service (STS)**—on whether to issue a new token for the request. OAuth 2.0 Token Exchange is specified in **RFC 8693**; the standard defines the request/response protocol, while trust relationships and policies permitting token exchange are determined by the implementing system.

After this lesson, learners can:

1. Distinguish **client authentication**, **input token validation**, **token exchange authorization**, and **resource server token verification**.
2. Identify the roles of `subject`, `actor`, OAuth client, token issuer, and target resource.
3. Design policies checking grant type, token source, delegation relationships, `audience`, `resource`, `scope`, tenant, and lifetime.
4. Distinguish **delegation** (acting on behalf of a subject with an actor identity) from **impersonation** (acting under the subject's identity) to prevent privilege escalation.
5. Test both happy paths and scenarios involving stolen tokens, wrong recipients, and scope escalation requests.

The lesson scope lies within OAuth 2.0/OIDC token security, covering JWTs, opaque tokens, access tokens, and risks during exchange. **Token exchange is not synonymous with the refresh token flow**: refresh generally obtains a new access token based on a refresh token and separate grant; exchange requests a token suited to a target context/service per STS policy. An OIDC ID token proves login authentication to a client with the matching `aud`; never treat an ID token as an API access token.

## 2. Who is requesting exchange, for whom, and why?

Example: user `user-42` calls **API A** using an access token with `aud=api-a` and permission `orders.read`. API A wants to call **API B** on behalf of the user. API A sends a request to the STS for a new access token with `aud=api-b`. The STS must evaluate both **API A's permission to exchange tokens** and **`user-42`'s permission to read orders at API B**.

| Component | Meaning | Must verify |
| --- | --- | --- |
| `subject` | Principal represented by the token, e.g., `user-42` | Valid identity, source permissions, account/tenant status per policy |
| OAuth client | Application sending the exchange request, e.g., `api-a` | Client identity, authentication method, token exchange grant enabled |
| `actor` | Party actually acting on behalf of the subject in delegation | Actor identity, permitted by subject/policy to act, relationship to client |
| `subject_token` | Subject token submitted for exchange | Token type, issuer, expiration, integrity, usage boundary, revocation status |
| `actor_token` | Optional token describing the intended actor | Trusted source, validity, and match with allowed actor/client |
| `audience` / `resource` | Target API/resource expected to consume the new token | Within allowed target list for client and subject |
| `scope` | Permissions requested for the new token | Grant only permitted permissions after applying bounds and policy mapping |
| STS / AS | Entity verifying and issuing the new token | Renders **allow/deny** decision; issues token with appropriate constraints |
| API B | Resource server receiving the exchanged token | Independently checks new token, `aud`, scope, actor, and actual data access rights |

`client_id` is not `sub`. In user transactions, `sub` is typically the user identity; `client_id` identifies the application that requested the token; `act.sub` can represent the service acting on behalf of the user. Never assume all these identities are identical merely because API A holds the access token.

```mermaid
sequenceDiagram
    participant U as User
    participant A as API A (client)
    participant STS as Authorization Server / STS
    participant B as API B (resource server)
    U->>A: Access token with aud=api-a
    A->>STS: Authenticate client + subject_token + audience=api-b + scope
    STS->>STS: Verify token, actor, grant, policy, scope, tenant
    alt Permitted
        STS-->>A: New token with aud=api-b, bounded permissions
        A->>B: Call API with new token
        B->>B: Check issuer, audience, expiry, scope, and data
        B-->>A: Permitted data
    else Denied
        STS-->>A: OAuth error
    end
```

Key point: **the STS decides whether token exchange is allowed**, while **API B decides whether the specific operation is allowed**. Both steps are necessary; API B must not trust a token merely because it arrived from API A.

## 3. Four mandatory verification layers before issuing a token

### 3.1. Authenticating the application requesting exchange

Before authorizing, the STS identifies the client using an appropriate mechanism: `client_secret_basic`, `private_key_jwt`, mutual TLS (mTLS), or another AS-supported method. Prefer strong methods for service-to-service calls and protect keys/secrets in a secret manager. **Having a client ID does not mean the client is authenticated**; a client ID is a public identifier in many contexts.

The STS must check:

- The client is active, uses a registered authentication method, and is authorized to use grant `urn:ietf:params:oauth:grant-type:token-exchange`.
- Whether the client is permitted to exchange tokens issued by the relevant issuer, act for that subject/actor, and request tokens for that target service.
- If `actor_token` is present, whether the actor identity inside matches the authenticated client and authorization model. Never let client A assert actor B to obtain B's privileges.
- For public clients unable to hold secrets, policy must account for stolen-token risk, sender constraints, and supplementary conditions. RFC 8693 does not mandate client authentication in every deployment, but omitting client authentication weakens control over who may exchange tokens.

**Common mistake:** allowing exchange to succeed whenever `subject_token` is valid. If a source token leaks, whoever holds it could turn it into a token for another API if the STS fails to check client, actor, and target.

### 3.2. Verifying the input token

Declaring `subject_token_type` merely **describes the token type**; the STS must not trust that value and skip verifying the actual token.

| Token type | Verification approach | Notes |
| --- | --- | --- |
| JWT access token | Check format, signature using trusted issuer's key, allowed algorithm, `iss`, `exp`, `nbf`, `aud` per policy, required claims, and revocation status if available | Never trust a JWT just because payload decodes or based on a self-declared header `alg` |
| Opaque access token | Verify via token store/authorization server or introspection (RFC 7662), checking `active` and context attributes | Never guess scope or subject from the token string |
| Refresh token | Accept only if AS policy permits this token type in exchange; verify holder/binding and separate lifecycle | Typically prefer using the refresh grant as intended rather than turning refresh tokens into free exchange vouchers |
| OIDC ID token | Use only when exchange policy and semantics permit; verify issuer/audience/nonce per context | **Never use an ID token as an access token** to infer API call permissions |
| Token from another issuer | Verify trust federation, keys, token type, audience, and configured identity mapping | Never automatically trust a JWT merely because its signature verifies with an arbitrary key |

Beyond cryptographic validity, the STS must verify that the token **is permitted to be presented to the STS in this context**. For example, an access token issued for API A is not automatically valid for another client to submit for exchange. For JWTs, check `aud` per configured trust/target rules; for opaque tokens, use verified metadata instead of guessing. You may check `jti`, session state, consent, tenant, and revocation depending on design. **A valid signature is a necessary condition, not an exchange permit.**

### 3.3. Verifying the delegation relationship between subject and actor

**Impersonation:** the client receives a token to act under the subject's identity within a bounded permission scope. RFC 8693 describes the case with only `subject_token` and no `actor_token` as having impersonation semantics in the standard's examples. Therefore, an explicit policy must permit the client to perform this type of action; it should not be enabled broadly for every service.

**Delegation:** the actor is a distinct identity acting on behalf of the subject. The request may include `actor_token` to designate the actor; a new JWT may contain `act` to preserve the actor identity. Verify that the actor is genuinely authorized in the subject → actor relationship and that delegated permissions cover the requested operation/target.

Two related claims:

- `may_act` in the subject token, if present, indicates a party **recognized as eligible to become an actor**. The STS must still verify issuer, trust policy, client, target, and current conditions; this claim does not unlock all permissions on its own.
- `act` in the new token indicates the **acting actor**. In multi-hop delegation chains, `act` can be nested. Per RFC 8693, when a resource server makes an access decision, only top-level claims and the **current** outermost `act` carry policy-enforcement semantics; historical actors nested deeper are informational/traceability metadata.

Illustrative **abbreviated** payload after the STS verifies API A may represent `user-42` to read orders at API B:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "api-b",
  "client_id": "api-a",
  "scope": "orders.read",
  "act": { "sub": "api-a" },
  "iat": 1893456000,
  "exp": 1893456300
}
```

This payload carries delegation semantics only if it was genuinely **issued and integrity-protected** by the STS after policy evaluation. Clients cannot insert `act` or `may_act` into a token and demand trust. In multi-issuer/multi-tenant environments, actor identification may need to combine `iss` and `sub` to prevent name collisions; a standalone `sub` string is not always sufficient.

### 3.4. Verifying target, permissions, and lifetime of the new token

The STS should enforce a specific **target allowlist** per client and tenant, avoiding acceptance of an arbitrary client-supplied `audience`. `audience` and `resource` are two ways to express target resources under RFC 8693; requests combining multiple targets with multiple scopes can yield overly broad privileges and should be tightly constrained or denied.

The STS determines issued permissions via policy rather than copying input scopes verbatim:

```text
requested = permissions client asks for at API B
subjectAllowed = permissions user is allowed at API B
actorAllowed = permissions API A is allowed to exercise for user at API B
targetAllowed = permissions API B supports and environment policy permits

issued = requested ∩ subjectAllowed ∩ actorAllowed ∩ targetAllowed
```

This is an **illustrative model** assuming permissions have been normalized to a common permission set. In practice, `orders.read` at API A and `orders.view` at API B may have different names: they must go through an **explicit permission mapping table** before taking the set intersection. Never mechanically intersect scope strings when they carry different semantics. If requested permissions are unacceptable, the AS may reject or issue a narrower scope per the client contract; the client must check actually granted scopes rather than assuming full permissions were issued.

The issued token should have `aud` restricted to API B, `iss` of the trusted STS, short lifetime, `exp` not exceeding session/policy/source-token bounds per design, explicit subject/actor identifiers, and holder-binding attributes where possible. **Token exchange must never elevate privileges or resurrect revoked permissions**; in particular, never escalate from `orders.read` to `orders.write`.

## 4. Allow/deny policy: viewing by condition

Suppose there is an internal configuration (not an RFC 8693 schema):

```yaml
client: api-a
grant_type: urn:ietf:params:oauth:grant-type:token-exchange
accepted_subject_token_types:
  - urn:ietf:params:oauth:token-type:access_token
trusted_issuers:
  - https://auth.example.test
accepted_input_audiences:
  - api-a
allowed_target_audiences:
  - api-b
delegation:
  allowed: true
  require_verified_actor: true
  permitted_actor: api-a
scope_mapping:
  orders.read: orders.read
max_issued_ttl_seconds: 300
cross_tenant: deny
```

This policy merely illustrates how to model permissions; key names depend on the AS/STS product. Do not treat this sample configuration as drop-in config for Keycloak, Spring Authorization Server, or any specific vendor.

| Scenario | Decision | Reason |
| --- | --- | --- |
| Authenticated `api-a`, valid subject, valid actor, requesting `api-b` / `orders.read` in same tenant | **ALLOW** | Matches source, delegation relationship, target, and permissions |
| Authenticated client `reporting-job` without token exchange enabled | **DENY** | Not authorized to use the grant |
| `api-a` requests `aud=admin-api` outside allowlist | **DENY** | Target not permitted |
| Subject only has read permission but requests `orders.write` | **DENY** or narrow per documented policy | Cannot escalate privileges |
| `api-a` presents an actor token stating `api-admin` | **DENY** | Actor does not match verified identity/permissions |
| Source token expired, revoked, or untrusted issuer | **DENY** | Insufficient trust basis |
| Subject belongs to tenant X but requests tenant Y data without cross-tenant authorization | **DENY** | Prevent cross-tenant access |
| Request combines multiple audiences/scopes yielding overly broad privileges | **DENY** or require separate tokens | Reduce attack surface |

**Deny by default** principle: if any required fact proving authorization is missing, do not issue a token. When policy depends on external systems (introspection, consent store, revocation list), failures in critical checks must result in a controlled denial rather than permitting by default.

## 5. Concrete OAuth 2.0 Token Exchange request

The client sends a `POST` to the token endpoint using `application/x-www-form-urlencoded`. Illustrative example with client API A **authenticated** via HTTP Basic; in production, mTLS or private-key JWT can be used instead:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials-encoded>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<encoded-subject-access-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=api-b
&scope=orders.read
```

Line breaks in the body are only for readability; the actual HTTP form body is URL-encoded as a single string. `subject_token` and `subject_token_type` are required per RFC 8693; `requested_token_type`, `audience`, `resource`, `scope`, and `actor_token` are optional parameters depending on context. If delegation requires `actor_token`, `actor_token_type` must accompany it and the STS must check that actor against policy. Client authentication and actor token can verify different aspects; they **do not automatically substitute for each other**.

On success, the response typically looks like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "<new-token-for-api-b>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

`issued_token_type` indicates **the security token type issued**; `token_type` (e.g., `Bearer`) indicates how to use the access token at the OAuth resource server. A token that looks like a JWT can still be described by `issued_token_type=...:access_token` because it is issued and used as an OAuth access token. The client must use the new token to call API B, **not forward API A's token**. API B must check `aud=api-b` and related security attributes.

Standard errors to distinguish:

| Scenario | OAuth error code | Handling |
| --- | --- | --- |
| Invalid or unacceptable source/actor token per exchange policy | `invalid_request` per RFC 8693 §2.2.2 | Reject; avoid leaking token details in error messages |
| Cannot/unwilling to issue token for requested `resource` or `audience` | `invalid_target` | Check valid target; never automatically switch to a broader target |
| Client authentication failed | `invalid_client` per OAuth | Fix client authentication; do not issue token |
| Client not permitted to use requested grant | `unauthorized_client` per OAuth | Update registration/policy via governance workflow |
| Invalid scope or exceeds AS-permitted privileges | `invalid_scope` when appropriate | Request only needed permissions; never self-escalate |

**Note:** providers may apply differing policies and detailed error descriptions. In particular, for an invalid or unacceptable source/actor token, RFC 8693 specifies `invalid_request`; do not assume every system returns `invalid_grant` for this scenario.

## 6. Authorization check pseudocode at the STS

Java-style example illustrating **decision order**, not complete standalone code. Cryptographic verification, introspection, revocation checks, and token signing must be handled by trusted libraries/interfaces; never implement a custom JWT verifier from scratch.

```java
ExchangeDecision authorize(AuthenticatedClient client, ExchangeRequest req) {
    // 1. Client has passed OAuth client authentication at the token endpoint.
    require(client.isActive(), "invalid_client");
    require(client.allowsGrant(TOKEN_EXCHANGE), "unauthorized_client");

    // 2. Verify source token per token type and trusted issuer.
    ValidatedToken subject = tokenVerifier.verifySubject(req.subjectToken(),
                                                          req.subjectTokenType());
    require(subject.isActive() && subject.isValidNow(), "invalid_request");
    require(policy.acceptsSource(client, subject), "invalid_request");

    // 3. Verify actor (if any) and authorized relationship.
    Actor actor = actorVerifier.resolveAndVerify(client, req.actorToken(),
                                                req.actorTokenType());
    require(policy.mayActFor(actor, subject, client), "invalid_request");

    // 4. Block requesting tokens for disallowed targets/tenants.
    Target target = policy.resolveTarget(req.audience(), req.resource());
    require(policy.targetAllowed(client, subject, actor, target), "invalid_target");

    // 5. Controlled permission mapping; never issue excess privileges.
    Set<String> requested = parseAndValidateScopes(req.scope());
    Set<String> eligible = policy.mapEligibleScopes(subject, actor, client, target);
    require(eligible.containsAll(requested), "invalid_scope");

    // 6. Bound lifetime and holder; audit per decision.
    Duration ttl = policy.boundedLifetime(subject, actor, target);
    return ExchangeDecision.allow(subject.id(), actor.id(), target,
                                  requested, ttl, policy.senderConstraint(client));
}
```

In a real system, `resolveAndVerify` must handle a separate impersonation branch when `actor_token` is **not sent**, allowing it only if policy accepts it. `mayActFor` must evaluate issuer + subject + actor + tenant + consent/delegation and current state, not just compare name strings. `boundedLifetime` must never return a positive TTL when the source/session has expired. Narrower scopes may be issued when policy supports it and the client contract allows it, but that choice must be explicitly designed and tested.

Decisions should log at least minimal audit metadata: timestamp, `client_id`, issuer/reference identifiers of subject and actor, target, requested/granted scopes, outcome, and reason code. **Never log raw tokens, client secrets, refresh tokens, or full sensitive identity data.** If storing `jti` or hashes for traceability, enforce retention policies and log protection.

## 7. Preventing token theft, replay, and exchange abuse

**Source token theft:** a leaked bearer token can be presented to the STS by anyone holding it. Reduce risk via strong client authentication, clear actor/target policies, short-lived tokens, revocation checks, and limiting how source tokens are accepted for exchange.

**Replay:** TLS protects tokens in transit, but does not prevent someone who already possesses a copy from replaying it. When the system must prove the party presenting the token is the party it was issued to, consider **sender-constrained tokens** via mTLS (RFC 8705) or DPoP (RFC 9449), verifying proof/binding at the point of use. Controls such as `jti`, nonces, timestamps, or one-time-use must be implemented consistently per token type and use case; never assume every access token is single-use.

**Token substitution and audience confusion:** never send a token with `aud=api-a` to API B merely because API B can verify the signature. The STS must issue tokens with the proper audience; API B must check its own audience and reject tokens issued for other services.

**Confused deputy:** API A's elevated privileges can be abused to request tokens for operations the user is not authorized to perform. Policy must intersect user permissions, actor permissions, and target permissions; avoid turning "API A has high privilege" into "any user calling through API A gets high privilege."

**Cross-tenant / cross-issuer:** separate policies by tenant and trust boundary; validate identity linkage across issuers, avoiding mapping two colliding `sub` values to the same user. For multi-hop delegation, limit delegation depth or require per-step approval based on risk.

**Excessive permission persistence:** do not grant token B a long lifetime merely because token A was valid at exchange time. Account for revocation status, sessions, consent, risk signals, and propagation/monitoring of permission changes. RFC 8693 **does not automatically define a token revocation chain** between source tokens and exchanged tokens; systems must design appropriate handling.

## 8. Testing exchange policies

At a minimum, maintain the following independent test cases; every **DENY** case must verify that the STS does not issue a token:

1. **Valid flow:** client A authenticates, valid subject/actor, permitted scope and target → issue token B with `aud`, `scope`, `exp`, and `act` per policy.
2. **Client lacks exchange grant:** valid subject token, but client has not been granted the exchange grant → DENY.
3. **Expired, revoked, or wrong-issuer subject token:** all cases → DENY, even if the signature is verifiable.
4. **Wrong actor:** client A presents client C's actor token or an actor not authorized by subject/policy → DENY.
5. **Privilege escalation request:** source only permits read, but request asks for write/delete → DENY or downscoped per policy, never issuing excess permissions.
6. **Audience outside allowlist or overly broad multi-target:** → DENY and check appropriate error code.
7. **Cross-tenant / cross-issuer:** token from tenant X used to request tenant Y data without valid bridge policy → DENY.
8. **Wrong-API token usage:** API B rejects original token `aud=api-a`, and API A rejects new token `aud=api-b` when policies forbid cross-use.
9. **Copied/replayed bearer token:** with sender constraints, request missing or carrying wrong proof/certificate-binding → DENY.
10. **Permission revoked while new token is still unexpired:** verify expected behavior per designed revocation/introspection/cache strategy rather than assuming exchange automatically propagates revocation.

Every test must check both the **STS decision** and **resource server enforcement**. Never rely on HTTP `200` alone to conclude security; inspect claims, scopes, actors, lifetimes, and data permissions.

## 9. Design review checklist

- [ ] Client is authenticated and holds the token exchange grant; client identity and actor are reconciled.
- [ ] Source token is verified for right type (JWT/opaque), issuer, lifetime, audience, status, and usage context.
- [ ] Subject–actor relationship is verified before allowing impersonation/delegation; `may_act` is never trusted independently of policy.
- [ ] `audience`/`resource` has an allowlist; scopes map to real permissions and never escalate privileges.
- [ ] Tenant/issuer boundaries, TTL limits, revocation, and sender constraints are enforced where needed.
- [ ] Target token has appropriate claims/audience and target API independently enforces authorization; audits never leak tokens/secrets.
- [ ] Allow/deny tests, stolen/replayed token tests, wrong audience tests, and revoked permission tests exist.

## 10. Self-check questions

**Q1. Why is a validly signed JWT still insufficient for the STS to allow token exchange?** Because the signature only proves integrity/origin under a trusted key. Exchange authorization also depends on client, actor, subject, target, scope, tenant, and active policy.

**Q2. Can Client A exchange any user access token for `aud=api-b`?** No. The STS permits it only when the source token is eligible, A is allowed to use exchange, the delegation relationship is valid, and API B permissions stay within limits.

**Q3. How do `act` and `may_act` differ?** `act` records the current actor inside an issued token with delegation semantics; `may_act` indicates an actor proposed/eligible to act per issuer-provided data, which must pass STS policy verification before approval.

**Q4. Are refresh tokens and token exchange the same?** No. The refresh token grant primarily renews/obtains access tokens under a refresh grant; token exchange transforms token context based on delegation and target permissions, potentially changing audience, token format, or actor.

**Q5. Once exchange succeeds, can API B skip authorization?** No. API B must still verify the new token and enforce permissions at endpoint, resource, and data levels.

## Reference standards

- [RFC 8693 – OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): request/response, `subject_token`, `actor_token`, `act`, `may_act`, `invalid_target` error.
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque token status and attributes.
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): OAuth token revocation mechanism.
- [RFC 8707 – Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): using `resource` to specify target resources.
- [RFC 8705 – OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 – DPoP](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to the holder.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): mitigations for modern OAuth risks.
