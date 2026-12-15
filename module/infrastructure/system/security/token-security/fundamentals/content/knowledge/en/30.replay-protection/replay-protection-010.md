# Detect Reuse

## Learning Objectives

After completing this lesson, you will be able to:

- Define **reuse** and **replay** in token security systems, distinguishing **legitimate reuse** from **unauthorized replay**.
- Understand **refresh token rotation** and **refresh token reuse detection** per **token family / grant**.
- Distinguish **active, consumed, revoked, expired, and unknown** states; never treat every failed request as conclusive proof of an attacker.
- Design **atomic consume-once** operations so two concurrent requests cannot both exchange the same refresh token or authorization code.
- Grasp the roles of **DPoP proof `jti`, `iat`, `htm`, `htu`, `ath`, `nonce`** and a time-bounded **replay cache**.
- Distinguish **access-token `jti`, refresh-token family ID, DPoP `jti`, authorization code ID, and HTTP idempotency key**; these identifiers do not share the same semantics.
- Explain why **JWT signatures, JWE encryption, TLS, and expiration** do not automatically prevent copied Bearer credentials from being reused.
- Handle network errors, retries, multi-tab clients, multiple replicas, clock skew, and eventual consistency without weakening security policy.
- Design data models, SQL transactions, Java pseudocode, observability, incident response, negative tests, and an implementation checklist.
- Apply reuse detection properly with OAuth 2.0/OIDC, access tokens, refresh tokens, DPoP/mTLS, and Resource Server authorization.

## 1. What Does "Detect Reuse" Mean?

**Reuse** means presenting the same token or authentication evidence again. It becomes **suspicious replay** only when the protocol, state, and context dictate that the credential or proof **must not be reused in that manner**.

Consider three operations:

1. **Dashboard calls `GET /orders` twice with the same unexpired Bearer access token:** may be completely normal.
2. **Client exchanges refresh token `RT-1` for `RT-2`, and then `RT-1` is submitted to the token endpoint again:** usually suspicious reuse under a refresh token rotation policy.
3. **A DPoP proof JWT with the same `jti` is re-sent within the anti-replay window:** must be detected and rejected per DPoP rules.

Therefore, there can be no universal function like:

~~~text
if tokenSeenBefore(token):
    rejectAndRevokeAll()
~~~

That approach breaks legitimate OAuth Bearer access tokens and can cause denial of service.

**Reuse detection must be defined by credential type, one-time semantics, trust boundaries, time windows, and intended consequences.**

### Quick Decision Table

| Presented Material | Is Reuse Normal? | What Should Reuse Detection Do? |
| --- | --- | --- |
| **Bearer access token** | Yes, across many HTTP requests within valid lifetime and audience. | Do not treat reappearance alone as compromise; use risk signals, sender-binding, and revocation when needed. |
| **ACTIVE refresh token** | May be used to refresh once if the system applies rotation. | Atomically consume, issue next RT, transition old RT to `CONSUMED`. |
| **CONSUMED refresh token** | No, under strict rotation. | Reject; trigger compromise/family-revocation policy per threat model. |
| **Authorization code** | No; codes are redeemed at most once. | Atomic one-time redemption; reject re-redemption. |
| **DPoP proof JWT** | Must not replay the same `jti` inside the validation window. | Verify proof and use an atomic deduplication cache. |
| **OIDC `nonce`** | Binds an authentication response to a specific transaction. | Verify `nonce` bound to `state`/transaction; do not turn `nonce` into an arbitrary global one-time token. |
| **HTTP business idempotency key** | Can be re-sent for the same operation/retry. | Return the corresponding result per contract, avoiding a second side effect. |
| **mTLS-bound access token** | Can serve multiple valid requests. | Check certificate binding on every request; do not require single-use access tokens. |

## 2. Threat Model: What Does the Attacker Have and Want?

Suppose the system includes:

- **Authorization Server (AS)** issuing access tokens (AT) and refresh tokens (RT).
- **OAuth client** (a Dashboard app or backend service).
- **Resource Server (RS)** (Orders API).
- **User** holding `orders:read` permission, not `orders:approve`.
- **Attacker** able to obtain tokens from logs, browser storage, malware, request captures, or a compromised server.

The attacker's goals may include:

- Using a stolen AT to call APIs until it expires.
- Using a stolen RT to continuously mint fresh ATs or sustain a session.
- Replaying an authorization code or DPoP proof.
- Tricking the system with two concurrent requests so both consume a single-use credential.
- Triggering false-positive reuse to disrupt legitimate user sessions.
- Exploiting inconsistent replay caches across replicas, overly wide grace windows, or network retry flaws.

~~~mermaid
flowchart LR
    AS["Authorization Server"] -->|"AT / RT"| C["OAuth Client"]
    C -->|"Bearer AT"| RS["Orders API"]
    C -->|"RT refresh request"| AS
    X["Attacker steals RT copy"] -.->|"Re-presents used RT"| AS
    Y["Attacker captures DPoP proof"] -.->|"Replays proof"| RS
    AS --> DET["Refresh reuse detector / family state"]
    RS --> PROOF["DPoP verification + replay cache"]
~~~

### Complementary Defense Layers

| Layer | Protects Against | Does Not Automatically Protect Against |
| --- | --- | --- |
| **TLS** | Eavesdropping/tampering in transit when properly configured. | Tokens copied from endpoints, memory, or logs. |
| **JWT/JWS signature** | Detects altered claims; authenticates signing origin per key trust. | Replaying an unmodified Bearer token. |
| **JWE encryption** | Keeps claims confidential per recipient/key trust. | Reusing the exact Bearer JWE string. |
| **`exp` / `nbf`** | Bounds the token's validity window. | Repeated use while still within the validity period. |
| **Refresh token rotation** | Turns the old RT into a consumed credential; helps detect copied RTs. | Completely stopping a stolen RT from being used **before** the legitimate client. |
| **DPoP/mTLS binding** | Binds AT to the caller's key/certificate per profile. | Compromise where the attacker steals both token and private key / client runtime. |
| **Token revocation / introspection** | Can block AT/RT/grant before expiry depending on architecture. | Automatic instant sync to every RS cache unless propagation is designed. |

**No single control eliminates all replay risk.** You must analyze whether the attacker holds only the token, or also the sender private key/secret and authorization-server access.

## 3. Reuse and Replay Are Not Synonymous

**Reuse** describes repeated presentation. A **replay attack** is the deliberate reuse of an already-valid credential, proof, or message to defeat freshness or ownership goals of a protocol.

Bearer AT example:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_ACCESS_TOKEN
~~~

A legitimate client can send this request many times. If the API sets `used=true` on the AT and blocks the second request, it invents one-time semantics absent from ordinary Bearer tokens.

With RT rotation, however:

~~~http
POST /oauth/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=EXAMPLE_RT1
~~~

Once `RT1` has been exchanged for `RT2`, that request reappearing could stem from:

- An attacker using a stolen copy of `RT1`.
- The client retrying after losing the response containing `RT2`.
- Two tabs/processes of the same client accidentally refreshing with `RT1` together.
- A proxy or retry library blindly repeating a `POST`.
- The client still holding `RT1` because persisting `RT2` failed.
- A server rollback or replication bug leaving `RT1`'s state inconsistent.

**Detecting reuse does not identify the attacker by itself.** It is a signal triggering security actions, auditing, and appropriate recovery.

### Reuse Signal vs. Compromise Verdict

A system might record:

~~~text
signal: REFRESH_TOKEN_REUSE_DETECTED
evidence: previous token state = CONSUMED
confidence: credential reuse observed
cause: unknown until investigation
action: revoke active family according to policy
~~~

Never log statements like **"user was definitely hacked"** as a forensic certainty from a single repeated request.

## 4. Refresh Token Rotation: The Foundation for Detecting Reuse

A **refresh token** lets a client request fresh access tokens at the AS without forcing the user to log in every time. Because it usually outlives an AT, an exposed RT can be dangerous.

**Refresh token rotation** replaces the RT on every successful refresh:

~~~text
RT1 --successful refresh--> RT2
RT1: CONSUMED
RT2: ACTIVE

RT2 --successful refresh--> RT3
RT2: CONSUMED
RT3: ACTIVE
~~~

Per OAuth 2.0 Security Best Current Practice (RFC 9700), for public clients, refresh tokens must be **sender-constrained or use refresh token rotation** to detect replay whenever the AS issues RTs.

### Sequence Flow

~~~mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant DB as Token/Grant State Store
    participant X as Attacker holding RT1 copy

    C->>AS: refresh_token=RT1
    AS->>DB: Atomic consume RT1 if ACTIVE
    DB-->>AS: RT1 CONSUMED, issue RT2 ACTIVE
    AS-->>C: AT2 + RT2
    X->>AS: refresh_token=RT1 (reused)
    AS->>DB: Lookup RT1 = CONSUMED
    DB-->>AS: REUSE_DETECTED
    AS->>DB: Revoke active token family/grant per policy
    AS-->>X: invalid_grant
    C->>AS: refresh_token=RT2
    AS-->>C: invalid_grant if family was revoked
~~~

Why might the entire **active family** need revocation? If both attacker and client held `RT1`, the AS usually **cannot tell who exchanged `RT1` first**. `RT2` could be in the attacker's hands. Blocking only `RT1` upon detecting `RT1` reuse would let an attacker holding `RT2` keep minting tokens.

### Three Essential Properties

1. **One-time transition:** an `ACTIVE` RT can transition to consumed successfully at most once.
2. **Family lineage:** the AS links `RT1→RT2→RT3` to a grant/token family to respond upon reuse.
3. **Atomicity:** two concurrent requests can never both win and issue two valid RT successors from the same `RT1`.

**Rotation without family state and an explicit revocation policy is often just issuing new tokens—insufficient for true reuse detection.**

## 5. Token Family / Grant and Chain Lineage

A **token family** represents the sequential RTs issued for the same authorization grant or session policy.

~~~mermaid
flowchart LR
    G["Grant / RT family F"] --> A["RT1: CONSUMED"]
    A --> B["RT2: CONSUMED"]
    B --> C["RT3: ACTIVE"]
    C --> D["RT4: FUTURE"]
    X["Reuse RT1 or RT2"] -.-> R["Mark family F COMPROMISED/REVOKED"]
    R -.-> C
~~~

**RT4: FUTURE** illustrates a potential future successor only, not an issued credential while `RT3` has not yet refreshed.

### Fields Worth Managing

| Field | Data | Purpose |
| --- | --- | --- |
| **`family_id`** | Random/unpredictable ID or internal DB ID. | Groups tokens along the same grant lineage. |
| **`grant_id`** | Verified authorization grant. | Links client, user, consent, scope, and audience. |
| **`client_id`** | Client issued the RT. | Stops another client from using the RT. |
| **`subject/tenant`** | User or workload, when present in profile. | Incident scoping and account/tenant isolation. |
| **RT identity/digest** | HMAC/hash lookup of high-entropy RT. | Looks up tokens without storing raw RTs in the DB. |
| **`parent_id` / `successor_id`** | Rotation linkage. | Tracks consumed tokens and identifies the active descendant. |
| **`status`** | `ACTIVE`, `CONSUMED`, `REVOKED`, `EXPIRED`. | Enforces one-time semantics and reuse detection. |
| **`issued_at` / `consumed_at`** | Issuance/consumption timestamps. | Forensics, retries, race analysis. |
| **`family_expires_at`** | Maximum lifetime of grant/RT family. | Stops rotation from extending access indefinitely. |
| **`sender binding`** | DPoP/mTLS/client identity where applied. | Checks that the credential comes from the rightful holder. |
| **`reason / incident`** | `REUSE_DETECTED`, `USER_LOGOUT`, `ADMIN_REVOKE`... | Distinguishes revocation causes. |

Each JWT/RT's lineage is tracked **in AS storage**. Never let a client self-submit `family_id` as authority to revoke someone else's family.

### Bounding Family Lifetime

A fresh token may be issued on each refresh, yet the system needs a policy:

~~~text
family.absoluteExpiry = grantStart + maximumRefreshLifetime
successorExpiry = min(now + perTokenLifetime, family.absoluteExpiry)
~~~

This is an **example policy**, not a mandatory RFC limit. Issuing a successor **must not extend the final deadline indefinitely** when an absolute lifetime policy exists.

### Family vs. Global Account Session

One user may log in from a phone, browser, and BFF with **three distinct grants/token families**. Reuse in one family does not automatically require logging out every device unless risk policy demands it. Conversely, widespread compromise may warrant an account-wide response.

**Revocation scope needs clear rules:** re-presented token, active descendant, entire family, grant, or broader account/session.

## 6. Reuse Signals and Outcomes

| RT Lookup Outcome | Interpretation | Typical Appropriate Action |
| --- | --- | --- |
| **`ACTIVE`** | Token may be exchanged if all other conditions pass. | Atomic consume + issue successor. |
| **`CONSUMED`** | Token was already exchanged once. | Reuse signal; reject; revoke family per strict rotation policy. |
| **`REVOKED`** | Token/grant was previously invalidated. | Reject; issue no successor; audit. |
| **`EXPIRED`** | Credential past expiration. | Reject; do not assume reuse compromise by default. |
| **`UNKNOWN`** | Not found in trusted store. | Reject; prevent token existence probing; do not guess family. |
| **`WRONG_CLIENT`** | Token bound to another client. | Reject; security signal; do not let attacker arbitrarily revoke family. |
| **`BINDING_MISMATCH`** | Invalid proof of possession / certificate. | Reject, audit; apply compromise policy per threat model. |
| **`FAMILY_COMPROMISED`** | Family already flagged for reuse/compromise. | Reject all descendants per family state. |

**Never return detailed internal status to untrusted clients** such as "token was already used on another device." The OAuth token endpoint normally returns a generic error like **`invalid_grant`** for invalid RTs. Keep details in access-controlled telemetry.

## 7. RT Storage Techniques: Protecting Raw Tokens and Lookup Ability

An RT should be generated from a CSPRNG with high entropy. For opaque RTs, the AS can store only a **lookup digest** rather than the raw token:

~~~text
rawRefreshToken <- CSPRNG(high entropy bytes)
lookupDigest = HMAC_SHA256(serverLookupSecret, rawRefreshToken)
store lookupDigest + family metadata
return rawRefreshToken only to authorized client
~~~

An HMAC lookup secret is a practical operational choice to avoid keeping raw RTs in the database. If the token has high entropy, `SHA-256(token)` for lookup can also work depending on threat model; HMAC isolates fingerprints from parties lacking the secret.

### What Not to Do

- Never log raw RTs in access logs, metric labels, crash reports, or tickets.
- Never use a user's password as an RT or HMAC secret.
- Never generate a short, predictable RT string and hope hashing saves it.
- Never reuse the HMAC lookup secret for JWT signing, password hashing, or webhook MACs.
- Never treat a sensitive `family_id` as authorization to revoke without verifying the grant/client.
- Never allow SQL/Redis logs to record raw RTs in queries.
- Never simply delete every old RT record: retain **tombstones / used-token evidence** per security retention to catch reuse within the relevant window.

### Tombstones and Retention

If `RT1`'s record is deleted immediately upon rotating to `RT2`, when an attacker sends `RT1` again, the AS sees only **`UNKNOWN`** and has no idea which family to revoke.

Retain one of:

- `CONSUMED` records and `family_id`.
- A tombstone mapping `RT digest → family_id/status`.
- An equivalent authenticated lineage/reuse ledger.

**Retention must cover the period an old RT could be replayed** under your threat model while obeying privacy/retention rules. Never store raw tokens just to detect reuse.

## 8. Atomic Consume: Mandatory Prerequisite for Reuse Detection

Suppose two requests **A and B** submit `RT1` nearly simultaneously:

~~~text
T1: A reads RT1.status = ACTIVE.
T2: B reads RT1.status = ACTIVE.
T3: A issues RT2 and marks RT1 CONSUMED.
T4: B issues RT3 and marks RT1 CONSUMED.
~~~

Without proper transaction design, **both `RT2` and `RT3` can become valid**, breaking the one-time semantics of refresh token rotation.

### Desired State Transitions

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: issue RT
    ACTIVE --> CONSUMED: atomic successful refresh
    ACTIVE --> REVOKED: grant revoke / logout / admin action
    ACTIVE --> EXPIRED: expiry policy
    CONSUMED --> REUSE_DETECTED: presented again
    REUSE_DETECTED --> [*]: family revocation response
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

In this model, **`REUSE_DETECTED` can simply be an event/outcome**, not necessarily a persisted token state; the token record remains `CONSUMED` and the family moves to `COMPROMISED`/`REVOKED`.

### Principles

- **An `ACTIVE` RT can transition to `CONSUMED` successfully at most once.**
- Creating the successor, recording parent-child lineage, and updating family state must have appropriate **atomic/transactional** guarantees.
- Never return `RT2` to the client **before** the state of `RT1` and `RT2` commits durably.
- When seeing `RT1` already `CONSUMED`, trigger the reuse branch consistently across replicas.
- If a transaction rolls back, `RT1` must not remain `CONSUMED` while `RT2` is usable, or vice versa.

**A separate Redis `GET` + `SET` or an insufficiently constrained `UPDATE` can race.** Use atomic compare-and-set, database transactions, or scripts with matching semantics.

## 9. Minimal Data Model for Refresh Token Families

Illustrative schema (PostgreSQL-like) for opaque RT lookups. This is a **learning design pattern**; adapt constraints, indexes, retention, and consistency to production.

~~~sql
CREATE TABLE refresh_families (
    family_id          UUID PRIMARY KEY,
    grant_id           UUID NOT NULL,
    client_id          TEXT NOT NULL,
    subject_id         TEXT,
    state              TEXT NOT NULL CHECK (
        state IN ('ACTIVE', 'COMPROMISED', 'REVOKED', 'EXPIRED')
    ),
    absolute_expires_at TIMESTAMPTZ NOT NULL,
    current_token_id   UUID,
    created_at         TIMESTAMPTZ NOT NULL,
    revoked_at         TIMESTAMPTZ,
    revoke_reason      TEXT,
    generation         BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE refresh_tokens (
    token_id          UUID PRIMARY KEY,
    family_id         UUID NOT NULL
                      REFERENCES refresh_families(family_id),
    parent_token_id   UUID REFERENCES refresh_tokens(token_id),
    token_lookup_hmac BYTEA NOT NULL UNIQUE,
    state             TEXT NOT NULL CHECK (
        state IN ('ACTIVE', 'CONSUMED', 'REVOKED', 'EXPIRED')
    ),
    issued_at         TIMESTAMPTZ NOT NULL,
    consumed_at       TIMESTAMPTZ,
    expires_at        TIMESTAMPTZ NOT NULL,
    successor_token_id UUID
);

-- Each family has at most one ACTIVE RT.
CREATE UNIQUE INDEX one_active_rt_per_family
ON refresh_tokens (family_id)
WHERE state = 'ACTIVE';

-- One parent cannot produce two successors.
CREATE UNIQUE INDEX one_successor_per_parent
ON refresh_tokens (parent_token_id)
WHERE parent_token_id IS NOT NULL;
~~~

### What Is Missing from the Illustrative Schema?

- Key version for the token lookup HMAC and a lookup-secret rotation strategy.
- Partitioning/tombstone retention, indexes on `issued_at`/`consumed_at`.
- Sender-constrained RT metadata (DPoP/mTLS, certificate thumbprint).
- Consent/scopes/resource authorization and refresh token lifetime bounds.
- Multi-region writes, fencing, or globally linearizable family state.
- Encryption at rest, audit event outbox, and transaction isolation.
- DB privilege separation so resource servers cannot read refresh token records.

**This schema is not "production-ready DDL."** It illustrates the family/parent/status/lookup relationships required to detect reuse.

### Why Are Unique Indexes Needed?

- A unique token digest prevents lookup ambiguity.
- A unique active RT per family prevents two active descendants from coexisting.
- A unique `parent_token_id` prevents one parent from spawning two successors under concurrent transactions.

**Constraints reinforce transactions; they do not replace checking client binding and family state.**

## 10. SQL Transaction: Consuming `RT1` and Issuing `RT2`

A safe approach **locks the family row first**, then locks the token row, inspects state, and inserts the successor within one transaction. Simplified example:

~~~sql
BEGIN;

-- Application already located the token row via lookup digest and
-- validated client/grant/sender-bound context.
-- Lock family in a consistent order across all code paths.
SELECT family_id, state, absolute_expires_at, current_token_id
FROM refresh_families
WHERE family_id = :family_id
FOR UPDATE;

SELECT token_id, family_id, state, expires_at
FROM refresh_tokens
WHERE token_id = :presented_token_id
  AND family_id = :family_id
FOR UPDATE;

-- Branch in application:
-- a) family != ACTIVE -> DENY
-- b) token == CONSUMED -> REUSE DETECTED
-- c) token != ACTIVE / expired / wrong current token -> DENY
-- d) token ACTIVE + valid binding -> proceed

-- After checking (d), RT1 stops being ACTIVE before creating RT2:
UPDATE refresh_tokens
SET state = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :presented_token_id
  AND state = 'ACTIVE';

-- Must assert affected_rows = 1; otherwise ROLLBACK/handle race.
-- Raw RT2 must be generated by CSPRNG in the application;
-- database stores only the lookup digest, never plaintext RT2.
INSERT INTO refresh_tokens (
    token_id, family_id, parent_token_id, token_lookup_hmac,
    state, issued_at, expires_at
) VALUES (
    :rt2_id, :family_id, :presented_token_id, :rt2_lookup,
    'ACTIVE', CURRENT_TIMESTAMP, :rt2_expires
);

UPDATE refresh_tokens
SET successor_token_id = :rt2_id
WHERE token_id = :presented_token_id;

UPDATE refresh_families
SET current_token_id = :rt2_id,
    generation = generation + 1
WHERE family_id = :family_id
  AND state = 'ACTIVE';

-- Must assert affected_rows = 1.
COMMIT;
~~~

Only after a successful **COMMIT** may the AS return **`AT2` and `RT2`** to the client. The access token may have been signed earlier, yet **must never be released** to the caller if the transaction fails.

### When Concurrent Request B Arrives

Request B blocks on the same family lock. Once request A commits, B sees `RT1` in `CONSUMED` state. B must run the **reuse event** path per policy rather than minting a new successor.

If the system wants to separate **unexpected retries** from **compromise**, it needs a specifically designed retry protocol and recognition mechanism—never naively let a `CONSUMED` RT exchange once more during a grace window without risk review.

### Reuse Branch and Revoking the Family

Application step once the family is locked:

~~~sql
-- SQL pseudocode; run only after confirming the token belongs to the family
-- and reuse conditions are verified per policy.
UPDATE refresh_families
SET state = 'COMPROMISED',
    revoked_at = CURRENT_TIMESTAMP,
    revoke_reason = 'REFRESH_TOKEN_REUSE',
    generation = generation + 1
WHERE family_id = :family_id
  AND state = 'ACTIVE';

UPDATE refresh_tokens
SET state = 'REVOKED'
WHERE family_id = :family_id
  AND state = 'ACTIVE';

-- Record audit/outbox event in the same transaction.
-- COMMIT, then respond with invalid_grant.
~~~

**Never allow an unknown RT string to self-declare a victim's `family_id` and revoke that family.** Look up digest → existing token record → family, verify client/context, and rate-limit abuse. Anyone holding a real old RT can intentionally replay it to force family revocation; that is an inherent trade-off of replay detection, requiring storage protection and rate limits.

### Family Lock Ordering

Every flow modifying an RT family (refresh, logout, admin revocation, reuse handling) must follow **consistent lock ordering** to avoid deadlocks—typically locking the family first and then the token. If different flows lock in reverse order, deadlocks will occur under real load.

## 11. Refresh Request: HTTP and Error Responses

Request (fictional unusable values):

~~~http
POST /oauth/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=EXAMPLE_REFRESH_TOKEN
~~~

For confidential clients, also **authenticate the client** per registered method. For public clients, enforce sender-constraining or rotation per AS policy, verify client binding, and check refresh conditions. Sample values are not real credentials.

### Successful Refresh

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "EXAMPLE_RT2"
}
~~~

If the AS performs rotation, the client **must durably and securely replace the old RT with the new RT**. Never continue sending `RT1` on the next refresh.

### Reused Refresh Token

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant"
}
~~~

Never return details such as **`family_id`, previous client IP, user identity, successor RT token ID, or the specific security reason** to the token presenter. Keep those details in internal audits.

### Important Steps After `invalid_grant`

- A legitimate client should clear the rejected credential family and trigger appropriate **re-authentication/recovery**.
- Never loop indefinitely retrying the old RT.
- Never silently downgrade to password grant or a less secure bypass flow.
- Once the server revokes the whole family, successor RTs in that family must also be blocked, even if the client still holds `RT2`.

## 12. Lost Response During Refresh: Source of False-Positive Reuse

A real-world failure:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as AS
    participant DB as RT family store
    C->>AS: Refresh with RT1
    AS->>DB: RT1 CONSUMED, RT2 ACTIVE (COMMIT)
    AS--xC: Response AT2 + RT2 lost on network
    C->>AS: Retry POST with RT1
    AS->>DB: RT1 already CONSUMED
    DB-->>AS: REUSE_DETECTED
    AS-->>C: invalid_grant; family may be revoked
~~~

**The server cannot tell for certain whether this is a legitimate client retry or an attacker holding `RT1`** from `RT1` alone. That is an inherent trust boundary of bearer RT rotation.

### Client-Side Mitigations

1. Use **single-flight refresh**: multiple requests needing a fresh token await a single refresh operation.
2. Synchronize RT updates across tabs/processes per platform (where available).
3. Never let the HTTP client automatically retry `POST` to the token endpoint without an explicit contract.
4. Persist `RT2` securely and **atomically** before using `RT2` for the next refresh.
5. Never retain `RT1` in storage longer than necessary.
6. Upon receiving `invalid_grant`, stop the refresh loop and prompt re-authentication where appropriate.
7. Audit mobile/offline/background-service edge cases that might refresh the same session concurrently.

### Grace Period: Pros and Cons

Some systems consider a short grace period to cut down false positives from network loss or concurrent refreshes.

**Risk:** letting a consumed `RT1` be reused during a grace window without protective bindings allows an attacker holding `RT1` to refresh during that window as well and evade reuse detection.

Options requiring security review:

- **No grace period**, accepting re-authentication when retries are unsafe.
- An **idempotent refresh retry protocol** tightly bound to the authenticated client / sender key and a trustworthy operation ID, serving a strictly protected cached response.
- **Sender-constrained refresh tokens** to make copied RTs unusable without the key.
- A dedicated response-recovery mechanism rather than minting two independent successors.

**There is no "safe by default" grace window valid for all OAuth clients.** If building one, analyze whether an attacker could obtain both the token and the idempotency key / request headers.

## 13. Idempotency Differs from Reuse Detection

In business logic, idempotency lets you **repeat an operation without duplicating side effects**. In credential security, a one-time value usually requires **rejecting the second request**.

| Concept | Purpose | Example |
| --- | --- | --- |
| **Refresh token rotation** | Issues a new RT successor, blocks old credential. | `RT1` used twice → `invalid_grant`/reuse signal. |
| **One-time authorization code** | Prevents exchanging a code multiple times. | `Code1` redeemed twice → fails. |
| **DPoP proof `jti`** | Prevents reusing the same proof inside the replay window. | Re-presented proof JTI → fails. |
| **HTTP idempotency key** | Identifies retries of the same business operation. | Repeated `POST /orders` with same key → does not create a second order. |

Never blindly let a client-supplied **`Idempotency-Key`** re-exchange an already-`CONSUMED` `RT1` without verifying sender binding and a secure recovery contract. If an attacker copied the full request, they copied the idempotency key too.

### Business POSTs Differ from Token Refreshes

An Order service can return the same order-creation result when a client re-sends the same idempotency key, yet must still check **authorization and token validity on every request**.

**Idempotency never permits skipping OAuth authentication.** An idempotency key is not a Bearer credential, nor proof that the current caller initiated the original request.

## 14. Scope of Reuse Detection Across Layers

Reuse is handled in at least three places:

~~~mermaid
flowchart TD
    C["Client"] --> AS["Authorization Server token endpoint"]
    C --> RS["Resource Server"]
    C --> APP["Business API operation"]
    AS --> RT["RT family state / grant revocation"]
    RS --> DPOP["DPoP proof validation / replay cache"]
    APP --> IDEMP["Business idempotency / duplicate event tracking"]
~~~

- **AS** owns refresh token families and authorization code state.
- **RS** owns sender proof / replay validation for HTTP requests when using DPoP, plus verifying AT issuer/`aud`/scope/expiry.
- **Business API** owns idempotency of business actions such as payments or order approvals.

Never build one **global "token reuse cache"** to do all three jobs without separating keys, TTLs, semantics, and consequences.

### Orders API Example

A user with an AT carrying `orders:read` calls `GET /orders` three times: **allowed** if all calls pass authorization.

The same user calls `POST /orders` twice with the same idempotency key: the API can guarantee creating **one order**, while still validating AT/request permissions.

The same `RT1` sent twice to the AS after rotation: the AS handles **refresh reuse**, not the Orders API.

The same DPoP proof `jti` sent twice to the RS: the RS handles **proof replay**, without necessarily revoking the entire RT family immediately.

## 15. Never Rely Solely on IP Address or User-Agent

An attacker may send requests from:

- The same NAT, VPN, or proxy as the legitimate client.
- A different IP address due to mobile roaming.
- A Browser/User-Agent identical to the real client.
- A compromised server or extension sharing the same session context.

A heuristic like:

~~~text
if same refresh token from new IP:
    definitely attacker
~~~

is wrong. IP/UA/ASN/device signals can inform **risk scoring**, yet never replace **cryptographic sender binding** or one-time state.

### Which Risk Signals Are Valuable?

- The same `CONSUMED` RT arriving from distinct geographies/networks.
- Repeated DPoP proofs with matching `jti`/`htm`/`htu`.
- Repeated `invalid_grant` errors across clients/grants.
- Refresh tokens presented with wrong client bindings or unexpected automation.
- AT usage patterns targeting unusual audiences or endpoints.
- Users reporting sudden logouts following family revocation.

These signals aid investigation and policy tuning; weigh **false positives, privacy, retention, and deliberate revocation-DoS attacks**.

**Never treat an IP address as a stable security identity for an OAuth session.**

## 16. DPoP Proof Replay: `jti` Is Not a Refresh Token Family

**DPoP — Demonstrating Proof of Possession** (RFC 9449) is an OAuth sender-constraining mechanism using a **client asymmetric signature** bound to a specific request.

Unlike a Bearer token, a request carrying a DPoP-bound access token needs a proof showing the caller holds the private key bound to the token.

A DPoP proof is typically a JWT with header:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "EXAMPLE_PUBLIC_X",
    "y": "EXAMPLE_PUBLIC_Y"
  }
}
~~~

Public JWK `x`/`y` here are placeholders and do not form a valid public key. The private key **must never appear inside the DPoP header**.

Illustrative claims when calling Orders API:

~~~json
{
  "jti": "proof-id-example-9321",
  "htm": "GET",
  "htu": "https://orders.example.test/api/orders",
  "iat": 1795400000,
  "ath": "EXAMPLE_BASE64URL_SHA256_OF_ACCESS_TOKEN"
}
~~~

The **`iat`** value is illustrative; the server must validate against current environment time and its freshness policy. **`ath`** in requests to a Resource Server binds the proof to the accompanying access token; it is computed per RFC 9449, not an arbitrary string.

### Key Fields

| Component | Meaning | Key Check |
| --- | --- | --- |
| **`typ=dpop+jwt`** | Identifies a DPoP proof JWT. | Reject any other JWT type. |
| **`alg`** | Profile-supported asymmetric signature algorithm. | Reject `none`/`HS256` and disallowed algorithms. |
| **`jwk`** | Public key used to verify proof. | Valid public key format; no private fields. |
| **`jti`** | Unique identifier per proof JWT. | Block reusing the same `jti` inside the replay window per key/realm. |
| **`htm`** | HTTP method. | Matches the current request's method. |
| **`htu`** | Target HTTP URI per DPoP rules. | Matches current URI per RFC normalization; do not mistake proxy host. |
| **`iat`** | Proof issued-at time. | Lies within acceptable freshness window; bounded skew. |
| **`ath`** | Access token hash in RS proofs. | Must match the request's access token. |
| **`nonce`** | Server-issued challenge when required by policy. | Must match valid nonce, expiry, and replay/issuance policy. |

### Token Endpoint vs. Resource Server

A DPoP proof at the **AS token endpoint** binds the token request's method and URI and may carry a server nonce. It does not require **`ath`** the way a client presenting an access token to a Resource Server does.

A DPoP proof at an **RS** must check binding to the **access token** via `ath` and the public key thumbprint linked to the token's confirmation claim per profile.

**Never apply a single blanket rule for `ath`/nonce across all DPoP endpoints while ignoring RFC-defined differences.**

## 17. DPoP `jti` Replay Cache and Atomic Uniqueness

A validly signed proof JWT **can still be replayed verbatim** unless the server records seen `jti` values for the duration of the acceptance window.

### Verification Flow

~~~mermaid
sequenceDiagram
    participant C as DPoP Client
    participant RS as Orders API
    participant KEY as Verified token/key context
    participant CACHE as Shared replay cache

    C->>RS: AT + DPoP proof P1
    RS->>RS: Strict parse proof, typ/alg, signature
    RS->>KEY: Check jkt/ath/htm/htu/iat/nonce binding
    KEY-->>RS: Valid current-request proof
    RS->>CACHE: Atomically insert (realm,jkt,jti) if absent
    CACHE-->>RS: Inserted, first use
    RS-->>C: Authorized result per scope/permission
    C->>RS: Replay same AT + proof P1
    RS->>KEY: Verify proof/binding
    KEY-->>RS: Structurally valid
    RS->>CACHE: Insert same (realm,jkt,jti) if absent
    CACHE-->>RS: Already exists
    RS-->>C: Reject replayed proof
~~~

In practice, authentication/authorization also validates issuer, audience, token type, expiry, access token status, and business permissions. The diagram focuses on **detecting proof reuse**.

### What Goes into the Replay Key?

One possible design:

~~~text
replayKey = HMAC_SHA256(
    cacheIndexSecret,
    realmId || canonicalKeyThumbprint || DPoP_jti
)
~~~

This is an **illustrative internal cache-key formula**, not a mandatory RFC format. When concatenating, specify length-prefixed encoding or domain separation to prevent ambiguity. **`realmId`** must reflect the scope of RS/AS sharing uniqueness requirements. If the same DPoP key accesses multiple services, each service may maintain its own replay state per trust boundary and RFC profile.

**Never use bare `jti` as a global cache key ignoring key/realm**, as two clients could collide by accident or design. Conversely, do not scope uniqueness narrowly by full URL if policy demands `jti` uniqueness across endpoints for the same key/window; an attacker could replay on another endpoint to bypass the cache.

### Atomic SET-If-Absent

Conceptual Redis example:

~~~text
SET replay:<opaque_digest> seen NX PX <ttl_milliseconds>
~~~

- **`NX`:** succeeds only if the cache key does not exist yet.
- **`PX`:** replay record expiration in milliseconds.
- Two concurrent requests with the same `replayKey`: exactly one insert wins if both hit the **same atomic authority**.
- When insert fails because the key exists: reject the replayed proof.
- When the cache is unavailable: never assume the proof is fresh.

**Never use separate `GET` then `SET`**:

~~~text
if redis.get(key) is null:
    redis.set(key, "seen")
    accept()
~~~

Two requests can both read `null` before either writes. Replace with a **single atomic insert** or an equivalent unique constraint / transaction.

### Replay Record TTL

Do not blindly set TTL to the **access token lifetime**. Base TTL on the **proof acceptance window**, timestamp skew, server nonce semantics, cross-replica distribution, and potential clock drift.

Example:

~~~text
proof accepted only if:
    iat within server-configured recent/future window
    AND optional nonce valid
    AND replayKey not previously committed for this window

replay record retention:
    long enough that the same proof cannot be accepted
    again while it still passes freshness/nonce checks
~~~

If the replay record expires **while the proof is still considered fresh**, the same proof can be accepted again. If TTL is unboundedly long, the cache wastes memory unnecessarily.

### Mark `jti` Only After Proof Verification

An attacker could send forged proofs containing guessed `jti`s. If the server writes `jti` into the cache **before verifying signature/binding**, the attacker can cause cache poisoning / DoS.

Better order:

1. Parse with bounded size and syntax.
2. Verify proof signature, `alg`, and public JWK.
3. Verify `htm`/`htu`/`iat`/`ath`/nonce and key binding.
4. **Atomically insert the replay key** right before accepting the proof.
5. Check authorization and execute the request per contract.

Ordering may be optimized per library, yet no proof may be accepted without a **uniqueness decision** when policy mandates one-time `jti`.

## 18. DPoP `nonce` and Replay Windows Do Not Replace Each Other

A Resource Server / AS may require a **server-provided DPoP nonce** per RFC 9449.

Why require a nonce?

- Provides receiver-controlled freshness.
- Reduces reliance on client clocks.
- Helps curb certain pre-generated proofs and clock-skew issues.
- Supplies additional anti-replay context when implemented properly.

However, **a nonce alone does not make `jti` uniqueness unnecessary**. If a nonce can be reused across multiple requests within a window, an attacker can replay the exact proof carrying that valid nonce.

### Nonce Challenge Flow per Profile

~~~text
1. RS/AS requires a nonce.
2. Client receives challenge and server-provided nonce.
3. Client builds a fresh DPoP proof containing that nonce.
4. Server verifies nonce validity + method/URI/time/key binding.
5. Server still checks jti reuse per acceptance policy.
~~~

Do not confuse a server DPoP nonce with an **OIDC authentication-transaction `nonce`**. Both share a name yet differ in purpose, origin, and verification rules.

### One DPoP Proof Must Never Be Reused Across Requests

The client must generate a **fresh proof with a fresh `jti` for every HTTP request requiring DPoP**, even when reusing the same access token and private key.

Clients must never cache a proof JWT and attach it to multiple API calls simply because the proof remains inside its time window.

## 19. Sender Binding: mTLS and DPoP Differ from a Replay List

### DPoP-Bound Access Token

An access token can carry a public-key thumbprint under **`cnf.jkt`** per profile. The RS must verify the matching DPoP proof key, access-token hash, request binding, and proof replay.

When an attacker holds only the raw access token without the DPoP private key, the copied AT **is insufficient** to call the RS if sender-constraining is enforced properly.

### mTLS Certificate-Bound Access Token

Under RFC 8705, an access token can be bound to a client certificate, typically via a confirmation claim such as **`cnf.x5t#S256`**. The RS verifies that the request's actual TLS client certificate matches the token binding.

Never mark an mTLS-bound AT **single-use**: legitimate clients can make multiple requests using the same AT and certificate. mTLS prevents replay by an attacker **holding only the token**, not an attacker holding both the token and the certificate private key or controlling the client runtime.

### Comparison

| Mechanism | What Is Checked on Request | Reuse Semantics |
| --- | --- | --- |
| **Bearer AT** | Token validity, issuer/`aud`/scope/expiry. | Token can be used many times. |
| **DPoP AT** | AT + per-request proof with signature, `htm`/`htu`/`ath`/`iat`/`jti`, and nonce if required. | AT can be used many times; **proof `jti`** requires freshness/anti-replay. |
| **mTLS-bound AT** | AT + TLS client certificate matching binding. | AT and certificate work across many requests; requires rightful holder. |
| **Rotating RT** | RT + client/sender binding + active family state. | Each RT can be consumed at most once. |

**Never turn sender-binding into a substitute for authorization.** The RS still checks `aud`, scope, principal, tenant, and permissions on every request.

## 20. Authorization Codes: Reuse Signals Code Interception or Faulty Redemption

In the OAuth 2.0 Authorization Code Flow, an **authorization code** is a short-lived, **one-time** credential.

~~~text
AS issues authorization code CODE1
Client exchanges CODE1 at token endpoint
AS marks CODE1 consumed
Client/attacker re-sends CODE1
AS rejects, issues no second set of tokens
~~~

### Atomic Redemption

Like RT rotation, ensure:

- Code has not expired.
- Code belongs to the exact `client_id` and `redirect_uri` per protocol.
- Client authentication / PKCE verifier matches the authorization transaction.
- Code is **redeemed at most once**.
- Code state transition and token issuance maintain proper consistency.

Hypothetical mechanism:

~~~sql
UPDATE authorization_codes
SET status = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP
WHERE code_lookup_digest = :digest
  AND status = 'ACTIVE'
  AND expires_at > CURRENT_TIMESTAMP
  AND client_id = :client_id;
~~~

If `affected_rows = 0`, issue no AT/RT. In real implementations, use locking/transactions to also validate PKCE, `redirect_uri`, issuer, and grant before committing; do not rely solely on an illustrative `UPDATE`.

### PKCE Does Not Replace One-Time Codes

PKCE requires the party exchanging the code to prove possession of the **`code_verifier`** matching the authorization request's challenge. PKCE defends against code interception/substitution under the threat model, yet **the AS must still prevent redeeming the code twice**.

Conversely, a one-time code does not replace PKCE: an attacker capturing an unused code can attempt to redeem it before the client unless bound by appropriate proof.

### Code Reuse vs. RT Reuse

| Aspect | Authorization Code | Rotating Refresh Token |
| --- | --- | --- |
| Lifetime | Very short. | Typically longer. |
| Purpose | Single token exchange after authorization. | Obtain fresh tokens within an active grant. |
| Replay response | Reject re-redemption; handle grant per OAuth security policy. | Reject `CONSUMED` RT; usually revoke active family on suspected chain exposure. |
| Binding | Client, `redirect_uri`, PKCE, issuer/transaction. | Client, family, scopes, sender proof when used. |
| RT lineage | No RT successor history yet. | Parent/child/family state. |

Do not blindly apply the same "family revoke" algorithm to an authorization code when no RT family has been minted or semantics differ.

## 21. OIDC `nonce`, `state`, and `jti`: Identifiers That Must Not Be Mixed

### OIDC `nonce`

**`nonce`** in OpenID Connect links an ID token to an authentication request to mitigate replay/substitution of authentication responses. The RP compares the received `nonce` with the stored transaction per the OIDC profile.

If an RP supports multiple tabs, bind `nonce` to each authorization transaction rather than using one global `nonce` that can be overwritten.

### OAuth `state`

**`state`** correlates an authorization response with the client-initiated request, helping stop CSRF and response injection when implemented properly. `state` is not a DPoP `jti` or an RT family ID.

### JWT `jti`

**`jti`** is a JWT ID claim useful for distinguishing tokens and supporting denylists/telemetry, yet:

- **`jti` inside an access token does not turn the AT into single-use**.
- No state or registry exists automatically just because a JWT contains `jti`.
- An attacker holding a signing key can mint forged JWTs with different `jti`s; per-`jti` denylists cannot cure key compromise.
- **DPoP proof `jti`** carries explicit anti-replay semantics under RFC 9449, distinct from generic JWT IDs.

### Summary Table

| Value | Creator | Verification Scope |
| --- | --- | --- |
| **OIDC `nonce`** | RP/client in authentication request. | Authentication transaction and ID token. |
| **OAuth `state`** | Client before authorization request. | Authorization response correlation. |
| **Authorization code ID** | AS. | One-time code redemption. |
| **RT family ID** | AS. | Grant / refresh token lineage. |
| **RT opaque lookup digest** | AS from random token. | Credential lookup and rotation state. |
| **AT `jti`** | AS per JWT profile. | Token ID; usable for denylists, not one-time by default. |
| **DPoP `jti`** | Client when signing proof. | Uniqueness inside acceptance window per key/realm. |
| **HTTP `Idempotency-Key`** | Caller per API contract. | Identifies operation retries; not an auth proof by itself. |

## 22. Reuse Detection and Access-Token Semantics

An access token may be a JWT, an opaque token, or a JWE. Its format does not dictate whether it has one-time semantics.

### JWT Access Token

An RS can verify signatures offline and check issuer, audience, `exp`, scope, and grant/permissions. For ordinary Bearer ATs, multiple requests using the same token are valid.

A heuristic like:

~~~text
if same JWT jti seen twice within one hour:
    revoke user session
~~~

easily triggers false positives. If a specialized system truly requires **single-use ATs**, it needs an explicit profile/contract plus distributed state, retry semantics, and cache/DoS analysis. Never assume that is default OAuth behavior.

### Opaque Access Token

An RS can submit an opaque token to the **introspection endpoint** per RFC 7662 to obtain `active`/scope/audience per AS policy. Introspecting the same token multiple times is normal.

**Introspection `active=true` does not prove a token was never used before.** It reports status per context/protocol. Detecting single-use requires dedicated business data or policy.

### Encrypted JWE Token

JWE provides confidentiality and authenticated decryption, yet if used as Bearer, an attacker holding the raw JWE can still replay it to the intended RS within its validity period without reading the plaintext.

### High-Risk Transaction Binding

For operations such as money transfers or critical approvals, you may also require **transaction-specific nonces, user re-authentication, proof of possession, operation idempotency, and server-side authorization**.

That **differs** from turning all OAuth access tokens into single-use credentials. Bind freshness to **high-risk actions**, rather than applying a vague reuse ban to every `GET` API.

## 23. Java: Refresh Reuse Decision Model

The Java 17 snippet below illustrates a **decision layer**, not a full OAuth token endpoint. The repository must enforce transactions, row locking/compare-and-set, and family lifecycle as shown in the SQL section above.

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class RefreshReuseDecisionModel {

    enum TokenState {
        ACTIVE, CONSUMED, REVOKED, EXPIRED, UNKNOWN
    }

    enum FamilyState {
        ACTIVE, COMPROMISED, REVOKED, EXPIRED
    }

    record RefreshContext(
            UUID tokenId,
            UUID familyId,
            String clientId,
            TokenState tokenState,
            FamilyState familyState,
            Instant tokenExpiresAt,
            Instant familyExpiresAt) {

        RefreshContext {
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(tokenState);
            Objects.requireNonNull(familyState);
        }
    }

    enum Action {
        CONSUME_AND_ROTATE,
        REUSE_DETECTED_REVOKE_FAMILY,
        DENY_INVALID_GRANT
    }

    static Action decide(
            RefreshContext context,
            String authenticatedClientId,
            Instant now,
            boolean senderBindingVerified) {

        Objects.requireNonNull(context);
        Objects.requireNonNull(now);

        // Do not revoke family if caller fails to prove
        // matching client/binding per protocol and risk policy.
        if (!context.clientId().equals(authenticatedClientId)
                || !senderBindingVerified) {
            return Action.DENY_INVALID_GRANT;
        }

        if (context.familyState() != FamilyState.ACTIVE
                || context.familyExpiresAt() == null
                || !now.isBefore(context.familyExpiresAt())) {
            return Action.DENY_INVALID_GRANT;
        }

        if (context.tokenState() == TokenState.CONSUMED) {
            return Action.REUSE_DETECTED_REVOKE_FAMILY;
        }

        if (context.tokenState() != TokenState.ACTIVE
                || context.tokenExpiresAt() == null
                || !now.isBefore(context.tokenExpiresAt())) {
            return Action.DENY_INVALID_GRANT;
        }

        return Action.CONSUME_AND_ROTATE;
    }
}
~~~

**Important:** returning `CONSUME_AND_ROTATE` **does not yet guarantee** a single successful consumption. It must execute inside an **atomic transaction**. Two threads can both obtain `CONSUME_AND_ROTATE` from stale snapshots; database locks, CAS, and unique constraints decide the winner.

### What Must Live in the Real Service/Repository

- Lookup digest derived from a high-entropy raw RT, never self-asserted `tokenId`/`familyId`.
- Client authentication or public-client binding per protocol.
- DPoP/mTLS sender proof when the RT is key-bound.
- Row lock/CAS + family state + unique successor constraint.
- CSPRNG token generation, persisting digest/lineage in the same transaction.
- Audit/outbox events upon reuse or family compromise.
- Never returning the new successor/AT if transaction commit fails.
- TTL/retention/absolute expiry and security monitoring.
- Returning `invalid_grant` to the client without exposing internal status or family IDs.
- Testing concurrent cases and timeout/response-loss behavior.

### Warning About Invalid Client Context

**Never let an attacker submit an arbitrary RT with a victim's `client_id` and invalidate any family they guess.** Always look up the actual credential from its token digest and verify grant/client binding before affecting a family. For **public clients**, `client_id` is not a secret; if an attacker holds a real RT, they can still trigger the reuse signal. Sender-constraining, rate limiting, and review policies reduce risk without completely eliminating revocation DoS.

## 24. Java/Spring: Replay Cache for DPoP `jti`

Example using Spring Data Redis, assuming another component has **fully verified the proof** and produced a record constructible only from trusted evidence:

~~~java
import java.time.Duration;
import java.util.Objects;

import org.springframework.data.redis.core.StringRedisTemplate;

public final class DpopJtiReplayGuard {

    public record VerifiedProof(
            String realm,
            String verifiedJwkThumbprint,
            String jti) {

        public VerifiedProof {
            Objects.requireNonNull(realm);
            Objects.requireNonNull(verifiedJwkThumbprint);
            Objects.requireNonNull(jti);
        }
    }

    private final StringRedisTemplate redis;
    private final Duration dedupRetention = Duration.ofMinutes(11);

    public DpopJtiReplayGuard(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public void requireUnused(VerifiedProof proof) {
        // In production, build an opaque key using HMAC over
        // length-prefixed realm | thumbprint | jti,
        // with a secret dedicated to cache-key derivation.
        // Helper must prevent ambiguity and bound input sizes.
        String replayKey = ReplayKeyDerivation.deriveOpaqueKey(
                proof.realm(),
                proof.verifiedJwkThumbprint(),
                proof.jti()
        );

        // Equivalent to Redis SET key "seen" NX PX ttl.
        Boolean firstUse = redis.opsForValue().setIfAbsent(
                replayKey,
                "seen",
                dedupRetention
        );

        if (firstUse == null) {
            throw new SecurityException("Replay store unavailable");
        }
        if (!firstUse) {
            throw new SecurityException("DPoP proof replay");
        }
    }
}
~~~

**`ReplayKeyDerivation` is a hypothetical helper** omitted from this snippet; implement it with HMAC or unambiguous encoding and test it thoroughly. Thus, the example is an **integration skeleton**, not a standalone compiling class.

### Why Is the 11-Minute Duration Only an Example?

It illustrates a policy with roughly a 5-minute acceptance window plus skew and margin, **not a mandatory DPoP parameter**. Compute TTL so an accepted proof can never be re-accepted **as long as it still passes freshness/nonce tests**.

A proof with a wrong `iat` or outside the window must be rejected **before writing to the cache**; the cache does not replace `iat` checks.

### What Must Be Checked Before Calling the Guard?

~~~text
parse DPoP proof under size/alg/typ policy
verify proof signature with public JWK
validate public JWK is admissible
compute verified key thumbprint
validate htm/htu against current request
validate iat freshness and nonce if required
validate ath against presented AT at resource endpoint
validate AT issuer/audience/expiry/type and cnf.jkt binding
then call requireUnused(verifiedProof)
then enforce scopes/resource permission and process request
~~~

The receiver can optimize ordering to cut CPU before filling the cache, yet **must never accept a proof without a uniqueness check** when required by policy.

### When the Replay Store Errors

Never turn a cache timeout into:

~~~text
if redisTimeout:
    assumeProofIsFresh = true
~~~

For sender-bound high-security endpoints, **fail closed or apply a security-approved fallback**; return a transient error so the client retries with a **fresh proof**, never disabling anti-replay silently.

## 25. Client-Side Single-Flight to Avoid Double Refresh

A client application might fire ten concurrent HTTP requests right as the AT expires. If all ten threads submit `RT1` to refresh, the AS sees **repeated reuse**.

The solution is **at most one in-flight refresh operation per client session at a time**.

Java pseudocode:

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.function.Supplier;

public final class SingleFlightRefresh {

    private CompletableFuture<TokenPair> inFlight;

    public record TokenPair(
            String accessToken,
            String refreshToken) {}

    public synchronized CompletableFuture<TokenPair> refresh(
            Supplier<CompletableFuture<TokenPair>> startNetworkRefresh) {

        Objects.requireNonNull(startNetworkRefresh);

        if (inFlight != null && !inFlight.isDone()) {
            return inFlight;
        }

        // Illustrative interface: real code must handle supplier
        // throwing synchronously, network failures, and safe storage.
        CompletableFuture<TokenPair> started =
                startNetworkRefresh.get();

        inFlight = started;
        return started;
    }
}
~~~

### Important Limitations

- This provides **single-flight within a single JVM object**; it is not shared across two browser tabs, two app processes, two mobile devices, or multiple BFF instances.
- Thread/concurrency correctness must be tested in the real client; the method merely illustrates coalescing overlapping refresh attempts.
- After a successful refresh, **the new RT must be durably/safely stored before the next refresh**.
- After `invalid_grant`/reuse-trigger, never retry endlessly.
- If the same user has multiple device sessions, give each session its **own grant/family** instead of sharing raw RTs.
- In browsers, storage/IPC/lock APIs must fit the security threat model; never put RTs in XSS-readable storage solely for synchronization.

### Why Not Rely on a Single Global Server Lock Instead?

The server **must still verify atomic family state** even when the client uses single-flight. Clients can have bugs, be compromised, run multiple replicas, or intentionally fire concurrent requests.

**Single-flight cuts false positives; transactional consume-once protects the protocol invariant.**

## 26. Multiple AS Replicas and Multiple Geographic Regions

Production deployments may look like:

~~~text
AS replica A ----\
AS replica B -----+--> Refresh token family store
AS replica C ----/

RS region X ------\
RS region Y -------+--> DPoP replay state
RS region Z ------/
~~~

### RT Families Require a Strongly Consistent State Source

If AS regions X and Y both accept `RT1` against **two eventually consistent database replicas**, both can see `RT1` as `ACTIVE` and issue `RT2` and `RT3`.

Guaranteeing consume-once requires a design with proven consistency:

- **Strongly consistent / serializable transactions** or row locks on an authoritative primary.
- **Compare-and-swap / conditional writes** with genuine atomic guarantees on the partition owner.
- **Single-writer ownership** per family with routing/fencing on failover.
- **Consensus-backed state** when multi-region writes are needed.

**Never turn on replication and assume one-time semantics automatically follow.** A region isolated by a network partition needs a fail-closed or routing policy rather than issuing successors without authoritative verification.

### DPoP Replay Caches Need Atomicity per Realm

If the same DPoP proof can reach an RS in region X and then get load-balanced to region Y, a local replay cache in X **is not enough**.

You need:

- Shared atomic state or partitioning with reliable routing so one authority governs the same key/realm.
- Replay record TTLs covering the proof acceptance window.
- Health/fail-closed policy when the replay cache is unreachable.
- Clear replication/failover behavior: promoting a replica missing recent cache writes can reopen a replay window.
- Never rely on session stickiness as a security boundary if attackers can target another region or hostname.

### Reapplying Stale State After Recovery

An old snapshot may show `RT1` as `ACTIVE` even though the primary marked it `CONSUMED`. Restoring a snapshot without replaying transaction logs/tombstones lets old tokens be exchanged again.

**Disaster recovery must also preserve one-time semantics** or fail closed and force re-authentication for families whose safety cannot be verified.

## 27. Transaction Ordering, Crashes, and Outbox

A refresh flow can fail at several points:

| Failure Point | Possible Consequence | Mitigation |
| --- | --- | --- |
| Before consuming `RT1` | `RT1` remains `ACTIVE`. | Allow legitimate retry per protocol. |
| After consume, before successor insert | Inconsistent state if non-transactional. | Single transaction rolls back everything. |
| After successor insert, before commit | `RT2` not yet durable. | Never send `RT2` to client before commit. |
| Committed, response lost | Client still holds `RT1`; retry may look like reuse. | Client single-flight, recovery/reauth policy; never add arbitrary grace periods. |
| Committed, audit event publish fails | Reuse signal/telemetry lost if published directly. | Transactional outbox or durable event mechanism. |
| Reuse detected, family revocation fails to commit | Attacker can keep using `RT2`. | Family revocation must commit atomically with incident state per policy. |
| Family revocation committed, RS cache still accepts old AT | AT not immediately blocked at RS. | TTL/denylist/introspection per revocation SLA. |

### Transactional Outbox

When reuse is detected, record family state and the event **inside the same database transaction**:

~~~text
BEGIN
  update family: COMPROMISED
  revoke active descendant
  insert outbox event REFRESH_TOKEN_REUSE_DETECTED
COMMIT

separate publisher:
  read committed outbox events
  publish to monitoring/session revocation consumers
  mark delivered idempotently
~~~

Events delivered multiple times must be processed idempotently by consumers. Use **`family_id + generation + event_id`** so an older event never overwrites a newer revocation state.

### Never Tie Access Decisions to a Broker ACK

A message broker acknowledging receipt does not mean Resource Servers have actually blocked the AT; measure **applied state**, especially when blocking old ATs after RT family compromise.

## 28. Reuse Detection After a Refresh Token Is Revoked

An important question: **after a family is revoked, does the AS still need to look up old tokens?**

If the system deletes all RT rows immediately, subsequent requests sending `RT1`/`RT2` turn into `UNKNOWN`. That impairs your ability to:

- Detect ongoing malicious replay.
- Identify which family/incident is under attack.
- Measure how frequently attackers retry old RTs.
- Prevent certain token resurrection bugs via stale state/backups.

### Purposeful Tombstones

You can retain:

~~~text
lookupDigest
family_id
finalStatus = CONSUMED / REVOKED
consumedAt / revokedAt
retentionUntil
incidentId
~~~

Tombstones should obey **least-privilege access** and be purged after the retention window. Raw RTs never need to be kept.

### Never Retain Data Forever

Reuse audits can link subject, `client_id`, IP, device, and user behavior. Apply data minimization, strict ACLs, and bounded retention. Never turn the token-family registry into an indefinite personal tracking store.

### Reuse Does Not Automatically Mean Account Takeover

A used RT reappearing can come from retries, app bugs, or attacks. The system may still need to revoke the family for safety, yet notifications and incident classifications should report **credential replay observed** rather than claiming confirmed user compromise.

## 29. Post-Detection Response: Proportionate Scope

A security playbook should distinguish:

1. **Reject the reused credential.**
2. **Block active descendants/family** per strict rotation policy.
3. **Block unexpired ATs** if AS/RS state/denylist/introspection is available and required.
4. **Invalidate grant/session or require re-authentication** based on risk.
5. **Assess broader compromise risk:** client secrets, other RT families, DPoP keys, devices.
6. **Appropriate user notification and UX recovery:** prompt user to re-login; other device sessions need not be disrupted unnecessarily.
7. **Audit, rate limit, and anomaly detection** without leaking raw tokens.

### Internal Response Example

~~~json
{
  "event": "REFRESH_TOKEN_REUSE_DETECTED",
  "family_id": "example-family-uuid",
  "grant_id": "example-grant-id",
  "client_id": "dashboard-web",
  "action": "FAMILY_REVOKED",
  "correlation_id": "example-request-123",
  "reason": "CONSUMED_TOKEN_PRESENTED_AGAIN"
}
~~~

This is a **fictional internal event schema**, not an OAuth error response. It must not contain raw RTs, full ATs, cookies, or private signing material.

### Never Create DoS Through Unchecked Auto-Revocation

If an API accepts a nonexistent RT string and lets the caller supply a `family_id` to revoke that family, an attacker can log out arbitrary users.

Even though real old RTs are hard to guess, an attacker holding `RT1` can deliberately replay it to force family revocation. Protect RTs on clients, rate-limit, validate context, and provide smooth user recovery.

## 30. Authorization Layers Still Needed After Replay Detection

Even when DPoP/RT/authorization-code reuse detection works properly, the system still requires:

- **AS** restricting clients, grants, scopes, audiences, refresh token lifetimes, and client authentication.
- **RS** verifying JWT signatures or introspection, issuer, audience, token type, and `exp`/`nbf`.
- **RS** enforcing exact scopes and permissions on tenant/resource/action.
- **TLS**, client storage protection, and log redaction.
- **Token revocation** when Bearer ATs must be stopped before `exp`.
- **Sender-constraining** per threat model.
- **Business idempotency** for side-effecting operations and transaction binding when needed.

**A request with an un-replayed DPoP proof does not automatically gain permission to approve an order.** It proves only protocol freshness/possession; caller permissions still depend on the grant and policy.

### Orders Example

~~~text
DPoP proof P-new: valid signature, fresh jti
Access token AT: signature valid, aud=orders-api
Scope: orders:read
Request: POST /orders/123/approve

Outcome: DENY
Reason: missing orders:approve / business permission
~~~

Reuse detection and authorization are **two complementary checking systems**.

## 31. Observability: Measuring Reuse Without Logging Raw Tokens

Effective reuse detection tracks **rates, scope, and response times**. Internal events to track include:

~~~text
RT_ROTATION_SUCCEEDED
RT_CONSUMED_PRESENTED_AGAIN
RT_FAMILY_COMPROMISED
RT_FAMILY_REVOKED
RT_CLIENT_BINDING_MISMATCH
RT_SENDER_PROOF_INVALID
RT_UNKNOWN_OR_EXPIRED
RT_REFRESH_CONCURRENT_RACE
RT_REFRESH_RESPONSE_LOSS_SUSPECTED
DPOP_PROOF_VERIFIED
DPOP_JTI_REPLAY_REJECTED
DPOP_ATH_MISMATCH
DPOP_HTM_HTU_MISMATCH
DPOP_IAT_OUTSIDE_WINDOW
DPOP_NONCE_REQUIRED_OR_INVALID
DPOP_REPLAY_STORE_UNAVAILABLE
AUTHORIZATION_CODE_REDEEMED
AUTHORIZATION_CODE_REPLAY_REJECTED
TOKEN_REVOCATION_PROPAGATION_LAG
~~~

These are illustrative event names, **not standard OAuth error codes**.

### Metrics to Track

| Metric | Investigative Question |
| --- | --- |
| **`rt_rotation_success_rate`** | Are client refreshes succeeding normally? |
| **`rt_reuse_rate`** | How many `CONSUMED` RTs are being re-presented? |
| **`family_compromise_rate`** | How many grants are forcing re-authentication? |
| **`retry_after_response_loss`** | Are there signs of clients retrying after lost responses? |
| **`concurrent_refresh_conflict`** | Is client single-flight or row locking having issues? |
| **`invalid_grant_by_client_version`** | Is a new client build causing false positives? |
| **`dpop_replay_reject_rate`** | Are proof `jti`s being reused frequently? |
| **`dpop_iat_skew_distribution`** | Are clocks/nonce policies causing false rejections? |
| **`replay_cache_insert_latency`** | Is the shared store adding API latency? |
| **`replay_cache_unavailable_rate`** | Are store outages causing widespread fail-closed errors? |
| **`multi_region_state_lag`** | Is family/replay state lagging in synchronization? |
| **`token_revocation_enforcement_lag`** | After family revocation, how long do RSs keep accepting ATs? |

### Safe Sample Log

~~~json
{
  "event": "REFRESH_TOKEN_REUSE_DETECTED",
  "timestamp": "2026-11-23T03:00:00Z",
  "correlation_id": "req-example-314",
  "issuer": "https://identity.example.test",
  "client_id": "dashboard-web",
  "family_reference": "NON_BEARER_INTERNAL_FAMILY_ID",
  "previous_token_state": "CONSUMED",
  "family_action": "REVOKED",
  "client_version": "example-client-build"
}
~~~

**Never log raw RTs/ATs, DPoP private keys, unredacted `Authorization` headers, AT-bearing JWEs, or complete proof JWTs** unless explicitly approved for a specialized security workflow with strict controls.

### Caution with Fingerprints in Logs

If you need to correlate events for one token, you can use:

~~~text
auditFingerprint = HMAC_SHA256(auditSecret, tokenBytes)
~~~

A fingerprint can still correlate user/client activity and needs a privacy/retention policy. Never share one HMAC secret across auditing, JWT signing, and DPoP cache derivation. Never print raw tokens while computing the fingerprint.

### Monitoring False Positives

A sudden surge in `invalid_grant` and RT reuse right after a deploy typically points to a retry bug, multi-tab/session storage issue, KMS latency, or network outages. Never declare a wave of account takeovers without investigating.

Balance **security containment** with **resilience**: forcing mass re-authentication carries operational impact that must be measured and communicated clearly.

## 32. Real-World Scenarios

### Case A — Attacker Uses `RT1` After Client Received `RT2`

**Context:** Dashboard successfully rotates `RT1→RT2`. Afterward, an attacker holding a copy of `RT1` sends a refresh request.

**Correct behavior:** AS finds `RT1` in `CONSUMED` state, returns `invalid_grant`, logs the reuse signal, and revokes the family / active `RT2` per strict rotation policy. If needed, revoke related ATs per architecture and require re-authentication.

**Core point:** do not merely reject `RT1`; `RT2` could belong to an attacker whenever we cannot know who won the previous exchange.

### Case B — Attacker Refreshes Before Legitimate Client

**Context:** Attacker copies `RT1` while still `ACTIVE` and exchanges it first, receiving `RT2`. The legitimate client sends `RT1` afterward.

**Correct behavior:** the first request looks valid if the RT is merely Bearer; the second request triggers the reuse signal. The AS revokes the `RT2` family and stops the attacker from refreshing further.

**Limitation:** until the client presents `RT1` the second time, the AS may not notice the theft. **Sender-constrained RTs** mitigate the risk when the attacker lacks the binding key.

### Case C — Lost Response Causes a False Positive

**Context:** AS commits `RT1→RT2`, yet the response is lost. The client retries `RT1`, triggering family revocation.

**Correct behavior:** AS preserves its strict invariant and never mints a second successor. The client transitions to recovery/re-authentication. The team evaluates single-flight, HTTP retries, new RT persistence, and—if needed—a security-reviewed idempotent recovery protocol.

**Core point:** never arbitrarily allow "old RTs work for 60 seconds" without evaluating whether an attacker holds the old RT.

### Case D — Two Browser Tabs Refresh Together

**Context:** Two tabs read `RT1` from storage. Tab A and Tab B both fire refresh requests.

**Correct behavior:** AS enforces atomic consume-once and never mints two RT successors. On the client, use coordination/single-flight and storage updates avoiding stale RTs. If strict policy marks B as reuse and revokes the family, that UX/security trade-off must be understood upfront.

### Case E — Multi-Region ASs Both See `RT1` as `ACTIVE`

**Context:** Regions A and B share an eventually consistent database; both receive `RT1` nearly simultaneously.

**Risk:** each side mints a successor; an attacker may hold a branch unknown to the client.

**Fix:** authoritative CAS/transaction or single-writer routing with fencing; fail closed on lost consistency. Ordinary Redis/DB replication does not guarantee single use by default.

### Case F — Same DPoP Proof Sent to Two RS Replicas

**Context:** Attacker captures valid DPoP proof `P1` and sends it concurrently to replicas A and B, each holding only a local in-memory `Set`.

**Risk:** both think `P1` is fresh and process the request.

**Fix:** shared atomic replay state per realm or routing with security guarantees, with a single **`SET NX`** winner. No failover or snapshot restore may resurrect a stale proof inside the acceptance window.

### Case G — Validly Signed DPoP Proof with Wrong URL

**Context:** Proof `P1` was signed for `GET /api/orders`, and the attacker attaches it to `POST /api/orders/123/approve`.

**Correct behavior:** RS rejects due to `htm`/`htu` mismatch without needing to claim reuse. Even with a fresh proof, an AT with `orders:read` still lacks approval permission.

### Case H — Client Reuses DPoP `jti` Due to SDK Bug

**Context:** An SDK generates `jti` once at startup and reuses it across 100 requests with different proof signatures.

**Correct behavior:** RS detects `jti` reuse per public key/realm/acceptance window and rejects subsequent proofs. The SDK must generate a **unique `jti` for every proof**, never one `jti` per session.

### Case I — Redis Replay Cache Fails

**Context:** Redis is unreachable; RS verified the proof signature yet cannot write the replay marker.

**Correct behavior:** RS must not skip uniqueness. Per security policy, fail closed or use a trusted fallback with atomic guarantees. Return a transient error; the client mints a fresh proof on retry.

**Never allow every proof through** just because the cache has an outage when the endpoint requires DPoP anti-replay.

### Case J — Authorization Code Exchanged Twice

**Context:** Client validly redeemed `CODE1` using PKCE. Attacker replays `CODE1`, even holding `code_verifier`.

**Correct behavior:** AS sees code `CONSUMED` and rejects. A valid PKCE verifier never grants permission to re-redeem a code.

### Case K — Bearer Access Token Makes Repeated GETs

**Context:** Dashboard reuses the same AT to load the Orders list and details 5 times.

**Correct behavior:** RS can accept all 5 calls if the AT and permissions are valid. **Never treat repeated AT `jti` as compromise** under normal Bearer semantics.

### Case L — Unfamiliar IP Appears After Roaming

**Context:** Mobile user switches from Wi-Fi to cellular and refreshes from a different IP.

**Correct behavior:** IP change may be a risk signal, not proof of reuse. The RT must still pass client binding, family state, and proof checks if applicable.

### Case M — Session Logged Out, Old RT Still Sent

**Context:** User logs out, AS revokes the RT family. A background process tries refreshing with the old RT.

**Correct behavior:** `invalid_grant`, no successor issued. Security telemetry distinguishes **`REVOKED_BY_LOGOUT`** from **`CONSUMED_TOKEN_REUSE`** to avoid false compromise alerts.

### Case N — RT Row Deleted Immediately on Consume

**Context:** AS retains only active RTs and deletes `RT1` when issuing `RT2`. Attacker presents `RT1` a second time.

**Risk:** AS sees only `UNKNOWN` and does not know to revoke the `RT2` family.

**Fix:** keep used-token tombstones/lineage for an appropriate security-policy duration to detect reuse.

### Case O — Compromise of Both RT and DPoP Private Key

**Context:** Attacker compromises client runtime and steals RT along with sender private key.

**Risk:** Sender-constraining cannot stop an attacker holding both token and key. Rotation/replay detection, runtime protection, rate limits, monitoring, and grant revocation remain essential.

**Core point:** possession proof does not prove a clean device or user presence.

### Case P — Reuse Event While RS Still Accepts Old AT

**Context:** AS revokes RT family upon `RT1` reuse, yet Orders RS verifies JWT ATs offline and the AT has not expired.

**Risk:** attacker can keep using the AT until expiry unless the RS checks revocation state.

**Fix:** define revocation SLA, use short AT TTLs, denylists/introspection/token versions, and sender binding as needed. **Revoking an RT family does not automatically invalidate signed JWT access tokens at every RS.**

### Case Q — Global Dedup Keyed by Bare `jti`

**Context:** Two DPoP clients happen to share a `jti` (by random collision or deliberate choice); the server uses a global Redis key containing only `jti`.

**Risk:** client A can cause client B's proof to be rejected.

**Fix:** replay keys include **verified key thumbprint and realm**, using canonical/length-prefixed encoding and atomic dedup. Never treat `jti` as a globally unique authenticated ID.

### Case R — Business Idempotency Confused with DPoP Proof Reuse

**Context:** Client resends `POST /orders` with a valid idempotency key while generating a new DPoP proof with a fresh `jti`.

**Correct behavior:** RS verifies the fresh DPoP proof, and the business layer returns the same order result per idempotency contract without creating a new order.

If the client resends the **exact old proof** with the same idempotency key, the RS must reject the proof replay per policy first, never letting idempotency bypass authentication.

### Case S — Old Token's DPoP Proof Paired with New AT

**Context:** Client refreshes its AT yet reuses a DPoP proof from a previous request carrying the old AT's **`ath`**.

**Correct behavior:** RS rejects due to `ath` mismatch and/or `jti` replay. The client must mint a fresh proof matching the current AT.

### Case T — ID Token `nonce` from Another Tab

**Context:** Two OIDC authentication flows run concurrently; the RP stores a single global `nonce`, overwriting the first transaction.

**Risk:** RP may wrongly reject a legitimate login or fail to catch token response substitution.

**Fix:** bind `state`, `nonce`, issuer, client, and transaction context per flow; never mix OIDC `nonce` with DPoP `jti` or RT family state.

## 33. Negative Tests for Reuse Detection

Tests must use **synthetic opaque tokens/proofs, test signing keys, and authorized test grants**—never copied production credentials. When testing replayed requests, assert **HTTP outcomes, database state, event logs, outbox records, and successor state**, not status codes alone.

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **RT first use** | `RT1` `ACTIVE`, valid client/binding. | One transaction consumes `RT1`, issues `RT2` `ACTIVE` and new AT. |
| **RT second use** | `CONSUMED` `RT1` re-presented. | `invalid_grant`, reuse event / family action per policy. |
| **RT family active descendant** | After `RT1` reuse, client tries `RT2`. | `RT2` rejected if family became `COMPROMISED`/`REVOKED`. |
| **RT unknown** | Nonexistent RT string. | `invalid_grant`, leaks no family info. |
| **RT expired** | Unused RT past expiry. | `invalid_grant`; not misclassified as credential reuse. |
| **RT already revoked** | User logs out, then retries. | `invalid_grant`, no new tokens issued. |
| **RT family expired** | Individual RT still has time left, yet absolute family expiry passed. | Reject. |
| **RT wrong client** | Client B presents RT issued to A. | Reject; no successor issued. |
| **RT wrong DPoP key** | Sender-constrained RT with mismatched proof key. | Reject binding; audit per risk. |
| **RT wrong mTLS cert** | Client certificate mismatches bound RT. | Reject. |
| **RT lineage** | `RT1→RT2→RT3`. | Each parent has at most one successor. |
| **Concurrent `RT1` from two threads** | Two parallel calls with `RT1`. | Only one consumes/commits successfully. |
| **Concurrent `RT1` across AS replicas** | A and B both read `RT1`. | Global authority guarantees only one winner. |
| **Multi-region eventual writes** | Two regions lack CAS/consensus. | Test catches one-time violation; block deployment. |
| **Transaction rollback** | Error after consume, before successor insert. | Neither loses `RT1` nor leaves partial `RT2`. |
| **Commit then lost response** | Client misses `RT2`, retries `RT1`. | Strict policy mints no second successor; UX recovery defined. |
| **Client single-flight** | Ten requests need refresh at once. | Client runtime sends only one network refresh. |
| **Multi-tab race** | Two tabs share `RT1`. | Server atomic; client coordination cuts false positives. |
| **HTTP auto-retry POST** | Network library auto-retries refresh. | Detected/controlled; never silently relaxes semantics. |
| **Unbound grace window** | `RT1` works repeatedly for 30 seconds. | Security review rejects if attackers can exploit it too. |
| **Copied idempotency key** | Attacker copies full RT request and retry key. | Never accept idempotency key alone as holder proof. |
| **RT stale replica snapshot** | Replica reads `RT1` `ACTIVE` post-consume. | Must never create a new RT successor. |
| **RT restore from backup** | Restore prior to `RT1` consumption. | Recovery never revives `RT1`; fail closed / re-auth. |
| **RT unique digest** | Two tokens produce colliding lookup digest. | Unique constraint prevents ambiguity. |
| **RT unique parent successor** | Attempt inserting `RT2` and `RT3` with parent `RT1`. | Unique constraint rejects second branch. |
| **One active RT per family** | Attempt two `ACTIVE` descendants in one family. | Unique constraint or transactional policy blocks. |
| **Raw RT in DB/logs** | Audit or SQL logs print raw RT. | Detect, redact, and remediate leakage. |
| **Missing RT tombstone** | Delete `RT1` upon consume, then resend `RT1`. | Test catches lost reuse/family lookup. |
| **Unknown RT family injection** | Caller sends victim's `family_id` without real token. | Never revoke family on unauthenticated input. |
| **RT rate-limit abuse** | Flood of `invalid_grant` with bogus RTs. | Rate-limit/monitor; prevent enumeration. |
| **RT family revoke transaction fails** | Reuse event logged while active descendant stays unrevoked. | Do not report family contained; roll back / retry safely. |
| **Outbox duplication** | Same event published twice. | Consumer is idempotent; never undoes state. |
| **Out-of-order family event** | Old generation arrives after revoked generation. | Never flips family back to `ACTIVE`. |
| **AT valid after RT revoke** | RS validates JWT offline. | Test records SLA; add denylist/introspection if early block required. |
| **Normal repeated AT use** | Bearer AT calls GET twice. | Do not block solely for seen `jti`. |
| **AT wrong audience** | Orders AT sent to Payments. | Recipient validation rejects. |
| **AT expired** | AT past `exp`. | Reject even if token was never used. |
| **AT insufficient scope** | `orders:read` calls approve. | Authorization rejects. |
| **AT cross-tenant** | Valid AT reads another tenant's order. | Business permission rejects. |
| **DPoP first proof** | Valid proof, fresh `jti`. | Atomic cache insert succeeds. |
| **DPoP identical replay** | Exact proof sent a second time. | Reject `jti` reuse. |
| **DPoP simultaneous duplicate** | Two replicas process same `jti`. | Only one atomic insert succeeds. |
| **DPoP same `jti`, different keys** | Two clients collide on `jti` with distinct keys. | No false collision across cache scopes. |
| **DPoP same key/`jti`, different URI** | Attempt bypass via another URL. | Enforce uniqueness across realm; `htu` also verified. |
| **DPoP wrong `htm`** | GET proof sent on POST. | Reject. |
| **DPoP wrong `htu`** | Proof for `/orders` sent to `/payments`. | Reject. |
| **DPoP incorrect `ath`** | Proof bound to `AT1` sent with `AT2`. | Reject. |
| **DPoP expired `iat`** | Proof too old. | Reject freshness without needing cache lookup. |
| **DPoP future `iat`** | Proof exceeds allowed skew. | Reject. |
| **DPoP missing nonce** | Server policy mandates nonce. | Reject/challenge per RFC profile. |
| **DPoP reused nonce + `jti`** | Proof has still-valid nonce yet repeats `jti`. | Reject reuse. |
| **DPoP bad signature** | Valid header/`jti` with invalid signature. | Reject without poisoning cache. |
| **DPoP untrusted private JWK** | Header embeds private fields. | Reject proof per profile. |
| **DPoP `alg=none`/`HS256`** | Proof omits valid asymmetric alg. | Reject. |
| **DPoP public key mismatch** | Proof key thumbprint mismatches `cnf.jkt`. | Reject token binding. |
| **DPoP cache unavailable** | Redis/DB timeout. | Fail closed or approved fallback; never fail open. |
| **DPoP cache TTL too short** | Marker expires while proof remains fresh. | Test catches re-acceptance; fix retention. |
| **DPoP cache poisoning** | Attacker sends forged proof with guessed `jti`. | Never write marker before signature/binding passes. |
| **DPoP replica failover** | Cache failover loses recent entries. | Never allow replay inside acceptance window. |
| **DPoP proxy path mismatch** | RS sees internal URI differing from public HTTP target. | Fix normalization/proxy trust per RFC; never disable `htu`. |
| **mTLS AT repeated use** | Bound AT makes two API calls with right cert. | Both succeed; do not impose single use. |
| **mTLS wrong cert** | AT bound to cert A, request presents B. | Reject. |
| **Authorization code first use** | Redeem code with matching client/PKCE. | Issues tokens once. |
| **Authorization code second use** | Re-redeem `CONSUMED` code. | Reject; mint no new tokens. |
| **Authorization code concurrent redeem** | Two requests with same code/verifier. | Only one succeeds via atomic state. |
| **Authorization code wrong verifier** | PKCE mismatches challenge. | Reject. |
| **OIDC `nonce` mismatch** | ID token from another flow/tab. | RP rejects via transaction binding. |
| **OIDC `state` mismatch** | Authorization response mismatches stored request. | Client rejects. |
| **Business idempotent retry** | Repeated `POST /orders` key with fresh DPoP proof. | One business side effect; each request still fully authenticated. |
| **Business idempotency bypass** | Repeated key with replayed old proof. | DPoP layer rejects before business idempotency. |
| **Metrics contain raw RT** | Labels/logs expose bearer tokens. | Detect leakage; block deployment. |
| **High reuse from client update** | New client build spikes RT reuse. | Alert/debug concurrency bug; never assume compromise without evidence. |

### Minimum CI and Pre-Production Matrix

~~~text
1. RT1 first consume -> exactly one RT2 active.
2. RT1 repeated -> invalid_grant + family state per policy.
3. RT1 two concurrent requests -> only one commit.
4. RT family revoked -> descendant RT2 rejected.
5. DPoP proof P1 first -> accept if token/permission valid.
6. Same P1 repeated across replicas -> reject.
7. DPoP proof with wrong htm/htu/ath/jkt -> reject.
8. Bearer AT used twice for legitimate GET -> still valid.
9. Authorization code consumed twice -> only one token issuance.
10. Replay state store unavailable -> no bypass/fail-open.
~~~

## 34. Production Checklist for "Detect Reuse"

1. **Token types:** Clearly separated access tokens, refresh tokens, authorization codes, and DPoP proofs?
2. **Semantics:** Single-use policy applied only to credentials requiring single use?
3. **Bearer AT:** Repeated AT `jti` is not treated as automatic compromise?
4. **Refresh rotation:** Each RT permits at most one successful consumption?
5. **Family lineage:** Reliable parent/successor/family/grant tracking?
6. **States:** `ACTIVE`, `CONSUMED`, `REVOKED`, `EXPIRED`, and `UNKNOWN` distinctly handled?
7. **Atomicity:** DB transactions/CAS/unique constraints used—no `GET`-then-`SET` races?
8. **Concurrent requests:** Two AS replicas cannot both mint two successors?
9. **Multi-region:** Authoritative writes or fencing/consensus enforced where required?
10. **Family revocation:** Reusing a `CONSUMED` RT revokes active descendants per policy?
11. **Retention:** Used-token tombstones kept long enough to detect reuse without storing raw RTs?
12. **RT entropy:** RTs generated via CSPRNG, unpredictable?
13. **RT lookup:** Secure digests/HMACs stored with key separation and ACLs?
14. **Client binding:** Client authentication/`client_id` and grants properly verified?
15. **Sender binding:** For bound RTs/ATs, DPoP/mTLS proofs verified per profile?
16. **RT absolute expiry:** Rotation cannot extend grants infinitely beyond policy?
17. **Client single-flight:** Prevents concurrent refreshes inside the same session?
18. **Multi-tab/process:** Appropriate coordination or grant separation?
19. **Network retries:** No blind automatic retries on refresh POSTs without a contract?
20. **Lost responses:** Safe UX/recovery when `RT1` was consumed yet `RT2` response was lost?
21. **Grace policy:** If any exists, analyzed for attacker replay risk and sender binding?
22. **DPoP signature:** Only valid asymmetric signatures/`typ`/public JWKs accepted?
23. **DPoP `jkt`:** Proof key matched against AT confirmation/thumbprint?
24. **DPoP `htm`/`htu`:** Properly matched to method/target URI with reverse-proxy config?
25. **DPoP `ath`:** Binds proof to the AT presented at the RS?
26. **DPoP `iat`:** Bounded freshness/skew window enforced?
27. **DPoP nonce:** Challenge and validity verified when required by AS/RS?
28. **DPoP `jti`:** Every proof gets a fresh `jti`; server blocks reuse inside window?
29. **Replay cache:** Atomic `SET`-if-absent shared across the right realm/replicas?
30. **Replay key:** Keyed by verified thumbprint + `jti` + realm; never trust raw headers as identity?
31. **Cache TTL:** Markers persist at least until the proof can no longer be accepted?
32. **Cache failure:** Never fails open when the replay store is down?
33. **Cache poisoning:** Markers inserted only after signature and binding pass?
34. **Authorization code:** Redeemed at most once with proper PKCE/client/redirect bindings?
35. **OIDC `state`/`nonce`:** Bound to authentication transaction, never a global mutable nonce?
36. **Idempotency:** Business operation retries never bypass authentication or reuse policy?
37. **Authorization:** RS independently checks issuer/audience/type/`exp`/scope/tenant/permissions?
38. **Revocation:** AT/grant/RT family state meets propagation SLA where required?
39. **Audit:** Family events and proof-replay metrics recorded without logging raw credentials?
40. **Detection scope:** Never blindly revoke account-wide over one family unless policy mandates?
41. **False positives:** Monitor retries/network/client bugs without assuming every event is an attacker?
42. **Incident response:** Appropriate logout/re-auth/recovery for clients and users?
43. **Privacy:** Token fingerprints and device/IP signals governed by retention and access controls?
44. **Security tests:** Concurrent, stale replica, duplicate event, lost response, cache outage, and rollback tests in place?
45. **Operational readiness:** SLOs, dashboards, alerts, outboxes, and playbooks tested pre-production?

## 35. Applied Exercises

### Exercise 1 — Distinguishing Bearer AT Reuse from RT Reuse

A client sends the same access token `AT1` three times to fetch the Orders list and order details. Later, the client exchanges refresh token `RT1` for `RT2`. Another request resubmits `RT1`.

**Question:** Which case must be treated as suspicious reuse?

**Analysis:**

- Requests carrying `AT1` can be completely valid because ATs are normally **multi-use Bearer credentials**. The RS checks issuer, audience, `exp`, scope, and permissions on each call.
- `RT1` became `CONSUMED` upon rotation, so a new request with `RT1` triggers **refresh reuse** under strict rotation policy.
- The family may need revocation because the AS cannot prove whether `RT2` belongs to the attacker or the client if both held `RT1`.
- Seeing `RT1` reused does not automatically prove `AT1` was copied; evaluate risk and token revocation needs.

### Exercise 2 — Database Concurrency

Two token requests A and B submit `RT1` to two AS replicas. The system uses:

~~~text
read RT1.status
if ACTIVE:
    insert new RT
    update RT1.status = CONSUMED
~~~

**Question:** Why can this spawn two successors, and what must be fixed?

**Analysis:** A and B can both read `ACTIVE` before the other's transaction commits. You need an **atomic state transition**: lock the family/token or use conditional compare-and-set with database constraints, a single authoritative write path, and update state plus insert the successor inside one transaction. Only one request wins; the other must issue no second RT successor.

### Exercise 3 — Should a Grace Period Be Enabled?

A team proposes letting `RT1` continue refreshing for 45 seconds after `RT2` was issued to reduce errors on flaky networks.

**Question:** Is this decision safe?

**Analysis:** Not by default. An attacker holding `RT1` can use it during those 45 seconds, risking obtaining AT/RTs without triggering reuse detection. For recovery, evaluate sender-constrained RTs, client single-flight, and an idempotent recovery protocol bound to the authenticated holder/key/operation rather than opening a bare timestamp grace window.

### Exercise 4 — DPoP Proof Replay Across Two Regions

RS regions A and B run two separate Redis caches. An attacker sends the same DPoP proof `jti=J1` to both regions within its valid `iat` window. Neither cache has seen `J1`.

**Question:** Does this violate anti-replay goals?

**Analysis:** Yes, if the same proof is accepted in both places within one replay realm. You need a shared atomic deduplication authority or routing/fencing with real guarantees; when the store is unavailable, fail closed or apply a reviewed fallback. A valid DPoP signature **does not** prove the proof has never been used.

### Exercise 5 — Fresh DPoP Proof for a Business Retry

A client sends `POST /orders` with idempotency key `K` and DPoP proof `P1`. The network drops the response. The client resends the same idempotency key `K` with a new DPoP proof `P2` carrying a fresh `jti`.

**Question:** Should the API create a second order?

**Analysis:** No, provided the idempotency contract binds operation `K` to the same authenticated principal and request semantics. The RS still must validate **`P2`**, AT, and permissions; the business layer returns the matching result without creating a new side effect. If the client reused `P1` itself, DPoP replay checking must reject it per policy.

### Exercise 6 — Token Family Flagged Compromised While AT Remains Valid

The AS revokes an RT family upon seeing `RT1` reuse. Orders API continues accepting a JWT AT issued before the incident because the RS verifies signatures offline and `exp` has not passed.

**Question:** Is this a flaw in JWT signatures?

**Analysis:** No. JWT signatures and expiry only prove claims integrity and that the token is within its lifetime. If policy demands blocking ATs prior to `exp`, the RS needs a **revocation/denylist/introspection/version mechanism** with a propagation SLA, or shorter AT TTLs and sender binding. Never assume revoking an RT automatically stops offline JWTs.

### Exercise 7 — OIDC `nonce` Overwritten Across Tabs

Dashboard starts two simultaneous login flows. The app uses a global variable `lastNonce`, overwriting the first transaction's nonce with the second's.

**Question:** What is the right design?

**Analysis:** Store **state-keyed authentication transactions**, each with its own `nonce` and issuer/client bindings. On receiving the authorization response, verify `state` and compare the ID token's `nonce` against the matching transaction. Never substitute DPoP nonces or RT families here.

### Exercise 8 — Anonymous Refresh Token Triggers Logout

An API lets callers send:

~~~json
{
  "presented_refresh_token": "UNKNOWN_TOKEN",
  "family_id": "VICTIM_FAMILY_ID"
}
~~~

and revokes `family_id` from the request body when the token lookup fails.

**Question:** Is this proper reuse detection?

**Analysis:** No. Callers must never self-declare a victim's family as authority. The AS must authenticate/look up the RT digest to identify the family tied to a real credential, check client/binding, and act solely on trusted state. An unknown token string must never trigger broad family revocation.

### Self-Check Decision Tree

~~~mermaid
flowchart TD
    A["Receive repeated token / proof / request"] --> B{"What credential type is it?"}
    B -->|Bearer AT| C["Check issuer, aud, exp, scope, sender proof if used"]
    C --> D["Do not treat repeated AT alone as compromise"]
    B -->|Rotating RT| E{"RT state after atomic lookup?"}
    E -->|ACTIVE| F["Consume once and issue successor in transaction"]
    E -->|CONSUMED| G["Reuse signal + family response per policy"]
    E -->|Other| H["invalid_grant + appropriate audit"]
    B -->|DPoP proof| I{"Signature/binding/freshness valid?"}
    I -->|No| J["Reject proof"]
    I -->|Yes| K{"Atomic jti insert first use?"}
    K -->|No| J
    K -->|Yes| L["Proceed to API authorization"]
    B -->|Authorization code| M["Atomic one-time redeem + PKCE/client binding"]
    B -->|Business retry| N["Fresh authentication + business idempotency contract"]
~~~

## Conclusion

**Detecting reuse** does not mean banning every token that appears twice. What matters is defining **which credentials can be used multiple times, which can be consumed only once, and which proofs must be fresh per request**.

- **Bearer access tokens** normally serve multiple valid requests; repeating an AT or its `jti` does not prove an attack by itself.
- **Refresh token rotation** builds an RT chain within a family. When a `CONSUMED` RT is re-presented, the AS records a **reuse signal**, denies it, and handles active descendants/the family per security policy.
- **Atomic consume-once** is mandatory: two concurrent requests must never mint two successor tokens. Transactions, unique constraints, CAS, an authoritative state source, and controlled recovery determine real effectiveness.
- **Lost responses, multi-tab clients, automatic HTTP retries, and multi-region inconsistency** can trigger false reuse signals or break invariants. Client single-flight cuts errors, yet never replaces server-side atomicity.
- **DPoP proofs** use signatures bound to a key and request; RS/AS must still verify **`jti` freshness/replay cache, `iat`, `htm`, `htu`, `ath`, nonce, and key binding** per profile. Every new proof needs a new `jti`.
- **Authorization codes** have their own single-use redemption; **OIDC `state`/`nonce`, AT `jti`, and business idempotency keys** serve distinct purposes and cannot substitute for one another.
- **DPoP/mTLS sender-constraining, TLS, token TTLs, scope/audience restrictions, and revocation** complement reuse detection without replacing authorization policy.
- A reuse event is **evidence that a credential/proof was re-presented**, not definitive identification of the attacker. Incident response combines containment, auditing, data minimization, false-positive tracking, and recovery paths for legitimate clients.

A trustworthy token security system ensures **atomicity, proper trust-boundary validation, consistently shared anti-replay state, security-aware retry handling, and verifiable revocation enforcement wherever needed**.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — ID Token Validation, nonce](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP JSON Web Token Cheat Sheet for Java](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
