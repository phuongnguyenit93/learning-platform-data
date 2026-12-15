# Enrolling Additional Authenticators from a Session Meeting the Appropriate Authentication Level

## 1. The Problem: Is Being Signed In Enough to Add New MFA?

A user signed into a banking app yesterday morning. Today, they open **Security -> Add security key**. If the app permits enrolling a new key simply because the browser still holds a valid session cookie, an attacker who steals the cookie can bind **their own authenticator**, taking over the account long-term. Conversely, if the system forces the user to enter an OTP every time they open the settings page, it causes friction without necessarily addressing the risk at the exact moment of **adding an authenticator**.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter of the **Multi-Factor Authentication (MFA)** domain. The content applies to general security—user accounts, online services, enterprise, finance, and administration—independent of programming languages.

The objective is to design a workflow to **bind/enroll an additional authenticator** from an authenticated session such that:

1. The current session genuinely belongs to the account to be modified and has an **assurance level and recency** appropriate to the sensitive action.
2. Adding an authenticator requires **reauthentication or step-up** if the session does not yet meet conditions.
3. The new authenticator must **prove the user controls it** before activation.
4. No shortcuts exist via hijacked sessions, forged browser requests, weak email links, or uncontrolled support workflows.
5. Changes are logged, notified, audited, and safely revocable.

**Scope:** This lesson focuses on **adding an authenticator while the user still has access to a valid authenticator**. If all authenticators are lost, that is **account recovery**, requiring a separate workflow; old sessions, contact emails, or usernames cannot automatically substitute for authentication evidence.

## 2. Distinguishing Sign-In Session, Authentication Level, and New Authenticator

| Object | Function | Why Insufficient Standing Alone? |
|---|---|---|
| **Account/identity** | Identifies who the authenticator will be bound to | Username or email does not prove control |
| **Existing authenticator** | Previously enrolled method, e.g., passkey, security key, TOTP | Must actually be verified per policy when needed |
| **Sign-in session** | Allows continuing app use after authentication | Cookies can be stale, stolen, or from a low-level login |
| **Authentication assurance level** | Confidence in the authentication performed, per policy/standard | "Signed in" does not tell whether the session used MFA or was phishing-resistant |
| **Most recent authentication time** | Indicates *freshness* of the evidence | A multi-day session does not prove the user is currently present |
| **New authenticator** | Authenticator about to be added, e.g., FIDO2 key or TOTP app | Showing a QR / picking a device does not prove the enrollee is authorized to use it |
| **Binding record** | Links the new authenticator to the right account and state | Activating before proving control can lead to account takeover |

**A session authenticated at the appropriate level** does not simply mean "an unexpired cookie." The system must determine **who authenticated, by which method, when, in what context, and whether that evidence is strong enough for adding an authenticator**.

For instance, a user session created with a password alone may suffice for viewing low-sensitivity content yet **be insufficient to add a passkey usable for future sign-ins**. A session created with a phishing-resistant key with local user verification has higher assurance, yet if it is too old or shows compromise signals, policy may still require reauthentication.

### 2.1. Commonly Confused Terms

- **Authentication:** checking that the user controls the authenticator bound to the account.
- **Reauthentication:** re-verifying identity within an existing session to confirm authority to perform a sensitive action.
- **Step-up authentication:** elevating assurance with a stronger method when the initial session falls short.
- **Enrollment/binding:** adding an authenticator to an account after proving enrollment authority and control of the new authenticator.
- **Recovery:** restoring access when existing authenticators can no longer be used; a separate path with distinct risks.

Do not use "email verification" or "phone number verification" as an automatic substitute for every reauthentication requirement. Those steps can confirm message-receiving ability, yet **do not prove** the person achieved the authentication level needed to issue a new authenticator.

## 3. What Makes a "Session Meeting the Appropriate Authentication Level"?

This is a **policy- and risk-based decision**, not a uniform on/off toggle for every account. Before permitting factor addition, the service must evaluate at least four aspects.

### 3.1. The Session Is Genuinely Bound to the Right Account

The session must be issued by a trusted authentication system, unexpired/unrevoked, and tied to **the exact internal account ID**. Never trust a target account from a browser-submitted form to enroll an authenticator for someone else.

If the application uses SSO, it can rely on authentication results from a trusted Identity Provider (IdP), provided it properly validates issuer, audience, subject, session, and protocol-supported authentication attributes. A validly signed ID token meant for **another application** or an unsuitable session must never automatically count as sufficient.

### 3.2. The Method Used Is Sufficiently Strong

For example, when adding a key to a privileged account, an organization may mandate **phishing-resistant MFA**, rather than just a password or a relayable code. Other policies may permit an authenticator that already achieves the required assurance level with appropriate additional factors.

If the application stores authentication context such as method used and assurance level, it must come from a **trusted authentication source**, never trusting a client-supplied `mfa=true` flag. Claims such as `amr`/`acr` in identity federation are useful only when provider and relying party share **agreed semantics, trust, and proper verification**.

### 3.3. Authentication Is Recent Enough Relative to the Change

An active session created days ago may fail authenticator-addition requirements even if the account never logged out. Policy should inspect **actual authentication time**, operation sensitivity, and anomaly signals. When unmet, require the user to **reauthenticate/step-up** with an approved method.

Do not confuse a page reload or token refresh with **recent reauthentication**. The timestamp when a new session token was issued is not necessarily when the user presented a fresh factor.

### 3.4. No Unresolved Risk Signals Requiring Extra Handling

A new device, unusual IP/location, suspected stolen session, recent recovery change, or repeated failed enrollments may demand extra protection: reauthentication, holding the request, alerting, or routing to vetted support. IP or location **is a risk signal, not a new MFA factor**.

| Illustrative Context | More Appropriate Decision |
|---|---|
| Just signed in with a policy-compliant method and no anomalies | May proceed with binding within **the policy-allowed window** |
| Valid session but signed in with password only | Require **step-up** before adding a sign-in authenticator |
| SSO session still valid but authenticated long ago | Require reauthentication at IdP and check **actual recency** of result |
| Suspected hijacked cookie or account under investigation | Block/challenge session, revoke when warranted; disallow adding authenticators |
| User lost all existing authenticators | Transition to controlled **recovery**, never silently lower thresholds |

**Never hardcode one minute count as "right for every organization."** Reauthentication windows and minimum assurance levels must reflect account type, policy, applicable standards, and the impact if a new authenticator is abused.

## 4. Threat Model at Enrollment Time

Adding an authenticator is a **trust-anchor change**: once activated, the new authenticator can sign in without the old one. Thus the risk is not just one unauthorized access, but potentially **persistent access**.

| Scenario | What Does the Attacker Have? | Risk if Binding Is Weak | Primary Controls |
|---|---|---|---|
| Stolen session cookie | Session token without old authenticator | Attacker adds their own key | Recent reauthentication at add time, session/risk checks |
| Leaked password | One knowledge factor | Bypasses enrollment requiring only password | Sufficiently strong, independent MFA/step-up |
| CSRF from malicious site | Ability to make browser send in-session request | Unintended change initiated/completed | CSRF protection, origin checks, action confirmation |
| Leaked TOTP QR | Copy of enrollment seed | Outsider generates same OTPs as user's app | Protect seed, short pending state, verify/block on suspected leak |
| Abused support/recovery | Privileges to assist users | Removes old factor, adds fake factor | Risk verification flow, auditing, RBAC, dual control when needed |
| Malware or hijacked browser | Control of session/device | Performs enrollment under real user's identity | Endpoint protection, reauth, alerts, anomaly detection |
| Race condition across requests | Two add/replace requests running together | Activates wrong credential or skips checks | Transaction-bound challenge/token, atomic state handling |

**No single measure solves every row in this table.** In particular, reauthentication blocks session hijacking in many cases yet **does not prove the device is malware-free**. Protocol security, session design, authorization controls, and incident response must work together.

## 5. Standard Flow: Sufficient Auth -> Create Pending -> Verify -> Activate

```mermaid
flowchart TD
    A[User requests to add authenticator] --> B[Check account and session]
    B --> C{Assurance level and recency sufficient?}
    C -- No --> D[Reauthentication / step-up per policy]
    D --> E{Valid proof?}
    E -- No --> X[Reject and log event]
    E -- Yes --> F[Create pending enrollment request]
    C -- Yes --> F
    F --> G[Initialize new challenge or seed]
    G --> H[New authenticator proves control]
    H --> I{All checks passed, unexpired?}
    I -- No --> Y[Keep pending or cancel per policy]
    I -- Yes --> J[Bind credential to right account]
    J --> K[Atomic activation + audit]
    K --> L[Notify and enable management/revocation]
```

### Design Principles

1. **Mandatory sequence:** start binding only after evaluating the session and completing reauthentication if required. Never activate simply because the user saw a QR or clicked to open the page.
2. **Pending before active:** time-limited pending state, scoped to **one authenticator type and one request**; upon timeout/cancellation, never silently activate later.
3. **Prove new authenticator:** WebAuthn must verify the registration result; TOTP requires entering **the first code** from the new seed to confirm the user configured the authenticator.
4. **Bind exact identity:** take account ID from the verified session and server-side transaction record, never arbitrarily from client input.
5. **Prevent replay and races:** single-use, expiring challenge/token consumed atomically; a successful result cannot enroll another credential outside that request.
6. **Visibility and monitoring:** assign clear labels, record timestamp/method/device per policy, and notify when the new authenticator activates.

This is the baseline model for **additional enrollment**. If an old authenticator must be **replaced**, removing the old one needs separate rules: verify the new one works, maintain valid recovery paths, and handle emergencies when the old device is stolen.

## 6. Example A: Adding a FIDO2/WebAuthn Security Key or Passkey

**Scenario:** Lan signed into the work portal using an approved security key. Lan wants to add a backup key so work can continue if the primary key is lost.

### Steps to Ensure

1. Lan opens the authenticator management page on **the official service portal** and requests to add a new key.
2. The service checks that the session has appropriate and **sufficiently recent** authentication. If not, it requires Lan to use an **existing authenticator** to reauthenticate.
3. The service generates a WebAuthn registration request with a **fresh challenge**, RP ID, and appropriate User Verification (UV) requirement; the transaction is bound to the approved account ID and session/request.
4. The browser asks the **new key** to create a credential; Lan taps and enters PIN/biometric if device and policy require.
5. The verifier checks the response: **challenge**, **origin**, **RP ID**, credential structure, authenticator data, and UV/UP per policy; evaluates **attestation** if policy demands.
6. The service saves/enables the new credential only after checks succeed; binding data includes **credential ID, public key, and required metadata**. Never store Lan's private key. If confirmation that the new key actually works is required, the service may perform **one test authentication using the new credential** before concluding.
7. Lan receives a "new key added" alert and checks the authenticator list; the service may prompt a test sign-in with the new key via a secure workflow.

```mermaid
sequenceDiagram
    actor User as Lan
    participant Web as Browser
    participant IdP as Service / IdP
    participant Key as New Key
    User->>IdP: Request to add key
    IdP->>IdP: Check authentication level + recency
    alt Reauthentication needed
        IdP-->>User: Prompt to use existing authenticator
        User->>IdP: Complete reauthentication
    end
    IdP-->>Web: WebAuthn registration options + challenge
    Web->>Key: Request credential creation for RP
    Key-->>User: UP/UV per policy
    User-->>Key: Interact with new key
    Key-->>Web: Registration response
    Web->>IdP: Submit registration proof
    IdP->>IdP: Verify and store credential for right account
    IdP-->>User: Notify result + key name
```

**Distinguish two proofs:** Reauthentication with the **old key** proves the user has authority to *modify the authenticator list*. WebAuthn registration with the **new key** proves *the new authenticator is controlled during the transaction*. Doing only one may fall short of binding policy.

**Not every registration has an attestation signature to verify:** WebAuthn permits varied attestation handling, including cases providing no device-identity attestation. The verifier must validate **the exact data and rules of the actual response type**, rather than demanding an attestation signature that protocol/policy does not require. When assurance demands separately proving usability of the newly created private key, a **test authentication assertion** with the new credential may be requested.

### Frequently Overlooked Details

- **Touching a new key** usually demonstrates *user presence*; when policy requires UV, the verifier must check the result, not just assume the device has a biometric sensor.
- **Attestation**, when required, helps inspect authenticator type/provenance; it does not replace proof that the user is authorized to add it. Strictness depends on policy and privacy.
- To prevent reuse/injection of responses, the challenge must bind to an active request. Never accept one account's registration result inside another account's session.
- If Lan enrolls a **syncable passkey**, the provider's sync and recovery mechanisms form part of the threat model. Never assume every passkey stays on a single physical device.

## 7. Example B: Adding a TOTP Code Generator App

**Scenario:** Minh uses a security key to sign into a personal account. Minh is allowed to also enroll a TOTP app as an alternative sign-in/backup option per service policy.

### Sound Workflow

1. Check the current session and require Minh to reauthenticate if assurance is lacking or too stale.
2. The verifier generates a **CSPRNG random TOTP seed** unique to the request, stores it in **pending** state, and does not enable it immediately.
3. Display the QR / `otpauth://` URI over the protected enrollment session. The QR typically **contains the secret seed**, so never put it in logs, emails, screenshots, or analytics.
4. Minh scans the QR with the intended authenticator and enters **the first TOTP code**.
5. The verifier validates the code against the pending seed, algorithm/digits/period config, and attempt limit. Only upon success is the authenticator activated.
6. Generate a notification and audit record; destroy expired or cancelled pending seeds. To replace an old authenticator, run a **separate** revocation workflow rather than silently overwriting an existing seed.

```text
Session authenticated at sufficient level
  └─ request to add TOTP
       └─ generate new seed (pending)
            └─ enrollment QR [contains seed; keep secret]
                 └─ user scans with app
                      └─ enter first confirmation OTP
                           ├─ wrong/expired -> not activated
                           └─ valid         -> active + audit + notify
```

**Security note:** A valid TOTP code proves the responder currently has **the ability to generate codes from the newly issued seed**, yet **does not prove that person is the account owner**. Authority to add factors must be checked **before** issuing and binding the new seed. TOTP is also not inherently phishing-resistant: codes can be relayed while still valid.

If someone else views/copies the QR code during enrollment, **destroy that seed and start a new request** rather than merely renaming the app or waiting for the six-digit code to expire.

## 8. Service-Side Checkpoints: Every Sensitive Decision Happens on the Server

Although the UI must guide clearly, **the browser is not where final decisions are made** about authority to add authenticators.

| Checkpoint | Minimum Requirement | If Skipped |
|---|---|---|
| **Authorization** | Target account comes from verified identity; only authorized subject alters factors | Credential bound to wrong account |
| **Authentication freshness** | Check auth time/level from trusted source; reauth when needed | Stale cookie / hijacked session suffices to add factors |
| **Transaction binding** | Every pending request has internal ID, account, factor type, state, expiry | Response from another request can be misused |
| **CSRF/origin protection** | Block state-changing requests triggered by other sites; verify context and user intent | Unintended factor addition initiated |
| **Proof of possession / verification** | Validate WebAuthn registration per protocol (and test assertion if policy requires), or first OTP from new seed | Unverified credential activated |
| **Replay/concurrency control** | Challenge/token used only for its intended purpose, expiring, consumed once | One result activates multiple records or skips steps |
| **Rate limit/abuse** | Limit code guesses, pending requests, rapid add/remove cycles, and errors | Brute force, spam, harassment, or API abuse |
| **Audit/notification** | Log actor/account, factor type, timestamp, context, and outcome; alerts contain no secrets | Hard to detect or investigate unauthorized enrollment |

### 8.1. Example State Machine (Pseudo-Policy, Not Production Code)

```text
REQUESTED
  -> REQUIRE_AUTHENTICATION_LEVEL
  -> PENDING_PROOF
      -> (verify new authenticator successfully) -> ACTIVE
      -> (expire/cancel/too many failures)       -> INVALID

Disallowed:
  PENDING_PROOF -> ACTIVE just because API received "confirmed=true"
  INVALID -> ACTIVE by replaying a previously used challenge
  ACTIVE for an account differing from the session/request account
```

Transitioning from pending to active should be processed **atomically** in a trusted data store. The client displaying "Enrolled" is merely the result of the server's successful decision.

### 8.2. Protecting Operations Across Concurrent Sessions

Users may be signed in across multiple devices at once. When two enrollment requests are open in parallel, the service must prevent **swapping responses between accounts/transactions** and manage record versions/states properly. Multiple pending requests may be permitted if each is precisely isolated, or restricted to one at a time by policy.

It is unnecessary to automatically sign out every device every time an authenticator is added, yet for sensitive accounts or takeover signals, **reauthentication, session revocation, or temporary restriction on further changes** may be required. This rule must be intentional and tested.

## 9. Notifications, Confirmation, and Post-Enrollment Revocation

**Change notifications** do not replace reauthentication; they are the layer helping the account holder detect unintended credential additions.

Notifications should state **factor type, recognizable label, timestamp, context/device at an appropriate detail level, and official reporting path**. Avoid attaching TOTP seeds, private keys, recovery codes, or one-click links that automatically strip protection.

To reduce the risk of an attacker changing email first to hide alerts, send alerts to **contact channels registered prior to the change** as well as the new channel per policy. However, email/SMS is solely an **alert channel**; opening a notification must never count as evidence substituting for enrollment requirements.

### What Must Users Be Able to Inspect?

- List of active methods, types, names, and most recent addition times.
- Which methods are **backups**, and which have been revoked.
- Workflow to report "I did not add this method" via an official channel.
- How to remove **the exact credential record** and confirm the account still has a safe sign-in path.
- Active sessions or related sensitive changes, if provided by the service.

**Example:** Lan added a backup key in Section 6. If the next day a "Third FIDO2 key" appears that Lan never enrolled, that warrants investigation. Do not randomly delete every key and lock out the account; use the prepared incident response and recovery workflow while **revoking the exact unauthorized credential**.

## 10. If No Existing Authenticator Remains: This Is Recovery, Not Normal Addition

A tricky scenario arises when a user says: "I lost my OTP phone, but my home browser is still signed in. Let me add a new phone without verifying again."

**Do not assume an open session suffices**, especially for high-value accounts. If the cookie was hijacked, this exception becomes **the attacker's factor-addition path**. A dedicated recovery workflow commensurate with risk and target assurance is required.

### Backup Paths to Consider

| Backup Path | Benefit | Control Conditions |
|---|---|---|
| Pre-enrolled backup key/passkey | Valid authenticator remains for reauthentication | Verify assurance level and freshness per policy |
| Pre-issued recovery codes | Can recover when device is lost | High-entropy, single-use, safely stored/revoked; assurance must be evaluated |
| Vetted identity recovery workflow | Assists users with no remaining methods | Risk-appropriate verification, limited support authority, notifications, and auditing |
| Controlled support for privileged accounts | Ensures operational continuity | Separation of duties/approval when needed, waiting period or temporary restrictions, monitoring |

**Contact email and SMS** can help notify or supplement verification, yet **are not inherently sufficient to replace a strong authenticator**. In particular, never allow support staff to add a new key solely from easily found security questions or messages from a potentially compromised mailbox.

When the required assurance level cannot be re-established, the service may have to **deny factor addition and route to recovery**; prioritize security over silently lowering requirements to complete the task.

### Distinguishing Three Operational Actions

1. **Additional enrollment:** user still holds a valid method and wants to add a new key.
2. **Replacement:** user wants to discontinue an old method; verify the new method and backup path before revoking, except in emergencies.
3. **Recovery:** user lost the ability to prove identity with existing methods; verify account authority via a **purpose-built recovery path**.

Do not merge these flows into one "Forgot MFA" button whose rule checks only for a session cookie.

## 11. Risk-Based Policies: Design Examples

No single configuration fits every service. A policy can be tiered by sensitivity of **account and action**:

| Group | Example | Prerequisites Before Adding Authenticator | Post-Addition Controls |
|---|---|---|---|
| General accounts | App storing no particularly sensitive data | Trusted session, reauth if below policy/stale, proof-of-possession of new method | Auditing, notifications, credential removal mechanism |
| Accounts with personal/financial data | Primary mailbox, payment systems | Appropriate reauthentication/MFA; may require tighter freshness and device/session risk checks | Alerts, session monitoring, throttle consecutive changes if needed |
| Privileged accounts | IdP administration, data encryption keys, user provisioning | Prioritize phishing-resistant MFA, sufficiently recent re-verification, verify authenticator type per policy | Detailed auditing, independent notification, change review, strict recovery controls |
| Exceptional recovery cases | Loss of all methods | **Do not treat as normal binding**; use appropriate recovery workflow | Temporary privilege restrictions/monitoring if needed, alerts, and review |

A high-assurance session at sign-in **does not grant permanent modification rights**. Policy should weigh **elapsed time, current risk, and how the new authenticator will be used in the future**.

### For SSO and Federated Sign-In

An application may redirect the user to the IdP to reauthenticate. Verify that the IdP **genuinely requires fresh proof** when policy demands it, rather than reusing an SSO cookie and returning a response that tricks the app into thinking reauthentication occurred.

Some protocols support requests/claims about authentication time or method performed. However, the application must understand and validate them per an **agreed trust contract**; never infer assurance solely because a token appeared or the SSO screen reloaded.

## 12. Testing the Workflow with Hypothetical Scenarios

The following exercises are intended for **lab environments, test accounts, or authorized design reviews**. Never attempt to steal someone else's cookies or enroll authenticators on unauthorized real accounts.

### Case A — Stale Yet Valid Session

**Prompt:** A user signed in days ago; the session cookie is still valid. The user opens the add-passkey page. The backend only checks `logged_in=true`.

**Answer:** Insufficient. The backend must evaluate **authentication method and recency**, prompt for reauthentication/step-up if below policy, and only then initiate the registration challenge. An existing cookie does not prove the user just authenticated.

### Case B — Reauthenticated Yet New Key Unproven

**Prompt:** A user just reauthenticated with an old FIDO2 key. The system immediately adds a form-submitted public key without validating a WebAuthn registration response.

**Answer:** Failed at the second boundary. Reauthentication only grants permission to **modify the list**; binding the new key must properly validate the WebAuthn registration response, challenge, origin, RP ID, credential, and applicable policy attributes. Never accept an arbitrary public key as proof of completed registration.

### Case C — TOTP QR Displayed Yet Code Unentered

**Prompt:** A service activates TOTP the moment the page displays the QR. The user closes the browser and the seed is copied via screenshot.

**Answer:** Seeds must remain **pending** until the confirmation TOTP code is verified; invalidate on timeout/cancellation. If a seed leaks, generate a new seed and never reuse the old one. Merely showing a QR does not prove the user enrolled the right authenticator.

### Case D — Lost Authenticator with One Open Session

**Prompt:** An employee loses their security key, yet still has one signed-in browser. Support proposes deleting the key and adding a new one based solely on the cookie.

**Answer:** Normal binding must not be used this way. Check usability of a backup authenticator; if none exists, route to **approved recovery** and increase risk-based controls. The open cookie might already be stolen.

### Case E — Two Concurrent Response Submissions

**Prompt:** The same pending OTP verification result is submitted twice; the system records two `active` authenticators.

**Answer:** Server-side handling must be **single-use and atomic**, binding responses to the exact request/account and revoking reuse rights. Test multi-instance deployments as well.

### Case F — Key Added Yet Nobody Notified

**Prompt:** A new credential record is properly created, yet the user receives no notification and the security page shows no change history.

**Answer:** The workflow may be cryptographically sound yet lacks **detection and lifecycle management**. Issue secret-free notifications, record audit events, and let the account holder inspect/revoke credentials.

### Case G — Refreshed SSO Session

**Prompt:** An app redirects the user to SSO and back without requiring entering or using an authenticator; the new token's timestamp just updated.

**Answer:** Token issuance timestamp is not necessarily user authentication time. If policy demands reauthentication, verify the IdP actually performed reauthentication or step-up and supplied **trustworthy freshness/method proof**.

## 13. Common Implementation Mistakes

| Symptom / Design | Problem | Principled Fix |
|---|---|---|
| "Signed in means you can add any method" | Ignores assurance level, recency, and session hijacking | Require session checks and policy-driven reauth |
| Requires only current password | Insufficient when policy demands MFA | Step-up with compliant authenticator; phishing-resistant when needed |
| Email confirmation alone lets user add a key | Email does not inherently replace existing authenticators | Reauthenticate via valid path or dedicated recovery |
| WebAuthn public key trusted from form | Lacks valid proof-of-possession/challenge | Verifier fully validates registration result |
| TOTP seed activated upon QR creation | Skips proving user holds seed on new authenticator | Pending state and verification code |
| Relying on `confirmed=true` from JavaScript | Client can be altered or hijacked | All authorization/activation decisions on server |
| Non-expiring or reusable challenges/tokens | Replay and transaction mix-ups | Bind to request and consume once |
| Missing CSRF checks on security settings | Unintended state-changing requests possible | CSRF, origin checks, and appropriate action confirmation |
| No logging/notifications | Delayed detection of unauthorized additions | Controlled auditing, notifications, and management UI |
| Recovery needs only cookie or email | Turns backup path into MFA bypass | Risk- and assurance-based recovery workflow |
| Removing old key before testing new key | Risks locking out legitimate users | Test new credential before revoking when conditions permit |
| Treating SSO redirect reload as reauthenticated | Might merely reuse IdP session | Validate IdP proof of auth method/freshness |

## 14. Checklist Before Permitting Authenticator Addition

- [ ] Clearly distinguish **additional enrollment**, **replacement**, and **recovery**.
- [ ] Target account resolved from verified identity, never trusting client-supplied `account_id`.
- [ ] Current session is valid, unrevoked, and free of unresolved severe risk signals.
- [ ] Checked **authentication level and most recent authentication time**, not just cookie expiry.
- [ ] When required, enforce reauthentication/step-up using an enrolled method of suitable assurance.
- [ ] Enforce CSRF/origin protections and intent confirmation for sensitive changes.
- [ ] Enrollment requests have ID, expiration, and `pending` state bound to the exact account/transaction.
- [ ] WebAuthn verifies challenge, RP ID, origin, registration structure/properties, attestation if needed, and UV/UP per policy.
- [ ] TOTP seeds are protected; activated only after first code verifies successfully.
- [ ] Protect against replay, brute-force attempts, transaction mix-ups, and race conditions.
- [ ] Never write enrollment tokens, private keys, seeds, QRs, or OTPs to logs/analytics.
- [ ] Auditing and notifications occur after adding an authenticator via protected channels.
- [ ] Users can safely view and manage/revoke individual authenticators.
- [ ] When all methods are lost, route to approved recovery; never silently lower policy.
- [ ] Tested stale sessions, suspected hijacked sessions, failed new-factor proofs, and concurrent requests.

## 15. Standards and Conclusion

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): definitions of authenticators, binding, reauthentication, recovery, and authentication assurance levels.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): public-key credential registration, challenges, origin/RP ID, UP/UV, and verifier requirements.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): adding/replacing factors, re-verification, sensitive changes, and recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication and protecting auth flows.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session management, cookies, and post-login security boundaries.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): preventing unintended state-changing requests.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): foundation of the TOTP algorithm and code verification.

**Conclusion:** A still-valid session **does not automatically grant permanent authority to add authentication factors**. The service must confirm the session **achieves the right assurance level and recency**, require reauthentication/step-up when needed, and then **separately verify control of the new authenticator** before binding it to the account. Pending states, single-use challenges, server-side checks, notifications, auditing, and controlled recovery keep factor addition from becoming an account takeover bypass.
