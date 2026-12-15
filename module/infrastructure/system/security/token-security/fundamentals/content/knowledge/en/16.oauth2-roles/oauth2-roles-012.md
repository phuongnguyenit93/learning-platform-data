# Revocation endpoint

A user signs into an invoice management app and authorizes it to read invoices through the Invoice API. Later, the user selects **Disconnect app**. The app deletes the access token and refresh token from its own memory. Does that guarantee old tokens can no longer be used at the Authorization Server and Resource Server?

**No.** Deleting tokens client-side removes only **one copy**. Tokens may have been stolen, stored on another device, or still reside in another app instance's memory. In OAuth 2.0, the client can ask the **Authorization Server (AS) to revoke tokens** via the **token revocation endpoint**, often shortened to the **revoke endpoint**, under **RFC 7009**. Successful revocation by the AS can stop a **refresh token** from minting new access tokens; whether an existing access token is rejected **immediately** by the Resource Server (RS) depends on AS policy and how the RS validates tokens.

This is a key point of the **OAuth2 roles** chapter in **Security Token Security Fundamentals**: **the client submits the revocation request, the AS holds authority to process it, and the RS must enforce token status according to the system's designed mechanism**. The revocation endpoint does not replace verifying signatures, `iss`, `aud`, `exp`, `scope`, per-resource authorization, or defenses against token theft and replay.

## 1. Where does the revocation endpoint sit among OAuth 2.0 roles?

In OAuth 2.0, token-related requests travel to different components. Never confuse "sending a bearer token to an API" with "submitting a token for revocation".

| Role | Primary duty | Relationship to revocation |
|---|---|---|
| **Resource Owner** | User/principal able to authorize clients per appropriate flow | Can trigger disconnecting or revoking access via system-provided UI |
| **Client** | Application using grants/tokens to call APIs | Sends **revocation request** to AS while clearing its local token/session state |
| **Authorization Server (AS)** | Authenticates clients, issues tokens, manages grants and token state | **Receives/controls revocation**, deciding which related tokens/grants to invalidate |
| **Resource Server (RS)** | Accepts access tokens to protect APIs | **Rejects access tokens** when expired, inactive, or blocked per RS policy |
| **Identity Provider / OIDC Provider** | Provides authentication and OIDC features | May co-locate with AS; has separate logout/SSO mechanisms not synonymous with RFC 7009 |

General flow example:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Expense App (OAuth client)
    participant AS as Authorization Server
    participant RS as Invoice API (Resource Server)
    U->>C: Disconnects account
    C->>AS: POST /oauth2/revoke, token=refresh_token
    AS->>AS: Verifies client, binding, token, and grant policy
    AS->>AS: Revokes refresh token/grant/related tokens
    AS-->>C: HTTP 200 (does not confirm token was ever active)
    C->>C: Clears local tokens and app session
    C->>RS: If old access token is still sent
    RS->>RS: Checks exp, audience, scope, and status per policy
    RS-->>C: 401 if access token blocked/expired; otherwise may still be accepted
~~~

**Reading the diagram accurately:** Returning `200` from `/revoke` means the revocation request was processed successfully per endpoint contract. It **is not an oracle testing whether the token ever existed or was issued**, nor does it automatically prove every access token copy was rejected by all RSs within the same millisecond.

### Is "Revoke" an OAuth role?

No. **OAuth roles** are resource owner, client, authorization server, and resource server. The **revocation endpoint** is **an interface exposed by the AS** so clients can request token revocation per RFC 7009. Covering it in the "OAuth2 roles" chapter clarifies **who bears responsibility** during revocation rather than inventing a fifth role named "Revoker".

## 2. Basic HTTP contract per RFC 7009

RFC 7009 standardizes **OAuth 2.0 Token Revocation**. This endpoint is published/configured by the AS for clients; **there is no mandatory fixed path**. It might be `/oauth2/revoke`, `/connect/revocation`, or another path depending on the AS.

The revocation endpoint address may be advertised in **Authorization Server Metadata (RFC 8414)** under `revocation_endpoint` when the AS publishes metadata. Clients should load configurations from trusted AS sources rather than constructing URLs from emails or raw HTTP inputs.

### Standard request

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<redacted-refresh-token>&token_type_hint=refresh_token
~~~

Key properties:

- **Method:** HTTP `POST` over properly verified **HTTPS/TLS**.
- **Content type:** `application/x-www-form-urlencoded` for parameters per RFC.
- **`token`:** **required** parameter holding the token value the client wishes to revoke. This is a sensitive credential; transmit safely and never put it in URLs.
- **`token_type_hint`:** **optional** parameter hinting at token type to help the AS locate it efficiently, typically `access_token` or `refresh_token`.
- **Client authentication:** confidential clients must authenticate to the AS using their registered method. Public clients cannot pretend to hold backend-grade client secrets; the AS applies client-type-appropriate identification/binding.
- **Token ownership/client binding:** the AS must verify the token belongs to the client/grant authorized for the request per security contract, never letting client A arbitrarily revoke client B's tokens.

**Never send refresh tokens to a Resource Server as bearer tokens.** Refresh tokens belong at the AS token/revocation endpoints; resource APIs receive **access tokens intended for that API** and validate them per token profile.

### `token_type_hint` is only a hint, not proof

~~~text
token=<R1-redacted>&token_type_hint=refresh_token
~~~

`token_type_hint` neither verifies that R1 is a refresh token nor grants caller permissions. The AS must determine the true token via trusted state or identifiers. If the hint is wrong yet the token matches another supported type, the AS handles lookup per RFC rules, **never** using the hint as an excuse to skip client/binding checks.

In implementation design, avoid returning errors disclosing "this token is actually user X's access token". A stolen token could be abused to probe the system if the endpoint reveals excessive state.

### Typical response

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
Content-Length: 0
~~~

Per **RFC 7009**, the AS returns **HTTP 200** upon successfully processing a revocation request, **even if the submitted token is invalid or nonexistent**, provided authentication/authorization and other conditions pass. This prevents abusing the revoke endpoint as an "active token scanner".

A `200` revocation response **needs to return no new tokens**. Setting `Cache-Control: no-store` and keeping sensitive requests/responses out of logs is essential when handling credentials. **Never** return JSON like `{"revoked": true, "was_active": true}` just so callers can probe individual token states.

## 3. Why does a nonexistent token also return 200?

Suppose an attacker sends a random string:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <valid-client-auth-redacted>
Content-Type: application/x-www-form-urlencoded

token=never-issued-random-string&token_type_hint=access_token
~~~

If the AS returned:

~~~text
200 -> token once existed
404 -> token never existed
409 -> token already revoked
~~~

the endpoint becomes a **token status oracle**, leaking unnecessary details to callers. RFC 7009 requires a uniform success response even for invalid tokens. To **check whether a token is active**, an RS uses mechanisms like **introspection (RFC 7662)** with strict access controls, never `POST /revoke` probing.

### Yet 200 does not mean every error is ignored

Distinguish:

| Situation | Appropriate semantics |
|---|---|
| Valid client submits a token within permitted scope; AS revokes successfully | **HTTP 200** |
| Valid client submits a **nonexistent/already-revoked** token in a valid request | **HTTP 200**, revealing no prior active state |
| Missing `token` parameter or malformed request | Request error per OAuth/HTTP contract; not a successful revocation |
| Confidential client fails authentication | **Client authentication** error, e.g., `invalid_client` per OAuth; never return 200 to mask bad credentials |
| Request violates client/token binding rights | Reject appropriately; avoid disclosing whom the token belongs to |
| AS does not support revoking a **specific valid token type** | May return `unsupported_token_type` per RFC 7009 |
| Endpoint temporarily unable to process | Appropriate availability error; client must not assume token was revoked |

**General rule:** Concealing token existence/validity **does not** mean skipping client authentication or token ownership policies.

### `unsupported_token_type` error

RFC 7009 defines `unsupported_token_type` when the AS does not support revoking a **specific token type**—for example, supporting refresh token revocation while disallowing access token revocation:

~~~http
HTTP/1.1 400 Bad Request
Cache-Control: no-store
Content-Type: application/json

{"error":"unsupported_token_type"}
~~~

Never use this error as an oracle revealing whether a token is active or belongs to another client. Return protocol-compliant errors without inventing custom error variants that alter RFC semantics.

## 4. Revoke access token, refresh token, or the entire grant?

**The `token` parameter accepts one specific token**, yet the **effective blast radius of revocation** can extend further depending on AS policy and standards.

| Submitted token | Direct effect | Effect on related tokens/grants |
|---|---|---|
| **Refresh token** | Blocks that refresh token from further exchanges | Per RFC 7009, the AS **should** invalidate access tokens tied to the same authorization grant within implementation limits; may terminate grant/refresh family per policy |
| **Access token** | Requests AS invalidate that access token if supported | AS **may** revoke associated refresh tokens per policy; not mandatory by default |
| **Already revoked/expired token** | Grants no new permissions; never revives token | Response is still normally 200 if request is valid |
| **Token from another grant** | Must not expand via an unauthorized client | AS checks client binding and revocation scope policy |

Note: **"The AS should revoke access tokens when a refresh token is revoked"** and **"Every RS instantly stops accepting the access token"** are two separate statements. With offline-verified JWTs, the AS may mark the grant revoked, yet RSs lacking live state checks will keep accepting the JWT until `exp`. Systems must **design actual state propagation/checking** if immediate invalidation is required.

### Two common interpretations

~~~text
Case 1: Client revokes R1 (refresh token)
  -> AS blocks exchanging R1 for new access tokens.
  -> Per policy, AS also invalidates access tokens of the grant.
  -> RS learns access token is invalid only if appropriate state checks exist.

Case 2: Client revokes A1 (access token)
  -> AS blocks A1 (if this access token type supports revocation).
  -> R1 may remain usable or also be revoked, depending on policy.
  -> Does not automatically mean full account logout.
~~~

With **refresh token rotation**, a grant can be modeled as a **refresh token family**. Disconnecting an app needs a clear policy: revoke only the current token, revoke the session's **family**, or revoke **all families** for the principal? These scope levels are not identical.

### Never use `scope` to authorize revoking another client's tokens

Scopes like `invoice:read` or `payments:write` govern access tokens calling resource APIs. They do not grant administrative power to revoke another user's or client's tokens. Whether revocation is permitted depends on **client authentication, token binding, and AS-designed admin/consent rights**—never inferred from an attacker holding a broad-scope token.

## 5. How do JWTs and opaque tokens differ upon revocation?

Token format directly dictates how the **Resource Server learns a token was revoked**.

### 5.1. Opaque/reference access tokens

An opaque access token is typically a string without self-contained claims for the RS. The RS can use **OAuth 2.0 Token Introspection (RFC 7662)**:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "exp": 1800000900
}
~~~

After revocation, the AS can return:

~~~json
{"active": false}
~~~

When the RS receives `active=false` from trusted introspection, it must reject the token. However, if the RS **caches `active=true` results**, a **revocation lag window** remains. Cache duration is a security and performance trade-off that must be documented in policy, especially for sensitive APIs.

### 5.2. Self-verifying JWT access tokens

A JWT access token may contain:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "jti": "A1-123",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

When the AS revokes the token, **an already-issued JWT payload does not change**. The signature remains valid, and `exp` remains in the future. An RS checking only signature, issuer, audience, and expiry **without revocation state awareness** may continue accepting the JWT.

Architectural options to improve responsiveness:

| Approach | When effective at RS? | Trade-offs / limits |
|---|---|---|
| **Short access token TTL** | Token expires naturally near `exp` | Not instant revocation; short TTLs increase token issuance/refresh load |
| **Introspection for access tokens** | Next AS query or cache expiration | Depends on AS availability, latency, and caching |
| **Denylist by `jti`/token ID** | Once RS queries updated state | Requires storing/syncing state until expiry; never trust unverified `jti` |
| **Grant/session version or cutoff time** | When RS checks trusted authority/state source | Needs subject/client/grant mapping, cache, and clock handling |
| **Revocation events to RS/caches** | Once event arrives and processes cleanly | Requires delivery guarantees, out-of-order handling, and resync |
| **Sender-constrained access tokens** | When attacker lacks matching key/cert | Limits stolen token use, though does not revoke already-issued tokens by itself |

**Globally rotating JWT signing keys is not a default way to revoke a single token**: it can break numerous unrelated valid tokens. Emergency key rotation should be reserved for suspected **signing key** compromise or operational mandates.

### 5.3. Revoking exposed tokens is not purely about format

A self-contained JWT can be introspected or checked against a denylist if designed that way. An opaque token can be over-cached or misvalidated. **JWTs are not inherently "unrevocable"; opaque tokens are not automatically "instantly revoked".** The difference lies in **how AS and RS coordinate state** and acceptable revocation latency bounds.

## 6. How does revocation relate to refresh token families and reuse detection?

With refresh token rotation:

~~~text
Grant / family F1:
  R0 (USED) -> R1 (USED) -> R2 (ACTIVE)
~~~

Keep at least three events distinct:

1. **Intentional revocation:** User disconnects, client asks AS to revoke current refresh token/grant.
2. **Reuse detection:** AS receives an **already-used** old token at the **token endpoint to request a new access token**; this indicates potential theft, and the AS may flag the family compromised.
3. **Expired or revoked refresh token:** Token is no longer valid; AS denies renewal.

**Do not conflate them:** Submitting an already-used R0 to the revocation endpoint **is not** a refresh replay; the AS does not automatically mark the family `COMPROMISED` just because a client revokes an already-inactive token. Systems may still log suspicious events per security policy, without breaking the HTTP 200 contract on valid requests.

### Revoking the "current token" vs. revoking the "entire family"

When a client holds R2 and disconnects session F1, safe policy usually ensures **no further tokens are issued for F1**. The AS may persist:

~~~text
family_id = F1
family_status = REVOKED
R2_status = REVOKED
revoked_at = trusted_server_time
reason = USER_DISCONNECTED_CLIENT
~~~

Field names are an **implementation model**, not mandatory OAuth claims. If the AS marks only R2 revoked while another active refresh branch remains outside policy, risk persists. Thus **revocation must match the system's actual grant/family model**.

### Handling races between revoke and refresh

Suppose concurrently:

~~~text
Request A: POST /token    with refresh token R2
Request B: POST /revoke   with refresh token R2
~~~

Without consistent concurrency control, one request may mint R3 while the other revokes R2, leaving **R3 unintentionally active**. Use transactions, locks, CAS, or strong grant-state controls ensuring that **once revocation commits, no descendant refresh token of that grant stays active against policy**. If token issuance finished prior to revocation, AS and RS still handle the issued access token per policy.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Refresh R2 request
    participant B as Revoke R2 request
    participant AS as Authorization Server
    participant DB as Grant/Family Store
    C->>A: Refresh initiated
    C->>B: Disconnect initiated
    A->>AS: POST /token (R2)
    B->>AS: POST /revoke (R2)
    AS->>DB: Serialize/check grant state
    DB->>DB: Single commit order established
    DB-->>AS: Grant REVOKED after revoke
    AS-->>B: HTTP 200
    AS-->>A: Issues no token after revoked state
~~~

This diagram shows the **desired invariant for operations ordered after revocation**, not a promise that a refresh completed before revocation gets "retroactively un-issued" by magic. Workflows must account for access tokens issued before the revoke request ran.

## 7. How do revocation, introspection, logout, and session deletion differ?

A "Sign out" button may involve multiple steps; RFC 7009 standardizes **only one action**.

| Action | Handled where | What it does | What it does not do automatically |
|---|---|---|---|
| **OAuth token revocation (RFC 7009)** | AS revocation endpoint | Asks AS to invalidate token and related tokens/grants per policy | Does not delete cookies/app sessions, nor force offline JWTs to fail immediately at RS |
| **Token introspection (RFC 7662)** | AS introspection endpoint, usually called by RS | Asks if token is `active` and retrieves context | Never revokes a token merely by querying |
| **Local logout** | Client/BFF | Clears session cookies/caches, local tokens, app login state | Never invalidates tokens at the AS |
| **OIDC RP-Initiated Logout** | OpenID Provider per OIDC profile | Ends login session at OP per specified mechanism | Not identical to revoking all OAuth tokens across all clients |
| **Revoking consent/authorization grant** | AS or AS user interface | Withdraws client's granted permissions; may trigger token/grant revocation | Scope and enforcement depend on AS; not just deleting frontend tokens |
| **Sign out all devices** | App/AS/session infrastructure | Terminates multiple sessions/families per account policy | Not automatically performed by one RFC 7009 call unless designed by AS |

### BFF: a sound disconnect flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Browser
    participant B as Backend For Frontend
    participant AS as Authorization Server
    participant RS as Invoice API
    U->>W: Clicks Disconnect
    W->>B: POST /account/disconnect with session + CSRF protection
    B->>B: Verifies user/session and action rights
    B->>AS: POST revocation endpoint, client authentication
    AS-->>B: 200 or error per contract
    B->>B: Clears/updates local grant and session per result/policy
    B-->>W: Clear disconnect status
    Note over RS: Issued access token rejected once RS knows revocation/expiration
~~~

On network errors, the BFF **must not claim "revoked on AS"** without a trustworthy response. It can halt token usage locally at the BFF, record a `revocation_pending` state, and run safe retries per policy. User-facing messaging should distinguish **logged out of the app** from **permissions/tokens revoked at the AS** whenever the two states are out of sync.

### User account and client grants are separate scopes

If a user has:

~~~text
Mobile App:   grant/mobile family Fm
Desktop App:  grant/desktop family Fd
Partner App:  grant/partner family Fp
~~~

Revoking a token in `Fm` does not automatically revoke `Fd` and `Fp`. Keep this clear when designing UI labels like "Disconnect this device", "Sign out everywhere", and "Revoke third-party app access". The AS must know the operation's true scope; never use vague button labels assuming all sessions were terminated.

## 8. Client authentication and protecting the revocation endpoint

### Confidential clients

A backend service can use OAuth client secrets, `private_key_jwt`, or mTLS per AS configuration. When calling revoke, it must be **authenticated**, and the AS must verify the token belongs to the authorized client/grant:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-registered-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<redacted-refresh-token>
~~~

**Never** pass `client_secret` in URL queries, log `Authorization` headers, or store client secrets inside SPAs/mobile apps assuming they stay hidden from device users. With `client_secret_basic`, credentials must be encoded per protocol and sent over HTTPS.

### Public clients

SPAs/native apps are **public clients** when unable to keep shared secrets confidential. The AS must validate per appropriate **registration, grant, and token binding** rules; `client_id` is a public identifier, **not a password**. The revocation endpoint should not reject all public clients merely for lacking Basic Authentication if the AS supports public clients, yet must never treat a self-declared `client_id` as cryptographic proof to manage another client's tokens.

For sender-constrained refresh tokens (DPoP/mTLS, if supported by profile), the AS must verify binding proofs per applicable flow. **Having only a bearer token string** in the request does not legitimize every caller when ownership/binding checks still apply.

### Browser CORS and CSRF

RFC 7009 notes **cross-origin support**; the AS may let browser-based clients call the endpoint via CORS by design. However:

- **CORS is not client authentication** and does not decide whether a token may be revoked.
- A cross-origin `fetch` with `Content-Type: application/x-www-form-urlencoded` can skip preflight if other CORS-safelisted conditions hold; **never rely on preflight as a mandatory security barrier**.
- Never reflect arbitrary `Origin` headers with `Access-Control-Allow-Credentials: true` on endpoints that may process cookies/credentialed requests.
- For BFFs using session cookies, the **BFF** disconnect endpoint needs CSRF defenses/Origin checks per policy. Server-to-AS revoke calls **do not use browser CORS**.
- Reject credentialed requests from untrusted sources via **client/grant binding and token validation**, not solely by comparing `Origin`.

If a revocation request exposes a leaked token, attackers could cause **denial-of-service by forcing revocations** (if the AS honors their requests). Enforce authorization, anti-spoofing on tokens/clients, and rate limiting—without protecting the endpoint by letting one client revoke another's tokens.

## 9. Revoking stolen tokens and curbing replay

Distinguish two risks:

**Stolen access token:** An attacker holding a bearer access token can call the RS within its scope/audience and lifetime. Revoking at the AS can stop access **if the RS knows revoked status**, yet may not block already-executed requests or valid offline JWTs.

**Stolen refresh token:** An attacker can mint new access tokens while the refresh token stays valid and passes client/sender bindings. Revoking the refresh token/grant at the AS blocks new tokens; if rotation catches reuse, the whole family can be blocked per policy.

### Defense layers to combine

| Defense layer | Effect | Does not replace |
|---|---|---|
| **TLS/HTTPS** | Reduces token sniffing in transit | Does not stop XSS/logs/malware |
| **No token logging** | Prevents leaks via APM, traces, proxies, CI | Does not enforce API permissions |
| **Short token TTL** | Caps bearer access token usage window | Does not stop immediate malicious calls |
| **Minimal scope/audience** | Limits targets and actions | Does not enforce per-object permissions |
| **Refresh token rotation/reuse detection** | Curbs session persistence after token copy | Does not block existing access tokens |
| **Sender-constrained tokens (DPoP/mTLS)** | Stolen token string alone usually fails without key/cert | Does not defeat attackers holding keys or running inside client |
| **Revocation/introspection/denylist** | Blocks tokens post-incident per state propagation | Does not undo requests processed before revocation |
| **Resource Server authorization** | Checks `iss`, `aud`, `scope`, tenant, owner, role, business rules | Cannot be replaced by an AS 200 response |
| **Rate limits + fraud monitoring** | Limits abuse/DoS and spots anomalies | Not proof-of-possession |

**`jti` alone does not prevent replay.** A JWT with `jti` used across multiple valid requests during its lifetime is normal for bearer access tokens. Blocking revoked tokens via `jti` requires a **trusted state source and real checks at the RS**, not merely adding the claim.

### Repeated revocations

From the client's view, resending a revocation request for the **same token** is typically **idempotent in final state**: the token stays invalid; RFC 7009 allows returning 200 even if already invalidated. Still, if the first request reached the AS and the response dropped, retrying neither confirms **the exact scope** revoked by the AS nor **must ever revive the grant**.

Clients should:

- Limit retries using backoff and jitter on network/5xx errors or `429` if used.
- Never put tokens in URLs or logs during retries.
- Never interpret `200` as proof the token once existed or that access tokens failed at every RS.
- Never fail open on access when the AS has not confirmed revocation; clear local sessions and track `pending` states cleanly.

## 10. Protecting the endpoint from abuse, token probing, and operational failures

Because the revocation endpoint receives **secret tokens in request bodies**, it needs the protections of a sensitive security endpoint:

1. **Mandatory TLS** with certificate validation; block tokens over plaintext HTTP.
2. **Confidential client authentication** and permission/token-ownership checks where required by AS.
3. **Request size caps**, token length bounds, and processing timeouts to mitigate DoS.
4. **Multi-layer rate limiting**: trusted edge network sources, authenticated AS clients, overall throughput/concurrency; avoid locking out victims via self-declared `client_id`.
5. **Uniform status for nonexistent tokens** per RFC 7009, minimizing timing side-channels that could act as an oracle where feasible.
6. **Never log plaintext tokens**, including bodies, client auth headers, DPoP proofs, or refresh tokens; record only controlled metadata/audit IDs.
7. **Race prevention** between revocation and refresh/token exchange so committed revocations never leave active descendants against policy.
8. **Incident observability**: request counts, client classes, auth errors, revoke successes, affected grants, latency, cache lag, `invalid_grant`, and downstream denials.
9. **Protect the grant database** with transactions, least-privilege access, and auditing; block invalid paths from mass-revoking grants.
10. **Test retries and availability impact**: AS/DB outages must never cause backends to accept known-revoked tokens or skip client validation.

### When the AS is unavailable

If the client receives no reliable response due to a network timeout or HTTP 5xx, possibilities include:

~~~text
A. Request never reached AS      -> token may still be active.
B. AS revoked yet ACK dropped    -> token may already be inactive.
C. AS failed mid-transaction     -> depends on actual commit state.
~~~

The client **cannot infer from a timeout that revocation succeeded**. It should immediately stop using the token locally on disconnect and manage grant retries/status cleanly; avoid overpromising in UI messages. The AS must ensure state idempotency and never emit unintended tokens across retries.

### System observability without leaking secrets

~~~text
GOOD audit fields:
  event = oauth_token_revocation
  client_id = verified_client_id
  token_type = classified_server_side
  grant_id = internal_reference
  result = accepted / rejected_auth / unsupported_type
  request_id = correlation_id
  occurred_at = server_time

NEVER audit:
  token=<raw_refresh_token>
  Authorization: Basic <raw_client_secret>
  access_token=<raw_bearer>
~~~

Even `grant_id` and subject IDs can be sensitive; enforce retention/ACLs and bound metric cardinality. Audits should supply enough data for investigation and security metrics without becoming a secondary token store.

## 11. Designing a revocation service: Java illustration

Applications should **prefer the RFC 7009 endpoint provided by a mature Authorization Server library** instead of writing one from scratch. The following **interface-based Java 17 pseudocode** illustrates core AS-side controls; it is **not a production implementation** and does not replace full error specifications, client authentication, or real DB transactions.

~~~java
interface TokenRevocationService {
    RevocationResult revoke(
        VerifiedOAuthClient client,
        char[] rawToken,
        Optional<String> tokenTypeHint);
}

record VerifiedOAuthClient(String id, boolean confidential) {}

enum RevocationResult {
    ACCEPTED, UNSUPPORTED_TOKEN_TYPE
}

final class IllustrativeRevocationService implements TokenRevocationService {
    private final TokenRegistry tokenRegistry;
    private final GrantStore grantStore;
    private final Clock clock;

    // TokenRegistry and GrantStore are application-defined interfaces.
    IllustrativeRevocationService(
            TokenRegistry tokens, GrantStore grants, Clock clock) {
        this.tokenRegistry = tokens;
        this.grantStore = grants;
        this.clock = clock;
    }

    @Override
    public RevocationResult revoke(
            VerifiedOAuthClient client,
            char[] rawToken,
            Optional<String> tokenTypeHint) {

        // Call only after OAuth client authentication / client binding
        // has been verified by the framework. Hint is not authorization.
        // Hint only suggests where to look; if wrong, still search other token
        // types per RFC contract—never treat hint as actual token type.
        // Look up token via protected digest/lookup and check ownership.
        Optional<VerifiedTokenRecord> maybeToken =
            tokenRegistry.findByProtectedLookup(rawToken, tokenTypeHint);

        if (maybeToken.isEmpty()) {
            // RFC 7009: nonexistent token still succeeds.
            return RevocationResult.ACCEPTED;
        }

        VerifiedTokenRecord token = maybeToken.get();
        if (!token.issuedToClientId().equals(client.id())) {
            // Authorization failure handled by framework per policy;
            // never allow client A to revoke B's token.
            throw new OAuthClientTokenBindingException();
        }

        if (!tokenRegistry.supportsActualTokenType(token.type())) {
            return RevocationResult.UNSUPPORTED_TOKEN_TYPE;
        }

        // Must execute in a transaction/lock matching refresh flow semantics.
        grantStore.revokeAccordingToPolicyAtomically(
            token.grantId(), token.id(), token.type(), clock.instant());

        return RevocationResult.ACCEPTED;
    }
}
~~~

**Important limitations of this example:**

- `TokenRegistry`, `GrantStore`, `VerifiedTokenRecord`, and the exception are **illustrative types**, not built-in Spring Security APIs.
- **The client must be authenticated beforehand**; public clients need profile-compliant binding policies. Never take `client_id` from the body and automatically construct `VerifiedOAuthClient`.
- `supportsActualTokenType` must check **revocation support for the actual token type**, never blindly trusting the hint. Lookup must handle wrong/missing hints per RFC 7009; the code above intentionally omits every branch.
- DB operations must prevent races between revoke and refresh; `revokeAccordingToPolicyAtomically` is an **architectural requirement**, not proof that one Java call creates distributed transactions.
- For self-contained JWTs, `jti`/denylists or grant status checks at RSs may be required. A `REVOKED` row in the AS database does not propagate to RSs on its own.
- Never throw exceptions containing raw tokens; clear/evict sensitive data from memory/logs where feasible. `char[]` limits some copies, though SDKs/HTTP libraries may still allocate strings.
- At the HTTP layer, `ACCEPTED` maps to **HTTP 200**, while client authentication/binding errors and unsupported token types must follow the OAuth contract.

### Spring Security: two applications with distinct duties

A **Resource Server** typically configures:

~~~java
http.oauth2ResourceServer(oauth2 ->
    oauth2.jwt(Customizer.withDefaults()));
~~~

This accepts and verifies JWT access tokens at the API; **it does not create a revocation endpoint**. When a revocation endpoint is needed, configure the corresponding **OAuth Authorization Server**, manage grant/token stores, and define revocation policies. Use the Authorization Server framework's built-in revocation support for your version rather than copying the pseudocode above into `@PostMapping("/revoke")` while omitting authentication/binding.

Additionally, configure the Resource Server with an **audience validator** and revocation-state lookup policy meeting system latency requirements. With offline-only JWT verification, a client calling `/revoke` on the AS will not automatically cause the API to reject unexpired JWTs right away.

## 12. Data model and consistency invariants

For an AS issuing opaque refresh tokens, internal storage might include:

| Entity | Suggested fields | Purpose |
|---|---|---|
| **OAuth grant** | `grant_id`, `subject_id`, `client_id`, `status`, `issued_at`, `revoked_at`, `version` | Delegated permissions, scope, and overall status |
| **Refresh token family** | `family_id`, `grant_id`, `current_refresh_token_id`, `status` | Rotation, reuse detection, and revoking a session chain |
| **Token record** | `token_id`, `grant_id`, `type`, `lookup_digest`/`jti`, `status`, `expires_at` | Locating tokens and tracking per-access/refresh token state |
| **Revocation event** | `event_id`, `client_id`, `grant_id`, `occurred_at`, `scope_of_revocation` | Auditing, syncing denylists/caches, and incident response |

This is a **reference** model, not a schema mandated by RFC 7009. An AS may choose another representation as long as security requirements hold.

### Invariants to uphold

1. **A revoked grant issues no new refresh/access tokens** through flows tied to that grant after revocation takes effect, unless a valid new grant is authorized.
2. **Refresh and revoke never double-spend state**: if revoke wins the race, descendant tokens cannot stay active against policy.
3. **Valid revocation requests never reveal prior token existence** via HTTP 200.
4. **The AS never revokes another client's token** based solely on a caller-supplied token string and self-asserted `client_id`.
5. **The RS meets its published revocation propagation SLA**; if immediate revocation is required, state checks must support it.
6. **Repeated revocations never revive tokens**, issue new tokens, or corrupt critical audit state.
7. **Keep plaintext tokens out of audits/caches outside policy**; use high-entropy hashes/HMACs for token lookup where appropriate.

### Authorization state and token state are two layers

~~~text
Grant G1: REVOKED
  Refresh family F1: REVOKED
  R2: REVOKED
  Access token A2: self-contained JWT, 5 minutes left before exp
    Offline-only RS -> may not yet know G1 is revoked
    RS with denylist/grant check -> can reject immediately
~~~

If a product promises "clicking disconnect makes APIs reject all tokens within 1 second", the architecture must **prove that with tests** across cache TTLs, dropped events, service outages, state lookups, and cross-region consistency. Calling `POST /revoke` and writing "realtime logout" in documentation is not enough.

## 13. Revocation endpoint test matrix

A test suite checking only HTTP 200 on valid tokens misses numerous flaws. Test both OAuth semantics and **downstream effects at the Resource Server**.

| Scenario | Request / state | Expected outcome |
|---|---|---|
| **Revoke valid refresh token** | Client A valid, R1 active and owned by A | AS returns **200**, R1 can no longer be exchanged; related grants/tokens per policy |
| **Revoke valid access token** | Client A sends A1, AS supports this type | Returns **200**; RS rejects A1 per revocation propagation |
| **Never-issued token** | Valid client, random token string | **200**, reveals no token existence |
| **Already-revoked token** | Valid client resends already-revoked R1 | **200**, creates no new tokens |
| **Missing `token`** | Body lacks required parameter | Reject malformed request |
| **Empty/omitted `token_type_hint`** | Valid token, no hint | AS locates supported type per RFC and handles cleanly |
| **Wrong hint** | Access token hinted as `refresh_token` | Never trusts hint blindly; locates/checks token per contract |
| **Unsupported token type** | AS does not support revoking specific token type | `unsupported_token_type` error if applicable |
| **Invalid client authentication** | Confidential client sends wrong secret | Authentication error; never 200 success |
| **Cross-client revoke** | Client A submits token issued to client B | Must not revoke B's token/grant unlawfully |
| **Public client with no secret** | Public client per valid registration | Enforces public-client identification/binding policy without demanding fake secret |
| **Replayed revoke request** | Same token sent to revoke repeatedly | No new grants/tokens created; consistent RFC outcome |
| **Refresh/revoke race** | Concurrent refresh and revoke requests | Consistent commit state; no active descendant refresh left against policy |
| **Refresh token family** | Current R2 in family F1 | Revokes grant/family per policy without reviving R0/R1 |
| **Single-device logout** | User holds F-mobile and F-browser | Scope limited to target family/device without revoking unrelated families |
| **Logout all devices** | Multi-grant revocation policy | AS revokes permitted grants/sessions with auditing |
| **Offline JWT RS** | A1 before `exp`, AS marked revoked | Test confirms actual lag rather than assuming instant revocation |
| **Opaque introspection** | Before/after revoke, uncached | After revoke returns `active=false` per policy |
| **Introspection cache** | RS caches `active=true` pre-revoke | Verifies TTL/invalidation and propagation SLA |
| **Wrong audience** | `aud=report-api` token sent to Invoice API | Invoice API rejects regardless of revocation state |
| **Wrong scope/object** | Right audience but missing `invoice:read` or wrong tenant | API rejects via independent authorization |
| **AS unavailable** | Timeout or 5xx on revoke | Client does not report AS revocation succeeded; safe retry/backoff/pending state |
| **Token logged** | Revoke request through proxy/APM | Zero raw tokens/client secrets in logs |
| **Public client CORS** | Browser calls revocation endpoint cross-origin | CORS per allowlist if supported; auth/binding still enforced |
| **Rate limit/DoS** | Flood of valid/invalid requests | AS protects quota without becoming a token status oracle |

### Testing revocation lag with a timeline

~~~text
T0:  Client receives A1 and R1.
T1:  Resource Server introspects A1 => active=true (cached 30s).
T2:  Client POST /revoke R1 => HTTP 200.
T3:  API receives A1 while cache remains valid.
T4:  Cache expires / revocation event processed / state re-queried.
T5:  API rejects A1 under updated mechanism.
~~~

T2 to T4 represents a **revocation lag window**. If policy forbids any lag, state must be checked appropriately on every request or via equivalent blocking infrastructure; never assume an `active=true` cache clears itself when the AS receives `/revoke`.

## 14. Scenario exercise: disconnecting a third-party app

User An granted **Expense App** read access to invoices. System configuration:

~~~text
Authorization Server: https://auth.example.test
Revocation endpoint: https://auth.example.test/oauth2/revoke

Expense App:
  client_id = expense-web
  refresh token R2 belonging to grant G1 / family F1

Invoice API:
  expected aud = invoice-api
  required scope = invoice:read
  JWT access token A2 with 10 minutes left
  RS currently validates signature, issuer, audience, exp, scope offline
~~~

An clicks **Disconnect**, and Expense App sends:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<R2-redacted>&token_type_hint=refresh_token
~~~

The AS returns `HTTP 200` and marks grant G1/family F1 revoked.

**Question 1. Can Expense App continue exchanging R2 for new access tokens?**

**No.** The AS must reject the revoked refresh grant even if the client retains copies in memory or logs.

**Question 2. Is access token A2 guaranteed to be rejected by Invoice API the moment the AS returns 200?**

**Not guaranteed.** Invoice API is validating JWTs offline without checking revocation. Because A2 has a valid signature and 10 minutes left, the API **can continue accepting it** until `exp`. Stopping it sooner requires introspection/denylist/grant checks/revocation events with truly consistent enforcement.

**Question 3. If Expense App deletes local tokens yet forgets to call the revocation endpoint, what can happen?**

The AS may still consider the grant active. A previously stolen copy of R2 could continue working at the token endpoint unless stopped by expiry, client binding, rotation, or another policy. Deleting client copies is not server-side revocation.

**Question 4. If another client sends R2 to `/revoke` and claims `client_id=expense-web`, should it be accepted?**

**Never accept automatically.** The AS must verify the client per client type and token/grant binding; a self-asserted `client_id` parameter is not proof of identity.

**Question 5. If R2 never existed and a valid client sends a random string to the revoke endpoint, should the response be 404?**

**No.** For valid requests, RFC 7009 requires **HTTP 200** even when the token is nonexistent/invalid to prevent token status probing.

**Question 6. If An clicks disconnect in Expense App, are other apps' sessions automatically revoked?**

**Not automatically.** Revocation scope depends on grants/families and AS policy. Never assume one `/revoke` on R2 logs out every device or every OAuth client.

**Question 7. If the AS returns 503 and Expense App deletes local tokens, should it display "All access permissions revoked"?**

Never claim AS-side revocation succeeded without a trustworthy response. Stop using local tokens, mark disconnect pending, retry safely, or direct the user to manage grants at the AS.

## 15. Revocation endpoint design and operations checklist

1. **Right roles:** Revoke endpoint belongs to AS, clients invoke it, and RSs enforce access token status per policy?
2. **Trusted URL discovery:** Clients obtain `revocation_endpoint` from trusted config/AS metadata, never guessing hostnames or accepting arbitrary URLs?
3. **RFC 7009 compliance:** HTTPS POST, `application/x-www-form-urlencoded`, required `token` parameter, optional `token_type_hint`?
4. **Client authentication/binding:** Confidential clients authenticate properly; public clients handled per registration/profile without using `client_id` as a password?
5. **Ownership:** Token/grant belongs to an authorized client; no cross-client revocation or leaking token details to unknown callers?
6. **200 without becoming an oracle:** Invalid/nonexistent tokens still return 200 on valid requests, keeping secret token state out of bodies?
7. **Clear supported token types:** AS supports revoking refresh tokens, specifies access token revocation, and returns `unsupported_token_type` when appropriate?
8. **Consistent revocation scope:** Access, refresh, grant, or family? Under which policy are already-issued access tokens invalidated?
9. **Real JWT/opaque handling:** Do RSs use introspection, denylists, expiry, grant versions, or sync events sufficient to meet revocation SLAs?
10. **Measurable lag:** Are `active` caches, multi-region replication, eventual consistency, and dropped events tested?
11. **Safe refresh token families:** Concurrent revoke/refresh protected by transactions/locks/CAS so no active descendant leaks past policy?
12. **Layered logout:** Local sessions, consent, OIDC logout, global logout, and RFC 7009 kept distinct rather than treated as one operation?
13. **Architecture-matched CORS/CSRF:** Public browser clients follow CORS policy if needed; BFF cookies have CSRF defense; `Origin` never replaces client auth?
14. **Transport/storage token safety:** TLS, redaction, zero tokens in URLs/logs, sender-constraining/rotation where appropriate?
15. **Abuse mitigation:** Rate limits, request size caps, timeouts, monitoring/auditing, and safe retries on AS outages?
16. **Negative testing:** Invalid tokens, wrong clients, cross-client attempts, wrong hints, revoked tokens, offline JWTs, races, cache lag, multi-device, and network failures?

**Remember:** **The revocation endpoint is an Authorization Server interface for clients to request invalidating tokens—not a Resource Server interface for checking tokens.** Under RFC 7009, valid requests can receive **HTTP 200 even if the token does not exist**. Revoking refresh tokens/grants stops minting new tokens; whether already-issued access tokens are blocked **immediately** depends on token format and how the RS checks state. A secure system protects **client authentication, token binding, refresh families, propagation to RSs, object permissions, and failure handling**, rather than deleting client tokens and calling it a logout.

### Standards and references

- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, `token`/`token_type_hint` requests, HTTP 200, `unsupported_token_type`, and effects on related tokens/grants.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, client authentication, token endpoint, and `invalid_grant`.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** metadata such as `revocation_endpoint` when published by AS.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying `active` on access tokens, distinct from revocation.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, and `jti`; revocation limits of self-verifying JWTs.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and RS validation requirements.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** reducing theft/replay risk, refresh token rotation, and sender-constraining.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender key-bound tokens, distinct from revocation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound access tokens.
- **OpenID Connect RP-Initiated Logout 1.0:** ending sessions at the OpenID Provider per OIDC, distinct from RFC 7009.
