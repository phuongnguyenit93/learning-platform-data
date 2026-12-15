# Authorization Code Replay

## 1. What Is Authorization Code Replay?

In the **Replay protection** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`, the lesson **Authorization Code Replay** explains why an OAuth 2.0 **authorization code** **may only be successfully exchanged for tokens once**, how to protect it from theft and replay, and how the Authorization Server (AS) handles concurrent requests or retries after network errors.

An application `sales-dashboard` signs Alice in via the Authorization Code Flow:

~~~text
Browser → Authorization Server: user authentication + consent.
AS → Browser → Client callback: code=C1.
Client → AS token endpoint: code=C1 + client binding + PKCE verifier.
AS → Client: access token (+ ID token/refresh token if issued).
~~~

An attacker or a client bug could re-send:

~~~text
POST /token ... code=C1
POST /token ... code=C1
~~~

If the AS accepts both attempts and issues **two independent sets of tokens**, a temporary authorization grant has been turned into a **replayable** credential. This is a severe flaw: an authorization code must have a **short lifetime** and **single-use semantics**, unlike a refresh token or a reusable idempotency key.

**RFC 6749 §4.1.2 specifies** that an authorization code **MUST NOT** be used more than once; if reused, the AS **MUST** deny the request and **SHOULD** revoke tokens previously issued based on that authorization code **when possible**. The AS must bind the code to the client identifier and redirect URI under applicable rules. The code is issued for the client to **exchange at the token endpoint**, not as a bearer access token sent to a Resource Server (RS).

> **Core takeaway:** **PKCE makes a stolen code harder to redeem; PKCE does not replace the rule that a code may be redeemed successfully only once.** Signatures or token validity also do not replace checking the `USED` state at the AS. Code replay protection must operate **atomically across multiple workers/nodes** and must never turn a retry after a timeout into a second token issuance.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish authorization codes from access tokens (AT), refresh tokens (RT), ID tokens, and other replay categories.
2. State the invariants for **single use, expiry, client binding, redirect binding, and PKCE S256**.
3. Explain what roles `state`, OIDC `nonce`, and issuer binding play—and which checks they **do not** replace.
4. Design an AS token endpoint that prevents **double redemption**, TOCTOU, and distributed races.
5. Handle duplicate callbacks, token-response loss, retries, and cases where **it is unknown whether the AS committed**.
6. Apply Java/Spring examples, SQL transactions/CAS, and safe cross-node tests.
7. Analyze attack traces, log redaction, incident response, and a positive/negative test matrix.

All `example.test` domains, codes/tokens, and keys in this lesson are **fictional for learning**, not production credentials or endpoints.

## 2. Placing the Authorization Code in the OAuth 2.0/OIDC Trust Model

| Role | Example | Responsibility |
| --- | --- | --- |
| **Resource Owner (RO)/End-user** | Alice | Authenticates at the AS/OP and grants access scopes per policy |
| **OAuth Client/Relying Party (RP)** | `sales-dashboard` | Initiates authorization, protects verifier/transaction, handles callback, and exchanges code |
| **Authorization Server/OpenID Provider (AS/OP)** | `https://auth.example.test` | Issues code, stores client/redirect/PKCE/grant, enforces single-use code, issues AT/RT/ID token |
| **Resource Server (RS)** | `orders-api` | Accepts **AT** with proper audience, scope, and object permissions; **never** exchanges authorization codes |

### 2.1. An Authorization Code Is a Temporary Credential, Not an API Token

An authorization code is a value issued by the AS in the **authorization response**. It may look like a random/opaque string:

~~~text
code=Q4q2kQ_example_one_time_value
~~~

Length or format carries no security value without:

- Sufficient **entropy** to resist guessing, using a CSPRNG or equivalent protection.
- Short **expiry**; RFC 6749 recommends at most **10 minutes**, and in practice shorter windows are often chosen per policy.
- **Client binding** to the registered `client_id`, plus client authentication for confidential clients.
- **Redirect binding** across the authorization request and token exchange.
- **PKCE binding** to the `code_challenge` stored during the authorization request.
- **Grant/subject/scopes/resource binding** that cannot be unilaterally expanded at the token endpoint.
- **Atomic single-use redemption** even when multiple nodes process the code.

**Never** send an authorization code to an RS as `Authorization: Bearer ...`. The RS validates OAuth access tokens; it does not look up `USED` codes at the token endpoint on the client's behalf.

### 2.2. Distinguishing Replay Across Credential Types

| Credential | Consumer | Replay Threat | Key Countermeasures |
| --- | --- | --- | --- |
| **Authorization code** | AS token endpoint | Exchanging the code again to get tokens | **Single use**, client/redirect binding, PKCE, expiry, atomic redeem |
| **Access token (bearer)** | RS | Attacker reuses a stolen AT within TTL | Audience/scope/time, TLS, short TTL, DPoP/mTLS where appropriate, revocation |
| **Refresh token** | AS token endpoint | Reusing an RT after rotation or token theft | Rotation/token-family reuse detection, binding, revocation, sender constraint |
| **OIDC ID token** | RP/OIDC client | Token substitution / login session mix-up | Signature, `iss`, `aud`, `exp`, `nonce`/`auth_time` as required |
| **DPoP proof** | Token endpoint / RS per profile | Replaying a proof JWT with `jti`/`iat` | Proof validation, URI/method binding, replay cache, nonce when used |
| **Device code** | AS token endpoint | Polling/redeeming from wrong client/transaction | Binding, expiry, one-winner grant issuance |

These mechanisms **cannot substitute for one another**. A DPoP `jti` replay cache does not handle an already-used authorization code; a PKCE code verifier does not stop a bearer AT copied **after** issuance.

### 2.3. Replay Can Be an Attack or a Technical Glitch

Observing two identical requests does not prove an attacker by itself:

- Browser double-click / duplicate redirect.
- Client callback handler processing a code twice.
- Gateway/proxy retrying `POST /token` after a timeout.
- Two replicas processing the same callback from an at-least-once queue.
- An attacker stealing the code via referrer/logs and resending it.

**The AS must never relax protection merely because a request looks benign.** What differs is **telemetry and incident response**, whereas the single-use invariant must remain identical regardless of replay source.

## 3. Authorization Code Flow and Where the Code Is Consumed

### 3.1. Flow with PKCE

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice / Browser
    participant RP as sales-dashboard / Client
    participant AS as auth.example.test / AS
    participant RS as orders-api / RS
    RP->>RP: Create state + PKCE verifier/challenge (+ nonce for OIDC)
    RP-->>U: 302 to /authorize
    U->>AS: response_type=code; client_id; redirect_uri; code_challenge=S256
    AS->>AS: Authenticate Alice; evaluate scopes/audience/consent
    AS-->>U: Redirect code=C1 + state
    U->>RP: Callback code=C1 + state
    RP->>RP: Validate state/issuer; locate original verifier
    RP->>AS: POST /token code=C1 + code_verifier + client auth
    AS->>AS: Check expiry, client, redirect, PKCE, state=ISSUED
    AS->>AS: Atomic ISSUED -> CONSUMED + issue grant
    AS-->>RP: AT (+ ID token/RT when applicable)
    RP->>RS: GET /orders with AT aud=orders-api
    RS->>RS: Verify AT issuer/aud/time/scope and domain ACL
~~~

The **replay window** sits at the step where the token endpoint receives `code=C1` again, whether from a repeated browser callback or an attacker calling the endpoint directly.

### 3.2. Authorization Request

~~~http
GET /oauth2/authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Flogin%2Foauth2%2Fcode%2Fcompany&scope=openid%20orders.read&state=<high-entropy-state>&nonce=<oidc-nonce>&code_challenge=<s256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

What the AS must persist when issuing the code:

~~~text
code fingerprint / lookup
client_registration_id = sales-dashboard
redirect_uri = exactly registered URI used in request
code_challenge = <S256 challenge>
code_challenge_method = S256
resource_owner = Alice
granted_scopes = [openid, orders.read]
granted_resource/audience = orders-api
issuer/authorization context = https://auth.example.test
expires_at = issued_at + short TTL
status = ISSUED
~~~

This is a **logical model**, not a mandatory RFC record layout. An AS may use an encrypted/signed self-contained code carrying state, yet still must guarantee **single use** via a replay/consumption state store or equivalent mechanism; a code signature alone does not prevent exchanging it twice.

### 3.3. Callback Does Not Immediately Turn a Code into a Session

The AS redirects back:

~~~http
HTTP/1.1 302 Found
Location: https://client.example.test/login/oauth2/code/company?code=<one-time-code>&state=<high-entropy-state>
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

On callback, the RP holds only the **authorization code** and state. It must verify `state` (and issuer/mix-up defenses), then exchange the code over HTTPS at the token endpoint. For OIDC login, create the authenticated RP session **only after** the token exchange succeeds and the ID token is verified. Never treat `code` or a query `sub` as proof of user identity.

### 3.4. Token Request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <confidential-client-auth>

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fclient.example.test%2Flogin%2Foauth2%2Fcode%2Fcompany&code_verifier=<original-pkce-verifier>
~~~

For public clients, there is no Basic secret, only `client_id` and PKCE per registration. **Client authentication** and PKCE are two separate defense layers: confidential clients must authenticate as registered, while PKCE protects the code from being exchanged by someone lacking the verifier.

### 3.5. After a Successful Exchange

~~~json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read",
  "id_token": "<oidc-id-token-if-openid>",
  "refresh_token": "<refresh-token-if-granted>"
}
~~~

Never assume every AS issues a `refresh_token` or `id_token`: an OIDC ID token ties to `openid` and OIDC flow/profile; an RT depends on grant/client/consent/lifecycle policy. **The token endpoint must reject code `C1` after a successful redemption**, never minting extra AT/RTs to "help a retry succeed."

## 4. Non-Negotiable Protocol Invariants

### 4.1. Codes Expire Quickly and Are Unpredictable

RFC 6749 requires codes to expire shortly after issuance and recommends **at most 10 minutes**. This does not mean "each code may be used freely for 10 minutes"; it still may only be used **once** before expiry.

Example:

~~~text
Issued at 10:00:00
Expires at 10:02:00

10:00:15  First successful redemption → CONSUMED
10:00:16  Replay same code → invalid_grant
10:02:00  Unused code → expired, no token
~~~

Never use a predictable sequential code string and rely on expiry to stop guessing. A CSPRNG / secure token generator and proper metadata lookup must be tested.

### 4.2. Codes Are Bound to the Client

Suppose the AS issues `C1` to `client_id=sales-dashboard`. A token request from `client_id=other-app` must be rejected, even if both clients share the same issuer or user Alice just authenticated.

For confidential clients, the AS authenticates the client and checks that the **authenticated client** matches the code owner. For public clients, `client_id` is not a secret; protection relies primarily on **PKCE** and redirect/browser state alongside AS client binding.

### 4.3. Codes Are Bound to the Redirect URI

When `redirect_uri` was included in the authorization request, RFC 6749 requires the token request to supply the **exact same value** (subject to protocol rules), and the AS must verify it matches the original value. Never accept an arbitrary URI just because it shares the same host or is "close enough."

Example:

~~~text
Authorize: https://client.example.test/callback
Redeem:    https://client.example.test/callback
→ May be valid if other checks pass.

Authorize: https://client.example.test/callback
Redeem:    https://client.example.test/callback/extra
→ Reject redirect mismatch.

Authorize: https://client.example.test/callback
Redeem:    https://attacker.example.test/callback
→ Reject redirect mismatch.
~~~

Modern security profiles recommend strict redirect URI matching, aside from specified exceptions such as native loopback redirect ports per RFC 8252. Never relax wildcards, query normalization, or open redirect handling to "fix a broken callback."

### 4.4. Single Use Is an Invariant Across the Entire AS Cluster

If two concurrent token requests use `C1`, this must never happen:

~~~text
Node A reads state=ISSUED → create tokens.
Node B reads state=ISSUED → create another tokens.
Node A writes CONSUMED.
Node B writes CONSUMED.
~~~

This is a **TOCTOU / double-spend** bug at the token endpoint. Checking `if (state==ISSUED)` and then saving `CONSUMED` as two unsynchronized operations is insufficient. You need an **atomic compare-and-set / transaction** so there is **at most one winner**.

### 4.5. Replay Detection and Post-Replay Reaction

RFC 6749 requires the AS to **deny** a code used more than once and **SHOULD** revoke tokens already issued from that code **when possible**. This is a security response because an attacker may have obtained tokens from the earlier redemption, or a buggy client may be retrying.

The AS should securely maintain the relationship `code fingerprint → grant/token family` for investigation and revocation. Distinguish carefully:

- **Attempt with wrong PKCE before code exchange:** verification fails, no tokens issued; do not let an attacker easily destroy Alice's code just by sending wrong verifiers (abuse/rate-limit strategies vary by AS).
- **Attempt with matching bindings after code was consumed:** genuine replay / duplicate retry; AS rejects and evaluates revoking the prior grant per RFC/policy.
- **Attempt with wrong client/redirect:** reject and monitor anomalies; do not let unauthorized callers abuse the endpoint to revoke Alice's tokens by guessing codes.

### 4.6. Token Issuance Must Not Expand Grant Scope

An authorization code is bound to an approved user, client, scopes, resources, and tenant; the token endpoint must never trust a new request like:

~~~text
code=C1&scope=payments.admin&resource=payments-api
~~~

to self-elevate privileges. Parameters outside the authorization-code grant contract are rejected or strictly filtered per profile/AS policy; granted scopes/audiences come from the **AS-approved authorization record**, not from client claims at redemption time.

## 5. PKCE S256: Protecting Stolen Codes, Not Permitting Replay

**Proof Key for Code Exchange (PKCE)** per RFC 7636 requires the party exchanging an authorization code to prove knowledge of the **`code_verifier` secret from the original authorization transaction**. Method `S256` is standard and should be the default; `plain` must not be used when S256 is supported and modern security policies require S256.

### 5.1. Generating the Verifier and Challenge

The client generates a high-entropy `code_verifier`, syntactically 43–128 `unreserved` characters per RFC 7636. From it, compute:

\[
\text{code\_challenge}
=\operatorname{BASE64URL}_{\text{no padding}}
\big(\operatorname{SHA256}(\operatorname{ASCII}(\text{code\_verifier}))\big)
\]

Example of two requests belonging to the **same transaction**:

~~~text
Authorization request:
  code_challenge = BASE64URL(SHA256(code_verifier))
  code_challenge_method = S256

Token request:
  code_verifier = original random verifier

AS:
  Compare S256(code_verifier) with stored code_challenge.
~~~

**Never send `code_verifier` in the authorization request.** `code_challenge` may appear in the browser/URL; the verifier must remain secret on the client and bound to the authorization transaction until code exchange.

### 5.2. Java 17 Generating a PKCE Challenge

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class Pkce {
    private static final SecureRandom RNG = new SecureRandom();

    public static String generateVerifier() {
        byte[] random = new byte[32]; // 256-bit entropy
        RNG.nextBytes(random);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(random); // 43 characters
    }

    public static String s256Challenge(String verifier)
            throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
    }
}
~~~

This snippet illustrates the exact S256 transformation; in production, an OAuth framework should handle PKCE persistence/transaction binding, validation, and constant-time comparison where appropriate. Never log the verifier in URLs, access logs, or telemetry.

### 5.3. Attacker Obtains the Code Without the Verifier

~~~text
Alice's client:
  code=C1
  verifier=V1 (private to RP transaction)

Attacker:
  steals C1 from redirect/referrer/log
  sends code=C1 + verifier=Vwrong

AS:
  S256(Vwrong) != challenge(C1)
  → invalid_grant / deny; no tokens.
~~~

PKCE makes **code interception** hard to exploit. Yet if an attacker obtains both **C1 and V1** (for example via XSS stealing transaction state or a malicious app controlling the browser), PKCE can no longer stop them from **racing to redeem**: the AS guarantees only **one winner**, not automatically that the winner is the intended user. Therefore, combine **leak prevention for codes/verifiers**, client auth per client type, issuer/redirect binding, token-status monitoring, and incident response.

### 5.4. PKCE Does Not Equal Client Authentication

For a confidential backend client:

- **PKCE:** proves the token request holds the verifier from the authorization transaction.
- **Client authentication:** proves the caller is the registered confidential OAuth client.
- **Client ID/redirect binding:** proves the code was issued to the right client and callback.

A stolen client secret does not supply the verifier, and a stolen verifier does not supply the confidential client's private key/secret. Both should be enforced when required by the profile.

For public mobile/SPA clients, **static secrets embedded in binaries/JS are not secrets**; PKCE is even more critical. Use external browsers/native redirects per the security BCP and RFC 8252.

### 5.5. PKCE Does Not Replace `state`, `nonce`, or Issuer Binding

| Mechanism | Primary Protection | Does Not Replace |
| --- | --- | --- |
| **`state`** | RP binds the OAuth callback to the request/session, mitigating login CSRF / mix-up | AS single-use code, PKCE |
| **PKCE `S256`** | Binds the code to the verifier / client transaction | RP CSRF `state`, AS single use |
| **OIDC `nonce`** | Binds the ID token to the OIDC authentication request when used/required | Authorization code single use |
| **Issuer/`iss` binding** | Ensures callback/token comes from the right AS in a multi-issuer RP | PKCE, signature/claims validation |
| **Client authentication** | Authenticates confidential clients | PKCE or user consent |
| **`redirect_uri` binding** | Blocks redeeming a code for another callback URI | Code single use |

Never set `state=code_verifier` and share one value in URLs/browsers; keep each secret's purpose and protection boundary distinct. In OIDC, the RP must verify the ID token's issuer, audience, expiry, and nonce per profile before creating an authenticated session.

## 6. Five Real-World Sources of Authorization Code Replay

### 6.1. Attacker Steals the Code via Browser Redirect

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    actor U as Alice Browser
    participant RP as Legitimate Client
    participant ATK as Attacker
    AS-->>U: Redirect code=C1
    U-->>RP: GET /callback?code=C1&state=...
    U-->>ATK: Code C1 leaks via unsafe referrer/log/redirect
    ATK->>AS: POST /token code=C1, verifier=unknown
    AS-->>ATK: invalid_grant (PKCE mismatch)
    RP->>AS: POST /token code=C1, correct verifier
    AS-->>RP: Token response once
    ATK->>AS: Replay code=C1
    AS-->>ATK: invalid_grant (used)
~~~

In this example, PKCE stops an attacker lacking the verifier from exchanging the code. If the client suffers XSS and leaks the verifier as well, the attacker can **race to redeem before the client**: the AS guarantees **one winner**, without automatically knowing whether the winner is the legitimate user. Thus, coordinate **preventing code/verifier leaks**, client auth per client type, issuer/redirect binding, token-status monitoring, and incident response.

### 6.2. Callback Processed Twice by the RP Itself

A browser double-refresh:

~~~text
GET /callback?code=C1&state=S1
GET /callback?code=C1&state=S1
~~~

Or two pods receive the same callback via a queue/retry. Even if the RP spawns **two code-exchange jobs**, the AS must still issue tokens only once. The client should enforce **single-flight** per authorization transaction or **atomic callback state claim**, rather than relying solely on the AS to preserve smooth UX.

Never let client-caused duplicates pressure the AS into dropping single use, and never **retry `POST /token` endlessly** after receiving `invalid_grant`.

### 6.3. Token Endpoint Timeout After the AS Already Issued Tokens

~~~text
T0: RP sends C1 + verifier V1.
T1: AS atomically consumes C1 and creates token grant G1.
T2: AS writes HTTP 200 but response is lost.
T3: RP sees timeout / connection reset.
T4: RP retries POST /token with C1.
T5: AS rejects because C1 was already consumed.
~~~

This can be a **normal retry after unknown outcome** rather than a malicious attack. Nevertheless, the AS must not re-send the old AT/RT just because the request carries the same `code_verifier`; an attacker may hold a complete copy of the request. The client should present a recoverable error that starts a **new authorization transaction**, rather than attempting to replay `C1` to mint tokens a second time.

### 6.4. Gateway/Proxy Automatically Retries a Non-Idempotent POST

A reverse proxy configured with "retry POST on 502/timeout" resends `grant_type=authorization_code`. Because the token endpoint has a **single-use side effect**, automatic retries can turn a lost response into `invalid_grant`, or trigger false reuse detection spikes.

What to do:

- Do not blindly retry authorization-code grants.
- If a client/proxy uses a retry policy, make it semantics-aware and fail safely.
- Log correlation with a safe transaction ID (never raw code/verifier).
- Have the client restart the Authorization Code Flow when the outcome is unknown and no tokens were received.

### 6.5. Multi-AS Authorization Response Mix-Up

An RP supports OP-A and OP-B. If a callback code from OP-A is handled as belonging to OP-B, the RP might send `C1`, the PKCE verifier, and client credentials to the **wrong token endpoint**. This is **authorization server mix-up**, not just code replay.

The RP must bind `state` to the transaction's **expected issuer, client registration, token endpoint, redirect URI, and verifier**. When the AS supports RFC 9207, verify the authorization response `iss` alongside other OIDC protections. Never select a token endpoint from an attacker-asserted `issuer` or URL.

## 7. Protecting Codes at the RP: Receiving Callbacks, Storing Transactions, and Scrubbing Data

The AS enforces single-use code consumption, yet the client must also protect **codes/verifiers** and stop callbacks from being matched to the wrong transaction.

### 7.1. Data Model for an Authorization Transaction at the RP

Internal example:

~~~json
{
  "transaction_id": "login-tx-8102",
  "state_digest": "<protected-state-digest>",
  "expected_issuer": "https://auth.example.test",
  "client_registration_id": "sales-dashboard",
  "redirect_uri": "https://client.example.test/login/oauth2/code/company",
  "encrypted_code_verifier_ref": "<server-side-secret-reference>",
  "nonce_digest": "<oidc-nonce-binding>",
  "created_at": "2026-11-23T02:00:00Z",
  "expires_at": "2026-11-23T02:03:00Z",
  "callback_state": "WAITING"
}
~~~

This is an **application-specific model**, not an OAuth standardized JSON structure. Never store raw codes, verifiers, or tokens in analytics or unencrypted caches. The RP should enforce **one-time correlation** bound to `state` and the verified client session.

### 7.2. Client-Side Callback State Machine

~~~mermaid
stateDiagram-v2
    [*] --> WAITING: Start authorization
    WAITING --> EXCHANGING: Valid callback and atomic claim
    EXCHANGING --> COMPLETED: Token response verified
    EXCHANGING --> UNKNOWN: Timeout / lost response
    EXCHANGING --> FAILED: invalid_grant / policy error
    WAITING --> EXPIRED: Transaction TTL
    UNKNOWN --> RESTART_REQUIRED: Cannot safely replay code
    FAILED --> RESTART_REQUIRED: New authorization required
    COMPLETED --> [*]
    EXPIRED --> [*]
    RESTART_REQUIRED --> [*]
~~~

The client state machine **differs** from the AS code state machine: a client that never received the response may sit in `UNKNOWN` even though the AS already consumed the code. Never use `UNKNOWN` to justify a second redemption attempt.

### 7.3. Atomic Callback Claim at the RP

A pattern:

~~~text
on callback(code=C1, state=S1):
    require state matches stored browser authorization transaction
    require expected issuer matches selected OP
    atomically transition transaction WAITING -> EXCHANGING
    if transition fails:
        do not send another POST /token
        render already-completed/expired/restart UX as appropriate
    exchange C1 with stored verifier once
    verify token response / ID token
    mark transaction COMPLETED or UNKNOWN/FAILED
~~~

Doing this right at the RP reduces noise and races, yet **cannot replace AS single use**. In distributed clients, the atomic claim must use a **shared store / CAS**, not just a `synchronized` block inside a single pod.

### 7.4. A Valid Callback Does Not Authenticate the User by Itself

The RP must use a verified OIDC ID token (when `openid` was requested) or an appropriate OAuth profile to establish the principal/session. Never accept `sub`, `email`, or `role` from browser callback query parameters. Never use the code as an API AT; resource servers must validate ATs independently.

### 7.5. Minimizing Code Exposure in URIs, Logs, and Browser History

Common leakage paths:

- Browser `Referer` from the callback page to third-party images or scripts.
- Client-side routers forwarding `?code=C1` to analytics or error reporters.
- Reverse proxy / WAF / access logs recording raw query strings.
- Open redirects on registered redirect URIs.
- Request replay from tracing/APM during OAuth debugging.
- Copying/pasting callback URLs into tickets or chats.

Mitigations:

1. HTTPS/TLS certificate and hostname validation across authorization, token, and callback hops.
2. Callback endpoint handles the code **server-side as early as possible**; for SPAs, avoid loading third-party resources before stripping query parameters.
3. `Referrer-Policy: no-referrer` (or an equivalently evaluated policy) and `Cache-Control: no-store` on credential-bearing responses.
4. Strict redirect URI registration; no open redirects or arbitrary callback URLs.
5. Redact `code`, `state` (especially when used as a correlation secret), `code_verifier`, and AT/RT in logs and traces.
6. Ensure browsers, service workers, and history do not leak callback URLs to other domains.

### 7.6. Browser Refresh Must Not Re-Issue a Grant

After callback and token exchange succeed, the RP should **redirect to a clean URL** free of `code`/`state`. Refreshing the application page after login must use the local session or start a fresh OIDC flow when needed, rather than re-sending a token request with an old code retained in browser history.

## 8. AS State Machine: One Code, One Winner

An AS needs a clear state model:

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED: Authorized user/client, code generated
    ISSUED --> REDEEMED: Atomic valid token exchange
    ISSUED --> EXPIRED: TTL elapsed
    ISSUED --> INVALIDATED: Logout/grant cancelled/policy
    REDEEMED --> REPLAY_DETECTED: Duplicate redemption attempt
    REPLAY_DETECTED --> [*]: Reject; consider grant revoke
    REDEEMED --> [*]: No more redemptions
    EXPIRED --> [*]
    INVALIDATED --> [*]
~~~

This diagram shows **logical security states**, not RFC-mandated state names. In distributed implementations, a transient `REDEEMING` state may exist. Failure recovery must ensure at most one token grant commits and a code never reverts to `ISSUED` once redeemed.

### 8.1. Security Invariant

For every authorization code fingerprint `C`:

\[
\#\{\text{successful redemptions of } C\} \leq 1.
\]

This bounds **committed successful outcomes**, not "at most one HTTP request to `/token`." A request failing client authentication or PKCE must not count as a successful redemption.

A successful transaction must satisfy:

~~~text
code exists and belongs to trusted AS
AND code.status == ISSUED
AND code.expiresAt > AS.now
AND authenticated/request client matches code.client
AND redirect URI matches original authorization request
AND PKCE S256(verifier) matches stored challenge
AND grant is still allowed, subject/resource/scope consistent
AND atomic consume-and-issue transaction wins
~~~

### 8.2. Checking and Transitioning State Must Be Atomic

Never do this:

~~~java
// VULNERABLE TO RACE, DO NOT USE:
CodeRecord c = repository.find(code);
if (c.status() == ISSUED) {
    issueTokens(c);
    repository.markRedeemed(code);
}
~~~

Two AS nodes can both read `ISSUED` before either updates it. The result can be two token grants even though the final row only shows `REDEEMED`.

**Correct by design:** a transaction/CAS guarantees one and only one worker is allowed to commit issuance from the code. Losing workers receive `invalid_grant` (or an appropriately normalized error) and return no AT/RT.

### 8.3. Does "Mark Used First" Still Carry Risk?

If the AS executes `SET code=USED` and **then** mints tokens, and signing/persisting the tokens fails, the code is consumed while the user receives no tokens. That is **safe against replay**, though it reduces availability—the client must start a new authorization flow.

If the AS issues tokens **first** and then marks the code used in a non-atomic write, a crash or race can issue duplicate tokens. Therefore, use **transactional issuance** or a sufficiently strong atomic state/commit design rather than merely reordering two operations.

### 8.4. A Lost Response Must Not "Reset the Code" to Unused

After commit:

~~~text
AS:  C1=REDEEMED; grant G1 committed; sends HTTP 200.
NET: response lost.
RP:  sees timeout.
~~~

If the AS resets `C1=ISSUED` upon seeing a valid retry, it breaks single use. **Never reset a code just to recover UX.** Record the issuance/response-loss condition in telemetry; the client initiates a new authorization if it holds no valid session/tokens.

### 8.5. Reuse Detection Without Long-Term Raw Code Storage

The AS can retain a **hash/HMAC fingerprint** of the code and a `REDEEMED` tombstone for a short retention period to distinguish replay from unknown codes. Deleting the record immediately on consumption causes reuse to look like `invalid_grant` for unknown/expired codes; that still blocks token issuance, yet weakens replay detection.

Never write full codes to audits. Token/hash lookups must be protected against offline guessing, enumeration, database leakage, and high-cardinality logging.

## 9. Implementing Atomic Redemption in Databases and Clusters

### 9.1. Sample Row

~~~sql
CREATE TABLE oauth_authorization_code_state (
    code_fingerprint VARBINARY(32) PRIMARY KEY,
    client_registration_id VARCHAR(128) NOT NULL,
    redirect_uri VARCHAR(2048) NOT NULL,
    challenge_s256 VARCHAR(128) NOT NULL,
    issuer_id VARCHAR(256) NOT NULL,
    subject_ref VARCHAR(256) NOT NULL,
    grant_ref VARCHAR(128),
    status VARCHAR(24) NOT NULL,
    issued_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    redeemed_at TIMESTAMP
);
~~~

This is an **illustrative data model**; do not copy it directly into production without indexes, constraints, data retention, encryption, tenant/scope/audience bindings, and DB-appropriate column types. `code_fingerprint` is computed from the secret code via hash/HMAC inside the AS trust boundary; never use the fingerprint as a user credential.

### 9.2. Using Atomic Compare-and-Set

Illustrative **PostgreSQL syntax**:

~~~sql
BEGIN;

UPDATE oauth_authorization_code_state
SET status = 'REDEEMED',
    redeemed_at = CURRENT_TIMESTAMP
WHERE code_fingerprint = :fingerprint
  AND status = 'ISSUED'
  AND expires_at > CURRENT_TIMESTAMP
  AND client_registration_id = :authenticated_client
  AND redirect_uri = :original_redirect
  AND challenge_s256 = :expected_challenge
RETURNING code_fingerprint, grant_ref;

-- If zero rows returned: invalid_grant, do not issue tokens.
-- If one row returned: commit grant/token issuance consistently
-- within same transaction/boundary before reporting success.

COMMIT;
~~~

**Caution:** the code above only illustrates CAS. In a real AS, verify client authentication, PKCE verifier, grant policy, registration, and related properties before updating. `:expected_challenge` must come from **computing S256 over the client-submitted verifier** and matching the originally stored challenge—never a caller-supplied challenge. **Never commit `REDEEMED` and then call an independent store to issue tokens without a failure plan**; define the transaction boundary to prevent split-brain or partial issuance.

### 9.3. Why Single-Row CAS Is Still Insufficient If Tokens Are Issued in Another Database

Suppose:

~~~text
DB-A CAS ISSUED -> REDEEMED succeeded.
Token service signs JWT and persists RT to DB-B.
Network partition occurs.
DB-A rolls back; DB-B issued RT remains.
Second worker tries C1 again after rollback.
~~~

Without transactions, outboxes, unique issuance constraints, and clear recovery, the system can **issue two grants** even though each database uses CAS individually.

Options:

- Perform token/grant issuance and code consumption in **one ACID transaction** on the same datastore.
- Use a **unique grant issuance key** derived from the code fingerprint, an idempotent internal processor with transaction/outbox, and never return an OAuth token response twice.
- Use a `CLAIMED → ISSUED` state machine with leases/fencing, distinguishing "claim won" from "issuance committed," so internal retries never mint a second grant.

Never rely on a short-TTL distributed lock as the **sole guarantee** of one-time issuance: the lock can expire while a worker is still processing; the second worker still needs CAS/uniqueness in durable state.

### 9.4. Redis Atomic Claim: Limits of `GETDEL`/Lua

A Redis `GETDEL code-key` (or a Lua script checking and updating state) can ensure **only one worker retrieves/claims the code record**. However:

- Redis key expiry, replication, and failover affect state durability and recovery.
- Consuming a Redis key does not participate in a SQL transaction with the token/grant store.
- If a Redis failover causes an `ISSUED` key to reappear after tokens were issued, replay can succeed without a unique issuance constraint.
- If a worker crashes after claiming, the code may be lost without issuing tokens; single-use remains safe, though the user must sign in again.

Thus, a Redis claim must be paired with a **durable issuance model and failure-injection tests**. Never copy a "SETNX used" snippet without analyzing crashes, failovers, and lease expiry.

### 9.5. Multi-Region Deployments and Consistency

If the same code can be redeemed simultaneously in regions A and B, eventual-consistency replication is usually **insufficient**:

~~~text
Region A sees C1=ISSUED.
Region B sees C1=ISSUED.
A issues AT-A, B issues AT-B.
Both replicate REDEEMED afterward.
~~~

You need a **single authoritative state** for the code, strongly consistent write/CAS, or routing codes to a partition/region owning an atomic issuance boundary. Latency vs. availability trade-offs must prioritize single use; when one-winner cannot be proved, **fail closed** rather than issuing tokens in both regions.

### 9.6. Tombstones, Expiry, and Cleanup

An AS can keep a `REDEEMED` tombstone for a window beyond `expires_at` to:

- Detect code reuse / attack attempts.
- Trace `code fingerprint ↔ token grant` for revocation when needed.
- Distinguish invalid codes from already-used codes in internal audits.

External responses, however, **must not reveal** that the code belonged to Alice, which tokens were issued, or the specific internal reason. Retention must be bounded; audit and token fingerprint data must not be stored indefinitely.

## 10. Retries, Unknown Outcomes, and Idempotency: Where Implementations Commonly Go Wrong

### 10.1. The Token Endpoint Is Not a "POST Again for the Same Result" API

In ordinary REST APIs, a backend might use `Idempotency-Key` to replay the response of a previously processed request. However, an **authorization code** is defined as a **single-use security credential**. Never add a feature like:

~~~text
If code C1 was used and verifier matches:
    return the same access_token and refresh_token again
~~~

Such a design hands tokens to anyone who can **reconstruct the request** after `C1` was used. The PKCE verifier is a **transaction secret**, not a permanent client identity; if both verifier and code leak, an attacker could still fetch tokens from an "idempotent cache."

**Distinguish:**

- **Idempotent internal grant creation:** internal processing can use a key/unique constraint to guarantee **two grants are never created**, even if a worker retries after a crash.
- **OAuth external token exchange:** for `grant_type=authorization_code`, a code **must not redeem successfully more than once**; returning the token bundle to a replayed request violates single-use intent unless governed by a separately specified and reviewed security extension. Never invent such an extension as default behavior.

### 10.2. HTTP 200 Lost After Commit

The client sees:

~~~text
POST /token ... code=C1 -> timeout
~~~

It **does not know** whether the AS committed the grant. Safe behavior:

1. Never treat a timeout as "the AS definitely did not process it."
2. Never spawn multiple concurrent polls/retries with `C1`.
3. Halt the transaction or apply a **standardized/approved retry policy** that still accepts `invalid_grant` if the code was already used.
4. If no tokens were received, **start a new Authorization Code Flow** per user/session policy.
5. Log the timeout/unknown outcome with a correlation ID containing no code.

If a valid response arrived and the RP crashed **after securely persisting tokens** but before setting the session cookie, the app can recover local state per transaction policy; that is distinct from **re-exchanging `C1` at the AS**.

### 10.3. Never "Unlock" a Code When the Token Service Errors

A variant:

~~~text
AS claims code C1.
Token signing service times out.
AS sets C1 back to ISSUED.
Attacker and legitimate client race C1 again.
~~~

If the AS does not know whether the token signing service committed or emitted an AT/RT, resetting the code can **cause a second issuance**. Design **durable issuance state / outbox, unique grant identities, and transaction fencing**; when uncertain, fail closed and require fresh authorization rather than optimistically reopening the code.

### 10.4. Intentional Retries Must Still Be Checked Under Concurrency

A buggy client might hit `/token` from two pods at the same time. If both return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"access_token": "..."}
~~~

then the test **fails**, even if the returned AT strings are identical. Two successful redemptions for the same code violate one-time semantics; never excuse it with "it's the same token so it's safe."

### 10.5. Returned Errors vs. Distinguishing Causes in Internal Telemetry

Per RFC 6749, the token endpoint typically returns `invalid_grant` when an authorization code is invalid, expired, already used, mismatched on redirect URI, or bound to another client. The AS must not leak sensitive details externally:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
~~~

For invalid **client authentication**, `invalid_client` and distinct HTTP semantics may be appropriate. **Internal metrics** can differentiate `code_reused`, `code_expired`, `redirect_mismatch`, `pkce_mismatch`, and `client_mismatch` without leaking raw codes, verifiers, user PII, or whether a specific code exists to unauthorized callers.

### 10.6. Revoking Issued Tokens Upon Detecting Reuse

RFC 6749 states that the AS **SHOULD revoke when possible all tokens previously issued based on a reused code**. Deciding whether to pull a grant because replay came from a retry bug versus theft must follow the spec and threat model—it is **never** a reason to allow replay.

A policy:

~~~text
If state == REDEEMED and same code observed:
    deny new redemption
    record replay event with code fingerprint and client identity
    lookup grant issued from the code
    revoke or quarantine associated tokens when possible/policy requires
    alert if frequency/source/risk suggests compromise
    avoid detailed token existence leakage to caller
~~~

**Never** let an attacker lacking valid client binding trigger arbitrary token family revocations merely by sending random code IDs. Client/PKCE checks, attack evidence, and anti-probing DoS defenses must be designed alongside "revoke on replay."

## 11. Spring Authorization Server: Registration and Token Endpoint Protections

Spring Authorization Server (SAS) supports Authorization Code Flow, PKCE, and the token endpoint via provider classes. The APIs below reflect **Spring Authorization Server versions with `RegisteredClient`, `ClientSettings`, and `OAuth2AuthorizationService`**; verify exact compatibility against your deployed version.

### 11.1. Registering a Confidential Web Client with Mandatory PKCE

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.oidc.OidcScopes;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;

class SalesClientRegistration {
    static RegisteredClient create(
            PasswordEncoder encoder,
            String secretFromSecretManager) {

        return RegisteredClient.withId(UUID.randomUUID().toString())
                .clientId("sales-dashboard")
                .clientSecret(
                        encoder.encode(secretFromSecretManager))
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                        AuthorizationGrantType.AUTHORIZATION_CODE)
                .authorizationGrantType(
                        AuthorizationGrantType.REFRESH_TOKEN)
                .redirectUri(
                        "https://client.example.test/login/oauth2/code/company")
                .scope(OidcScopes.OPENID)
                .scope("orders.read")
                .clientSettings(ClientSettings.builder()
                        .requireProofKey(true)
                        .requireAuthorizationConsent(true)
                        .build())
                .tokenSettings(TokenSettings.builder()
                        .accessTokenTimeToLive(Duration.ofMinutes(5))
                        .refreshTokenTimeToLive(Duration.ofHours(8))
                        .reuseRefreshTokens(false)
                        .build())
                .build();
    }
}
~~~

**Explanation:**

- `requireProofKey(true)` mandates PKCE for this client per the SAS contract.
- `client_secret_basic` authenticates the confidential client; the secret must come from a protected store, never committed.
- `authorization_code` and `refresh_token` are **different grants**; refresh tokens have their own rotation/replay protection.
- `requireAuthorizationConsent(true)` controls the **consent UI**, not code replay protection. You can set it to `false` for a first-party baseline per policy **while still enforcing single use**.
- Access/refresh TTLs are **example values**; do not assume authorization code TTL equals `accessTokenTimeToLive`.

Authorization code lifetime/state is governed by the AS authorization service / token configuration depending on version; check dedicated code-TTL configuration in SAS rather than inferring it from `TokenSettings.accessTokenTimeToLive`.

### 11.2. Public Client with PKCE

~~~java
RegisteredClient publicNative = RegisteredClient.withId(
            UUID.randomUUID().toString())
        .clientId("sales-mobile")
        .clientAuthenticationMethod(
                ClientAuthenticationMethod.NONE)
        .authorizationGrantType(
                AuthorizationGrantType.AUTHORIZATION_CODE)
        .redirectUri("com.example.sales:/oauth2redirect")
        .scope("orders.read")
        .clientSettings(ClientSettings.builder()
                .requireProofKey(true)
                .build())
        .build();
~~~

This is an illustrative **public native** sample. In production, native redirects must comply with RFC 8252 and platform/app-link registration. Never embed a static client secret in the app; use only `client_id` + PKCE per public-client policy.

### 11.3. Must Test the Authorization Service Implementation Under Concurrency

AS implementations may use:

- `InMemoryOAuth2AuthorizationService` for demos/tests.
- `JdbcOAuth2AuthorizationService` or a version-appropriate persistence adapter.
- A custom `OAuth2AuthorizationService` backed by a database/Redis/distributed store.

**Never assume** "we use Spring SAS so code exchange is atomic in every multi-node topology." Prove it via **integration tests against your real datastore, isolation level, cache/failover, and token provider**. A per-pod in-memory service is **not** a production shared transaction store.

When writing custom providers/services, preserve all Spring validations: client authentication, authorization code grant, PKCE, redirect/client binding, and token profiles. Never override `OAuth2AuthorizationCodeAuthenticationProvider` just to bypass reuse checks or return cached tokens.

### 11.4. Token Issuance Policy Must Still Enforce AT Audience

After `C1` is redeemed successfully, SAS can issue a JWT/opaque AT for an RS. The AS must bind issued scopes/resources/audiences to the approved authorization grant rather than trusting `scope=orders.admin` added by the client during token exchange. The RS must:

- Verify JWT issuer, signature, audience, expiry, token type/profile, and `orders.read`; or
- Use trusted introspection for opaque ATs and verify `active`, audience, scope, and ACLs.

**Proper authorization code replay protection does not replace access-token replay protection.** A bearer AT stolen after issuance can still be replayed at the RS without sender constraints or revocation/state controls.

## 12. Spring Security OAuth2 Login on the Client: Never Exchange the Code Twice

### 12.1. OIDC Client Registration

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company:
            issuer-uri: https://auth.example.test
        registration:
          sales-dashboard:
            provider: company
            client-id: sales-dashboard
            client-secret: INJECT_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - orders.read
~~~

`INJECT_FROM_SECRET_MANAGER` is only a placeholder. For confidential backends, store tokens/`code_verifier` and client secrets in **server-side protected state**, never exposing them to client logs.

### 12.2. OAuth2 Login Filter Flow

~~~java
@Configuration
@EnableWebSecurity
class WebSecurity {
    @Bean
    SecurityFilterChain chain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated());
        http.oauth2Login(Customizer.withDefaults());
        return http.build();
    }
}
~~~

Spring Security handles authorization request/response correlation and code exchange inside the OAuth2 Login stack; **do not** add a custom MVC callback controller on the same `/login/oauth2/code/{registrationId}` path that also calls the token endpoint. Two handlers processing one callback easily cause duplicate redemptions.

### 12.3. Verify Real PKCE Requests

In versions providing this API:

~~~java
@Bean
OAuth2AuthorizationRequestResolver pkceResolver(
        ClientRegistrationRepository registrations) {
    var resolver = new DefaultOAuth2AuthorizationRequestResolver(
            registrations, "/oauth2/authorization");
    resolver.setAuthorizationRequestCustomizer(
            OAuth2AuthorizationRequestCustomizers.withPkce());
    return resolver;
}
~~~

Depending on version/client type, wire this resolver into `oauth2Login(...authorizationEndpoint(...))` and verify that the browser `/authorize` request actually carries `code_challenge_method=S256`. **Never** merely see a bean exists and assume the code verifier was stored and exchanged properly.

The client must not generate a new `code_verifier` inside the callback; it must retrieve the **original verifier** stored for the `state` authorization transaction. If state/session is lost, abort the flow—never brute-force verifiers or reuse a verifier from another transaction.

### 12.4. Redirect to a Clean Page After Callback

After exchange succeeds, the application should redirect the browser away from the URI containing `code` and `state` to an application landing URL. If the callback is retried due to network issues, the client displays a transaction-completed or restart message, **never** sending `POST /token` a second time. The AS token endpoint must still block replay even if the client misbehaves.

### 12.5. Distributed Sessions and Multiple Instances

With multiple Spring app pods:

1. Session / authorization request repositories need a shared strategy or reliable session affinity.
2. `code_verifier` and `state` must bind to the exact transaction/browser.
3. Duplicate callbacks need an **atomic claim** in shared state, not just `synchronized`.
4. Callback handling should separate `WAITING`, `EXCHANGING`, `COMPLETED`, and `UNKNOWN`.
5. Never print raw codes/verifiers in `AuthenticationException` or error redirects.
6. If the client does not know the outcome and holds no tokens, start a fresh flow per policy.

### 12.6. Do Not Confuse HTTP Retries with Refresh-Token Rotation

After a successful login, the client can use an RT to request new ATs when allowed by the AS. That is a **`grant_type=refresh_token`** request, never reusing `grant_type=authorization_code` and `C1`. RT rotation also has its own reuse detection; you cannot "quick-relogin" using an already-used code.

## 13. Client-Side Anti-Replay Also Depends on Right Issuer and Response

### 13.1. OAuth Login CSRF via Authorization Code Injection

An attacker attempts to feed a callback containing a code from the attacker's authorization transaction into Alice's browser. If the RP fails to check `state`/session binding, it can cause **login session confusion**: Alice gets logged into the attacker's account.

PKCE mitigates some injection attacks, yet the RP **must still verify `state`/transaction** and issuer. Never map roles or users into a session based on an unexchanged/unverified `code`.

### 13.2. Callback with Code Against a Rogue URL

If an RP supports something like:

~~~text
/callback?code=C1&tokenEndpoint=https://attacker.example.test/token
~~~

and sends `code_verifier` / client secrets to a user-supplied token endpoint, an attacker can steal credentials. The token endpoint must come from a verified **trusted client registration / OP discovery**, never from browser query parameters or an unverified `iss`.

### 13.3. Redirect URI and Open Redirects

A registered redirect URI like `https://client.example.test/redirect?next=...` with an open redirect can **leak the code externally**. The AS must enforce exact redirect registration; the RP must eliminate open redirects and fragment leakage. PKCE is an additional defense layer, **not a license to ignore code leakage**.

### 13.4. OIDC ID Token and `nonce`

In the OIDC Authorization Code Flow:

~~~text
Authorization request: scope=openid, nonce=N1 (if used)
ID token: signed, iss=expected, aud=client_id, nonce=N1
~~~

The RP verifies the ID token signature, issuer, audience, expiry, and `nonce` when sent/required. **OIDC `nonce` does not mark authorization code `C1` as `USED`** and does not replace CAS at the AS. An attacker could replay `C1` even with an unchanged nonce; the token endpoint must still reject subsequent uses.

### 13.5. Multi-Issuer Setups and RFC 9207 Authorization Response `iss`

When an RP trusts multiple ASs/OPs, the response can carry an issuer identifier per RFC 9207 or an equivalent OIDC mechanism. The RP must:

- Map `state` to the expected AS and client registration.
- Compare authorization response issuer (when present/required) against the expected issuer.
- Call only the token endpoint configured for that transaction.
- Verify the ID token issuer after token exchange.
- Never send a code/verifier to other ASs to "see which endpoint accepts it."

This is **AS mix-up defense**, independent of how each AS handles code replay.

### 13.6. PAR/JAR/JARM Protect Requests/Responses but Still Require Single Use

OAuth Pushed Authorization Requests (PAR), JWT-Secured Authorization Request (JAR), and JWT-Secured Authorization Response Mode (JARM) reduce tampering, leakage, and substitution in supported profiles. However, **the authorization code remains a one-time credential**: the AS must still enforce code lifecycle state at the token endpoint.

Never assume a signed authorization response (JARM) allows exchanging a code multiple times. Those advanced profiles address **message integrity/binding**, not redemption state.

## 14. Threat Model: What Can the Attacker Know?

You cannot select controls simply by saying "the code is secret." Classify what credentials an attacker has obtained.

### 14.1. Attacker Knows Only `client_id`

`client_id` is usually a public identifier; knowing it **does not** allow calling the token endpoint to get ATs from someone else's code. The AS must verify code existence, client binding, redirect, expiry, and PKCE, plus client authentication for confidential clients.

What stops attackers from **guessing codes** is entropy, attempt rate/timeouts, and token endpoint rate limits. Never treat `client_id` as a secret.

### 14.2. Attacker Has the Code Without the PKCE Verifier

**Goal:** exchange `C1` for Alice's tokens.

**Control:** proper PKCE `S256` makes the token endpoint reject wrong `code_verifier` values even while the code is unused. Neither client nor server may print verifiers in logs, session analytics, or browser URLs.

**Residual risk:** the attacker can generate load, try online brute force, or attempt to break the flow if the AS mistakenly treats a failed verifier as "code consumed." The AS should separate failed verification from successful redemption, rate-limit appropriately by issuer/client/source/correlation, and prevent token probing.

### 14.3. Attacker Has Both Code and Verifier, Without Confidential Client Authentication

If `sales-dashboard` is a confidential backend using `client_secret_basic`, mTLS, or `private_key_jwt`, the attacker still lacks the client credential to exchange the code. This is **defense in depth**.

Never assume first-party mobile/SPA apps enjoy this layer: native/SPA apps are usually **public clients**, and secrets embedded in apps are insecure.

### 14.4. Attacker Has the Full Token Request Before the Client

Suppose an attacker compromises browser JS via XSS and steals `C1+V1`, or compromises a BFF/proxy to capture client authentication too. They submit a valid request first:

~~~text
T0 AS issues C1 for Alice.
T1 Attacker steals C1, V1, client authentication context.
T2 Attacker redeems C1; gets G1 tokens.
T3 Legitimate RP tries C1; receives invalid_grant.
~~~

The AS enforced **single use** properly—only one party won—yet the attacker got the tokens. Therefore, **replay protection does not mean stopping the fastest caller**; you still need code/verifier confidentiality, sender constraints where appropriate, token revocation, and replay anomaly detection. When the legitimate RP receives `invalid_grant`, do not merely show an error and ignore the sign of compromise.

### 14.5. Attacker Obtains Only the AT After Issuance

The code is consumed, and the attacker lacks `C1`. They can still replay a **bearer AT** to `orders-api` while the AT is unexpired and accepted by the RS. Code replay controls **do not help here**; rely on AT TTL, audience/scope, RS authorization, DPoP/mTLS-bound tokens if supported, and AS/RS revocation policy.

### 14.6. Attacker Obtains the RT

An attacker holding an RT can obtain fresh ATs per grant policy without needing the old authorization code. Defend with RT rotation / token-family replay detection, sender constraints, and revocation. Never let a client replay `C1` to "recover" a revoked RT.

### 14.7. Internal Attacker Controls an AS Replica

If Pod-B runs outdated code lacking CAS, it could accept duplicate `C1` even though Pod-A protects properly. Enforce **a single shared enforcement point** at the durable store / token-issuance boundary, audit deployments/versions, and fail closed when the store is unavailable.

### 14.8. Attacker Triggers a Race via Request Flooding

A single code `C1` can be hit with hundreds of `POST /token` calls within milliseconds. If the AS checks and issues tokens non-atomically, concurrency makes the flaw trivial to exploit.

Design for **worst-case interleaving**, not just sequential request tests. Rate limiting only reduces load; it **does not** replace the atomic one-winner guarantee (two requests within the limit can still race).

### 14.9. Attacker Uses Another Client or Redirect

The token endpoint must reject even while `C1` is unused. A code belonging to `sales-dashboard` cannot be exchanged by `finance-dashboard`. Validate redirect against the original request rather than allowing arbitrary same-host prefix matches.

### 14.10. Attacker Reuses Token Responses via Logs/Caches

If a reverse proxy/cache caches `POST /token` responses and serves them on matching bodies, an attacker can receive tokens via **cache replay** without the AS seeing a second request. Prevent caching of token responses at shared intermediaries, set `Cache-Control: no-store` per OAuth semantics, and protect TLS, logs, and response credentials.

## 15. Telemetry, Replay Detection, and Avoiding Secret Leakage

### 15.1. Actionable Metrics

| Illustrative Metric | Purpose | Notes |
| --- | --- | --- |
| `authorization_code_issued_total` | Codes issued by AS per client/AS region | Never log raw codes |
| `authorization_code_redeemed_total` | Successful code redemptions | Avoid double-counting on response retries |
| `authorization_code_reused_total` | Attempts with already-consumed codes | Correlate by client/version/region/risk |
| `authorization_code_expired_total` | Codes submitted after `expires_at` | Spot latency or browser UX issues |
| `authorization_code_pkce_failed_total` | S256 verifier mismatches | Attacker interception or client state bug |
| `authorization_code_client_mismatch_total` | Client binding mismatches | Detect mix-up or probing |
| `authorization_code_redirect_mismatch_total` | Redirect binding mismatches | Often config drift or attack |
| `authorization_code_atomic_conflict_total` | CAS affected rows=0 due to concurrent redeem | Proves one worker lost, not double-issuance |
| `token_response_unknown_outcome_total` | Client timeout/reset after `POST /token` | Track retry/callback handling |
| `authorization_code_replay_revoke_total` | Grants/tokens revoked on code reuse per policy | Measure false positives and incidents |
| `token_exchange_issuance_duplicate_total` | Unique grant constraint violations | **Security alert**; investigate multi-node race |

Metric names are **examples**, not Spring/RFC standard metrics. Never put `code`, `code_verifier`, raw tokens, client secrets, emails, or `sub` directly into labels.

### 15.2. Minimal Secret-Free Audit Event

~~~json
{
  "event": "authorization_code_redemption",
  "decision": "DENIED",
  "reason": "CODE_ALREADY_REDEEMED",
  "issuer_ref": "company-as-prod",
  "client_registration_ref": "sales-dashboard",
  "code_fingerprint_ref": "<non-reversible-protected-reference>",
  "authorization_grant_ref": "<protected-grant-reference>",
  "as_region": "region-a",
  "policy_version": 4,
  "correlation_id": "<opaque-correlation-id>"
}
~~~

This is not an RFC schema; depending on legal/PII retention rules, not every field is needed on every event. `code_fingerprint_ref` must not enable brute-forcing or recovering the raw code. If codes have high entropy, hashes/HMACs for correlation can work, provided the store is protected and fingerprints are not exposed publicly.

### 15.3. Distinguishing Client Bugs from Compromised Codes

| Signal | Likely a Bug | Likely an Attack |
| --- | --- | --- |
| Two identical POSTs under same client correlation ID after timeout | Proxy retry / duplicate callback | Attacker holds full request or shared logs |
| Code redeemed from an unfamiliar source before legitimate client | Unlikely in normal user flows | Code/verifier/client credential compromise |
| Repeated wrong PKCE verifiers across many codes | Client losing transaction state | Code interception/probing |
| Cross-client/redirect mismatches spike after deploy | Client config drift | Attempted code substitution/mix-up |
| Reuse spread across regions/pods | Distributed bug or retry fanout | Coordinated replay flooding |

You cannot determine intent with certainty from HTTP logs alone; security response prioritizes **denying the second redemption and containing impact**. Never send raw codes or ATs to helpdesk "to check."

### 15.4. Never Let Telemetry Leak Codes

Frequently overlooked sources:

- NGINX/access logs recording full `$request_uri`.
- Application exceptions logging `HttpServletRequest.getQueryString()`.
- APM tracing capturing form fields `code`, `code_verifier`, and `client_secret`.
- Debug HTTP clients logging `Authorization: Basic` and token responses.
- Browser analytics recording callback URLs.
- Support tickets attaching screenshots or copied links containing `code`.

Apply redaction at **every hop**. Even expired codes must not continue leaking in logs because logs might also capture verifiers or credentials, or establish bad hygiene.

## 16. Edge Cases in Distributed Environments

### 16.1. Clock Skew Across AS Nodes

A code expires at 10:00:30 per node A, while node B's clock lags 30 seconds behind. Without clock consistency at the token endpoint, an expired code might be accepted in one region.

Mitigations:

- Synchronize clocks via NTP and monitor clock drift.
- Use trusted server time when evaluating expiry inside atomic transactions where appropriate.
- Never inflate code TTLs indefinitely to "fix clock errors."
- Test boundaries before, at, and after expiry under node skew.

### 16.2. Database Isolation and TOCTOU

With insufficient transaction isolation levels and split `SELECT ... THEN INSERT TOKEN` logic, two workers can both see `ISSUED`. Use **conditional `UPDATE` / unique issuance constraints / row locks** appropriate to your DB, and check **affected rows**. Starting a transaction alone does not solve races without serialization or conflict detection.

### 16.3. Replication Lag and Read Replicas

Never read an eventually consistent read replica to decide a code is `ISSUED` and then issue tokens against the primary. A replica might not yet show `REDEEMED` from the first request. If replicas are read at all, restrict them to non-security analytics; **redemption must run against the authoritative write path**.

### 16.4. At-Least-Once Queue Delivery

If the AS uses a job queue to sign/persist tokens, a worker can receive the same issuance job twice after a crash or lost ack. Use a durable job ID bound to the code fingerprint / unique grant identity and an **idempotent internal commit** that never spawns a second RT/token family. Never return token responses from **two** succeeded jobs to the client.

### 16.5. TTL Cleanup Running Before Audits/Replay Detection

If cleanup deletes records immediately at expiry, the AS loses visibility into whether a token was ever redeemed. That does not affect single use if expired codes cannot be exchanged, yet it weakens replay detection and incident response. Retain bounded tombstones and revocation mappings where needed, balancing retention and PII policies.

### 16.6. AS Deployment Rollback

Version N supports atomic consumption; version N-1 uses read-then-write. Rolling back to N-1 while multiple replicas run can reintroduce code replay. Enforce **schema/constraint safeguards in the shared store**, compatibility tests, and deployment policies blocking weaker versions from bypassing CAS.

### 16.7. Gateway Retries When Request Body Was Already Processed

A proxy may see a connection reset without knowing the upstream committed. Retrying to Pod-B can cause double redemption if the AS is weak. Configure gateways not to blindly retry authorization-code grant POSTs; **the AS must still enforce one-winner** against any caller.

### 16.8. Same Code Across Different Issuers

Two ASs might coincidentally generate an identical code string in test fixtures or formats; the **issuer namespace** is part of the trust context. An RP must never send one code to multiple ASs "to see which accepts it." AS records and token responses must also be partitioned by issuer/client so consent/grants from issuer A never apply to issuer B.

### 16.9. Repeating an Authorization Request Is Not Code Replay

If Alice initiates two **distinct authorization transactions**, the AS can issue **two distinct codes** `C1` and `C2`, each exchanged once for its respective grant/policy:

~~~text
Authorization request R1 → code C1 → one successful exchange.
Authorization request R2 → code C2 → one successful exchange.
~~~

This is not replaying the same authorization code. If the product limits concurrent sessions/grants, that is a **separate session/token issuance policy**, not a reason to require every user to log in only once.

### 16.10. High Availability and Fail Closed

When the authoritative code state store is unreachable, the AS **cannot prove the code has not been consumed**. Never fall back to local memory and keep issuing tokens. Return a controlled server error, let the client restart the flow when needed, and restore store/transaction state before accepting new redemptions.

## 17. Authorization Code Replay Test Matrix (65 Cases)

The test harness should include:

- A test AS with authorization/token endpoints, 2+ nodes, shared code/grant state, and a test signing/token provider.
- Confidential web client A, public mobile/SPA client B, differently registered client C, two redirect URIs, and two AS issuers.
- Fake clock, deterministic fault injection, database transaction hooks/barriers, and restart/failover simulation.
- A token issuance audit or unique-grant table to count **committed successful grants**; **never count HTTP 200s alone**.
- A test RS proving access tokens carry proper audience/scope and that ATs are not confused with authorization codes.

Never use production secrets or tokens. Write **positive/negative pairs**; a broken implementation that "always returns 401/`invalid_grant`" proves nothing about replay protection.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| R01 | Valid code `C1`, client A, right redirect, right S256 verifier, unused | **One** successful redemption |
| R02 | Resend `C1` after R01, exact same body | `invalid_grant`; **no** second token issuance |
| R03 | Resend `C1` with different `code_verifier` | No tokens issued; does not bypass consumed status |
| R04 | Resend `C1` from different IP/device with all request fields | No tokens issued; log appropriate security event |
| R05 | `C1` expired even if never redeemed | `invalid_grant`, no tokens issued |
| R06 | `C1` unexpired but already redeemed | `invalid_grant`; unexpired TTL does not permit reuse |
| R07 | Client A's code `C1` sent in client C's token request | Reject cross-client binding |
| R08 | Wrong confidential client secret | Reject client auth; no AT issued |
| R09 | Public client B omits client secret with valid registration/PKCE | Succeeds once per public-client policy |
| R10 | Public client B attempts `client_secret=hardcoded` instead of PKCE | Static secret does not justify skipping PKCE |
| R11 | Token request redirect URI differs from authorization request | `invalid_grant` or appropriate error |
| R12 | Redirect URI differs by trailing slash/query despite same host | Reject when it fails exact registered/request URI match |
| R13 | Redirect URI contains open redirect to attacker | Security test blocks redirect/callback leakage |
| R14 | RP callback missing or wrong `state` | RP neither exchanges code nor creates session |
| R15 | Callback `state` belongs to another transaction while code is active | RP rejects session mismatch |
| R16 | Already-consumed/replayed callback `state` | RP does not send a second token request |
| R17 | Code from issuer OP-B handled by OP-A token endpoint | Reject / mix-up prevention; do not leak verifier/secret |
| R18 | Authorization response `iss` disagrees with expected issuer in multi-AS | RP rejects per RFC 9207/profile |
| R19 | OIDC ID token `nonce` mismatch when nonce was used | RP creates no session even if code exchange succeeded |
| R20 | Browser callback `code=C1` with user-supplied `sub=admin` | RP ignores browser-supplied sub/role |
| R21 | Token request missing `code_verifier` when `C1` has PKCE challenge | Reject; no tokens issued |
| R22 | Token request verifier mismatches S256 challenge | Reject; no tokens issued |
| R23 | Client sends `code_challenge_method=plain` against S256 policy | AS rejects authorization request when profile requires S256 |
| R24 | Verifier matches S256/ASCII/unpadded Base64url | AS accepts if all other conditions pass |
| R25 | Verifier too short / invalid charset / wrong type | AS rejects per PKCE syntax |
| R26 | Verifier from transaction T2 paired with `C1` from T1 | PKCE mismatch; no tokens issued |
| R27 | Attacker holds `C1` without `V1` and tries multiple verifiers | No successful redemption; rate limiting/monitoring |
| R28 | Attacker holds `C1+V1` without confidential client auth | No successful redemption |
| R29 | Attacker holds `C1+V1` + client auth and redeems before RP | At most one winner; incident monitoring when RP hits used code |
| R30 | Token endpoint requests `scope=payments.admin` beyond `C1`'s grant | Do not grant scopes outside approved authorization |
| R31 | Token endpoint requests `resource=payments-api` when `C1` was for orders | Do not expand audience |
| R32 | Code `C1` cancelled by AS policy / user cancellation before redemption | Reject |
| R33 | Two **concurrent** token requests with `C1` on one pod | At most one committed issuance |
| R34 | Two requests with `C1` across **two AS nodes** | At most one committed issuance; loser rejected |
| R35 | 100 requests with `C1` bypassing rate limits race CAS | No more than one grant/token issuance |
| R36 | Two workers both read `ISSUED` before a barrier | Atomic CAS allows only one worker to win |
| R37 | CAS affected rows=0 | Never invoke token mint/issue for the loser |
| R38 | Transaction retried after deadlock/serialization failure | Never creates a second grant; safe recovery |
| R39 | Redis `GETDEL` runs once while separate token store fails | Recovery never creates duplicate grants |
| R40 | Redis failover/replica lag after token commit | Code never reverts to redeemable |
| R41 | Multi-region simultaneous AS redemption | One authoritative winner; no double-issuance |
| R42 | Stale read replica reports `C1` still unused | Write path / CAS blocks duplicate |
| R43 | Queue worker receives issuance job twice | Unique grant identity blocks second token family |
| R44 | Signing service fails **before commit** after code was claimed | No duplicate mint; AS fails safely; client may need a new flow |
| R45 | Token grant committed, HTTP 200 lost | Client outcome unknown; AS rejects reusing `C1` |
| R46 | RP auto-retries identical `C1` body after timeout | AS rejects second attempt; never resend tokens from unreviewed cache |
| R47 | Reverse proxy retries `POST /token` to another pod | One-winner holds despite proxy retry |
| R48 | Idempotency cache returns AT/RT for replayed `C1` | Security test **must detect and forbid** this behavior |
| R49 | RP already stored tokens while browser refreshes callback URL | Do not resend exchange request; clean redirect |
| R50 | RP duplicate callback hits two replicas for same transaction | Client single-flight / transaction claim; AS still one-winner |
| R51 | RP starts new authorization transaction `C2` after `C1` timeout | `C2` can be redeemed once if user/grant policy allows |
| R52 | Two codes `C1`/`C2` from two valid authorization requests | Each code redeems at most once; not mistaken for same-code replay |
| R53 | `C1` replayed after expiry and tombstone cleanup | No tokens issued even without a record |
| R54 | `C1` reused after commit with grant `G1` to trace | Internal detection maps fingerprint→`G1`; external response hides `G1` |
| R55 | AS policy revokes tokens issued from `C1` when code reused | When feasible, revocation runs within proper scope; no new mints |
| R56 | Attacker randomly probes unknown codes | Do not leak user/token existence; rate-limit and prevent arbitrary revocations |
| R57 | Clock skew across AS nodes near `expires_at` | Do not accept expired codes per authoritative policy |
| R58 | AS state store outage | Fail closed; never fall back to local memory to issue tokens |
| R59 | Deployment rollback to provider version lacking CAS | CI/security tests block duplicate issuance before rollout |
| R60 | `code` or `code_verifier` appears in gateway/APM logs | Redaction test catches and fixes |
| R61 | Raw `Authorization: Basic` and token response logged | Redaction/security test catches |
| R62 | Token response cached by shared intermediary on request body | Never re-serve tokens to replay callers |
| R63 | AT with valid issuer/aud/scope sent to RS | RS validates AT/purpose/ACL without needing the code |
| R64 | Authorization code or OIDC ID token sent as bearer to RS | RS rejects wrong token type/purpose |
| R65 | RT rotation reuse after successful login | AS RT-family replay protections operate independently; never reuse `C1` |

### 17.1. Positive Control Required Before Testing Replay

A test `R02` is meaningful only if `R01` successfully exchanged the code in the same environment:

~~~text
Create fresh code C1 bound to client A, redirect R, challenge S256(V).
Redeem C1 with valid client A + R + V:
    require exactly one HTTP 200 with verified tokens
    require exactly one committed authorization grant.
Redeem C1 again with the same A + R + V:
    require non-success invalid_grant
    require committed grant count remains one
    require no second AT/RT family is minted.
~~~

If both attempts fail due to bad JWKS/secrets/config, you have **not** tested replay semantics.

### 17.2. Race Test with a Synchronization Barrier

~~~text
Setup code C1 state=ISSUED.

Worker A:
    validate client+redirect+PKCE
    wait at pre-CAS barrier
Worker B:
    validate same client+redirect+PKCE
    wait at pre-CAS barrier

Release:
    concurrently CAS ISSUED -> REDEEMED

Assertions:
    success count == 1
    failure count == 1
    committed grants == 1
    minted ATs == 1
    minted RT families <= 1
    no unauthorized token response for loser
~~~

Use a **real shared database/Redis/authorization service** in the test, with two processes/nodes where applicable. `synchronized` inside one JVM does not simulate multi-node production races.

### 17.3. Testing Token-Response Loss

~~~text
1. Client sends C1, V1 to token endpoint.
2. AS validates and commits G1, marks C1 redeemed.
3. Fault injector drops HTTP 200 response before client receives it.
4. Client records UNKNOWN outcome, no authenticated session/token.
5. Client retries C1 only to test AS defense:
       AS responds invalid_grant, no second issuance.
6. Client starts new authorization flow C2 per policy.
7. AS issues G2 only if C2 represents a new valid grant.
~~~

A lost response **does not permit the AS to return `G1` tokens to a replay request** just because the body matches. If the AS has internal crash recovery, also test unique issuance keys, outbox processing, and lease fencing.

### 17.4. Testing Client Binding and Verifier with Independent Variables

Keep issuer, code TTL, and user context valid; vary **one condition** at a time:

| Test | What Changes vs. Positive Control? | What It Proves |
| --- | --- | --- |
| Wrong client | `client_id=client-B` | AS code/client binding |
| Wrong redirect | `redirect_uri=other` | AS redirect binding |
| Wrong verifier | `V2` instead of `V1` | PKCE enforcement |
| Wrong issuer | Send code to AS-B | Issuer/client transaction routing |
| Expired code | Fake clock > expiry | TTL enforcement |
| Reused code | Redeem `C1` successfully then reuse | Single-use enforcement |

If a wrong-redirect test also sends a wrong verifier, the error does not prove the **redirect validator** works. Structure assertions in the harness to isolate causes.

### 17.5. Testing Audits and Revoke-on-Reuse Without Enabling Token Probing

After a rejected replay:

~~~text
External response:
    generic invalid_grant; no user/grant/token details.

Internal audit:
    code fingerprint + client registration + reason + correlation ID.

If policy triggers revocation:
    grant tokens associated with C1 are handled only after
    sufficient verified context; do not revoke Alice's tokens because
    an unauthenticated attacker guessed a code string.
~~~

Combine with rate-limit tests, credential leakage tests, and incident playbooks. Returning `invalid_grant` properly is necessary, yet **insufficient** to declare overall operations secure.

## 18. Six Real-World Scenarios with Root-Cause Analysis

### Scenario A: Code Exposed in Access Logs, Blocked by PKCE

**Context:** `sales-dashboard` uses Authorization Code + PKCE S256. The gateway logs `GET /login/oauth2/code/company?code=C1&state=S1`. Someone with log access grabs `C1` and submits it to `/token` without the verifier.

**Observation:**

~~~text
Attacker: code=C1, code_verifier=Vwrong → invalid_grant.
RP:       code=C1, code_verifier=V1     → token response once.
~~~

**Root cause / protection:** PKCE binds `C1` to `S256(V1)` from the transaction. However, having a code/token appear in logs **remains a data-handling incident**; if logs also hold verifiers or credentials, the defense fails.

**Remediation:** redact sensitive queries/bodies at proxies, APM, and frontends; restrict log access and retention. Review replay telemetry, prevent public-client brute force, and test for zero credential leaks. Never conclude "PKCE blocked it so logging codes is harmless."

### Scenario B: Attacker Obtains Both Code and Verifier, Redeeming Before the RP

**Context:** XSS in an SPA steals the authorization transaction state holding `C1` and `V1`. The attacker runs the token exchange before the legitimate client.

~~~text
T0  AS issues C1 for public SPA.
T1  XSS steals C1 and V1.
T2  Attacker redeems C1 successfully, receives AT (and RT if granted).
T3  SPA tries C1, AS returns invalid_grant.
~~~

**Key insight:** AS single use **worked properly**—only one party succeeded—but that party was the attacker. PKCE cannot stop an attacker who steals both the code and verifier.

**Remediation:** reduce XSS/token exposure, allow only trusted scripts, apply proper CSP, restrict RT issuance/browser storage, consider a BFF and DPoP/mTLS-bound tokens per risk, and audit anomalous `invalid_grant` events. Per RFC 6749, the AS **SHOULD revoke when possible** tokens issued from a reused code; review affected scope during incidents.

### Scenario C: HTTP 504 Causes RP to Exchange Code Twice

**Context:** The BFF sends `POST /token` with `C1`; the AS commits `G1` but the gateway drops the HTTP response. The RP retries assuming the request failed.

~~~text
First POST C1 → AS commits, response dropped.
Second POST C1 → AS rejects invalid_grant.
Browser sees login unsuccessful.
~~~

**Root cause:** a network timeout cannot tell whether the AS committed. The **correct behavior** of the token endpoint is rejecting replay, even when inconvenient for UX.

**Remediation:** disable blind automatic retries without semantic guards, detect `UNKNOWN` outcomes, and start a fresh Authorization Code Flow if the client never received/stored tokens. Inside the AS, use durable unique issuance / transactional commits so crashes never spawn a second token family; never return `G1` tokens as an "idempotent response" to a replayed `C1`.

### Scenario D: Two AS Replicas Issue Tokens from One Code

**Context:** Pod-A and Pod-B share a database, yet each pod does `SELECT code.status`, mints tokens, and only then runs `UPDATE status='REDEEMED'`.

~~~text
Pod A SELECT C1 → ISSUED
Pod B SELECT C1 → ISSUED
Pod A INSERT grant G1
Pod B INSERT grant G2
Pod A UPDATE C1 → REDEEMED
Pod B UPDATE C1 → REDEEMED
~~~

**Root cause:** TOCTOU and issuance side effects sit outside an atomic boundary. A final row showing `REDEEMED` **does not prove** only one issuance occurred.

**Remediation:** conditional `UPDATE`/CAS or transaction lock + unique grant issuance key, committing consumption and issuance consistently. Test with 2+ real pods, barriers, and fault injection; assert **one committed grant and at most one successful exchange**. A TTL-based Redis lock alone does not replace durable CAS when the lock can expire mid-flight.

### Scenario E: Attacker's Callback Logs Victim Into Wrong Account

**Context:** The RP skips checking `state`. An attacker grabs an authorization code from their own session and tricks Alice's browser into visiting `/callback?code=attacker-code`. The RP exchanges the code and creates a session logged into the attacker's account in Alice's browser.

**Root cause:** this is **login CSRF / authorization code injection**, not necessarily code reuse. The code may be exchanged **exactly once**, yet attached to the wrong RP browser session.

**Remediation:** RP enforces callback-to-transaction binding via `state`, right issuer/client/redirect/PKCE, OIDC ID token validation, and `nonce` when used. The AS still preserves single use; never rely on one layer to assume the other is sufficient.

### Scenario F: Code Used a Second Time After Failover

**Context:** An AS cluster accepts `C1` in region A and issues an AT. Failover shifts traffic to region B, whose replica state has not yet recorded `REDEEMED`; region B issues another AT when the client/gateway retries.

**Root cause:** the AS relied on **eventual consistency** for one-time redemption or lacked a region-wide unique grant constraint.

**Remediation:** a single authoritative write path for codes, strongly consistent CAS or partition affinity, persistent issuance keys/fencing; when state is unreliable, **refuse to issue tokens** rather than failing open. Test region failover right at the commit boundary, counting both emitted tokens and durable grants. Design recovery so consumed codes are never "restored."

## 19. Pre-Production Checklist and Self-Check Questions

### 19.1. AS Authorization Code Issuance Checklist

1. **Entropy:** Are codes unpredictably generated via CSPRNG / approved mechanism, non-sequential, and free of PII?
2. **Code TTL:** Is there a short policy expiry within RFC 6749's recommended maximum unless an approved exception exists?
3. **One-time:** Does every code permit **at most one successful redemption**, regardless of node or region?
4. **Client binding:** Is the code bound to the registered client and does the token endpoint verify the exact authenticated/request client?
5. **Redirect binding:** Does `redirect_uri` match the authorization request and registered policy?
6. **PKCE:** Is S256 required per client/security policy and is the verifier checked accurately?
7. **Grant scope:** Does token issuance use only approved subject/scopes/resources/tenant, never expanding from the token request?
8. **Issuer trust:** Do codes/grants belong to the right AS issuer with no cross-issuer namespace collisions trusted?
9. **DB constraints:** Are CAS/transactions/unique issuance keys used instead of `read then write`?
10. **Multi-region:** Does your replica/commit/failover strategy preserve single use or fail closed when state is uncertain?

### 19.2. Token Endpoint and Failure Handling Checklist

11. **TLS:** Are authorization/token endpoints served over HTTPS with valid certificate/hostname checks and no trust-all?
12. **Request syntax:** Are `grant_type=authorization_code` and `code` properly form-encoded without mixing RTs/ATs as codes?
13. **Confidential client auth:** Are secret / private-key JWT / mTLS verified per registration where applicable?
14. **Public client PKCE:** No fake static secrets, while enforcing PKCE and redirect rules?
15. **Atomic state:** Validation may run beforehand, yet consume-and-issue has an **atomic winner**?
16. **One response:** Never return AT/RTs for a reused code via an idempotency cache or proxy?
17. **Replay reaction:** `invalid_grant` on duplicates, revoke related tokens when possible per RFC/policy, and enforce abuse controls?
18. **Unknown outcome:** Network timeout after commit never causes the AS to reset the code or mint a new grant?
19. **Expired/invalid:** Reject expired/unknown/revoked codes without leaking token ownership details?
20. **Response:** Token responses excluded from shared caches/logs, protected by HTTPS and proper security headers?

### 19.3. Client/RP Checklist

21. **Browser state:** `state` randomly generated, bound to callback/browser/request, and consumed once?
22. **PKCE verifier:** Stored securely per transaction, never regenerated in callback, never sent in authorization request?
23. **OIDC nonce:** When sent/required, ID token `nonce`/`iss`/`aud`/`exp` verified by the RP before login?
24. **Multi-AS:** Client routes token endpoints from trusted issuer registration, never unverified query strings?
25. **Callback:** No two handlers/pods both exchanging `C1` due to missing transaction claims?
26. **Clean URL:** After login callback, browser redirected to a route free of `code`/`state`?
27. **Retries:** Never auto-retry codes after timeout/5xx like an idempotent POST?
28. **Recovery UX:** On `invalid_grant`/unknown outcome, restart authorization with a fresh code instead of replaying `C1`?
29. **Credential storage:** AT/RT/ID tokens and client secrets kept in client-type-appropriate storage, never URLs or logs?
30. **Domain authorization:** Valid ATs with matching purpose/audience/scope still pass object/tenant ACLs at the RS?

### 19.4. Testing, Observability, and Incident Response Checklist

31. **Positive controls:** Does single code exchange succeed before testing duplicates?
32. **Concurrency:** Tests with two concurrent requests / 2+ nodes / 100+ workers asserting token and grant counts?
33. **Fault injection:** Tested crash after CAS, lost responses, network splits, Redis/DB failover, and queue redelivery?
34. **Replay audit:** Fingerprints/correlation IDs free of raw codes, verifiers, ATs, and RTs?
35. **Security metrics:** Detecting duplicates/reuse, wrong client/redirect/PKCE, and unusual request storms?
36. **Revocation:** Sufficient code→grant mapping to handle issued tokens when replay is detected?
37. **Rolling deploy:** Schema/constraints preserve replay protection even while multiple AS versions run concurrently?
38. **Logs:** Gateways, APM, JS telemetry, and support reports all redact credentials?
39. **Client isolation:** Never share one global PKCE verifier or `state` across multiple browser sessions?
40. **SLAs:** Clear expectations for code TTL, replay response, token revocation, and distributed latency?

### 19.5. Sixteen Self-Check Questions

**Question 1. How many times may an authorization code be exchanged for tokens?**

**At most once successfully.** Any subsequent use must be rejected per RFC 6749; upon reuse, the AS should revoke tokens already issued from that code **when possible**.

**Question 2. Can a code with 2 minutes remaining be reused after already being exchanged at second 10?**

No. `expires_at` only sets a time bound; it does not turn the code into a reusable credential.

**Question 3. What does PKCE S256 protect?**

It binds the code to the **original `code_verifier`** of the authorization transaction. A party holding only the code without the verifier generally cannot exchange it, yet PKCE does not replace the single-use check.

**Question 4. If an attacker holds both the code and verifier, does single use save the user?**

The AS still enforces **one winner**, yet the attacker may redeem before the user. You still need leak prevention, confidential client authentication where applicable, token revocation/monitoring, and sender constraints on the AT if appropriate.

**Question 5. Can `state` and `nonce` replace `code.status=REDEEMED`?**

No. `state` links the RP callback to the authorization transaction; OIDC `nonce` binds the ID token when used. The AS must still track and enforce single-use codes.

**Question 6. The AS receives two concurrent requests with `C1`, both with valid PKCE. May it return two HTTP 200s?**

No. **At most one successful redemption**; durable atomic CAS/transaction/unique issuance constraints must block the second request.

**Question 7. Is a Java `synchronized` block enough for a three-pod AS cluster?**

No. An in-JVM lock does not synchronize across pods; you need shared authoritative state / atomic writes or an equivalent design.

**Question 8. Why is Redis `GETDEL` insufficient when token grants live in PostgreSQL?**

`GETDEL` is atomic only inside Redis; it is not transactional with PostgreSQL issuance and carries failover/partial-commit risks. A durable one-winner issuance boundary is required.

**Question 9. If the token endpoint times out, should the client keep retrying `C1` until it gets HTTP 200?**

No. The AS may already have committed the grant. The client should treat the outcome as unknown and initiate a fresh flow if it holds no tokens, never minting more via replay.

**Question 10. Can the old AT/RT pair be returned when `C1` is reused with the same verifier?**

Not in standard OAuth code flow: that turns replay into a way to extract tokens from an already-consumed credential. Internal idempotency to avoid **double minting** differs from letting an **external repeat redemption** succeed.

**Question 11. Is authorization code replay the same as refresh-token reuse?**

No. A code is a one-time initial grant exchange; an RT has its own refresh/rotation lifecycle and token-family detection. Both need anti-replay, yet follow different semantics.

**Question 12. Is sending an authorization code as a bearer token to `orders-api` valid?**

No. The RS accepts OAuth access tokens with matching purpose/audience/scope/ACL; authorization codes go only to the AS token endpoint.

**Question 13. Why can code replay stem from a benign client bug?**

Browser double callbacks, proxy retries after timeout, queue redeliveries, or two pods handling the same callback can all create duplicate requests. The AS must reject reuse uniformly, while logs/incident handling classify the source.

**Question 14. Does `invalid_grant` after a timeout prove an attacker?**

No. The AS may have committed and the response been lost. It still warrants telemetry and revoke-on-reuse policies, without concluding intent from the error alone.

**Question 15. If an AS issues a validly signed self-contained JWT authorization code, is state still needed?**

Yes, to guarantee **single use**. A signature proves the payload was not tampered with, not that the code has never been redeemed; spent-code tracking or an equivalent atomic mechanism is required.

**Question 16. When a user logs in again and the AS issues `C2` distinct from `C1`, is that replay?**

No. Two distinct authorization grants/requests each get their own code, each redeemable at most once. Limiting concurrent sessions is a separate policy.

## 20. Reference Standards and Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code Grant (Section 4.1), code lifetime/client/redirect binding, **one-time redemption**, and token endpoint `invalid_grant`.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`, `S256`, and defending against code interception.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security BCP, PKCE, authorization code injection/mix-up, refresh token replay, and audience restrictions.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external user-agent, redirect URI handling, and PKCE for native public clients.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): authorization response `iss` to mitigate AS mix-up.
- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests](https://www.rfc-editor.org/rfc/rfc9126): sending authorization requests over a protected back-channel.
- [RFC 9101 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR)](https://www.rfc-editor.org/rfc/rfc9101): request integrity and validation.
- [RFC 9102 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Response Mode (JARM)](https://www.rfc-editor.org/rfc/rfc9102): authorization response integrity/issuer protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking RT/AT; distinct from authorization code replay.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying AT `active` state at RS and revocation freshness.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token replay at RS, distinct from code replay at token endpoint.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT AT purpose, issuer, audience, and token profile at RS.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519) and [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation and token confusion; JWT signatures do not replace AS spent-code state.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting audience/resource during authorization and token issuance.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation/subject/actor and grants distinct from authorization-code redemption.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained ATs and proof replay protection; does not replace single-use codes.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC Authorization Code Flow, ID tokens, `nonce`, and RP authentication.
- [Spring Authorization Server — Core Model Components](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): `RegisteredClient`, `ClientSettings`, `OAuth2AuthorizationService`, and token settings.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): authorization/token endpoints, PKCE, code grant, and extension points.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): client authorization request, callback state handling, and token exchange.
- [Spring Security — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): authorized client management and token lifecycle.
- [Spring Security — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): verifying access tokens at APIs, distinct from authorization code redemption.

**Key takeaway:** **An authorization code in OAuth 2.0 is a short-lived credential that may be successfully redeemed only once.** The AS must bind the code to client/redirect/PKCE/approved grant, verify expiry, and execute **atomic consume-and-issue** on shared authoritative state to block replay across multiple nodes, retries, or multi-region failovers. **PKCE S256** makes a leaked code harder to redeem without the original verifier, yet does not replace the single-use rule and cannot save a user if the attacker steals code, verifier, and client credentials. When a token response is lost after AS commit, the client must never ask the AS to **mint or re-return tokens by reusing the code**; handle the unknown outcome and initiate a fresh authorization if needed. Keep **callback `state`/OIDC `nonce`/issuer validation** distinct from **AS code redemption**, and keep code replay distinct from **bearer AT/RT replay**. Secure deployment requires client, AS, and RS each enforcing their trust boundaries, keeping codes/verifiers out of logs/URLs, maintaining telemetry/revocation policies, and running realistic concurrency and failure-injection tests.
