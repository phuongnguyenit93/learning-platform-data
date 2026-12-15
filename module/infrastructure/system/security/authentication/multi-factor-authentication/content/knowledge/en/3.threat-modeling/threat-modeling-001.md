# Assets and Attack Surfaces Across the MFA Lifecycle

A system may require Multi-Factor Authentication (**MFA**) at the login page and still suffer account takeover if an attacker registers a new device, tricks support into resetting an authenticator, hijacks a login session, or exploits an access path that does not require MFA. Therefore, when building a **threat model** for MFA, you cannot merely ask "is the OTP code strong enough?". You must look at the entire **lifecycle of identities and authentication factors**, from account creation to privilege revocation.

This lesson belongs to the **Threat Modeling** chapter, within the scope of **general system security and multi-factor authentication**, without tying to a specific programming language, framework, or vendor. The focus is on identifying **assets to protect, attack surfaces, trust boundaries, abuse paths, and verifiable controls**.

> **Core thesis:** The real-world strength of MFA does not depend solely on the login step. If enrollment, replacement, recovery, or revocation of a factor has weaker protection, an attacker can choose that exact weak path.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify the **security assets** of an MFA system, including identities, authenticators, secrets, sessions, binding states, and audit evidence.
- Distinguish **assets** from **entry points**, **attack surfaces**, **trust boundaries**, and **threat scenarios**.
- Draw basic data flows between users, devices, the identity provider, services, SMS/email providers, and support teams.
- Build a threat table covering **enrollment, activation, authentication, session maintenance, factor addition/replacement, recovery, deactivation, and account termination**.
- Recognize the weaknesses of SMS OTP, TOTP, push, WebAuthn/passkeys, and fallback methods according to their actual scope of protection.
- Analyze the roles of the **help desk, administrators, identity provider (IdP), relying applications, and credential sync systems**.
- Prioritize risks, select controls, and determine how to verify that they are effective.
- Produce a threat model record concrete enough for operations, security, and product teams to review together.

## 2. Five Concepts to Distinguish

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Asset** | What needs to be protected? | Passkey private key, account control, login session |
| **Entry point** | Where can an attacker interact? | Login form, factor enrollment API, account recovery portal |
| **Attack surface** | What is the sum of points, channels, and permissions that can be abused? | Web, mobile, SMS, email, help desk, APIs, devices, IdP |
| **Trust boundary** | Which control domains do data/privileges cross? | From an external browser into the authentication system |
| **Threat scenario** | Who can do what, targeting which asset, causing what impact? | An attacker with a password tricks the system into enrolling a new OTP device to take over the account |

**Assets are not just secret data.** The state "device X is authorized to authenticate account Y" is an **integrity** asset. The ability of the legitimate account owner to regain access is an **availability** asset. Logs trustworthy enough to investigate an MFA reset are an **accountability/traceability** asset.

A vulnerability in an admin console can cause harm even **without leaking any OTP seed**: merely altering the binding between an account and an authenticator allows an attacker to establish a new login path.

## 3. Defining Scope Before Threat Modeling

A threat model must clearly state the **system under review** and what is out of scope.

**Running example:** an enterprise service where employees sign in through a centralized Identity Provider (IdP). Users have accounts and authenticate with a password plus MFA or a passkey; the support team can handle lost-device cases; internal applications trust the login result. The service has a web interface, a mobile app, session APIs, and audit logs.

Minimum scope items to document:

- **Identities:** end users, privileged users, support staff, IdP administrators, service accounts.
- **Access channels:** web, mobile, shared computers, personal devices, remote login.
- **Methods:** password + TOTP, push, FIDO2/passkey; SMS/email if still used as fallback.
- **Related services:** IdP, relying applications, SMS/email gateways, notification systems, passkey sync vaults, help desk, administration.
- **Post-login resources:** user data, administrative accounts, funds/permissions/privileges requiring step-up.
- **Lifecycle:** account onboarding, adding factors, normal use, device replacement, recovery, removing factors, locking/revoking accounts.

The example is illustrative only. **Do not assume every system shares the same IdP, passkey sync, or support desk.** When applying this in practice, replace the diagram with the actual architecture, roles, and methods in use.

## 4. Catalog of Assets to Protect

Assign asset IDs so every risk, control, and test result maps to the right object.

| ID | Asset | What Must Be Protected | Consequence of Compromise |
| --- | --- | --- | --- |
| **A01** | Identity and account control | Authenticity, integrity | Account takeover, user impersonation |
| **A02** | Primary credentials | Passwords/verification records and authentication channel | Unauthorized login or opening a path to MFA bypass |
| **A03** | Authenticators and associated secrets | OTP seeds, private keys, enrolled keys/devices | Others can generate authentication evidence |
| **A04** | Account–authenticator bindings | Factor list, status, UV policy, and binding lock | Adding attacker factors, disabling legitimate factors |
| **A05** | Recovery flows and mechanisms | Recovery codes, fallback channels, reset decisions | Bypassing primary MFA or locking out the owner |
| **A06** | OTP/push/notification channels | Correct destination, integrity, and availability | Tricking approvals, intercepting notifications, loss of authentication capability |
| **A07** | Login sessions and tokens | Session cookies, refresh tokens, authentication state | Session hijacking even after MFA succeeded |
| **A08** | Authentication configuration and policies | MFA/UV requirements, fallback methods, exemptions | Downgrading authentication level or opening bypass paths |
| **A09** | Administrative/support privileges | Reset roles, key issuance, IdP administration | Abuse of privilege and invalid factor resets |
| **A10** | Audit data | Login history, MFA changes, reset/revoke logs | Loss of evidence or delayed incident detection |
| **A11** | Trust and integration infrastructure | IdP, relying apps, SMS/email providers, sync accounts | Incidents propagating across organizational boundaries |
| **A12** | Legitimate access availability | Backup devices, support workflows, system availability | Account owner locked out, operational disruption |

### Prioritizing by the Three Security Properties

- **Confidentiality:** do not expose TOTP seeds, recovery codes, private keys, or session tokens.
- **Integrity:** prevent unauthorized parties from altering enrolled factors, MFA policies, or account privileges.
- **Availability:** legitimate users can still sign in/recover; the system is not blocked by lost devices or denial of service.

For MFA, **the integrity of binding state and recovery workflows is often just as critical as keeping keys confidential**.

## 5. Who Can Create Threats?

The model should examine **attacker capabilities and positions**, rather than blaming every failure on an "external hacker."

| Actor / Starting Point | Assumed Capabilities | Sample Risk |
| --- | --- | --- |
| Remote phisher | Sends phishing messages, holds leaked passwords | Tricks user into entering OTP, pressures push approval |
| Controller of a phone number/mailbox | Receives SMS/email sent to that channel | Abuses OTP or recovery |
| Holder of a stolen login session | Sends requests with a valid token | Enrolls new MFA, accesses data |
| Possessor of a lost/stolen device | Physical access depending on device lock strength | Attempts to use authenticator or unlocked session |
| Malware on endpoint | Observes/interacts within user session | Abuses post-login privileges |
| Tricked or malicious support staff | Has reset/recovery functions | Removes old factor, enrolls fake factor |
| Compromised admin/integration partner | Modifies configuration, API keys, or policies | Weakens MFA requirements broadly |
| Legitimate user making mistakes | Loses backup key, approves by mistake | Locks out account, approves unfamiliar access |

Not every actor has every capability. **Document explicit assumptions**: "an attacker who knows the password but lacks the second factor" is completely different from "an attacker who already holds a valid admin session." Defenses must match the assumed capabilities.

## 6. Data Flows and Trust Boundaries

Simplified model for the enterprise example:

```mermaid
flowchart LR
    U["User"] --> B["Browser / app"]
    B -->|"Login, add factor, recovery"| IDP["Identity service / IdP"]
    B <-->|"WebAuthn request / result"| AUTH["Authenticator / passkey"]
    IDP <-->|"OTP / push"| CH["SMS, email, push provider"]
    IDP -->|"Assertion / token"| APP["Relying application"]
    APP -->|"Session"| B
    HD["Help desk / Admin"] -->|"Reset, revoke, policy"| IDP
    IDP --> LOG["Audit / monitoring"]
    APP --> LOG
```

This logical diagram **does not depict every real-world connection**. For example, push notifications may route from the IdP through a notification provider to the device; synced passkeys involve a credential management service; federated applications may use SAML or OpenID Connect.

### Boundaries to Mark

**TB1 – Device/user ↔ authentication service.** Browsers, networks, and endpoints are not in the same trust domain as the server. Examine origin, challenge, TLS, session, compromised devices, and user behavior.

**TB2 – Authentication service ↔ messaging providers.** SMS, email, push, or telecom networks have varying reliability and channel-ownership models. Never assume a phone number or email always belongs to the account owner.

**TB3 – Authentication service ↔ support/administration.** Help desk staff can alter MFA state with high privilege; require approvals, least privilege, auditing, and protection of support staff identities.

**TB4 – IdP ↔ relying applications.** Applications must validate tokens/assertions, audience, issuer, expiration, and required authentication level; never trust arbitrary client-supplied data.

**TB5 – Authenticator ↔ sync/recovery ecosystem.** With synced passkeys, key management also depends on the sync account and platform recovery procedures.

**TB6 – Service ↔ logging/monitoring system.** Logs can expose metadata, yet still need sufficient integrity and availability for investigation; log-view permissions should not automatically equal MFA-reset permissions.

A threat model that fails to mark trust boundaries often overlooks **third-party systems capable of influencing identity acceptance**.

## 7. Attack Surface Across the Entire Lifecycle

To avoid focusing solely on the login form, divide the lifecycle into moments where privileges or states change.

| Stage | Entry Points / Main Flows | Assets Easily Affected |
| --- | --- | --- |
| 1. Identity provisioning | Account creation, invite, SSO provisioning | A01, A08 |
| 2. Factor enrollment | TOTP QR, FIDO key, adding phone number, device binding | A03, A04 |
| 3. Login | Password, OTP, push, WebAuthn challenge | A01, A03, A06 |
| 4. Session maintenance | Cookies, refresh tokens, "remember this device" | A07 |
| 5. Factor changes | Adding key, changing phone, removing MFA, raising/lowering policy | A04, A08 |
| 6. Recovery | Backup codes, email/SMS, help desk, account recovery | A05, A09 |
| 7. Revocation | Revoking device, locking account, logout, offboarding | A03, A04, A07 |
| 8. Audit / operations | Logs, policy management, alerts, third-party integrations | A08, A10, A11, A12 |

**An entry point can be an administrative action, not necessarily a public URL.** Being able to change a recovery phone number through the help desk is also an attack surface. Likewise, a legacy application accepting logins without MFA is a policy-bypass surface, even if users do not see it in the main UI.

## 8. Provisioning Stage: Binding the Wrong Account from the Start

Before MFA exists, the system must know **which identity** a factor will be bound to.

### Threat Scenarios

- An account registration invite is sent to the wrong recipient or can be redeemed by someone other than the intended recipient.
- An email address is used as an identity key without verifying control over it.
- An old account is reactivated with an email/phone number that has since been reassigned to a new owner.
- Linking an SSO account to an internal account relies on a mutable or insufficiently trustworthy attribute.
- A temporary account is granted privileges before identity proofing completes.

### Controls

Establish an **authoritative source of identity**, onboarding/linking rules, channel-ownership verification, and stale-account handling policies. Linking operations must avoid relying solely on unstable attributes as proof. For high-privilege accounts, independent approval workflows may be required.

**Verification evidence:** test expired invites, recycled email addresses, duplicate accounts, account reprovisioning, and changes to linking attributes. Results must prove someone cannot accidentally or intentionally bind an authenticator to an identity they do not own.

## 9. Enrollment Stage: Long-Term Takeover Risk

**Enrollment** is when an authenticator becomes bound to an account. If an attacker successfully adds a factor they control, they can establish a persistent login path even if the user later changes their password.

### Surfaces to Inspect

- **"Add device"**, **"Add passkey"**, and **"Add phone number"** pages/APIs.
- TOTP QR/seed and secrets issued during setup.
- WebAuthn registration challenge and storage of credential ID/public key.
- APIs that update the verified/enabled state of an authenticator.
- The active session used to authorize enrollment.
- Notification flows when MFA changes occur.

### Typical Threats

**T1 – Unauthorized enrollment:** an attacker with a password or valid session enrolls a second method without proving possession of an existing factor.

**T2 – Binding target manipulation:** a request or admin action binds an authenticator to a different account due to weak authorization/identifier checks.

**T3 – Enrollment secret exposure:** TOTP QR/seed is written to logs, screenshots, improper backups, or shared over the wrong channel.

**T4 – Stale request replay:** the system accepts an expired or already-used registration challenge or response.

### Controls and Criteria

- Require appropriate **reauthentication/step-up** before adding factors, especially for privileged accounts.
- Use fresh, time-bounded challenges bound to the exact session, account, and purpose.
- For WebAuthn, verify **origin, RP ID, challenge, credential, and user verification requirements** per policy.
- Verify the newly enrolled authenticator can actually produce valid proof before activating it.
- Never log seeds or recovery codes; protect them at the secret tier.
- Alert via existing channels when a factor is added; provide a way to cancel/investigate.
- Apply rate limits and auditing to both APIs and administrative interfaces.

**Testing question:** can someone with an aged authenticated session but no current factor add a new key on their own? If yes, that is a policy decision that must be evaluated and controlled rather than assumed safe by default.

## 10. Specific Assets by Authenticator Type

| Method | Core Assets | Attack Surfaces to Inspect |
| --- | --- | --- |
| **TOTP/HOTP** | Shared secret, counter/time state, account binding | Enrollment QR, seed storage, app migration, verifier and retry limits |
| **SMS OTP** | Number control, time-limited code, routing metadata | SIM swap, porting, lock-screen message previews, number changes |
| **Email OTP/magic link** | Mailbox, link/code, email session | Mailbox compromise, forwarding rules, overlapping recovery channel |
| **Push** | Device registration, push token/channel, approval decision | MFA fatigue, accidental approval, device replacement, spoofed context |
| **FIDO2/passkey** | Private key, public key, credential ID, RP binding, UV policy | Enrollment, user verification, recovery/sync, compromised device |
| **Physical security key** | Device, PIN/UV if present, enrollment state | Lost key, using non-UV key when policy requires UV, backup workflow |
| **Recovery codes** | Secrets used to restore access | Issuance, storage location, reuse, sharing, reset |
| **Certificate-based auth** | Private key, certificate, CA, and revocation state | Exportable keys, certificate management, trust store, revocation |

### Key Distinctions to Document Accurately

**TOTP** does not inherently bind codes to a website's origin; a code can be phished on a fake site and relayed while still valid. **WebAuthn** is designed to bind signatures to the RP/origin context, defending against a common class of phishing—but only when both client and verifier validate properly.

**User presence (UP)** is different from **user verification (UV)**. Touching a key does not automatically prove a PIN or biometric was used. A passkey with UV can satisfy multi-factor requirements in a single gesture, but not all passkeys/credentials provide the same assurance level or key-exportability policy.

**A strong authenticator cannot fix a weak recovery channel.** You must also examine how it is created, replaced, and revoked.

## 11. Login Stage: Where Attackers Usually Try First

Entry points include the login UI, password verification API, OTP verifier, push triggers, WebAuthn assertions, and SSO flows.

### Primary Threats

- **Credential stuffing/password spraying:** trying leaked credentials or common passwords across many accounts.
- **Real-time phishing:** capturing passwords and OTP codes and relaying them to the legitimate service while still valid.
- **OTP guessing/replay:** exploiting short codes, missing rate limits, or acceptance of already-used codes.
- **Fallback bypass:** picking a weaker path from another page or flow.
- **Enumeration:** API responses unnecessarily revealing which accounts or factors exist.
- **Downgrade:** the service skips MFA when an upstream service or device reports an unverified condition.
- **Improperly bound WebAuthn results:** the verifier skips checking challenge, origin, RP ID, or policy-required flags.

### Risk Mitigation

Apply per-account and contextual rate limiting, anomaly alerts, and non-revealing error messages. For OTP, enforce expiration, single-use, and retry controls. For WebAuthn, the verifier must check the **full cryptographic context**, not merely "has a valid signature." Never let the client declare that MFA succeeded via an unprotected request parameter.

**Evidence:** positive and negative test cases must prove that codes/challenges cannot be reused, assertions cannot be used for a different RP, MFA cannot be bypassed through an alternate endpoint, and accounts cannot be enumerated in bulk from responses.

## 12. Push Fatigue: Possession Factors Can Still Be Manipulated

Having an authenticator app on a device does not mean every **Approve** tap was initiated by the account owner. An attacker who knows the password can repeatedly trigger push prompts until the user grows tired, taps by mistake, or is social-engineered into believing it is a legitimate support request.

**Assets at risk:** approval decision, accuracy of login context, trustworthiness of the notification channel, and account control.

**Priority controls:**

- Require **number matching** or context-rich confirmation instead of a generic Approve button where appropriate.
- Rate-limit requests and suppress repeated prompts.
- Display device/application details and warn clearly if the user did not initiate the login.
- Support **Deny / Report suspicious activity**.
- Monitor clusters of denied or unanswered prompts in short windows.
- Prefer phishing-resistant methods for high-risk accounts.

Number matching **reduces accidental approvals**, but does not provide the same protection as an RP-bound WebAuthn signature. Users can still be guided through a separate phishing flow.

## 13. Session Maintenance Stage: MFA Is Done, Risk Remains

After authentication, services typically issue a cookie or session token. This is a **separate asset** from OTP/passkeys: an attacker holding a valid session may not need to pass MFA again.

### Session Attack Surface

- Session cookies, access/refresh tokens, remembered devices.
- Validity lifetimes, idle timeouts, session renewal.
- Exposure of tokens from devices, logs, URLs, extensions, or insecure channels.
- **"Remember this device"** pages/APIs, storage locations, and trust revocation.
- Sensitive actions performed **without requiring reauthentication**.
- Logout and revocation mechanisms when a user loses a device or is compromised.

### Controls to Verify

- TLS, cookie flags such as `Secure`, `HttpOnly`, and `SameSite` where appropriate, plus XSS/CSRF defenses.
- Lifetimes, renewal policies, and detection of anomalous session behavior.
- Session/token revocation across all devices when needed by users or admins.
- Step-up before changing recovery email, disabling MFA, adding authenticators, or granting high privileges.
- Where supported, evaluate sender-constrained/token-binding mechanisms to reduce token replay on other devices.
- Review "remember device" flows so an old session does not become a permanent MFA exemption.

**Do not confuse authentication with authorization.** MFA does not fix an application flaw that lets one account view another user's data; access control must enforce authorization on every resource and action.

## 14. Adding, Changing, and Removing Factors: Every Change Is Sensitive

Switching phones or migrating from TOTP to a passkey is a **security state change**. An unprotected change flow can have the same effect as handing house keys to a stranger.

| Action | Attack Surface | Expected Controls |
| --- | --- | --- |
| Add passkey/key | Add-device page, aged session | Step-up, fresh challenge, independent alert |
| Change phone number | Profile update form, new SMS | Verify number change, avoid trusting only old or new number |
| Migrate TOTP app | QR/seed and device transfer tools | Protect secret, verify new device, revoke old one |
| Remove last factor | "Remove" button, management API | Prevent downgrading account into an unpermitted state |
| Set default factor | Preference or policy change | Prevent weakening account assurance via trivial change |
| Add trusted device | Session, cookie, or confirmation code | Limit and display revocable trusted-device list |
| Remove factor after lost device | Help desk, recovery UI | Ownership verification, logging, post-change notification |

A useful rule is **"changing a factor must carry assurance at least commensurate with the risk that factor protects."** Implementation may differ between consumer and admin accounts, but someone holding only an old session should not easily strip away all layers of protection without additional checks.

## 15. Account Recovery: Where All of MFA Easily Collapses

In practice, users lose phones, forget PINs, break security keys, or lose access to sync accounts. **Recovery** must ensure availability for legitimate users without becoming a "backdoor" for attackers.

### Entry Points to Inventory

- **Forgot password / Can't use MFA** links.
- One-time recovery codes.
- Email or SMS used to verify reset requests.
- Support processes via phone, chat, ticket, or in person.
- Administrative **Reset MFA / Remove authenticator** functions.
- Migration flows from an old account/device to a new one.
- Organizational emergency access methods.

### Typical Scenarios

**R1 – Social engineering the help desk:** a caller provides easily obtainable personal data to request MFA removal.

**R2 – Recovery channel takeover:** the recovery mailbox or phone number is compromised, so codes/links go to someone else.

**R3 – Recovery code reuse:** already-used codes are still accepted or stored in an easily readable location.

**R4 – Silent enrollment after reset:** after a reset, the system allows enrolling a new factor without notifying a still-trusted channel.

**R5 – Denial of recovery:** overly brittle workflows lock out legitimate users, especially those with only a single device.

### Valuable Controls

- Enroll backup methods while the account is still in a trusted state.
- Make recovery codes sufficiently unpredictable, limit attempts, store/transmit securely, and enforce single-use where policy requires.
- Verify identity using stronger evidence than public data; equip the help desk with verification checklists, scoped permissions, and auditing.
- For privileged accounts, consider **separate approval, waiting periods, or additional verification**.
- Send notifications outside the channel just modified whenever feasible.
- Revoke untrusted old sessions/factors and validate the new device.
- Provide accessible backup options for legitimate users.

**Having phishing-resistant passkeys at login does not make the whole account phishing-resistant if recovery allows falling back to weakly controlled email/SMS.** Threat models must evaluate the **weakest real path still permitted**.

## 16. Synced Passkeys: An Additional Trust Domain to Manage

WebAuthn-based passkeys can be **synced across multiple devices** within a supporting ecosystem or **bound to a specific device/hardware key**.

For synced passkeys, the asset map must also include:

- The account and security policies of the **credential sync service**.
- Which devices are permitted to receive credentials.
- Workflows for provisioning new devices, recovering devices, and changing sync accounts.
- Mechanisms protecting keys during storage and synchronization.
- Whether employees use personal accounts or organization-managed accounts.

**Syncable does not automatically mean insecure.** It improves usability and recoverability, but it changes assumptions about **credential exportability/portability and recovery paths**. If a policy requires keys never to leave specific hardware, not all synced passkeys can be treated as equivalent to device-bound authenticators.

### Threat Modeling Questions

1. If the sync account is compromised, can an attacker add a new device that receives credentials?
2. Does a new device require user verification and additional protections?
3. Can users view and revoke untrusted devices/passkeys?
4. When an employee leaves, does the organization control the sync source and credential revocation?
5. If policy demands hardware or high assurance, can the system **distinguish and enforce** the appropriate credential type?

Do not assume an RP service always knows exactly how many times a key has been copied; observability depends on authenticator mechanisms, metadata, and platform policies.

## 17. Revocation, Account Lockout, and Offboarding

When an account is suspected of compromise, an employee leaves, or a device is lost, **revocation is not just deleting one row from an MFA list**.

### Items That May Need Separate Revocation

- Individual enrolled authenticators/credential IDs or TOTP seeds.
- Authorization to use an old recovery phone number or email.
- Session cookies, refresh tokens, and trusted-device state.
- Privileges in the IdP, relying apps, admin roles, and access tokens.
- Help desk access or admin accounts previously granted to the employee.
- Other passwords/secrets at risk of exposure.

### Notable Risks

**Revoking an authenticator does not automatically end already-authenticated sessions.** If session tokens remain valid, someone holding a session can keep accessing resources until the system terminates or rejects the token.

**Revoking at the IdP does not guarantee every relying app immediately rejects its local session.** You must understand each system's session, token, logout, and revocation-sync behavior.

**Deleting an authenticator on the server is not the same as deleting the credential on a device or sync account.** For access control, what matters is that the server stops accepting the revoked credential; cleaning up device-side data further supports security and privacy.

**Completion criteria:** holders of old factors cannot start new sessions, related sessions/tokens are handled per policy, relying apps do not retain unauthorized access, and legitimate users have an appropriate new access path.

## 18. MFA Across IdP, SSO, and Relying Applications

In a centralized login architecture, an application may not check OTPs or WebAuthn itself; it relies on the **authentication result from the IdP**. In that case, the attack surface also lies in the **trust linkage** between the two systems.

### Assets and Information to Protect

- Assertions/tokens and the keys/certificates used to sign and verify them.
- Identity attributes mapped from the IdP to the application.
- Information about the **authentication level** if the application requires MFA or step-up.
- Local sessions created by the application after SSO.
- Rules allowing fallback logins or local accounts.

### Questions to Ask

- Does the application properly **verify tokens/assertions** for issuer, audience, signature, expiration, and relevant conditions?
- Does the application distinguish **"user is logged in"** from **"user recently completed sufficiently strong MFA"**?
- Do local accounts or legacy interfaces still grant access without going through the IdP?
- If the IdP resets MFA, does the application receive appropriate signals to require reauthentication?
- When user access is revoked, how long do sessions in relying apps survive?

**Never rely on a UI variable or client-asserted attribute to treat MFA as completed.** Applications must rely on signed/verified results and policies from trusted sources.

## 19. Support and Administration: A Privileged Attack Surface

End users may need multiple factors to sign in, yet support staff sometimes have permission to **remove or reset someone else's factors**. Consequently, help desk privileges are a critical security asset.

### Risks

- Tricking support staff over the phone or via tickets.
- Using public personal information as recovery "proof."
- Administrators accidentally or intentionally disabling MFA requirements for a group.
- A compromised support account performing bulk resets.
- Uncontrolled break-glass accounts becoming a routine login path.
- Policy changes whose logs fail to show who made them, when, and why.

### Controls

- **Least privilege:** grant reset rights only within authorized scope; separate view permissions from modify permissions.
- **Phishing-resistant MFA** for admin/support accounts wherever feasible.
- **Separation of duties** or additional approval for resetting privileged accounts.
- Independent identity-verification checklists for every request.
- Log the reason/ticket, actor, subject, changed device/factor, and outcome.
- Alert on anomalous resets, especially bulk or out-of-hours resets.
- Periodically review break-glass privileges and test emergency procedures within controlled scope.

A workflow that is sufficiently secure must **resist forged requests while still helping legitimate users**. Do not rely on "staff will recognize the voice" or information widely known inside the organization.

## 20. STRIDE as a Review Questionnaire

**STRIDE** is a systematic way to categorize threats. It does not replace business understanding, but helps teams examine multiple attack angles.

| STRIDE Category | Question Applied to MFA | Example Surface |
| --- | --- | --- |
| **Spoofing** | Who can impersonate a user, device, or IdP? | Login, device enrollment, recovery |
| **Tampering** | Who can alter MFA bindings or verification results? | Add/remove authenticator API, policy config |
| **Repudiation** | Is there trustworthy evidence of who reset or revoked? | Help desk, activity logs |
| **Information Disclosure** | Can seeds, tokens, recovery codes, or metadata leak? | QR codes, logs, backups, email |
| **Denial of Service** | Can users be locked out via push spam or lost devices? | Verifier, rate limits, recovery |
| **Elevation of Privilege** | Can a weak session add MFA and gain admin access? | Step-up, admin override, SSO |

**Example of a complete threat statement:**

> "An attacker already holding a standard employee session (precondition) can invoke the add-authenticator function without step-up (entry point), altering the account's factor list (asset A04), thereby maintaining unauthorized login access (impact)."

This statement is concrete and testable compared to "MFA might get hacked." It leads directly to a test question: **does the add-authenticator function enforce sufficiently strong reauthentication and write an audit log?**

## 21. Threat → Control → Evidence Map

The table below is a **starting template**, not a substitute for inspecting the actual environment.

| ID | Threat | Assets | Priority Controls | Evidence to Collect |
| --- | --- | --- | --- | --- |
| T01 | Enrolling rogue factor after obtaining password | A01, A04 | Step-up, alerts, account-bound challenge | Attempt to add factor with low-assurance session is denied |
| T02 | TOTP seed exposed during enrollment | A03 | Protect QR/seed, no logging, access restrictions | Verify logs and artifacts contain no secrets |
| T03 | Real-time OTP phishing | A01, A03 | Phishing-resistant methods, risk detection | Login attempt via different origin cannot use WebAuthn |
| T04 | Push fatigue | A06, A01 | Number matching, rate limits, alerts | Rejecting unfamiliar push and limiting spam |
| T05 | OTP/challenge reuse | A03, A01 | Anti-replay, TTL, rate limits | Reuse of previously accepted code is rejected |
| T06 | Post-MFA session hijacking | A07 | Cookie/token controls, revocation, step-up | Revoked token is no longer accepted |
| T07 | Help desk reset without verification | A05, A09 | Verification workflow, RBAC, approval | Reset request with insufficient proof is denied |
| T08 | Bypassing MFA via legacy API/app | A08, A01 | Consistent policy, no bypass paths | Test all permitted access channels |
| T09 | Credentials synced to untrusted device | A03, A11 | Protect sync account, device management | Adding/revoking devices is controlled |
| T10 | MFA revoked while session persists | A07, A04 | Synchronized session/token revocation | Test reuse of old session |
| T11 | SSO trusts inaccurate MFA claims | A01, A08, A11 | Verify assertions and assurance level | Invalid/under-assured assertion is rejected |
| T12 | Tampering/deleting reset logs | A10, A09 | Scoped audit access, centralized storage, integrity protection | Logs exist for all privileged actions and tampering triggers alerts |

A practical tracking table should add **owner, severity, status, review date, existing controls, missing controls, and retest date**.

## 22. Assessing Risk by Impact and Likelihood

A simple **qualitative** scale helps prioritize without creating false precision:

**Impact (I):**
- **1 – Low:** limited effect, straightforward remediation.
- **2 – Medium:** compromise of a standard account, service disruption, or partial data exposure.
- **3 – High:** compromise of privileged accounts, mass MFA changes, loss of sensitive data, or widespread disruption.

**Likelihood (L):**
- **1 – Low:** requires hard-to-meet simultaneous conditions; multiple effective controls already exist.
- **2 – Medium:** plausible scenario in the target environment.
- **3 – High:** easily accessible entry point, few barriers, and evidence of real-world attacks in similar contexts.

**Illustrative prioritization:** use the `(I,L)` pair and control status rather than treating multiplication as "scientific probability." For example:

| Scenario | I | L | Priority Note |
| --- | --- | --- | --- |
| Admin MFA reset based solely on phone call | 3 | 3 | **Critical:** address before deployment |
| Missing alert when adding a new passkey | 2–3 | 2 | High if sessions can be stolen |
| TOTP reuses an already accepted code | 2 | 2 | Fix verifier and retry limits |
| Standard user loses backup key | 1–2 | 2 | Prioritize around legitimate recovery capability |

These numbers are **planning examples only**. Real-world ratings depend on data sensitivity, account privileges, user count, exposure frequency, and defensive capability.

### Distinguishing Inherent Risk from Residual Risk

- **Inherent risk:** risk before accounting for existing controls.
- **Existing controls:** measures actually operating, not merely documented on paper.
- **Residual risk:** risk remaining after evaluating control effectiveness.
- **Decision:** accept, mitigate, avoid, partially transfer, or monitor under organizational governance.

**"MFA is enabled" is just one control on the list, not a conclusion that residual risk is zero.**

## 23. Worked Example: Threat Model for an Enterprise Admin Portal

Assume an admin portal uses SSO. Administrators authenticate using a passkey with user verification; if they lose their device, they call the help desk for a reset. After SSO, the portal issues a session cookie valid per policy. The system has device-management APIs and event logs.

### Step A — Select Critical Assets

- **A01:** control of administrative accounts.
- **A04:** list of authorized authenticators.
- **A05:** reset/recovery capability.
- **A07:** active administrative sessions.
- **A09:** help desk privileges.
- **A10:** evidence of resets and logins.

### Step B — Mark the Three Most Dangerous Boundaries

1. External caller ↔ help desk: identity verification across a spoofable channel.
2. User session ↔ add-passkey API: does an aged session carry enough assurance for sensitive actions?
3. IdP ↔ admin portal: are existing app sessions revoked when the IdP resets an authenticator?

### Step C — Write Testable Scenarios

**S1:** Someone knowing only public employee details asks the help desk to reset MFA. **Pass condition:** the request is denied without policy-compliant proof/approval, and logs plus alerts are generated.

**S2:** Someone holding a hijacked admin session tries to add a new passkey. **Pass condition:** the API requires sufficiently strong step-up, not relying solely on possession of an old cookie.

**S3:** An administrator's authenticator is revoked, yet the app retains the session. **Pass condition:** the revocation policy explicitly defines which sessions must terminate, when, and with what test evidence.

**S4:** A legacy login flow bypassing the IdP still exists. **Pass condition:** every administrative access path enforces matching authentication policy or is removed/specially controlled.

### Step D — Record Decisions

| Item | Assumed Finding | Priority Action |
| --- | --- | --- |
| Help desk reset | Lacks independent verification | Add approval workflow and auditing |
| Add passkey | Requires only valid session | Enforce appropriate reauthentication |
| Revocation | IdP and app sessions out of sync | Design logout/revocation contract |
| Legacy API | Has local login without MFA | Close bypass path or enforce policy |
| Audit | Does not record reset actor ID | Add events with actor/subject and reason |

This is an **analytical exercise**, not test results of a real system. In practice, every finding must be linked to an owner, ticket, and actual telemetry.

## 24. Testing Without Making Unauthorized Changes

Threat modeling creates value when it drives **validation** in an authorized environment. Typical test cases:

| Category | Test Case | Expected Result |
| --- | --- | --- |
| Enrollment | Add factor when session assurance is insufficient | Reauthentication required or denied |
| Enrollment | Register credential for another account | Denied, appropriate event logged |
| OTP | Wrong, expired, or already-used code | Not accepted |
| Push | Multiple requests not initiated by user | Rate-limited/alerted, never auto-approved |
| WebAuthn | Expired challenge, mismatched RP/origin, missing UV when policy requires UV | Verifier rejects |
| Session | Use session after policy-defined revocation | No longer accepted |
| Recovery | Help desk reset with insufficient evidence | No reset performed, attempt logged |
| Recovery | Reuse consumed recovery code | Rejected |
| Change | Remove last factor violating policy | Blocked or routed to safe workflow |
| SSO | Assertion with wrong issuer/audience or insufficient auth level | Rejected by application |
| Audit | Reset/add/remove MFA | Records actor, subject, timestamp, change type, outcome |
| Availability | Lose primary device with valid backup option | Recovers without improperly lowering assurance |

These tests must use **controlled test accounts, devices, logs, and data** under organizational approval. Never test by deceiving real support staff, hijacking communication channels, stealing real sessions, or operating on someone else's account.

## 25. Logging, Anomaly Detection, and Privacy

Observable events should include:

- Successful and failed logins; authentication method and associated assurance level.
- Enrollment, verification, addition, removal, and replacement of authenticators.
- Changes to email, phone number, recovery channels, or MFA policies.
- Recovery/reset requests, requester, approver, and outcome.
- Bursts of push prompts or failed OTP attempts within short intervals.
- Credential/token/session revocations, account locks, or offboarding.
- Changes to help desk/admin privileges and IdP policy changes.

**Never store actual OTP values, seeds, recovery codes, private keys, or session tokens in logs.** Record only minimal metadata for traceability, protect log integrity, and restrict read access.

### High-Priority Alerts

- New factor enrolled immediately after an anomalous login.
- MFA reset on a high-privilege account outside normal workflows.
- Clusters of denied or unanswered push notifications.
- Multiple accounts reset by a single support account in a short period.
- Disabling MFA or modifying fallback policies broadly.
- Sessions continuing anomalous activity after a credential is revoked.

IP, location, and device signals are **supporting indicators**, never absolute proof of a real person. Monitoring mechanisms must also comply with privacy, retention, and authorization policies.

## 26. Self-Assessment Exercises

### Question 1 — Identifying Assets

An account has two passkeys. An attacker does not obtain any private key, but modifies the credential list on the server to add their own key.

**Question:** Which assets are compromised?

**Answer:** Primarily the **integrity of the account–authenticator binding (A04)** and identity control (A01). Exposing existing private keys is not necessary to cause account takeover.

### Question 2 — Trust Boundaries

A service sends SMS OTPs through an external telecom provider.

**Question:** What must be included in the threat model?

**Answer:** The boundary between authentication service ↔ SMS provider ↔ device/number owner; must consider number changes/porting, channel control, reliability, and consequences if the number no longer belongs to the account owner.

### Question 3 — Strong Login Method, Weak Recovery

Accounts use passkeys with UV. The help desk can remove a passkey when a caller knows the employee's name and department.

**Question:** What is the priority control?

**Answer:** Protect **recovery/admin resets** with independent verification, least privilege, approvals for sensitive accounts, logging, and alerts. Upgrading passkeys alone does not fix this bypass path.

### Question 4 — Insufficient Revocation

An administrator removes TOTP from a compromised account; a relying application still accepts the old session cookie.

**Question:** Why is "MFA revoked" insufficient?

**Answer:** Because **sessions (A07)** are a separate asset from authenticators (A03/A04). You must handle sessions/tokens and logout policies between the IdP and applications.

### Question 5 — Synced Passkeys

An organization allows passkeys to sync to employees' personal accounts.

**Question:** What needs to be added to the model?

**Answer:** Sync accounts, device-addition/recovery workflows, device management rights, offboarding, and credential revocation capability; distinguish exportable vs. non-exportable key requirements from phishing resistance.

### Question 6 — Testing Focus

An engineer suggests testing only "login fails on wrong OTP" and then declaring MFA secure.

**Question:** Which stages are missing?

**Answer:** At least enrollment, factor change/removal, recovery/help desk, sessions, SSO/fallback, revocation, logging, and legitimate access availability when a device is lost. One wrong-OTP case does not represent the full lifecycle.

## 27. Shared Team Threat Model Record Template

Each threat can be recorded on one row:

| Field | What to Fill In |
| --- | --- |
| **ID and name** | E.g., `MFA-T07 – Help desk reset for wrong person` |
| **Assets** | A01, A04, A05, A09 |
| **Lifecycle** | Recovery / factor replacement |
| **Entry point** | Help desk, ticket, reset API |
| **Boundary** | External caller → privileged staff |
| **Attacker capability** | Knows public employee info, lacks MFA factor |
| **Scenario** | Requests removal of someone else's authenticator |
| **Impact** | Account takeover or legitimate owner lockout |
| **Current controls** | E.g., verification workflow + approval |
| **Gaps** | E.g., approver not audited |
| **I/L and priority** | Chosen according to organizational context |
| **Owner** | Responsible team |
| **Testing** | Test case rejecting reset with insufficient proof |
| **Status / review cadence** | Open / in progress / verified, next review date |

**Do not mark "verified" merely because a policy was written down.** There must be corresponding configuration evidence, test results, or operational records. If it is unknown whether an entry point exists, record **unverified** and assign an owner to confirm.

## 28. Checklist Before Finalizing an MFA Threat Model

- [ ] Specific scope, architecture, account types, and authentication methods are documented.
- [ ] Asset inventory covers secrets, binding states, sessions, recovery, and audit logs.
- [ ] Entry points cover web/mobile/API, help desk, IdP, SMS/email, devices, and passkey sync.
- [ ] Trust boundaries cover user, authenticator, verifier, third parties, and relying apps.
- [ ] **Account provisioning / factor enrollment** is examined, not just the login form.
- [ ] TOTP/SMS/push/WebAuthn are evaluated according to each mechanism's actual traits and limits.
- [ ] Replay protection, retry limits, and alerts are in place for applicable methods.
- [ ] If WebAuthn is used, the verifier checks challenge, origin, RP ID, signature, and UV/UP per policy.
- [ ] Adding, changing, removing factors, and trusted devices require appropriate step-up.
- [ ] **Help desk resets**, recovery codes, and fallback channels are reviewed.
- [ ] Passkey sync, device migration, and post-offboarding revocation are accounted for.
- [ ] Sessions/tokens are checked after removing factors or locking accounts.
- [ ] Legacy login paths, local accounts, and SSO apps do not bypass MFA.
- [ ] Admin/support privileges follow least privilege and are audited.
- [ ] Critical events are logged without exposing OTPs, seeds, recovery codes, or tokens.
- [ ] Plans exist for users who lose devices as well as appropriate accessibility options.
- [ ] Risks are assessed with clear assumptions, owners, mitigations, and test criteria.
- [ ] The model is reviewed whenever new methods are added, IdPs change, recovery changes, or incidents occur.

## Key Takeaways

- **MFA is a security lifecycle**, not just a second-factor input screen.
- **Critical assets** include keys/secrets, account–authenticator bindings, sessions, admin privileges, recovery, and audit evidence.
- **Attack surfaces** appear across enrollment, login, sessions, device changes, resets, revocation, SSO, and the help desk.
- **Trust boundaries** determine where independent verification is needed: user ↔ service, service ↔ third parties, IdP ↔ applications, help desk ↔ accounts.
- **Phishing-resistant methods like WebAuthn do not automatically protect recovery or stolen sessions.**
- **Revoking a factor does not always mean revoking sessions**, and non-exportable keys do not automatically prevent abuse of a valid session.
- A threat model is useful when each scenario includes **asset, preconditions, entry point, impact, controls, evidence, and owner**.

### References

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator lifecycle, authentication, recovery, assurance levels, and technical constraints.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor selection, phishing risks, enrollment, and recovery.
- [OWASP – Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): methodology for identifying assets, data flows, boundaries, and threat scenarios.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login, brute-force controls, and reauthentication.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie/token protection, lifetimes, and session revocation.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): challenge, RP ID, origin, user presence, user verification, and signature verification.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): passkey principles and credential storage/sync models.
- [IETF RFC 6238 – Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): TOTP characteristics and time-step constraints.
- [IETF RFC 4226 – HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): HOTP characteristics and counter verification.

> **Scope of use:** These tables and scenarios are educational examples for building threat models within authorized scope. When applying them to a real system, replace assumptions with accurate architecture and threat intelligence, check current standard versions, and evaluate relevant legal or organizational requirements.
