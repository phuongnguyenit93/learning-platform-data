# Code replay protection

An OAuth client has just received an **authorization code** after the user logged in and granted permissions. The client sends the code to the token endpoint to exchange it for an access token. If an attacker copies that code and resubmits the same request a few seconds later, may the Authorization Server issue another set of tokens? **No. An authorization code must be used strictly once.**

**Code replay** occurs when the same authorization code is presented to obtain tokens multiple times—whether by an attacker, a client retry bug, or concurrent requests. If the Authorization Server accepts an already-used code, a short-lived authorization artifact turns into a mint for multiple access tokens or refresh tokens, violating the boundary of a single authorization grant.

This lesson belongs to the **Authorization Code** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on preventing authorization code replay in OAuth 2.0/OpenID Connect (OIDC), while connecting to trust models and the lifecycle of **JWTs, opaque access tokens, refresh tokens**, issuers, audiences, scopes, storage, revocation, and ways to reduce token theft risk.

After studying this lesson, you will understand why **an authorization code is a short-lived, single-use credential**, distinguish code replay from access/refresh token replay, understand **atomic redemption**, check **client/redirect URI/PKCE bindings**, handle lost token responses, detect incidents, and build a security test matrix.

## 1. What is an authorization code and why can't it be reused?

In the **Authorization Code Flow**, the client redirects the user to the **authorization endpoint** of the Authorization Server (AS). The AS authenticates the user and handles authorization as needed, then sends an **authorization code** to the client's valid redirect URI. The client brings that code to the **token endpoint** to request tokens.

| Artifact | Where is it used? | Purpose | May it be reused? |
|---|---|---|---|
| **Authorization code** | Client sends to AS token endpoint | Single exchange for tokens per approved grant | **No**, strictly once |
| **Access token** | Client sends to Resource Server with matching audience | Access APIs within granted scope and lifetime | Can be used across valid requests until expired/revoked; prevent leaks and replay where applicable |
| **Refresh token** | Client sends to AS token endpoint | Request new access tokens while grant remains valid | Policy-dependent; **rotation** makes each refresh token value single-use |
| **OIDC ID token** | Client / Relying Party | Verify identity authentication result | Never use in place of an access token or authorization code |
| **PKCE code_verifier** | Client sends when exchanging code | Prove exchanger holds secret bound to authorization request | Used for that exact PKCE transaction, not an access token |

**A code is not an access token**: the Orders API must never accept an authorization code in the Bearer header. **A code is also not a refresh token**: it cannot be sent periodically to mint new tokens. A code completes exactly **one** authorization transaction.

Per **RFC 6749**, an authorization code must have a short lifetime and **MUST NOT** be used more than once by the client; a maximum lifetime of **10 minutes is recommended**, not mandatory for every system to keep codes alive for a full 10 minutes. The AS must **deny** the second use; upon detecting multiple uses of a code, the standard also recommends revoking, **when possible**, all tokens previously issued based on that code.

## 2. One valid flow and one replay attempt

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Orders API
    participant X as Replaying Party
    C->>AS: Authorization request + state + PKCE challenge
    AS->>U: Login and authorization when needed
    U-->>AS: Complete
    AS-->>C: Redirect with code C1 and state
    C->>C: Verify state and flow
    C->>AS: POST /token: code=C1 + code_verifier
    AS->>AS: Verify client, redirect, PKCE, TTL
    AS->>AS: Mark C1 consumed atomically
    AS-->>C: Access token AT1; other tokens if permitted
    C->>RS: Bearer AT1
    RS-->>C: Result after permission check
    X->>AS: POST /token: code=C1 again
    AS->>AS: Detect C1 already used
    AS-->>X: invalid_grant; issue no tokens
~~~

Once the token endpoint processes the first request successfully, the code's state transitions from **redeemable** to **consumed**. Every subsequent request using the same code must be rejected, including:

- Retries sent by the same legitimate client due to a timeout.
- Requests sent concurrently by two tabs or two instances.
- Requests from an attacker who extracted the code from callback URLs or logs.
- Requests using the same code while changing scope, redirect URI, or PKCE verifier.

**Identifying duplicate requests solely by IP, User-Agent, or client ID is insufficient.** Many users can share an IP; a client can run multiple instances. You must bind directly to the **code identifier/handle and consumed state** inside the AS.

## 3. Which defensive layers work together against code abuse?

Replay protection **is not just a `used=true` flag**. Both the Authorization Server and client need complementary controls:

| Defense layer | What risk does it mitigate? | Limitation |
|---|---|---|
| **Single-use code** | Exchanging the same code multiple times | Cannot stop an attacker from redeeming the code **before** the legitimate client if other proofs were also stolen |
| **Short expiration** | Holding a code for a long time and redeeming later | While unexpired, bindings and PKCE are still needed |
| **Client binding** | Client B trying to redeem Client A's code | A public client ID by itself is not an authentication secret |
| **Redirect URI binding** | Exchanging code in a callback context differing from the original transaction | Does not replace validating URI at authorization time |
| **PKCE** | Code intercepted while attacker lacks verifier | If both code and verifier leak, PKCE alone cannot stop whoever holds both |
| **Client authentication** | Impersonating a confidential client | Client secrets/keys must be protected and can be compromised |
| **`state` and session binding** | Client accepting an authorization response outside its initiated session | `state` does not replace single-use codes at the AS |
| **Issuer/mix-up defense** | Code sent to wrong AS's token endpoint | Requires trusted issuer configuration and transaction binding |
| **TLS, log, and callback hygiene** | Code/verifier read or spread in transit | Does not fix an AS allowing double code redemption |

Each layer addresses a distinct failure mode. A client with **strong PKCE** paired with an AS allowing **multiple code redemptions** is still broken. Conversely, merely marking codes used without PKCE lets someone who steals a code race to redeem it ahead of the client.

## 4. Short TTL, high entropy, and code state

The Authorization Server should issue **unpredictable authorization codes** with sufficient entropy from a cryptographically secure random number generator or cryptographically protected structure per profile. Codes must not reveal patterns derived from user IDs, timestamps, sequential numbers, or client IDs.

Example lifecycle:

~~~text
09:00:00  AS issues code C1, expires_at=09:05:00
09:00:09  Client validly exchanges C1 => C1 consumed
09:00:10  Another party sends C1 => rejected because already consumed
09:05:01  Unused yet expired code => rejected as expired
~~~

**5 minutes** is only an illustrative TTL. Depending on risk and UX, the AS picks an appropriate limit; RFC 6749 recommends no longer than **10 minutes**. Clock skew or network latency must be handled via consistent time design, **not** by letting expired codes be exchanged for tokens.

Conceptual code record:

~~~text
code_digest:        HMAC-or-hash-of-code-handle
issuer_id:          issuer-shop
client_id:          shop-web
redirect_uri:       https://app.example.org/oauth/callback
pkce_challenge:     <stored-S256-challenge>
pkce_method:        S256
subject_ref:        user-42
granted_scope:      orders:read
approved_audience:  orders-api
issued_at:          <server-timestamp>
expires_at:         <server-timestamp>
status:             ISSUED
redeemed_at:        null
issued_token_refs:  []
~~~

This is a **data model**, not a mandatory schema or a requirement that every AS store codes in a database. An AS may use opaque reference handles, cryptographically protected codes, or other management mechanisms, yet **must still stop double redemption**. Even a self-contained signed (**stateless**) code needs a single-use tracking mechanism or equivalent anti-replay defense; **checking only signature and timestamps is insufficient**.

Codes are short-lived credentials: never write raw codes into logs, analytics, tracing, support tickets, or URLs outside the valid callback. For lookups, use a hashed/HMAC handle with proper data retention policies, never outputting a value usable for redemption.

## 5. Binding to client and redirect URI

**An authorization code is issued to a specific OAuth client**, typically carrying the **`client_id`** and redirect URI from the authorization request. Beyond single-use, the token endpoint must verify these exact bindings.

Initial example:

~~~text
client_id:    shop-web
redirect_uri: https://app.example.org/oauth/callback
code:         C1
~~~

Client A received code C1; Client B cannot exchange C1 merely by knowing the code. Per **RFC 6749**, the AS must ensure the code was issued to the client presenting it; confidential clients must also **authenticate** using their registered method.

In an Authorization Code token request, if **`redirect_uri`** was included in the authorization request, the token request must include **`redirect_uri`** with the **exact same value** as initially sent. The AS enforces this binding:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<code-C1>&redirect_uri=https%3A%2F%2Fapp.example.org%2Foauth%2Fcallback&client_id=shop-web&code_verifier=<verifier-C1>
~~~

The example shows a **public client** to highlight PKCE; confidential clients must authenticate per policy.

| Exchange request | Expected outcome |
|---|---|
| C1, client `shop-web`, matching redirect URI, valid PKCE, unused code | May issue tokens if other checks pass |
| C1, client `other-web`, even on same redirect host | **Reject** |
| C1, right client yet URI has trailing `/` added | **Reject** when mismatching original redirect URI |
| C1, right client/URI yet code already consumed | **Reject** |
| C1, right client/URI yet code expired | **Reject** |

**Exact redirect URI matching** must be enforced by the AS at the authorization endpoint against registered URIs; at the token endpoint, **binding to the exact URI of that code's transaction** must be enforced. Knowing another valid redirect URI registered to the same client **does not** permit exchanging the code with a URI from a different transaction.

## 6. PKCE stops code interception but does not replace single-use

**Proof Key for Code Exchange (PKCE, RFC 7636)** forces the party redeeming an authorization code to prove possession of a random secret bound at the start of the flow.

~~~mermaid
flowchart LR
    C["Client generates secret code_verifier"] --> H["Compute code_challenge = BASE64URL(SHA256(verifier))"]
    H --> A["Authorization request sends challenge, S256"]
    A --> AS["AS stores challenge with code C1"]
    C --> T["Token request: C1 + code_verifier"]
    AS --> V["AS compares S256(verifier) with stored challenge"]
    T --> V
    V --> P{"Matches, code unused, and bindings valid?"}
    P -->|Yes| R["Atomic consume, may issue tokens"]
    P -->|No| X["invalid_grant"]
~~~

Key points:

1. Client generates a high-entropy random **`code_verifier`**, unique per transaction.
2. Client sends the derived **`code_challenge`** (preferring **`S256`**) in the authorization request, **never** sending `code_verifier` at this step.
3. AS associates the challenge with the authorization code.
4. Client holds the verifier inside a secure transaction context and sends it when redeeming the code at the token endpoint.
5. AS verifies the verifier matches the challenge **before issuing tokens**, while confirming the code is unused, unexpired, and matches client/redirect.

If an attacker steals only **code C1**, they usually cannot exchange it because they lack the verifier. If an attacker steals **both C1 and the verifier**, or executes code inside the client's context, PKCE alone can no longer guarantee which party wins. The AS must still permit **only one redemption**, treating repeats as suspicious events.

**Never allow arbitrary PKCE downgrades.** If the authorization request registered a challenge, the token endpoint must not skip checking the verifier or accept a mismatched one. Systems may require **`S256`** rather than supporting weaker methods per policy. PKCE also does not replace **`state`**, issuer binding, redirect URIs, or proper client authentication.

## 7. Protecting client transactions with `state` and issuer

Replay protection at the token endpoint does not stop every attack targeting the **client callback**. The client must still protect the link between the initiated OAuth request and the returning authorization response.

- **`state`**: an unpredictable value bound to the browser/session and OAuth transaction, checked by the client on callback. Mitigates authorization response injection/CSRF.
- **Issuer / Authorization Server binding**: the client must track which AS a flow belongs to and call **that AS's** token endpoint. In multi-AS setups, use **mix-up** defenses such as RFC 9207 if supported by the profile.
- **PKCE verifier**: stored with the transaction; never grab another flow's verifier to attempt code exchange.
- **OIDC `nonce`**: when required by an OIDC flow, verified by the client inside the ID token as an independent binding. Nonce **does not replace** `state` or single-use authorization codes.
- **Redirect URI**: AS performs exact matching on callbacks against registration; the client must never act as an open redirector leaking code/`state`.

Example of a client creating **two parallel transactions**:

~~~text
Flow F1: state=S1, verifier=V1, expectedIssuer=AS1
Flow F2: state=S2, verifier=V2, expectedIssuer=AS1

Callback for F1: code=C1, state=S1
=> use only V1, redirect URI, and token endpoint of F1
~~~

If the client pulls the **"latest verifier"** from a global variable instead of the verifier for that exact `state`, requests can fail or mix contexts. If the client skips `state` checks, an attacker may inject a code from another session into the callback. **Client-side transaction binding and AS-side single-use** are twin security gates that must coexist.

## 8. Atomic redemption: not just check-then-update

This is the core engineering bug in many homegrown Authorization Server implementations:

~~~text
Request A: read code C1, sees status=ISSUED
Request B: read code C1, sees status=ISSUED
Request A: issues token AT-A
Request B: issues token AT-B
Request A: set status=CONSUMED
Request B: set status=CONSUMED
~~~

Both requests receive tokens because **checking state** and **marking the code used** did not happen as a single unified operation. This is a **race condition / TOCTOU** (*time-of-check to time-of-use*).

The core requirement is **atomic consume**: exactly one request may transition an available code to consumed, while every competing request sees the code as no longer redeemable.

### 8.1. A simple state machine

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED: AS creates code C1
    ISSUED --> CONSUMED: One valid exchange request commits
    ISSUED --> EXPIRED: TTL elapsed before use
    ISSUED --> REVOKED: Grant invalidated
    CONSUMED --> REPLAY_DETECTED: Code C1 reappears
    REPLAY_DETECTED --> INCIDENT_REVIEW: Log event and apply policy
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
    INCIDENT_REVIEW --> [*]
~~~

These states are a **conceptual model**, not required to be persisted as identical enum names. **`REPLAY_DETECTED`** may simply be an audit event; the code remains CONSUMED and never reverts to ISSUED.

### 8.2. Transactions and row locks

An implementation approach using a transactional datastore:

~~~text
redeemAuthorizationCode(request):
    client = identifyAndAuthenticateClientAsRequired(request)

    beginTransaction()
        grant = selectCodeByDigestForUpdate(hash(request.code))
        if grant missing:
            deny invalid_grant
        if grant.status != ISSUED:
            recordSafeReplaySignalIfConsumed(grant)
            deny invalid_grant
        if grant.expiresAt <= trustedServerNow():
            deny invalid_grant
        if grant.clientId != client.id:
            deny invalid_grant
        if not exactRedirectBindingMatches(grant, request):
            deny invalid_grant
        if not pkceVerifierMatches(grant, request.codeVerifier):
            deny invalid_grant
        if not currentGrantPolicyAllows(grant):
            deny invalid_grant

        grant.status = CONSUMED
        grant.redeemedAt = trustedServerNow()
        persistConsumptionAndTokenIssueTracking(grant)
    commitTransaction()

    # Only the request that committed successfully may return tokens.
    result = issueAndDeliverTokenSafelyForConsumedGrant(grant)
    return result
~~~

This pseudocode illustrates only the **order of responsibilities**. Real systems must design token issuance state, code→token linkage, and failure recovery so **no tokens are issued if the transaction fails**. If creating/delivering tokens fails after commit, the code may already be consumed: safe recovery means **starting a new flow**, not re-enabling the code or letting retries keep receiving tokens.

### 8.3. Compare-and-swap or unique redemption

Another approach uses a conditional update, conceptual SQL:

~~~sql
UPDATE authorization_codes
SET status = 'CONSUMED',
    redeemed_at = CURRENT_TIMESTAMP
WHERE code_digest = :code_digest
  AND status = 'ISSUED'
  AND expires_at > CURRENT_TIMESTAMP;
~~~

**Only when affected rows equal exactly 1** has the request won the right to consume the code. You must still verify **client, redirect URI, PKCE, and issuer/grant** using trusted data and proper transaction/locking before or alongside consumption; the SQL above **does not enforce all conditions itself**, nor is it copy-paste code for every database.

In distributed systems, an **in-process mutex on one instance** cannot stop other instances handling the token endpoint concurrently. You need shared consistent single-use state, transactions/locking, or an equivalent atomic primitive.

## 9. Mind the order of token issuance, commit, and HTTP response

Avoid three specific failure modes:

**Bug A – issuing tokens before checking code consumption:** two parallel requests can both receive valid tokens.

**Bug B – marking used, rolling back, yet still sending tokens:** the database reverts to ISSUED while the client already received tokens, allowing the code to be exchanged again. Never send a successful token response before the single-use protection state has durably committed.

**Bug C – committed as used, network error drops response:** the client does not know if the AS issued tokens; a retry with the same code must **never mint additional tokens**. When the AS enforces single-use, the client should start a new authorization flow when safe recovery is unavailable.

With self-contained JWT access tokens, signing is very fast, yet that **does not remove the need to track consumed code state**. With opaque tokens, the AS also persists mappings and token state tied to the grant. Code consumption, recording issued tokens, and emitting the response must be coordinated consistently so no race creates multiple token sets from one code.

**Do not turn the Authorization Code grant into an idempotent API returning the same tokens whenever a caller resends an old code**, unless using a specialized mechanism rigorously analyzed for security that still honors single-use semantics. Under standard OAuth flows, an already-used code returns **`invalid_grant`**, not "retry to fetch tokens again."

## 10. HTTP token request, response, and replay errors

A valid code exchange request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<C1>&redirect_uri=https%3A%2F%2Fapp.example.org%2Foauth%2Fcallback&client_id=shop-web&code_verifier=<V1>
~~~

A successful response **strictly for the first valid exchange** might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "<refresh-token-if-issued>"
}
~~~

All values are **placeholders**, not real credentials. **`expires_in=900`** is an illustrative 15-minute access token lifetime, not the TTL of the authorization code or refresh token. The AS issues a refresh token only if the flow/client/policy permits.

After code C1 has been consumed, the client or another party resubmits the same code:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<C1>&redirect_uri=https%3A%2F%2Fapp.example.org%2Foauth%2Fcallback&client_id=shop-web&code_verifier=<V1>
~~~

The AS returns an OAuth 2.0 error:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

**`invalid_grant`** has several possible causes: wrong code, expired, already used, wrong client, redirect binding mismatch, PKCE mismatch, or other invalid grant states. Therefore **never publicly disclose** whether a specific code ever existed or was already used; keep sensitive details in restricted internal audits.

**Not every token endpoint error is HTTP 400**: if confidential client authentication fails, **`invalid_client`** follows corresponding HTTP/challenge rules. Clients must not treat every error as a signal to retry the same code endlessly.

## 11. Detecting code replay and revoking issued tokens

**RFC 6749 requires denying codes used more than once**. When an already-redeemed code reappears, the AS **should revoke tokens previously issued based on that code when possible**. This addresses the case where an attacker redeemed the code first while the legitimate client just attempted exchange and got an error.

Two possibilities:

| Scenario | Who exchanged first? | Observable signal | Handling |
|---|---|---|---|
| Legitimate client exchanges first, attacker tries later | Client | Code already CONSUMED; replay request arrives | Reject; investigate potential code leak, revoke related tokens per policy |
| Attacker holds code and proofs, exchanges first | Attacker | Legitimate client receives `invalid_grant` when exchanging | Reject later attempt; flag potential compromise of issued tokens, revoke when possible |
| Client retries due to dropped HTTP response | Likely client itself | Code already CONSUMED, uncertain whether attack occurred | Reject replay; assess false positives without permitting re-exchange |

**The AS cannot know for sure whether the first or second request was legitimate merely from code reuse.** IP/User-Agent or timing aids investigation, yet does not prove rightful ownership. Never issue extra tokens to "fix" a retry error.

### Tracking tokens issued from a code

When issuing access/refresh tokens, the AS can store links to the **authorization grant, code redemption record, client, subject, and token identifiers** to support targeted revocation. For opaque access tokens, the AS updates status so introspection reports **`active=false`**. For self-contained JWT access tokens validated locally by Resource Servers, you need **denylists/`jti`, grant epochs, session checks, or short token lifetimes** to invalidate before `exp`; revoking the refresh token alone does not expire existing JWTs.

**Revoking on code replay does not mean rotating every signing key or locking every account.** Response scope depends on signals, token types, risk, and containment capability. Stronger root-trust revocation is needed only if an issuer private key itself is compromised.

## 12. Retries, timeouts, and multiple tabs: avoiding self-inflicted replay

Replay errors do not always come from attackers. Example:

1. Client sends exchange for code C1.
2. AS consumes C1 and creates tokens.
3. Response times out or connection drops before client reads it.
4. HTTP client automatically retries the POST for C1.
5. AS rejects because C1 was already used.

**Clients must not auto-retry a token request containing an authorization code like an idempotent GET.** If no token response arrives and safe recovery is unavailable, **restart the authorization flow**, generating a fresh state, PKCE verifier, and code. Never log old codes to debug retries.

### Preventing double redemption on the client

- Callback handlers must recognize **already-processed `state`**, preventing a reloaded callback URL from firing two token requests.
- Two tabs receiving the same callback must never both redeem the code; if one tab handled it, the other stops in an error/completed state.
- Multi-instance backends need **single-use transaction state** or shared coordination, not merely an in-process flag.
- HTTP interceptors must never silently retry non-idempotent token requests; tailor retry policies per grant.
- If the user clicks Refresh on the callback URL, the client must never re-exchange the spent code.

Example timeline:

~~~text
10:00:00  Client receives callback code=C1, state=S1
10:00:01  Callback handler A starts token request
10:00:01  Callback handler B starts due to double navigation
10:00:02  AS accepts exactly one redemption
10:00:02  Remaining request receives invalid_grant
~~~

**The AS must still prevent race conditions even when the client enforces single-flight.** Client consistency cuts errors and false alerts; atomic single-use at the AS is the decisive security boundary.

## 13. Authorization code replay differs from other token replay

| Replay scenario | Who must defend? | Characteristic mechanism |
|---|---|---|
| **Authorization code** redeemed multiple times | Authorization Server token endpoint | Atomic single-use, short TTL, client/redirect/PKCE binding, reuse detection |
| Rotated **refresh token** reused | Authorization Server | Rotation and reuse/token-family detection, client binding, sender-constraining |
| Unexpired **bearer access token** replayed | Resource Server and client/AS | TLS, storage protection, audience/scope/TTL, revocation, and DPoP/mTLS when supported |
| **OIDC ID token** misused or replayed at client | OIDC client / Relying Party | Check issuer, audience, lifetime, flow-appropriate nonce, and session binding |
| **Business message** redelivered by broker | Producer/consumer, business system | Message ID, job state, idempotency key, and execution-time policy |

**Do not substitute refresh token rotation for single-use codes**: both may enforce one-time state transitions, yet grants, recipients, and impacts differ. **Do not treat multiple API calls with the same access token as a code replay error**: a normal bearer access token can serve many requests within its lifetime when policy permits. Request-level anti-replay for access tokens requires sender-constraining and protocol proofs/nonces where applicable.

## 14. Protecting redirect URIs, callbacks, logs, and transport

Authorization codes normally travel through browser redirects as **query parameters** in the Authorization Code Flow. Because they are short-lived credentials, protect the entire path:

### Exact redirect URI matching

The AS redirects only to URIs registered for that **exact client**, without wildcards or prefix matching. Example:

~~~text
Registered:
https://app.example.org/oauth/callback

Never accept substitutes:
https://app.example.org/oauth/callback/
https://app.example.org.attacker.example/oauth/callback
https://app.example.org/open-redirect?next=https://attacker.example
~~~

The AS must never send **codes or error responses** to URIs it cannot verify belong to the client. The client callback must also never act as an **open redirect** forwarding code/`state` to foreign domains.

### Do not log secrets

- **Never log raw callback URLs** containing `code`/`state` in proxy logs, tracing, crash reports, or analytics.
- **Never log `code_verifier`** from the token request form body, nor client secrets or private-key assertions.
- Restrict third-party scripts on callbacks; consider **`Referrer-Policy: no-referrer`** and clean up code/`state` to keep them out of URLs.
- Never pass authorization codes through message brokers, retry queues, or emails for workers to exchange later.
- Enforce **HTTPS/TLS** on authorization/token endpoints and web callbacks; native app HTTP loopback exceptions per **RFC 8252** must be restricted strictly to that client type.

**An expired code does not make logged copies harmless for privacy**; `state`/correlation values and accompanying metadata can still reveal user activity or account context. Prevention and collection minimization remain essential.

## 15. Java architecture example: locking transactions during redemption

In Java, a custom Authorization Server must ensure codes **are locked/consumed** using a globally consistent primitive rather than an in-memory **`ConcurrentHashMap`** on one instance when running multiple instances.

Java/pseudocode design example:

~~~java
// DESIGN PATTERN: Repository, Grant, Policy classes are illustrative stubs.
// Not a complete OAuth Authorization Server.

@Transactional
public RedemptionRecord consumeCode(CodeExchangeRequest request,
                                    AuthenticatedClient client) {
    // Look up by digest, lock record in shared state store.
    AuthorizationCodeGrant grant =
            codeRepository.findByDigestForUpdate(
                    secureDigest(request.code()));

    if (grant == null || !grant.isIssued()) {
        throw invalidGrant();
    }
    if (grant.isExpired(trustedClock.instant())) {
        throw invalidGrant();
    }
    if (!grant.belongsTo(client.id())) {
        throw invalidGrant();
    }
    if (!grant.redirectUriBindingMatches(request.redirectUri())) {
        throw invalidGrant();
    }
    if (!pkceVerifier.verifyS256(
            request.codeVerifier(), grant.codeChallenge())) {
        throw invalidGrant();
    }
    if (!grantPolicy.stillAllowed(grant, client)) {
        throw invalidGrant();
    }

    grant.consume(trustedClock.instant());
    return redemptionRepository.recordForTokenIssuance(grant);
}
~~~

Key ideas illustrated:

1. **Repository transactions and row locks** must operate on **shared state** across all instances. **`@Transactional` alone is insufficient** if the repository does not genuinely lock or atomically update.
2. Look up codes by a **secure digest** instead of logging raw codes; codes need high entropy. Digest/HMAC mechanisms and key management must fit your architecture.
3. Verify client, redirect URI, PKCE, TTL, and policy **before marking as used**.
4. Persist CONSUMED state and redemption record consistently; **token issuance/response must never return tokens before commit succeeds**.
5. Any subsequent request with the same code must encounter **`invalid_grant`**, even on a different instance.

In production, prefer a maintained Authorization Server/OAuth framework with built-in single-use codes, properly configuring PKCE, client authentication, redirect URIs, issuer, and storage. This example does not replace security reviews, race condition tests, or the OAuth 2.0 specification.

## 16. Code replay protection test matrix

| Scenario | Expected outcome |
|---|---|
| Valid unused code, matching client/redirect/PKCE, permitted grant | Issues appropriate tokens **exactly once** |
| Valid code resubmitted after successful exchange | **`invalid_grant`**, no extra tokens issued |
| Two concurrent requests using same code on one instance | At most one request succeeds in redeeming |
| Two concurrent requests across two AS instances | At most one request succeeds via shared state |
| Unused code past TTL | Reject, issue no tokens |
| Nonexistent code or random string | Reject without leaking existence |
| Client A's code sent by Client B | Reject |
| Right client yet `redirect_uri` off by one character | Reject |
| Right client/URI yet missing or wrong PKCE verifier | Reject |
| Code issued with PKCE challenge yet AS skips verifier | Test must **catch the bug**; forbid token issuance |
| Client callback uses `state` outside session or already used | Client rejects, does not exchange code |
| Callback from Issuer B handled as Issuer A flow | Reject / block AS mix-up |
| Open redirect callback forwards code to foreign domain | Blocked; code never leaked |
| Token HTTP response lost, client retries same code | AS rejects replay; no new tokens minted |
| Automatic HTTP client retry after timeout | Does not produce multiple tokens; safe recovery path exists |
| Used code reappears and AS tracks token lineage | Reject, emit event, and revoke related tokens if policy/capability permits |
| JWKS/key/issuer revoked after token issuance | RS stops trusting compromised source per policy |
| Valid code sent in Authorization Bearer to Orders API | RS rejects wrong credential type |
| Token issued for `orders-api` sent to `payments-api` | Payments API rejects wrong audience |
| Valid token lacks scope or resource belongs to another tenant | Resource Server denies authorization |
| Logs, APM, tracing, and analytics enabled | Zero raw codes, `code_verifier`, or access/refresh tokens |
| Business message redelivered after authorization flow | Never reuses code; side effects guarded by separate idempotency |

**Concurrency tests must count actually issued tokens or grant records**, not merely HTTP 200/400 status codes. In environments with queues, multiple workers, and gateways, tests should also confirm no side path silently redeems codes on the client's behalf.

## 17. Monitoring and responding to code reuse events

When the AS detects a consumed code reappearing, emit a **security event containing no raw credentials**, for example:

~~~json
{
  "event": "authorization_code_reuse_detected",
  "client_id": "shop-web",
  "issuer_id": "issuer-shop",
  "grant_ref": "grant-example-710",
  "result": "denied",
  "reason_code": "CODE_ALREADY_CONSUMED",
  "request_id": "req-example-184"
}
~~~

Values are illustrative. **`grant_ref`** is an internal identifier requiring access/retention control; never use raw codes or tokens as correlation keys. To link codes, use a securely designed internal identifier/digest that cannot be replayed as a credential.

**Do not conclude every reuse event is an attack.** Network retries, double-processed callbacks, or multiple instances can trigger alarms; yet the AS must still reject per single-use rules. Operational telemetry helps determine:

- Was the code exchanged earlier, and which tokens were linked?
- Are there anomalies in client authentication, source network, User-Agent, and timing?
- Are there repeated PKCE failures, wrong redirects, or code replays for the same client?
- Is there evidence of code/verifier exposure in logs, analytics, or browser callbacks?
- Was the refresh token issued from that grant used, and is rotation/reuse anomalous?

Incident response depends on context: restrict log access, plug code leaks, revoke related tokens when possible, require reauthentication, and add tests. **Never fix replay errors by extending TTLs or letting codes be used twice.**

## 18. Pre-production checklist for Authorization Code Flow

1. **Code lifecycle:** do authorization codes have high entropy, short TTLs, single-use enforcement, and reliable consumption state?
2. **Atomicity:** are row locks/CAS/transactions or equivalents guaranteeing at most one redemption across all AS instances?
3. **Client binding:** are codes bound to the exact client; do confidential clients authenticate via registered methods?
4. **Redirect URI:** exact matching at authorization endpoint; does `redirect_uri` in token request match original context?
5. **PKCE:** `code_challenge` bound to code, `code_verifier` checked, and zero fallback bypasses?
6. **`state`:** does the client verify callbacks belong to the right session/transaction, blocking CSRF and duplicates?
7. **Issuer:** with multiple ASs, are codes exchanged at the exact token endpoint with mix-up defenses and issuer checks?
8. **One-time response:** are tokens returned only after committing single-use protection; do dropped responses avoid reissuing tokens?
9. **Revocation:** can the AS trace codes to tokens to handle reuse per RFC 6749 recommendation and policy?
10. **Access/refresh:** are access tokens issued with right issuer/audience/scope/TTL; refresh tokens only when client/flow permit?
11. **RS validation:** do Resource Servers reject codes, ID tokens, refresh tokens, and wrong-audience access tokens?
12. **Secret hygiene:** do callbacks, token endpoints, proxies, logs, tracing, analytics, and support tools exclude raw codes/verifiers/tokens?
13. **Error handling:** are used/expired/wrong-PKCE codes rejected with public errors leaking zero sensitive internals?
14. **Concurrency:** have parallel requests with the same code across multiple instances, rollbacks, and lost responses been tested?
15. **Incident response:** are procedures ready to revoke tokens, invalidate grants, investigate code leaks, and reduce false positives from client retries?
16. **Authorization:** once access tokens are issued, does the RS still enforce scope, audience, and per-resource rights rather than trusting flow completion alone?

## 19. Self-assessment questions

**1. Can an authorization code be exchanged twice for tokens?** No. The AS must reject already-used codes, whether the second request comes from the client or an attacker.

**2. If a code only lives 5 minutes, can we skip tracking used state?** No. Within those 5 minutes, the same code can be exchanged repeatedly unless the AS enforces single-use.

**3. Is PKCE alone enough to stop code replay?** No. PKCE binds the code to the verifier and mitigates code interception; the AS must still enforce **atomic single-use**.

**4. What if an attacker has the code without the verifier?** The AS must reject code exchange when PKCE requires a valid verifier, even if the code is unexpired.

**5. Why is a transaction required when marking a code used?** So two parallel requests cannot both observe the code as unused and both receive tokens.

**6. If the first response from the token endpoint is lost, can the client retry the code and get tokens again?** Not under single-use semantics. The client should handle the error and restart the authorization flow when safe recovery is not available.

**7. What does RFC 6749 say about codes used multiple times?** The AS must deny reuse and **should revoke when possible** tokens previously issued based on that code to contain damage if an attacker redeemed it first.

**8. Do `state` and OIDC `nonce` serve the same function as single-use codes?** No. `state` binds the authorization response to the client session, and `nonce` binds OIDC ID token checks per flow; single-use lives in the AS's code-exchange mechanism.

**9. If tokens were validly issued, may the Orders API skip scope/audience checks?** No. The Resource Server must verify the access token targets that API and carries permissions for the specific resource.

**10. Should authorization codes be logged to investigate replay?** No. Log safe security events with request IDs, error codes, and protected internal references; never store raw credentials.

**Remember:** **An authorization code is a short-lived credential redeemable strictly once, not an access token or refresh token.** Preventing code replay requires **short TTLs, client/redirect bindings, PKCE, client-side `state`/issuer bindings, and above all atomic redemption at the Authorization Server**. Already-used codes must be rejected across every instance; when reuse signals appear, the AS should evaluate and revoke linked tokens when possible per policy. After issuance, the Resource Server remains responsible for checking **issuer, audience, scope, lifetime, and resource permissions**: protecting the code is one link in the token lifecycle, not a substitute for authentication and authorization.
