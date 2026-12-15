# Phishing threat: phishing threats to identity authentication

> **Chapter:** Phishing defense  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson models phishing as an attack targeting people, credentials, authenticators, tokens, and sessions; analyzes common variants alongside defenses at the protocol, application, device, and operational process layers.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain phishing and distinguish between credential phishing, session/token theft, MFA fatigue, OAuth consent phishing, and business email compromise.
2. Model the attack chain from luring users to stealing credentials, hijacking sessions, and maintaining access.
3. Identify the limitations of passwords, OTP, SMS, push approvals, and other MFA mechanisms.
4. Explain why passkeys/WebAuthn provide strong phishing resistance through origin/RP ID binding.
5. Distinguish phishing-resistant authentication from endpoint protection, recovery, and authorization.
6. Design controls for email/domain, browser, session, OAuth consent, recovery, and helpdesk.
7. Detect, report, contain, and recover after phishing or adversary-in-the-middle (AiTM) attacks.
8. Build phishing tests and exercises focused on system behavior, not just user awareness.

## 2. What is Phishing?

**Phishing** is a form of deceiving users or trusted systems into performing an action that benefits an attacker, typically by impersonating an identity, brand, message, or communication context. In authentication systems, the goal is usually to get the victim to:

- Enter a username/password into a fake page.
- Provide an OTP or recovery code.
- Approve a push request they did not initiate.
- Scan a QR code leading to a fake sign-in or account-linking flow.
- Grant OAuth permissions to a malicious application.
- Install software or extensions capable of reading session data.
- Open a file or link that compromises the endpoint.
- Disclose information to a fake helpdesk or support agent.

Phishing is not limited to fake emails. It can occur via SMS, phone calls, chat, social media, QR codes, search ads, shared documents, calendar invites, or fake in-app notifications.

In authentication security, phishing must be viewed as an attack on the entire trust chain: user, browser, IdP, RP, authenticator, session, token, recovery, and helpdesk.

## 3. Assets and Attacker Objectives

Attackers may target many types of assets:

| Asset | Value to attacker | Impact if compromised |
|---|---|---|
| Username/password | Sign in or attempt credential reuse on other services | Account takeover |
| OTP/TOTP code | Bypass certain MFA flows | Unauthorized sign-in within the code window |
| Push approval | Complete challenge if user approves | MFA bypass or authenticating on behalf of the user |
| Session cookie | Maintain a signed-in session | Session hijacking |
| Access/refresh token | Call APIs or request new tokens | Unauthorized data access and actions |
| OAuth consent/grant | Grant permissions to a malicious client | Access to mailbox, files, profile, or APIs |
| Recovery code/link | Reset credentials or authenticators | Long-term account takeover |
| Passkey enrollment flow | Add an attacker's authenticator | Persistence after password change |
| Helpdesk/admin workflow | Reset MFA, change email, or re-grant access | Privileged account takeover |
| Endpoint/browser | Read tokens, cookies, or user data | Bypass multiple server-side protections |

The target may be a personal account, an administrative account, a workload identity, or someone authorized to approve payments. A low-privilege account can still serve as a stepping stone to compromise higher-privilege accounts.

## 4. The Phishing Attack Chain

An attack typically consists of multiple steps. Blocking one step can stop the attacker from progressing, but understanding the full chain is necessary so response does not stop at only handling the initial email.

~~~mermaid
flowchart TD
    A["Reconnaissance and target selection"] --> B["Lure: email, SMS, QR, voice or chat"]
    B --> C["Victim opens link or attachment"]
    C --> D["Credential capture / OAuth consent / malware"]
    D --> E["MFA relay, push approval or session theft"]
    E --> F["Attacker obtains account or session access"]
    F --> G["Persistence: add authenticator, OAuth app or recovery channel"]
    G --> H["Abuse: mailbox, files, admin actions or data exfiltration"]
    H --> I["Detection, containment and recovery"]
~~~

Example: An receives a fake email claiming a document requires a signature. The fake page asks for a password and OTP. The attacker uses that information in a real sign-in flow and obtains a session or token. After gaining access to the account, the attacker can add a recovery method, grant OAuth consent, or create new sessions.

Therefore, changing the password alone may not be enough. It is necessary to determine which sessions/tokens the attacker obtained, which authenticators or consents were added, and whether downstream resources were accessed.

## 5. Credential Harvesting

Credential harvesting is tricking users into providing credentials to an impersonating party. Common indicators include:

- Domains that closely resemble the real domain or use lookalike characters.
- Fake login pages copying the provider's logo, colors, and content.
- Links redirecting across multiple domains.
- Urgent notices, threats of account lockout, or unusual verification requests.
- Fake attachments disguised as invoices, documents, or internal announcements.
- Fake pages requesting both password and OTP to relay immediately to the real service.

HTTPS and the padlock icon only prove that the connection is encrypted to the currently open domain; they do not prove that the domain belongs to the right organization. Attackers can also obtain valid TLS certificates for fake domains.

### Defenses

- Use passkeys/WebAuthn for interactive sign-in where possible.
- Use password managers with domain matching to reduce the risk of filling passwords on fake domains.
- Do not require users to send passwords/OTPs via email, chat, or phone calls.
- Use consistent login domains and clearly communicate official channels.
- Protect email with SPF, DKIM, DMARC, and monitor lookalike domains.
- Use URL allowlists and exact redirect URIs in authentication flows.
- Train users to report suspicious messages without asking them to investigate malicious links themselves.

Password managers can help detect domain mismatches, but they do not protect against compromised endpoints, OAuth consent phishing, or users manually copying and pasting secrets into unsafe locations.

## 6. Adversary-in-the-Middle (AiTM) and Session Theft

In AiTM phishing, the attacker places an intermediary proxy between the victim's browser and the real service. The victim may see a login page nearly identical to the real flow while the attacker forwards requests and responses to and from the real service.

If the authentication flow uses passwords and OTPs that can be relayed, the attacker can capture the authentication result and session cookies after a successful sign-in. A stolen session cookie can allow the attacker to access the account without knowing the password or immediately performing MFA again.

Key takeaways:

- OTP-based MFA can be relayed in real time.
- TLS protects each individual connection hop, but does not by itself guarantee the user is connecting to the legitimate service.
- Secure/HttpOnly/SameSite cookies mitigate certain types of theft or cross-context cookie transmission, but do not prevent all AiTM attacks.
- Short token lifetimes reduce the window of usability, but do not eliminate token theft.
- DPoP/mTLS can bind tokens to the sender's key/certificate in suitable use cases.
- WebAuthn binds the proof to the origin/RP ID, preventing a fake page on a different domain from generating a valid assertion for the real RP.

~~~mermaid
sequenceDiagram
    autonumber
    actor User
    participant Browser
    participant Proxy as Attacker-controlled relay
    participant IdP as Real identity provider

    User->>Browser: Open deceptive sign-in link
    Browser->>Proxy: Login request through lookalike site
    Proxy->>IdP: Relay request to real IdP
    IdP-->>Proxy: Authentication challenge
    Proxy-->>Browser: Forward challenge
    User->>Browser: Enter password / OTP
    Browser->>Proxy: Submit response
    Proxy->>IdP: Relay response
    IdP-->>Proxy: Authenticated response and session
    Proxy-->>Browser: Forward page while attacker may capture session material
~~~

The diagram illustrates the risk at a conceptual level, not instructions for building a proxy. Defenses must reduce credential relayability and protect sessions/tokens after authentication.

## 7. MFA Does Not Equal Phishing-Resistant

MFA increases the number of evidence types required, but not all MFA methods are phishing-resistant:

| Method | Vulnerable to phishing/relay? | Remarks |
|---|---|---|
| Password | Yes | Secret can be entered on a fake page or reused |
| SMS OTP | Yes | Codes can be relayed; also subject to SIM swap and interception risks |
| Email OTP | Yes | Depends on mailbox security; codes can be relayed |
| TOTP | Yes | Short-lived codes can be captured and relayed immediately |
| Push approval | Yes | Users can be tricked into approving; push fatigue increases risk |
| Push number matching | Reduces certain confusion | Can still be tricked if user actively enters the code into a fake prompt |
| FIDO2/WebAuthn passkey | Strong phishing resistance | Proof bound to RP ID/origin; still depends on endpoint and recovery |
| Client certificate/mTLS | Resists certain credential relay types | Suited for managed environments; requires protecting private keys and PKI |

Do not claim "MFA is enabled" means phishing is solved. Consider the method, relayability, independence, recovery paths, and how sessions/tokens are protected.

## 8. How Do Passkeys and WebAuthn Resist Phishing?

Passkeys/WebAuthn use public-key cryptography. During registration, the authenticator generates a key pair and the RP stores the public key. During authentication, the RP generates a challenge; the authenticator signs relevant data with the private key.

A valid assertion is bound to:

- The RP-generated challenge.
- The RP ID hash.
- The browser origin.
- The registered credential ID/public key.
- Client data and authenticator data.

A fake page on a different domain cannot ask the authenticator to produce a valid assertion for the real RP because the origin/RP ID does not match.

### Benefits

- Users do not enter passwords or OTPs into web pages.
- Private keys are never sent to the RP.
- Proofs bound to origin/RP ID help prevent credential harvesting and cross-domain AiTM relay.
- Can require user verification via local PIN or biometrics.

### Limitations

- Malware or remote control on the endpoint can manipulate the session after the user authenticates.
- Weak recovery can allow an attacker to add their own passkey.
- The helpdesk can be abused to reset authenticators.
- Users can be tricked into signing into the attacker's own domain on another service or granting OAuth consent.
- Attackers can steal sessions/tokens via malware or malicious extensions after authentication.
- Passkey syncing and account ecosystems have their own trust models; sync accounts must be protected.

Passkeys make credential phishing much harder, but they do not replace endpoint security, session protection, recovery policy, and authorization.

## 9. MFA Fatigue and Push Bombing

MFA fatigue occurs when an attacker sends repeated push requests so the user becomes tired, confused, or approves a prompt they did not initiate.

Risk increases when:

- The prompt does not display the application, location, or sign-in context.
- Users are conditioned to tap Approve reflexively.
- There is no rate limit or cooldown.
- A single push approval can complete any type of action.
- Users lack a prominent deny/report button.

Controls:

- Number matching and clear context display.
- Per-account/session rate limiting and detection of abnormal challenge bursts.
- Cooldown or temporary push suspension after multiple denials.
- Push only approves the exact request created, with transaction/session binding.
- Do not use simple push as a fallback for actions requiring phishing-resistant MFA.
- Instruct users to deny prompts they did not initiate and report immediately.

Number matching reduces accidental approvals, but does not make push phishing-resistant. If an attacker controls a fake flow and instructs the user to enter a number, the user can still be deceived.

## 10. OAuth Consent Phishing

OAuth consent phishing does not necessarily steal passwords. The attacker tricks the user into granting permissions to a malicious OAuth application. Once the user consents, the app can receive access/refresh tokens or access according to the approved scopes.

Example permissions may include:

- Reading emails or files.
- Reading profiles and contacts.
- Sending emails or modifying data.
- Maintaining access through refresh tokens if policy permits.

Controls:

- Restrict user consent for unverified applications or sensitive scopes.
- Use admin consent workflows and app allowlists.
- Clearly display publisher, client identity, and understandable scopes.
- Monitor app registrations, consent grants, and unusual refresh token usage.
- Provide the ability to revoke consents/grants and related tokens.
- Validate redirect URIs, issuer, audience, and client configuration.
- Train users not to grant permissions just because a page asks them to click "Continue" or "Accept".

OAuth is an authorization mechanism; valid consent does not mean the authorized application is trustworthy. Manage clients and scopes as a distinct attack surface.

## 11. QR Phishing (Quishing), SMS, and Voice Phishing

### QR Phishing

QR codes can hide the destination domain because users do not see the URL before scanning. QR codes can appear in emails, posters, documents, invoices, or public places.

Defenses:

- Use cameras/browsers that display the domain before opening.
- Do not sign in or enter OTPs after scanning QR codes from unverified sources.
- Use passkeys and verify domain/RP context.
- For device sign-in QR codes, clearly display the device/session being linked and require confirmation on an already signed-in device.
- Allow revoking device links if the user reports it was not their request.

### SMS Phishing (Smishing)

Fake messages about deliveries, banks, government agencies, or account alerts can lead to credential harvesting pages or fake app installations. Do not rely on the displayed phone number as proof of sender since it can be spoofed.

### Voice Phishing (Vishing)

Attackers call posing as IT staff, banks, helpdesk, or managers to ask users to read out OTPs, install remote support tools, change MFA, or grant access. Caller ID and internal details are not sufficient to verify the caller.

Operational rules:

- Never read OTPs, recovery codes, or passwords to a caller.
- Hang up and call back using a known official number.
- Helpdesk never asks users to share secrets.
- MFA/admin changes must go through an authenticated and audited workflow.

## 12. Business Email Compromise and Internal Impersonation

Business Email Compromise (BEC) often leverages compromised mailboxes or impersonation of executives/partners to request:

- Wire transfers or changes to recipient bank account details.
- Sending documents, customer data, or credentials.
- Granting app permissions or approving OAuth consent.
- Changing recovery email/phone numbers.
- Resetting MFA or issuing certificates/API keys.

Defenses:

- Out-of-band verification procedures for payment or recovery contact changes.
- Dual approval for high-value transactions and privileged operations.
- Separation of requester, approver, and executor.
- SPF, DKIM, DMARC, and lookalike domain controls.
- Alerts on mailbox rule changes, forwarding, and OAuth app grants.
- Audit sensitive actions and notify via an independent channel.

Do not confirm sensitive requests solely based on an email, display name, or seemingly familiar conversation thread.

## 13. Phishing Targeting Recovery and Enrollment

Attackers frequently target flows that can alter the root of trust:

- Password reset.
- Changing recovery email or phone number.
- Deleting TOTP or passkeys.
- Adding a new authenticator.
- Reissuing recovery codes.
- Helpdesk MFA resets.
- Enrolling a new device or certificate.

Controls:

1. Require step-up authentication with an existing method where possible.
2. Recovery must have its own assurance, not relying solely on email/SMS.
3. Grants must be bound to purpose, account, session, and expiration.
4. Changing a recovery channel must notify the old channel.
5. Cooling-off periods for high-risk actions.
6. Adding/removing authenticators must trigger notifications and auditing.
7. Revoke old sessions/tokens when compromise is suspected.
8. Do not allow a recovery token issued only for password reset to be used for MFA reset.

Phishing-resistant login cannot protect an account if an attacker can convince helpdesk to delete a passkey and enroll a new passkey for themselves.

## 14. Email and Domain Protection

Email is the delivery channel for many phishing lures and recovery links. Domain/email controls help reduce spoofing and detect impersonation:

- **SPF:** specifies servers authorized to send email for a domain via DNS policy.
- **DKIM:** cryptographically signs emails so recipients can verify signature and integrity of certain headers/body.
- **DMARC:** requires alignment between the visible From domain and SPF or DKIM, and publishes a handling policy.
- **MTA-STS/DANE TLS reporting:** can assist in protecting or monitoring certain email transport aspects depending on the environment.
- **Domain monitoring:** detects lookalike domains, typosquatting, and suspicious newly issued certificates.
- **Brand protection:** coordinates with registrars, hosting providers, and abuse contacts to take down fake domains.

SPF/DKIM/DMARC do not prevent all phishing. Valid emails from a compromised mailbox can still deceive recipients; lookalike domains can also have their own SPF/DKIM. Combine sender authentication, anti-malware, URL analysis, user reporting, and out-of-band approval processes.

## 15. Browser, Session, and Token Protection

Phishing can capture a session after the user signs in. Therefore, browser/session protection is a critical layer:

- Session cookies should use Secure, HttpOnly, and appropriate SameSite attributes.
- Do not store long-lived session tokens in localStorage if a BFF/server-side session architecture is more suitable.
- Use Content Security Policy to mitigate certain XSS risks.
- Restrict extensions and browser permissions on managed devices.
- Perform session rotation after login/step-up and server-side revocation on logout/incident.
- Limit token lifetimes and scope/audience.
- Use refresh token rotation/reuse detection where appropriate.
- Consider DPoP/mTLS sender-constraining for clients/APIs capable of holding keys.
- Never log Authorization headers, cookies, or tokens.
- Maintain the capability to revoke sessions/tokens after phishing.

HttpOnly reduces the ability of JavaScript to read cookies, but does not prevent all XSS actions performed on behalf of the user. CSP is defense-in-depth; it does not replace output encoding, input handling, and XSS testing.

## 16. OAuth/OIDC and Defending Against Login Phishing

In the OIDC Authorization Code Flow:

- Use Authorization Code Flow with PKCE.
- Generate random `state`, store it server-side, and bind it to the browser transaction.
- Use `nonce` and match it in the ID token.
- Match the exact issuer; verify signature, audience, expiry, and authorized party as needed.
- Register exact redirect URIs without arbitrary wildcards.
- Do not automatically trust an IdP or issuer supplied by callback input.
- Protect client secrets on the backend; public clients must not embed secrets in the app.
- Use consent policies and client allowlists for sensitive scopes.

~~~text
OIDC transaction state:
  expected_issuer = configured issuer
  client_id = registered client
  redirect_uri = exact registered URI
  state = random one-time value
  nonce = random one-time value
  pkce_verifier = client-held secret
  browser_session = current transaction owner
  expires_at = short deadline
~~~

These parameters protect different parts of the flow. PKCE does not replace state/nonce; state does not replace issuer/audience validation; HTTPS does not replace domain verification.

## 17. Detection: Recognizing Signs of Compromise

Do not look only for suspicious emails. After phishing, attackers may leave traces in the IdP, RP, mailbox, OAuth grants, and endpoints.

### Signals Worth Monitoring

- Successful sign-in immediately following multiple failures or from an unusual source.
- New sign-in after a user reports entering an OTP on a fake page.
- Unusual addition of a passkey/security key/TOTP or change to recovery contacts.
- MFA reset/helpdesk override outside normal procedure.
- Creation of a new OAuth app, consent grant, or sensitive scope.
- Refresh token reuse or unusual token exchange.
- Concurrent new sessions in incompatible locations/devices.
- New mailbox forwarding rules, inbox rules, or delegated access.
- Large API calls/downloads following an unusual sign-in.
- Creation of client secrets, API keys, or certificates outside a change window.
- Disabling logging, modifying MFA policy, or adding admin roles.

### Event Correlation

Combine timestamp, account, correlation-safe session ID, client ID, IP/ASN, device context, authentication method, token family ID, and change events. Never log raw tokens/cookies for correlation; use internal IDs or policy-compliant safe fingerprints.

A single signal such as a new IP does not prove compromise. Examine the sequence of events and their impact.

## 18. Incident Response After Phishing

When a user reports entering a password/OTP or approving an unfamiliar prompt, response must be fast and scoped:

1. **Triage:** identify user, timestamp, domain/message, data entered, and actions approved.
2. **Contain session:** revoke active sessions and suspicious sessions; require re-authentication via a trusted method.
3. **Credential:** change passwords if exposed; revoke/re-enroll authenticators if affected.
4. **Token:** revoke refresh tokens/token families, OAuth grants, and access tokens according to system mechanisms.
5. **Recovery/enrollment:** inspect authenticators, recovery email/phone, and newly added passkeys.
6. **OAuth:** revoke suspicious consents/app grants and audit issued tokens.
7. **Mailbox:** check forwarding/inbox rules, delegates, and suspicious sent items.
8. **Endpoint:** isolate/inspect the device if there are signs of malware, remote access, or malicious extensions.
9. **Downstream:** review APIs, cloud, file access, data exports, and permissions used.
10. **Notify:** notify through verified channels and guide the user to report unusual activity.
11. **Preserve evidence:** retain necessary audit/logs without storing secrets or distributing malicious links.
12. **Recover and monitor:** restore access, re-verify authenticators, and increase post-incident monitoring.

Changing the password alone is insufficient if the attacker already holds session cookies, refresh tokens, OAuth grants, or their own authenticator. All affected persistence mechanisms must be revoked.

~~~mermaid
flowchart TD
    A["Phishing report / suspicious sign-in"] --> B["Triage account, time and exposed data"]
    B --> C["Revoke suspicious sessions and refresh tokens"]
    C --> D["Reset exposed credentials and review authenticators"]
    D --> E["Revoke OAuth grants and suspicious app access"]
    E --> F["Inspect mailbox, endpoint and downstream activity"]
    F --> G["Restore trusted authentication methods"]
    G --> H["Notify user and monitor for recurrence"]
    H --> I["Lessons learned and control improvements"]
~~~

## 19. Java/Spring: Protecting Sessions and Security Headers

An example Spring Security configuration illustrating some web defense layers:

~~~java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**", "/login/**").permitAll()
            .anyRequest().authenticated())
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId()))
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            .frameOptions(frame -> frame.deny())
        )
        .build();
}
~~~

This is a baseline example, not a complete configuration for every application. CSP must be tested against actual resources, avoiding `unsafe-inline`/`unsafe-eval` unless necessary. Session cookie attributes Secure/HttpOnly/SameSite should be configured in the servlet container or Spring Session for HTTPS environments.

### OIDC Login Transaction

When using Spring Security OAuth2 Login, rely on properly configured framework/provider mechanisms for `state`, `nonce`, PKCE, and token validation. Do not manually parse JWTs by simply decoding the payload and trusting claims.

Configuration checks:

- Issuer URI points to an approved IdP.
- Client ID and redirect URI are exact.
- Client secret is retrieved from a secret manager for confidential clients.
- PKCE is enabled per appropriate profile/client type.
- Session and authorization request repository are protected.
- Post-login redirects go only to allowlisted internal destinations.
- Logout and token revocation have dedicated flows.

### Never Log Credentials

Application logging, HTTP tracing, exception reporting, and reverse proxies must redact:

- Passwords and OTPs.
- Authorization headers.
- Cookies/Set-Cookie headers.
- ID/access/refresh tokens.
- OAuth authorization codes, state, and PKCE verifiers.
- Recovery links/codes.

Correlation IDs and event metadata suffice for investigation in most cases; never use raw credentials as log context.

## 20. User Phishing Reporting Process

An easy-to-use reporting process reduces the window during which an attacker holds access:

1. Provide a report button/address or reporting feature in the email client.
2. Allow users to report even if they already clicked a link or entered credentials.
3. Clearly instruct users not to forward emails containing tokens or sensitive data over public channels.
4. Maintain an official contact channel to verify IT/helpdesk requests.
5. After reporting, confirm receipt and outline next steps.
6. Do not blame the reporter; encourage early reporting.
7. Automatically route events to SOC/identity teams by severity.

If a user has entered an OTP or password, do not just tell them to "change their password when convenient". Trigger containment immediately per incident policy.

## 21. Security Awareness and Exercises

User training helps, but cannot be the sole defense layer. Content should focus on actionable behaviors:

- Check the domain before entering credentials.
- Never share passwords, OTPs, recovery codes, or push approvals.
- Never approve prompts you did not initiate.
- Verify money transfers, recovery changes, or MFA resets out-of-band.
- Use password managers/passkeys and keep devices updated.
- Report quickly after clicking a link or entering information.

Phishing simulations must:

- Have clear training goals without shaming or punishing users.
- Never collect real passwords or real OTPs.
- Never install malicious payloads on learners' devices.
- Measure reporting behavior, time-to-report, and improvement effectiveness.
- Provide immediate guidance right after the simulated scenario.
- Protect result data and restrict using it for individual performance evaluations outside stated purposes.

Measuring click rates alone does not reflect total defense capability. Report rates, time to detect, number of credentials entered, and containment time carry higher operational value.

## 22. Phishing Defense Testing Matrix

| Test | Expected result |
|---|---|
| User enters password on fake domain | Passkey/domain controls reduce likelihood of credential submission; detection/report flow works |
| OTP relayed in AiTM simulation | Identifies OTP limitations; prioritizes phishing-resistant authentication |
| WebAuthn assertion from wrong origin | RP rejects |
| WebAuthn wrong RP ID hash | RP rejects |
| Uninitiated push prompt | User can deny/report; rate limit and alert trigger |
| OAuth app requests unapproved sensitive scope | Consent policy blocks or requires admin approval |
| Unregistered redirect URI | Authorization server rejects |
| Invalid OIDC state/nonce | RP rejects callback |
| Recovery token used for MFA reset when purpose is password reset only | Recovery service rejects |
| Helpdesk agent resets admin MFA alone | Dual control/policy blocks |
| Email spoofing fails DMARC alignment | Mail policy handles per config and generates telemetry |
| Lookalike domain appears | Domain monitoring generates alert |
| Session cookie replayed after incident revocation | Server rejects |
| Refresh token reuse after rotation | Token family policy detects and revokes per profile |
| Malicious OAuth consent grant issued | Grant/tokens can be revoked and downstream audited |
| New mailbox forwarding rule after unusual login | Alert/correlation generated |
| Token appears in application log | Secret scanner detects; logs must be redacted |
| User reports entering OTP | Incident flow revokes session/tokens and guides recovery |
| Browser back button after logout | Sensitive data cannot be accessed via API |
| Risk signal is only a new IP | Does not automatically treat as identity proof or lock account |
| Endpoint suspected of malware | Incident workflow isolates/evaluates endpoint |
| Phishing simulation | Does not collect real credentials; reporting and learning measured safely |

Testing must verify both controls and consequences: could the attacker obtain a session, add an authenticator/OAuth grant, are old tokens blocked, and can users report?

## 23. Analysis Scenarios

### Scenario A: User Enters OTP on a Fake Page

An receives a fake email from the IT department, opens the link, and enters her password and TOTP. Minutes later, the system detects a new session.

**Analysis:** TOTP can be relayed while the code remains valid. Revoke suspicious sessions/tokens, reset the password if exposed, check for authenticator/recovery changes, and prioritize passkeys/WebAuthn for subsequent authentication.

### Scenario B: User Approves an Unknown Push

An receives repeated push notifications and taps Approve to make the alerts stop.

**Analysis:** MFA fatigue. Revoke suspicious sessions, check devices and sign-ins, apply rate limits/number matching/context, and instruct users to deny prompts they did not initiate.

### Scenario C: OAuth App Requests Mailbox Read Access

A fake page prompts for Microsoft/Google sign-in and displays a consent screen for an unfamiliar application.

**Analysis:** This is consent phishing. Inspect client/publisher/scopes, revoke grants and refresh tokens, investigate mailbox access, and restrict user consent for unapproved apps.

### Scenario D: Passkey Compromised via Recovery

An attacker cannot phish a passkey, so they call the helpdesk, impersonate an employee, and request an MFA reset. The helpdesk deletes the old passkey and allows enrolling a new passkey.

**Analysis:** The weakness lies in recovery/helpdesk. Require identity proofing, dual control, callbacks to registered contacts, old-channel notifications, and auditing.

### Scenario E: Token Stolen from Endpoint

A user signs in with a passkey on the legitimate domain, but the device has a malicious extension that reads session data or controls the browser.

**Analysis:** Phishing-resistant authentication does not protect a compromised endpoint. Remediate the extension/device, revoke sessions/tokens, check for persistence, and use sender-constrained tokens where appropriate.

## 24. Design and Operations Process

Before deploying phishing defenses, determine:

1. Which accounts, credentials, tokens, and workflows are high-value targets?
2. Which phishing channels are being used: email, SMS, voice, QR, chat, ads, or OAuth consent?
3. For which account groups can passkeys/WebAuthn be deployed?
4. Is current MFA relayable; are fallbacks weaker than the primary method?
5. Can recovery, helpdesk, and enrollment be abused to add authenticators?
6. How are domain/email protection, DMARC, and lookalike monitoring configured?
7. Are OAuth app consent, scopes, and client registrations governed?
8. Can sessions/tokens be revoked quickly after a user reports phishing?
9. Are logs/audits sufficient for correlation without storing raw secrets?
10. Are mailbox rules, OAuth grants, authenticator changes, and API activity monitored?
11. Do users have an easy-to-use reporting channel and timely feedback?
12. Does the helpdesk have out-of-band verification, dual control, and auditing?
13. How are endpoints/browsers/extensions managed and updated?
14. Are AiTM, push fatigue, OAuth consent phishing, and recovery abuse exercises conducted?
15. Are time to detect, revoke, contain, and recover measured?

## 25. Key Takeaways

- **Phishing targets the entire authentication chain.** Passwords, OTPs, sessions, tokens, OAuth grants, recovery, and helpdesk can all be abused.
- **HTTPS does not prove a domain is legitimate.** Verify origin/domain and use protocol-bound mechanisms.
- **MFA is not phishing-resistant by default.** SMS, email OTP, TOTP, and push can be relayed or tricked into approval.
- **Passkeys/WebAuthn provide strong phishing resistance** through origin/RP ID binding, but do not replace endpoint security or recovery controls.
- **Session/token theft can happen post-authentication.** Logout/revocation must be handled server-side and across downstream systems.
- **OAuth consent phishing does not need to steal a password.** Governing clients, consents, scopes, and grants is mandatory.
- **Recovery and helpdesk are critical targets.** A weak MFA reset process can neutralize passkeys.
- **Email/domain controls reduce spoofing but do not stop all phishing.** Compromised real mailboxes can still send malicious messages.
- **Incident response must revoke persistence.** Inspect sessions, refresh tokens, OAuth grants, authenticators, recovery channels, and mailbox rules.
- **User reporting and exercises must be safe and non-punitive.** Early reporting reduces attacker dwell time.

Effective phishing defense requires multiple layers: phishing-resistant authentication methods, domain and email protection, OAuth governance, browser/session protection, high-assurance recovery, monitoring, and incident response. No single alert or standalone factor can adequately protect an account if persistence paths remain controllable by attackers.
