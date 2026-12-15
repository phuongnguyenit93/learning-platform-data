# Refresh Token Family

Suppose a mobile application receives **refresh token R0** after a user logs in. When the access token is close to expiring, the app sends R0 to the Authorization Server (AS) to obtain a **new access token** and **refresh token R1**. If the AS applies *refresh token rotation*, R0 is invalidated, while R1 becomes the next valid refresh token. Later, the AS receives another request using the **already-used R0**. This may indicate that R0 was copied and is being replayed.

**Refresh token family** is how a system manages the **lineage relationship among refresh tokens issued and rotated within the same grant/authorization session**. By tracking the R0 → R1 → R2 chain, the AS can detect reuse of an old token and **revoke the currently active token branch**, rather than only rejecting the old token while letting a thief keep using the new token.

In the **Refresh token** chapter of the **Security Token Security Fundamentals** module, this lesson places refresh token families into the broader picture: OAuth 2.0/OIDC lifecycles, JWT/opaque access tokens, claims such as `iss`, `aud`, and `scope`, bearer token safety, revocation, anti-replay, and concurrency handling. The goal is to design rotation that is **secure, stateful, and testable**, not just "issuing a new token string on every refresh."

## 1. Recap: access tokens and refresh tokens have different roles

| Property | Access token | Refresh token |
|---|---|---|
| **Purpose** | Presented by the client to a **resource server** to call APIs | Presented by the client to the **authorization server/token endpoint** to request new access tokens |
| **Lifetime** | Typically short to limit impact upon exposure | Can be longer, but lifetime and lifecycle must be bounded by policy |
| **Format** | Can be JWT or opaque/reference token | Typically an unpredictable opaque string; may also use another AS-defined format |
| **Verification authority** | Resource server verifies signature or introspection, audience, scope, and data permissions | AS verifies grant, client/binding, lifetime, state, rotation, and whether the token was reused |
| **If compromised** | Holder of a bearer token can use it within API scope while still valid | Holder of a refresh token can attempt to request **many new access tokens**, prolonging a hijacked session |
| **Revocation** | Per JWT/opaque and resource server strategy | AS can stop issuing new tokens, revoke the active token, or revoke the entire family |

**Do not use a refresh token as a bearer credential at business APIs.** An Invoice API receiving `Authorization: Bearer <refresh-token>` must reject it due to wrong token type/purpose; merely knowing the token is alive is insufficient to allow reading invoices.

OAuth 2.0 does not require every grant to issue a refresh token. With `client_credentials`, a refresh token **should normally not be issued** per RFC 6749; the service can re-authenticate to request an access token. In user-facing flows like Authorization Code + PKCE, whether the AS issues a refresh token also depends on client, grant, policy, lifetime, assurance level, and granted permissions.

## 2. What is a refresh token family?

A **family** is the set of refresh tokens sharing the **same authorization origin** and succeeding one another through rotation. The name and data model "token family" is a common implementation/explanatory pattern; **OAuth specifications do not mandate a `family_id` claim or a table structure with that name**.

Example of a valid family:

~~~text
Authorization grant / session S-17
    |
    +-- R0 (USED/INVALIDATED)
         |
         +-- R1 (USED/INVALIDATED)
              |
              +-- R2 (ACTIVE)
~~~

Under a policy allowing only **one active refresh token** per family, R2 is the token permitted for the next exchange. Used R0 and R1 **must not be exchanged a second time**. They can still be retained as **records/hashes and state** to recognize reuse behavior.

### A family is not synonymous with an entire account

A user may log in to:

- A personal phone app: **family F-mobile**.
- A browser on a work computer: **family F-browser**.
- Another app with a different OAuth client: **family F-partner**.

These families can be independent if the AS designs each family bound to **one session/grant/client or device**. If F-mobile is suspected compromised, the AS can revoke **F-mobile** without necessarily logging out the remaining devices. Conversely, during a severe account incident, policy may revoke **every family of the subject**. Revocation scope is a business/security decision; one must not automatically infer "one exposed token logs everyone out."

### Token rotation, token family, and replay detection are three distinct tasks

1. **Rotation:** use a refresh token once successfully, invalidate the old token, and issue the next token.
2. **Family tracking:** record lineage of successor tokens belonging to the same grant/session, knowing which token is active.
3. **Reuse/replay detection:** receive a previously used refresh token and handle it per policy, typically marking the family compromised and revoking the current refresh token.

**Issuing R1 without invalidating R0** is not secure rotation. **Invalidating R0 and immediately erasing all traces of it** can prevent the AS from distinguishing a replay of R0 from a nonexistent random string. **Rejecting R0 without handling R1** may miss an attacker who already captured the successor token.

## 3. Normal lifecycle of a family

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User Mai
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Grant/Family Store
    U->>C: Log in, complete grant
    C->>AS: Authorization Code + PKCE
    AS->>DB: Create family F1, R0=ACTIVE
    AS-->>C: Access token A0 + refresh token R0
    Note over C: A0 approaches expiry
    C->>AS: grant_type=refresh_token, R0
    AS->>DB: Check R0; R0=USED, issue R1=ACTIVE
    AS-->>C: Access token A1 + refresh token R1
    Note over C: Store R1 securely, discard R0
    C->>AS: grant_type=refresh_token, R1
    AS->>DB: R1=USED, R2=ACTIVE
    AS-->>C: Access token A2 + refresh token R2
~~~

Normally:

- **Access tokens A0/A1/A2** are distinct access tokens with lifetime, audience, and scope issued per AS policy; they do not necessarily share the same `jti` or structure.
- **Refresh tokens R0/R1/R2** all belong to F1, yet **only the latest successor is marked ACTIVE** in the single-active-token model.
- Everything must still stay within the **initial grant boundaries**, client binding, family lifetime, and current permissions. **Rotation does not automatically widen scope or audience**.
- If the AS does not return a new refresh token for a flow where rotation is not applied, the client must follow the AS's policy; never assume old tokens are always reusable.

### Illustrative HTTP example

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<R0-redacted>
~~~

~~~json
{
  "access_token": "<A1-redacted>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "invoice:read",
  "refresh_token": "<R1-redacted>"
}
~~~

The example **does not** show client authentication or sender proof, because how that is performed depends on client type and AS. Confidential clients may have to authenticate with a client secret/private key/mTLS per configuration; public clients lack server-safe secrets, so they require appropriate protections such as rotation or sender-constrained refresh tokens.

## 4. Stolen tokens: how does a family detect reuse?

Suppose an attacker obtained a copy of R0. Two scenarios must be distinguished.

### Case A: the legitimate client exchanges R0 first

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate Client
    participant X as Attacker
    participant AS as Authorization Server
    participant DB as Family F1
    C->>AS: Refresh using R0
    AS->>DB: R0=USED, R1=ACTIVE
    AS-->>C: A1 + R1
    X->>AS: Try refreshing with stolen R0
    AS->>DB: Detect R0=USED in F1
    AS->>DB: F1=COMPROMISED; revoke R1
    AS-->>X: Reject, issue no token
    C->>AS: Try refreshing with R1
    AS-->>C: Reject; re-authentication/re-authorization required
~~~

This is how **reuse detection** detects that a copied token was used. Because the AS cannot determine with certainty which request came from the legitimate user and which from the attacker **based solely on the same bearer refresh token**, the conservative reaction is typically to **revoke the active token of the family** and require re-authentication.

### Case B: the attacker exchanges R0 first

~~~text
Attacker has R0 and obtains R1.
AS: R0=USED, R1=ACTIVE.
Legitimate client still holds R0, then sends R0.
AS: detects reuse of R0 -> marks family suspected compromised,
    revokes R1 (held by the attacker).
~~~

The danger here is that the **attacker can receive access token A1 right on the first refresh**. Revoking the refresh token family stops minting further access tokens, yet access token A1 **may still be accepted until expiration** if the resource server has no immediate revocation mechanism. Therefore, combine **short access-token TTLs, narrow scopes/audience, introspection/denylist where appropriate, per-API authorization checks, and risk monitoring**.

### Does one reuse event guarantee an attack?

Not necessarily. It can also result from:

- Two tabs or two instances of the same client refreshing concurrently.
- A retry after the R1 response was lost in transit.
- The app failing to persist R1 and reusing R0.
- Clock or session state desynchronization across devices.

However, because the AS **cannot prove** this is merely a benign error, secure designs must not silently ignore reuse. False positives should be reduced on the **client side**, while clear compromise handling policies are defined on the **AS side**.

## 5. State machine: ACTIVE, USED, REVOKED, EXPIRED, COMPROMISED

There is no universal mandatory state set across all ASes; below is an **illustrative** model for a refresh token family with rotation.

| Entity | State | Meaning |
|---|---|---|
| **Family** | `ACTIVE` | Grant/session can continue refreshing under policy |
| **Family** | `REVOKED` | Actively revoked (logout, admin, revoke endpoint...) |
| **Family** | `COMPROMISED` | Reuse or risk event detected making the family untrusted |
| **Family** | `EXPIRED` | Absolute lifetime / inactivity timeout reached |
| **Refresh token record** | `ACTIVE` | Current token permitted for refresh attempts if all other conditions pass |
| **Refresh token record** | `USED` | Successfully exchanged and must not be used further |
| **Refresh token record** | `REVOKED` | Revoked prior to use |
| **Refresh token record** | `EXPIRED` | Acceptance time window elapsed |

Core state transition rules:

~~~text
When family=ACTIVE, Rn=ACTIVE, and grant valid:
    consume(Rn) + issue(Rn+1)  // must be consistent/atomic
    Rn   -> USED
    Rn+1 -> ACTIVE

When family=ACTIVE yet receives Rk=USED:
    family -> COMPROMISED
    revoke all remaining ACTIVE refresh tokens in family
    issue no new access/refresh tokens

When family=REVOKED/COMPROMISED/EXPIRED:
    all refresh requests in family -> DENY
~~~

**Never allow two branches R1a and R1b to be simultaneously ACTIVE** just because two R0 requests arrived at the same time. Race prevention is just as critical a requirement as verifying signatures or token secrets.

### Invariants to test

1. **Each rotation family/lineage has at most one ACTIVE refresh token** when using a single-chain model.
2. **A refresh token transitions ACTIVE → USED at most once**.
3. **New tokens belong to the same family/grant and must not escalate permissions beyond permitted scope**.
4. **An inactive family must not issue new tokens**, even if the refresh token string is genuine.
5. **Reuse of an AS-issued, already-used token** must be distinguished from a "nonexistent token string" per stored data and policy.
6. **Never roll back the COMPROMISED flag** solely because the reuse handler returns an error response to the client.
7. **Token and family states must be stored consistently** across AS instances.

## 6. How to store a family without storing plaintext refresh tokens?

Reference data model:

| Table/object | Suggested fields | Function |
|---|---|---|
| `refresh_family` | `family_id`, `subject_id`, `client_id`, `grant_id`, `status`, `current_token_id`, `created_at`, `absolute_expires_at`, `idle_expires_at`, `version` | Revocation scope, client/grant binding, lifetimes, and current token |
| `refresh_token_record` | `token_id`, `family_id`, `parent_token_id`, `lookup_digest`, `status`, `issued_at`, `used_at`, `expires_at` | Lineage, identification of presented token, usage state |
| `security_event` | `event_id`, `family_id`, `event_type`, `timestamp`, `client_id`, `correlation_id` | Safe recording of rotation/reuse/revocation events |

Table and column names are illustrative only. `family_id` **does not have to reside inside the token**; it can be purely AS-side metadata. Do not infer trust in a family from an unverified or self-asserted `family_id` claim in a request.

### Storing token secrets as digests

Opaque refresh tokens should be created using a **strong cryptographic random source**, with high enough entropy to be unpredictable. The AS can store a **digest/HMAC** of the token string as a lookup key instead of storing the raw token, for example:

~~~text
rawRefreshToken = CSPRNG(32 bytes or more, encoded safely)
lookupDigest = HMAC-SHA256(serverPepper, rawRefreshToken)

database: lookupDigest, familyId, tokenId, state, timestamps
client:   rawRefreshToken (stored securely, never sent to resource APIs)
~~~

`serverPepper` is an AS-side secret used to strengthen protection if the data store leaks; it must be carefully managed and rotated. Because the token comes from a sufficiently strong CSPRNG, an appropriate cryptographic digest can be used for lookup; **do not apply weak-password storage assumptions** or let clients choose tokens. Never record refresh token strings in logs, metric labels, unnecessary message queues, or audit events.

**Why retain R0's record after it becomes USED?** If R0 is deleted everywhere immediately, a replayed R0 request can look like `invalid_grant` for a never-issued string. Keeping the digest and family link **for as long as policy requires** enables reuse detection. Data cleanup is needed once family/retention ends so records are not retained indefinitely.

### Do JWT refresh tokens need a database?

One cannot conclude that merely because a refresh token is a signed JWT, rotation/reuse detection will be **stateless**. To know that `R0 was already used`, `R1 is the current token`, or `the family was revoked`, the AS still needs **trusted state** or an equivalent system. A JWT describes timestamps and issuer; it **does not prove single-use history**.

## 7. Token exchange must be atomic in multi-instance environments

Suppose the AS has two replicas. Both concurrently receive R0 and both read `status=ACTIVE`. If each replica proceeds independently, they can issue both **R1a and R1b** as valid, breaking the family invariant.

Therefore, **marking the old token, issuing the next token, and updating the current pointer** must be performed via a transaction/compare-and-set mechanism capable of handling races safely. Database row locking, optimistic locking with `version`, or an equivalent atomic primitive can be used.

~~~mermaid
sequenceDiagram
    autonumber
    participant C1 as Client request A (R0)
    participant C2 as Client request B (R0)
    participant AS1 as AS replica 1
    participant AS2 as AS replica 2
    participant DB as Shared family store
    C1->>AS1: Refresh R0
    C2->>AS2: Refresh R0
    AS1->>DB: Lock family/token R0
    DB-->>AS1: ACTIVE
    AS1->>DB: R0=USED, create R1=ACTIVE, commit
    AS1-->>C1: Access token A1 + R1
    AS2->>DB: Lock family/token R0
    DB-->>AS2: R0=USED
    AS2->>DB: Mark family COMPROMISED; revoke R1
    AS2-->>C2: invalid_grant
~~~

This outcome may force a legitimate client to log in again on a race, yet it **never issues two simultaneously valid refresh token branches**. Do not resolve this by "just issuing a new token on duplicate requests"—doing so lets attackers reuse old refresh tokens undetected.

### Pseudocode for handling a refresh token family

~~~text
function refresh(rawRefreshToken, clientProof, requestedScope):
    client = authenticateOrVerifyClientBinding(clientProof)
    tokenRecord = findRecordBySecureDigest(rawRefreshToken)

    if tokenRecord not found:
        return OAUTH_INVALID_GRANT

    begin transaction
        family = lockFamilyForUpdate(tokenRecord.familyId)
        record = lockTokenForUpdate(tokenRecord.tokenId)

        if family.status != ACTIVE:
            decision = DENY

        else if record.status == USED:
            family.status = COMPROMISED
            revokeActiveRefreshTokens(family.id)
            recordSecurityEvent("REFRESH_REUSE", family.id)
            decision = DENY_COMPROMISED

        else if record.status != ACTIVE:
            decision = DENY

        else if not validClientGrantAndExpiry(
                client, family, record, requestedScope):
            decision = DENY

        else:
            child = generateNewHighEntropyRefreshToken()
            record.status = USED
            record.usedAt = now()
            storeChildDigest(child, parentId = record.id,
                             familyId = family.id, status = ACTIVE)
            family.currentTokenId = child.id
            updateFamilyInactivityExpiryWithinAbsoluteLimit(family)
            decision = ALLOW_NEW_TOKEN(child)
    commit transaction

    if decision == DENY or decision == DENY_COMPROMISED:
        return OAUTH_INVALID_GRANT
    return issueAccessTokenAndReturnRefreshToken(decision.child)
~~~

**This is a model explaining invariants, not copy-paste production code.** The example omits mandatory check ordering and grant error handling, keeping the new token secret until the response is sent, and distributed coordination between the DB and access token signing. In particular:

- Never let an **exception thrown when returning `invalid_grant` roll back** the transaction that recorded `COMPROMISED`.
- Do not expose family-specific details to callers without sufficient authority; public errors should be uniform.
- Verifying **client binding** and grant status is mandatory, not merely looking up the token by digest.
- If access token signing or sending the response fails after commit, the family may already have advanced to the new token without the client receiving it: a clear recovery policy is needed rather than silently allowing unlimited R0 reuse.
- If the system includes steps outside the transaction (KMS/HSM, event bus), design appropriate consistency/idempotency rather than pretending one DB transaction covers every system.

### How should the child refresh token be held between commit and response?

The AS can generate the R1 string in memory, store **only its digest** in the DB, and then return the string to the client. If the process crashes after commit but before returning the response, the AS typically **cannot recover plaintext R1 from the digest**. That is a deliberate security tradeoff. Operationally, handle "lost response" via re-login/re-authorization or a **provably safe** recovery/idempotency mechanism, rather than unnecessarily persisting plaintext refresh tokens.

## 8. Races, retries, and lost responses: the hardest bug in rotation

### Two tabs sharing R0

~~~text
Tab A: sees access token near expiry -> refreshes R0
Tab B: also sees access token near expiry -> refreshes R0
AS: A succeeds -> R1, B is reuse of R0 -> revokes family
~~~

For SPAs, use **single-flight refresh**, coordinating tabs/processes via an appropriate mechanism (e.g., BFF holding refresh tokens server-side, cross-tab locks/coordination, or a single token manager). The goal is **one in-flight refresh request per session/family**, with other callers awaiting the same result.

On backends, multiple workers sharing a refresh token also need locks/distributed coordination; an in-memory lock within a single process is **insufficient** when multiple instances share a token family.

### R1 response lost on the network

~~~text
Client sends R0 -------> AS
AS commits: R0=USED, R1=ACTIVE
AS sends A1 + R1 --X--> response lost
Client still has only R0, retries R0
AS sees R0=USED -> reuse detected
~~~

Under strict reuse detection, the client may be prompted to log in again even with no attacker present. This is a **limitation of one-time token rotation over unreliable networks**. One cannot simultaneously detect every replay of R0 and treat every R0 retry as harmless without **additional proof/identifiers**.

Strategies:

| Strategy | Benefit | Risks/conditions |
|---|---|---|
| **Strict one-time-use + reauthentication** | Easy to reason about, prioritizes replay detection, never re-issues R1 from R0 | May force re-login when responses are lost or requests race |
| **Single-flight on client/BFF** | Reduces self-inflicted client races | Does not solve completely lost responses or token-stealing attackers |
| **Grace period accepting old token** | Reduces false positives on retries near rotation time | Without additional binding, an attacker with R0 also benefits from the grace window; weakens reuse detection |
| **Bounded idempotency tied to trusted client/proof** | Can return the **same result** for a genuine retry in a short window | Requires client binding, hard-to-forge idempotency key, protection of cached response/secret, anti-replay, and risk assessment |
| **Re-login/re-authorize on uncertain state** | Restores a clean chain when uncertain | Affects UX, yet avoids rescuing a possibly copied family |

**Do not enable a grace period as a default trick to avoid errors.** An attacker holding R0 can exploit the same grace window unless the AS has strong enough proof to distinguish a legitimate retry. Regardless of the chosen policy, test races/timeouts and define how to respond when genuine reuse is detected.

### Retrying `invalid_grant` will not make a token valid again

Under OAuth 2.0, the token endpoint typically returns `invalid_grant` when a refresh token is invalid, expired, revoked, or mismatched with the client. The client **must not** retry indefinitely with the same refresh token. In particular, once reuse occurs and the AS revokes the family, the user may need to **re-authenticate**. `429 Too Many Requests` is a quota error distinct from `invalid_grant`; clients must distinguish error types and not use backoff to keep sending a token marked compromised.

## 9. How long does a family live? Absolute expiry, idle timeout, and logout

Rotation does not mean a session can extend **indefinitely**. If exchanging R0 → R1 → R2 grants each token a fresh unbounded long TTL, a captured refresh token can sustain a grant far too long.

Milestones to design:

| Milestone or event | Meaning |
|---|---|
| **Family created_at** | Timestamp when the grant/session created the family |
| **Absolute expiration** | Maximum lifetime from family creation, never extended by rotation |
| **Inactivity/idle timeout** | Stops refreshing if unused for a policy-defined duration |
| **Refresh token expiration** | Individual limit of each Rn; must not exceed family/grant limits |
| **Access token expiration** | Expiration timestamp of each issued access token, typically shorter than the refresh grant |
| **Logout / revoke event** | Proactive invalidation of the family or all related sessions |
| **Account/security policy change** | Lost membership, account lock, credential change, or risk event that may revoke the grant |

Illustrative example (not mandatory TTLs):

~~~text
Family F1 created:      Day 01
Absolute expiry:        Day 31
Idle timeout:           07 days without refresh
Access token TTL:       15 minutes

Day 02: R0 -> R1, extends idle deadline (capped at Day 31)
Day 05: R1 -> R2, extends idle deadline (capped at Day 31)
Day 31: family EXPIRED, even though Rn was just used
~~~

When the AS determines that a scope or user permission was revoked, **subsequent refreshes must not restore old permissions**. New tokens must reflect the grant and current permissions per policy, never exceeding the original scope/audience or what the AS permits. A new access token's updated `iat` **does not prove the user just reauthenticated**; for sensitive actions, re-authentication may be required per OIDC/step-up policy.

### Single-device logout or all-device logout?

- **Log out one device:** locate and revoke the family bound to that session/device, and end the application session.
- **Log out all devices:** revoke all families associated with the subject according to defined authority and scope.
- **Admin/security revoke:** revoke the family after suspected theft, notify/audit safely, and require re-login when needed.

Revoking a **refresh token family** prevents issuing new access tokens. It **does not automatically guarantee** that earlier access tokens are immediately invalidated at every resource server. Systems need dedicated strategies for self-verifying JWTs or opaque tokens/introspection.

## 10. How is a token family bound to client, grant, audience, and scope?

A family is not a "blank check" allowing a client to turn a refresh token into any access token.

When processing a refresh request, the AS must verify:

1. **Client permitted to use refresh tokens:** authenticate confidential clients or verify appropriate binding for public clients, per flow.
2. **Refresh token belongs to that grant/session and client**, never swapped between two OAuth clients.
3. **Family and token remain valid**, not expired, not revoked/compromised, and matching the current token.
4. **Requested scope does not expand beyond what the grant permits**; the AS may issue narrower scopes per current policy.
5. **Requested resource/audience is appropriate**, if Resource Indicators (RFC 8707) or an equivalent mechanism is supported; must not convert a token into access for a completely different API.
6. **Binding/actor if applicable:** DPoP/mTLS or refresh token sender-constraining must be verified upon use.

Example:

~~~text
F1:
  client = expense-web
  grant scopes = ["invoice:read", "invoice:create"]
  permitted audience = invoice-api

Refresh R2 requests:
  scope = "invoice:read"         -> may be valid
  scope = "invoice:delete"       -> must not self-escalate
  resource = "payment-api"       -> must not change outside grant/policy
~~~

With **token exchange (RFC 8693)**, requesting a downstream token with a different audience is a distinct AS-controlled grant/mechanism—not "holding a refresh token for API A entitles you to a token for API B."

### Can refresh tokens be forwarded to downstream APIs?

No. When service A needs to call B, it may need an **access token intended for B** obtained via a trusted issuance mechanism. Refresh tokens are meant for the AS and must never be relayed as bearer tokens to B. Similarly, a gateway rewriting hosts/paths does not alter an access token's `aud`; each resource server must verify the audience and scope of tokens it receives.

## 11. Sender-constraining: is rotation the only option?

**No.** Under OAuth 2.0 Security Best Current Practice (RFC 9700), **refresh tokens issued to public clients must be sender-constrained or use refresh token rotation** to detect replay per applicable requirements. Both approaches aim to reduce the impact of copied refresh tokens, using different mechanisms.

| Mechanism | If an attacker only steals the refresh token string | Conditions |
|---|---|---|
| **Bearer refresh token without rotation/binding** | Can keep requesting access tokens within grant scope while valid | Higher risk upon exposure |
| **Rotation + family reuse detection** | Old used token is rejected and reuse can revoke the family | AS maintains state, checks single-use, prevents races |
| **DPoP-bound refresh token** | Someone holding the token string without the matching private key generally cannot exchange it | AS must validate DPoP proof and key binding per profile |
| **mTLS certificate-bound refresh token** | Token string alone is insufficient if AS requires a matching client certificate | Requires mTLS infrastructure and proper AS certificate-binding checks |
| **Rotation combined with sender-constraining** | Has both single-use checks and sender binding | Higher cost/complexity, suited to risk level |

DPoP and mTLS **do not provide absolute protection** if an attacker captures the key/certificate as well, executes code inside the client itself, or accesses the signing mechanism. Notably, the BFF pattern keeps refresh tokens server-side so browser JavaScript cannot read the token string directly, yet **session cookies, XSS, CSRF, BFF channels, and servers** still require protection.

### Where should refresh tokens be stored?

- **Backend/BFF:** server-side token store with access controls, encryption where needed, no plaintext logging; browser holds only a session cookie with appropriate `Secure`, `HttpOnly`, `SameSite` and CSRF protection.
- **Mobile:** use platform secure storage/keystore, protect backups/logs; consider key binding if supported.
- **Pure in-browser SPA:** any token readable by JavaScript faces XSS risk; in-memory storage reduces long-term persistence yet does not stop running malicious scripts. Evaluate BFF, token minimization, and XSS defenses before deciding to store refresh tokens.
- **Never put refresh tokens in URLs/queries, analytics, local logs, crash reports, or headers sent to business APIs**.

## 12. Why don't refresh token families protect against all stolen access tokens?

Separate two incidents:

**Incident 1 — Attacker steals refresh token R0:** Rotation and family tracking can detect reuse of R0 after one party has exchanged the token, thereby revoking the active refresh token and curbing further access token issuance.

**Incident 2 — Attacker steals access token A1:** Without calling the token endpoint, the attacker can try using A1 directly at the resource server. Family tracking at the AS **does not see** every request using A1, so it cannot automatically block those requests.

Additional protective layers needed:

| Layer | Role |
|---|---|
| **Short access token TTL** | Reduces how long a leaked token remains useful |
| **Minimal audience and scope** | Restricts APIs/actions a token can request |
| **Resource-level authorization** | Checks owner, tenant, role/permission, state, and fields |
| **Opaque introspection / JWT revocation strategy** | Improves ability to invalidate access tokens during incidents, accounting for caches |
| **DPoP/mTLS sender-constrained access tokens** | Someone stealing the token string without the key struggles to use it at the RS |
| **Rate limiting, reauthentication, fraud monitoring** | Reduces API abuse and strengthens assurance for sensitive actions |

If logout or family revocation occurs while **JWT A1 remains unexpired and the RS only verifies signature/`exp` locally**, users may still see requests using A1 succeed briefly. This is an architectural property that should be documented in logout/session policies, not a flaw that rotation solves by itself.

## 13. Error responses, auditing, and incident response

### Responses at the token endpoint

For an invalid/expired/revoked refresh token or one invalidated due to reuse, the OAuth token endpoint typically uses **HTTP 400** with error **`invalid_grant`**:

~~~http
HTTP/1.1 400 Bad Request
Cache-Control: no-store
Pragma: no-cache
Content-Type: application/json

{"error":"invalid_grant"}
~~~

Do not return internal details to the caller such as "R0 was already used, R1 is currently active" or "family F1 has token_id N." Those details belong in internal audits. If client authentication fails, use appropriate `invalid_client` error semantics rather than leaking token/grant information.

Upon receiving `invalid_grant`, the client **must not retry indefinitely using the old refresh token**, and instead must treat the session as invalid and initiate re-authentication/re-authorization when appropriate. `429 Too Many Requests` is a quota error; `invalid_grant` is a grant error. The two cases require distinct handling.

### Auditing without leaking tokens

| Event | Information to record | Avoid recording |
|---|---|---|
| Family created | Family ID, client, pseudonymous subject, grant, timestamp | Plaintext refresh token |
| Rotation succeeded | Family ID, internal parent/child token IDs, version, timestamp | Token response, Authorization header |
| Reuse detected | Family ID, internal token ID, event/timestamp, correlation ID, verified source | Re-submitted token string or sender key |
| Family revoked | Scope, reason, acting principal, audit reference | Secrets, unnecessary sensitive data |
| Re-login/re-authorization | New session/family created per policy | Plaintext tokens or passwords |

Metrics should use **low-cardinality** labels (event type, client type, environment), avoiding per-family/token IDs as metric labels. Detailed IDs belong in an audit store with proper access control and retention.

### When genuine reuse is detected

1. **Mark the family suspected compromised** and block further refreshes using the current token.
2. **Record the security event** and evaluate whether already-issued access tokens or other sessions must be revoked.
3. **Notify/redirect to re-authentication** using mechanisms that avoid leaking details to attackers.
4. **Investigate the leak source** such as XSS, logs, storage, compromised mobile apps, proxies, or malware.
5. **Remediate and monitor**; if the attacker also holds the client secret/private key or device control, simply creating a new family is insufficient.

A reuse event may be a benign race, yet the system must understand **why it occurred** before relaxing policy. Never disable reuse detection merely to reduce support tickets.

## 14. Refresh token family test matrix

| Case | Input | Expected outcome |
|---|---|---|
| **Valid refresh** | F1=ACTIVE, R0=ACTIVE, valid client/grant | Issue A1/R1; R0=USED, R1=ACTIVE |
| **Subsequent refresh** | F1=ACTIVE, R1=ACTIVE | Issue A2/R2; R1=USED, R2=ACTIVE |
| **Old token reuse** | Use R0 after R1 was issued | Issue no token; flag family per policy, revoke active token |
| **Attacker exchanges first** | Attacker uses R0, real client uses R0 later | Detect reuse, revoke family; may need to address A1 issued to attacker |
| **Two concurrent requests** | 2 AS replicas receive R0 | Never produce two ACTIVE children; handle subsequent request per policy |
| **Lost refresh response** | AS commits R1, client retries R0 | Never silently issue a new branch; respond/recover per policy |
| **Wrong OAuth client** | Client A's R0 presented with client B | Reject with `invalid_grant` or appropriate error, issue no token |
| **Revoked family** | R2 has correct secret but F1=REVOKED | Reject |
| **Family past absolute lifetime** | R2 used after maximum cap | Reject even if R2 was created recently |
| **Family idle timeout** | Prolonged inactivity exceeding limit | Reject and require re-login per policy |
| **Scope escalation request** | Grant has only `invoice:read`, requests `invoice:delete` | Grant no permissions beyond grant |
| **Wrong resource/audience request** | Refresh requests token for another unpermitted API | Reject or restrict per policy |
| **Wrong sender proof** | DPoP/mTLS token missing valid key/certificate | Reject |
| **Token not found** | Random opaque token never issued | Reject; do not misattribute to any family |
| **Digest storage** | Inspect DB/logs after rotation | No plaintext refresh tokens; USED records remain for reuse checks per retention |
| **Device logout** | Revoke F-mobile, F-browser remains | Only target family is revoked, unless policy broadens scope |
| **Logout all** | Revoke all subject families | All subsequent refreshes rejected; verify access-token lifecycle separately |
| **Rollback bug** | Reuse branch writes COMPROMISED then returns error | COMPROMISED state still commits |
| **Redis/DB failure mid-refresh** | One transaction step fails | Never issue two ACTIVE tokens or skip grant checks |
| **Old token calls resource server** | Use unexpired A1 after revoking F1 | Behavior matches published access-token revocation policy; do not assume family revokes A1 automatically |

### Scenario exercise

User Mai logs into the app on her phone and laptop. The AS issues:

~~~text
Mobile:  family Fm
         Rm0 -> Rm1 (ACTIVE)

Laptop:  family Fl
         Rl0 (ACTIVE)
~~~

An attacker steals **Rm0** from an old log and sends a refresh request. Meanwhile, the mobile app still holds **Rm1**. After the AS checks reuse:

**Question 1: What should the AS do with Rm0 and Rm1?**

Already-used Rm0 must not yield new tokens. Under a strict rotation/reuse detection policy, the AS marks **Fm suspected compromised**, revokes **Rm1**, and forces the mobile app to re-authenticate. It must not merely reject Rm0 and leave Rm1 active by default.

**Question 2: Must Rl0 on the laptop necessarily be revoked?**

**Not by default.** The laptop belongs to a separate **family Fl**. Revoke Fl only if account-wide logout policy applies or investigation reveals broader risk.

**Question 3: Does an access token issued from Rm1 expire immediately when Fm is revoked?**

**Not necessarily.** One must check how the RS validates access token state: offline-only JWTs may remain valid until `exp`; opaque/introspection or denylists can update sooner.

**Question 4: If an attacker steals only an access token and not a refresh token, does the family help detect it?**

**Not directly.** The attacker can use the bearer access token at the intended API until expiration. RS authorization checks, reduced TTL/scope/audience, DPoP/mTLS consideration, monitoring, and access token revocation are needed.

**Question 5: If two mobile tabs simultaneously refresh Rm1 and cause reuse, should strict rotation be turned off?**

Not as the first solution. Fix **single-flight refresh/token synchronization**, inspect AS transactions, and define timeout/race policies before considering security-bound grace/idempotency.

## 15. Refresh token family design checklist

1. **Define family scope:** How is each grant/client/session/device separated? Is there mapping for single-device logout and logout-all?
2. **Choose anti-replay mechanism:** Public clients use rotation or sender-constraining per BCP; should both be combined?
3. **Enforce single-use:** Can a refresh token succeed only once, marking parent USED simultaneously as child becomes ACTIVE?
4. **Track lineage:** Retain sufficient parent/child trace to detect reuse without keeping plaintext tokens indefinitely?
5. **Family-wide revocation:** Does receiving a USED token revoke active descendants, durably commit COMPROMISED, and issue no new grant?
6. **Multi-instance AS race protection:** Are appropriate row locks/CAS/transactions/unique constraints in place to avoid two ACTIVE children?
7. **Handle retries safely:** Does the client use single-flight; is there clear recovery for lost R1 responses without uncontrolled grace windows?
8. **Grant/client binding:** Are tokens bound to the right client and permissions without scope/audience self-escalation; is sender proof checked where applicable?
9. **Lifecycle limits:** Are absolute expiry, inactivity expiry, logout/revocation, and post-retention state cleanup implemented?
10. **Never confuse with access tokens:** Do APIs accept only access tokens matching profile, audience, scope, and permissions; is it understood that family revocation does not automatically cancel old access tokens?
11. **Protect secrets:** Strong CSPRNG, secure storage/hashing, risk-appropriate BFF/mobile/SPA storage, and no logging of refresh tokens?
12. **Monitoring and incident response:** Are reuse events, rotation races, revocations, DB errors, and suspicious behavior classified and logged safely?
13. **Test failure branches:** Wrong client, wrong grant, expired/used/revoked token, logout, 2-replica race, post-timeout retry, and error rollback?

**Remember:** A refresh token family is the **lineage history and state of a refresh token chain within a grant/session**. Rotation prevents old tokens from exchanging again; family tracking helps the AS detect reuse and **revoke active descendant tokens** when a stolen copy is suspected. Secure design requires **atomic state transitions, client/grant binding, bounded lifetimes, client-side token protection, and deliberate race/retry handling**. It protects the issuance of new access tokens, yet **does not automatically protect all already-issued access tokens or replace authorization checks at resource servers**.

### Standards references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** refresh token grant, client binding, `invalid_grant`, and scope limits.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** rotation or sender-constraining refresh tokens for public clients, replay detection, and token protection principles.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants and related revocation policies.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to keys and verifying proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** binding tokens via certificates per applicable profile.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting tokens scoped to intended resources.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` flag and access token state at the RS.
- **RFC 7519 — JSON Web Token (JWT):** claims such as `iss`, `aud`, and `exp`; JWTs do not inherently store single-use refresh history.
- **OpenID Connect Core 1.0:** OAuth/OIDC grants and authentication/offline access requirements per profile.
