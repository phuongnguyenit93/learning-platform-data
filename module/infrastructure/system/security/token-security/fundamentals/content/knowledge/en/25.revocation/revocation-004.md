# Token Family Revocation

In **OAuth 2.0**, a *refresh token* is a credential presented by a client to the **Authorization Server (AS)** to request a new access token without forcing the user through the full authorization flow again. One countermeasure against refresh token theft is **refresh token rotation**: on each successful refresh, the AS issues a **new refresh token** and makes the old refresh token **unusable**.

When implementing rotation, many systems manage refresh tokens derived from the same authorization/session under the name **token family**. When an old refresh token in the family is detected being **reused**, the AS can treat the **entire family as untrusted** and revoke the **current refresh token**, forcing the legitimate client to re-authenticate/re-authorize. This is the topic **"Token Family Revocation."**

This lesson belongs to the **Revocation** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, connecting token lifecycles, JWT and opaque tokens, access/refresh tokens, authentication, authorization, OAuth 2.0/OIDC, claims, scopes, audiences, storage, revocation, and defense against token theft/replay.

> **Core Idea:** Family revocation is the mechanism that **stops a refresh token chain from continuing to mint access tokens** upon evidence of reuse or an incident. It must rely on **family boundaries**, **atomic rotation**, **replay detection**, **race/network-retry handling**, and **revocation enforcement at the AS/Resource Server (RS)**. Revoking a family **does not automatically make all already-issued JWT access tokens stop being accepted by RSs immediately**.

## 1. What Is a Token Family?

A **token family** is an implementation model for grouping **refresh tokens with an inheritance lineage** within a specific session/grant. Example:

~~~text
User consents to client orders-mobile on phone A
     |
     +-- AS issues refresh token RT0
                |
                +-- Refresh 1: RT0 -> RT1 (RT0 consumed)
                                      |
                                      +-- Refresh 2: RT1 -> RT2
                                                            |
                                                            +-- Refresh 3:
                                                                RT2 -> RT3

Family F-A:
    generation: 0, 1, 2, 3
    active tip: RT3
    older generations: cannot be exchanged again
~~~

**`family_id`, `generation`, and `active_tip` are design concepts, not mandatory standard fields in an OAuth token response.** RFC 9700 requires an appropriate replay-detection mechanism for public client refresh tokens, and rotation is one way to satisfy it. The standard **does not require every AS to expose a family ID or use the same schema**.

### Distinguishing Related Entities

| Entity | Meaning | Necessarily Identical to Family? |
|---|---|---|
| **Refresh token** | Credential requesting new access tokens at AS | A member of a family when using rotation |
| **Token family** | Inheritance chain RT0 → RT1 → RT2 of a session/grant | Grouped by AS design |
| **Authorization grant** | Delegated permission from subject/resource owner to client | One grant may link one or more families depending on AS |
| **Client ID** | Identifier of a registered application | One client may have many users/devices/families |
| **User session / SSO session** | Login session at OP/AS or application | May exist independently of a family |
| **Access token** | Credential sent to RS under matching audience/scope | May be issued from refreshes within the family |
| **Device session** | Session context on a specific device | Often a useful boundary for a family, though not mandatory |
| **Signing key / JWKS** | Key used by AS to sign JWTs per profile | Not a family; key rotation is a separate problem |

**Never design "one family for the entire account" if the product wants per-device logout.** Family boundaries should be chosen consistently with grants, clients, tenants, devices/sessions, and product security policies.

## 2. Why Revoking One Refresh Token Is Not Enough

Suppose **RT0** is copied from phone A. The legitimate client uses RT0 first and receives RT1 from the AS. The attacker later sends RT0:

~~~text
10:00:00  AS issues RT0 to phone A
10:05:00  Attacker copies RT0
10:06:00  Legitimate app sends RT0 => AS issues AT1 + RT1; RT0 becomes USED
10:06:03  Attacker sends RT0 => AS detects reuse
10:06:04  AS revokes active RT1 (and family F-A per policy)
10:06:05  App attempts refresh with RT1 => invalid_grant; re-login required
~~~

If the AS merely rejected the already-used **RT0** while allowing **RT1** to continue working, the AS **cannot know for certain** who used RT0 first and who holds RT1. In the case where the attacker exchanges RT0 **before** the client, the attacker holds RT1 while the legitimate client only has RT0 and gets rejected. Therefore, **replay detection must typically invalidate the family's active refresh token**.

RFC 9700 states that when replay is detected during **refresh token rotation**, the AS cannot tell which party is legitimate from two uses of an RT alone, so it must revoke the active refresh token to halt further use of the chain. Family revocation is the straightforward implementation of this requirement.

**Distinction needed:** a request carrying an old RT is not definitive proof of *who* the attacker is. A legitimate client can also accidentally resend due to timeouts, concurrency, or SDK bugs. The security decision still typically leans toward **halting the refresh chain** and requiring re-authentication, while classifying the event accurately in audit logs.

## 3. Relevant Standards

| Standard | Role in Token Family Revocation |
|---|---|
| **RFC 9700 — OAuth 2.0 Security BCP** | Mandates replay protection for public client refresh tokens via **sender-constraining or rotation**, describes reuse consequences, and binds RTs to client/grant |
| **RFC 6749 — OAuth 2.0** | Refresh Token grant, client authentication, `invalid_grant`, and token issuance foundation |
| **RFC 7009 — Token Revocation** | Endpoint for clients to ask AS to invalidate tokens; may affect other tokens under the same grant per AS policy |
| **RFC 7662 — Token Introspection** | Lets authorized RSs check `active`/metadata of tokens, useful when revocation visibility is needed |
| **RFC 6750 — Bearer Token Usage** | Sending access tokens to RSs, handling `invalid_token`/`insufficient_scope` |
| **RFC 9449 — DPoP** | Sender-constrained OAuth tokens via asymmetric key proof, curbing copied-token use from another party |
| **RFC 8705 — OAuth mTLS** | Client authentication and certificate-bound access tokens, usable in a sender-constraint strategy |
| **RFC 9068 — JWT Access Token Profile** | JWT access tokens with `at+jwt` purpose and claims for RS validation |
| **OpenID Connect Core** | ID tokens, sessions/authentication at RP; do not turn ID tokens into refresh/access tokens |

**Important regarding standardization:** the phrase **"token family revocation"** is a widely adopted platform/architecture term. Attributes like `family_id`, `parent_token_ref`, or "revoke whole family on reuse" **are implementation models**, not mandatory wire formats/JSON fields in RFC 6749 or RFC 7009.

## 4. Normal Lifecycle: One Active Refresh Token at a Time

A basic rotating family maintains **one active branch**. Old consumed refresh tokens cannot be reused.

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Legitimate App
    participant AS as Authorization Server
    participant Store as Family store

    AS-->>App: Initial AT0 + RT0
    App->>AS: POST /token grant_type=refresh_token, RT0
    AS->>Store: Lock family F; validate RT0 active tip
    Store-->>AS: RT0 ACTIVE, F ACTIVE
    AS->>Store: Atomic RT0=USED, insert RT1 ACTIVE, tip=RT1
    AS-->>App: AT1 + RT1
    App->>App: Safely replace RT0 with RT1
    App->>AS: POST /token with RT1 (later)
    AS->>Store: Atomic RT1=USED, insert RT2 ACTIVE, tip=RT2
    AS-->>App: AT2 + RT2
~~~

In this illustration:

- **RT0, RT1, RT2 are distinct values**, unpredictable via CSPRNG (or cryptographically protected per profile).
- **RT0 is invalidated upon the successful exchange**. RT1 replaces it within the same family.
- The family stays **ACTIVE** on successful rotation.
- The AS retains **lineage or sufficient references to detect reuse** of old tokens.
- The client must **persist the new RT safely before dropping the old RT from its credential store**, and must never try reverting to the old RT to refresh again once the new RT is received.
- If the authorization grant/session is revoked or expires, the family can become invalid even if the current RT has not been used.

**An AS may alter token encoding/structure per policy.** Never build clients that assume RTs are JWTs, contain a `generation` field, or have a fixed length.

## 5. State Machines for Refresh Tokens and Families

Two **distinct** state machines should exist logically:

### Individual Refresh Token States

| Design State | Meaning | Usable for Refresh? |
|---|---|---|
| **ACTIVE** | Current credential, not consumed/revoked/expired | Yes, if all other checks pass |
| **USED / CONSUMED** | Successfully exchanged for a successor token | **No** |
| **REVOKED** | Proactively invalidated by AS | **No** |
| **EXPIRED** | Past absolute/inactivity deadline per policy | **No** |
| **UNKNOWN** | Token value cannot be recognized | **No**, without disclosing token existence |

### Family States

| Design State | Meaning | Consequence |
|---|---|---|
| **ACTIVE** | Family/grant still permitted to refresh | Only valid active tip may proceed |
| **REVOKED_REUSE** | Consumed token detected being re-presented | Active tip blocked; reauthentication required |
| **REVOKED_USER** | User logged out / removed linked device | No new RTs/ATs issued from family |
| **REVOKED_SECURITY** | Incident of suspected token/client/device leak | Block entire lineage and evaluate access tokens |
| **EXPIRED** | Family/grant exceeded absolute/inactivity TTL | Cannot refresh |

~~~mermaid
stateDiagram-v2
    [*] --> F_ACTIVE: AS issues RT0
    F_ACTIVE --> F_ACTIVE: Valid RTn -> atomic rotate RTn+1
    F_ACTIVE --> F_REUSE: USED RT re-presented
    F_ACTIVE --> F_USER: Logout/remove-device
    F_ACTIVE --> F_SECURITY: Incident/AS policy
    F_ACTIVE --> F_EXPIRED: Absolute/inactivity expiry
    F_REUSE --> [*]: Deny refresh; reauthenticate
    F_USER --> [*]: Deny refresh
    F_SECURITY --> [*]: Deny refresh
    F_EXPIRED --> [*]: Deny refresh
~~~

These are **suggested application enums**, not standard enums in OAuth responses. "USED" must be recorded long enough to catch reuse within a reasonable risk window; wiping all traces the moment an RT rotates causes the AS to lose the ability to distinguish **an already-used RT** from **a random non-existent string**.

## 6. What Counts as Reuse vs. an Invalid Request?

A well-designed AS separates **security events** from **input errors**:

| Situation | Evidence of Family Reuse? | Minimum Handling |
|---|---|---|
| Presenting **USED RT0** of an ACTIVE family F | **Yes**, if token reference/binding is reliably identified | Deny and handle active descendant/family per replay policy |
| Presenting random string never issued | **Insufficient** to identify a family | `invalid_grant`, rate limit; never revoke an arbitrary family |
| Presenting an EXPIRED RT | Insufficient alone to distinguish reuse/attack; check audit/policy | Deny; analyze if anomalous signals exist |
| Presenting an RT belonging to **another client** | Wrong client binding; possible credential theft | Deny, alert; revoke only within evidence-backed scope |
| Presenting active RT with **wrong sender proof** | Bad PoP/binding; possibly stolen RT | Deny; policy may revoke given sufficient evidence |
| Presenting RT when family is already REVOKED | Unusable; do not create a new family | `invalid_grant`, bounded logging; avoid revoking siblings |
| Two legitimate **concurrent requests with same RT** | One wins, second sees USED | If AS cannot distinguish, may trigger reuse detection |
| Token response lost, client retries old RT | From AS view, old RT is already USED | May trigger family revocation; requires UX recovery |

**Never rely on a single `invalid_grant` string to infer internal causes.** OAuth intentionally returns generic errors to clients; the AS can distinguish `EXPIRED`, `USED_REPLAY`, `UNKNOWN`, `WRONG_CLIENT`, etc. in **protected audit logs**.

## 7. How Far Should Family Revocation Reach?

Family boundaries should be designed around **authorization grants, clients, and session/device contexts**, never inferred backwards from usernames.

~~~text
Account user-42
|
+-- Client orders-mobile
|     +-- Device A / grant GA / family FA: RT0 -> RT1 -> RT2
|     +-- Device B / grant GB / family FB: RB0 -> RB1
|
+-- Client orders-web
      +-- Browser C / grant GC / family FC: RC0 -> RC1

Reuse of RT1 in FA:
    Revoke family FA (and active RT2)
    FB, FC may continue unless broader incident evidence/scope exists
~~~

### Different Kinds of "Broad Revocation"

| Intent | Typically Appropriate Scope |
|---|---|
| **Log out device A** | Device A's session/grant/family, plus related tokens per policy |
| **Reused refresh token detected in family A** | Active RT and family A; consider ATs issued from A |
| **User selects log out all devices** | All families/sessions within the defined account scope |
| **User revokes an OAuth app** | Grants/families of that app per consent/AS policy |
| **Client secret/key compromised** | Possibly broader than one family: grants/tokens of that client |
| **AS signing key compromised** | System/key-level incident, **not** solved by family revocation alone |
| **Account takeover or password change** | Policy may revoke many sessions/grants after risk verification |

**Never arbitrarily revoke every session of a user over a single HTTP 400 from the token endpoint.** Equally, never restrict to just one family when signs point to **device-wide malware** or **client credential compromise**: the incident scope may be much wider.

## 8. Creating and Storing Refresh Tokens Securely

### Credentials Must Be Unpredictable

For **opaque refresh tokens**, use a **CSPRNG** to generate high-entropy values (e.g., 32 random bytes Base64url-encoded), never counters, timestamps, or user IDs. The AS typically stores a hash/HMAC reference instead of the raw credential, along with family metadata.

~~~text
raw_refresh_token = BASE64URL(CSPRNG_32_bytes())
token_ref = HMAC_SHA256(server_lookup_key, raw_refresh_token)

family record:
    family_id
    grant_ref, issuer, client_id, subject_ref, device/session_ref
    family_status
    active_token_ref
    created_at
    absolute_expires_at
    inactivity_expires_at (if applicable)
    revoked_at, revoke_reason

token record:
    token_ref
    family_id
    parent_token_ref
    generation
    token_status
    issued_at, expires_at, consumed_at
~~~

**32 random bytes / 256-bit entropy is a design example**, not a fixed length mandated by RFC 6749. The HMAC key is an AS-private secret; manage it via KMS/secret manager, rotate on a schedule, and keep lookup keys out of logs.

### What About JWT Refresh Tokens?

An AS may choose signed/encrypted self-contained refresh tokens, yet **family revocation still requires trusted state** to know:

- Whether that specific token was already used.
- Which token is the family's current active tip.
- Whether the family/grant is still active.
- Whether reuse/tombstones must be processed.

**Valid signatures and `exp` are insufficient to enforce single-use or family-wide revocation.** Token format does not replace transaction state.

## 9. Illustrative Two-Layer PostgreSQL Schema for Families and Tokens

The model below is a **suggested schema**, not a mandatory OAuth structure or a complete migration:

~~~sql
CREATE TABLE refresh_families (
    family_id          UUID PRIMARY KEY,
    grant_ref          TEXT NOT NULL,
    issuer             TEXT NOT NULL,
    client_id          TEXT NOT NULL,
    subject_ref        TEXT,
    device_ref         TEXT,
    status             TEXT NOT NULL,
    active_token_ref   TEXT,
    created_at         TIMESTAMPTZ NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    revoked_at         TIMESTAMPTZ,
    revoke_reason      TEXT,
    CHECK (status IN ('ACTIVE','REVOKED','EXPIRED'))
);

CREATE TABLE refresh_token_records (
    token_ref          TEXT PRIMARY KEY,
    family_id          UUID NOT NULL REFERENCES refresh_families(family_id),
    parent_token_ref   TEXT,
    generation         BIGINT NOT NULL,
    status             TEXT NOT NULL,
    issued_at          TIMESTAMPTZ NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    consumed_at        TIMESTAMPTZ,
    CHECK (status IN ('ACTIVE','USED','REVOKED','EXPIRED')),
    UNIQUE (family_id, generation)
);

CREATE INDEX idx_refresh_family
    ON refresh_token_records (family_id);

CREATE INDEX idx_refresh_family_expiry
    ON refresh_families (expires_at);
~~~

**Minimum required invariants:**

1. An `ACTIVE` family has **at most one active tip** under a linear rotation model, unless a profile intentionally defines another mechanism.
2. Each `token_ref` belongs to **exactly one family**.
3. A `USED` token **never returns to ACTIVE** due to client retries.
4. Successor tokens must reference the right **parent token** and generation.
5. A `REVOKED` family cannot receive a new active tip via ordinary `refresh_token` requests.
6. **Never issue tokens before the state-updating transaction safely commits.**
7. Across multi-node/multi-region AS setups, all nodes must respect a **single strongly consistent state source** for families.

This schema omits self-referencing parent FKs, partial unique indexes for active tokens, grant tables, RLS, encryption at rest, and row-level tenant policies. **Production must add those constraints** and test concurrency/backup/restore.

## 10. Refresh Token Grant and Normal Rotation

The client calls the token endpoint over TLS:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CLIENT_CREDENTIALS_IF_CONFIDENTIAL>

grant_type=refresh_token&refresh_token=<RT_N>
~~~

Public clients use registration-appropriate identification and binding; **never embed a shared client secret into an SPA/mobile app/firmware** and treat it as confidential authentication. When the AS supports DPoP/mTLS, requests must carry the corresponding proof per profile.

After checking grant, client, token, binding, and policy, the AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
~~~

~~~json
{
  "access_token": "<ACCESS_TOKEN_N_PLUS_1>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "<RT_N_PLUS_1>"
}
~~~

During **rotation**, the new RT replaces the old RT. The client should update its credential store **as atomically as the platform permits** so two workers never simultaneously use the old RT.

**Not every refresh response is required to contain a new RT under general RFC 6749.** However, when an AS applies **refresh token rotation**, the system must issue a successor RT, mark the old RT unusable, and maintain linkage to detect replay. How rotation/secrets are handled depends on the provider contract.

## 11. Atomic Rotation — Preventing Two Refreshes from Both Succeeding

Classic bug:

~~~text
Request A: read RT0.status=ACTIVE
Request B: read RT0.status=ACTIVE
Request A: issue AT1 + RT1
Request B: issue AT2 + RT2
Request A: mark RT0 USED
Request B: mark RT0 USED
~~~

Both refreshes succeed from a **single-use credential**, breaking the lineage/active-tip invariant. Use **atomic compare-and-swap, row locks, transactions, or an equivalent mechanism**.

### Safe Transaction Flow

1. Derive `token_ref` from the presented RT and identify the family using **AS-trusted data**. Never take `family_id` from a client-supplied query.
2. Authenticate the client and check sender proof/binding per registration.
3. **Lock the family record** or execute an atomic transition on a store with sufficient consistency.
4. Read the presented token record; check that the family/grant is active and within deadlines.
5. If the token is already **USED**: record reuse, transition the family to **REVOKED**, invalidate the active tip, audit the event, and return an error.
6. If the token is the unexpired **ACTIVE tip** and all checks pass: mark it USED, create the ACTIVE successor RT, update `family.active_tip`, and save issuance metadata **within the same transaction**.
7. Commit before returning the token response. Ensure token issuance and family state stay consistent across crashes.
8. Never rely on an in-process Java `synchronized` mutex to protect a multi-node AS.

~~~mermaid
flowchart TD
    IN["POST /token with refresh token RTn"] --> B{"Client and sender binding valid?"}
    B -->|"No"| DENY["Deny invalid_grant / invalid_client per context"]
    B -->|"Yes"| L["Locate family via trusted token_ref, lock transaction"]
    L --> F{"Family/grant ACTIVE and unexpired?"}
    F -->|"No"| DENY
    F --> S{"Token record is USED?"}
    S -->|"Yes"| REVOKE["Atomic revoke family + active RT + audit REUSE"]
    REVOKE --> DENY
    S -->|"No"| T{"RTn is ACTIVE tip, unexpired?"}
    T -->|"No"| DENY
    T -->|"Yes"| R["Atomic RTn=USED, insert RTn+1, tip=RTn+1"]
    R --> COMMIT["Commit issuance metadata + state"]
    COMMIT --> RESP["Return access token and RTn+1"]
~~~

**Never arbitrarily revoke a family if no token record is found**: an attacker could send random strings; the AS has no family to associate them with. For a recognized token that was previously USED, the AS must handle reuse per replay policy and proper family scope.

## 12. Illustrative SQL for Rotation Transaction and Reuse Detection

This section uses **PostgreSQL pseudo-SQL** with application parameters and conditions. It **does not execute verbatim**, as branching, client/proof verification, and token signing must be implemented separately.

~~~sql
BEGIN;

-- :presented_token_ref = HMAC computed at AS from received RT,
-- NOT a value directly declared by caller.
SELECT family_id, token_ref, status, expires_at
FROM refresh_token_records
WHERE token_ref = :presented_token_ref;

-- If UNKNOWN: no family to revoke; ROLLBACK + invalid_grant.
-- If found: lock family and re-read token under lock.
SELECT family_id, client_id, grant_ref, status,
       active_token_ref, expires_at
FROM refresh_families
WHERE family_id = :trusted_family_id
FOR UPDATE;

SELECT token_ref, status, expires_at, generation
FROM refresh_token_records
WHERE token_ref = :presented_token_ref
FOR UPDATE;

-- Branch A: presented token status = USED and family still ACTIVE
-- => reuse detected (after verifying required context).
-- UPDATE refresh_families SET status='REVOKED', ...
-- UPDATE refresh_token_records SET status='REVOKED'
-- WHERE family_id=:trusted_family_id AND status='ACTIVE';
-- Record security event in same transaction, COMMIT, return invalid_grant.

-- Branch B: valid ACTIVE tip, family/grant/client/proof all valid.
UPDATE refresh_token_records
SET status = 'USED',
    consumed_at = CURRENT_TIMESTAMP
WHERE token_ref = :presented_token_ref
  AND family_id = :trusted_family_id
  AND status = 'ACTIVE'
  AND expires_at > CURRENT_TIMESTAMP;

-- Require affected row count = 1.
-- Generate new RT with AS CSPRNG and HMAC => :new_token_ref.
INSERT INTO refresh_token_records
    (token_ref, family_id, parent_token_ref, generation,
     status, issued_at, expires_at)
VALUES
    (:new_token_ref, :trusted_family_id, :presented_token_ref,
     :old_generation_plus_one, 'ACTIVE',
     CURRENT_TIMESTAMP, :new_expires_at);

UPDATE refresh_families
SET active_token_ref = :new_token_ref
WHERE family_id = :trusted_family_id
  AND status = 'ACTIVE'
  AND active_token_ref = :presented_token_ref
  AND expires_at > CURRENT_TIMESTAMP;

-- Require family update count = 1; persist grant/token issuance
-- metadata in same transaction. On failure: ROLLBACK.
COMMIT;
~~~

**Caution:** these are **statements for separate branches**, not meant to all run sequentially. Implementations must verify **affected row counts**, exact status and binding, and manage transaction rollback/commit per chosen branch.

### Signed Access Token Issue on Database Rollback

If the AS signs a JWT access token before committing, and the transaction subsequently fails while the JWT has already been sent to the client or logged/queued, tokens **inconsistent with the grant** can leak out. Ensure **token responses are never sent/disseminated before state commits**. For external side effects outside the DB, use an outbox/idempotent issuance or tight compensating design without letting retries bypass single-use.

## 13. Java 17: Deciding Rotate vs. Revoke Inside a Transaction

This Java 17 example uses a **policy decision** model separating three outcomes: **ROTATE**, **REVOKE_FAMILY_REUSE**, **DENY**. DB locking/CAS must be provided by the transaction repository; this snippet **does not replace a database or OAuth endpoint**.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class RefreshFamilyPolicy {
    public enum FamilyStatus { ACTIVE, REVOKED, EXPIRED }
    public enum TokenStatus { ACTIVE, USED, REVOKED, EXPIRED, UNKNOWN }
    public enum Decision { ROTATE, REVOKE_FAMILY_REUSE, DENY }

    public record Snapshot(
            FamilyStatus familyStatus,
            TokenStatus presentedTokenStatus,
            boolean matchesActiveTip,
            boolean sameRegisteredClient,
            boolean senderProofVerified,
            boolean grantStillActive,
            Instant familyExpiresAt,
            Instant tokenExpiresAt
    ) {
        public Snapshot {
            Objects.requireNonNull(familyStatus);
            Objects.requireNonNull(presentedTokenStatus);
            Objects.requireNonNull(familyExpiresAt);
            Objects.requireNonNull(tokenExpiresAt);
        }
    }

    // Call only inside a transaction that locked the family and
    // after loading the token record from trusted token_ref.
    public static Decision assess(Snapshot s, Clock clock) {
        Instant now = clock.instant();

        if (s.familyStatus() != FamilyStatus.ACTIVE) {
            return Decision.DENY;
        }

        // Wrong client/proof: must not rotate or disclose family.
        // Incident handler may apply revocation based on separate signals.
        if (!s.sameRegisteredClient()
                || !s.senderProofVerified()) {
            return Decision.DENY;
        }

        // Old consumed token re-presented: replay risk.
        if (s.presentedTokenStatus() == TokenStatus.USED) {
            return Decision.REVOKE_FAMILY_REUSE;
        }

        if (!s.grantStillActive()
                || !now.isBefore(s.familyExpiresAt())
                || s.presentedTokenStatus() != TokenStatus.ACTIVE
                || !s.matchesActiveTip()
                || !now.isBefore(s.tokenExpiresAt())) {
            return Decision.DENY;
        }

        return Decision.ROTATE;
    }

    public static void main(String[] args) {
        Clock demoClock = Clock.fixed(
                Instant.parse("2026-11-23T10:00:00Z"),
                java.time.ZoneOffset.UTC
        );
        Instant later =
                Instant.parse("2026-11-23T11:00:00Z");

        Snapshot current = new Snapshot(
                FamilyStatus.ACTIVE,
                TokenStatus.ACTIVE,
                true, true, true, true,
                later, later
        );
        Snapshot replay = new Snapshot(
                FamilyStatus.ACTIVE,
                TokenStatus.USED,
                false, true, true, true,
                later, later
        );

        System.out.println(assess(current, demoClock));
        System.out.println(assess(replay, demoClock));
        // ROTATE
        // REVOKE_FAMILY_REUSE
    }

    private RefreshFamilyPolicy() {}
}
~~~

**Limitations to remember:**

- `Snapshot` must be built from **AS-controlled database state** inside the lock/transaction; reading from a stale cache invalidates the decision.
- `senderProofVerified` represents **actual cryptographic proof verification** per DPoP/mTLS or profile; never take a client-supplied boolean.
- `USED` logic triggers reuse only after binding/identity context is appropriate; wrong client/proof may need a **separate security incident policy** rather than assuming every failed request is family replay.
- `Decision.REVOKE_FAMILY_REUSE` is only an instruction; the repository must **atomically commit family revocation + active tip revocation** and then emit `invalid_grant`—not merely log and error out.
- Deadlines in the example are mocked; a real AS must enforce inactivity timeouts, absolute expiry, logout/consent grant revocations, and token usage rules.
- `ROTATE` **does not** mean the token was already generated; you still must generate the new RT, persist state and issuance synchronously, and handle transaction crashes.

## 14. Concurrency: Two Refresh Requests from the Same Client

Suppose a client's AT is about to expire and **two API requests** simultaneously decide to refresh:

~~~text
App worker A: receives 401, uses RT7 to refresh
App worker B: simultaneously uses RT7 to refresh
AS: worker A wins lock, RT7 => USED, issues RT8
AS: worker B arrives next, sees RT7 = USED
AS: per rotation replay detection, family may be revoked
App: just got RT8 yet gets logged out
~~~

This is a **false positive for concluding "there is an attacker,"** yet **not a false error** at the state level: the refresh token was presented twice. The AS cannot always distinguish a legitimate duplicate from a stolen credential.

### Client-Side Prevention

- Only **one refresh operation at a time per session/family** (*single-flight*).
- Concurrent requests **await the same Promise/Future** instead of each sending the old RT.
- Persist the new RT **atomically** and propagate it to all workers/tabs/processes that need it.
- When multiple tabs/browser windows share a session, coordinate via a **backend BFF** or a carefully designed lock/ownership mechanism; a single tab's JavaScript mutex **does not** lock other tabs.
- In multi-process mobile/desktop apps, use proper repository/OS synchronization; never broadcast RTs unnecessarily in messages/logs.
- **Never retry blindly** on refresh failures or token endpoint timeouts.

### AS-Side Prevention

- Never let two token requests with the same RT **both succeed**: atomic lock/compare-and-swap.
- Record reason `REUSE_DETECTED` without asserting definitively which party was malicious.
- Establish rate limiting, alerting, and recovery UX policies.
- Avoid an unaudited "grace period" accepting an old RT a second time; if a provider extension supports retry recovery, prove it cannot open a replay window and restrict it to a **specific protocol/policy**.

**Right goal:** minimize duplicate refreshes on the client and **never weaken single-use** at the AS.

## 15. Lost Token Response After AS Has Committed

A harder scenario than concurrency:

~~~text
10:00:00  Client sends RT4
10:00:01  AS commits: RT4 USED, RT5 ACTIVE, issues AT5
10:00:02  TCP connection drops; client NEVER receives AT5/RT5
10:00:05  Client retries RT4
10:00:06  AS sees RT4 USED => replay signal, may revoke family
~~~

**The client cannot conclude with certainty** that a token request timeout means the AS did not process it. This is the *at-least-once delivery* problem over a request/response channel.

Options:

1. **Safe default:** client treats the failed refresh as uncertain, never retries the old RT endlessly, and requests **new authorization/login**.
2. **AS-controlled extension:** a deduplication/idempotency mechanism bound to client/sender proof, with an extremely short TTL, replay resistance, and never issuing two different credential sets. Must be separately designed, documented, and threat-modeled; **not default RFC 6749/9700 behavior**.
3. **Monitoring:** track network timeout, retry, reused-RT, and `invalid_grant` rates by client version to catch SDK bugs before logout rates spike.

**Never extend family TTL or restore RT4 to ACTIVE to work around dropped networks.** That weakens replay detection, especially if an attacker holds RT4.

## 16. Sender-Constrained Refresh Tokens: Alternative or Complement

RFC 9700 specifies **two approaches to protect public client refresh tokens against replay**:

1. **Refresh token rotation:** each use issues a new RT and invalidates the old token, maintaining lineage to detect reuse.
2. **Sender-constrained refresh tokens:** binds the token to **a sender key/attribute** and requires proof on every use.

An AS may combine **both** if the threat model and software support it.

| Property | Rotation | Sender Constraint |
|---|---|---|
| Resists attacker who only copied RT | Detects when old RT is reused; can halt refreshes post-replay | Attacker lacking key/cert cannot use RT |
| Server-side state needed | Needs lineage/used-state to detect reuse | Needs binding/proof validation; depends on token design |
| Retry/network timeout risk | Can trigger reuse detection and logout | Does not solve lost responses on its own if also rotating |
| If attacker steals both RT and key | Still risky; rotation can detect contention | Proof no longer separates attacker/legitimate client |
| Bound to client/device | Typically via grant/client/family | Via key/certificate thumbprint and client binding |
| Relevant standards | RFC 9700, RFC 6749 | RFC 9449 (DPoP), RFC 8705 (mTLS) |

### DPoP

With DPoP, the client signs a proof JWT with a private key, including request-binding data per RFC 9449. The AS verifies the proof and token binding at the token endpoint; RSs verify separate proofs for sender-constrained access tokens. **Never trust a `DPoP` header merely because it is present.**

### mTLS

With mTLS, the AS authenticates the certificate and binds tokens to the certificate per the RFC 8705 profile. Never assume an mTLS connection terminating at a gateway suffices unless trustworthy evidence is forwarded across the architecture to AS/RS.

**Sender constraints do not make family revocation obsolete.** When a key or device is compromised, the AS may still need to revoke the grant/family. Likewise, never claim every public client refresh token is required to use both rotation **and** DPoP; RFC 9700 permits choosing replay defenses per profile.

## 17. Events That Trigger Family Revocation

| Trigger | Recommended Scope | Notes |
|---|---|---|
| **Old RT reused** | Active family suspected of replay | Must resolve exact family from trusted token record |
| **User selects Log out this device** | Session/grant/family for that device | Do not auto-logout all other devices |
| **User selects Log out all devices** | Multiple families/sessions of the account | Requires proper verification and warnings |
| **Remove linked device** | Family/credentials of device association | Distinguish account from physical device |
| **User revokes consent for OAuth client** | Grants/families tied to that app/consent | May be broader than a single family |
| **Password reset/reauthentication security event** | Per risk policy; possibly multiple grants | Do not assume RFC mandates password reset revokes all ATs |
| **Suspected malware/leaked RT** | Family, grants, or all sessions per blast radius | Preserve forensic evidence properly before cleanup |
| **Client credentials/keys compromised** | Possibly all grants of that client | Family revocation alone may not suffice |
| **Family inactivity/absolute expiry** | Family expires | Never refresh deadlines via retries of old tokens |
| **Account deprovision/tenant ban** | All related grants/tokens per policy | Ensure RSs observe the new state |

**Distinguish voluntary revocation from reuse detection:** both deactivate the family, yet **reason codes, incident handling, and UX differ**. A user voluntarily logging out should not receive a "token stolen" alarm.

## 18. RFC 7009 Revocation Endpoint and Family Semantics

OAuth Token Revocation (RFC 7009) lets clients ask the AS to invalidate tokens:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIALS_IF_CONFIDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<REFRESH_TOKEN>&token_type_hint=refresh_token
~~~

Key points:

- Endpoint uses **HTTPS** and proper client authentication/authorization.
- `token_type_hint` is strictly a **lookup hint**, not authentication of token type or caller rights.
- Success usually returns **HTTP 200**, even if the submitted token is invalid/non-existent, avoiding leaking token existence.
- If `token_type_hint` is unsupported, the AS may return `unsupported_token_type` per RFC 7009; handle client authentication errors separately.
- **When revoking a refresh token and the AS supports access-token revocation, RFC 7009 strongly recommends (`SHOULD`) invalidating access tokens issued from the same authorization grant.** When revoking an access token, the AS **MAY** revoke related refresh tokens. Specific implementation scope and how fast RSs see state must still be verified.

**RFC 7009 does not define a standard `revoke_family=true` parameter.** An AS may enforce "revoking current refresh token = revoking whole family/grant" per policy. Clients must understand the **provider contract** instead of inferring from HTTP 200 that every AT/RT is immediately dead at all RSs.

### Comparing Endpoint Revocation vs. Reuse Detection

| Source | Initiator | When? | Outcome |
|---|---|---|---|
| **RFC 7009 /revoke** | Authorized client | Logout, permission removal, cleanup | Token/grant revoked per AS policy |
| **Family revoke on reuse** | AS auto-detection | USED RT presented again | Halts active RT/family, security event |
| **Grant admin revoke** | User/admin/AS | Consent revoke, incident, deprovision | May revoke multiple families and tokens |
| **Session logout** | RP/OP/user | End login session | Not synonymous with all access tokens blocked immediately at RSs |

## 19. What Happens to Already-Issued Access Tokens When a Family Is Revoked?

This is the **sharpest distinction** between a **refresh token family** and **access tokens**:

- Family revocation stops **further use of the family's refresh tokens** to mint new ATs.
- **Previously issued access tokens** have their own expiries and verification paths.
- An AS **may** choose to revoke access tokens linked to the grant/family upon reuse/security incidents.
- Yet with **JWT access tokens verified offline by RSs**, marking the family `REVOKED` in the AS database **does not automatically notify RSs** to block old tokens.

### Enforcement Mechanisms at the Resource Server

| Mechanism | How It Sees Family Revocation | Trade-Offs |
|---|---|---|
| **Opaque AT + RFC 7662 introspection per request** | AS returns `active:false` when AT is revoked or grant inactive, per policy | AS/latency dependency; requires fail-closed handling |
| **Cached introspection** | When cache expires or receives invalidation event | Introduces **revocation visibility delay** |
| **Offline-verified JWT AT** | Does not naturally see family state changes | Can survive until `exp` |
| **JWT + denylist/grant-version check** | RS looks up propagated state/denylist | Adds dependency/cache/consistency needs |
| **Very short-lived JWT** | Limits remaining usable AT window | No instant revocation; must balance UX |
| **Push revoke events to RS** | RS updates denylist/cache on event | Needs reliable delivery, ordering, and recovery |

**Never claim "instant family revocation = every API immediately returns 401"** if the architecture still accepts offline JWTs without checking revocation. Measure and document **max revocation propagation delay** for every API/scope.

### When RT Compromise Is Suspected

If an RT was stolen and the attacker might already have used it to mint ATs, incident response may require **revoking related ATs, grants, and sessions**, not only stopping refreshes. That scope is a **separate policy/incident design**, not automatically present in every RFC 7009 implementation.

## 20. Introspection and Family State at the AS

An AS can link access tokens to `grant_ref`/`family_ref` to return `active:false` when security policy requires. Example RFC 7662 response:

~~~json
{
  "active": false
}
~~~

For an acceptable access token:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "exp": 1800003600,
  "client_id": "orders-mobile",
  "sub": "user-42"
}
~~~

**The `active` field is required**, while other metadata fields are optional under RFC 7662. RSs must still check audience, scope, purpose, time, and object ACLs. `active:false` does not disclose why a token is inactive; an RS may not be permitted to introspect tokens intended for other resources.

**Refresh tokens may also be introspectable by the AS per policy**, yet an active RT **must never act as an API access token**. `token_type_hint=access_token` is not a guarantee of token purpose; RS and AS need an explicit type/purpose contract.

## 21. Distributed Systems: Avoiding Family Split-Brain

Rotation/family revocation requires correctness across all AS nodes, not within a single JVM:

~~~mermaid
sequenceDiagram
    autonumber
    participant Device as Client / attacker
    participant AS1 as AS node 1
    participant AS2 as AS node 2
    participant DB as Shared family state
    participant RS as Resource Server

    Device->>AS1: Refresh RT7
    AS1->>DB: Lock F, RT7 ACTIVE -> RT8, commit
    AS1-->>Device: RT8 + AT8
    Device->>AS2: Replay RT7
    AS2->>DB: Lock F, sees RT7 USED
    AS2->>DB: Revoke F and active RT8, commit
    AS2-->>Device: invalid_grant
    AS2-->>RS: Revocation event if supported
    RS->>RS: Invalidate cache/denylist per policy
~~~

### Operational Traps

| Trap | Consequence | Mitigation |
|---|---|---|
| Eventually consistent DB replicas | Two nodes both see RT ACTIVE and issue new RTs | Strong consistency or home-region leader/claim protocol |
| Stale `ACTIVE` family cache | Node keeps issuing ATs/RTs after revocation | Validate against source of truth or guaranteed invalidation |
| Event emitted before DB commit | RS sees revocation while AS transaction rolls back | Outbox/durable events with ordering/idempotency |
| Event dropped in one region | An API still accepts revoked ATs | Retries/reconciliation, watermarks, and monitoring |
| Clock drift across AS nodes | Inconsistent RT expiration | Clock synchronization; check absolute deadlines under transaction |
| Cleanup purges USED tombstones immediately | Loses ability to detect reuse | Controlled retention for used token refs |
| Overbroad revocation by `user_id` | Accidentally logs out all devices | Explicitly defined family/grant/device boundaries |
| Cache key uses only token prefix/`kid` | Wrong family or collision/security leaks | High-entropy HMAC ref + issuer/client/grant partitioning |
| Authorization policy changes while RT is active | New tokens issued exceeding current grant | Recheck grant, allowed scopes/resources before issuance |

**Family state needs a clear source of truth.** Whether using Redis TTLs, database shards, or token claims is an engineering choice; what matters is being **atomic, consistent, replay-detectable, and tested under failover**.

## 22. Auditing, Telemetry, and Preventing Secret Leaks

Suggested events:

| Event | When Emitted | Safe Audit Data |
|---|---|---|
| `refresh.family.created` | AS creates family/grant | `family_ref`, client, issuer, session/device ref, policy version |
| `refresh.rotated` | RTn → RTn+1 | `family_ref`, old/new `token_ref`, generation, timestamp |
| `refresh.reuse_detected` | USED RT re-presented | `family_ref`, `token_ref`, client, reason enum, correlation ID |
| `refresh.family.revoked` | Family transitions to REVOKED | scope, reason, actor category, effective time |
| `refresh.rejected` | Client/binding/expiry failure | reason category, issuer/client; never print raw token |
| `access.tokens.revoked` | AS invalidates related ATs | grant/family references, propagation status |
| `resource.revocation_seen` | RS updates cache/denylist | RS, policy version, event sequence, latency |

**Illustrative JSON event** example:

~~~json
{
  "event_type": "refresh.family.revoked",
  "occurred_at": "2026-11-23T10:06:04Z",
  "issuer": "https://auth.example.test",
  "client_id": "orders-mobile",
  "family_ref": "family-pseudo-7",
  "reason": "REFRESH_REUSE_DETECTED",
  "token_generation": 1,
  "affected_active_refresh_tokens": 1,
  "access_token_policy": "REVOKE_ASSOCIATED_IF_SUPPORTED",
  "raw_token_logged": false
}
~~~

**Never log** raw refresh tokens, access tokens, client secrets, sensitive DPoP private keys/proofs, full token endpoint bodies, Authorization headers, or unneeded user PII. `family_ref` should be an access-controlled internal ID; use proper pseudonymization if exported to analytics.

**`raw_token_logged:false` does not prove the system is safe.** Audit reverse proxies, CDNs, APM, tracing, exceptions, mobile diagnostics, crash reporting, and support tooling.

### Useful Metrics

- Rotation success/failure rates by client version, platform, and AS region.
- Reuse detection rate, distinguishing potential SDK duplicates/network timeouts.
- Family revocation counts by reason and scope; user re-login rates.
- `invalid_grant` after deployments; sudden spikes may indicate concurrency bugs, not just attacks.
- Access-token revocation propagation p95/p99 and SLA breaches.
- Failed AS client auth, sender proof mismatches, unexplained family branching.
- Multi-region lag and audit/event delivery lag.

Never automatically label a user an attacker merely because reuse occurred; audits should record **the event that a credential was re-presented**, without asserting the perpetrator's identity.

## 23. Case Study: RT Theft, Race, and API Fallout

Suppose:

- User `user-42` logs into `orders-mobile` on **device A**.
- AS `https://auth.example.test` issues RT0 under **family FA** and access token AT0 with Orders API audience.
- AS enforces refresh rotation; JWT access tokens have a **10-minute** TTL and are verified offline by Orders API **if no denylist exists**.

### Timeline

| UTC | Event | Family FA / Token | Consequence |
|---|---|---|---|
| **10:00:00** | AS issues AT0 + RT0 | FA ACTIVE; tip=RT0 | Client can call API |
| **10:03:00** | Attacker steals copy of RT0 | FA unaware of exposure | Undetectable via server state yet |
| **10:04:00** | Legitimate app refreshes RT0 | RT0 USED; tip=RT1; AT1 issued | Normal |
| **10:04:02** | Attacker resends RT0 | RT0 USED detected | Replay signal |
| **10:04:03** | AS revokes FA | FA REVOKED; RT1 invalidated | No new ATs/RTs issued from FA |
| **10:04:04** | App tries refreshing RT1 | `invalid_grant` | New login/authorization required |
| **10:04:05** | AT1 sent to offline Orders API | AT1 may still be unexpired | **May be accepted if RS checks no revocation** |
| **10:04:20** | RS receives denylist event (if designed) | AT1 blocked at RS | Rejected from propagation point onward |
| **10:14:00** | AT1 `exp` arrives (e.g., 10-minute TTL from 10:04 issuance) | AT1 expired | RS must reject |

Timestamps are **illustrative assumptions**. Without events/denylist/introspection, AT1 can still be accepted by RSs **until `exp`**, even though FA was revoked at 10:04:03.

### If the Attacker Wins the Race

The attacker exchanges RT0 **before** the legitimate app and receives RT1. The app later sends RT0, triggering reuse detection. The AS **does not know which party holds RT1 legitimately**; revoking the family cuts off refresh access for both rather than identifying the attacker.

### If Two Requests Came from the Legitimate Client

Two workers simultaneously refreshing RT0 trigger the exact same reuse event. The AS must still protect single-use; operations should investigate concurrency and fix client single-flight behavior. You cannot "fix" it by letting both refreshes of RT0 succeed.

## 24. User Recovery After Family Revocation

Family revocation protects the system yet typically requires the **user to log in again**. UX should be honest and avoid unnecessary disclosures.

### Client Side

- When the AS returns `invalid_grant` on refresh, **never retry the same refresh token infinitely**.
- Clear credentials/sessions strictly within the revoked account/device/family scope.
- Start a **fresh** Authorization Code + PKCE or device authorization flow as appropriate for the client.
- Generate **fresh state/verifiers**; never reuse old authorization codes or PKCE verifiers.
- Never borrow access/refresh tokens from another user's session to "self-heal."
- When multiple UI accounts exist, do not log out all accounts because one family failed.

### AS and Operations Side

- Depending on risk, display a notice such as "Session on device X needs re-authentication" without necessarily asserting the user was hacked.
- When compromise signs exist, require step-up MFA or device review.
- Provide session history and the ability to **remove linked devices**/revoke all sessions with proper authorization checks.
- Support distinguishing voluntary logout from concurrent-request reuse for technical support triage.
- If a token was genuinely exposed, consider revoking related grants/ATs and inspecting logs/bindings.

**Never treat family revocation as a pure UI logout action.** Merely deleting the RT from the app without blocking the stolen RT at the AS **does not protect** the session if an attacker holds a copy.

## 25. Token Family Revocation Test Matrix

| Test | Scenario | Expected Result |
|---|---|---|
| **T1 — Initial family** | Issue refresh token RT0 | Distinct family/grant reference created, tip=RT0 |
| **T2 — Normal rotate** | Valid refresh with RT0 | RT0 USED, RT1 ACTIVE, tip=RT1; succeeds once |
| **T3 — Second rotate** | Valid refresh with RT1 | RT1 USED, RT2 ACTIVE; lineage intact |
| **T4 — Replay old RT** | Reuse RT0 after RT1 | Denied; active descendant/family revoked per replay policy |
| **T5 — Replay generation N-2** | Reuse token from multiple generations back | Lineage detected and family blocked |
| **T6 — Unknown token** | Send random string | `invalid_grant`; no unrecognized family revoked |
| **T7 — Wrong client** | Client B sends family A's RT | Denied, family A undisclosed; appropriate event policy |
| **T8 — Wrong sender proof** | Invalid DPoP/mTLS binding | Denied; possession not assumed valid |
| **T9 — Grant revoked** | Family RT active yet grant revoked | No new AT/RT issued |
| **T10 — Family expired** | Absolute deadline passed | Denied |
| **T11 — Inactivity expired** | No refresh within inactivity policy | Denied |
| **T12 — Token expired** | Individual RT past expiry | Denied |
| **T13 — Parallel same-node** | Two concurrent RT0 refreshes on one AS node | At most one request rotates successfully |
| **T14 — Parallel multi-node** | Two RT0 refreshes across two AS nodes | Never produces two active tips |
| **T15 — Multi-region lag** | Region B reads stale state | No RT issued from revoked family / USED RT |
| **T16 — DB rollback** | Issuance transaction fails midway | No erroneously committed token returned; invariants preserved |
| **T17 — Lost token response** | AS commits RT1, client never receives it | RT0 cannot exchange again; safe UX recovery |
| **T18 — Client single-flight** | 20 API calls hit expired AT simultaneously | Single refresh operation per session |
| **T19 — Client multi-tab** | Two browser tabs share one session | No uncoordinated duplicate refreshes |
| **T20 — Client process restart** | App crashes after RT rotation | Does not restore USED RT for endless refresh |
| **T21 — Log out this device** | User logs out device A | Only family A/related grant revoked |
| **T22 — Log out all devices** | User authorizes revoke-all command | All in-scope families revoked |
| **T23 — Revoke app consent** | User removes app permissions | Grants/families of that app stopped |
| **T24 — Cross-device isolation** | Family A experiences reuse, B is valid | B unaffected if policy revokes A only |
| **T25 — Client compromise** | AS learns client key leaked | Incident scope exceeds single family, nothing missed |
| **T26 — RFC 7009 unknown** | `/revoke` non-existent token | HTTP 200 per contract, existence undisclosed |
| **T27 — Revocation wrong client** | Another client revokes A's token | Cannot abuse authority to revoke A |
| **T28 — Opaque AT** | Family revoked + AS marks AT inactive | RFC 7662 returns `active:false` per policy |
| **T29 — Cached introspection** | RS cached `active=true` before revocation | Propagation TTL bound observed/managed |
| **T30 — Offline JWT AT** | RS verifies JWT offline, family revoked | Demonstrates RS may still accept until `exp` without denylist |
| **T31 — Denylist/event** | Publish revoke event to RS | RS blocks token after propagation; handles retries/duplicates |
| **T32 — Refresh substitution** | RT sent as Bearer to API | API rejects per token purpose |
| **T33 — ID token substitution** | ID token used at API | API rejects |
| **T34 — Scope restriction** | RT refresh requests wider scope than grant | AS rejects or restricts to grant/policy |
| **T35 — Audience restriction** | New AT has out-of-grant audience | AS/RS refuses |
| **T36 — HMAC lookup** | Store token ref instead of raw RT | No raw RT in DB logs/analytics |
| **T37 — Tombstone retention** | Present USED RT after multiple rotations | AS detects reuse within retention window |
| **T38 — Cache after revoke** | AS node caches stale ACTIVE family | Cannot rotate due to source-of-truth check |
| **T39 — Restore backup** | Client restores old RT | Issues no AT; reuse/re-auth handled per policy |
| **T40 — Concurrent logout+refresh** | Logout races refresh | No active RT survives logout commit per ordering policy |
| **T41 — Revoked family replay** | Old RT resent after family revoked | Denied, no additional tokens created |
| **T42 — Audit privacy** | Canary RT in staging via APM/proxy | No raw RT/AT/client secret exposed |
| **T43 — Reason logging** | Timeout reuse vs. suspected attack | Logs accurate evidence without guessing attacker |
| **T44 — Broader incident scope** | Multiple families share compromise source | Supports policy-based grant/user/client revocation |
| **T45 — Recovery** | Client gets `invalid_grant` after family revoke | Fresh reauthentication; no reuse of old RT/code/verifier |

**Test against mock/staging ASs with synthetic canary credentials.** Especially test concurrency, network partitions, failovers, replays, and crashes around commit points; never put production refresh tokens into HAR files, CI logs, or bug reports.

## 26. Common Misconceptions

**"Issuing a new RT on every refresh is enough."** Not enough. If the old RT still works, that is not replay-safe rotation. You need **invalidated old tokens + reliable lineage/reuse detection**.

**"Token family is a feature mandated by RFC 6749 under that exact name."** False. Family IDs/generations are an **implementation model**; standards mandate replay protections in the relevant BCPs.

**"Any `invalid_grant` must revoke all of the user's tokens."** False. `invalid_grant` has many causes; revocation scope depends on **evidence and policy**.

**"When an attacker reuses an old RT after the legitimate client, we definitely know the second request is the attacker."** False. The AS only knows a token was reused. If the attacker acted first, **the legitimate client becomes the second request**.

**"Revoking a family immediately stops existing JWT ATs."** False if RSs verify JWTs offline without checking revocation. Already-issued access tokens have their own lifecycle.

**"Family revocation by deleting the RT from `localStorage` is enough."** False. The AS may still accept a copied RT. Server-side state/revocation is required.

**"Allowing retries of an old RT within 30 seconds is always safe."** False. A reuse grace window opens a replay opportunity; any retry extension requires threat modeling, sender binding, and prevention of double issuance.

**"All devices of the same user should share one family."** False. They should usually be separated by session/grant/device so logout/revocation has proper scope.

**"A sender-constrained RT never needs revocation if keys are compromised."** False. DPoP/mTLS stops **token-only copies lacking the key**, yet if an attacker obtains the key/proof context, risk remains. The AS may need to revoke the grant/family.

**"Having `token_type=Bearer` means the RS can accept an RT like an AT."** False. APIs must enforce a token-purpose/audience/scope contract, not merely bearer presentation.

## 27. Token Family Revocation Implementation Checklist

1. **Define family boundaries** appropriately by grant, client, issuer, tenant, and device/session.
2. **Enforce replay protection for public client refresh tokens** per RFC 9700: rotation or sender constraints; consider combining when warranted.
3. **Generate unpredictable RTs via CSPRNG** and store proper HMAC/digest token references; never log raw RTs.
4. **Track parent/generation/active tip and family state** sufficiently to recognize used RTs and the current descendant.
5. **Maintain one active tip RT** in linear rotation; never let a USED RT return to ACTIVE.
6. **Execute rotation atomically**: verify client/proof, lock family, consume RT, create successor, update tip, commit.
7. **Detect reuse** of USED RTs and **revoke active RT/family** per RFC 9700 and policy.
8. **Never revoke an arbitrary family when the presented token is UNKNOWN** or an error lacks sufficient evidence.
9. **Prevent duplicate client refreshes** via session-level single-flight locks/queues; coordinate tabs/processes.
10. **Handle lost token responses** with a designed recovery flow rather than endlessly retrying old RTs.
11. **Separate device logout, global logout, app consent revocation, and incident response** into distinct scopes.
12. **Follow RFC 7009 revocation endpoint** semantics for client requests without inventing non-existent standard family parameters.
13. **Define impact on access tokens**: what the AS revokes, whether RSs use opaque/introspection or offline JWTs, and how caching/denylists/events work.
14. **Measure propagation SLAs** across RSs; never promise instant revocation while stale caches or offline JWTs survive.
15. **Protect grant/AS state across multi-region**: strong consistency, atomic claims, recovery, and tombstone retention.
16. **Never accept refresh/ID/code/device tokens at Resource Servers**; check audience/scope/purpose/`exp` and object ACLs.
17. **Cap refresh token lifetimes** by absolute/inactivity expiry/consent and policy; never extend indefinitely on retries.
18. **Sender-constrained tokens** require real proof verification at AS/RS, not just checking header presence.
19. **Audit safely**: pseudonymized `family_ref`, reason, client/device, evidence, and incident ID, leaking no raw tokens/secrets.
20. **Test races, replays, outages, expired tokens, cross-client, and cross-device isolation**—not only the happy path.
21. **When revoking for reuse**, provide clear reauthentication UX and well-founded security alerts.
22. **When broader exposure is suspected**, inspect client credentials/signing keys and consider revoking grants/ATs/sessions beyond one family.

**Conclusion:** **Token family revocation** is how the AS cuts off **an entire inherited chain of refresh tokens** upon detecting reuse, logout, or security risks. To make it effective, establish exact **family boundaries**, **rotate atomically**, retain **used-token traces** to catch replay, and manage **concurrency/network retries** without weakening single-use. Simultaneously, proactively design **how Resource Servers observe revocation of already-issued access tokens**, especially offline-verified JWTs. Only when all these layers coordinate does "revoking the family" truly contain stolen credentials without causing large-scale unintended logouts.

### Standards and References

- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token replay detection, rotation, sender-constraining, and grant protection.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Refresh Token grant, `invalid_grant`, client authentication, and token issuance.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint, effects on grants and related tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking `active` and RS visibility post-revocation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens, transport, and `invalid_token` handling.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof keys.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS/certificate-bound tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token type/issuer/audience and RS validation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience targeting.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC ID tokens and authentication; distinguishing from API access/refresh tokens.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): protecting OAuth clients, tokens, and security controls.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, logout, and credential protection.
