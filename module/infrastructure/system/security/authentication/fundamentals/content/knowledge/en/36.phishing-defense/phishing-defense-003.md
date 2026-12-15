# Credential harvesting

> **Chapter:** Phishing defense  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners know how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Understand how attackers trick users into revealing passwords, OTPs, recovery codes, tokens, or approval information; identify trust boundaries and design defenses across email, browser, IdP, application, session, and response processes.

## Learning Objectives

After this lesson, learners can:

1. Explain credential harvesting and distinguish it from credential stuffing, brute force, malware credential theft, and session hijacking.
2. Describe common phishing channels and patterns at a recognition level, from email, SMS, QR, and phone calls to fake login pages and OAuth consent phishing.
3. Identify types of data that can be harvested: passwords, OTPs, recovery codes, private-key material, session cookies, access tokens, and authorization grants.
4. Analyze trust boundaries between users, browsers, websites, IdPs, RPs, devices, and resource servers.
5. Explain why HTTPS, logos, lookalike domain names, or OTP-based MFA are insufficient to guarantee phishing protection.
6. Design phishing-resistant login using passkeys/WebAuthn, domain hygiene, password managers, email/web controls, and safe UX.
7. Detect signs of credential harvesting through telemetry, user reports, and post-login events.
8. Respond when credentials or sessions are exposed by revoking, resetting, inspecting recovery, notifying, and conducting scoped investigations.
9. Build safe, authorized phishing tests and simulations without collecting real secrets.

## 1. What is Credential Harvesting?

**Credential harvesting** is the act of tricking or pressuring users into providing data that can be used to authenticate or continue an access session. Attackers typically impersonate a trusted organization, service, or person to lead victims to a fake page, application, or workflow.

Targeted data is not limited to passwords. It may include:

- Usernames, emails, or employee IDs used to identify accounts.
- Passwords or PINs.
- OTPs via SMS, email, TOTP, or push approvals.
- Recovery codes, backup codes, and recovery answers.
- Session cookies or bearer tokens.
- OAuth authorization grants or permissions granted to an application.
- Authenticator enrollment details, enrollment QR codes, or recovery support data.
- Secret material used to sign or authenticate clients, if users/administrators are tricked into disclosing or misconfiguring it.

Credential harvesting is often the first step of account takeover. Attackers may use the harvested data immediately, resell it, test it on other services, or combine it with malware and social engineering.

### Example

A student receives a spoofed email claiming their learning account will be locked unless verified. The link in the email opens a page with the logo and colors of Learning Platform. The student enters their email, password, and OTP code. The fake page forwards that information to the attacker; the attacker can attempt to sign into the real service within a short timeframe.

In this example, Learning Platform's database did not need to be breached. The user voluntarily submitted the information to an endpoint not belonging to the organization.

### How Does Credential Harvesting Differ from Credential Stuffing?

| Concept | Description | Key difference |
| --- | --- | --- |
| **Credential harvesting** | Tricking users into disclosing credentials or tokens. | Focuses on collecting authentication data directly from victims. |
| **Credential stuffing** | Testing username/password pairs leaked from other services. | Uses pre-existing data for mass login attempts. |
| **Brute force** | Guessing multiple passwords for an account. | Generates credentials by trying many values. |
| **Session hijacking** | Stealing or using an already-issued session/token. | Can occur after credentials or cookies are obtained. |
| **Malware credential theft** | Malicious software extracts data on the device. | Harvests from browsers, memory, clipboard, or infected systems. |

These techniques can chain together. Credential harvesting may capture passwords and OTPs; session hijacking may use captured cookies; credential stuffing may reuse passwords across other services.

## 2. Lifecycle of a Credential Harvesting Attack

~~~mermaid
flowchart TD
    A["Select target organization or user group"] --> B["Craft impersonated message or lure"]
    B --> C["Direct victim to untrusted channel/page"]
    C --> D["Victim is prompted to enter data or approve"]
    D --> E{"Was data or permission disclosed?"}
    E -->|"No"| F["Report or ignore"]
    E -->|"Yes"| G["Attacker holds credential, token, or grant"]
    G --> H["Attempt access to real service"]
    H --> I["Maintain session or alter recovery"]
    I --> J["Access data, abuse permissions, or pivot"]
~~~

These stages help security teams choose control points:

1. **Target preparation:** select an organization, role, or user group with access to valuable data.
2. **Lure creation:** impersonate IT, schools, banks, vendors, colleagues, or urgent workflows.
3. **Distribution:** use email, SMS, messaging apps, phone calls, QR codes, ads, or shared documents.
4. **Collection:** trick the victim into entering credentials, reading out OTPs, providing recovery codes, or granting app permissions.
5. **Utilization:** sign in, change recovery details, add authenticators, acquire tokens, or establish sessions.
6. **Persistence and exploitation:** maintain access, exfiltrate data, deceive others, or use the account as a pivot point.

Defenses must cover both before users enter data and after a credential may have been exposed. Simply blocking one phishing domain is insufficient if a session was already stolen or an OAuth grant remains valid.

## 3. Common Channels Used for Credential Harvesting

### 3.1 Email Phishing

Spoofed emails may impersonate:

- IT departments requesting account verification.
- Delivery services, banks, or vendors.
- Instructors, managers, or colleagues.
- Login alert or document-sharing systems.
- Invoicing, payroll, or approval workflows.

Notable indicators include unusual urgency, threats of account lockout, requests for secrecy, links not matching official domains, unexpected attachments, or sudden changes to payment procedures.

However, emails with flawless grammar, familiar display names, or valid signatures can still be spoofed or originate from compromised accounts. Never judge solely by spelling mistakes.

### 3.2 SMS and Messaging Apps

Smishing is phishing via SMS; chat channels can also distribute malicious links or QR codes. Messages typically create urgency: failed delivery, locked account, unpaid fee, or login code requiring confirmation.

Users should open the official app or type the known service address rather than following links in unexpected messages.

### 3.3 QR Phishing (Quishing)

QR codes obscure the destination URL from users before scanning. Codes may appear in emails, posters, documents, desks, or shared screens.

Measures:

- Display and inspect the domain before opening.
- Do not sign into a newly opened page if the service and reason are unclear.
- For payments or account verification, open the official app and locate the corresponding task.
- Organizations should maintain QR verification procedures for internal documents.

### 3.4 Voice Phishing and Support Impersonation

Vishing is phishing via phone calls or voice. Fraudsters may impersonate helpdesk, administrators, banks, or managers to demand OTPs, remote support software installation, push approvals, or recovery codes.

Legitimate support staff never need to know a user's password, OTP, or private key. Helpdesk procedures must prohibit asking users for secrets and maintain independent verification channels.

### 3.5 Fake Login Pages and Fake Documents

A fake page can copy the layout, logo, and text of the real service. Shared documents or file-viewer pages may also prompt for re-login via a form not belonging to the provider.

Matching logos, layouts, display names, and text do not prove a domain is real. Users must check the origin/domain in the browser and start logins from official bookmarks or apps.

## 4. Types of Targeted Data

Credential harvesting can capture many types of data, each carrying different consequences.

| Data | What the attacker can do | Core defenses |
| --- | --- | --- |
| Username/email | Enumerate accounts, correlate with other data, prepare stuffing. | Reduce account enumeration, protect directories and personal data. |
| Password | Sign in or test across other services. | Password hashing, password screening, MFA/passkeys, reset upon exposure. |
| OTP | Complete an ongoing sign-in. | Phishing-resistant authentication, transaction binding, never read OTPs to others. |
| Recovery/backup code | Bypass or replace authentication methods. | One-time use, secure storage, rotation, and strong recovery flows. |
| Session cookie | Continue an authenticated session without a password. | Secure/HttpOnly/SameSite, appropriate session binding, rapid revocation. |
| Access/refresh token | Call APIs or request new access tokens. | Restricted audience/scope, rotation, revocation, and sender constraints where appropriate. |
| OAuth consent/grant | Allow an app to access data via APIs. | Consent policies, publisher verification, scope review, and grant revocation. |
| Authenticator enrollment data | Add an attacker-controlled factor. | Step-up auth, proof of possession, and change notifications. |

One exposed secret might not suffice for account takeover if other layers are properly designed. However, do not assume every credential type shares the same lifecycle or can be revoked in the same way.

## 5. Trust Boundaries: Browser, Website, IdP, and Application

Users usually see a single web page, yet the authentication system spans multiple components and trust boundaries.

~~~mermaid
flowchart LR
    U["User"] --> B["Browser / device"]
    B --> R["RP: Learning Platform"]
    B --> P["Untrusted phishing site"]
    R --> I["Trusted IdP"]
    I --> R
    R --> API["Resource server"]
    P -. "Collects user-entered data" .-> A["Attacker"]
    A -. "Attempts credential or token" .-> I
    A -. "Uses exposed session/token" .-> API
~~~

### Boundaries Requiring Protection

- **User → Browser:** users need to identify the page they are opening and understand authentication prompts.
- **Browser → RP:** origins, TLS, cookies, and JavaScript must be protected; never trust self-asserted client data.
- **RP → IdP:** issuer, redirect URI, `state`, `nonce`, PKCE, and token validation must be correct.
- **RP → Resource server:** tokens must carry valid issuer, audience, scope, and expiration.
- **IdP → RP:** assertions/logout events must be verified and bound to the right subject/session.
- **Helpdesk → Account recovery:** support staff must follow identity-proofing workflows and never request secrets.

A fake page may look identical to the RP without sharing the same origin. This is why origin binding in WebAuthn matters: the authenticator generates assertions for the registered RP ID, and will not sign a challenge for a fake domain merely because the UI looks the same.

## 6. Why Do HTTPS and the Padlock Icon Not Prove a Page Is Real?

HTTPS protects the transport channel to the visited domain and lets the browser verify the TLS certificate for that domain. It does not prove that the domain belongs to the organization the user expects.

Attackers can register lookalike domains, obtain valid TLS certificates, and operate fake sites over HTTPS. Therefore:

- The padlock indicates a TLS-protected connection, not confirmation of the website's intent or business owner.
- Logos and colors can be copied.
- Email display names can be spoofed.
- A subdomain containing a brand name can still belong to another domain.
- Shortened links and QR codes make destination URLs harder to recognize.

Users should verify the exact hostname/domain and start from bookmarks, official apps, or known homepages. Organizations must publish official login domains, protect similar domains, and monitor lookalike domains.

## 7. Adversary-in-the-Middle and Session Theft

Some attacks go beyond stealing passwords and seek to hijack the authentication outcome or session after the user passes MFA.

**Adversary-in-the-middle (AiTM)** is a scenario where an attacker sits between the browser and the legitimate service, relaying interactions so the victim sees a near-identical flow. In some variants, the attacker captures passwords, OTPs, and session cookies after authentication.

Key takeaways:

- OTP-based MFA can be relayed in real time.
- Push approvals can be approved by mistake.
- Session cookies can permit continuing a session unless the server has appropriate detection/revocation measures.
- TLS between the browser and each endpoint does not automatically eliminate risk when the user is tricked into interacting with an attacker-controlled proxy.
- Passkeys/WebAuthn provide origin/RP ID binding, resisting common phishing/AiTM classes better than passwords and OTPs when implemented properly.

### Defenses

- Prioritize WebAuthn passkeys/security keys for sensitive sign-ins.
- Harden session cookies and reduce lifetimes appropriately.
- Detect anomalous sessions and maintain server-side revocation capabilities.
- Bind sensitive operations to transactions and fresh authentication when needed.
- Do not allow recovery or password fallbacks to weaken policy.
- Send notifications for unusual sign-ins or authenticator changes.

Do not treat a single IP or browser fingerprint change as definitive proof of AiTM. Combine telemetry, context, and post-login events.

## 8. OAuth Consent Phishing and App Permissions

Credential harvesting does not always ask users to enter a password. Attackers can trick users into granting permissions to an OAuth app impersonating a legitimate tool.

Users may see the real IdP's consent screen, yet the requesting app may be untrustworthy or ask for overly broad scopes. If the user approves, the authorization server may issue valid tokens to that app.

### Risks

- The app reads emails, files, profiles, or calendar data.
- Tokens persist after the user closes the browser.
- Access can endure via refresh tokens or grants.
- Changing the password does not necessarily revoke all granted OAuth consents.

### Controls

- Restrict user consent for unapproved applications.
- Clearly display publisher, application name, tenant, and scopes.
- Enforce admin consent for sensitive permissions.
- Monitor new apps, unusual consents, and sudden scope expansions.
- Maintain procedures to revoke related grants, refresh tokens, and sessions.
- Periodically audit authorized OAuth applications.

Users must check which application is requesting permissions and what data will be accessed. Never approve merely because the consent screen resides on the legitimate IdP domain.

## 9. Indicators of Suspicious Credential Requests

No single indicator is always conclusive, but combining signals helps users pause and verify.

| Indicator | Question to ask |
| --- | --- |
| Login request from an unexpected link | Can I open the official app to check instead of using this link? |
| Threat of account lockout or loss of access | Is there an official channel confirming this deadline? |
| Request to read out an OTP or recovery code | Why would someone else need a code meant only for me? |
| Uninitiated push request | Is someone else trying to sign into my account? |
| Domain resembling a brand | Is the hostname an exact official domain? |
| Request to install support software from an unfamiliar source | Is there a verified IT ticket and process? |
| OAuth consent requesting broad scopes | Does this app actually need to read or modify this data? |
| Request to change recovery channels | Am I on the genuine official settings page? |
| Sender pressuring for secrecy | Can I verify this through an independent channel? |

### Safe Rules for Users

- Never read passwords, OTPs, recovery codes, or private keys to anyone.
- Never approve push requests you did not initiate.
- Never sign in from unexpected links; open official apps or bookmarks.
- Never install remote-control software per instructions from an unverified call.
- Verify urgent requests using pre-known phone numbers or channels.
- Report suspicious messages via the phishing report button or official IT/security channel.

## 10. Email and Domain Defenses

Email is a common phishing delivery channel. Email authentication controls mitigate certain domain spoofing forms, but do not solve all phishing.

### SPF, DKIM, and DMARC

- **SPF:** specifies which servers are permitted to send mail for a domain via DNS policy.
- **DKIM:** attaches a cryptographic signature to emails to verify integrity and the signing domain.
- **DMARC:** enforces policies and reporting based on alignment between the visible `From` domain and SPF/DKIM.

These measures help defend against spoofing the organization's domain, but do not stop:

- Lookalike domains registered by attackers.
- Compromised real email accounts.
- Compromised legitimate vendors.
- Messages sent from another domain while impersonating the brand.
- Users voluntarily granting OAuth permissions to malicious apps.

### Additional Controls

- Deploy DMARC along a staged path of monitoring followed by appropriate enforcement.
- Protect login domains, email domains, and support domains.
- Monitor lookalike domains, certificate transparency, and abuse reports.
- Use email gateways to analyze links/attachments and detect impersonation.
- Display warning banners for external emails or similar domains.
- Maintain a simple phishing reporting channel.
- Maintain procedures to take down fake websites and notify users.

## 11. Browser and Web Application Defenses

### Domains and Redirects

- Use stable, recognizable, and clearly published login domains.
- Avoid unnecessary proliferation of login domains.
- Disallow arbitrary redirect URIs.
- Use allowlists for callbacks and post-login redirects.
- Protect DNS registrars, DNS zones, and domain management accounts with phishing-resistant MFA.
- Monitor DNS changes, certificates, and CDN configurations.

### Web Application Controls

- Use TLS and HSTS appropriately.
- Configure session cookies with Secure, HttpOnly, and SameSite suited to app flows.
- Deploy an appropriate Content Security Policy (CSP) to reduce certain script injection risks.
- Prevent XSS, as scripts executing in the real origin can access browser-accessible data.
- Never embed secrets in URLs or query strings.
- Redact credentials/tokens from logs, analytics, and referrers.
- Validate origin and CSRF protections for state-changing operations.
- Never expose internal mock login pages or test environments publicly without controls.

Headers and cookies mitigate certain web risks; they do not turn a fake-domain site into a trusted site.

## 12. MFA: A Useful Layer, Yet Not Every Method Is Phishing-Resistant

MFA raises the bar when a password is harvested. However, phishing resistance varies widely:

| Method | Benefits | Limitations |
| --- | --- | --- |
| SMS OTP | Widely available, easy to deploy. | Vulnerable to phishing, relay, or SIM swap. |
| Email OTP | Accessible if email is well-protected. | Email account compromise can defeat both layers. |
| TOTP | No cellular network needed, uses dedicated secret. | Codes can be entered on fake pages and relayed instantly. |
| Push approval | Convenient user experience. | MFA fatigue and accidental approvals. |
| Number matching | Reduces blind approvals in some push flows. | Does not independently provide origin binding against AiTM. |
| FIDO2/WebAuthn passkey/security key | Binds assertions to RP ID/origin, strong phishing resistance. | Requires protecting enrollment, recovery, and devices. |

### Secure MFA Design

- Prioritize phishing-resistant methods for administrators and sensitive operations.
- Never ask users to read OTPs to the helpdesk.
- Push prompts must include contextual details and an easy deny/report mechanism.
- Rate-limit challenges and push notifications.
- Protect authenticator registration, replacement, and removal with step-up auth.
- Maintain strong, audited recovery procedures.
- Never allow legacy endpoints to bypass MFA.

## 13. How Do Passkeys and WebAuthn Resist Credential Harvesting?

With passwords, users must enter a secret that can be sent to a fake domain. With passkeys/WebAuthn, the authenticator holds the private key and only produces signatures for challenges bound to matching RP ID/origin.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as Real website
    participant A as Authenticator
    U->>B: Open real domain
    B->>RP: Request sign-in
    RP-->>B: Challenge and RP ID
    B->>A: Request authentication
    A->>A: Check RP ID and user verification per policy
    A-->>B: Signed assertion
    B->>RP: Assertion
    RP->>RP: Verify challenge, origin, RP ID, and signature
    RP-->>U: Sign-in successful
~~~

A phishing site on another domain cannot simply request the authenticator to sign for the real RP. This is the core advantage over passwords and relayable OTPs.

### Deployment Prerequisites

- RP ID is configured accurately.
- Browser enforces origin checks per WebAuthn.
- Server validates challenge, credential ID, signature, user presence, and user verification per policy.
- Challenges are single-use, time-limited, and transaction-bound.
- Registration requires verifying the right account and active control.
- Lost or suspected compromised credentials can be revoked.
- Recovery does not downgrade protection to a weaker path.

Passkeys substantially reduce credential phishing risk, yet do not protect against all malware, session theft, compromised devices, or weak recovery processes.

## 14. Password Managers and Domain Binding

Password managers help reduce entering passwords on fake domains because many tools only autofill when the domain/origin matches saved entries.

Recommendations:

- Use a trustworthy password manager and unique passwords per service.
- Never copy/paste passwords onto unverified sites.
- If the password manager does not recognize the login page as usual, pause and inspect the domain.
- Do not store recovery codes in publicly shared locations.
- Protect the vault with passkeys or strong MFA where supported.
- Never treat autofill as an absolute guarantee; users can still manually copy/paste onto a fake page.

Password managers curb password reuse and surface domain-mismatch signals. They are a supporting layer, not a substitute for phishing-resistant authentication.

## 15. Detecting Credential Harvesting

Security teams must combine user reports, email/web telemetry, and authentication events.

### Email/Web Signals

- Multiple recipients reporting the same message or domain.
- Newly registered domains resembling the organization.
- Unusual redirect chains or shortened URLs.
- Fake login pages flagged via threat intelligence or browser reports.
- Emails with sender/display-name mismatches or anomalous authentication results.
- QR codes pointing to non-allowlisted domains.

### Authentication Signals

- Sign-in from a new device, IP, or ASN right after a phishing email.
- Correct password followed by multiple MFA failures or unexpected push requests.
- Multiple authentications on the same account from anomalous locations/sessions.
- New session created followed by recovery channel modification.
- New passkey or authenticator added after a suspicious login.
- New OAuth app granted broad scopes.
- Unusual token refreshes or API access after user interaction with a fake page.

No single signal proves credential harvesting. Correlate timelines across emails/reports, domains, logins, sessions, consents, and account changes.

### Protecting Telemetry

- Never log passwords, OTPs, recovery codes, private keys, or raw tokens.
- Pseudonymize subject/session identifiers when used for analytics.
- Limit retention of IP, device, and browser telemetry.
- Record event ID, source, timestamp, policy version, and verification outcomes.
- Protect audit logs from unauthorized modification or deletion.

## 16. Responding When a User Has Entered Credentials on a Fake Page

Rapid response narrows the window during which an attacker can exploit harvested data.

### User Procedure

1. Stop interacting with the suspicious page and stop entering codes.
2. Report the message/domain to IT/security via official channels.
3. From a trusted device and official domain, change the password if it was entered.
4. If an OTP was entered or a push was approved, report immediately so security can inspect sessions.
5. If recovery codes were provided, revoke/rotate that code set.
6. If OAuth consent was granted, revoke the grant and notify administrators.
7. If an app or remote-control tool was installed, disconnect per incident response guidance and inspect the device.
8. Monitor login alerts, recovery changes, and authenticator updates.

Never change a password via the phishing link itself or on a device suspected of compromise.

### Operations Team Procedure

1. **Triage:** identify domain, timeframe, recipient group, and types of data potentially exposed.
2. **Contain:** block domains/URLs at gateway, DNS, browser protection, or proxy as feasible; preserve required evidence.
3. **Credential response:** reset passwords, revoke recovery codes, and handle exposed authenticators within scope.
4. **Session response:** revoke related sessions, refresh tokens, and grants; assess still-valid access tokens.
5. **Account review:** inspect recovery email/phone, passkeys, MFA methods, API keys, roles, and new OAuth apps.
6. **Domain takedown:** report to registrars, hosting providers, browser safe-browsing, and appropriate abuse channels.
7. **Notify:** notify affected users via verified channels.
8. **Learn:** update detections, training, policies, and test cases.

Resetting only the password while leaving stolen session cookies or malicious OAuth grants intact allows the attacker to retain access.

## 17. Controlling Recovery and Authenticator Changes

Attackers often seek persistence after obtaining credentials. Post-login actions must be protected as part of the authentication lifecycle:

- Adding or removing passkeys.
- Changing recovery phone numbers/emails.
- Generating new recovery codes.
- Disabling MFA or switching to weaker methods.
- Adding OAuth applications.
- Creating API keys or client credentials.
- Changing passwords and signing out other devices.

### Suggested Policy

- Require fresh authentication using a sufficiently strong method.
- Verify subject, tenant, and transaction.
- Send notifications via pre-registered channels.
- Enforce waiting periods for high-risk changes where appropriate.
- Revoke old sessions/tokens after an incident.
- Disallow recovery from self-elevating assurance or lifting suspensions automatically.
- Maintain an exception support workflow with approval and auditing.

## 18. Safe Phishing Simulations and Training

Organizations may test phishing awareness, but programs must be designed responsibly.

### Principles

- Obtain approval from system owners, security, and relevant stakeholders.
- Define clear learning objectives and participant scope.
- Use controlled environments or simulation domains.
- Never collect real passwords, OTPs, recovery codes, or real tokens.
- If measuring behavior, log only safe events such as page opens, reports, or simulation button clicks.
- Never use results to shame or discipline individuals outside published policies.
- Provide immediate feedback right after the simulation along with support channels.
- Delete simulation data according to defined retention schedules.

### Useful Metrics

- Report rate for simulated messages.
- Time from message receipt to report.
- Rate at which users verify domains.
- Rate of approving uninitiated push prompts in safe exercises.
- Adoption rate of passkeys or phishing-resistant methods.
- Training completion rate following alerts.

Do not use click rate as the sole metric. The goal is improving detection, reporting, and response capability—not running a gotcha contest against users.

## 19. Practical Example: Learning Platform

Learning Platform uses OIDC with a university IdP. A student receives a fake email warning their account will be locked unless verified before end of day.

### Sequence of Events

1. The email contains a link to a domain resembling the official login domain.
2. The student opens the fake page and enters their password.
3. The page prompts for an OTP, leading the student to believe it is normal MFA.
4. The attacker attempts to use the credentials and OTP on the real service.
5. An anomalous login session is created.
6. The attacker attempts to change the recovery email and enroll a new authenticator.

### Defense Layers

- Email gateway and DMARC help detect certain forms of sender spoofing.
- Domain monitoring detects the lookalike domain.
- The official login page prioritizes passkeys/WebAuthn.
- The password manager refuses to autofill credentials on the unfamiliar domain.
- Risk engine identifies the new device/session and unusual recovery change sequence.
- Policy requires phishing-resistant step-up before adding authenticators or changing recovery.
- Security team revokes sessions/tokens, handles password and recovery, and investigates post-login activity.
- The user is notified via an official channel and guided on reporting emails.

### Lesson

A valid password and a valid OTP do not prove the user is interacting with the real website. Origin-bound authentication, session protection, recovery security, and post-login monitoring are essential.

## 20. Testing Credential Harvesting Defenses

| Scenario | Safe testing approach | Expected result |
| --- | --- | --- |
| Lookalike domain | Use a simulated domain in a test environment and inspect alerts. | Users/controls detect the domain outside the allowlist. |
| HTTPS on fake domain | Use a valid test certificate on a simulated domain. | TLS/padlock is not treated as brand proof. |
| Email spoofing | Test unauthorized sender mail in lab. | SPF/DKIM/DMARC and gateway act per policy. |
| Email from simulated compromised account | Use a test account to send a simulated message. | Detection does not rely solely on sender domain. |
| QR link | Scan a simulated QR pointing to a test domain. | Destination URL is displayed and inspected before login. |
| OTP relay simulation | Simulate a test flow containing no real OTPs. | Training recognizes code-reading requests; system prioritizes phishing-resistant auth. |
| Passkey origin mismatch | Send a WebAuthn assertion with wrong origin/RP ID in test. | RP rejects assertion. |
| Challenge replay | Resubmit an already-used challenge/assertion. | Server rejects per one-time/expiry policy. |
| Push fatigue | Trigger uninitiated test push notifications. | Rate limits, alerts, and report/deny controls work. |
| Overly broad OAuth consent | Use a test app requesting scopes exceeding policy. | Consent is blocked or requires admin approval. |
| OAuth grant post-incident | Revoke a simulated issued grant. | Token/grant is no longer accepted per implementation. |
| Session cookie exposure drill | Use a synthetic session in a test environment. | Cookie never appears in logs; server-side revocation works. |
| Recovery code compromise | Mark a test code as exposed. | Code is revoked/rotated and cannot be reused. |
| Post-login changes | Perform anomalous login sequence then add test authenticator. | Step-up/hold and auditing trigger. |
| Phishing report | User submits sample via report channel. | SOC receives safe headers/URLs and correlation ID. |
| Domain takedown drill | Run tabletop with a simulated domain. | Owners, registrar, and abuse contacts are identified. |
| Incident recovery | Simulate password/OTP/token exposure. | Password, session, refresh token, grant, and authenticator are handled within scope. |
| Telemetry review | Audit logs after the exercise. | Zero secrets, raw tokens, or recovery codes present. |

## 21. Implementation Checklist

- [ ] Identify which credentials/tokens can be harvested and the impact of each.
- [ ] Publish official login, support, and recovery domains clearly.
- [ ] Protect domains/DNS registrars and monitor lookalike domains.
- [ ] Configure and monitor SPF, DKIM, and DMARC appropriately.
- [ ] Provide phishing reporting channels in email gateways and browser controls.
- [ ] Train users to verify domains and never read out OTPs/recovery codes.
- [ ] Prioritize passkeys/WebAuthn on login pages where suitable.
- [ ] Ensure WebAuthn verifies challenge, origin, RP ID, signature, and user verification per policy.
- [ ] Protect MFA push with anti-fatigue, rate limits, and contextual details.
- [ ] Encourage password managers; enforce unique passwords per service.
- [ ] Enforce publisher, scope, and admin-approval controls on OAuth consent.
- [ ] Harden session cookies; ensure server can revoke sessions rapidly.
- [ ] Require appropriate authentication, notifications, and auditing for recovery and authenticator changes.
- [ ] Correlate email/report detections with logins, sessions, consents, and post-login changes.
- [ ] Maintain procedures to revoke passwords, OTP/recovery codes, sessions, tokens, and OAuth grants by incident type.
- [ ] Never log passwords, OTPs, private keys, cookies, raw tokens, or recovery secrets.
- [ ] Ensure phishing simulations are authorized and never capture real secrets.
- [ ] Maintain incident playbooks, domain takedown procedures, and user notifications.
- [ ] Measure report rate, false positives, time to detect, and time to contain.

## 22. Self-Check

**Question 1.** What is credential harvesting?

**Answer:** The act of tricking or pressuring users into disclosing authentication data such as passwords, OTPs, recovery codes, tokens, or granting permissions to untrustworthy applications.

**Question 2.** Why does HTTPS not prove a login page belongs to the real organization?

**Answer:** HTTPS protects the connection to the currently visited domain. Attackers can also obtain valid certificates for lookalike domains; users still must verify the exact hostname/domain.

**Question 3.** How does credential harvesting differ from credential stuffing?

**Answer:** Harvesting collects credentials directly from users; stuffing uses previously leaked credential pairs for mass login attempts on other services.

**Question 4.** Why can OTPs be stolen even when MFA is enabled on an account?

**Answer:** Users may enter OTPs on fake pages or be tricked into reading codes to attackers. Certain AiTM flows can relay OTPs in real time.

**Question 5.** How does WebAuthn help prevent phishing?

**Answer:** Assertions are bound to RP ID/origin and challenge. A fake site on another domain cannot ask the authenticator to produce a signature usable on the real RP.

**Question 6.** Does OAuth consent phishing need to steal a password?

**Answer:** Not necessarily. Users can grant permissions to a malicious app via the real IdP consent page; the attacker then uses the issued grant/tokens.

**Question 7.** If a password was entered on a fake page, is changing the password enough?

**Answer:** Not necessarily. Inspect and revoke session cookies, refresh tokens, OAuth grants, recovery codes, and altered authenticators; investigate post-login activity.

**Question 8.** Does DMARC block all phishing emails?

**Answer:** No. It defends against domain spoofing under alignment policies, but does not stop lookalike domains, compromised real sender accounts, or malicious OAuth apps.

**Question 9.** Should the helpdesk ask users to read an OTP to verify their identity?

**Answer:** No. OTPs are secrets reserved for the user and authentication system; the helpdesk must use independent verification workflows without asking for codes.

**Question 10.** What principles does a safe phishing simulation program need?

**Answer:** Clear authorization and scope, controlled environments, never collecting real passwords/OTPs/tokens, protecting measurement data, and focusing on learning, reporting, and process improvement.

## Key Takeaways

**Credential harvesting** is tricking users into disclosing passwords, OTPs, recovery codes, session cookies, tokens, or granting permissions to malicious applications. Common channels include email, SMS, QR codes, phone calls, fake login pages, and OAuth consent. HTTPS, logos, display names, and OTPs do not by themselves prove the user is interacting with the real service.

Defenses must protect domains and emails, prioritize origin-bound passkeys/WebAuthn, govern OAuth consent, protect sessions/recovery, detect post-login events, and offer easy-to-use reporting channels. When exposure occurs, handle each credential type properly: reset passwords, revoke sessions/tokens/grants, rotate recovery codes, inspect authenticators, and notify via trusted channels. **The objective is ensuring a single moment of deception does not become long-term attacker access, while helping users report and recover safely.**
