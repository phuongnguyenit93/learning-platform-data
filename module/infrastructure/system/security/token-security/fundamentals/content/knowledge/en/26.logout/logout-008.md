# Logout After Password Change

**Logout after password change** is the policy of terminating or forcing reauthentication for **existing sessions and credentials** once a user changes their password. It is not merely clearing cookies on the open page: a single account may simultaneously hold browser sessions, mobile apps, refresh tokens, JWT access tokens, linked devices, SSO sessions at an OpenID Provider (OP), and OAuth 2.0 authorized clients.

This lesson belongs to the **Logout** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, applying the token trust model and lifecycle, distinguishing JWTs/opaque tokens, access/refresh/ID tokens, authentication, OAuth 2.0/OIDC authorization, claims, scopes, audiences, storage, revocation, and defense against stolen or replayed tokens.

**Goal:** after a successful password change, prevent **sessions no longer considered trustworthy** from minting new tokens or exercising privileges. The policy must clearly state **whether to keep or log out the current session**, **which other devices to log out**, **which refresh-token families/grants to revoke**, and **when Resource Servers actually stop accepting already-issued access tokens**.

> **Core principle:** updating `password_hash` only changes the secret verified **at the next login**. It **does not automatically** invalidate issued session cookies, refresh tokens, or JWT access tokens. To make "logout after password change" take effect, you need a **session/token invalidation policy, a trusted source of state, and enforcement across components**.

## 1. Why can old sessions still work after changing a password?

Many systems authenticate with a password **only once**, then use sessions or tokens instead of re-checking the password on every request:

~~~text
Login with password
    |
    +-- Web session cookie S1 -----------------> Web backend
    |
    +-- OAuth refresh token RT0 ---------------> AS /token
    |       |
    |       +-- AT0, AT1, ... ------------------> Resource Server
    |
    +-- Mobile app session S2 -----------------> Mobile backend
    |
    +-- OP SSO browser session ----------------> OpenID Provider

User changes password:
    password_hash: H_old -> H_new

Without revoke/check logic:
    S1/S2 may stay active
    RT0 can still mint new ATs
    AT0/AT1 can keep calling APIs until exp
    OP SSO session can keep working
~~~

This is not necessarily a **bug in the password-change function**; it is a consequence of how issued credentials work. Yet if a product promises **"changing your password logs out old devices"** while only updating the hash, that security claim is **untrue in practice**.

### Three distinct levels of action

| Level | Effect | Unresolved gap |
|---|---|---|
| **Change password** | Old password can no longer authenticate new logins | Existing sessions/RT/AT |
| **Revoke sessions and refresh tokens** | Stops old sessions and grants/families from minting new ATs | Issued ATs if RS validates offline |
| **Block circulating access tokens at RS** | Blocks API requests using ATs within revocation scope | Needs introspection/denylist/version/events or waiting for `exp` |

Do not collapse these levels into a `password_changed=true` flag without designing **who checks the flag and when**.

## 2. Distinguishing password change vs. password reset

The two flows usually carry **different trust levels**:

| Case | What has the user proved? | Logout policy to consider |
|---|---|---|
| **Change password** inside authenticated session, entering current password | Proves knowledge of old password; still evaluate authentication freshness and session risk | Revoke **other sessions**; keep current session **only if** recently reauthenticated/stepped up and policy allows |
| **Change password** in a long-lived cookie-only session | Only holds a potentially hijacked session cookie | **Require reauthentication** (current password/MFA/passkey per config) before changing |
| **Forgot password / recovery reset** via email/link/OTP | Proves control of recovery channel at its assurance level, not necessarily control over old sessions | Typically revoke **all existing sessions/refresh tokens**, require fresh login |
| **Admin-enforced reset / suspected account takeover** | Security/incident event | Broader revocation: sessions, refresh-token families, linked ATs, review linked devices and OP/IdP |
| **Password updated at an external IdP** | RP may not detect event directly without signals | Needs IdP/session events or session checks; never guess |

**There is no universal OAuth/OIDC rule forcing every service to "log out all devices" after *every* password change.** This is a **product security policy**, tailored to system sensitivity, account context, and user expectations. However, for **recovery resets or suspected compromises**, keeping old sessions alive generally defeats account recovery.

### Safe behavior for sensitive products

- Voluntary password change: **reauthenticate**, revoke other sessions, enforce strong verification to retain the current session, and offer a "log out everywhere" option.
- Forgot-password reset or suspected compromise: **revoke all old sessions**, start a fresh authenticated session (plus MFA/step-up when needed).
- Every rule must be **documented as testable behavior**, not just a UI message reading "Password updated".

## 3. Trust model: components that must be affected

~~~mermaid
flowchart LR
    U["User changes password"]
    APP["Account / Identity service"]
    DB[("User credential + auth epoch")]
    SES[("Web / mobile session store")]
    AS["OAuth Authorization Server"]
    RT[("Refresh-token family store")]
    OUTBOX[("Revocation event outbox")]
    RS["Resource Servers"]
    OP["OIDC Provider / SSO"]
    RP["OIDC Relying Parties"]

    U -->|"Reauthenticate + change"| APP
    APP -->|"Update password hash + bump epoch"| DB
    APP -->|"Revoke scoped sessions"| SES
    APP -->|"Revoke family/grants"| AS
    AS --> RT
    APP -->|"Publish commit-aware events"| OUTBOX
    OUTBOX -->|"Invalidate denylist/cache"| RS
    APP -.->|"If same owner/integrated"| OP
    OP -.->|"Back-channel logout when applicable"| RP
~~~

Dashed lines represent **architecture-dependent integrations**; an RP updating passwords in its own database cannot automatically control external OPs or third-party clients.

### Division of responsibilities

- **Account/Identity service:** verifies the user, updates the hash, emits security events, and determines session scope.
- **Session service/BFF:** invalidates session IDs/cookies or checks versions on every protected request.
- **Authorization Server:** rejects revoked refresh-token families/grants and stops issuing new tokens from old credentials.
- **Resource Server:** checks access tokens, issuer, audience, scope, expiry, and **revocation/epoch** if pre-`exp` blocking is required.
- **OP/SSO/RPs:** handle logout/reauthentication via OIDC mechanisms when integrated and configured properly.
- **User-facing app:** communicates the real logout scope, clears local tokens/cookies, and guides re-login.

## 4. Session cookies, access tokens, refresh tokens, and ID tokens differ

| Credential | Where is it used? | What must happen after password change? |
|---|---|---|
| **Session cookie** | Browser → app/RP/BFF | Revoke session server-side or force reauthentication; clear cookie on current browser |
| **JWT access token** | Client → audience-matching RS | Bound by TTL or proactively revoke via denylist/epoch introspection if required |
| **Opaque access token** | Client → RS; RS introspects | AS flips `active:false` per policy once token/grant revoked; manage caches |
| **Refresh token** | Client → AS token endpoint | Revoke grant/family, stop rotating/refreshing from old sessions |
| **OIDC ID token** | OP → RP to verify authentication | Never use as API token; RP sessions created from ID token follow logout policy |
| **Authorization code / PKCE verifier** | Pending authorization flow | Cancel pending flows tied to old sessions; disallow finishing login from untrusted context |
| **Device code / user code** | Pending Device Grant | Cancel pending device authorizations where appropriate; block approval/issuance from old context |

A **JWT with a valid signature** can still be a business-revoked access token; an RS verifying signatures offline **cannot automatically know** the new state. A **refresh token** deleted from the current device **does not guarantee** an attacker's copy won't work; the AS must revoke it server-side.

## 5. Scope policy: current, other sessions, or all?

Suppose the user has:

~~~text
Account U42
├── Chrome browser device A    session S-A, RT family F-A
├── Mobile iOS device B        session S-B, RT family F-B
├── Firefox browser device C   session S-C, RT family F-C
└── Third-party OAuth client D grant G-D, RT family F-D
~~~

Options include:

| Policy | After successful password change | When appropriate |
|---|---|---|
| **KEEP_CURRENT_REVOKE_OTHERS** | Keep S-A after strong reauth/session ID rotation, revoke S-B/S-C and linked families; G-D per policy | Smooth UX for voluntary password changes |
| **REVOKE_ALL** | Revoke S-A/S-B/S-C and scoped families/grants, force new login | Recovery resets, suspected compromise, sensitive products |
| **REVOKE_ALL_AND_CONNECTED_GRANTS** | As above, plus revocable third-party grants | Broad token-exposure risk or user choosing to revoke all apps |
| **RISK_BASED** | Scope based on incident/risk and fresh auth conditions | Must be auditable and never downgrade under high risk |

**Never conflate "all devices" with "all OAuth apps/consents"** without informing the user. Revoking third-party grants can unexpectedly break integrations; yet during account takeover incidents, broad revocation may be vital.

### Is the current session truly safer?

If an attacker already holds the **current session cookie**, keeping it merely because the user entered a new password can let the attacker stay logged in. To keep the current session safely:

1. Re-verify the user with an **appropriate method** before the change.
2. Consider **step-up MFA/passkey** and evaluate device/risk signals.
3. **Rotate the session identifier** after the security event to curb session fixation.
4. Bind the refreshed session to the **new credential epoch** and never automatically elevate old tokens/sessions.

## 6. The password-change step must be secure before logout

**Logout does not fix vulnerabilities in the password-change endpoint.** The change endpoint must prevent CSRF, session hijacking, and account enumeration before updating the hash.

### For logged-in user password changes

- Identify the user from the **authenticated session**, never taking `user_id` from the request body to target another account.
- Enforce **recent authentication/reauthentication** for sensitive actions—e.g., current password or passkey/MFA per policy.
- If verifying the **current password**, compare using a secure password hashing scheme (Argon2id, scrypt, or current supported algorithm), **never plaintext comparison**.
- Apply sound password policies/denylists without pointless forced periodic rotations, and never log old/new passwords.
- Use POST with CSRF protection for cookie-based browser sessions; bearer-based APIs must defend against XSS/token theft and related risks.
- Apply rate limiting, anti-automation, safe telemetry, and anomaly alerts.
- Report success **only after the hash and session/token revocation policy have committed or been guaranteed per contract**.

### For forgot-password / reset

- Use **short-lived, high-entropy, single-use** recovery tokens stored securely and accepted only via official endpoints.
- Do not let weak email/phone recovery automatically bypass controls for high-assurance profiles.
- After reset, **do not auto-login to a high-assurance session** absent equivalent authentication checks; normally require a fresh login.
- Prevent reset links from leaking in logs/referrers, and always invalidate used reset tokens.
- Enforce old-session revocation policy by risk, rather than merely swapping the password hash.

**Passwordless/federated accounts:** if the app does not own the password, never build a "change password at RP" screen promising OP session revocation. Only the IdP/OP controlling the source credential can change it; the RP must rely on designed signals/integrations.

## 7. Observable Change Password → Logout sequence

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User on browser A
    participant B as Web / BFF
    participant ID as Identity Service
    participant DB as Credential DB
    participant S as Session Store
    participant AS as Authorization Server
    participant RS as Resource Server

    U->>B: POST /account/password (reauth + CSRF)
    B->>ID: Verify current principal + recent auth
    ID->>DB: Verify expected credential epoch + update hash
    ID->>DB: Bump auth_epoch; commit security state
    ID->>S: Revoke sessions within policy scope
    ID->>AS: Revoke related refresh-token families/grants
    ID-->>B: Completed / session action per policy
    B-->>U: Notify password changed + logout status
    Note over S,AS: Mutations need transactions/compensation + epoch gating
    U->>B: Request using old session B
    B->>S: Check revoked/epoch
    S-->>B: REJECT
    B-->>U: 401 / require re-login
    U->>RS: Request using old access JWT
    RS->>RS: Signature, expiry, epoch/denylist if applicable
    RS-->>U: 401 if revocation visible; offline JWT may survive until exp
~~~

The diagram depicts the **business objective**, not promising a single distributed SQL transaction spanning all systems. With Identity DB, session store, AS, and RS on separate services, define a **source of truth and consistency rules**: epoch/version gating, outboxes/invalidation, reliable retries, and fail-closed enforcement.

## 8. Auth epoch / session version: how old sessions are blocked

A common technique tracks the account's authentication state version:

~~~text
users:
  user_id             = U42
  password_hash       = ...
  auth_epoch          = 12
  password_changed_at = ...

sessions:
  session_id          = S-A
  user_id             = U42
  issued_auth_epoch   = 12
  revoked_at          = null

password change:
  users.auth_epoch = 13

next request using old S-A:
  session.issued_auth_epoch == 12
  user.auth_epoch == 13
  => REJECT, even if session cookie still exists
~~~

**`auth_epoch` is an internal design variable**, not a mandatory claim in OIDC, RFC 6749, or RFC 9068. Systems also call it `token_version`, `security_stamp`, `password_changed_at`, or `not_before_for_user`. The idea is **a shared marker rejecting credentials issued before a security event**.

### Why is an epoch better than only deleting session rows?

If a request starts before revocation finishes, it may have read the session from a cache. Checking the epoch **against a sufficiently fresh source** lets the server reject the old session even if the row hasn't been deleted yet.

However:

- **Stale epoch caches** can still create an acceptance window.
- An RS validating JWTs offline **does not automatically see the new epoch**.
- When keeping the current session is allowed, never simply increment the old session's `issued_auth_epoch` **without reauthentication/session ID rotation**.
- **A request authorized before the epoch bumped** may still be in flight; there is no magic undo for already-committed side effects.
- Version checks must occur **at authn/authz checks close enough to action execution**, especially for sensitive mutations.

### Which entities should have epochs?

You can separate:

- **`credential_epoch`** on the account: all credentials issued prior to the event must re-verify.
- **`session_epoch`** per session/device: logs out one device without affecting others.
- **`grant_version`** on authorization grants: revokes one app or refresh family.
- **`policy_version`** at the RS: tracks permission/scope/object policy updates.

More versions aren't automatically better; define **where each is incremented, compared, commit-ordered, and cached**.

## 9. PostgreSQL: updating the hash and emitting revocation events

Suggested model supporting **REVOKE_ALL**. The snippet below is **PostgreSQL SQL pseudocode**, not a complete production migration/transaction with all constraints:

~~~sql
-- Assumes app already reauthenticated and verified password policy.
-- :new_hash was computed by app using a trusted password hasher.
-- :expected_epoch was read from auth snapshot and checked under lock.
BEGIN;

SELECT credential_epoch
FROM user_accounts
WHERE user_id = :trusted_user_id
FOR UPDATE;

-- If epoch != :expected_epoch, rollback and require re-checking state
-- / re-running authentication rather than blindly overwriting.
UPDATE user_accounts
SET password_hash = :new_hash,
    credential_epoch = credential_epoch + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE user_id = :trusted_user_id
  AND credential_epoch = :expected_epoch
RETURNING credential_epoch;

-- Require exactly 1 row; otherwise ROLLBACK.
UPDATE app_sessions
SET revoked_at = CURRENT_TIMESTAMP,
    revoke_reason = 'PASSWORD_CHANGED'
WHERE user_id = :trusted_user_id
  AND revoked_at IS NULL;

UPDATE refresh_families
SET status = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    revoke_reason = 'PASSWORD_CHANGED'
WHERE user_id = :trusted_user_id
  AND status = 'ACTIVE';

INSERT INTO security_outbox
    (event_id, user_id, event_type, created_at)
VALUES
    (:event_uuid, :trusted_user_id,
     'AUTH_CREDENTIAL_EPOCH_CHANGED', CURRENT_TIMESTAMP);

COMMIT;

-- Worker delivers durable outbox event post-commit,
-- updating RS caches/denylists and connected systems.
~~~

**Limitations of the example:**

1. This transaction only guarantees atomicity if **the tables actually live in the same database/transaction**; external AS/RS need **events/outboxes/retries or synchronous designed APIs**.
2. **Never send token/session success responses before commit.**
3. User ID must come from the **verified principal**, never directly from the HTTP body.
4. Design reauthentication and hash computation so they do not **hold DB locks across slow Argon2/scrypt hashing**; verify beforehand and re-check epoch/CAS under lock.
5. Every flow **creating sessions or issuing refresh tokens** must also record the **exact epoch and check the source of truth** so old-epoch sessions aren't created after password change commits.
6. If keeping the current session, use a **separate transition** creating a new session or rotating ID after strong reauth; do not run the `REVOKE_ALL` query above.
7. User sessions/refresh families may span multiple datastores: define **failure/retry** and epoch gating to close unintended issuance windows.
8. Error paths must roll back without emitting a "password changed" event.

## 10. Race condition: password change racing with refresh tokens

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Mobile / attacker
    participant AS as Authorization Server
    participant DB as Credential + grant state
    participant Web as Password-change service

    App->>AS: Refresh RT7 (epoch 12)
    Web->>DB: Change password, bump epoch 12->13
    DB-->>Web: Commit epoch 13
    Web->>AS: Revoke refresh family F7
    AS->>DB: Read family epoch/grant state
    DB-->>AS: Epoch mismatch or REVOKED
    AS-->>App: invalid_grant, no new RT/AT issued
~~~

**Challenge:** if a refresh token request starts **before** the password change commits, commit ordering and consistency decide whether it succeeds. For clear guarantees:

- Refresh and password-change paths **must agree on the same credential/grant epoch or state lock**.
- If refresh commits before password change, the newly issued token carries the old epoch and **must be blocked by subsequent revocation/policy checks**.
- If refresh checks the epoch **after** password change commits, the stale request must be rejected.
- If refresh mints a new RT in another region from a stale cache, you need **strong consistency, home-region routing, or fencing/versioning**.
- Revocation events must be **idempotent**; reprocessing the same event must never spawn new families or bump versions endlessly.

### Do not rely solely on "delete all existing RTs"

When password change runs `UPDATE refresh_families ... REVOKED`, a concurrent refresh request could create a family/token **after** that update if there is no shared epoch/binding. This is an **issuance-vs-revocation race**. Enforcing "every token/session carries an epoch verified at AS/RS" blocks old-epoch credentials, provided **all issuance paths** check the epoch consistently.

## 11. Java 17: policy deciding logout after password change

Standard-JDK Java snippet illustrating a **decision model**; it does not update the password DB, call an AS, or replace Spring Security. Its goal is **expressing policy explicitly** for testing.

~~~java
import java.util.Objects;

public final class PasswordChangeLogoutPolicy {
    public enum EventType {
        SELF_SERVICE_CHANGE,
        RECOVERY_RESET,
        ADMIN_FORCED_RESET,
        SUSPECTED_COMPROMISE
    }

    public enum SessionAction {
        KEEP_REAUTHENTICATED_CURRENT_REVOKE_OTHERS,
        REVOKE_ALL
    }

    public record Context(
            EventType event,
            boolean recentStrongReauthentication,
            boolean knownCurrentSession,
            boolean highRisk
    ) {
        public Context {
            Objects.requireNonNull(event);
        }
    }

    public record Decision(
            SessionAction sessionAction,
            boolean revokeRefreshFamilies,
            boolean requireNewLogin,
            boolean triggerSecurityNotification
    ) {}

    public static Decision decide(Context c) {
        boolean recoveryOrIncident =
                c.event() == EventType.RECOVERY_RESET
                || c.event() == EventType.ADMIN_FORCED_RESET
                || c.event() == EventType.SUSPECTED_COMPROMISE;

        if (recoveryOrIncident || c.highRisk()
                || !c.recentStrongReauthentication()
                || !c.knownCurrentSession()) {
            return new Decision(
                    SessionAction.REVOKE_ALL,
                    true,
                    true,
                    true
            );
        }

        // Only applies if the current session was recently reauthenticated.
        return new Decision(
                SessionAction.KEEP_REAUTHENTICATED_CURRENT_REVOKE_OTHERS,
                true,  // Revoke old families; issue new under new epoch.
                false, // Current session can continue AFTER rotate/rebind.
                true
        );
    }

    public static void main(String[] args) {
        System.out.println(decide(new Context(
                EventType.SELF_SERVICE_CHANGE, true, true, false
        )));
        System.out.println(decide(new Context(
                EventType.RECOVERY_RESET, false, false, true
        )));
    }

    private PasswordChangeLogoutPolicy() {}
}
~~~

**Never accept `recentStrongReauthentication` or `highRisk` from user-supplied booleans**. Those signals must be evaluated by trusted authentication/risk subsystems from session and security events. `revokeRefreshFamilies=true` on the keep-current branch means **old families** are revoked; if the current session needs continued API access, the backend must issue **new credentials/sessions under the new epoch** via an authenticated flow, never reviving revoked RTs.

### Policy test cases

- `RECOVERY_RESET` always returns `REVOKE_ALL` in the sample policy.
- `SELF_SERVICE_CHANGE` only returns `KEEP_CURRENT` with fresh reauthentication, a verified current session, and low risk.
- If the current session is suspected compromised, `REVOKE_ALL` even if the user logged in recently.
- Never allow client requests to override policy outcomes with `keepAllSessions=true`.

## 12. Practical session invalidation in web backends

Clearing the cookie in browser A **does not log out browser B**. The system must:

1. Mark sessions **REVOKED** in a trusted session repository or bump a credential/session epoch checked per request.
2. If policy retains the current session, **rotate the session ID** and create a context under the new epoch after recent authentication.
3. If policy is `REVOKE_ALL`, invalidate the current session too, clear the cookie in the responding browser, and require a fresh login.
4. For other browsers, you cannot push `Set-Cookie` directly to offline browsers; **server-side session revocation** renders old cookies useless when presented later.
5. With sticky sessions, Redis/shared session stores, or multiple app instances, every instance must see the same revocation status.

Illustrative HTTP response forcing the current browser to log out:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0

{
  "password_changed": true,
  "session_action": "REAUTHENTICATION_REQUIRED"
}
~~~

**`Set-Cookie` does not revoke other sessions.** Cookie name/domain/path must match actual configuration. The `__Host-` prefix carries specific rules (Secure, Path=/, no Domain); the cookie above is illustrative. Success responses must be sent **after** server-side state commits safely.

### What does Spring Security servlet require?

With Spring Security/Spring Session:

- Use a session repository or `SessionRegistry` suitable for your deployment to revoke session IDs by account; **an in-memory registry in one JVM is insufficient for a cluster**.
- For current-session logout, `SecurityContextLogoutHandler` clears the security context and invalidates `HttpSession`; it **does not automatically revoke RT families at the AS**.
- For session versioning, add a filter/authorization hook reading the **trusted auth epoch** and comparing it to the principal/session epoch; do not check only once at login.
- Password change does not automatically make the framework log out all devices. Orchestration per policy is required.
- Configure session fixation protection, CSRF, logout responses, and transactional event delivery per your framework version.

**Sample configurations do not replace verifying the exact revocation actions of your system.**

## 13. Refresh-token families: revoking the right authorization chain

When an app uses refresh-token rotation:

~~~text
Grant G-A, device A:
    RT0 -> RT1 -> RT2 (current tip)

Password change / reset with policy revoking G-A:
    family G-A status = REVOKED
    RT2 cannot exchange for a new access token
    Already USED RT0/RT1 remain rejected

Next refresh attempt:
    POST /token refresh_token=RT2
    => invalid_grant (or error per AS profile)
~~~

**Do not merely revoke RT0 or delete RTs from local storage**. The AS must know the **family/grant** is revoked and block the active tip from rotating further.

### When multiple families exist

- Logout this device: can revoke only the family tied to that session/device.
- High-risk password reset: normally needs revoking **all families inside the security scope**.
- Voluntary password change with `KEEP_CURRENT`: revoke old families, create a new family after recent authentication if policy permits.
- Third-party OAuth clients: distinguish **existing user sessions** from **third-party client consent/grants**, communicating revocation scope clearly.

Never assume **every `invalid_grant` is a reuse attack**. After password change, `invalid_grant` can result from **policy-triggered revocation**; audits should record reason `PASSWORD_CHANGED` rather than falsely blaming an attacker.

### Interaction with refresh token rotation

If an app tries refreshing an already-revoked RT, the AS rejects it. If a duplicate refresh of a USED token happens concurrently, the AS may trigger reuse detection; a family already revoked for password change should be handled idempotently without spamming alerts or accidentally revoking unrelated families.

## 14. RFC 7009: token revocation endpoint is not "log out everywhere"

OAuth Token Revocation (RFC 7009) lets authorized clients ask the AS to invalidate a token:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>

token=<REFRESH_TOKEN>&token_type_hint=refresh_token
~~~

**Key semantics:**

- Request must use HTTPS and client authentication/authorization per registration.
- `token_type_hint` is only a **hint**, not proof of credential type.
- `HTTP 200` may be returned even for non-existent/invalid tokens, preventing token enumeration.
- When revoking a **refresh token** and the AS supports access token revocation, RFC 7009 **SHOULD** invalidate access tokens tied to the same authorization grant.
- When revoking an **access token**, the AS **MAY** revoke related refresh tokens.
- **There are no standard RFC 7009 `logout_all_devices=true` or `revoke_family=true` parameters**.

On password change/reset, the Identity Service/AS may need an **admin/internal privileged grant-revocation API** or source-of-truth update to revoke **multiple families**. Calling `/revoke` for **one RT** does not prove all devices logged out; understand your provider's contract.

## 15. Issued access tokens: offline JWT is a major limitation

Suppose the mobile RT family was revoked at **10:05**, yet access JWT `AT-42` signed at **10:00** has `exp=10:10`. Orders API verifies JWT signature, `iss`, `aud`, `scope`, and `exp` offline.

~~~text
10:00  AS issues AT-42 and RT-family F42
10:05  User resets password; AS revokes F42
10:06  Client calls Orders API with AT-42
       JWT signature is still valid
       JWT has not hit exp
       RS does not look up revocation/credential epoch
       => AT-42 may still be accepted
10:10  AT-42 expires
       => RS must reject
~~~

**Never promise "all API access stops immediately after password change"** if APIs rely on offline JWTs without revocation signals/denylists/epoch checks.

### Strategies for RSs to block access tokens early

| AT architecture | Blocking speed after password change | Trade-off |
|---|---|---|
| **Opaque AT + per-request introspection** | AS can return `active:false` as soon as policy revoke commits | AS dependency, latency, fail-closed risk |
| **Introspection + cache** | Blocked once cache expires or invalidation signal arrives | Stale cached `active:true` window |
| **Offline JWT, short TTL** | Guaranteed only at `exp` unless supplemented | Fewer dependencies, not immediate revoke |
| **JWT + `auth_epoch`/version check at RS** | Blocked once RS sees new epoch/queries source of truth | Extra consistency/reads/caching |
| **JWT + grant/family denylist** | RS checks revoked token `jti`/grant ref | Needs denylist retention and propagation |
| **Revocation events to RS caches** | Blocked after reliable delivery/invalidation | Must handle lost events, ordering, retries |

For ultra-sensitive resources, enforce **short or zero caching** or state checks close to request time; publish your **revocation visibility SLA** and test it in reality. JWT signature verification **must never be skipped** just because the RS added epoch/denylist checks.

## 16. Epoch in JWTs: a marker does not self-revoke if the RS ignores it

A system may embed `cred_ver` (private claim) in access tokens:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900,
  "cred_ver": 12
}
~~~

**The JSON above is an illustrative payload, not a signed JWT.** `cred_ver` is not a standard required claim in RFC 7519/9068. Add it only if AS/RS share the contract and the RS validates signatures/usage properly.

### Decision at the RS

~~~text
1. Verify JWT signature, allowed alg, typ/profile, iss, aud, exp/nbf.
2. Require token purpose = access_token.
3. Read token.cred_ver (if mandatory in contract).
4. Fetch trusted currentCredentialEpoch(user_id, issuer) = 13.
5. Compare:
       token.cred_ver = 12
       currentCredentialEpoch = 13
       => Reject.
6. If versions match:
       check scope, tenant, object permissions, sender proof.
~~~

**Never accept `currentCredentialEpoch` from client-supplied HTTP headers.** The RS needs a trusted source from the AS/identity service or a cache with tight invalidation/TTL. Caching the current epoch at 12 for too long lets old tokens slip through.

### Can `password_changed_at` replace an epoch?

You can compare `password_changed_at` against token/session `iat`, yet must handle **timestamp resolution, clock skew, equality boundaries, batch issuance, same-second events, and distributed clocks**. **Monotonic integer epochs/versions** are generally cleaner to compare and audit, while still requiring consistency management.

## 17. Opaque tokens, introspection, and `active=false` responses

With opaque access tokens, the RS usually queries the AS via RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

If the AS revoked the token/grant on password change:

~~~json
{
  "active": false
}
~~~

For an active token the RS is permitted to introspect:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "exp": 1800000900,
  "sub": "user-42"
}
~~~

**`active:false`** may indicate revoked, expired, unknown, or unauthorized inspection; keep this response minimal. **`active:true` does not automatically authorize objects**: the RS must still check purpose, issuer, audience, scope, `exp`, and object/tenant ACLs.

When the AS is unreachable/returns 5xx or RS client credentials fail, the RS lacks a trusted verdict and must **fail closed**, never turning network errors into `active:true`. If the RS caches introspection, password changes are not necessarily visible immediately—it depends on **TTL/invalidation**.

## 18. OIDC/SAML/SSO: changing password in one place does not log out every RP

In federated systems, at least three session tiers exist:

~~~text
Identity Provider / OpenID Provider
  OP SSO session (browser IdP cookie)
        |
        +-- RP-A local session (orders-web)
        |
        +-- RP-B local session (billing-web)
        |
        +-- Native client local state + OAuth tokens
~~~

If the user changes their password at the **OP**, RPs may **keep their local sessions** until they receive a logout event or hit expiry/policy. If the user changes a local password only inside **RP-A**, OP and RP-B **do not automatically know**.

### Relevant OIDC mechanisms

| Mechanism | Who initiates/receives? | What it solves | What it does not auto-solve |
|---|---|---|---|
| **RP-Initiated Logout** | RP sends browser to supported OP end-session endpoint | Requests ending OP session per profile | Does not automatically revoke all OAuth RT/ATs |
| **OIDC Back-Channel Logout** | OP sends **signed Logout Token** to registered RP | RP invalidates matching local sessions per `sid`/`sub` and policy | Does not automatically make every RS block JWT ATs |
| **OIDC Front-Channel Logout** | OP uses browser to send logout to RPs | Can reach sessions while user agent is active | Subject to browser/privacy/cookie restrictions; never sole security signal |
| **OP Global Session Policy** | OP/IdP post password change | Ends SSO sessions/emits events per config | Does not replace RP local sessions if RP ignores it |
| **OAuth Revocation / AS grant policy** | AS/client/internal security service | Invalidates RT families/grants/ATs per AS policy | Does not send `Set-Cookie` to delete RP cookies |

**Never treat `end_session_endpoint` as a "revoke all user refresh tokens" button**; logout profiles and token revocation are distinct concepts.

### Back-Channel Logout Token security

A Logout Token is a **logout event notification JWT**, not an access token or ID token. The RP must verify signature, `iss`, `aud`, `iat`, `jti`, `events`, and `sid`/`sub` per spec, enforcing the rule that `nonce` must not appear. Never simply parse JSON and delete any attacker-supplied session ID.

If the OP sends a logout event with an `sid`, the RP must locate the **exact matching OP/subject/issuer session**. If an event cannot reach an offline RP, retry/reconciliation/expiry policies are needed. **Back-channel logout does not replace checking auth epochs on API tokens**.

## 19. Cancelling pending transactions and preventing "re-login from old flows"

Right after a password change/recovery reset, the following may still be in flight:

- Pending Authorization Code + PKCE awaiting callback.
- OIDC authorization request from another RP waiting for user approval.
- Device Authorization Grant with pending `device_code`/`user_code`.
- Old unexpired password reset links or MFA/recovery challenges.
- OAuth consent/grant requests started under the old OP session.

If policy demands **revoking all old sessions**, decide whether these pending flows can finish **after** the password change:

1. Bind authorization transactions to the **auth epoch/session context** at start.
2. When the AS issues tokens or processes callbacks, check **source-of-truth state** and **recent authentication** per policy.
3. If the session is revoked/old-epoch, **never use old codes/PKCE verifiers** to bypass fresh login; fail/restart the flow cleanly.
4. Cancel pending device authorizations where appropriate; device codes must not convert into RTs.
5. Invalidate used recovery links/challenges or those rendered obsolete by password change.
6. With OIDC, RPs check `state`, `nonce`, issuer, ID token, and freshness (`auth_time`/`max_age` if required by policy).

**An Authorization code validly issued before a password change** must not be exchanged by the token endpoint afterward if policy dictates stopping all old sessions; the AS needs state/epoch checks at code exchange too.

## 20. Commit ordering, outboxes, and effective "logout"

Because Identity DB, AS, session store, and RS can live in separate services, no single SQL statement safely covers everything.

~~~mermaid
flowchart TD
    A["Validate reauthentication + password policy"] --> B["Update password hash + bump auth epoch"]
    B --> C["Commit credential + durable revoke intent"]
    C --> D["Revoke sessions / RT family at source of truth"]
    C --> E["Outbox event to integrated AS/RS/OP"]
    D --> F["Reject old sessions and refresh requests"]
    E --> G["Invalidate RS denylist/epoch cache"]
    F --> H{"Security state satisfies policy before reporting success?"}
    G --> H
    H -->|"Yes"| OK["Response success + clear/rotate current session"]
    H -->|"Not yet"| W["Fail closed for old credentials; retry/reconcile and report true status"]
~~~

### Why is a source of truth needed?

If updating the password succeeds while family revocation at the AS fails, the client **cannot claim all devices were logged out immediately**. A practical design can:

- Commit **credential epoch + durable security event** together at the source of truth.
- **Require all related sessions/refreshes/token issuances to check the epoch** before serving, even if event fan-out lags.
- Mark **`PENDING_REVOCATION`** and retry idempotently; state user-facing guarantees truthfully.
- Monitor event delivery, cache invalidation, retry exhaustion, and security SLAs.
- For high-assurance systems, put source-of-truth auth decisions on the critical path or use an equivalent fencing mechanism.

**Never** treat successfully enqueueing a message queue event as proof that all RS/AS instances applied the change. For completely offline JWT RSs, disclose the **remaining `exp` validity window** when no other channel exists.

## 21. Clear HTTP responses and UX

### After successful password change, keeping current session

~~~json
{
  "password_changed": true,
  "session_action": "CURRENT_REAUTHENTICATED_SESSION_RETAINED",
  "other_sessions_revoked": true,
  "refresh_token_policy": "OLD_FAMILIES_REVOKED",
  "access_token_revocation": "PROVIDER_POLICY_APPLIES"
}
~~~

Return these fields **only when the backend truly knows the policy/action completed or has well-defined statuses**. Never expose session IDs, token values, internal admin endpoints, or unnecessary device locations.

### After password reset, forcing re-login

~~~json
{
  "password_changed": true,
  "session_action": "REAUTHENTICATION_REQUIRED",
  "other_sessions_revoked": true,
  "message": "Your password has been updated. Please sign in again."
}
~~~

Avoid:

- Returning **200 success** without actually revoking RTs or checking epochs.
- Forcing the user to log back in while **a stolen RT copy** can still refresh.
- Displaying "Logged out on all devices immediately" when offline JWTs survive until `exp`.
- Emailing or push-notifying the new password automatically.
- Revealing overly detailed reasons in recovery flows that facilitate account enumeration.

### Security event notifications

After password change, send an **out-of-band notification** to a verified contact channel with the timestamp and instructions to report if unintended. Never include passwords/tokens/secret reset links in notifications. If email itself may be attacker-controlled, add trustworthy monitoring and recovery controls; notifications do not replace revocation.

## 22. Case study: user changes password across two devices and a JWT API

Suppose:

- User `U42` has Chrome browser **A**, mobile **B**, and Firefox browser **C**.
- Initial credential epoch = **12**.
- AS-issued Access JWT has a **10-minute** TTL.
- Product policy after **self-service change** is **KEEP_CURRENT_REVOKE_OTHERS** only when A just reauthenticated strongly.
- Orders API uses offline JWTs yet receives **denylist/epoch events** with operational lag (not instant guarantee).

### Hypothetical timeline

| UTC | Event | Consequence |
|---|---|---|
| **10:00:00** | B holds access token AT-B, `exp=10:10`, `cred_ver=12` | B can call API before event |
| **10:03:00** | A reauthenticates and submits password change | Backend verifies principal and risk |
| **10:03:01** | DB commits new hash + epoch **13** | Old hash rejected on new logins |
| **10:03:02** | AS/session service revokes old sessions/families; creates new session for A per policy | B/C cannot refresh and old session cookies rejected |
| **10:03:04** | B sends old RT to `/token` | AS returns `invalid_grant` |
| **10:03:05** | B sends AT-B to offline-JWT Orders API | **May still succeed if RS hasn't learned revocation yet** |
| **10:03:20** | RS receives denylist/epoch event for U42 | AT-B blocked once RS enforces event/epoch |
| **10:10:00** | AT-B hits `exp` | Offline JWT must be rejected even without event |

10:03:20 is an **illustrative delay**, not an OAuth guarantee. If the system only verifies JWTs offline, AT-B **can remain accepted until 10:10:00**.

### Three security variants

**A. User changes password voluntarily and A reauthenticated:** if permitted by product, A gets a **new session under epoch 13**; B/C are revoked.

**B. User forgets password and resets via recovery:** **REVOKE_ALL** policy rejects A/B/C without auto-issuing a session solely from clicking the reset link.

**C. Attacker already stole RT-B:** clearing storage on B alone is insufficient; AS must revoke family B and scoped grants; RS needs a policy for issued ATs, and incident scope may expand to other devices.

## 23. Logging, auditing, and privacy after password change

Security event history must suffice for investigations without storing credentials.

Safe event example:

~~~json
{
  "event_type": "auth.password.changed",
  "occurred_at": "2026-11-23T10:03:01Z",
  "account_ref": "user-pseudo-42",
  "actor_category": "END_USER_REAUTHENTICATED",
  "event_kind": "SELF_SERVICE_CHANGE",
  "credential_epoch_before": 12,
  "credential_epoch_after": 13,
  "session_policy": "KEEP_CURRENT_REVOKE_OTHERS",
  "refresh_family_revocation": "COMPLETED",
  "access_token_policy": "EVENTUAL_EPOCH_INVALIDATION",
  "correlation_ref": "sec-event-pseudo-91",
  "password_logged": false
}
~~~

`password_logged=false` is an illustrative field; it **does not guarantee** all reverse proxies, APM, tracing, and crash reporting actually redact secrets.

**Never log:**

- Old/new passwords, password reset tokens, OTPs, recovery codes, hash+salt/pepper, bearer/refresh tokens.
- Session cookie IDs, HTTP `Authorization` headers, token endpoint request bodies, full reset URLs.
- Unnecessary location/device/IP info; when used for incidents, enforce proper access control/retention.
- Uncontrolled `jti` or family references if usable to track users outside permitted scope.

**Measure:** revoked session/family counts, requests rejected for old epochs, AS `invalid_grant` post-event, ATs accepted by RS during propagation windows, outbox retry failures, revocation completion times, and user reauthentication success/fail.

## 24. Test matrix for logout after password change

| Test | Action | Expected result |
|---|---|---|
| **T1 — Reauth required** | Old session changes password without recent auth | Requires step-up/reauth before update |
| **T2 — Wrong current password** | User enters wrong current password | Does not update hash/epoch, emits no success event |
| **T3 — Cross-user IDOR** | Body specifies another person's `user_id` | Server acts only on verified principal |
| **T4 — CSRF** | Cross-site POST using victim's cookies | Rejected by CSRF/session policy |
| **T5 — Password hashing** | Update password | Stores secure hash; never plaintext |
| **T6 — Password rejected** | New password fails policy | Neither revokes nor returns fake success |
| **T7 — Self-service keep current** | Recent strong reauth, low risk | Rotates/rebinds A to new epoch; revokes others per policy |
| **T8 — No recent reauth** | User tries `keep_current=true` | Policy ignores client boolean, demands reauth |
| **T9 — Recovery reset** | Recovery flow finishes | Revokes all existing sessions/families per policy |
| **T10 — Admin forced reset** | Admin/AS triggers reset | Revokes exact security scope, forces new login |
| **T11 — Suspicious activity** | Change after suspected account takeover | Does not keep current session by default |
| **T12 — Other browser** | Browser B holds old cookie | Backend rejects old-session requests |
| **T13 — Current browser logout** | `REVOKE_ALL` | Invalidates server session and clears cookie with exact attributes |
| **T14 — Cookie-only logout** | Clears only cookie A | Test proves B stays alive without server revoke; fix design |
| **T15 — Epoch mismatch** | Session epoch=12, account epoch=13 | Rejected |
| **T16 — Epoch stale cache** | Node reads stale epoch=12 | Does not bypass policy/SLA on sensitive requests |
| **T17 — Refresh after change** | Old RT family POSTs `/token` | `invalid_grant`/denied, mints no new AT/RT |
| **T18 — Current RT family** | `KEEP_CURRENT` policy | Never reuses old RT family; new credential under new epoch |
| **T19 — Parallel refresh** | RT exchange races with password change | No old-epoch token minted past guaranteed boundary |
| **T20 — Concurrent password changes** | Two change requests with same expected epoch | At most one CAS epoch bump succeeds per workflow |
| **T21 — DB rollback** | Error inside DB transaction | Does not report "password changed" without commit |
| **T22 — Outbox delivery failure** | Queue consumer/AS unavailable | Security state fails closed, retries/reconciles, alerts |
| **T23 — Offline JWT** | Unexpired AT after family revocation | Test measures actual RS acceptance without epoch/denylist check |
| **T24 — JWT epoch check** | AT `cred_ver=12`, latest epoch=13 | RS rejects despite valid signature |
| **T25 — Opaque AT** | AS marks AT inactive after reset | RFC 7662 returns `active:false` when RS introspects |
| **T26 — Introspection cache** | Cached `active:true` pre-revoke | TTL/invalidation obeys revocation visibility SLA |
| **T27 — Wrong audience** | Billing API AT calls Orders API | Orders API rejects |
| **T28 — Refresh token as AT** | Send RT in Bearer API request | RS rejects token purpose |
| **T29 — ID token as AT** | Send ID token to API | RS rejects |
| **T30 — OIDC OP/RP separation** | Password changed at OP while RP session persists | RP logout follows integration, never assumes automatic |
| **T31 — Back-channel logout** | OP sends valid Logout Token | RP verifies signature/claims and invalidates exact session |
| **T32 — Forged Logout Token** | Attacker sends fake JWT or wrong issuer/audience | RP rejects, does not log out wrong user |
| **T33 — Third-party grants** | Policy logs out sessions only | Never silently claims third-party app grants revoked |
| **T34 — All-apps revoke** | User requests revoking all permitted apps | Revokes matching grants; audit and UX stay clear |
| **T35 — Pending PKCE callback** | Callback from flow started before epoch bump | Policy forces reauth, no bypass via old code |
| **T36 — Pending device grant** | Device code pending on reset | AS cancels/denies if within security scope |
| **T37 — Used recovery token** | Reuse old reset link | Rejected as single-use |
| **T38 — Offline client** | Mobile offline during password change | When online, server still rejects old session/RT |
| **T39 — Replayed revoke event** | Outbox event hits AS/RS twice | Idempotent, does not break new sessions |
| **T40 — Multi-region lag** | Region B receives epoch late | Does not violate policy; measure and bound propagation |
| **T41 — Object ACL** | New-epoch token lacking order permission | RS rejects object per policy |
| **T42 — User notification** | Password change succeeds | Sends out-of-band alert without secrets |
| **T43 — Log canary** | Test with fake password/token in staging | Absent from logs/APM/tracing/crash dumps |
| **T44 — Reset exception path** | Password updates yet revoke fan-out fails | Never promises instant logout if policy unmet; fail-closed/retry |
| **T45 — Security sign-out UX** | User logs back in after reset | New flow/state/nonce; old credentials not restored |
| **T46 — No false success** | System only updates hash, omits invalidation | Tests catch inaccurate "logout all" promise |
| **T47 — No leaked enumeration** | Recovery account does not exist | Message does not help attackers enumerate accounts |
| **T48 — Token expiration boundary** | `now == exp` | RS rejects; no arbitrary grace window |

**Test only using staging accounts/test credentials**; never put production passwords, RTs/ATs, reset links, or cookies into HAR files, screenshots, CI logs, or security reports.

## 25. Common misconceptions

**"Changing a password is a logout."** False. A new hash does not automatically invalidate session cookies/RTs/JWTs.

**"Clearing cookies in the current browser logs out all devices."** False. The backend must invalidate sessions on the server or enforce epoch/version gates.

**"Revoking the refresh token immediately disables JWT access tokens."** False if offline RSs only verify signatures/`exp`; introspection, denylists, epochs, or waiting for expiry are needed.

**"`password_changed_at` exists in the database so APIs automatically check it."** False. The RS must have code/policies checking it against a sufficiently fresh trusted source.

**"OIDC RP-Initiated Logout automatically revokes all OAuth tokens."** False. OP/RP session logout and RT/AT revocation have distinct responsibilities.

**"A Back-Channel Logout Token is an access token that can call APIs."** False. It is a logout event JWT verified by the RP per profile.

**"Voluntary password changes and post-compromise resets should always log out the exact same scope."** Not necessarily. Recovery/incidents typically require stronger policies.

**"If keeping the current session, no need to change the session ID."** Inadvisable. Retaining a session requires recent auth and addressing fixation/session theft per policy; rotate/rebind IDs appropriately.

**"Just broadcast an event and every RS has blocked the token."** False. Acknowledgements/retries/reconciliation are needed, or you must accept and disclose revocation delay.

**"If AS connectivity drops during token checks, just allow it so users aren't disrupted."** False for systems requiring introspection/epoch checks: failing open can accept revoked sessions.

**"Deleting the refresh token from mobile stops attackers from using a copy."** False. It must be revoked at the AS.

**"Changing a password always revokes OAuth consent for every app."** False. That is a separate grant-policy choice requiring clear scope definition and user notice.

## 26. Checklist for implementing Logout After Password Change

1. **Distinguish self-service changes, forgot-password resets, admin resets, and compromise incidents**, defining clear session/RT/AT policies for each.
2. **Require recent authentication/step-up** before sensitive actions per threat model; never trust an old cookie alone.
3. **Protect the password-change endpoint**: CSRF/session checks, strong password hashing, password policy, rate limits, and no password logging.
4. **Take the principal from trusted authentication context**, never choosing accounts via user-supplied body/query parameters.
5. **Update hash + bump credential epoch + durable revoke intent** with consistent ordering/transactions.
6. **Revoke server-side sessions** per policy; cookie deletion affects only the current browser and never replaces backend revocation.
7. **If keeping the current session**, reauthenticate, rotate the session ID, and bind the new session to the new epoch; never auto-elevate old sessions.
8. **Revoke refresh-token families/grants** within the security scope; AS rejects refreshes from old RTs past the boundary.
9. **Prevent issuance-vs-revocation races**: all session/RT/AT issuance paths check the epoch/grant source of truth.
10. **Define impact on access tokens**: offline JWTs, opaque introspection, caches, denylists, `jti`/versions, and RS enforcement.
11. **Never claim instant AT revocation** when revocation propagation delays exist or only `exp` applies.
12. **Do not conflate RP logout, OP SSO logout, and OAuth grant revocation**; use appropriate OIDC protocols when integrated.
13. **Verify Logout Tokens** when using OIDC Back-Channel Logout; block forged JWTs/replays/mix-ups.
14. **Cancel pending authorization/PKCE/device/recovery flows** per security epoch where applicable.
15. **Use durable outboxes/idempotent workers** for distributed services; enforce fail-closed or consistent protocols.
16. **Separate current/other/all sessions from third-party grants**, avoiding overly broad revocations or false promises.
17. **Notify users** of password changes/resets and real logout scope via verified channels without secrets.
18. **Allowlisted auditing**, tracking epochs, event reasons, session/family counts, and propagation latency without logging credentials.
19. **Test races/multi-device/multi-region/offline clients**, rollbacks, and outbox failures—not just the password-change happy path.
20. **Ensure RSs still verify issuer/audience/scope/token type/expiry/object permissions**, even for new-epoch tokens.
21. **Set realistic revocation visibility SLAs** and verify cache invalidation, introspection, and denylist behavior.
22. **Provide a recovery path**: once old sessions are blocked, users log in/reauthenticate through fresh flows with new states/PKCE verifiers where applicable.

**Conclusion:** **logout after password change** is a **system-wide trust state transition**, not merely swapping a password hash and clearing a cookie. A secure implementation must **prove the changer's authority**, **select the right session/grant scope**, **revoke refresh-token families**, **stop old-epoch credentials from being accepted or minted**, and **define a clear strategy for circulating access tokens**. OIDC SSO, RP local sessions, and Resource Servers do not synchronize automatically without explicit design. Test across **multiple devices, concurrent requests, network outages, and offline JWTs** before promising users "other devices have been logged out".

### Standards and references

- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, invalidation, and reauthentication.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, password change, and session attack defenses.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): recovery tokens, single-use, notifications, and post-reset sessions.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing and secret protection.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation, sender constraining, replay, and grant security.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): RT/AT revocation and cascading effects on linked tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/`inactive` at the RS.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): code/refresh token grants and client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens, `invalid_token`, and API requests.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and audience/issuer.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `auth_time`, and OIDC session authentication.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): RP asking OP to end sessions.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): Logout Token, `sid`/`sub`, and logout delivery to RPs.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): browser-based logout and execution limits.
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): current session logout with SecurityContext/HttpSession.
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session fixation/concurrency/registry.
