# End-to-End Practice: Preventing Phishing and Replay

## 1. Context

An enterprise has an employee portal, an administrative application, and internal APIs. Employees sign in using passwords and OTPs; administrators use additional MFA. Some applications support passkeys, though inconsistently. Operations discovered:

- Employees received fake login pages closely resembling the official portal.
- Several accounts were accessed immediately after users entered passwords and OTPs on the fake site.
- OAuth callbacks were replayed multiple times, and some APIs received duplicate requests.
- Users received MFA push prompts they did not initiate.
- The help desk could alter factors after verifying easily guessable personal info.

The security team needs to redesign authentication flows to mitigate phishing and replay from the moment a user starts signing in until a session or API request is accepted.

Two goals of this exercise:

1. **Phishing resistance:** bind authentication proof to the exact website/service the user intends to access, reducing an attacker's ability to relay credentials to a spoofed domain.
2. **Replay resistance:** bind challenges, codes, assertions, tokens, or requests to the exact transaction, principal, purpose, and lifetime.

Within **SECURITY_AUTHENTICATION_FUNDAMENTALS**, these two goals tie together passwords, MFA, passkeys/WebAuthn, OAuth/OIDC, tokens, sessions, API authentication, and account recovery. No single control solves everything; the entire chain of trust boundaries must be protected.

## 2. Objectives and Scope

After this practice, learners can:

- Distinguish phishing, credential relay, session theft, CSRF, and replay.
- Identify trust boundaries, attacker capabilities, and assets to protect.
- Select authentication methods matched to phishing risk.
- Explain why passkey/WebAuthn resists phishing better than passwords and OTPs.
- Design challenge-response with nonce, expiry, audience/origin binding, and single-use semantics.
- Protect OAuth/OIDC callbacks using `state`, `nonce`, PKCE, and issuer binding.
- Protect sessions, recovery flows, and API requests against replay.
- Build negative tests and an incident response plan when credentials/sessions leak.

Scope covers browser login, MFA, WebAuthn/passkeys, OAuth/OIDC callbacks, session cookies, account recovery, and an API with request signing. Specific configurations must follow actual protocol profiles, platforms, and policies.

## 3. Threat Model

### 3.1. Assets

| Asset | Risk |
| --- | --- |
| Password | Entered on spoofed domains, reused, or stolen by malware. |
| OTP/TOTP or push approval | Relayed in real time or abused via MFA fatigue. |
| Passkey credential | Abused if origin/RP ID or account mapping is checked improperly. |
| OAuth authorization code | Intercepted, swapped, or replayed if unbound to client, redirect URI, and PKCE. |
| ID Token/access token | Misused across wrong issuer, audience, purpose, or replayed. |
| Session cookie | Stolen, fixated, or reused from another device. |
| Recovery token/factor | Hijacked to reset passwords or enroll an attacker's authenticator. |
| API request signature | Replayed if missing timestamp, nonce, body binding, or replay state. |

### 3.2. Attacker Capabilities

Assume an attacker can:

- Register lookalike domains and send links via email/chat.
- Stand up a reverse proxy to relay interactions between victim and real service.
- Capture passwords, OTPs, or confirmation codes users type into fake pages.
- Observe or extract certain requests/responses from controlled endpoints, misconfigured logs, or malware-infected devices.
- Resubmit captured valid messages while tokens/challenges remain valid.
- Send parallel requests to exploit race conditions when consuming single-use codes.
- Abuse recovery/help desk workflows or MFA fallbacks.

Do not assume attackers break properly configured TLS or compute authenticator private keys. If endpoints or user devices are completely compromised, endpoint security, session protection, and incident response are also required.

### 3.3. Trust Boundaries

~~~mermaid
flowchart LR
    U["User and authenticator"] -->|"HTTPS / WebAuthn"| RP["Browser and Relying Party"]
    RP -->|"OIDC / federation"| IDP["Identity Provider"]
    RP -->|"Access token"| API["Resource Server"]
    API --> DATA["Business data"]
    U -->|"Email / support recovery"| REC["Recovery service"]
    REC --> IDP
    A["Attacker: phishing proxy / replay client"] -.->|"Fake domain / relay"| U
    A -.->|"Replay request"| RP
    A -.->|"Replay request"| API
~~~

Each arrow is a boundary requiring peer identity, integrity, freshness, audience/purpose, and access control checks. TLS protects the transport channel yet does not prove the user is on the right domain, nor prevent valid messages from being replayed in another transaction.

## 4. Distinguishing Phishing, Relay, Replay, CSRF, and Session Theft

| Attack Type | Mechanism | Example | Core Controls |
| --- | --- | --- | --- |
| Phishing | Tricks users into submitting credentials or approving actions on a fake interface. | Link leading to a lookalike login page. | Origin-bound authentication, passkeys, domain controls, and education. |
| Real-time relay | Proxy forwards victim interactions to the real service and captures the outcome. | Victim enters password and TOTP into a reverse proxy. | Phishing-resistant MFA, WebAuthn origin/RP ID binding. |
| Replay | Resubmits a previously valid message/challenge/token/request. | Reusing an OTP, authorization code, or signed request. | Nonce, expiry, one-time use, audience, and atomic consume. |
| CSRF | Forces an authenticated browser to send unintended requests. | Malicious page triggers an email change via auto-sent cookies. | CSRF tokens, `SameSite`, Origin/Fetch Metadata, and re-auth. |
| Session theft | Steals cookies or tokens post-login. | Malware reads sessions or tokens leaked in logs. | Secure storage, cookie controls, XSS defense, short lifetime, and revocation. |
| MFA fatigue | Floods prompts until the user accidentally approves. | Repeated push notifications to a phone. | Number matching, transaction context, rate limits, and deny/report. |

Attack types can chain together. A phishing proxy can capture an OTP and relay it to establish a session; the attacker then steals the session and replays cookies. Analyze each step rather than labeling every incident simply as phishing.

## 5. Selecting Authentication Methods by Phishing Resistance

| Method | Phishing/Relay Resistance | Notes |
| --- | --- | --- |
| Password | Low | Users can type into fake domains; password reuse amplifies impact. |
| SMS OTP | Low | Vulnerable to phishing, relay, and SIM swap. |
| Email OTP | Low to medium depending on channel | Email accounts can be hijacked; codes can still be relayed. |
| TOTP | Not phishing-resistant | Attackers can capture and relay codes before expiration. |
| Standard push approval | Depends on UX/policy | Vulnerable to MFA fatigue and accidental approvals. |
| Push with number matching/context | Better than plain push | Reduces accidental approvals but does not equal origin-bound public-key auth. |
| FIDO2/WebAuthn security key | Phishing-resistant when properly implemented | Challenge is signed and credential bound to RP ID/origin. |
| Passkey | Phishing-resistant via WebAuthn origin binding | Must manage sync, devices, recovery, and account binding. |
| Client certificate | Can resist phishing on managed channels | Depends on PKI, private key protection, mapping, and revocation. |

Password managers reduce typing passwords onto wrong domains because autofill typically matches origins, yet do not replace phishing-resistant methods. User training helps but should never be the sole defense layer.

## 6. Designing Phishing-Resistant WebAuthn/Passkeys

WebAuthn binds assertions to the relying party via RP ID and origin. The authenticator signs the challenge using the private key for the registered credential. A spoofed site on a different domain cannot validly use the real RP's credential.

### 6.1. Registration Ceremony

1. User is already signed in or completes appropriate identity proofing before adding a passkey.
2. Server generates a random challenge using CSPRNG, bound to account, transaction, and expiry.
3. Browser calls the WebAuthn API with official RP ID/origin and configured options.
4. Authenticator creates or uses a credential key pair; the private key stays on the authenticator.
5. Server verifies challenge, ceremony type, origin, RP ID hash, and user presence/user verification requirements.
6. Server stores credential ID, public key, and needed metadata for the verified account.
7. Server consumes the challenge and records an audit event.

Do not link a new credential to an account solely from a client-supplied email. Enrollment requires a verified session and re-authentication/step-up per policy.

### 6.2. Authentication Ceremony

1. Server generates a fresh, random, short-lived, unused challenge.
2. Challenge is stored with transaction ID, RP ID, account hint if any, and pending status.
3. Browser requests an assertion from the authenticator.
4. Authenticator signs assertion data using the credential's private key.
5. Server verifies signature using the registered public key.
6. Server verifies challenge, origin, RP ID hash, ceremony type, user handle/credential mapping, and user verification policy.
7. Server atomically consumes the challenge; one challenge completes at most once.
8. Server creates a new session ID after authentication and policy checks pass.

### 6.3. What Passkeys Do Not Automatically Solve

- Malware-infected or attacker-controlled devices can leak post-login sessions.
- Weak recovery can allow attackers to enroll a new passkey.
- RPs may misconfigure origin/RP ID or perform incomplete assertion checks.
- Phishing can still lure users into fake support flows to alter account/recovery settings.
- Synced passkeys carry distinct considerations around ecosystem accounts and recoverability.
- Applications can still have authorization bugs despite valid passkey authentication.

Passkeys provide strong phishing resistance for the authentication ceremony, not a substitute for session security, authorization, recovery assurance, or endpoint protection.

## 7. Phishing Defense Beyond the Protocol

Operational and UI controls to pair with protocol defenses:

- Use an official, recognizable, managed login domain.
- Enable HTTPS and appropriate HSTS; protect DNS, registrar, and certificate lifecycles.
- Do not send login links from uncontrolled domains.
- Avoid unnecessary redirects through intermediary domains.
- Never ask users to read or send OTPs/passwords to support.
- Clearly display the action being approved, especially for push MFA.
- Provide deny/report controls for uninitiated prompts.
- Send alerts when passwords, factors, or recovery methods change.
- Monitor lookalike domains per organizational processes.
- Educate users to access portals via bookmarks or known addresses rather than trusting logos/UI alone.

HSTS ensures browsers use HTTPS for known domains, yet does not stop users from visiting lookalike fake domains. Domain protection, origin-bound authentication, and phishing response workflows remain necessary.

## 8. OAuth/OIDC: State, Nonce, PKCE, and Issuer Binding

In Authorization Code Flow, these values serve distinct purposes:

| Value | Role | Where Checked |
| --- | --- | --- |
| State | Binds callback to client-initiated authorization transaction; mitigates login CSRF. | Client compares callback `state` against stored state bound to browser transaction. |
| Nonce | Binds ID Token to the authentication request in OIDC; mitigates token substitution/replay across transactions. | Client verifies `nonce` inside ID Token. |
| PKCE verifier/challenge | Binds authorization code to the initiating client, mitigating code interception. | Authorization Server verifies verifier during token exchange. |
| Issuer binding | Prevents responses from one authorization server being confused with another in multi-issuer clients. | Client checks issuer/authorization server of transaction and response. |
| Redirect URI | Restricts where authorization responses are sent. | Authorization Server matches URI against registration. |

Do not treat `state`, `nonce`, and PKCE as three names for one control. They mitigate distinct risks and must be validated independently.

### 8.1. Illustrative Flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as OAuth/OIDC Client
    participant AS as Authorization Server
    B->>C: Start login
    C->>C: Generate state, nonce, verifier
    C->>B: Redirect with state, nonce, challenge
    B->>AS: Authorization request
    AS->>AS: Authentication and consent
    AS-->>B: Callback code + state
    B->>C: Callback
    C->>C: Validate state and transaction issuer
    C->>AS: Code + PKCE verifier
    AS->>AS: Validate code, client, redirect URI, PKCE
    AS-->>C: Token response
    C->>C: Verify ID Token and nonce
    C->>B: Create new session
~~~

Clients must store transaction state securely and consume it once. Never accept a callback merely because a code is present. Authorization codes must be short-lived, single-use, and bound to client and redirect URI; token validation must check signature, issuer, audience, expiry, and mandatory OIDC claims.

## 9. Replay Protection for Challenges and OTPs

Challenge-response prevents replay only when the server manages state properly.

A secure challenge should be:

- Generated via CSPRNG.
- Given sufficient entropy.
- Bound to principal or account transaction.
- Bound to a specific purpose: login, enrollment, or recovery.
- Given a short expiry.
- Accepted only once.
- Atomically consumed to block two concurrent requests.

OTPs/TOTPs are time-limited, not automatically single-use. If the same code remains inside its time window and the server accepts repeats, an attacker can replay a captured code. Servers should record consumed state per account/factor/time-step or apply equivalent replay prevention.

For push MFA, approvals must bind to the exact challenge/transaction. Stale, duplicate, or post-expiry callbacks must never complete a new login.

Never share a single challenge across multiple users or ceremonies. Never accept client-generated challenges without corresponding server transaction state.

## 10. Replay Protection for Authorization Codes, Assertions, and Tokens

| Artifact | Replay Risk | Control |
| --- | --- | --- |
| OAuth authorization code | Code resubmitted or exchanged by another client. | Single-use code, expiry, client/redirect binding, and PKCE. |
| OIDC ID Token | Old token reused in another transaction. | Verify issuer/audience/expiry/nonce and transaction context. |
| SAML assertion | Valid assertion replayed. | Conditions, audience, recipient, `InResponseTo`, and ID-based replay cache. |
| WebAuthn assertion | Old assertion/challenge resubmitted. | Fresh challenge, origin/RP binding, and atomic single-use consume. |
| Recovery token | Reset link reused. | Purpose-bound, short-lived, verifier storage, and atomic consume. |
| Access token | Bearer token replayed at another resource or after leak. | Narrow audience/scope, TTL, sender-constraining where fit, and revocation strategy. |
| Refresh token | Old token reused after rotation. | Rotation, reuse detection, and token family revocation per policy. |

Self-contained JWTs do not prevent replay simply by having an `exp` claim. While valid, a bearer token can be sent repeatedly; that is normally access token semantics. When request-level replay protection is required, use sender-constrained tokens or appropriate request-level freshness controls.

## 11. Sessions and Cookies After Authentication

Phishing-resistant login does not protect a session if cookies are stolen. After authentication:

1. Generate a new session ID using a CSPRNG.
2. Persist the session server-side before sending the cookie.
3. Invalidate the pre-authentication session ID.
4. Use `Secure`, `HttpOnly`, appropriate `SameSite`, and host-only cookies where possible.
5. Enforce risk-based idle timeout and absolute lifetime.
6. Require re-authentication/step-up before sensitive actions.
7. Revoke sessions when passwords/factors change, accounts lock, or incidents occur.
8. Never put session IDs in URLs, logs, analytics, or support tickets.

CSRF and replay are not identical. CSRF exploits automatic browser sending of credentials/sessions; replay is resubmitting a captured message. One request may need both CSRF tokens and replay protection depending on protocol/action.

## 12. Replay Protection for API Requests

For APIs using HMAC or request signing, signatures should cover elements uniquely identifying the request:

- HTTP method.
- Canonical path and query per consistent rules.
- Request body hash.
- Timestamp.
- Unique nonce.
- Key ID or principal.
- Target audience/service if supported by profile.

The server verifies the signature, ensures the timestamp falls within the allowed window, verifies the nonce is unused, and records the nonce atomically prior to side effects. The nonce store must have a TTL covering at least the replay window.

~~~text
signature = HMAC(
  clientSecret,
  method || canonicalPath || bodyHash || timestamp || nonce || audience
)
~~~

This is a conceptual model; canonicalization, encoding, key derivation, and signing formats should use standardized profiles. Never invent a production HMAC protocol when proven standard solutions fit.

### 12.1. Timestamp and Nonce

- Timestamp bounds the acceptance window of a request.
- Nonce distinguishes individual requests within that window.
- Timestamp alone cannot prevent two identical requests from replaying inside the same window.
- Nonce alone is insufficient without expiration and state cleanup.
- Node clocks must stay synchronized; clock skew tolerance must be small and monitored.
- Nonce check/insert must be atomic so two parallel requests cannot both pass.

### 12.2. Idempotency Is Not Replay Protection

Idempotency keys prevent side-effecting operations from executing multiple times when clients retry after timeouts. Replay protection determines whether a request is a replayed old message.

A payment API may require both:

- Request signature, timestamp, and nonce to authenticate freshness and sender.
- Idempotency key so retrying the same business operation returns the previous result rather than creating a new transaction.

Never use an idempotency key as proof of authentication. Never allow the same key to be reused with a different body or principal.

## 13. Account Recovery Must Not Become a Bypass Path

Attackers may not break passkeys yet still take over accounts via recovery. Therefore:

- Recovery proofing must match the account's assurance level.
- Do not rely solely on public personal info or guessable security questions.
- Changing recovery email/phone or adding factors requires strong verification and audit.
- Notify existing channels when factors/recovery methods change.
- Enforce cooldowns or reviews for sensitive changes per risk policy.
- Reset tokens must be short-lived, purpose-bound, single-use, and stored as verifiers.
- Recovery operators must never view passwords, OTPs, or private keys.
- Post-recovery, evaluate revoking old sessions/tokens and requiring re-enrollment per policy.

Recovery flows must resist phishing and replay just like logins: challenges bound to the right account, purpose, expiry, and single-use consumption.

## 14. Race Conditions and Atomic Consumption

A common flaw is checking an unused token and updating its status in two separate operations:

1. Request A reads token: unused.
2. Request B reads same token: unused.
3. Both A and B execute the action.
4. Both then write status `used`.

The result is a single-use token accepted twice. Use transactions, compare-and-swap, or equivalent atomic operations so only one request transitions status from pending to consumed.

This applies to OTP/recovery codes, WebAuthn challenges, OAuth authorization codes, SAML assertion replay caches, API nonces, password reset tokens, and push MFA callbacks.

Tests must dispatch two parallel requests with the same artifact and verify at most one succeeds.

## 15. Failure Modes and Retries

Timeouts do not reveal whether the server already consumed an artifact. The authorization server may have exchanged the code for a token while the response was lost; an API may have processed a payment before the client timed out.

Design needs:

- Explicit deadlines for each dependency.
- No infinite or parallel retries of an already submitted authorization code/OTP.
- Idempotency for side-effecting operations.
- Transaction status to query uncertain outcomes when needed.
- Never return success unless the session/token is durably persisted.
- When revocation times out, check actual state and reconcile.
- Never downgrade MFA or skip signature checks when dependencies fail.
- Use backoff/jitter and rate limits to prevent retry storms.

When callbacks arrive after expiration or transaction cancellation, reject the callback. Never match an old callback to a new login transaction simply because the account matches.

## 16. Monitoring and Detecting Phishing/Replay

Signals to monitor:

- Spikes in login failures from unusual domains/referrers or sources.
- Users receiving multiple MFA pushes without corresponding login transactions.
- OTPs accepted after multiple attempts or from anomalous device/contexts.
- Repeated use of challenges, authorization codes, or recovery tokens.
- Callback state/nonce/issuer mismatches.
- WebAuthn origin/RP ID validation failures.
- Duplicate API nonces or out-of-window timestamps.
- Refresh token reuse after rotation.
- Factors/recovery methods added immediately after risky logins.
- New sessions appearing right after phishing reports.

Audit events should contain timestamp, transaction reference, pseudonymized principal reference, client/issuer, factor type, result, and reason category. Never log passwords, OTPs, authorization codes, access/refresh tokens, cookies, private keys, or recovery secrets.

A single alert does not prove compromise. Correlate signals and follow approved incident response procedures.

## 17. Responding to Suspected Phishing or Replay

When a user reports entering passwords/OTPs on a fake page or the system detects replay:

1. Record timestamp, domain, device, and affected account; instruct the user to stop interacting with the fake site.
2. Suspend or restrict the account per incident policy if compromise indicators exist.
3. Revoke sessions and refresh tokens; assess remaining valid access tokens and expirations.
4. Reset passwords from an official domain and clean device if passwords might have leaked.
5. Inspect newly added factors, passkeys, recovery emails/phones, and authenticators.
6. Revoke unrecognized factors/sessions/tokens and inspect account linking.
7. Check OAuth grants, app consents, API keys, and certificates if the account holds such access.
8. Search audits for duplicate requests, nonce reuse, authorization code reuse, or anomalous callbacks.
9. Audit post-login actions: data exports, permission changes, account creations, or recovery edits.
10. Preserve evidence, notify per incident/privacy policy, and maintain heightened monitoring post-recovery.

Simply changing the password is not enough if the attacker enrolled a new factor, created an OAuth grant, or holds an active session.

## 18. End-to-End Test Suite

| ID | Scenario | Expected Result |
| --- | --- | --- |
| P01 | User opens fake domain and enters password/TOTP | Phishing-resistant method does not sign for fake origin; reporting channel and alerts work. |
| P02 | Reverse proxy relays password and OTP in real time | Phishing-resistant MFA blocks credential use at fake origin. |
| P03 | WebAuthn assertion with non-allowlisted origin | Server rejects. |
| P04 | WebAuthn assertion with wrong RP ID hash | Server rejects. |
| P05 | Already used WebAuthn challenge resubmitted | Second request rejected. |
| P06 | Two concurrent requests use same challenge | At most one request accepted. |
| P07 | OAuth callback with wrong/missing/expired state | Client rejects callback. |
| P08 | ID Token nonce mismatch | Client rejects token. |
| P09 | Authorization code exchanged a second time | Authorization Server rejects used code. |
| P10 | Wrong PKCE verifier | Token exchange fails. |
| P11 | Callback from different issuer than transaction | Client rejects issuer mix-up. |
| P12 | SAML assertion ID replayed | SP rejects per replay cache. |
| P13 | Valid OTP resubmitted within same time window | Server rejects if already consumed per replay policy. |
| P14 | API request with duplicate nonce | Server rejects replayed request. |
| P15 | API request timestamp too old or too far in future | Server rejects. |
| P16 | Same idempotency key and same operation retried | Returns recorded result without repeating side effects. |
| P17 | Used or expired recovery token | Cannot change password/factor again. |
| P18 | Session cookie replayed after revocation | Server rejects session. |
| P19 | MFA provider timeout | Does not automatically downgrade to password-only. |
| P20 | Login/callback/API request logs | Contain no passwords, OTPs, tokens, cookies, or private keys. |

Run negative tests in staging or authorized environments using synthetic accounts and credentials. Never test phishing or replay against real accounts without authorization.

## 19. Phased Rollout Plan

1. **Inventory:** list login methods, MFA, IdPs, callbacks, sessions, API signing, and recovery paths.
2. **Baseline:** measure login success/failure, MFA denials, callback mismatches, duplicate requests, and session revocation lag.
3. **Domain controls:** standardize login domains, TLS/HSTS, redirect allowlists, and security notifications.
4. **Phishing-resistant rollout:** deploy passkeys/security keys for admins and high-risk groups; support secure enrollment and recovery.
5. **OAuth/OIDC hardening:** verify PKCE, `state`, `nonce`, issuer binding, redirect URIs, and token validation.
6. **Replay controls:** single-use challenges/codes, atomic consumption, replay caches, timestamps/nonces for APIs per profile.
7. **Session/recovery hardening:** session rotation/revocation, CSRF controls, recovery proofing, and factor-change alerts.
8. **Monitoring:** alert on phishing reports, challenge reuse, callback mismatches, token reuse, and factor changes.
9. **Exercises:** run negative tests, race tests, incident tabletops, and recovery drills.
10. **Review:** evaluate false positives, usability, latency, and fallbacks before organization-wide expansion.

Roll out in cohorts with a rollback plan. Do not enable weaker fallbacks just to boost adoption; measure enrollment rates and handle users unable to use new factors under explicit policies.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relying only on user phishing awareness training | Users can still be deceived or misread domains. | Use origin-bound authentication and domain controls. |
| Treating TOTP as phishing-resistant due to short expiry | Attackers can relay codes before expiry. | Prefer passkeys/security keys and transaction binding. |
| Using one-tap push approval | MFA fatigue leads to accidental approvals. | Number matching/context, rate limits, and deny/report. |
| Verifying only WebAuthn signature | Assertions may have wrong challenge, origin, or RP ID. | Validate complete ceremony and atomic challenge consumption. |
| Checking timestamp alone for replay | Messages can replay repeatedly inside window. | Timestamp + nonce/replay state and atomic checks. |
| Treating JWT `exp` as replay prevention | Bearer tokens remain reusable before expiry. | Narrow audience/scope/TTL, sender constraints, or request-level replay controls. |
| Not binding `state`/`nonce`/PKCE to their proper purposes | CSRF, code interception, or token substitution. | Verify each mechanism independently per OIDC profile. |
| Missing issuer binding in multi-IdP clients | Authorization server mix-up. | Bind issuer to transaction and verify callbacks. |
| Checking token then saving used state separately | Race condition allows two requests to succeed. | Atomic consume/transaction/CAS. |
| Recovery weaker than login | Attackers add factors or reset passwords to take over accounts. | Commensurate recovery assurance, approval, and audit. |
| Not revoking sessions after compromise | Attackers keep using stolen cookies/tokens. | Revoke sessions/token families and verify state. |
| Using idempotency keys as authentication | Unauthenticated callers can submit operations. | Authenticate requests separately; idempotency only controls duplicate side effects. |

## 21. Practice Exercises

1. Draw an application's current login flow and mark where passwords, OTPs, codes, tokens, or cookies travel.
2. Pick the three highest-risk trust boundaries and document peer authentication, integrity, freshness, audience, and logging controls for each.
3. Describe how a phishing reverse proxy steals passwords/TOTP and explain why WebAuthn origin binding changes the outcome.
4. Design `state`, `nonce`, and PKCE transactions for OIDC; specify where each value is created, stored, checked, and consumed.
5. Propose how to store and consume WebAuthn challenges so two parallel requests cannot both succeed.
6. Design request signing covering method, path, body hash, timestamp, nonce, and audience; describe the replay cache.
7. Write negative tests for recovery tokens, refresh token rotation, and API nonce reuse.
8. Create a runbook for when an employee reports entering their password/OTP on a spoofed domain.

## 22. Summary Checklist

Before approving an authentication flow:

- [ ] Modeled attackers, assets, actors, and trust boundaries.
- [ ] Distinguished phishing, relay, replay, CSRF, and session theft.
- [ ] High-risk groups use phishing-resistant methods per policy.
- [ ] WebAuthn verifies challenge, origin, RP ID, signature, and user verification.
- [ ] Challenges bind to principal, purpose, transaction, and expiry.
- [ ] Challenges/OTPs/codes/assertions are consumed once atomically.
- [ ] OAuth/OIDC checks `state`, `nonce`, PKCE, redirect URI, and issuer binding.
- [ ] Tokens check signature, issuer, audience, type, expiry, and scope.
- [ ] SAML assertions have audience/recipient/time validation and replay protection.
- [ ] Session IDs rotate, cookies are protected, and CSRF is mitigated.
- [ ] API signing binds method/path/body/timestamp/nonce/audience.
- [ ] Idempotency and replay protection are separated and properly applied.
- [ ] Recovery creates no MFA bypass or weak factor enrollment paths.
- [ ] Timeouts, retries, and late callbacks never complete expired transactions.
- [ ] Monitoring detects challenge reuse, callback mismatch, token reuse, and factor changes.
- [ ] Incident response can revoke sessions/tokens, credentials, and recovery mappings.
- [ ] Negative/race tests run in authorized environments.

**Conclusion:** Phishing resistance requires authentication proof bound to the exact origin or relying party; passkeys/WebAuthn deliver this better than relayable passwords and OTPs. Replay resistance requires every challenge/message to be bound to the right principal, transaction, purpose, audience, and lifetime, and atomically consumed when single-use. Sessions, tokens, recovery, and API requests must all be protected post-login. Test happy paths, negative paths, and race conditions to confirm attackers cannot relay or reuse valid proofs outside their original context.
