# Distinguishing Re-Issuance, Refresh, and Token Exchange

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Issuance. This article applies to JWT systems in general, independent of programming language, platform, or framework.

## 1. Why Must These Three Operations Be Distinguished?

During the authentication and authorization lifecycle, a system may mint a new JWT for several reasons: issuing again after authentication, renewing an access token via a refresh token, or exchanging an existing token for another token intended for a different resource server or authorization context. All three operations can return a new token, yet **their input evidence, purpose, and permission boundaries are completely different**.

Three concepts in this article:

- **Re-issuance:** a general term for an issuer issuing a new token based on a valid authentication/authorization decision. This is not the name of a single standard OAuth grant; a system must clearly define its own re-issuance conditions.
- **Refresh:** using a refresh token under the refresh token grant to request a new access token within the scope of an existing grant/session, per protocol rules.
- **Token exchange:** presenting an input token (and optionally an actor token) to obtain an output token whose type, audience, subject/actor, or permission scope fits a different context, under a protocol such as RFC 8693.

A common source of confusion is that both refresh and exchange accept a token as input, while both re-issuance and refresh can yield a new access token for the same user. Choose the flow based on **purpose and authorization relationships**, not merely because "a new JWT is needed."

## 2. Quick Comparison

| Criterion | Re-Issuance | Refresh | Token Exchange |
| --- | --- | --- | --- |
| Meaning | Issuer mints a new token after verifying policy conditions | Uses refresh token to continue an existing grant/session | Exchanges an input token for one fitting a different purpose or context |
| Protocol | No universal OAuth grant named re-issuance; design-dependent | OAuth 2.0 refresh token grant (`grant_type=refresh_token`) | OAuth 2.0 Token Exchange (RFC 8693) or equivalent protocol |
| Input evidence | May be fresh authentication, existing grant, or defined internal flow | Valid refresh token bound to client/grant | Subject token and optional actor token with exchange permissions |
| Purpose | Issue a new token after issuance conditions are verified | Replace an expiring/expired access token | Mint a token for a different resource, audience, subject/actor, or token type |
| Permissions | Recomputed from current policy and evidence | Cannot auto-expand grant; typically retains or reduces permissions per policy | Output token constrained by input token, actor, delegation, and policy |
| Authentication context | May require re-authentication; must not fake fresh auth by only re-signing | Does not implicitly re-authenticate the user | Does not implicitly re-authenticate; depends on input token and policy requirements |
| Revocation | Old token does not auto-expire when new token is issued | Rotation/reuse detection can revoke refresh token family; old access tokens need separate control | Input token is not auto-revoked merely because it was exchanged |
| Example | User re-authenticates and receives a new token | Client uses refresh token to get a new access token | Backend exchanges a token for API A into a token scoped to API B |

This table is a conceptual model. Re-issuance may be realized through a specific grant or API; document it accurately so it is not mislabeled as refresh or token exchange.

## 3. Token Re-Issuance

### 3.1. Concept

Re-issuance is the act of an issuer creating a new JWT after re-checking issuance conditions. Depending on policy, this can occur when:

- a user just completed authentication or stepped-up authentication;
- a session/grant remains valid and an internal flow permits re-issuing a token;
- claims or audience need to update after permissions were re-evaluated;
- an old token must be replaced with a new one per operational or security procedures;
- a client/workload re-authenticates and requests a new token.

Re-issuance **is not an excuse to skip authentication or authorization**. The issuer must know what evidence authorizes the new token and how far that evidence remains valid.

### 3.2. When Is Re-Authentication Required?

If a new token is issued based on an authenticated session, the issuer must evaluate the age and assurance level of the initial authentication. Issuing a new JWT produces a newer `iat`, yet **it does not mean the user just re-entered credentials**.

When an operation requires fresh authentication, the issuer must perform appropriate reauthentication or step-up. Claims such as `auth_time`, `acr`, and `amr` must accurately reflect the actual authentication event and methods used per profile. Never update `auth_time` to issuance time merely to make a session look fresh.

### 3.3. Can Re-Issuance Keep or Change Permissions?

The issuer must recompute permissions based on the current subject, client, audience, grant, tenant, and policy. Re-issuance is not copying the old payload and changing `iat`/`exp`.

- If a permission was revoked, the new token must not contain it.
- If the audience changes, verify the client/grant has rights to the new resource.
- If the subject or actor changes, appropriate delegation evidence is required.
- If the token profile changes, validate against the new profile's schema.
- If sufficient evidence is no longer present or session status is invalid, deny issuance.

### 3.4. Example

A user logs into an order-management application. The access token nears expiration, and the system does not use refresh tokens; the user must re-authenticate per policy. After verifying password and MFA, the issuer creates a new JWT with fresh `iat` and `exp`, checking account status, permissions, and audience before signing.

This is re-issuance after fresh authentication. Merely taking an old JWT, updating timestamps, and re-signing without checking session/grant state or requiring re-authentication when needed turns re-issuance into an uncontrolled privilege extension path.

## 4. Refreshing Access Tokens with Refresh Tokens

### 4.1. Purpose of Refresh

In OAuth 2.0, a client may receive a refresh token alongside an access token. When the access token expires or needs replacement, the client sends the refresh token to the authorization server using the refresh token grant to obtain a new access token.

Refresh tokens typically outlive access tokens and carry high security value. They allow continuing a grant without prompting the user for credentials on every refresh. However, **a refresh token is not proof that all old permissions remain valid forever**.

A refresh token may be an opaque string managed server-side; it does not have to be a JWT. Even if a refresh token is a JWT, the issuer must still verify grant status, revocation, and rotation per policy rather than merely checking the signature and `exp`.

### 4.2. Mandatory Checks Before Refresh

The authorization server must verify at minimum:

1. Does the refresh token have a valid format, signature, or valid state reference?
2. Is the token un-expired, un-revoked, and not marked as already used against rotation rules?
3. Which grant/session does the token belong to; is the grant still active?
4. Is the current client the exact client bound to the refresh token? For confidential clients, authenticate the client per protocol requirements.
5. Are the grant's subject, tenant, audience, and permissions still valid?
6. Are any sender-constraining, client-binding, or proof-of-possession checks required?
7. Is the session still within its idle timeout and absolute timeout?
8. Are there risk signals or re-authentication/step-up requirements?

If any mandatory condition fails, do not issue a new access token.

### 4.3. Scopes During Refresh

Under OAuth 2.0, a client may send scope in a refresh request to ask for a different boundary, yet the granted scope must never exceed the scope originally granted by the resource owner. If the client omits scope, the authorization server acts per protocol rules and the existing grant.

Therefore:

- Refresh does not automatically expand permissions.
- Downscoping is allowed if permitted by policy.
- Increasing permissions requires a new appropriate authorization/consent flow, never using a refresh token as a shortcut.
- New audiences/resources must also be evaluated against the grant and policy; never assume a refresh token covers every API.

### 4.4. Rotation and Reuse Detection

An important practice is **refresh token rotation**: upon each successful refresh, the authorization server issues a new refresh token and invalidates the old one. If an old token is presented again after rotation, it may indicate token duplication or theft.

A token family model:

~~~text
Refresh token family:
RT-1 --refresh--> RT-2 --refresh--> RT-3
  |                 |                 |
revoked           revoked           active
~~~

When RT-1 or RT-2 is detected being reused against rules, the authorization server may revoke the entire related family/grant and require re-authentication per policy.

Handle concurrency and retries carefully. If two refresh requests submit the same valid token nearly simultaneously, the system must not accidentally fork two token family branches or trigger false-positive reuse on a legitimate request. Rotation should use atomic state transitions, proper idempotency/coordination, and audit events.

### 4.5. Refresh Example

A client holds an access token with `aud` set to Orders API and a refresh token bound to an order-reading grant. When the access token expires, the client sends a refresh request. The authorization server validates the refresh token, client, grant, subject status, and current scopes. If valid, the issuer issues a new access token for Orders API with active permissions while rotating the refresh token if policy applies.

If the user was removed from the tenant or the grant was revoked, the refresh must be denied even if the refresh token remains in the store or its JWT signature is still valid.

## 5. Token Exchange (OAuth 2.0 Token Exchange)

### 5.1. Purpose

Token exchange lets a client submit an input token to obtain another token suitable for a new usage context. RFC 8693 defines OAuth 2.0 Token Exchange, featuring key parameters such as `subject_token`, `subject_token_type`, `actor_token`, `actor_token_type`, `requested_token_type`, `audience`, `resource`, and `scope`.

Use cases:

- a backend receives a token for one API and exchanges it for a token targeting another API;
- a service acts on behalf of a user with bounded delegation permissions;
- a system translates a token from one trust domain to another after verifying federation;
- minting a short-lived token for a specific workload or resource;
- converting tokens between types/formats supported by trusted systems.

Token exchange is not a way to "refresh" an expired token. The input token must be valid under exchange conditions; the authorization server must verify it and decide whether conversion is permitted.

### 5.2. Subject Token and Actor Token

- **Subject token:** the token representing the subject or the subject's permissions that the new token will inherit/constrain.
- **Actor token (optional):** the token representing the actor performing the action on behalf of the subject.

Example: user `user-84` authorizes dashboard to read orders. Backend service `order-worker` calls token exchange with the user's subject token and the workload's actor token. The authorization server must verify both, check the delegation relationship, and issue a new token with only the permissions jointly allowed by subject, actor, grant, and resource policy.

Never treat an actor token as authority to elevate the subject's permissions. Delegation must have an explicit trust chain and bounds; an actor must not claim a user's identity or rights merely by forwarding a subject token.

### 5.3. Audience, Resource, and Scope of Output Tokens

Token exchange may request an audience/resource differing from the input token. The authorization server must verify:

- the client is authorized to request tokens for that resource;
- the input token is eligible for use in the exchange flow;
- both subject and actor have permissions in the target resource/tenant;
- output scopes do not exceed delegated permissions;
- the output token type is supported by issuer and recipient;
- the output lifetime complies with policy and does not extend permission longevity beyond allowed bounds.

Output tokens usually have a narrower audience or tighter scope than input tokens. **Exchange is not a privilege escalation mechanism.** If the input token has only read rights, the output token cannot gain write rights without a separate valid grant/authorization.

### 5.4. Impersonation and Delegation

RFC 8693 distinguishes subject and actor models. In impersonation, the new token represents the subject per the issuer's semantics, and the actor may not be represented as in delegation. In delegation, the token indicates an actor acting on behalf of a subject; the `act` claim may be used per RFC 8693 rules.

Do not infer impersonation/delegation merely from the presence of two input tokens. Explicitly define:

- who the subject is;
- who the actor is;
- who authorized the actor;
- which scopes and audiences are allowed;
- whether the delegation chain has depth and lifetime limits;
- whether recipients interpret the actor claim under the same profile.

### 5.5. Token Exchange Example

A frontend holds an access token for the API Gateway. The Gateway needs to call the Inventory API on behalf of the user, but the current token is not meant for the Inventory API. The Gateway performs token exchange:

~~~text
subject_token = user_access_token
subject_token_type = access_token_type
actor_token = gateway_workload_token
actor_token_type = access_token_type
requested_token_type = access_token_type
resource = inventory_api
scope = inventory:read
~~~

The authorization server verifies the user token, workload token, client, grant, and policy. If valid, it issues a new token:

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "user-84",
  "aud": "https://api.example.net/inventory",
  "client_id": "gateway",
  "scope": "inventory:read",
  "iat": 1900000000,
  "exp": 1900000300
}
~~~

Values are illustrative. Real tokens may represent actor/delegation per the appropriate profile; never strip actor information if the resource server needs to verify who is acting on behalf of the subject.

## 6. Differences in Permissions and Security Context

| Aspect | Re-Issuance | Refresh | Token Exchange |
| --- | --- | --- | --- |
| Identity evidence | May require fresh auth or verified session/grant | Refresh token and existing grant | Subject token, actor token if present, plus exchange rights |
| Goal | Mint a new token per issuance policy | Continue grant with a new access token | Convert token for a different resource/context/token type |
| Reauthentication | May be mandatory based on authentication age/risk | Does not occur automatically; may be required by policy | Does not occur automatically; input token does not replace step-up |
| Scope | Recomputed from current policy and evidence | Cannot exceed original grant; may downscope | Bounded by subject, actor, delegation, resource, and policy |
| Audience | Chosen per issuance purpose | Per permitted grant/resource | Can differ from input token if authorized |
| Subject | Per authenticated principal | Usually retains grant subject | Per subject token and exchange rules |
| Actor | Per flow's client/actor model | Usually the client using the refresh token | Can explicitly express actor/delegation |
| Revocation | New token does not auto-revoke old token | Can rotate/revoke refresh family; old access tokens need separate controls | Input token is not auto-revoked; output token has its own lifecycle |

## 7. Choosing the Right Flow

Use these questions to pick the right operation:

- **Did the user just re-authenticate or does the issuer need to mint a token after a fresh auth decision?** Use the policy-defined re-issuance workflow, ensuring auth claims accurately reflect that authentication event.
- **Does the client merely need a new access token within an active grant/session using a valid refresh token?** Use the refresh token grant.
- **Does a service need a token for a different resource or need to act on behalf of a subject under delegation?** Consider token exchange.
- **Is the input token expired or revoked?** Do not use exchange to bypass requirements; valid evidence/grants are required.
- **Need to escalate permissions or change consent?** Run an appropriate new authorization/consent flow; never call refresh or exchange to self-elevate rights.
- **Need fresh authentication for a sensitive operation?** Require reauthentication/step-up, not just minting a new JWT.

## 8. Decision and Issuance Workflow

~~~mermaid
flowchart TD
    A["Client needs a token"] --> B{"Request purpose?"}
    B -- "After fresh auth / policy" --> C["Re-issuance"]
    B -- "Continue existing grant" --> D["Refresh token grant"]
    B -- "Switch resource / subject-actor context" --> E["Token exchange"]
    C --> F["Verify authentication/grant and risk"]
    D --> G["Verify refresh token, client, family, grant"]
    E --> H["Verify subject token, actor token, and exchange permissions"]
    F --> I["Compute subject, audience, scope, and lifetime"]
    G --> I
    H --> I
    I --> J{"Policy permits output token?"}
    J -- "No" --> X["Reject and log event"]
    J -- "Yes" --> K["Validate profile/schema and sign new token"]
    K --> L["Manage rotation/revocation if applicable"]
    L --> M["Audit and return token securely"]
~~~

Each branch needs its own schema, token type, and policy. Never use one generic handler solely based on whether the request contains an input token field.

## 9. Constraints to Preserve When Minting a New Token

Whether re-issuing, refreshing, or exchanging, the issuer must:

- select `iss` from trusted configuration;
- select `aud`/resource per valid client, grant, and target;
- set `sub` to the right principal; if an actor exists, represent it per profile;
- compute scopes/permissions under least privilege;
- set `iat`/`exp` and lifetimes per token type, risk, and grant limits;
- generate a fresh `jti` for each new token if the profile uses this claim;
- select signing keys and `kid` per key management rules;
- validate schema and protected header before signing;
- never copy old auth claims as if the user just re-authenticated;
- never put refresh tokens or input tokens into payloads/logs;
- define how old tokens, old grants, and revocation states are handled.

**A new token must be a new issuance decision**, even when inheriting part of a prior context. Never copy an entire old payload and merely change timestamps.

## 10. Revocation and State of Old Tokens

Issuing a new token does not automatically invalidate old tokens. With self-contained JWTs, resource servers may continue accepting an old token until `exp` unless additional state checks exist.

Depending on the flow:

- **Re-issuance:** if old tokens must be invalidated, use grant/session revocation, `jti` denylists, grant versioning, or introspection.
- **Refresh rotation:** the old refresh token is marked used/invalidated; old access tokens may remain valid until `exp` unless a dedicated revocation mechanism exists.
- **Token exchange:** the subject token continues under its own lifecycle; the output token has its own audience, permissions, and lifetime. Exchange does not automatically revoke the subject token.

If refresh token reuse is detected, the token family or grant may be revoked per policy. If a signing key is compromised, a key compromise procedure is required; revoking a few token IDs cannot stop an attacker from minting new JWTs with the exposed key.

## 11. Handling Errors, Retries, and Concurrency

Token operations are frequently retried by clients due to timeouts or network failures. Without proper design, retries can spawn duplicate tokens or break rotation/reuse detection.

- For re-issuance, define transaction idempotency/correlation if business rules require avoiding multiple tokens for a single action.
- For refresh rotation, handle concurrent calls using the same refresh token with atomic operations and clear retry rules.
- For token exchange, prevent an input token from being consumed multiple times if the profile requires a one-time assertion; if the input token is a standard bearer access token, exchange does not automatically make it one-time use.
- When a response is lost after a token is minted, design how clients retry or retrieve results without leaking tokens.
- Never log tokens to support retries; use request IDs, grant IDs, or idempotency keys as appropriate.
- Verification failures, expired grants, disallowed scopes, or wrong audiences must result in rejection; never fall back to a weaker flow.

## 12. Pseudocode Distinguishing the Three Flows

~~~text
function issueByReauthentication(request):
    authentication = verifyFreshAuthentication(request.credentials)
    require authentication.valid
    require authentication.assuranceMeetsPolicy

    context = buildVerifiedContext(authentication)
    return issueNewTokenFromCurrentPolicy(context)


function refreshAccessToken(request):
    client = authenticateRefreshClient(request.client)
    refreshGrant = refreshStore.verifyAndLock(request.refreshToken, client)
    require refreshGrant.active
    require refreshGrant.notExpired
    require refreshGrant.notRevoked
    require refreshGrant.notReused

    currentPermissions = authorizationPolicy.recalculate(refreshGrant)
    scopes = limitToExistingGrant(request.requestedScope, currentPermissions)
    require scopes.allowed

    accessToken = issueNewAccessToken(refreshGrant.subject, client, scopes)
    rotateRefreshTokenAtomically(refreshGrant)
    return accessToken


function exchangeToken(request):
    subject = verifySubjectToken(request.subjectToken)
    actor = verifyActorTokenIfPresent(request.actorToken)
    require tokenExchangePolicy.permits(subject, actor, request.client)

    audience = resourcePolicy.resolveAllowedResource(request.resource)
    scopes = delegationPolicy.authorize(
        subject, actor, audience, request.requestedScope
    )
    require scopes.allowed

    return issueTokenForExchange(subject, actor, audience, scopes)
~~~

The pseudocode illustrates decision boundaries only. In practice, verify token type, issuer, audience, timestamps, grant, client authentication, sender constraints, rotation state, schema, and signing keys per profile.

## 13. Test Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| Re-issuance without valid auth/grant evidence | Reject |
| Re-issuance after step-up | Token accurately reflects `auth_time`/`acr`/`amr` per profile |
| Refresh attempted with access token only, no refresh grant | Reject |
| Expired or revoked refresh token | Reject |
| Refresh token belonging to another client | Reject per binding and protocol |
| Refresh requests scope exceeding grant | Downscope or reject; never elevate privileges |
| Old refresh token reused after rotation | Detect reuse and handle family/grant |
| Token exchange with subject token having wrong audience/issuer | Reject |
| Actor token not permitted for delegation | Reject |
| Exchange requests ungranted resource | Reject |
| Exchange asks for scope broader than subject/actor permissions | Reject |
| Expired input token | Reject exchange if profile requires active input token |
| New token issued while old token not revoked | Resource server enforces TTL/state; do not assume old token auto-invalidates |
| Response times out after refresh rotation | Retry via idempotent/coordination mechanism; do not create bad family branches |
| Reused token ID | Every new issuance has a distinct `jti` if required by profile |

## 14. Mistakes to Avoid

- Calling every operation that creates a new JWT a refresh.
- Using an expired access token as refresh evidence.
- Treating a refresh token as infinite login authority or scope-expansion authority.
- Using token exchange to bypass re-authentication or revoked grants.
- Failing to verify the actor in delegation flows.
- Issuing output tokens for arbitrary client-sent audiences.
- Copying old payloads without recomputing permissions and status.
- Updating `iat` and faking `auth_time` as if the user just authenticated.
- Assuming refresh token rotation automatically revokes previously issued access tokens.
- Assuming exchange automatically consumes or revokes the subject token.
- Failing to handle concurrency, retries, and lost responses.
- Failing to audit refresh reuse, denied exchanges, or permission changes.

## 15. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, scopes, and access token lifecycle.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting refresh tokens, rotation, and reuse detection.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject tokens, actor tokens, requested token types, audiences, and delegation.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and structure.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): authentication, ID tokens, authentication time, and assurance claims.

**Remember:** Re-issuance is a decision to mint a new token under authentication/authorization policy; refresh continues an existing grant via a refresh token; token exchange transitions a token to another context or recipient under permitted subject/actor relationships. Each flow has distinct evidence, permission bounds, state, and revocation rules. Never use one flow to bypass the conditions of another.