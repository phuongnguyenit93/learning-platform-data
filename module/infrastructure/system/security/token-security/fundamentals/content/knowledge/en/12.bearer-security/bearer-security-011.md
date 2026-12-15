# Revocation after suspected token exposure

When an **access token** or **refresh token** is suspected of being exposed, the most dangerous mistake is assuming "the token is signed so it is still safe" or "the user logged out so all copies are automatically invalidated." With **bearer tokens**, anyone holding a valid token copy can attempt to use it within its granted permissions until the Resource Server or Authorization Server (AS) enforces rejection. Token revocation is the process of **invalidating issued credentials**, stopping new tokens from being minted from a compromised grant, and verifying revocation enforcement at enforcement points.

The lesson **"Revocation after suspected token exposure"** belongs to the **Bearer security** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It applies the OAuth 2.0/OpenID Connect (OIDC) trust model, differences between JWT and opaque tokens, access/refresh tokens, issuing and validating issuer, audience, scope, claims, storage, lifecycles, and defense against theft or replay.

**Immediate point to remember:** revoking at the AS **does not automatically mean** every API validating JWTs offline will reject the token instantaneously. Your response plan must specify **which token is revoked, at which component, effective from what time, and how APIs learn of the new state**.

## 1. What is a "suspected token exposure" scenario?

A token can be exposed before any evidence of active exploitation exists. Because a bearer token acts as an access *capability*, merely copying it creates risk.

Typical indicators:

- Access/refresh tokens appear in logs, error reports, traces, clipboards, screenshots, customer support records, or documents readable by unauthorized parties.
- Tokens are sent mistakenly to an unintended API, domain, proxy, analytics endpoint, or webhook.
- Malware, XSS, browser extensions, lost devices, or storage bugs make tokens readable inside browser/native apps.
- The system detects **refresh token reuse** after rotation; a spent token unexpectedly reappears.
- An access token is used from multiple origins or exhibits anomalous patterns per policy, such as spiked data exports, tenant switching, or sensitive endpoint calls.
- Related client credentials or signing keys leak, enabling unauthorized token requests or minting.

**Do not wait for proof of an active attack before revoking a suspected exposed credential.** Still, response intensity should reflect token type, scope/audience, remaining lifetime, whether the attacker holds bound keys, data sensitivity, and user impact.

### Three goals of incident response

1. **Containment:** block the suspected token wherever it can be used, and stop further token issuance via related refresh tokens/grants/client credentials.
2. **Investigation:** preserve evidence and determine true scope: which tokens, clients/users/tenants, audiences, scopes, APIs called, timestamps, and suspicious behaviors.
3. **Recovery:** reissue credentials or force re-authentication over trusted channels, remediate the leak's root cause, and verify Resource Servers enforce the updated state.

Never conflate **password resets**, **logout**, **token expiration**, **refresh token revocation**, **access token revocation**, and **disabling a client**; each action takes effect at a different boundary.

## 2. First, classify the exposed credential

| Artifact type | Who normally accepts it? | Risk if copied | Primary response direction |
|---|---|---|---|
| **Bearer access token** | Resource Server matching audience | API access within valid scope/lifetime | Block token at API via introspection/denylist/state, restrict resources, monitor until expiry |
| **Refresh token** | AS token endpoint | Mint more access tokens within grant bounds, prolonging access | Revoke refresh token/family/grant per policy; stop future refreshes, review issued access tokens |
| **ID token (OIDC)** | Designated OIDC client | Exposes identity info inside JWT; abuse risk if systems accept wrong token purposes | Protect sessions, check recipient/nonce, never treat ID tokens as access tokens; handle sessions if linked |
| **Authorization code** | AS token endpoint | Exchangeable for tokens if attacker satisfies client/PKCE constraints | Single-use, short-lived, enforce client/redirect/PKCE; cancel transaction/code on suspected leak |
| **Client secret or client private key** | AS during client authentication | Impersonate confidential client; mint tokens where grant/policy allows | Disable/rotate credential, constrain client, audit tokens/grants issued via that credential |
| **AS token signing key** | Verifiers trusting the issuer | Forge arbitrary tokens; blast radius exceeds any single token | Emergency signing key rotation/distribution, invalidate affected tokens, reassess full trust domain |

**JWT vs. opaque format does not decide whether a token is an access or refresh token.** JWT is a claim-carrying format that can be signed/encrypted; opaque tokens are reference strings. The AS and API must determine **purpose** via explicit security contracts, never by counting dots or Base64url-decoding.

Specifically, for **ID tokens**, never assume RFC 7009 revokes them like access tokens. ID tokens serve OIDC clients; if leaked alongside cookies or access tokens, target the actual affected artifacts and linked sessions.

## 3. Token path and where revocation must be enforced

~~~mermaid
flowchart LR
    U["User / Admin"]
    C["Client: orders-web"]
    AS["Authorization Server"]
    API["Orders Resource Server"]
    STATE[("Token / grant / revocation state")]
    DB[("Orders + ACL")]

    U -->|"Report / request permission removal"| AS
    C -->|"Revoke refresh token (if authorized)"| AS
    AS -->|"Record revoke state"| STATE
    AS -->|"Issue tokens only if grant valid"| C
    C -->|"Bearer access token"| API
    API -->|"JWT verifier or introspection"| STATE
    API -->|"Scope + order permissions"| DB
~~~

In practice, the API may not read the same database directly as the AS. It may:

- **Introspect opaque tokens** against the AS over a trusted channel.
- **Self-verify JWTs** and consult a supplementary denylist/token-state/grant-state store.
- **Receive revocation signals** via synchronized caches, event buses, or dedicated back-channel mechanisms.
- **Accept tokens until expiry** if the architecture lacks early blocking; this must be documented as an **explicit known limit**, never described as immediate revocation.

**Separate AS decisions from API enforcement:** the AS stopping new token issuance does not erase an already-issued JWT access token from an attacker's memory. Only the component inspecting live API requests can reject that access token.

## 4. Assessing urgency and blast radius

Not every incident requires logging out all users; nor can every short-lived token be ignored. Suggested triage table:

| Signal | Must verify | Typical containment action |
|---|---|---|
| `orders:read` access token exposed in restricted internal logs | Who viewed the logs? Token still valid? Do APIs check revocation? | Lock down logs, block token at API if supported; audit requests in risk window |
| Refresh token appears in third-party error reports | Who has access? Which token family and rotation state? | Revoke refresh token/family or grant per policy; check issued access tokens |
| Token with export/delete scopes or admin rights leaked | Scope, audience, tenant, validity, recent actions | Prioritize early blocking, audit sensitive APIs, isolate client/grant if needed |
| Suspected compromised user device | Session cookies, refresh tokens, DPoP keys, malware still present? | Terminate related sessions, revoke grants/tokens, force re-login on trusted device |
| Multiple clients/tokens show simultaneous anomalies | Exposed secret, signing key, JWKS, or issuance environment? | Widen investigation, rotate credentials/keys per scenario, halt bad issuance |
| Refresh token reuse seen across two close requests | Benign concurrent refresh/race condition? | Temporarily isolate family per policy, check request correlation; avoid blaming attackers without proof |

Determine **blast radius** from:

- **Token purpose and audience:** which APIs accept it; API A tokens must not work at API B.
- **Scope and resource permissions:** `orders:read`, `orders:export`, tenant admin; APIs still require ACLs/object-level authorization.
- **Subject/client/tenant:** user-delegated grant vs. service `client_credentials`.
- **TTL and state:** `iat`, `nbf`, `exp`, refresh token family, last use, and revocation propagation.
- **Token style:** stateful opaque vs. self-verified JWT; presence of denylists/bindings.
- **Suspected leak vector:** raw token copied, private key/device lost too, or only claim contents read.
- **User impact:** account count, systems, actions executed, and reporting duties under applicable policies/laws.

A JWS token leaking its *decoded payload* does not mean the viewer gained the **full bearer token string**. However, publishing the full compact JWT string is an actionable replayable credential leak even when the payload holds no secrets.

## 5. Playbook upon detecting suspected token exposure

The sequence below states **operational principles**, not a fixed SLA applicable to every system.

1. **Log the incident:** create an incident ID, UTC detection time, alert source, suspected affected systems/tenants, and owner; never paste raw tokens into tickets.
2. **Preserve evidence:** lock read permissions on token-bearing logs, stop ongoing recording/copying; retain necessary records using forensic procedures and access controls.
3. **Classify credential type:** access/refresh/ID/code/client secret/AS signing key; distinguish JWT, opaque, and sender-constrained.
4. **Determine scope/audience and lifetime:** from **verified metadata** or the AS, never trusting unverified self-decoded strings; correlate client, subject, and grant.
5. **Block immediate usage paths:** revoke token/grant/refresh family, push unexpired access tokens into early API denial where needed, and invalidate sessions/clients per severity.
6. **Prevent re-issuance:** if an RT or client credential leaked, revoking access tokens alone is insufficient; remediate the refresh grant and minting capability.
7. **Verify propagation:** test a revoked test token across the exact APIs/gateways; inspect caches/introspection, lagging nodes, and `401`/`403` results per policy.
8. **Investigate past usage:** audit AS/RS logs using token references, client, scope, audience, tenant, request correlation, and time windows; separate normal logins from anomalies.
9. **Recover safely:** reissue credentials/let users re-authenticate only after fixing the leak vector, updating secrets/keys/storage, and applying MFA/step-up where needed.
10. **Close and improve:** document root cause, actual impact/unknown bounds, containment timing, notification recipients, and preventive regression tests.

**Prioritize containment over prolonged investigation** when risk is severe. Still, never wipe all evidence or take down major production systems without authorization per your organization's incident-response process.

### How to confirm access paths are truly closed

Never stop at "the revoke API returned HTTP 200." Verify all of:

- The AS rejects further refresh attempts on revoked refresh tokens/grants.
- All relevant Resource Servers block the token if policy requires early revocation, including gateways, API instances, and downstream resources.
- Related session cookies/BFF sessions on compromised devices are handled if attackers could use them to mint new tokens.
- Exposed client secrets/private keys are no longer trusted for flows that can reissue tokens.
- In-flight requests, caches, and background workers have documented residual-risk bounds.

## 6. OAuth 2.0 Token Revocation Endpoint — RFC 7009

**RFC 7009** defines the revocation endpoint so clients can ask the AS to revoke tokens. This endpoint operates on **AS-managed tokens**, not business APIs, and does not let arbitrary callers revoke someone else's tokens.

Example of a confidential client revoking its own **refresh token**:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <ENCODED_CLIENT_CREDENTIALS>

token=<REFRESH_TOKEN>&token_type_hint=refresh_token
~~~

Explanation:

- Send via **HTTP POST over HTTPS** using form-url-encoding; never place the token in URL queries.
- For confidential clients, the AS authenticates the client via its registered method; public client mechanisms and rights depend on policy.
- `token` is the **token value to revoke**; protect in transit and never log raw requests.
- `token_type_hint=refresh_token` merely helps the AS locate the token faster; **it is a hint**, not proof of token type.
- The AS must verify the client is authorized to revoke that token; never let client A revoke client B's token merely by knowing the token string.

Example success response:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
~~~

Per RFC 7009, the AS may return **HTTP 200 even if the token is already invalid or unknown**, avoiding leaking token existence to callers. Consequently, **`200` does not prove every Resource Server rejects the token**; check server states and propagation timing.

If the AS does not support revoking the submitted token type, it may return `unsupported_token_type` per RFC. If the service fails to process revocation due to operational errors, callers must retry/queue per policy; never treat failed requests as successful revocation.

### Revoking a single token vs. the entire authorization grant?

RFC 7009 includes rules and capabilities affecting **other tokens tied to the same authorization grant**; exact impact depends on the AS, token types, and supported revocation scope. For instance, when revoking a refresh token and the AS supports access token revocation, the AS should invalidate access tokens tied to that grant per RFC rules. Still, **self-verified JWTs at APIs still need a way to learn revocation status**; changing grant records inside the AS database alone is insufficient.

**Do not conflate** these APIs:

- **Token revocation endpoint (RFC 7009):** protocol endpoint for clients to revoke a token.
- **Admin / incident-management revocation:** AS admin UI or API to revoke whole grants, clients, sessions, token families, or account groups; **there is no single universal API** across providers.
- **Logout / session termination:** ending a user session at an app/AS, not automatically synonymous with revoking all issued access tokens.

## 7. Revoking access tokens: opaque and JWT differ

Choose a mechanism based on **how AS/RS check state**, not merely the format name.

| API verification method | How suspected tokens are blocked | Strengths | Limitations / risks |
|---|---|---|---|
| **Opaque token + introspection** | AS marks token inactive; RS introspects and receives `active: false` | Centralized state updates | Introspection caching delays revocation; AS becomes an operational dependency |
| **Self-verified JWT, short TTL** | Wait for `exp` or issue shorter tokens initially | No per-request AS calls | **Does not block unexpired JWT copies immediately** |
| **JWT + token ID denylist** | RS checks revoked `jti`/reference state | Early blocking of specific tokens | Needs storage, distribution, TTLs, and cache/sync safeguards |
| **JWT + grant/session state** | RS rejects if grant/user session is revoked or version/epoch is stale | Can revoke token groups | Higher complexity, broader blast impact; demands clear policies |
| **JWT + online introspection/state lookup** | RS checks state at AS/trusted store | Dynamic control | Latency, availability, rate limits, caching; no longer purely stateless |
| **Sender-constrained token (DPoP/mTLS)** | Blocks copied token alone without key, plus revokes on suspected leak | Cuts replay risk | Still dangerous if both token and private key leak; does not replace revocation |

### For opaque access tokens

The AS can return `active: false` from introspection:

~~~http
POST /introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <AUTHENTICATED_RESOURCE_SERVER>

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

~~~json
{
  "active": false
}
~~~

**The Resource Server must reject `active:false` tokens.** When caching introspection, it may hold a pre-revocation `active:true` entry. Therefore define a **maximum cache TTL**, optionally invalidate caches via trusted events, and measure real **revocation propagation delay**.

### For JWT access tokens

Suppose a signed JWT contains:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read orders:export",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "access-incident-17"
}
~~~

Even after the AS flags `jti` as revoked, **the JWT signature remains valid until `exp`**. If Orders API checks only signature, `iss`, `aud`, and timestamps without **checking revocation state**, it may keep accepting token copies.

Early blocking therefore requires explicit API controls: a token denylist, grant/user session checks, centralized state lookups, or authenticated revocation signals. **Never rotate the entire AS signing key merely to revoke one access token**; that causes widespread disruption and belongs in dedicated signing-key compromise plans.

### Considerations for denylist lookup keys

- For JWT `jti`, namespace by **issuer + token purpose + token identifier** (plus audience/tenant as needed) to prevent ID collisions across issuers or profiles.
- Without a trusted `jti`, compute a **pseudonym via HMAC with a dedicated secret key over the raw token** inside a trusted component; never store raw bearer tokens in logs/denylists.
- Trust `jti` and issuer identity **only after verifying signature and required claims**; never let clients pass arbitrary `jti` values over HTTP to self-report revocation status.
- Retain denylist entries at least through the **full window the token could be accepted** (including policy clock skew if any) to avoid premature eviction.
- To revoke by grant/session, tokens must carry or map to a **trusted grant reference**; never fabricate missing claims.

## 8. Revocation latency is a measurable security requirement

Suppose policy mandates that an exposed access token stops being accepted within **30 seconds** after revocation takes effect. Recording state at the AS alone is insufficient; trace the full path:

~~~text
T_revoke_request
    -> T_AS_persisted
    -> T_event_published
    -> T_RS_cache_invalidated / introspection refreshed
    -> T_first_rejection_at_each_API_instance
~~~

**Revocation propagation delay** should be measured from **when revocation status takes effect** until **every relevant receiving point** stops accepting the token. Test gateways, caches, multiple nodes, geographic regions, background workers, and downstream services.

For instance, a 60-second introspection cache TTL makes a 30-second SLA **unachievable** absent reliable invalidation or alternative blocking. Design options:

- Keep cache TTLs below the target SLA, factoring in network lag, sync, clock skew, and errors.
- Push revocation events to gateways/RSs with node acknowledgment and fallback mechanisms.
- Use online lookups for sensitive endpoints, or push high-risk export/delete tokens to a hot denylist.
- **Intentional fail-closed** when state cannot be verified at high-risk endpoints; weigh availability, disruption, and recovery options.
- Keep token TTLs short enough per threat model to bound residual risk where early blocking is unsupported.

**There is no universal "best TTL."** Evaluate policies based on token privileges, API load, request frequency, AS/RS capacity, and abuse impact.

## 9. Exposed refresh tokens: shutting down token re-issuance

A refresh token can be riskier than a short-lived access token because it lets clients fetch **new access tokens** without user re-interaction, within grant/policy and client-auth limits.

Address all of these concurrently:

1. **Revoke the current refresh token** and check whether rotation/token families apply.
2. **Invalidate the associated family or authorization grant** per policy if reuse/hijacking indicators appear; do not block only one already-spent token.
3. **Reject refreshes at the token endpoint** for revoked tokens, invalidated grants, or mismatched clients.
4. **Audit access tokens minted from the refresh** and block them early if API/AS support it or risk demands it.
5. **Check client credentials and user sessions:** if attackers can keep logging in/re-granting or extracting tokens from devices, revoking an RT alone will not stop re-entry.
6. **Assess user impact:** force re-authentication on trusted clients/devices if needed, and never use a suspected compromised session to authorize recovery steps.

### Refresh token rotation and reuse detection

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate client
    participant AS as Authorization Server
    participant A as Holder of copied RT1

    C->>AS: Refresh using RT1
    AS->>AS: Validate RT1 and invalidate RT1
    AS-->>C: New access token + RT2
    A->>AS: Attempt to reuse RT1
    AS->>AS: Detect reuse on token family
    AS-->>A: invalid_grant
    AS->>AS: Optionally revoke whole family/grant per policy
~~~

**Distinguish true replay from race conditions.** Two valid concurrent refresh calls can submit RT1 if a client lacks synchronization. The AS needs safe handling combining logs/timing/client context, while never letting attackers exploit a "grace period" to sustain unauthorized access.

For **public clients**, modern OAuth security recommendations require protecting refresh tokens from replay via **rotation or sender-constrained refresh tokens** depending on context. For confidential clients, the AS must still authenticate clients on request and bind refresh tokens to the issued client.

### Is revoking the RT enough?

Not necessarily. For example:

- The RT is blocked, yet **access token AT2 issued prior to revocation remains unexpired**.
- The user still holds an **AS session or app session** on a malware-infected device capable of starting a fresh authorization flow.
- Exposed client credentials let attackers fetch service tokens via `client_credentials`, independent of RTs.
- APIs still cache `active:true` for opaque tokens or ignore JWT denylists.

Incident playbooks must check **every path capable of minting or exercising privileges**, never assuming a single "Revoke" button ends everything.

## 10. Logout, passwords, consent, and revocation are not synonymous

| Action | Typical direct effect | Must not be assumed |
|---|---|---|
| **App logout** | Destroys app session/cookie or local cache | AS automatically revokes all issued ATs/RTs |
| **AS/SSO logout** | Ends login session at the AS | All JWT access tokens on APIs immediately stop working |
| **Password change/reset** | Updates credential for future logins | All old sessions, refresh tokens, and access tokens are revoked |
| **Consent withdrawal / grant revocation** | Blocks future use of the grant per policy | Offline APIs immediately know every token's new status |
| **Revoke refresh token** | Stops using that token to refresh (and linked tokens depending on AS) | All previously issued access tokens are blocked instantly |
| **Revoke access token** | Blocks the specific credential if the RS observes it | Other credentials and the underlying grant are invalidated |
| **Disable client / rotate client secret** | Stops client from authenticating with old credentials at AS | APIs immediately reject all unexpired ATs |
| **`exp` passes** | Token fails time validation | All copies of the token were erased from devices/logs |

If an incident stems from account takeover, an organization may **revoke all of the user's refresh grants, terminate affected sessions, require reauthentication, and block unexpired access tokens**. Yet that is a **specific AS/IdP policy/workflow**, not an automatic side effect of changing a password.

Never use **ID tokens** as API access tokens, nor trust `sub` from an unverified ID token to trigger revocations. In OIDC, clients must apply proper ID token validation and logout protocols where used; OAuth token revocation remains a distinct concern.

## 11. Suspected key or client credential leaks: scope can exceed one token

### Exposed confidential client secret or private key

An attacker can impersonate the client at the token endpoint using its registered auth method, especially for `client_credentials` or active grants/codes/RTs. Consider:

- Disable/rotate the suspected credential at the AS with cutover coordination for legitimate apps.
- Audit tokens issued by the AS for that client during the exposure window by subject, audience, scope, grant type, and device.
- Revoke affected grants/refresh tokens/ATs as needed, rather than rotating the client secret while ignoring minted tokens.
- Inspect leak sources (secret managers, CI/CD logs, container images, repos, hosts); restrict permissions and audit credential usage.
- For `private_key_jwt`, stop trusting the corresponding public key once private key compromise is confirmed, deploy new keys, and enforce `jti` anti-replay on assertions.

### Suspected compromise of Authorization Server JWT signing keys

This is **fundamentally different from a single bearer token leak**. Attackers can mint forged tokens with valid-looking signatures while holding the private signing key and verifiers still trust the public key.

Trigger an issuer-level incident response:

1. Scope the key/`kid`, issuer/audience footprint, exposure timeline, and verifiers trusting the key.
2. Stop signing with the suspected key, mint and publish new trusted keys; coordinate cutover to avoid uncontrolled outages.
3. Evict the compromised key from trust sets per urgency, checking JWKS caches and lagging Resource Servers.
4. Invalidate/re-status affected tokens per policy, checking for forgery and grant/client compromise.
5. Audit signing/issuance operations, HSM/secret store access, and JWKS publishing pipelines.

**Never treat a signing-key leak by merely calling RFC 7009 on one access token**, because attackers can continue minting new forged tokens until verifiers stop trusting the compromised key.

## 12. API token checks after an incident is recorded

For revocation to take effect, **the Resource Server must actually enforce denial**. For example, the orders API receives:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer <ACCESS_TOKEN>
~~~

Layers to enforce:

1. **Check token purpose:** confirm it is a profile-compliant access token, not an ID token, refresh token, or client assertion.
2. **Validate token:** for JWT, check signature/algorithm/issuer/audience/timestamps; for opaque, query introspection/trusted state.
3. **Check revocation:** `jti`/token reference/grant state/session version or `active:false` per architecture. Checking only JWT signature without state lookup **cannot detect revocation**.
4. **Check sender constraints** if bound via DPoP/mTLS; never degrade a bound token to plain bearer by skipping proofs.
5. **Check scope:** `orders:read` does not imply `orders:export`; policies may change post-issuance.
6. **Check resource permissions:** do user/service, tenant, and ACL allow reading `order 123` at request time?
7. **Safe audit logging:** log `REVOKED_TOKEN` distinctly from `EXPIRED_TOKEN` or `INSUFFICIENT_SCOPE`; never log raw tokens.

~~~text
authenticateApiRequest(request):
    rawAccessToken = extractConfiguredAccessToken(request)
    verified = validateSignatureOrIntrospectionAndClaims(
        rawAccessToken,
        expectedIssuer,
        expectedAudience,
        expectedPurpose = ACCESS_TOKEN
    )
    if verified invalid: reject 401

    if tokenIsRevoked(verified.tokenRef, verified.grantRef):
        reject 401 // invalid_token; do not proceed to authorization

    if verified.isSenderConstrained:
        verifyKeyPossessionForThisRequestOrReject()

    if not hasExactScope(verified.scopes, "orders:read"):
        reject 403

    if not policyMayReadOrder(verified.subject, orderId, tenant):
        reject 403 or 404 according to policy

    return requestedData
~~~

This is pseudocode, not a drop-in implementation. **Never trust an unverified `jti`** to skip or apply state checks. Revocation sources must be governed by trusted infrastructure; clients must never self-assert `revoked=false` or `active=true`.

## 13. Java 17: policy-driven revocation checking model

Illustrative enforcement layer running **after** the access token verifier has completed cryptographic/issuer/audience/time/type checks. The goal is clarifying how **revocation decisions** integrate into API handling, not hand-rolling a JWT library.

~~~java
import java.time.Instant;
import java.util.Set;

public final class RevocationAwareAuthorization {
    private RevocationAwareAuthorization() {}

    // This record must come solely from a trusted token verifier.
    public record VerifiedAccess(
            String issuer,
            String audience,
            String tokenReference,
            String grantReference,
            String subject,
            Set<String> scopes,
            Instant expiresAt
    ) {}

    public enum RevocationStatus {
        ACTIVE,
        REVOKED,
        UNKNOWN // e.g., state store unreachable
    }

    public interface RevocationStatusService {
        RevocationStatus check(VerifiedAccess token);
    }

    public interface OrderPolicy {
        boolean canRead(String subject, String orderId);
    }

    public enum Decision {
        ALLOW,
        INVALID_TOKEN,
        INSUFFICIENT_SCOPE,
        FORBIDDEN
    }

    public static Decision checkSensitiveOrder(
            VerifiedAccess access,
            String orderId,
            RevocationStatusService revocation,
            OrderPolicy orderPolicy,
            Instant now
    ) {
        // Defense-in-depth; upstream verifier must still check
        // token type, signature/issuer/audience, and sender constraint.
        if (!"https://auth.example.test".equals(access.issuer())
                || !"https://orders-api.example.test"
                        .equals(access.audience())
                || !access.expiresAt().isAfter(now)) {
            return Decision.INVALID_TOKEN;
        }

        RevocationStatus status = revocation.check(access);

        // Policy for sensitive endpoints: fail-closed when revocation
        // status is unknown. Other endpoints may follow different SLAs.
        if (status != RevocationStatus.ACTIVE) {
            return Decision.INVALID_TOKEN;
        }

        if (!access.scopes().contains("orders:read")) {
            return Decision.INSUFFICIENT_SCOPE;
        }

        if (!orderPolicy.canRead(access.subject(), orderId)) {
            return Decision.FORBIDDEN;
        }

        return Decision.ALLOW;
    }
}
~~~

Mandatory limitations to understand accurately:

- `VerifiedAccess` is strictly a **verified contract**. Never construct it from Base64url-decoded JWT strings or client-supplied input. Trusted middleware/verifiers must execute JWS/JWE/opaque validation, purpose, issuer, audience, and timestamp checks.
- `tokenReference`/`grantReference` are not raw bearer tokens. The status service must authenticate sources and return `ACTIVE`/`REVOKED`/`UNKNOWN`, never trusting client assertions.
- The snippet applies **fail-closed** on `UNKNOWN` for sensitive endpoints. Real systems need operational handling when state stores fail: timeouts, retries, circuit breakers, safe cache TTLs, metrics, and proper alerts; never silently convert `UNKNOWN` to `ACTIVE`.
- If verifiers handle multiple audiences, apply standard audience-list policies; comparing a single string represents only one specific API setup.
- This function omits tenant checks, export rights, rate limits, and DPoP/mTLS proofs; implement those layers at appropriate points.
- Returning `INVALID_TOKEN` does not itself construct an HTTP response; APIs map it to `401` with a Bearer challenge where applicable, whereas missing scope usually yields `403`.

Do not deploy this snippet alone as a **complete revocation system**: AS state updates, RS distribution, auditing, error handling, and race conditions remain full-system responsibilities.

## 14. Incident timeline: revoked yet still temporarily usable

Suppose `orders-web` holds JWT access token **AT1** issued at **10:00 UTC**, expiring at **10:15 UTC**, with scopes `orders:read orders:export`. The client also holds refresh token **RT1**.

| Time UTC | Event | Notable state |
|---|---|---|
| **10:00** | AS issues AT1 and RT1 per valid grant | AT1 valid for 15 minutes |
| **10:04** | Copy of AT1 and RT1 suspected in third-party logs | Unclear if attacker used them yet, but exposure risk exists |
| **10:05** | Security team confirms exposure scope, isolates logs, opens incident | Token is not yet blocked |
| **10:06:00** | AS revokes RT1/grant, adds AT1 to denylist | RT1 can no longer refresh; block state persisted at AS |
| **10:06:10** | Gateway A receives denylist update | AT1 requests at Gateway A begin failing |
| **10:06:25** | Resource Server B uses stale cache or has not received event | AT1 **may still be accepted** at B without extra checks |
| **10:06:40** | Resource Server B receives state and begins rejecting AT1 | Only now is blocking evidenced at B |
| **10:15** | AT1 passes `exp` | JWT expires even if early-block checks missed revocation |

If policy demands all RSs reject within **30 seconds** of **10:06:00**, the example **misses the target** because B only starts rejecting at **10:06:40**. This illustrates measuring from **revocation effective time to rejection at every receiving point**, not from when an operator clicks a button until the AS returns `200`.

### An incident with an open re-issuance path

Suppose an attacker holds an active web session on a malware-infected device. Even after RT1 is revoked, they can try starting a new authorization flow via that session unless the AS/app terminates related sessions. Thus when the leak stems from a **compromised device/session**, containment may require **revoking grants + terminating sessions + requiring re-authentication on a clean device**, not merely revoking a token family.

### With opaque tokens

If AT1 is opaque and every API introspects at the AS per request, blocking after `active:false` can be fast. Yet if APIs cache `active:true` for 60 seconds, similar lag arises. **Token format alone never promises real-time revocation.**

## 15. Detecting replay, verifying impact, and preserving evidence

After containment, investigate **whether tokens were used without authorization** using evidence from trusted components, never trusting clients.

### Data sources to correlate

| Source | Useful data | Limitations |
|---|---|---|
| AS token issuance/refresh/revocation audit | Client ID, grant ref, token ref/family, scope, audience, time, outcome | Misses API usage when JWTs are validated offline |
| RS/Gateway authorization audit | Pseudonymous token reference, route template, `ALLOW/DENY`, reason, tenant, request ID | Avoid leaking raw tokens/PII; audit coverage may have gaps |
| Introspection/denylist access logs | Token state, cache hits, node, enforcement lag | May not log every request; caching can mask activity |
| Refresh rotation/reuse alerts | Token family, refresh counts, reuse signals | Must separate legitimate concurrent races |
| IAM/endpoint telemetry | Device/session, credential changes, malware indicators | May not definitively identify API actions |
| Data-plane audit | Records read/modified/deleted/exported, counts, and tenants | Must align with object policies and permissions at the time |

**Never log raw** `Authorization` headers, full access/refresh/ID tokens, client secrets, private keys, authorization codes, PKCE verifiers, or session cookies into SIEM/tickets. Use AS-issued `token_ref` or policy-compliant HMAC pseudonyms over trusted data, and enforce who can view linked data.

### Signals worth alerting on

- `REFRESH_REUSE_DETECTED` on a rotated token family.
- `ACCESS_AFTER_REVOKE`: API `ALLOW` after revocation effective time plus allowed lag threshold.
- Sudden spike in `INVALID_AUDIENCE`, tokens hitting unintended APIs.
- A token reference showing request spikes or off-pattern access to sensitive endpoints.
- Repeated `INVALID_TOKEN` or `REVOKED_TOKEN` calls following a revocation response.
- Resource Servers/gateways failing to receive revocation events or holding stale introspection caches past TTL.
- Client secrets/private keys used from unauthorized environments or abnormal token issuance surges.

Alerts are not automatic proof of malice/attack; check misconfigurations, retries, queues, and clock synchronization. **Audits must distinguish "token suspected exposed," "revoked at AS," and "rejected by API."**

## 16. Testing revocation plans before an incident hits

A revocation mechanism is trustworthy only when **real behavior** at the AS and APIs has been tested.

| Test case | Test action | Expected result |
|---|---|---|
| **T1 — Revoke RT** | Revoke valid refresh token | Can no longer refresh; AS returns appropriate grant error on subsequent use |
| **T2 — Revoke non-existent token** | Send invalid string to RFC 7009 endpoint with valid auth | Response avoids leaking token existence per spec; grants no new rights |
| **T3 — Cross-client revocation** | Client B attempts to revoke A's token | AS blocks B from affecting A's tokens |
| **T4 — Unexpired JWT access token** | Revoke AT then test across all RSs/gateways | If policy mandates early blocking, all RSs reject within SLA |
| **T5 — Opaque introspection** | Mark inactive, call API | Introspection returns `active:false` and API rejects after allowed propagation |
| **T6 — Stale cache** | Warm `active:true` cache before revocation | API never exceeds allowed delay; cache invalidation works |
| **T7 — Token family reuse** | Refresh RT1 → RT2, then retry RT1 | AS detects reuse and processes family per policy |
| **T8 — Concurrent refresh** | Two valid requests send RT1 nearly simultaneously | Prevents infinite reuse paths; minimizes false positives per design |
| **T9 — Scope-sensitive endpoint** | Present suspected exposed token at export/delete API | Early-blocking mechanism applies per risk policy |
| **T10 — User session persists** | Revoke RT while app/AS session stays alive | Tests whether sessions terminate when policy requires |
| **T11 — Sender constraint** | Steal only DPoP/mTLS-bound access token without key | API rejects requests lacking proof/certificate |
| **T12 — Key also compromised** | Simulate both token and proof key exposed in staging | Revocation/binding remediation stops continued access |
| **T13 — Denylist state store unavailable** | Disable state service on sensitive API | Fails closed and surfaces errors as designed; never silently allows |
| **T14 — Multi-region propagation** | Revoke in one region, probe across all regions | Propagation is measured and lagging nodes detected |
| **T15 — Secret compromise** | Revoke client credentials and attempt new issuance | Old secrets/keys stop authenticating; old tokens handled per policy |
| **T16 — Audit privacy** | Trigger revocations/denials in test environment | Logs show token refs/reasons, zero raw credentials |

Always **test with safe dummy credentials in staging**, never probing suspected live tokens in production outside approved investigative procedures. In real incidents, verify via authorized logs/state and probes designed not to leak tokens.

## 17. Operations and communication plan for broad revocations

Revoking all grants or terminating many sessions can cause mass errors for legitimate users. Plans must account for:

1. **Decision owners:** who is authorized to revoke tokens, grants, clients, or signing keys; emergency approval paths and audit trails.
2. **Impact scope:** how many users, clients, APIs, tenants, and background jobs; are safe rollbacks possible and what must never roll back?
3. **User experience:** how apps handle `401 invalid_token`, guiding re-login without infinite refresh loops or OAuth redirect storms.
4. **Appropriate notifications:** clearly explain re-login needs, potentially affected accounts/data, required actions, and support channels; never email or ticket tokens.
5. **Cross-team sync:** identity/IAM, security, app, API/gateway, SRE, and data owners understand current enforcement status.
6. **Credential recovery:** reissue only after fixing the leak vector; if devices or backends remain compromised, new tokens will be stolen too.
7. **Post-incident review:** measure detection → AS revoke → RS rejection timings, alert precision/recall, missed events, audit coverage, and availability impact.

Never ask users to **provide passwords or paste tokens to verify an incident**. Support workflows should use official security portals and safe reference identifiers.

## 18. Technical checklist: revoking after suspected token exposure

1. **Identify affected credentials:** access, refresh, ID, code, client credential, or signing key; JWT vs. opaque is only a format.
2. **Scope the impact:** issuer, audience, client, subject, scope, tenant, grant, timeframe, token count, and exposed storage paths.
3. **Prioritize containment:** stop ongoing leaks, preserve required evidence, and revoke tokens/grants/token families per policy.
4. **Use RFC 7009 in its proper role:** token revocation endpoint over TLS with client auth and ownership checks; HTTP 200 does not prove RS synchronization.
5. **Block re-issuance:** invalidate refresh grants/families and affected client credentials or sessions when the incident demands it.
6. **Actually block access tokens at APIs:** opaque introspection, JWT denylist/grant-state, or equivalent; never assume JWT signatures express revocation state.
7. **Track propagation:** establish effective times, cache TTLs, node/region rollout, maximum acceptable lag, and fail-closed conditions.
8. **Respect token purpose and audience:** APIs accept only their own access tokens, never ID tokens or RTs.
9. **Protect DPoP/mTLS:** if only the token was copied, verify key binding; if keys leaked too, revoke and replace keys.
10. **Do not confuse logout with revocation:** handle user/app/AS sessions separately when required.
11. **Do not rotate signing keys for single-token leaks:** reserve key rotation for compromised signing keys or broad token compromise per issuer procedures.
12. **Audit safely:** record token references, grants/clients, decisions/reasons/times, never raw tokens/secrets.
13. **Confirm enforcement at execution points:** AS rejects refreshes; RS rejects tokens per policy; never stop at the revoke response.
14. **Retest post-incident:** rotation/replay, caching, multi-region, BOLA/scope, logging, and user reauthentication.
15. **Document residual limits:** if instant JWT revocation is unsupported, state the maximum exposure window and improvement plan clearly.

**Conclusion:** when bearer token exposure is suspected, "revocation" carries security value only when **token usage paths at Resource Servers are blocked** while **new token issuance paths at the AS can no longer be abused**. Sound designs separate access/refresh/grant/session lifecycles, apply RFC 7009 or proper admin controls, account for self-verified JWTs and introspection caches, and verify revocation latency with real evidence — never assuming logout or an HTTP 200 response invalidates every token copy.

### References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token semantics and related threats.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation requests and revocation endpoint behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking `active` status and token properties via the AS.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protections for refresh tokens, rotation, and OAuth security.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, issuer/audience/claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation and preventing token confusion.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof mechanisms.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding tokens to certificates.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): token management and mitigating OAuth threats.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security logging, credential protection, and investigative evidence.
