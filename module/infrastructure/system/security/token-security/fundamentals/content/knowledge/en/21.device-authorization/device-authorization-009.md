# Device code reuse

In the **OAuth 2.0 Device Authorization Grant (RFC 8628)**, an input-constrained or browserless device (smart TV, printer, IoT device, or CLI) can sign in by displaying a **user code** for its owner to open a separate browser and approve permissions. The device receives a secret **`device_code`** from the authorization server (AS) and uses it **repeatedly in a controlled manner** when asking the token endpoint whether the user has finished authenticating/authorizing.

So is **device code reuse** right or wrong? The answer depends on **transaction state**. While a session awaits approval, sending multiple polling requests with **the same `device_code`** is how the protocol is designed. However, once the code has been **exchanged for tokens, expired, denied, or cancelled**, continuing to use that code to obtain new tokens is disallowed. Distinguishing **valid polling**, **replay**, **reusing `user_code`**, and **device-code phishing** is essential.

The **"Device code reuse"** lesson belongs to the **Device authorization** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It links the device authorization lifecycle with OAuth 2.0/OIDC trust models, access/refresh tokens, JWT/opaque tokens, issuer, audience, scope, storage, revocation, and defenses against code/token theft or replay.

> **Core rule:** **Reusing the same `device_code` during `authorization_pending` is valid polling; reusing it after a successful exchange must not issue additional tokens.** The AS must bind the code to the transaction/client, enforce expiry and polling rate limits, and perform terminal state transitions atomically.

## 1. Placing device authorization in the right OAuth 2.0 roles

The Device Authorization Grant has four logical OAuth roles:

| Role | Example | Responsibility |
| --- | --- | --- |
| **Resource owner** | User owning the account | Uses a convenient browser to sign in and review consent |
| **OAuth client (device)** | TV/CLI/terminal device | Requests `device_code`, displays `user_code`, polls token endpoint |
| **Authorization server (AS/OP)** | Token-issuing system/OIDC Provider | Issues code pair, authenticates user, evaluates grant, issues tokens once |
| **Resource server (RS)** | Video streaming API, account management | Validates access tokens and resource access permissions |

**The device client** is usually a **public client**: embedding a client secret in firmware/apps running on user hardware does not make it confidential. However, some clients deployed in protected environments can be **confidential clients** and must authenticate per registration.

**Never equate the device with the user:** a TV without a user session is merely **requesting approval**. It holds no API privileges until the AS issues an access token and the resource server validates the token for its exact purpose.

## 2. The two codes `device_code` and `user_code` are not alike

The AS typically issues two values corresponding to **one authorization session**:

| Field | Who holds/uses it? | Purpose | Sensitivity level |
| --- | --- | --- | --- |
| **`device_code`** | Device client; sent to **token endpoint** | Identifies transaction when polling/exchanging for tokens | **Secret credential**; never display, never log |
| **`user_code`** | Shown to user; entered at **verification URI** | Locates transaction the user wants to approve | Can be displayed, yet needs anti-guessing/phishing protection |
| **`verification_uri`** | User opens on second device | AS page authenticating user and accepting user code | Must be a trusted AS origin |
| **`verification_uri_complete`** | Full link/QR if AS supports | Helps skip manual code entry | Does not replace auth/consent; must consider phishing |
| **`expires_in`** | Client and AS | Limits transaction duration | Not extended by polling |
| **`interval`** | Device client | Minimum spacing between polls | Must honor; can increase on `slow_down` |

**Never use `user_code` to call the token endpoint** in place of `device_code`. Conversely, never give `device_code` to users to type into a browser. Separating the two codes makes the human code easy to enter without exposing the long, unpredictable polling credential.

### 2.1. Why is `user_code` shorter?

TV users often have to type the code on a phone; therefore, user codes are relatively short, legible, and avoid look-alike characters. The AS must compensate for the smaller code space by:

- Generating randomly with sufficient entropy per threat model;
- Limiting guessing attempts at the verification endpoint;
- Enforcing short expiry, single-use approval, and anti-enumeration;
- Never disclosing accounts, devices, or grants on wrong codes;
- Monitoring abnormal bursts of code submissions.

**Never treat `user_code` as a login password.** Knowing the user code only locates a pending transaction; the user must still authenticate with the AS and review permissions themselves.

## 3. Device flow per RFC 8628

~~~mermaid
sequenceDiagram
    autonumber
    participant D as TV / Device client
    participant AS as Authorization server
    actor U as User
    participant B as Phone Browser
    participant API as Resource server
    D->>AS: POST device_authorization (client_id, scope)
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>U: Display URI, user_code, and remaining time
    D->>AS: POST token endpoint, device_code (poll 1)
    AS-->>D: authorization_pending
    U->>B: Open exact AS page, enter user_code
    B->>AS: Login and consent for device request
    AS->>AS: Bind approval to exact transaction
    D->>AS: POST token endpoint, same device_code (poll 2)
    AS-->>D: Access token (and other tokens if policy issues)
    D->>D: Stop polling, mark transaction complete
    D->>API: Authorization Bearer access token
    API->>API: Validate token and resource permissions
~~~

**Note:** Poll 1 and Poll 2 use **the same `device_code`**. This is **not** an implementation bug. The AS must not mark the code "consumed" merely because of a poll while the user has not completed authorization.

### 3.1. Device authorization request

The actual URL is published/registered by the AS, e.g., `https://auth.example.com/oauth2/device_authorization`. Illustrative request:

~~~http
POST /oauth2/device_authorization HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=tv-player&scope=openid%20profile%20media.read
~~~

Here `client_id` identifies the registered client. If confidential per registration, the AS requires proper **client authentication**; a public client does not securely hold a secret merely by having a client ID.

### 3.2. Code-pair issuance response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "device_code": "<high-entropy-opaque-device-code>",
  "user_code": "WBJD-HQPK",
  "verification_uri": "https://auth.example.com/activate",
  "verification_uri_complete": "https://auth.example.com/activate?user_code=WBJD-HQPK",
  "expires_in": 600,
  "interval": 5
}
~~~

These are **illustrative** values. Per RFC 8628, `verification_uri_complete` and `interval` are optional; if `interval` is omitted, the client uses **5 seconds** as its default polling interval. `expires_in`, `device_code`, `user_code`, and verification URI are critical fields the client must process accurately.

**Never log this response verbatim.** `device_code` is a credential sufficient for polling; `user_code` and the complete URI can aid phishing if leaked or sent by someone else to a user.

### 3.3. What should the device screen display?

Example:

~~~text
CONNECT ACCOUNT

On your phone/computer, visit:
  https://auth.example.com/activate

Enter code:
  WBJD-HQPK

Expires in: 10 minutes

Only approve if you are signing in on this device yourself.
~~~

Never show `device_code`, `client_secret`, access tokens, or refresh tokens in UI/logs. If using QR for `verification_uri_complete`, still verify the AS domain and ensure the user recognizes they are approving **the right client/device**.

## 4. Token polling: valid reuse in PENDING state

The device client polls the token endpoint:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code
&device_code=<original-device-code>
&client_id=tv-player
~~~

The request body is wrapped across lines for readability only; actual form bodies must be properly encoded. Confidential clients may need to send **Basic/JWT assertion/mTLS authentication** per registration. `grant_type` is the standard value `urn:ietf:params:oauth:grant-type:device_code`, **not** `authorization_code` or `client_credentials`.

Before the user approves:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_pending"}
~~~

The client **does not request a new device code after every `authorization_pending`**. It waits the full `interval` and repeats **the same device code**. Continuously creating new device codes spawns many pending transactions, causes overload, breaks UI/code alignment, and widens the phishing surface.

### 4.1. How polling differs from replay

| Activity | AS state | Right behavior |
| --- | --- | --- |
| First poll | PENDING | Return `authorization_pending` |
| Second poll after `interval` | PENDING | Continue returning `authorization_pending` |
| Polling too fast | PENDING | May return `slow_down`/rate-limit per policy |
| Poll once APPROVED | APPROVED, unconsumed | **One** successful exchange; AS consumes grant/code |
| Polling again after successful exchange | CONSUMED | **Issue no further access/refresh tokens** |
| Polling after user denies | DENIED | Issue no tokens; terminal error |
| Polling after expiration | EXPIRED | Issue no tokens; typically `expired_token` |
| Polling with cancelled code | CANCELLED/REVOKED | Issue no tokens, return contract error |

**Mistake to avoid:** A naive anti-replay rule `if device_code already seen => reject` will **break the protocol**, because it rejects the legitimate second poll while the user is still authenticating.

## 5. State machine: how long may a device code be used?

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: AS issues device_code and user_code
    PENDING --> PENDING: Valid poll, authorization_pending
    PENDING --> APPROVED: User authenticates and approves
    PENDING --> DENIED: User denies
    PENDING --> EXPIRED: expires_in elapses
    PENDING --> CANCELLED: Client/AS cancels per policy
    APPROVED --> CONSUMED: One successful exchange
    APPROVED --> EXPIRED: Unexchanged until expiry
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
~~~

This diagram is a **reference implementation model**; RFC 8628 does not mandate exact database enum names. Invariants to preserve:

1. `device_code` binds **uniquely to one authorization transaction**, client registration, scopes/resource, and expiry.
2. `user_code` locates only **that exact transaction** and cannot be reattached to another client/device.
3. Polling while PENDING **does not consume** the code.
4. Once APPROVED, at most **one** successful exchange may issue tokens from the transaction.
5. DENIED/EXPIRED/CANCELLED/CONSUMED are states **that never issue further tokens** from the device code.
6. Every state transition must check **expiry at decision time**, never trusting the clock displayed on the TV.
7. User code and device code must **expire together with the transaction** per contract; never revive an old transaction with a new request.

### 5.1. Approval does not mean the code is already consumed

The user enters `user_code` and clicks Agree → the AS marks the transaction **APPROVED**. Yet the device may not have sent its next poll; if the AS jumped straight to CONSUMED during browser approval, the device could never exchange for tokens. **Consumption occurs upon successful token exchange**, not immediately at the Approve button.

### 5.2. Reusing a code after CONSUMED is not refreshing

If the device client needs fresh tokens after the access token expires, it uses the **refresh token grant if the AS issued a refresh token and policy permits**, or starts a **new device authorization**. A completed `device_code` must never be reused as a refresh token.

## 6. Handling polling errors per RFC 8628

RFC 8628 defines critical token endpoint outcomes:

| `error` | Meaning | What should the client do? |
| --- | --- | --- |
| **`authorization_pending`** | User has not completed authorization | Wait at least `interval` before polling again |
| **`slow_down`** | Client polling too fast or AS requests reduced cadence | **Increase interval by at least 5 seconds** for current and subsequent polls |
| **`access_denied`** | User denied request | **Stop polling**; report denial, never reuse code |
| **`expired_token`** | Device code expired | **Stop polling**, require new flow if user wishes |
| **`invalid_client`** | Client authentication failed | Stop/fix credential config, avoid hot retries |
| **`invalid_grant`** or other error | Code/grant invalid, already used, or policy error per AS | Never replay infinitely; stop per error handling |

Example `slow_down`:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"slow_down"}
~~~

If the initial interval is 5 seconds, after `slow_down` the client must raise it to **at least 10 seconds** for this and all subsequent polls. If the AS emits `slow_down` again, add at least another 5 seconds per RFC.

### 6.1. Never poll immediately after `authorization_pending`

Wrong:

~~~text
while true:
    POST /token?device_code=D
    if authorization_pending: retry immediately
~~~

Conceptually right:

~~~text
interval = interval_from_AS_or_5_seconds
while transaction_is_pending_and_not_expired:
    wait_at_least(interval)
    response = POST_token_with_same_device_code()
    if response == authorization_pending:
        continue
    if response == slow_down:
        interval += 5_seconds
        continue
    if response == success:
        stop_polling_and_securely_store_token()
    else:
        stop_and_report_terminal_error()
~~~

On **network timeouts/connection failures**, RFC 8628 also recommends **reducing polling frequency**, e.g., exponential backoff; never raise load on the AS during unstable connectivity. Retrying after a timeout can hit when the AS already processed the request and the response was lost: hence **the AS must block duplicate token issuance once `device_code` is CONSUMED**.

### 6.2. `interval` must never reset `expires_in`

`expires_in=600` means the transaction's lifetime at code issuance. Polling or `slow_down` **does not extend** the deadline. The client must stop when time expires, even while awaiting a response.

### 6.3. HTTP status codes alone are insufficient for error handling

The token endpoint typically returns **HTTP 400 + JSON `error`** for pending or denied results. Clients must parse the **OAuth error code**, rather than treating any HTTP 400 as a configuration error requiring a new device code, or treating HTTP 200 as success if required token fields are missing from the JSON response.

## 7. Dangerous reuse: same `device_code` after token exchange

After user approval, a successful poll can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "media.read"
}
~~~

Whether the AS also returns a refresh token depends on **grant, consent, and policy**; RFC 8628 does not require every device authorization response to include a refresh token.

At this moment:

- The AS **marks the device transaction consumed**;
- The device client stops polling and protects the tokens;
- `device_code` no longer carries authority to request more tokens;
- `user_code` cannot be reused to approve a new session;
- API permissions depend on the **actual issued access token**, not the previously displayed user code.

**If the token response is lost on the network:** the client may inadvertently resend the same device code. The AS must **not generate a fresh token set** from an already-consumed code. The client should handle the failure safely and start a new device flow when needed; never assume a retried response is automatically idempotent unless the AS specifies an explicit contract.

### 7.1. Two pollers racing for the token

A common bug when an app has **two threads, two browser tabs, two instances, or a retry queue** all polling the same code:

~~~mermaid
sequenceDiagram
    autonumber
    participant P1 as Poller A
    participant AS as Authorization server
    participant P2 as Poller B
    Note over AS: device_code D is APPROVED
    P1->>AS: POST /token D
    P2->>AS: POST /token D nearly simultaneously
    AS->>AS: Atomic claim/consume D
    AS-->>P1: 200 + token set
    AS-->>P2: Reject: D already consumed
~~~

Never create a situation where both A and B receive **two distinct token sets** from the same device code. Single-use must be enforced **at the AS**, not solely in device UI or via `synchronized` inside a single JVM.

### 7.2. What should the AS do upon seeing a used code?

The AS should return an error aligned with its state and contract (e.g., `invalid_grant` for a consumed code), **without leaking the previously issued token set**, refresh token, or account owner details in the error. Audit and optionally alert if observed replay patterns look anomalous.

**Note:** Repeating polls while PENDING is valid; only once terminal state is reached must repetition issue no further privileges.

## 8. Atomic consumption at the Authorization Server

The AS must prevent TOCTOU (*time-of-check to time-of-use*): two requests both reading `APPROVED` and both issuing tokens before setting `CONSUMED`.

### 8.1. Minimum transaction record

A conceptual data model:

~~~text
DeviceGrant:
  id                 (random internal identifier)
  device_code_hash   (lookup key)
  user_code_hash     (verification lookup key)
  client_id
  requested_scope
  granted_scope
  resource_audience
  status             PENDING/APPROVED/DENIED/EXPIRED/CONSUMED
  expires_at
  approved_subject
  approved_at
  consumed_at
  polling_interval
  last_poll_at
~~~

This is **not a mandatory RFC 8628 schema**. When storing codes as hashes/HMACs, prevent lookups and logs from leaking secrets; low-entropy user codes require **rate limiting** even when hashed.

### 8.2. Transaction/row lock to issue tokens once

SQL pseudocode, intentionally omitting database-specific syntax:

~~~sql
BEGIN;

SELECT *
FROM device_grants
WHERE device_code_hash = :lookup_hash
FOR UPDATE;

-- Application verifies within the same transaction:
-- 1. client_id/client auth matches registration;
-- 2. expires_at > current DB time;
-- 3. status = APPROVED;
-- 4. subject, scopes, audience, and grant policy valid.

UPDATE device_grants
SET status = 'CONSUMED', consumed_at = CURRENT_TIMESTAMP
WHERE device_code_hash = :lookup_hash
  AND status = 'APPROVED'
  AND expires_at > CURRENT_TIMESTAMP;

-- Require affected_rows = 1.
-- Generate/persist grant/token issuance outcome accordingly,
-- preserving consistency on transaction commit.

COMMIT;
~~~

This illustrates **atomic state transition**, not a complete token-issuer system. In real systems, design the ordering of **persisting authorization grant/token issuance** and commit so failures do not leave a code consumed without policy-compliant recovery. Never transmit tokens over the network before transaction state is durably committed.

### 8.3. When using Redis or multiple AS nodes

For a **device grant**, claiming `APPROVED → CONSUMED` must be atomic (e.g., database transaction, compare-and-set, or an atomic Redis script). If Redis uses async replication/failover, account for durability and duplicate processing during failover; **a simple TTL lock alone does not guarantee exactly-once token issuance**.

Key invariants:

- The same device code can never be successfully claimed **twice**.
- Never issue tokens when the transaction is unapproved or expired.
- Client ID/client authentication must match **the client bound to the code**.
- Once tokens are issued, consumed state must be durable and audited.
- Once the user denies or AS revokes, there is no path back to approved via an old poll.

## 9. User code reuse: is repeated approval dangerous?

`user_code` is entered on the AS page to find **one** device authorization transaction. It is **not a token** and cannot itself retrieve access tokens at the token endpoint. Still, flawed designs can let the code be reused to approve multiple transactions or exploit expired codes.

### 9.1. States the verify page should handle

| User enters code | Transaction state | Safe reaction |
| --- | --- | --- |
| Valid code, transaction PENDING | PENDING | Display client/scopes/device context, require login/consent |
| User submits consent twice right before poll | APPROVED | Do not create another grant/approval; UI can say already processed |
| Code already exchanged for tokens | CONSUMED | Issue no more tokens, disallow reuse |
| Code denied | DENIED | Do not re-enable session; require a new flow |
| Code expired | EXPIRED | Do not approve; tell device to get a new code |
| Non-existent or mismatched code | Invalid | Generic message and rate limit, avoid enumeration |

**Never use `user_code` as the key for a global "signed in" flag** that could affect another device. Every approval must bind to **the exact transaction and client**; once expired, never carry the outcome over to another code.

### 9.2. Can the same `user_code` be reissued for a new transaction?

Do not **intentionally reuse** a user code while users or devices could still remember it or within its validity window. The AS should generate fresh random codes, check collisions in the **active code set**, apply cooldowns per threat model, and never point one code at two concurrent transactions.

Because user codes are short, probabilistically you **cannot guarantee zero collisions across many years**. The goal is preventing confusion or cross-authorization among **currently acceptable transactions**, while curbing phishing and code guessing.

## 10. Client binding: one device code cannot be redeemed by another client

The AS must bind the device code to **the OAuth client registration** at issuance. If an attacker steals `tv-player`'s device code and tries:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code
&device_code=<code-issued-to-tv-player>
&client_id=attacker-app
~~~

The AS must reject because **the client does not match the transaction**, even if the user approved. For confidential clients, the token endpoint must also authenticate **that exact client's** secret/key/certificate.

A `client_id` sent by a public client is an identifier, **not a secret**. A device code is a transaction's secret credential, yet **does not turn a public client into a confidential client**. Protect device code, client binding, lifetime, and approval/consent together.

### 10.1. Scope and resource cannot be changed during polling

The AS must not let callers inject `scope=admin` or `resource=payments-api` during token polling to expand the original grant. Scopes and resource audience are requested/approved per AS policy and matching consent.

If a client registers `media.read` and the user approves `media.read`, the access token carries only those permissions. If the token audience is Media API, Orders API must reject it even with the same issuer.

## 11. Expiry, clocks, and abnormally long-lived codes

Because a device code is a stealable credential, **short lifetimes** shrink the attack window. `expires_in` in the response is valid seconds; the AS must store expiry and check **against trusted server time**.

Example:

~~~text
12:00:00  AS issues D, expires_in=600
12:05:00  User hasn't approved yet, device keeps polling
12:09:55  User approves
12:10:01  Device polls -> rejected because D expired
~~~

Do not let `APPROVED` "outrun" `expires_at` and issue tokens after expiry, unless a controlled profile/contract explicitly states otherwise. In standard designs, expiry must be checked at both user approval **and** token exchange.

**Polling does not extend the deadline**; a new request must start a **new** device authorization transaction, without altering `expires_in` of an already-issued code.

### 11.1. Device-side clock skew

The client only needs **monotonic elapsed time** to stop polling per `expires_in`; its wall clock need not match global time precisely. The AS owns deciding code expiration using trusted server time. Avoid relying on mutable `Date.now()` as the sole security basis on the AS.

### 11.2. Never leave "dangling" codes that never expire

If the AS fails to purge `PENDING` records and fails to enforce expiry on queries, attackers can accumulate codes, creating unbounded storage and a wide phishing surface. Use TTL cleanup, endpoint-level checks, and per-client/user/device pending transaction limits per policy.

## 12. Device-code phishing: reuse in the social engineering sense

**Device authorization carries a special risk:** an attacker **initiates a real device code themselves** for an attacker-controlled app/device, then tricks a legitimate user into entering **the attacker's user code** on the real AS page. Once the user signs in and approves, the attacker can poll their own device code to obtain tokens for the granted scopes.

~~~mermaid
sequenceDiagram
    autonumber
    participant X as Attacker / attacker's device
    participant AS as Authorization server
    actor U as User
    X->>AS: Request device_code D_x and user_code U_x
    AS-->>X: D_x, U_x, verification_uri
    X-->>U: Trick into entering U_x for reward or fix
    U->>AS: Open real AS page, enter U_x
    AS->>U: Display client, scope, consent prompt
    U->>AS: If fooled, approve X's request
    X->>AS: Poll D_x
    AS-->>X: Access token if grant approved
~~~

**The scary part:** the attack can use **the real AS page, valid TLS, and a completely legitimate code**. This is not necessarily an RNG bug, code collision, or duplicate `device_code` issuance. The flaw is the user approving **the wrong (attacker's) transaction**, usually guided out of context.

### 12.1. Risk mitigations

**At the AS/OP:**

- Clearly show the **verified client name**, device/device type if from a trusted source, requested scopes, and resources.
- State clearly: *"Only approve if you just requested signing in on that device yourself."*
- Use meaningful consent and require confirmation for sensitive scopes; never silent-approve merely from an SSO session.
- Prevent bulk guessing of user codes, rate-limit, and monitor anomalous signals.
- Consider binding display info/confirmation UX to the device transaction; avoid one-click UX easily abused by social engineering.
- Verify user/service policies, app verification, and risk level before issuing long-lived refresh tokens.

**At the client/device:**

- Display the code and verification URI **directly on the device needing login**; never send login codes via arbitrary messages.
- Show the app name and lifetime so the user knows exactly which transaction is requested.
- When using QR, remind users to verify the domain and transaction details at the AS.

**For users/support workflows:**

- Never enter codes sent by strangers over chat/email/phone, even if they claim to be support staff.
- Never approve a device login when you are **not actively signing in on another device**.
- If accidentally approved: revoke the session/grant/token, inspect linked devices, and audit activity per system capabilities.

**PKCE does not inherently solve device-code phishing**: the attacker holds the device code of **the transaction they created themselves**, so they already possess the right credential to poll after the victim approves.

## 13. Attacker steals `device_code` while transaction is pending

Unlike the phishing scenario above, here the attacker **extracts the legitimate device's original `device_code`** from logs/debug/traffic or memory. Because device code is the polling credential, the attacker can try calling the token endpoint with it once the user approves.

| Condition | Risk |
| --- | --- |
| Attacker has only `user_code` | Cannot poll token directly; can leverage social engineering, attempt approval |
| Attacker has only a public client's `device_code` | Can race polling; risks hijacking token once code is approved |
| Attacker has `device_code` yet lacks confidential client credentials | Client authentication can block token exchange if properly enforced by AS |
| Attacker has device code and confidential client secret | Can race polling if transaction is approved |
| Attacker has issued Bearer access token | Can replay token at RS if not sender-constrained |
| Attacker has refresh token | Can mint new tokens until revoked/rotation detected, per profile |

**Never treat `device_code` as harmless just because it is not an access token.** It is a secret used to exchange for tokens after approval; it requires HTTPS, entropy, client binding, TTL, and log redaction.

### 13.1. "First to poll wins" is a real issue

If the AS issues tokens to the first valid poll after approval, an attacker holding a copy of the code can **race** the genuine device. One-time consumption stops double token issuance, yet **does not guarantee the winner is the real device**. Preventing **device code leaks** and using client authentication/sender constraints where applicable are just as critical as atomic consumption.

### 13.2. Device code differs from a DPoP-bound access token

DPoP/mTLS can bind **issued access tokens** to a key/certificate, curbing replay at the RS. That does not prove a `device_code` wasn't stolen beforehand. To further protect the exchange step, explicitly design AS-supported binding mechanisms (client authentication, protected device attestation/profiles) rather than assuming DPoP protects the entire Device Authorization Grant by default.

## 14. Brute-forcing and reusing `user_code`: verification endpoint requirements

A short displayed code easy enough to type can be easier to **guess** than a long random device code. Attackers don't even need to know which token to steal; they can probe many `user_code`s to find any pending transaction. Defenses must sit **on the AS**, not just in device UI.

### 14.1. Defense layers

1. **Code entropy:** use a cryptographic generator; choose alphabet and length resilient to traffic volume, lifetime, and rate limits.
2. **Uniqueness within active set:** no two pending transactions share the same `user_code`.
3. **Rate limiting:** limit attempts across IP/device/network, account/session, and risk; do not rely on IP alone.
4. **Minimal error disclosure:** non-existent/expired codes must not return account names, client secrets, device codes, or sensitive scopes.
5. **Mandatory user authentication:** knowing `user_code` never permits self-approving on behalf of a resource owner.
6. **Explicit approval:** user clearly sees client and scopes before granting; prevent CSRF on approval page.
7. **Expiration/cancellation:** expired and denied are terminal, never revived by repeated submissions.
8. **Audit:** record attempt category, client/transaction alias, and outcome without logging actual secrets/codes.

### 14.2. Verification endpoint is distinct from the token endpoint

~~~text
Browser/phone:
  verification_uri + user_code
  -> user authentication + consent

Device/TV:
  token_endpoint + device_code
  -> authorization_pending/slow_down or token
~~~

Never let `user_code` act as `device_code` at the token endpoint. Never return the full `device_code` to the browser after code entry; the browser is not the party designed to poll.

### 14.3. When the client cancels a transaction and generates a new code

A device may lose its screen, restart, or the user may actively cancel. When a new flow starts, the old code should be **expired/cancelled** per contract if a cancel API or server cleanup exists. Without a standard cancel endpoint, the device must stop using the old code and the AS still enforces TTL; never transfer an old approval onto a new transaction.

## 15. Java 17: controlled poller

The example below focuses on the **polling state machine**. HTTP/token parsing is isolated behind `TokenEndpoint` so timing logic is not entangled with TLS, client authentication, JSON parsing, or secret storage. In practice, implementations of the interface must send **POST forms** to a trusted token endpoint, validate TLS, and parse JSON `error` values per RFC.

~~~java
import java.io.IOException;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class DeviceGrantPoller {
    public enum Kind {
        AUTHORIZATION_PENDING,
        SLOW_DOWN,
        ACCESS_DENIED,
        EXPIRED_TOKEN,
        SUCCESS,
        OTHER_ERROR
    }

    // accessToken is set only on SUCCESS;
    // tokenType and other fields need validation per AS contract.
    public record Reply(
            Kind kind,
            String accessToken,
            String tokenType) {}

    public interface TokenEndpoint {
        Reply poll(String deviceCode)
            throws IOException, InterruptedException;
    }

    private DeviceGrantPoller() {}

    public static Reply awaitToken(
            String deviceCode,
            long expiresInSeconds,
            long intervalSeconds,
            TokenEndpoint endpoint)
            throws IOException, InterruptedException {

        Objects.requireNonNull(deviceCode);
        Objects.requireNonNull(endpoint);

        if (deviceCode.isBlank() || expiresInSeconds <= 0) {
            throw new IllegalArgumentException("Invalid device grant");
        }

        // RFC 8628: if AS omits interval, client uses 5 seconds.
        long delaySeconds = intervalSeconds > 0 ? intervalSeconds : 5;
        long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(expiresInSeconds);

        while (true) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new IllegalStateException("Device grant expired");
            }

            long sleepNanos = Math.min(
                remaining,
                TimeUnit.SECONDS.toNanos(delaySeconds));
            TimeUnit.NANOSECONDS.sleep(sleepNanos);

            if (deadline - System.nanoTime() <= 0) {
                throw new IllegalStateException("Device grant expired");
            }

            Reply reply;
            try {
                reply = Objects.requireNonNull(endpoint.poll(deviceCode));
            } catch (IOException networkFailure) {
                // Backoff on network error; never hot-retry.
                delaySeconds = Math.min(delaySeconds * 2, 60);
                continue;
            }

            switch (reply.kind()) {
                case AUTHORIZATION_PENDING -> {
                    // Same device code, wait interval on next iteration.
                }
                case SLOW_DOWN -> {
                    // RFC 8628: add at least 5 seconds.
                    delaySeconds += 5;
                }
                case SUCCESS -> {
                    if (reply.accessToken() == null
                            || reply.accessToken().isBlank()
                            || reply.tokenType() == null) {
                        throw new IllegalStateException(
                            "Malformed token response");
                    }
                    // Stop polling immediately; caller stores token safely.
                    return reply;
                }
                case ACCESS_DENIED, EXPIRED_TOKEN, OTHER_ERROR -> {
                    throw new IllegalStateException(
                        "Terminal device authorization result: "
                            + reply.kind());
                }
            }
        }
    }
}
~~~

**Scope and caveats of the example:**

- `expiresInSeconds` comes from a parsed and validated AS response; `intervalSeconds` is `interval`, or 0 when omitted by the AS.
- `System.nanoTime()` measures **monotonic** elapsed duration for the transaction; never use it as a server timestamp.
- Clients must handle **cancellation**, interruption, app shutdown/restart, and network reconnects per architecture.
- `Thread.sleep` (via `TimeUnit.sleep`) is a synchronous worker pattern; UI apps should use async schedulers/coroutines without blocking UI threads.
- On network error, the example caps backoff at 60 seconds; production must ensure it **never drops below the AS-requested interval**, accounting for jitter/backpressure and provider guidance.
- Token endpoint responses must accurately parse `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`, cap response sizes, and omit raw tokens from logs.
- The poller must run under **a single owning task per transaction**. The AS still must enforce one-time grants independently of the client.
- On success, callers must validate `token_type` per allowed profile (e.g., `Bearer`), audience/scope as appropriate, and protect the token. This code **does not validate** JWTs or call APIs directly.

### 15.1. One poller per transaction

Never let `awaitToken` run in multiple tasks for the same device code. You can manage a transaction object:

~~~java
import java.util.concurrent.atomic.AtomicReference;

enum LocalGrantState {
    NEW, POLLING, COMPLETED, TERMINAL
}

final class DeviceGrantSession {
    private final AtomicReference<LocalGrantState> state =
        new AtomicReference<>(LocalGrantState.NEW);

    boolean startPollingOnce() {
        return state.compareAndSet(
            LocalGrantState.NEW, LocalGrantState.POLLING);
    }

    void markCompleted() {
        state.compareAndSet(
            LocalGrantState.POLLING, LocalGrantState.COMPLETED);
    }

    void markTerminal() {
        state.compareAndSet(
            LocalGrantState.POLLING, LocalGrantState.TERMINAL);
    }
}
~~~

This prevents duplicate pollers **within a single process**. If multiple instances hold the transaction, shared ownership/leasing and retry policies are needed; ultimately, **AS one-time consumption is the final line of defense** against double issuance.

### 15.2. What must a Java HTTP adapter do?

A `TokenEndpoint.poll(deviceCode)` implementation must:

1. Use a fixed token endpoint from **trusted issuer metadata/config**.
2. Send POST with `grant_type`, `device_code`, `client_id` or client authentication per registration.
3. Enforce timeouts and **never auto-forward credentials across cross-origin redirects**.
4. Read `Content-Type`, HTTP status, and JSON `error` with bounded size.
5. Distinguish successful token responses from `authorization_pending`/terminal errors.
6. Never log `device_code`, Basic/client assertions, access/refresh tokens, or response bodies.
7. Keep TLS certificate/hostname verification enabled; never install trust-all SSL contexts.

Never take the token endpoint URL from `verification_uri_complete` or user input; AS URLs must be configured/discovered reliably.

## 16. Java/Spring: Authorization Server-side implementation

**Spring Security OAuth2 Resource Server** validates access tokens at APIs; it **does not** automatically turn a Java app into an AS supporting device authorization. An authorization server needs an implementation/version supporting the Device Authorization Grant and explicit state handling.

Reference AS-side architecture:

~~~mermaid
flowchart TD
    A["POST /device_authorization"] --> B["Validate client, grant, scope/resource"]
    B --> C["CSPRNG generates device_code and user_code"]
    C --> D["Store PENDING transaction + TTL"]
    D --> E["User verification endpoint"]
    E --> F{"User login + consent"}
    F -->|Approve| G["APPROVED bound to subject/grant"]
    F -->|Deny| H["DENIED"]
    D --> I["POST /token device_code polling"]
    I --> J{"Valid client, TTL, state?"}
    J -->|Pending| K["authorization_pending / slow_down"]
    J -->|Approved| L["Atomic consume and issue tokens"]
    J -->|Terminal| M["Reject"]
    G --> J
~~~

### 16.1. Responsibilities to separate cleanly

| Component | Duty |
| --- | --- |
| `DeviceAuthorizationController` | Accepts request, validates client/scopes, emits standard response |
| `DeviceGrantService` | Generates codes, stores transactions, enforces expiry and state transitions |
| `UserVerificationController` | Authenticates user, displays client/scopes, handles consent and CSRF |
| `DeviceTokenGrantProvider` | Checks token polling, interval, client binding, atomic consumption |
| `TokenIssuer` | Issues JWT/opaque access tokens, refresh tokens per policy |
| `Audit/RateLimitService` | Defends against user-code brute force, flooding, and replay; filtered logs |

Class names are **architectural suggestions**, not APIs guaranteed to exist verbatim in Spring Authorization Server. Always verify framework versions and write integration tests against **the real endpoints**.

### 16.2. State checks upon approval

A POST `/activate/approve` carrying a user session cookie must enforce **CSRF protection**; the user must be authenticated and understand the grant they are approving. If `user_code` is EXPIRED/DENIED/CONSUMED, resubmitting POST must never restore it to APPROVED.

Logic example:

~~~text
approve(user_code, user_session, requested_action):
  require authenticated_user(user_session)
  require csrf_and_origin_policy_passed
  grant = lookup_by_user_code(user_code)
  require grant.status == PENDING
  require current_server_time < grant.expires_at
  show_and_bind_client_scope_device_context(grant)
  require explicit_user_consent_for_this_grant
  atomic_update(grant, PENDING -> APPROVED, subject=user_session.user)
~~~

**Never assume `user_code` alone is enough to approve.** The user must sign in and complete consent per AS policy; approvals must bind to the original transaction and user session.

## 17. Access tokens after device flow: do not confuse with device code

Once the device flow completes, **the AS issues an access token** to the client. The resource server may see a signed JWT or an opaque token and must verify:

| Check at RS | JWT access token | Opaque access token |
| --- | --- | --- |
| Trust source | Verify signature/JWS algorithm/key and `iss` | Introspection/lookup with trusted AS |
| Audience | `aud` must match API | Resource/audience metadata must match |
| Lifetime | `exp`, `nbf`, profile | `active`, `exp`/status per contract |
| Scope | Actual granted scope | Scope returned by introspection |
| Principal | `sub`, `client_id` per issuer profile | Subject/client metadata per AS |
| Resource policy | Tenant, ownership, entitlement | Tenant, ownership, entitlement |
| Sender constraint | DPoP/mTLS when present | DPoP/mTLS binding when present |

**The device flow does not grant a "permanent access pass" just because the user typed a code.** Issued tokens carry scoped, audience-bound, time-limited privileges; a device cannot use a Media API token against the Payments API.

### 17.1. Token is not synonymous with the user's session on another device

The user authenticated in a phone browser, yet **the TV receives an access token/refresh token for the TV's grant**, not the phone browser's session cookie. Never carelessly copy browser session cookies or ID tokens onto the TV.

With OIDC, `openid` may result in an ID token per the AS/OP's profile. **ID tokens are for OIDC clients**, never used in place of access tokens at resource servers.

### 17.2. Refresh tokens differ from reusing a device code

If the AS issues a refresh token:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>
~~~

This is a **different grant**, carrying client authentication/sender constraints if required by the AS. The device does not reuse:

~~~text
grant_type=urn:ietf:params:oauth:grant-type:device_code
device_code=<old-consumed-device-code>
~~~

to obtain fresh tokens 30 days later. Refresh tokens must be stored securely (OS secure storage/keystore where appropriate), using rotation/reuse detection or sender constraints per policy. If the refresh token is revoked or omitted, the client initiates a **new device authorization flow** when needed.

### 17.3. Refresh token reuse and device code reuse are two different bugs

| Value | Valid reuse | Dangerous reuse |
| --- | --- | --- |
| `device_code` | Polling multiple times while PENDING | Requesting tokens a second time after CONSUMED/EXPIRED/DENIED |
| `user_code` | Displaying/entering to approve exact transaction | Switching to another transaction or re-approving old flow |
| Bearer access token | Calling multiple valid API requests before expiry | Stolen copy replayed by attacker at API |
| Refresh token rotation | Using **latest refresh token** per policy | Replaying an old already-rotated refresh token |
| DPoP proof `jti` | Fresh proof per new request | Replaying an already-used proof within replay window |

A system handles each kind of "reuse" via **distinct mechanisms**, never a blanket rule `seeing any code twice is always wrong`.

## 18. Protecting device authorization transactions in operations

### 18.1. Secrets and displayable data

| Data | Can show to user? | Should log in plaintext? |
| --- | --- | --- |
| `verification_uri` | Yes | May log domain/route per policy |
| `user_code` | Yes, on device and AS form | **No**, except strictly controlled special audit policy |
| `verification_uri_complete` | Yes, can use QR | **Never log full link** since it contains user code |
| `device_code` | **No** | **No** |
| Client ID/public name | Yes, after verifying registration | May log alias per policy |
| Authorization code/user approval context | Only needed UX portions | Never log consent secrets, tokens/codes |
| Access token / refresh token | **No** | **No** |
| Device code hash/HMAC fingerprint | Unnecessary | Audit policy only, never public metric labels |

The AS should support tracing via an **internal transaction ID** unusable for exchanging tokens, instead of logging `device_code` or `user_code`. Strip sensitive bodies/headers at reverse proxies, WAFs, API gateways, APMs, and support tools.

### 18.2. Replay detection metrics

Monitor:

- Counts of PENDING/APPROVED/DENIED/EXPIRED/CONSUMED transactions per client alias;
- Counts of `authorization_pending`, `slow_down`, token successes, terminal errors;
- Attempts presenting already-CONSUMED codes, wrong clients, or expired codes;
- Duplicate user-code submissions and brute-force verification attempts;
- Latency from code issuance → approval → token exchange;
- Token issuance rate by client/device and regional/network anomalies.

Never include raw tokens/codes in metric labels, log queries, or tracing baggage. Avoid cardinality explosions from putting every code into a label.

### 18.3. Cache and database retention

Transactions must expire and be purged from active storage, yet **TTL eviction does not replace checking expiry when requests arrive**. The AS can keep sanitized audit summaries (result, timestamp, client alias) per retention policy without retaining plaintext codes or unneeded tokens forever.

**Performance optimizations must never sacrifice atomic one-time semantics.** Across distributed caches or Redis failovers, test duplicate exchanges and verify correctness after restarts/replica promotions.

## 19. When the device loses network, powers off, or restarts

### 19.1. Loses connectivity while PENDING

The client may pause polling and later resume with **the same device code** if the transaction remains unexpired and protected storage can recover it. On restart, if the verifier/device code is gone or cannot be recovered safely, **start a new flow** rather than trying to read the old user code off the screen as a device code.

### 19.2. Tokens issued yet response lost

The AS may have consumed the code and issued tokens while the device missed the HTTP response. Retrying the same code **must not make the AS issue a second token set**. The client should tell the user sign-in did not finish on the device, stop infinite retries, and start a new flow or use a **safe recovery mechanism designed by the AS**, never assuming idempotent recovery automatically.

### 19.3. Device changes owner or factory resets

Do not retain `device_code`, access/refresh tokens, and user sessions longer than necessary. On reset/ownership transfer:

- Wipe stored tokens and transactions on the device;
- Revoke sessions/device grants/refresh tokens on the AS if APIs and policies support it;
- Re-authenticate when the new owner uses it;
- Never "reuse" the previous owner's user code/device code to link the new owner's account.

### 19.4. Multiple devices using one account

A single user can approve **multiple distinct device transactions** across multiple TVs. Each transaction needs its own codes, client/device context, and audit trail. **Never merge all pending devices into one user-wide code**, which blurs revocation/consent and device boundaries.

## 20. Error-handling matrix: where did it fail?

| Symptom | Where it occurs | Meaning and action |
| --- | --- | --- |
| Device authorization endpoint returns `invalid_client` | AS | Bad client auth; no valid code to poll |
| Device authorization endpoint returns `invalid_scope` | AS | Invalid scope; fix registration/permissions |
| Token endpoint returns `authorization_pending` | AS | **Keep polling same code** after interval |
| Token endpoint returns `slow_down` | AS | Increase interval by at least 5 seconds |
| Token endpoint returns `access_denied` | AS | User denied; stop transaction |
| Token endpoint returns `expired_token` | AS | Device code expired; stop and start new flow if desired |
| Token endpoint returns `invalid_grant` after success | AS | Code invalid/already consumed per policy; do not re-issue |
| Token endpoint returns `invalid_client` during polling | AS | Device client auth failed; stop, fix config |
| Token endpoint returns 5xx or network timeout | AS/network | Back off, cap retries, watch deadline; no hot polling |
| User verification UI says code invalid | AS/browser | Leak no other transactions; rate-limit |
| AS approval succeeded yet TV gets no token | Client/AS | Check poller, TTL, duplicate processing/response loss |
| API returns `401 invalid_token` after login | RS | Wrong issuer/audience/expiry/signature/`active` state |
| API returns `403 insufficient_scope` | RS | Access token lacks endpoint privilege |
| API returns `403` or `404` for cross-tenant record | RS | Object-level authorization must hold |

**Never "fix" `expired_token` by extending server expiry for old codes or issuing tokens from consumed codes.** That alters security policy rather than fixing UX.

## 21. Common mistakes and misconceptions

### 21.1. "A device code may only be sent once"

**Wrong for Device Authorization Grant.** The device must repeatedly poll the same `device_code` during PENDING state according to `interval`.

### 21.2. "Seeing any code a second time is a replay attack"

**Wrong.** Combine transaction state, client binding, expiry, and polling interval; only terminal reuse must be blocked from issuing tokens.

### 21.3. "User approval moves the code to CONSUMED"

**Wrong.** APPROVED means the user approved; CONSUMED occurs when the token exchange succeeds.

### 21.4. "Approving the same user code twice issues two token sets"

**Flawed design.** User-code approval binds to one transaction; the AS issues at most once during device code exchange.

### 21.5. "`interval=5` means poll every 100 ms for fast login"

**Wrong.** Honor the minimum interval, add on `slow_down`, and back off on network errors.

### 21.6. "Once a device code issues tokens, use it like a refresh token"

**Wrong.** Device code is a short-lived transaction credential. After login, use the refresh token grant if issued or start a new flow.

### 21.7. "The AS login page is real, so device-code phishing cannot happen"

**Wrong.** Attackers can obtain real codes themselves and trick users into approving the attacker's transaction on the real AS page.

### 21.8. "Atomic consumption alone stops someone who stole `device_code`"

**Insufficient.** Atomicity prevents **issuing tokens twice**, yet a thief holding the code can race to claim **the single token** before the real device.

### 21.9. "Once the device flow authenticates the user, APIs allow everything"

**Wrong.** The RS must still verify token issuer/audience/scope, tenant, and ownership.

### 21.10. "Reusing an old code after factory reset makes login easier"

**Wrong.** The new owner needs a new session/grant; the previous owner's old codes and tokens must be wiped/revoked.

## 22. Real-world scenarios and analysis

**Scenario A — TV keeps polling and gets `authorization_pending`.**

The device sends the same `device_code` every 5 seconds while the user hasn't opened the verification URI yet. **This is expected behavior**, not replay. The device should maintain the interval and stop at the deadline.

**Scenario B — Pollers A/B both receive 200 and two access tokens.**

Two AS instances read APPROVED concurrently and both issued tokens before marking CONSUMED. **AS race-condition bug**; requires row locks/compare-and-set/durable transactions so only one exchange succeeds.

**Scenario C — User re-enters a day-old used `user_code`.**

The AS must reject because the transaction expired/was consumed. **Never transfer an old approval** onto a new device, even for the same user and client.

**Scenario D — Employee receives a "security check" code via chat.**

An attacker starts a device flow themselves and sends the user code to the victim. The victim visits the real AS and is tricked into approving. **Device-code phishing**, not a token signature flaw. Requires UX verifying user-initiated requests, training, and auditing/revocation.

**Scenario E — Token response is lost and client retries.**

The AS already issued tokens, yet the response packet dropped. Retrying the device code gets rejected because it is CONSUMED; that is **safe**. The device needs recovery UX rather than demanding the AS unconditionally issue a second token set.

**Scenario F — Device uses a device code to get an access token 30 days later.**

The code expired long ago. It cannot refresh via the old device grant; use a refresh token (if issued, valid, and protected) or a new authorization flow.

**Scenario G — Someone grabs `device_code` from TV logs.**

The attacker polls before the TV receives tokens. The code is used strictly once, yet **the tokens go to the attacker**. Protect logs/storage/device, enforce client binding, and apply limits/alerts/grant revocation per policy.

**Scenario H — After login, Media API allows viewing another tenant's videos.**

This is an **object-level authorization failure**, not a device-code reuse bug. Tokens must be validated by the RS against tenant/entitlement/ownership.

## 23. Security test matrix

| Test case | Expectation |
| --- | --- |
| AS issues valid device authorization response | Contains `device_code`, `user_code`, `verification_uri`, `expires_in` |
| `interval` omitted by AS | Client defaults to polling no faster than 5 seconds |
| Client's 1st poll while PENDING | `authorization_pending` |
| Client's 2nd poll with same code while PENDING | Still `authorization_pending`, no false-positive replay block |
| Polling faster than interval | AS enforces `slow_down`/rate limit per policy |
| AS returns `slow_down` once | Client increases interval by at least 5 seconds |
| AS returns `slow_down` repeatedly | Interval increases cumulatively, never resets |
| Network timeout during polling | Backoff, no busy loop |
| Client keeps polling after `expires_in` | Stops locally; AS rejects |
| User approves right user code before expiry | Transaction transitions to APPROVED |
| User approves already expired/consumed code | AS rejects re-approval |
| User denies | Token endpoint returns terminal denial, issues no tokens |
| Device's first poll after approval | Exchanges successfully at most once |
| Device polls again after success | No further tokens issued |
| Two concurrent pollers while APPROVED | At most one exchange succeeds |
| Multi-node AS / Redis failover with same code | Durable atomic consumption per threat model |
| Wrong/non-existent device code | Rejects without leaking transaction details |
| Valid device code with different `client_id` | Rejects |
| Confidential device client lacks authentication | Rejects |
| Easily guessed user codes submitted in bulk | Rate limits, stops enumeration |
| Two pending transactions share same user code | Ambiguous mapping prevented |
| Old user code collides with a new flow | Never cross-applies consent/grant |
| User code sent via phishing chat | Tests UX/warnings/consent and audits |
| Device code logged via WAF/APM | Security test fails; must redact |
| Token response lost after AS consume | Retry does not mint fresh token set |
| Device restarts while PENDING is unexpired | Resumes exact transaction if safe storage exists, or starts fresh flow |
| Device code used as refresh token | Rejected |
| Refresh token rotation reuse | Handled per refresh token policy, never confused with device polling |
| Device JWT access token has wrong issuer/audience | RS rejects |
| Opaque access token `active=false` | RS rejects |
| Token has right scope yet wrong tenant/owner | RS rejects |
| DPoP/mTLS-bound token lacks sender proof | RS rejects |
| Factory reset / ownership transfer | Wipes old transactions/tokens, revokes grant when needed |

### 23.1. Test layers

**Unit tests:** `interval` defaults/`slow_down`, monotonic deadlines, state transitions, error mapping, no secret logging.

**AS integration tests:** issue/poll/approve/deny/expire/consume, client binding, user-code rate limits, token issuance atomicity.

**Concurrency tests:** multiple simultaneous polling requests across multiple AS instances; assert no double issuance.

**End-to-end device tests:** TV UI shows URI/user code, user opens right domain in browser, authenticates/consents, TV gets tokens exactly once.

**Security/abuse tests:** controlled device-code phishing simulation, user-code enumeration, log leakage, wrong audience, stolen device code, and revocation.

Never put production codes/tokens in test fixtures, screenshots, support tickets, or CI artifacts.

## 24. Production implementation checklist

1. **Follow RFC 8628:** return `device_code`, `user_code`, `verification_uri`, `expires_in`, and `interval` when present.
2. **Separate the two codes:** secret device code for polling; easy-to-enter user code solely for verification UI.
3. **Generate with CSPRNG:** adequate entropy and uniqueness, never predictable from timestamps/user IDs.
4. **Bind transactions:** client registration, scopes/resources, state, expiry, and user approval.
5. **Controlled polling:** reuse the same device code while PENDING, respect `interval`, `slow_down`, and network backoff.
6. **Stop on terminal states:** denied/expired/cancelled/consumed never keep requesting tokens with old codes.
7. **Atomic consumption:** at most one successful exchange, even across two AS nodes and retries after network timeouts.
8. **Never use device code as refresh token:** use dedicated grant/rotation/revocation or start a new flow.
9. **Defend against user-code guessing:** rate limits, TTLs, anti-enumeration, and uniqueness within active set.
10. **Defend against device-code phishing:** clear client/scope UI, user-initiated login, consent, and stranger-code warnings.
11. **Protect device codes:** HTTPS, device-appropriate memory/storage, never log/QR/display the secret code.
12. **Client binding:** exact client ID and client authentication if confidential; never transfer codes across clients.
13. **Scope token privileges:** issuer, audience, scope, user/service principal, tenant, and ownership per policy.
14. **Protect access/refresh tokens:** TTLs, secure storage, refresh token rotation/sender constraints, and revocation when needed.
15. **Safe observability:** code-free metrics, state transition audits, replay/abuse alerts.
16. **Test failures/restarts:** lost responses, multi-poller races, AS outages, expired/denied codes, and factory resets.

## 25. References

- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): device/user codes, polling, `authorization_pending`, `slow_down`, `access_denied`, `expired_token`, and phishing/security considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client roles, token endpoint, access/refresh tokens, and client authentication.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): mitigating token theft/replay, refresh token protection, and OAuth threat models.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing access tokens and Bearer replay risks.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and `active` metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens or grants per AS policy.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation at the resource server.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting resource/audience when supported by AS.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and curbing access token replay.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): client certificate authentication and certificate-bound access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): distinguishing ID tokens, access tokens, and OIDC client semantics.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): resource permissions still must be checked by the RS.

**Remember:** **Device code reuse is only wrong when the transaction lifecycle is misunderstood or ignored.** In **RFC 8628**, a client may **poll repeatedly with the same `device_code` before a decision**, honoring `interval` and `slow_down`. Once the user approves, **at most one successful token exchange** is allowed; DENIED/EXPIRED/CONSUMED states must never be revived or used like a refresh token. Protect **both device codes and user codes**, defeat guessing/phishing, enforce client binding and atomic consumption; after obtaining tokens, APIs still validate **issuer, audience, scope, lifetime, and data permissions**.
