# Conditions for Issuing Sessions and Tokens After MFA Completion

## 1. The Crucial Question: Is "MFA Succeeded" Enough to Log In?

A user enters a password, followed by a six-digit TOTP code. The system displays "MFA succeeded" and issues a login cookie. That sounds reasonable, yet critical questions remain: **Did the verified code belong to the right account? Was the MFA request still valid? Was the code already used previously? Could the login session be swapped or hijacked? For which application and privileges was the token issued?**

MFA is part of **proving control over an identity**; **session issuance** or **token issuance** is a separate security decision immediately following it. If that boundary is poorly designed, the system may grant full access right after the password, when MFA proof came from another transaction, or after a user was tricked into authenticating through a spoofed page.

This lesson belongs to the **Secure Authentication Flow Design** chapter in Multi-Factor Authentication (MFA). It describes **general security principles**, independent of programming language, framework, or identity provider.

After studying, you will be able to:

1. Distinguish **pending authentication sessions**, **MFA-completed sessions**, **session cookies**, **access tokens**, **ID tokens**, and **refresh tokens**.
2. State the **mandatory conditions** before transitioning from MFA-pending state to full access privileges.
3. Design context-bound session/token issuance and validation, preventing **session fixation**, code replay, and concurrency discrepancies.
4. Understand how **method, assurance level, and authentication timestamp** are conveyed and verified in SSO/OIDC systems.
5. Know when **reauthentication/step-up**, session revocation, and token-compromise response are required.

## 2. Objects Easily Conflated

| Object | Primary Role | What Must Not Be Inferred |
|---|---|---|
| **Account/subject** | Identity the system intends to authenticate | Email or username alone does not prove identity |
| **Authenticator** | Secret, device, or mechanism proving a factor | Two screens do not inherently equal two factors |
| **MFA evidence** | OTP, WebAuthn signature, protocol push confirmation... | "Having a valid code" does not guarantee proof for the current transaction |
| **Pending authentication transaction** | Binds account, method, and in-progress verification state | Must not be treated as a fully logged-in session |
| **Server-side session** | Authenticated state maintaining ongoing access | Existing session does not prove MFA was just performed |
| **Session cookie** | Browser-side value used to look up a session | Cookie is not a fresh MFA factor |
| **Access token** | Credential presented to call resources/APIs within permitted scope | Not default proof that bearer just performed MFA |
| **ID token (OIDC)** | Assertion about an authentication event for a specific client app | Never use in place of an access token to call APIs |
| **Refresh token** | Credential to request new tokens per policy | Refreshing tokens does not implicitly re-run MFA |

**Example:** A browser may hold an "MFA in progress" cookie to maintain the transaction. This cookie must carry **very narrow privileges**: render the challenge, submit proof, or cancel login. It must **not** unlock account APIs, personal data, or administrative actions.

### 2.1. Authentication Differs from Authorization

**Authentication** decides whether a subject satisfies authentication requirements. **Authorization** decides which resources/actions that subject may use. After MFA completion, the service must still verify **good account standing**, valid permissions, target application, and grant policy; there is no rule saying "passed MFA grants all permissions."

## 3. Secure State Model

A design should explicitly represent the **privilege-elevation boundary** from incomplete verification to full verification.

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Pending: Valid initial auth step
    Anonymous --> Denied: Check failed
    Pending --> Pending: Secondary proof invalid, retries remain
    Pending --> Denied: Expired / limit exceeded / cancelled
    Pending --> Verified: Valid MFA and policy satisfied
    Verified --> SessionIssued: Create new session / issue approved tokens
    Verified --> Denied: Issuance failed / policy changed
    SessionIssued --> StepUpPending: Sensitive action requested
    StepUpPending --> SessionIssued: Step-up succeeds, update assurance
    StepUpPending --> Denied: Expired / failed per policy
    SessionIssued --> Revoked: Logout / revoked / expired
    Denied --> [*]
    Revoked --> [*]
```

The diagram separates **having verified MFA** from **having issued service credentials**. Both can occur closely together, yet every condition must remain consistent: if a secure session/token cannot be created, never return a full-privilege token "temporarily."

### 3.1. Pending State Is Not a Login Session

After a valid password, the system may create a random, time-limited, server-stored `auth_transaction_id` or a tightly restricted pre-auth session. That record must bind **account ID**, required authentication methods, completed steps, attempt limits, and anti-replay parameters.

Never turn a pre-auth session cookie/ID into a **full session** simply by flipping a browser-side flag. API privileges unlock **only after** the server confirms the result and issues full credentials per policy.

### 3.2. An Authentication Transaction Must Never "Wander"

If a user opens two tabs logging into two accounts, an OTP or verification result from tab A must **never** activate tab B's account. Matching must run from **proof → transaction → fixed account ID → policy**. Never trust client-sent `user_id`, `mfa_ok`, or `role` fields as decision sources.

## 4. Mandatory Conditions Before Issuing a Full Session

| Condition | Server/Verifier Check | What If It Fails? |
|---|---|---|
| **Right account** | Fixed account bound to transaction, unaltered by client input | Do not issue session |
| **Valid initial step** | Initial proof valid and within the same transaction | Do not issue session |
| **MFA truly completed** | Registered factor verified, including factor/UV per policy | Do not elevate privileges |
| **Proof matches context** | Challenge/nonce, RP ID/origin, session, or purpose per method | Reject mismatched response |
| **Unexpired, un-replayed** | Transaction still valid; OTP/challenge/approval not reused | Reject or cancel transaction |
| **Within attempt limits** | Rate limit, anti-brute-force, and lock state per policy | Prevent unlimited guessing |
| **Assurance level met** | Two appropriate factor types or multi-factor authenticator; current risk policy | Step-up or reject |
| **Account permitted access** | Not locked/revoked; valid status and permissions | Never grant access beyond policy |
| **Valid target and scope** | App/client, redirect URI, audience, scope, resource per policy | Never issue token to wrong target |
| **Issuance immune to state races** | Transaction completes once, session/full privileges issued consistently | Reject duplicate or unverified issuance |

Checks must rely on **server-side data or assertions from a trusted identity provider**, never UI states such as "Continue button enabled," "Success page shown," or a self-declared JSON `mfa_completed: true`.

### 4.1. "Valid MFA" Is a Policy Determination

Entering two passwords or a password plus security questions generally remains only a **knowledge factor**. A FIDO2 key requiring only touch (*user presence*) does not itself confirm **user verification** via PIN/biometric. If policy requires a multi-factor authenticator, the verifier must verify the **exact proof type and flags/protocol**.

This condition must be evaluated at issuance time, not solely at account setup. Having two **enrolled** authenticators on an account does not mean the current session **used** two factors.

### 4.2. Never "Fill In Missing Data"

If `auth_time`, assurance level, or the method required by a mandatory policy cannot be determined, **never assume the best value**. Deny privileges requiring that level or require reauthentication/step-up. Losing connectivity to the verifier/MFA service is likewise no reason to issue a full session based solely on a valid password.

## 5. Verifying the Right Evidence per MFA Method

Session issuance may run only after the verifier has **concluded on evidence for that exact pending transaction**.

| Method | What to Verify | Limitations to Recognize |
|---|---|---|
| **TOTP** | Code from linked seed matching allowed time window; attempt limits and anti-replay on same code/step | Code can be phished and relayed in real time |
| **HOTP** | Seed, approved counter/sync window; atomically advance counter upon acceptance | Improper counter updates can allow code reuse |
| **SMS/out-of-band OTP** | Code/challenge matches account, registered channel, expiry, purpose, attempts, single-use | SIM/channel hijack, code forwarding; assurance depends on standard |
| **Push approval** | Pending request belongs to right account/device, challenge/transaction ID, valid approval state | Push fatigue; number matching does not create phishing resistance |
| **FIDO2/WebAuthn** | Signature with registered public key; challenge, origin, RP ID, credential, and UP/UV per policy | Strong phishing resistance when checked properly; does not protect issued sessions on its own |

### 5.1. TOTP: "Right Code" Is Insufficient If Transaction Is Wrong

The verifier must combine the **OTP code** with the seed of the **account being authenticated**, allowed time/window, and usage state. If the same code was already accepted, reject reuse per anti-replay requirements. In multi-instance systems, replay control cannot live only in one server's RAM.

Never store plaintext TOTP seeds or OTPs in logs. Never apply a code entered by a user to another account simply because codes happened to match. Short code lifetimes **do not defeat AiTM** if the victim is tricked into entering it and the attacker relays it immediately.

### 5.2. WebAuthn: Conclude from the Assertion, Not a Biometric UI Graphic

A WebAuthn authentication response must be verified per protocol, including **fresh challenge**, **valid origin**, **RP ID hash**, signature with registered public key, credential info, and **UP/UV** flags per policy. Properties like *user verified* must be confirmed by the verifier from trusted data, not a fingerprint icon shown in the UI.

Distinguish:

- **User presence (UP):** physical interaction with the authenticator; does not imply a biometric/PIN factor.
- **User verification (UV):** authenticator performs local user verification such as PIN/biometric per capability and policy.
- **Registered credential:** public key and credential ID bound to the account; never an arbitrary public key supplied in the request.

Never issue a login session because a passkey **registration** succeeded if the flow still requires **authentication** or separate issuance policy. Registration and authentication are distinct events serving distinct purposes.

## 6. Consistent Session Issuance: Language-Agnostic Pseudo-Flow

Below is **policy pseudocode**, not a framework API or specific implementation. It highlights verification checkpoints and the **privilege-elevation boundary**.

```text
BEGIN_LOGIN(account_identifier):
    resolve account per anti-enumeration rules
    verify initial factor
    create auth_transaction:
        id = unpredictable random
        account_id = fixed account
        method_required = account + resource policy
        initial_proof = verified
        status = PENDING_MFA
        expires_at = short deadline
        attempts_remaining = limit
    return capability to complete transaction ONLY with pending privileges

COMPLETE_MFA(transaction_id, authenticator_response):
    read transaction from trusted store and verify binding to pending session
    if no longer PENDING_MFA or expired: reject
    verify response against right account's authenticator
    check replay, rate limits, method, and policy assurance
    verify account remains valid and session issuance is permitted
    in one consistent/atomic operation:
        mark transaction consumed (cannot be reused)
        create NEW session with fresh random id, fixed account_id
        record authentication_time, method, assurance, and policy version
        set appropriate expiry/idle timeout
    issue approved cookie/token for exact client/audience/scope
    if issuance fails: do not return full-privilege credentials

ON_ANY_ERROR:
    do not turn PENDING_MFA into authenticated
    do not issue full session/access token/refresh token
    record audit event with sensitive data sanitized
```

**Atomicity is required:** If two concurrent requests submit the same proof, only one may consume the transaction successfully; the other must fail. Depending on design, creating the session record and updating the transaction must be protected by a database transaction or trusted coordination mechanism. If sending the HTTP cookie over the network fails **after the session was created**, the system needs a short TTL for unused sessions and proper cleanup; HTTP delivery cannot be wrapped inside an absolute database transaction.

**Never issue full tokens first and "revoke if OTP fails."** The window before revocation is an unauthorized access window. If a temporary token must coordinate the MFA step, it must be **strictly scoped to authentication endpoints only**, with zero scope to read/modify user resources.

### 6.1. Preventing Session Fixation

Attackers sometimes try to trick victims into using a session ID the attacker already knows. When transitioning from unauthenticated or pending to authenticated, the system must **create/rotate the session identifier**, never keeping a session ID that might have been "fixed" before login.

In some designs, the server creates an **entirely new session**, copies only necessary data such as account/assurance, revokes pending session privileges, and discards unneeded temporary state. Never copy arbitrary old session data or client-supplied privileges into the new session.

### 6.2. Avoid Permanent "MFA Passed" State in the Browser

JavaScript variable `mfaPassed=true`, localStorage `isAdmin=true`, or integrity-unprotected cookies are not trusted sources. If using signed stateless sessions, verify signature, issuer, audience, expiration, and relevant claims on use; every **assurance level** also has time and context bounds, never lasting forever.

## 7. Post-MFA Session Cookies: Configuration and Lifecycle

For server-stateful web apps, issue an **unpredictable session ID** inside a protected cookie. The cookie is only **one form of session credential**; the system must manage the full server-side record lifecycle.

Illustrative header:

```http
Set-Cookie: __Host-session=<opaque-random-session-id>; Secure; HttpOnly; Path=/; SameSite=Lax
Cache-Control: no-store
```

`<opaque-random-session-id>` is a placeholder, not a real ID. The `__Host-` prefix requires `Secure`, `Path=/`, and **no `Domain` attribute** in supporting browsers, helping lock the cookie to its exact hostname. Choose `SameSite=Lax` or `Strict` per actual flows; `SameSite=None` requires `Secure` and introduces cross-site risks/dependencies.

| Control | Purpose | Key Reminders |
|---|---|---|
| **Strong random ID** | Hard to guess another user's session | Never use account IDs, timestamps, or predictable strings |
| **Rotate ID after MFA** | Prevents fixation via prior ID | Never promote a pre-auth ID into a full-auth ID |
| **`Secure`** | Send cookie only over proper HTTPS | Also requires HSTS/TLS and correct reverse-proxy config |
| **`HttpOnly`** | Restricts JavaScript cookie reads | Does not stop all session theft such as malware or AiTM elsewhere |
| **`SameSite` + CSRF protection** | Limits unintended cross-site cookie sending | SameSite does not replace all CSRF/origin checks |
| **Host-only cookie, tight path** | Limits where cookies are sent | Avoid unnecessarily broad `Domain` |
| **Idle + absolute timeout** | Caps useful session duration | Never rely solely on browser cookie expiry |
| **Server-side revocation** | Ends session rights on logout/incident | May also need to block related refresh tokens/IdP sessions |
| **Session inventory/audit** | Detects anomalous logins | Never log raw session IDs in general logs |

### 7.1. When Is a Session Considered MFA-Verified?

The session must store **verified metadata** (e.g., assurance level, method, `auth_time`, related step-ups, and policy validity window). When an API requests a high-risk action, the server must check **whether the current level still suffices**. A session sufficient to view a dashboard may be insufficient to change recovery email, transfer money, or enroll a new authenticator.

**Extending a session** because the user remains active must never endlessly extend the "just did MFA" timestamp. Authentication freshness and session lifetime are **two distinct clocks**.

### 7.2. Cookies and CSRF After MFA

If browsers attach cookies automatically to requests, state-changing actions need suitable **cross-site request forgery (CSRF)** defenses: anti-CSRF tokens or design-appropriate origin/site checks, method/Content-Type restrictions, and never mutating state via arbitrary GET requests.

Completed MFA does not stop a malicious site from tricking a browser into sending credentialed requests to the real app. Especially operations like **adding authenticators, changing recovery, or issuing access tokens** must not rely on cookies alone while bypassing CSRF/reauthentication boundaries.

## 8. Access Tokens, ID Tokens, and Refresh Tokens After MFA

When using OAuth 2.0/OpenID Connect (OIDC), distinguish **who issues tokens**, **whom each token is for**, and **where MFA is checked**.

| Type | Audience / Consumer | What Recipient Must Verify | Frequently Missed Risk |
|---|---|---|---|
| **ID token (OIDC)** | Assertion for the **client** describing user authentication | Signature/issuer, client audience, expiry, nonce if applicable, subject, and relevant claims | Using ID token as a bearer token to call APIs |
| **Access token** | Presented to **resource server/API** for authorized access | Verification per format (signed JWT or opaque token via suitable mechanism), issuer, audience, expiry, scopes/permissions, and subject | Treating any valid token as granting all access or implying MFA |
| **Refresh token** | Presented to **authorization server** for new access tokens | Client policy, expiry, anti-copy/replay protection, and granted privileges | Long-lived token; repeatedly refreshing without checking assurance when needed |
| **App session cookie** | Browser-held credential for website session | Server-side session ID and state, permissions, expiry, and step-up rules | Stolen or fixed prior to MFA |

An MFA login **does not automatically grant access** to every API. The authorization server issues tokens for **approved clients, audiences, scopes, and lifetimes**. The resource server must validate tokens and required permissions per policy; **never** accept a token simply because it arrived after an MFA screen.

### 8.1. Token Issuance Order

For a user flow **requiring MFA before receiving access**, the authorization server must satisfy authentication policy before issuing:

- Authorization code/token for the login request that achieved the required level;
- Access token scoped only to approved resources/servers;
- ID token (if OIDC) carrying verified authentication scope and method assertions per the IdP/client contract;
- Refresh token **only when policy permits**, with dedicated protections and lifecycle.

In the OAuth Authorization Code Flow, the authorization code is a **temporary credential** exchanged at the token endpoint, not an access token. The client must verify binding and anti-forgery controls such as **`state`**, valid redirect URI, and **PKCE** per flow/client type. In OIDC, verify **`nonce`** when used and validate the ID token per spec. Never skip client/token checks just because the IdP UI displayed MFA success.

### 8.2. Methods and Assurance in OIDC

An ID token may contain:

- **`sub`**: subject identifier per IdP;
- **`auth_time`**: user authentication timestamp per OIDC rules;
- **`amr`**: authentication method info, when supported by the provider;
- **`acr`**: achieved authentication context class reference, when supported and reliably defined;
- **`iss`, `aud`, `exp`, `iat`**: issuer, audience, and relevant timestamps.

**Never assume `amr`/`acr` claims are always present, uniform across vendors, or that `amr: ["mfa"]` alone suffices.** Applications need explicit contracts for values, trust sources, assurance levels, and validation rules. If an action demands phishing-resistant MFA, a generic `"mfa"` string may fail to prove it.

| Signal in Token | Accurate Interpretation |
|---|---|
| Recent `iat` | **Token** was recently issued; user did not necessarily just perform MFA |
| Old `auth_time` | Authentication may have happened long ago, even if current token is valid |
| Well-defined `amr` values | May describe method used; still evaluate assurance and policy |
| `acr` meets trusted policy value | Can guide assurance decisions if IdP/RP contract defines it clearly |
| Missing `auth_time` when policy needs freshness | Cannot infer from `iat`; require reauthentication or deny |

**Example:** A finance app receives a new ID token at 16:00, yet `auth_time` shows actual authentication occurred at 08:00. If money transfers require recent reauthentication, the app must not treat the 16:00 token as proof the user just completed MFA again.

### 8.3. Receiving SSO Results: Relying Party Must Re-Verify Conditions

An application relying on an IdP for MFA must validate tokens/assertions from a **trusted IdP**, for the **right client**, unexpired, and without flow substitution; then check required assurance/freshness info. It may ask the IdP to reauthenticate using appropriate protocol mechanisms (e.g., `max_age`, `prompt`, or authentication context requests), **but must verify the returned result** rather than treating an SSO redirect as proof.

Because SSO cookies can be reused, an IdP can log a user in **without requesting a fresh factor**. Therefore distinguish "the app got a valid ID token" from "the user just completed MFA at the required level."

## 9. Refresh Tokens Do Not Refresh MFA Assurance

Refresh tokens keep UX smooth without prompting for re-login whenever access tokens expire. Yet **exchanging a refresh token for a new access token** uses an existing credential and **does not inherently produce fresh MFA proof**.

Example:

```text
09:00  User completes MFA → IdP issues session and tokens
10:00  App uses refresh token → new access token
11:00  App keeps refreshing → new access token
16:00  User requests changing MFA factor
       → policy checks most recent authentication timestamp
       → may require reauthentication/step-up
```

If an app inspects only the **newly minted access token**, it can overlook the age of the original authentication event. Enforce **token lifetime**, **session lifetime**, **MFA freshness**, and **per-operation time limits** together.

### 9.1. Refresh Token Limits and Protections

Apply depending on client type and policy:

- Do not issue refresh tokens when the flow does not need or allow them; issue only for approved clients and scopes.
- Protect in suitable storage; keep out of URLs, logs, repositories, or static source code.
- Use **refresh token rotation with reuse detection** or **sender-constrained tokens** where supported/appropriate, especially for public clients per current OAuth security practices.
- Enforce lifetimes, session caps, and revocation on logout, lost device, credential changes, or suspected compromise.
- Never let client A's refresh token be used by client B or sent directly to APIs as an access token.

**Revocation note:** Self-contained JWT access tokens can remain valid until expiry unless resource servers check revocation status or use another mechanism. Revoking a refresh token blocks future tokens, yet **does not guarantee all already-issued access tokens immediately stop working**.

## 10. When Is Reauthentication or Step-Up Needed?

MFA at login does not mean every action in the session counts as **freshly** authenticated. Sensitive actions may require higher assurance or verification close to execution time.

| Action | What May Be Needed? | Why? |
|---|---|---|
| View routine dashboard | Authenticated, unexpired, authorized session | Lower risk |
| Change password, recovery email, add passkey | Reauthentication/step-up commensurate with account value | Prevents session hijackers from establishing persistent access |
| Grant admin privileges, create broad API token | Phishing-resistant MFA or higher assurance per policy, audit | Reduces privilege-escalation risk |
| Transfer funds or approve large transaction | Context checks, reauthentication, and where appropriate **approval bound to transaction** | "Logged in with MFA" does not prove approval of specific amount/recipient |
| Access from anomalous device/network risk | Supplemental checks, session restriction, or denial | Risk varies with context |
| Recovery when all authenticators are lost | Independent, controlled recovery workflow | Cannot use old cookies or weak email to silently skip MFA |

**Step-up must alter policy decisions**, not merely pop up a modal saying "Agree." Evidence must bind to the **exact user, session/request, assurance level, and action**; on success the server updates assurance state or issues a new appropriately bounded credential.

When stepping up to high privileges, **rotate the session ID or issue a new protected credential** where needed to prevent fixation, and never let high-privilege sessions live indefinitely. Approved actions may need binding to the **exact transaction** rather than permitting all sensitive actions after one verification.

## 11. Threat Model at the Session/Token Issuance Boundary

| Scenario | Exploited Design Flaw | Corresponding Defense |
|---|---|---|
| **MFA bypass** | API unlocks after valid password, before OTP | Minimal pending privileges; server-side MFA completion check |
| **Session fixation** | Promoting old pre-auth session ID to full session without rotation | Mint new ID at auth boundary, revoke/restrict old ID |
| **OTP replay** | Letting same code/challenge activate multiple sessions | Per-account/transaction anti-replay, atomic updates |
| **Transaction swap** | OTP from tab/account A used for account B | Transaction binding to fixed account and specific request |
| **Phishing/AiTM** | TOTP relayed to real IdP while still valid | Prefer phishing-resistant WebAuthn/FIDO2; monitor sessions and risk |
| **MFA fatigue** | Push approved due to confusion or harassment | Verify exact challenge, throttle push, phishing-resistant methods |
| **Token substitution** | Client/API accepts token meant for another app | Verify issuer, audience, client, signature, and purpose |
| **MFA downgrade** | Weak fallback still grants privileges like strong MFA | Bind assurance to verified method; enforce policy on all entry points |
| **Post-MFA session hijack** | Bearer cookie/token leaked and reused | Protect tokens, timeouts, risk checks, session revocation |
| **CSRF on sensitive actions** | Browser sends cookies automatically, server skips intent check | CSRF/origin protection, reauthentication for critical changes |
| **Race condition** | Two completions of the same pending transaction both succeed | Atomic transaction state and consumption |
| **Partial-success failure** | MFA backend fails yet system issues full tokens | Fail closed; never grant access without verified conditions |

### 11.1. Phishing-Resistant MFA and Stolen Sessions Are Separate Threats

WebAuthn verifying **origin/RP ID** stops attackers from tricking users into producing proofs usable on a different domain. Yet the session cookie issued by the app **after authentication** is a separate credential. A cookie stolen via malware, app vulnerabilities, or other paths can still be abused without proper binding/revocation controls.

Hence claiming "we use passkeys so we don't need to protect cookies" is false. Likewise, marking a cookie `HttpOnly` does not guarantee sessions cannot be stolen by other means.

### 11.2. Handling Accounts Authenticated Just Before Revocation

While a user types an OTP, an admin might lock the account or revoke the credential. Issuance must **recheck account/policy status at commit time** or have an equivalent consistency mechanism, rather than relying purely on a snapshot from flow start.

If an authenticator is removed mid-flow, proof from that authenticator must not still be accepted as though enrolled. In distributed systems, define state sync, cache bounds, and behavior when the primary source is unavailable.

## 12. Three Practical Deployment Scenarios

### Scenario A — Customer Portal Using Password + TOTP

**Target flow:**

1. Customer enters username/password over HTTPS. Backend verifies password and issues only a short-lived **`PENDING_MFA` transaction**.
2. Page requests TOTP; code is verified using the seed of the **exact customer fixed** in the transaction.
3. Backend checks expiry, attempt limits, anti-replay, and policy; account is not locked.
4. Backend consumes the transaction once, **generates a new session ID**, stores `auth_time`/assurance, and sets `Secure; HttpOnly; SameSite` cookies per config and scope.
5. Profile page opens only after the new session is verified. A login from another browser is a **separate transaction**.

**Intentional negative tests in lab:** try hitting profile APIs with the pending cookie, reusing the same code/transaction, swapping account ID in the form, keeping a pre-auth cookie and logging in again, or sending two completion requests simultaneously. Correct outcome: **no access before MFA**, no target account swap, and no double commit from one transaction.

### Scenario B — Enterprise App Using SSO/OIDC

**Context:** Employee logged into the IdP in the morning and opens an administrative app in the afternoon. The app requires high assurance for role-granting functions.

The app initiates authentication via a properly protected OIDC flow, requesting appropriate assurance/reauthentication if needed. On return, it verifies **state, code/PKCE, ID token, issuer, audience, nonce where applicable, and trusted assurance/freshness data**. If the IdP merely reused an SSO cookie and fails requirements, the app must **require step-up or deny the function**, never setting `mfa=true` in the session merely because an IdP redirect occurred.

**Outcome:** Employee can view regular content with a valid session, while privilege-granting opens only when assurance/freshness meets that specific function's policy. Access tokens calling APIs must match allowed audience/scope; ID tokens are never used as access tokens.

### Scenario C — Suspected Session Hijacking After MFA Success

**Context:** IdP logs MFA success at 09:00. At 09:08, anomalous requests use the issued session from an unrecognized device/network path.

Do not jump to concluding TOTP or WebAuthn was broken. Root cause could be **session hijacking**, malware on the endpoint, phishing relay, or inaccurate context logging. Responders should correlate **sign-in, MFA, session issuance, refresh/reuse, and post-login actions**.

When signals warrant per policy, revoke sessions/refresh tokens, check for credential changes or new authenticators, secure the endpoint, and notify the user. **Changing the password does not automatically invalidate every issued cookie**; invoke the system's explicit revocation mechanism.

## 13. Revocation, Expiration, and Session/Token Monitoring

Successful issuance is only the **start of the lifecycle**. Afterward, the system must constrain usage and revoke when risk state changes.

### 13.1. Reasons to End or Downgrade a Session

- User logs out, locks the account, or requests signing out all devices.
- Suspected compromise of credentials, authenticators, cookies, or refresh tokens.
- Permission/group changes leaving the current session ineligible for prior functions.
- Expiration of **absolute lifetime**, **idle timeout**, or MFA/step-up freshness window.
- Device lost, session from compromised endpoint, or risk policy demands reauthentication.

Revoking an app session and revoking an IdP session can be **two separate operations**, especially in SSO. Logging out of one app does not always invalidate sessions for other apps at the IdP. During incidents, identify every credential type still accepted.

### 13.2. What to Record in Audit Logs

Log appropriately for privacy and policy: protected account ID, non-sensitive transaction ID, verified method/assurance, issuance timestamp, client/audience, success/failure status, step-up/refresh/revoke events, and necessary risk signals.

**Do not log** passwords, OTP seeds, active OTP codes, authorization codes, plaintext access/refresh tokens, session cookies, or private keys in logs, support tickets, or analytics tools. To correlate events, use **event identifiers** or appropriate one-way/masked references, never real bearer tokens as tracking keys.

### 13.3. Detecting Policy Failures

Watch for anomalous patterns:

- Multiple full sessions emerging from **one** pending transaction.
- Sensitive APIs accessed by sessions that only completed password verification.
- Spikes in failed TOTP attempts or denied pushes prior to session issuance.
- Tokens accepted with unexpected audience/scope.
- Administrative activity from sessions with `auth_time` older than policy permits.
- Sessions continuing activity after revocation or account lock events.

Distinguish **signals** from **confirmed compromise**. VPNs, new devices, and clock skew can trigger false positives; deny/revoke decisions must rely on policy and multiple data points.

## 14. Common Implementation Mistakes

| Symptom | Likely Cause | How to Check or Fix |
|---|---|---|
| Dashboard accessible before OTP | Full-privilege cookie/token issued right after password | Separate pending and full-auth; enforce checks on every server API |
| Valid OTP yet multiple sessions created | Transaction not consumed atomically | Reliable lock/transaction or compare-and-set |
| Same session ID kept after MFA | Session not rotated at auth boundary | Mint new ID, terminate pre-auth ID privileges |
| API accepts ID token | OAuth/OIDC token purposes conflated | Enforce proper token type and resource audience |
| Refresh token grants access when MFA is stale | Relies on new token's `iat` | Inspect `auth_time` and reauthentication policy |
| Clicking Back after OTP error still grants access | Frontend holds `mfaPassed` flag | Auth/authorization decisions mandatory on backend |
| SSO redirect treated as MFA | IdP assurance/freshness unchecked | Verify assertion and require real step-up |
| MFA changes vulnerable to CSRF | Auto-sent cookies trusted without request validation | CSRF/origin protection and reauth per policy |
| Logout leaves access token usable | JWT still unexpired without revocation check | Appropriate TTL, revocation/introspection, or policy blocking |
| MFA service outage still mints tokens | Fail-open configuration | Fail closed for MFA-required privileges; separate recovery design |
| Account still hijacked despite TOTP on fake site | OTP relayed in real time | Prefer phishing-resistant FIDO2/WebAuthn and protect sessions |

## 15. Guided Scenario Exercises

### Exercise 1 — Cookie Already Issued After Password

**Prompt:** An app creates a full cookie right after password verification, then displays a TOTP form. APIs only check for a valid cookie.

**Answer:** Wrong privilege boundary: users without completed MFA can call APIs. Use a **restricted pending transaction**, verify OTP server-side, and only then issue a full-privilege session.

### Exercise 2 — Same OTP Used Twice

**Prompt:** Two concurrent requests submit the same TOTP code for one transaction. Both receive new sessions.

**Answer:** Enforce atomic **replay** and **transaction consumption** controls. The accepted time step/code and transaction completion state must update consistently; only one request may succeed.

### Exercise 3 — Two Tabs, Two Accounts

**Prompt:** User opens tab A logging into Mai and tab B logging into Lan; client submits `account_id=Lan` alongside Mai's code.

**Answer:** The account ID for session issuance must come from the **server-bound transaction**, never the form. Proof mismatching the transaction is rejected; no Lan session is issued.

### Exercise 4 — Unlocking FIDO2 with a Single Touch

**Prompt:** Policy requires a multi-factor cryptographic authenticator, yet the website only checks WebAuthn signature and UP, skipping UV.

**Answer:** Checking signature and UP does not prove **local user verification** when policy requires it. Verifier must require/verify UV and matching assurance attributes; never infer from the key having a touch button.

### Exercise 5 — ID Token Used to Call APIs

**Prompt:** An API accepts any IdP-signed JWT with a valid `sub`, including an ID token issued for another client.

**Answer:** The API must validate **exact token type/purpose**, issuer, audience, expiry, scope/permissions, and required bindings. OIDC ID tokens for clients do not replace access tokens; a valid signature is insufficient.

### Exercise 6 — Fresh Token, Stale MFA

**Prompt:** A refresh token mints a new access token at 17:00; last MFA occurred at 08:00. Recovery email changes only check that `iat` is recent.

**Answer:** `iat` reflects **token issuance time**, not user authentication time. Check `auth_time`/trusted assurance claims and require step-up if policy demands fresher evidence.

### Exercise 7 — Logged Out Yet Token Lives On

**Prompt:** User logs out and browser clears cookies. A previously copied access token still calls APIs.

**Answer:** Clearing client cookies does not revoke every bearer access token. Apply **lifetime policies, revocation/introspection, or blocking mechanisms**, and handle refresh tokens and IdP/app sessions per incident scope.

### Exercise 8 — MFA Service Unresponsive

**Prompt:** Password succeeds yet the OTP verifier is disconnected. Someone proposes granting a 10-minute full session to avoid disrupting users.

**Answer:** Never grant MFA-required privileges **without valid proof**. Fail closed, notify of outage, or direct to **approved backup factors/recovery paths**; never turn infrastructure errors into bypasses.

## 16. Pre-Issuance Checklist for Sessions and Tokens

- [ ] Distinguished **pending authentication**, **MFA verified**, **full session issued**, and **step-up**.
- [ ] All data/admin APIs verify permissions server-side, never relying on UI state.
- [ ] MFA proof verified against **right account, authenticator, transaction, method, and policy**.
- [ ] Attempt limits, expiry, anti-replay, and single-use/atomic transaction handling exist.
- [ ] Checked **assurance level and risk conditions** properly; never count screens as factors.
- [ ] When using WebAuthn, verify **challenge, origin, RP ID, signature, UP/UV** per requirements.
- [ ] When using OTP/push, verify right transaction, expiry, attempts, and address phishing/replay per risk model.
- [ ] No full session/token issued while MFA is pending or verifier errors.
- [ ] Generate/rotate **new random session ID** upon elevation; invalidate pending session privileges.
- [ ] Cookies have **Secure, HttpOnly, SameSite, appropriate host/path scope**, with TLS and CSRF defense.
- [ ] Sessions enforce **idle/absolute timeouts**, separate MFA freshness tracking, and revocation capability.
- [ ] Access tokens issued for **right audience, scope, privileges, and client**, never conflated with ID tokens.
- [ ] With OIDC/SSO, validate **issuer, audience, signature, nonce/state/PKCE per flow**, assurance, and `auth_time` when policy requires.
- [ ] Refresh tokens never treated as fresh MFA; have lifetimes/rotation or equivalent protections and revocation plan.
- [ ] Sensitive actions enforce **reauthentication/step-up** and transaction-bound confirmation where needed.
- [ ] On logout, account lock, lost device, or suspected hijack, know **which credentials/sessions to revoke**.
- [ ] Logs/audits suffice for investigation without storing passwords, OTPs, private keys, session cookies, or real bearer tokens.
- [ ] Tested negative cases: skipping OTP, wrong account, code reuse, concurrent requests, wrong token audience, stale sessions, and disconnected IdP.

## 17. References and Summary

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication factors, authenticator management, assurance levels, reauthentication, and sessions.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login design, reauthentication, and error handling.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA verification, methods, bypass vectors, and recovery.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, cookies, fixation, timeouts, and session lifecycle.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): protecting cookie-authenticated requests.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, `auth_time`/`acr`/`amr` claims, nonce, and login result verification.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): protecting authorization codes, clients, refresh tokens, and OAuth risks.
- [OAuth 2.0 Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) and [Token Revocation — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009): mechanisms supporting token state checking/revocation per design.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): challenge, RP ID/origin, signature, and UP/UV.

Standards evolve across versions; when implementing a specific IdP, OAuth server, or framework, cross-check the **specification and documentation of that exact version**, particularly regarding `acr`/`amr` semantics, token lifetimes, and revocation capabilities.

**Conclusion:** MFA does not end securely merely because a screen displays "success." **Issue full sessions and tokens only after the server accurately verifies identity, MFA evidence, transaction context, assurance level, risk, and target permissions.** Thereafter issue new credentials safely, govern sessions/tokens, enforce step-up when needed, and retain revocation control. That boundary determines whether MFA truly protects accounts or merely acts as a bypassable UI step.
