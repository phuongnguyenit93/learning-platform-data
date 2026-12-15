# Phishing

> **Chapter:** Threat model  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Modeling and preventing phishing in identity authentication, from credential theft and session hijacking to MFA abuse, account recovery, and post-login actions.

## 1. What is phishing in an authentication system?

**Phishing** is an attack that manipulates users into revealing information, performing an action, or granting permissions to an attacker by impersonating a trusted entity. In authentication systems, the target is usually passwords, OTP codes, recovery codes, session cookies, tokens, or getting the user to approve an attacker-initiated login request.

Phishing exploits human trust and behavior. It can appear via email, SMS, phone calls, social media, QR codes, push notifications, fake websites, shared documents, or even within a customer support workflow. A message can be highly convincing by using the organization's exact name, logo, internal terminology, and timing when the user is expecting a transaction.

In an authentication context, distinguish three commonly conflated targets:

1. **Credential theft:** the attacker obtains passwords, OTPs, or recovery secrets.
2. **Session/token theft:** the attacker hijacks authenticated proof to use an existing session.
3. **Authorization/transaction abuse:** the attacker gets the user or app to perform unintended actions, even though initial authentication may be legitimate.

A strong anti-phishing design must protect all three stages. Relying solely on training users to spot suspicious emails or merely turning on MFA is insufficient to address every scenario.

### Learning outcomes

After this lesson, learners can:

- Identify assets, actors, trust boundaries, and attack paths in a phishing scenario.
- Distinguish password phishing, OTP-relay phishing, adversary-in-the-middle, and session hijacking.
- Explain why OTP/push MFA can be tricked in real time and why WebAuthn/passkeys resist phishing better.
- Design technical controls, workflows, and incident response to reduce both phishing likelihood and impact.
- Test login, authenticator enrollment, recovery, and sensitive operation flows against phishing scenarios.

## 2. Assets and trust boundaries to protect

Phishing does not only target passwords. Identify assets that help attackers maintain or expand access:

| Asset | Value to attacker | Impact when compromised |
|---|---|---|
| Password / passphrase | Log in as the victim's identity | Impersonation, access to data and features |
| OTP code / TOTP secret | Bypass the MFA step | Account takeover while code is valid or copying long-term secret |
| Passkey / private key | Generate authentication proof | Impersonation if key or device is controlled; direct private key extraction is usually harder |
| Recovery code / reset link | Bypass or replace lost credentials | Resetting password, enrolling new authentication methods |
| Session cookie / refresh token | Continue using authenticated state | Session takeover without knowing the password |
| OAuth permissions / consent | Grant external app access to data | Persistent access via issued tokens or permissions |
| Transaction details | Alter recipient, amount, or action content | Fraud even after the user logged in legitimately |
| Contacts and internal info | Craft more believable spoofed messages | Phishing spreading to colleagues, customers, and partners |

### Trust boundary diagram

~~~mermaid
flowchart LR
    A["Attacker / spoofed infrastructure"] -->|"Email, SMS, QR, fake site"| U["User"]
    U -->|"Enter credential / approve"| C["Client or browser"]
    C -->|"Request over TLS"| V["Real authentication service"]
    V -->|"Session / token"| R["API / resources"]
    A -->|"Intermediary site / proxy"| C
    A -->|"Stolen token or cookie"| R
    R --> D["Data / transactions"]
~~~

User-side components are not automatically trustworthy just because they display familiar branding. Domain names, email content, and UI can be spoofed. The authentication server must verify proof; the resource server must verify sessions/tokens and permissions. Users need a way to confirm the **right service, right action, and right context**.

### Threat modeling questions

When reviewing a login flow, ask:

- Through which channels can attackers send messages to users?
- Can users be led to spoofed domains, fake deep links, or malicious QR codes?
- Which credentials could users be tricked into entering on an untrusted page?
- Is proof bound to a specific origin, challenge, session, or transaction?
- Are there ways to grab cookies, tokens, or recovery codes after login?
- Can attackers add authenticators, change recovery emails, or grant OAuth consent using a hijacked session?
- Once detected, how quickly can the system revoke credentials, sessions, and granted permissions?

## 3. Common phishing attack chain

A phishing attack can span multiple steps:

1. **Preparation:** the attacker gathers branding, lookalike domains, staff details, schedules, or events users are expecting.
2. **Delivery:** sends emails, SMS, messages, QR codes, or calls with urgent framing.
3. **Lure:** asks the user to log in, view a document, verify payment, or approve a notification.
4. **Proof harvesting:** captures passwords, OTPs, recovery codes, OAuth tokens, or cookies.
5. **Exploitation:** logs in, relays MFA prompts, hijacks sessions, or provisions attacker credentials.
6. **Persistence and expansion:** changes recovery info, creates new sessions, adds passkeys, mints app tokens, searches data, or impersonates the victim to attack others.
7. **Covering tracks:** deletes alert emails, alters contact info, or uses the legitimate account to blend malicious activity into normal traffic.

~~~mermaid
flowchart TD
    P["Prepare impersonation"] --> L["Send phishing message"]
    L --> U{"User interacts?"}
    U -->|"No"| X["Report / block / end"]
    U -->|"Yes"| C["Enter credential or approve"]
    C --> T{"What proof was captured?"}
    T -->|"Password / OTP"| A["Log in or relay MFA"]
    T -->|"Cookie / token"| S["Hijack current session"]
    T -->|"OAuth consent"| O["Use granted app permissions"]
    A --> M["Persist: add authenticator / change recovery"]
    S --> M
    O --> M
    M --> R["Access data / unauthorized actions"]
~~~

**Key point:** phishing does not necessarily end at the first login. If attackers can change recovery methods or add their own authenticator, they can maintain control even after the victim changes their password.

## 4. Phishing types targeting authentication

| Attack type | How it works | Threatened proof |
|---|---|---|
| **Fake login page** | Uses lookalike domain/UI to harvest passwords | Password |
| **OTP phishing** | Prompts for SMS/TOTP codes on a fake form | One-time code |
| **Adversary-in-the-middle (AiTM)** | Proxies between victim and real service, relaying requests and responses | Password, OTP, session cookie |
| **Push fatigue / MFA bombing** | Sends repeated push prompts until the user hits Approve | MFA approval |
| **QR phishing (quishing)** | Uses QR codes leading to fake sites or cross-device login flows | Credentials or sessions |
| **OAuth consent phishing** | Tricks users into granting permissions to a malicious app | Authorization grant / access token |
| **Help-desk/social engineering** | Impersonates staff, managers, or owners to request MFA resets | Recovery workflow and support privileges |
| **Session hijacking** | Captures cookies or tokens post-login | Authenticated session |
| **Business email compromise (BEC)** | Impersonates partners/managers to change payment details or request actions | Transaction intent and business privileges |

### Fake login page phishing

Users receive an email "Your account will be locked in 15 minutes" and click the link. The fake page can clone logos, colors, layouts, and forms. If the user enters a password, the attacker can try that credential on the real service or across many others.

Reused passwords widen the blast radius. If the same username/password pair is used elsewhere, one leak can unlock other accounts (**credential stuffing**). Password managers reduce password reuse and typically only autofill on matching domains, though they do not replace domain verification or phishing-resistant authentication.

### AiTM: intermediary proxy relaying login

In an AiTM attack, the attacker stands up a reverse proxy. The victim visits an attacker-controlled site; the proxy forwards requests to the real login page and relays responses back to the victim. The user sees the real service's content and completes MFA, while the proxy observes application-layer traffic it terminates.

If the authentication flow relies on relayable passwords and OTPs, the attacker can capture the **post-authentication session cookie**. That cookie can grant access without knowing the password or OTP. TLS is still used on each leg, yet cannot protect users who actively connect to a spoofed proxy.

### MFA bombing and push fatigue

An attacker who already has the password or is attempting login sends repeated push prompts to the victim's phone. Tired, confused, or wanting the alerts to stop, the user taps Approve. If the push only asks "Are you trying to sign in?" without clear context, users struggle to tell which request they initiated.

Reduce risk by rate-limiting pushes, requiring number matching or context confirmation, detecting anomalous prompt bursts, and providing deny/report options. Number matching cuts accidental approvals but still requires anti-social-engineering workflows.

### OAuth consent phishing

Not all phishing asks for a password. A fake app may request permission to read email, files, or contacts. The user logs in via the real IdP and grants consent; the attacker receives tokens or access granted to the app. Hence, consent screens must clearly show **app name, publisher, permissions, and impact**; organizations can restrict unapproved apps and review anomalous grants.

## 5. Why can OTP/MFA be phished?

MFA raises difficulty because attackers need additional proof beyond a password. Yet "having MFA" does not mean "phishing-resistant."

### OTP is not bound to origin

SMS or TOTP codes are typically short, time-limited values. The verifier checks whether the code matches a shared secret and time window. The code does not prove the user is on the legitimate domain. An attacker can:

1. Capture the password via a fake page.
2. Start logging into the real service.
3. Relay the OTP prompt to the victim.
4. Victim enters the code on the fake page.
5. Proxy forwards the code to the real service before expiration.
6. Attacker receives the authenticated session or subsequent tokens.

A single-use code can still be **relayed once** while valid. "One-time" prevents reuse after consumption; it does not prevent real-time relay.

### Method comparison

| Method | Phishing resistance | Notes |
|---|---|---|
| Password | Low | Can be entered on fake sites and reused |
| SMS OTP | Low to limited | Can be relayed; also carries SIM swap and telecom channel risks |
| TOTP | Low to limited | Codes can be proxied within validity window |
| Basic push approval | Limited | Easily abused if users tap accidentally |
| Push with number matching/context | Better than basic push | Reduces accidental approvals, still manipulable |
| FIDO2/WebAuthn/passkey | High against origin-spoofing phishing | Proof bound to RP ID/origin; private key never sent to fake sites |
| Client certificate/mTLS | Depends on provisioning and binding | Suited for machines/services; does not replace user-action protection |

WebAuthn's "high" rating is conditional: the RP must properly verify challenge, origin, RP ID, signature, and credential; the client/browser must conform to standards; enrollment and recovery flows must be secure. If an organization still permits a weak password/OTP fallback, attackers can choose that weaker path.

## 6. How do WebAuthn/passkeys reduce phishing?

WebAuthn uses a public/private key pair. At registration, the authenticator creates a credential for the RP; the server stores the credential ID and public key. At login, the server sends a challenge; the authenticator signs authentication data after meeting user interaction requirements.

An assertion binds to:

- **Challenge:** server-generated random value bound to the current session and request.
- **Origin:** origin of the webpage invoking the WebAuthn API.
- **RP ID:** relying party identifier for which the credential was created.
- **Credential:** private key corresponding to the registered public key.
- **User presence / user verification:** interaction and local user verification signals at the authenticator per policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Browser at real domain
    participant A as Authenticator / passkey
    participant R as RP / server
    U->>C: Choose passkey login
    C->>R: Request challenge
    R-->>C: Challenge + RP ID + options
    C->>A: Request assertion for current origin
    A->>U: Request UP/UV confirmation
    U-->>A: Touch / PIN / local biometrics
    A-->>C: Signature and authenticator data
    C->>R: Assertion
    R->>R: Verify challenge, origin, RP ID, credential, signature, flags
    R-->>C: Issue session if policy passes
~~~

A phishing site on another domain cannot ask the authenticator to produce a valid assertion for the real site's RP ID under standard WebAuthn flows. The private key is never sent to the site; the proof is a signature bound to the RP context.

### Server checks that must never be skipped

1. Challenge is server-generated, sufficiently random, unexpired, bound to the right request, and consumed once.
2. Origin in client data matches the allowed origin list.
3. RP ID hash matches the service's configured RP ID.
4. Credential ID belongs to the account and is in a valid state.
5. Signature verifies using the registered public key.
6. UP/UV satisfies policy requirements.
7. Account state, credential state, and session risk allow proceeding.

If a server only checks the signature while skipping origin or challenge, the design loses its anti-phishing and anti-replay bindings. Use maintained, properly configured WebAuthn libraries; never hand-roll custom verification parsers/algorithms.

### Limitations of passkeys

Passkeys defend well against tricking users into entering proof on **a spoofed origin**, but do not automatically solve:

- XSS on the real origin, malware, or a compromised user device.
- Post-login cookie/session/access token theft.
- Users tricked into approving transactions or granting OAuth consent.
- Attackers enrolling their own passkey after hijacking a session or support flow.
- Account recovery workflows weaker than the primary login mechanism.
- Broken authorization at APIs.

Thus, passkey deployment must accompany protections for clients, sessions, transactions, enrollment/recovery workflows, and resource permissions.

## 7. Layered preventive controls

No single measure stops all phishing. Build multiple layers so failure of one layer does not immediately cause account takeover.

### Layer 1 — Service identity and communication channels

- Use HTTPS on every login, callback, API, and recovery page.
- Publish official domains and encourage familiar access paths via bookmarks or official apps.
- Use HSTS and proper TLS configs; restrict unmanaged subdomains and subdomain takeover risks.
- Protect organizational email domains with proper SPF, DKIM, and DMARC to reduce sender spoofing; these do not prove a link inside an email is safe.
- Restrict arbitrary redirect URLs and validate callback URIs in SSO/OAuth flows.

### Layer 2 — Authentication methods

- Prefer passkeys/WebAuthn or FIDO security keys for high-risk accounts and actions.
- If using MFA push, rate-limit requests, add number matching, and provide clear context.
- Avoid SMS as the sole factor for high-impact accounts when stronger options exist.
- Check for breached passwords and prevent credential stuffing; support password managers to reduce reuse.
- Disallow silent downgrades from passkeys to weak passwords/OTPs without policy and additional proof.

### Layer 3 — Sessions and tokens

- Web session cookies should have appropriate Secure, HttpOnly, and SameSite; defend against XSS, CSRF, and session fixation.
- Keep tokens out of URLs, logs, analytics, or error messages; protect token stores in native apps.
- Limit token lifetimes and scopes; use refresh token rotation/reuse detection where supported.
- Maintain capability to revoke sessions and tokens upon phishing detection or credential changes.
- Consider re-authentication before sensitive operations, even within a valid session.

### Layer 4 — Account and recovery

- Protect adding passkeys, changing MFA, changing recovery emails, and linking IdPs with proper re-authentication.
- Recovery codes need high entropy, single-use, expiration, and proper storage; never email current passwords.
- Support staff must never ask users to read passwords, OTPs, or recovery codes.
- Authentication method changes require notifications via proper channels and audit trails.
- Never auto-merge accounts solely on matching email; verify exact issuer/subject and control.

### Layer 5 — Users and organization

- Train with realistic scenarios: fake links, QR phishing, push fatigue, vishing calls, and OAuth consent.
- Provide an easy-to-find phishing reporting button/team and clear response workflow.
- Avoid a high-pressure culture that pushes staff to skip verification on urgent requests.
- Use out-of-band confirmation for high-risk payment changes or transfer requests using pre-verified contacts.
- Run phishing simulations aimed at education, respecting users and focusing on strengthening system controls.

## 8. Post-login action controls

Phishing can succeed without the user realizing it. Systems must therefore limit impact even if an attacker already holds a session.

### Server-side authorization checks

Every resource request must verify:

- Is the session/token valid, unexpired, and matching issuer/audience?
- Who is the session identity, and is the account still active?
- Does the subject have permission to perform **this action on this specific resource**?
- Is the context anomalous or exceeding allowed risk levels?

Do not treat "logged in" as admin privilege. A validly signed token also does not mean every role claim remains valid if permissions have changed.

### Transaction binding

For operations like fund transfers, changing recipients, granting privileges, or bulk data exports:

1. Clearly display action details and target resource.
2. Require step-up authentication if risk level demands it.
3. Bind confirmation to exact transaction details when protocol/architecture supports it.
4. Detect content modifications after the confirmation step.
5. Record actor, timestamp, resource, outcome, and risk signals.
6. Provide an immediate way to cancel or report when users notice anomalous actions.

A valid OTP entered before the page shows the recipient bank account does not prove the user approved that exact account number.

## 9. Detecting signs of phishing and abuse

Do not rely on a single signal like an unfamiliar IP to conclude account takeover with certainty. Combine multiple signals, compare against prior history, and tune responses to risk.

| Signal | What to evaluate | Potentially appropriate response |
|---|---|---|
| Multiple failed logins across many accounts | Password spraying or bots | Rate limit, challenge, monitor sources and accounts |
| Successful login right after an OTP failure burst | Relay/phishing or user trouble | Step-up, alert, review sessions |
| Repeated push MFA without user interaction | MFA bombing | Temporarily block pushes, require another method, guide reporting |
| Adding new authenticator then changing recovery email | Persistence takeover indicator | Re-authenticate, delay risky changes per policy, alert |
| Refresh token appearing in an unusual environment | Stolen token or device sync | Revoke related tokens/sessions, require re-login |
| New OAuth grant requesting broad permissions | Consent phishing or new app | Review publisher, permissions, revoke suspect grants |
| Changing payment recipient right after login | Transaction fraud | Out-of-band verification and pause per policy |
| Creating email forwarding rules or deleting alerts | Maintaining mailbox control | Investigate mailbox, remove unauthorized rules, revoke sessions |

Logs must aid investigation without storing secrets. Never log intact passwords, OTPs, recovery codes, private keys, cookies, or bearer tokens. Use event identifiers, non-privileged session IDs, and minimized metadata.

## 10. Responding when a user entered credentials on a fake site

Response must be fast, ordered, and commensurate with evidence. If password exposure is suspected, do not merely tell the user to "change your password" and close the case.

### Reference response workflow

1. **Intake and scoping:** ask how the message arrived, timing, page/app opened, types of info entered, and actions approved. Never ask the user to resend passwords or OTPs.
2. **Stop ongoing access:** given credible evidence, lock or restrict the account per workflow; revoke sessions, refresh tokens, and suspicious grants.
3. **Change or revoke credentials:** reset passwords from the official page/app; revoke compromised TOTP secrets, passkeys, or certificates as appropriate.
4. **Check recovery methods:** review modified emails, phone numbers, recovery codes, new authenticators, and IdP links.
5. **Investigate actions:** examine login history, APIs, permission changes, mailbox rules, consent, and transactions after suspected exposure.
6. **Controlled recovery:** re-verify account owner via trusted channel; enroll fresh credentials and restore appropriate permissions.
7. **Notify and monitor:** provide support contact channels, warn about lingering risky activity, and watch for re-intrusion signs.

If the user only entered a password on a fake page without entering an OTP, the attacker can still try that password or use it on other services. If the user entered an OTP into a proxy, assume a session may have been captured. If the user approved OAuth consent, changing the password may not revoke app permissions; review and revoke the grant.

### Response decision tree

~~~mermaid
flowchart TD
    I["Phishing report"] --> Q{"Info entered or approved?"}
    Q -->|"No"| B["Block URL / report / inspect device"]
    Q -->|"Yes"| T{"What type was entered?"}
    T -->|"Password"| P["Change password via official channel"]
    T -->|"OTP / push"| M["Assume possible relay; review sessions"]
    T -->|"Cookie / token"| S["Revoke related sessions and tokens"]
    T -->|"OAuth consent"| O["Revoke app grant and tokens"]
    P --> R["Review authenticators, recovery, permissions, and logs"]
    M --> R
    S --> R
    O --> R
    R --> F["Verify subject and perform controlled recovery"]
~~~

## 11. Threat model example: HR portal

**Context:** Employees use corporate email to access the HR portal. Login supports password + TOTP; some accounts already have passkeys. After login, employees can view payslips, update personal details, and submit payroll bank account change requests.

### Assets, threats, and controls

| Component | Description |
|---|---|
| Assets to protect | Payslips, identity info, recovery email, login sessions, payroll bank account changes |
| Adversaries | External phishers, compromised account holders, malicious OAuth apps |
| Entry points | Email, SMS, QR, login page, MFA page, reset flow, OAuth consent |
| Potential weaknesses | Reused passwords, relayable TOTP, push fatigue, long-lived sessions, weak resets |
| Impact | Data leak, staff impersonation, payroll fraud, internal phishing expansion |

### Attack scenario

1. Attacker sends a fake email announcing "Payroll policy update," with a link to a lookalike HR portal domain.
2. Employee enters password and TOTP code.
3. AiTM proxy relays both to the real portal and captures the session cookie.
4. Attacker uses the cookie to access payslips and alter recovery details.
5. Attacker requests a payroll bank account change or uses the compromised mailbox to send follow-on phishing emails.

### Mitigation design

- Migrate accounts with sensitive access to passkeys/WebAuthn; review and restrict OTP/password fallbacks.
- Limit session lifetimes, detect anomalous refresh tokens, and support rapid revocation.
- Add step-up and out-of-band verification for payroll bank account changes using pre-verified contact numbers.
- Require re-authentication and alert when adding authenticators or changing recovery emails/phones.
- Enforce API authorization by employee, manager, and department; never allow viewing payslips solely for holding a valid session.
- Monitor permission changes, mailbox forwarding, OAuth grants, and payroll transactions.
- Train users to recognize spoofed domains, unfamiliar QR codes, and uninitiated auth prompts; provide an easy reporting channel.

**Success criteria:** when a user enters passwords/OTPs on a fake page, the design reduces the attacker's ability to establish a valid session; even if a session is hijacked, they cannot alter recovery info or payroll bank accounts without passing additional controls.

## 12. Anti-phishing test plan

Tests should run in authorized environments using test accounts and data. The purpose is verifying controls, not harvesting real user secrets.

| Test | Safe simulation method | Expected result |
|---|---|---|
| Fake domain | Use test page on controlled domain without collecting real secrets | Users notice; passkey does not create assertion for real RP ID |
| OTP relay | Use dummy code in test environment | Challenges and attempt limits apply; no session issued on wrong/expired proof |
| Challenge replay | Resend consumed assertion/challenge in lab | Server rejects |
| Wrong origin | Alter origin in test data | WebAuthn verifier rejects |
| Wrong RP ID | Try assertion bound to another RP ID | Server rejects |
| Push fatigue | Generate push sequence in test environment | Rate limits, number matching, or request blocking activates |
| Unauthorized authenticator enrollment | Use low-assurance session to try adding a key | Re-auth/step-up and appropriate permissions required |
| Account reset | Use expired or reused reset token | Rejected, credential unchanged |
| Session hijacking | Use revoked test token | API rejects |
| OAuth consent | Grant test permission with broad scope | App/consent policy blocks or requires approval |
| Transaction tampering | Change recipient after confirmation in lab | Transaction rejected or requires re-confirming new details |

### Tracking metrics

Do not measure only "phishing click rate." More useful metrics include:

- Percentage of logins using phishing-resistant methods in target account groups.
- Rate of uninitiated MFA prompts and denial/report rates.
- Time from report to revoking suspicious sessions/tokens.
- Percentage of accounts with multiple secure recovery methods.
- Number of anomalous authenticator, recovery email, or OAuth grant changes.
- Number of sensitive transactions blocked or re-verified due to risk signals.
- Rate of completing response workflows without collecting user secrets.

Metrics must be interpreted in context: rising report counts may reflect better detection rather than rising phishing volume.

## 13. Design checklist

- [ ] Identify assets: passwords, OTPs, passkeys, tokens, cookies, recovery codes, OAuth grants, and transactions.
- [ ] List phishing channels and entities that could be impersonated.
- [ ] Identify where credentials are accepted, verified, and where sessions are issued.
- [ ] Prefer WebAuthn/passkeys for high-risk accounts; verify challenge, origin, RP ID, signature, and flags.
- [ ] If using TOTP/push, limit attempts and prevent abuse; stay aware of relay/push fatigue risks.
- [ ] Protect enrolling, adding, replacing, and revoking authenticators with appropriate re-authentication.
- [ ] Protect cookies, refresh tokens, access tokens, OAuth grants, and post-login sessions.
- [ ] Step-up authentication and detail binding for sensitive actions.
- [ ] Enforce resource/action-level authorization at APIs.
- [ ] Ensure recovery paths match assurance levels; create no weak bypasses.
- [ ] Maintain anomaly monitoring and rapid session/token revocation capabilities.
- [ ] Maintain reporting and incident response workflows; never ask users to send passwords/OTPs.
- [ ] Test phishing, AiTM, replay, OAuth consent, session theft, and social engineering in authorized environments.
- [ ] Logs aid investigation without containing usable secrets or tokens.

## Takeaway

Phishing exploits trust to steal credentials, relay MFA, hijack sessions, or trick users into granting permissions/executing transactions. Passwords and OTPs can be entered on fake sites; push can be abused; passkeys/WebAuthn sharply reduce origin-spoofing phishing via cryptographic proof bound to the RP, yet do not replace client, session, recovery, and authorization defenses.

A phishing-resistant authentication design must answer four questions: **Which exact service is the user authenticating to? Is the proof bound to the right origin/challenge? Which session or privileges are granted afterward? And if an attacker obtains partial proof, how effectively can the system detect, revoke, and recover safely?**
