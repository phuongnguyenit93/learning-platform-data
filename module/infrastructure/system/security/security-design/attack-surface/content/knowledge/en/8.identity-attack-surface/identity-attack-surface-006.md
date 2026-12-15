# MFA verification

## Learning objectives

After this lesson, you can:

- Explain MFA verification and distinguish it from enrollment, recovery, and authenticator management.
- Identify authentication factor categories and evaluate the assurance level of each method.
- Describe how systems verify MFA evidence server-side and enforce contextual policies.
- Audit SSO, OIDC, SAML, session, and re-authentication flows.
- Identify bypass paths via recovery, help desk, trusted devices, APIs, and privileged accounts.
- Design scoped MFA testing using approved accounts and environments.
- Monitor MFA events, manage exceptions, and maintain a secure authenticator lifecycle.

## 1. What is MFA verification?

**MFA verification** (multi-factor authentication verification) is the process by which a system checks that a user has supplied sufficient evidence from at least two independent authentication factor categories per applicable policy before granting access or permitting a sensitive action.

Three factor categories are commonly used:

1. **Something you know:** information the user knows, such as a password or PIN.
2. **Something you have:** an item or device the user possesses, such as a security key, phone with an authenticator, or smart card.
3. **Something you are:** biometric traits, such as a fingerprint or face.

Two different passwords still belong to the same "something you know" category. Two sequential steps do not automatically constitute MFA if they do not use two independent factor categories. For example, a password plus a security question typically still relies solely on something the user knows.

MFA verification is more than displaying a code entry screen. The system must verify the evidence, bind the result to the exact identity and login session, enforce the appropriate policy, and persist authentication state so downstream components can check it reliably.

## 2. Distinguishing MFA verification from related activities

MFA spans multiple phases across the identity lifecycle. Checking only at login can leave organizations blind to bypasses during registration or recovery.

| Activity | Purpose | Control question |
|---|---|---|
| Enrollment | Register a new authenticator for an account | Who is allowed to add devices and what proof is required? |
| Verification | Verify the user presented sufficient factors | Does the server verify the right factor and exact account? |
| Step-up authentication | Require stronger auth for sensitive actions | When is re-authentication needed and what assurance level is required? |
| Recovery | Restore access when an authenticator is lost | Is the recovery workflow weaker than standard MFA? |
| Replacement | Replace a device or method | Is identity verified and the old device revoked? |
| Revocation | Revoke an authenticator or session | Does the system stop accepting old evidence? |
| Audit | Record authentication events and changes | Can we determine who, when, and which method was used? |

A secure MFA workflow must protect the entire lifecycle. If login requires strong MFA but the help desk can disable MFA using a guessable answer, actual protection is bounded by the weakest workflow.

## 3. MFA methods and assurance levels

Not all MFA methods offer equal phishing resistance. Selection should reflect risk level, account type, supportability, and system assurance requirements.

| Method | Factors typically used | Strengths | Limitations to note |
|---|---|---|---|
| SMS OTP | Possession of phone number and one-time code | Easy to deploy, familiar | Vulnerable to SIM swap, message forwarding, and phishing |
| Email OTP | Mailbox access and code | Convenient in certain scenarios | If email is the primary recovery channel, factors may not be independent |
| TOTP authenticator | Code-generating device and device PIN/biometric depending on setup | Independent of cellular networks, widespread | Codes can be phished or entered onto spoofed sites |
| Push notification | Registered device receives confirmation prompt | Convenient user experience | Vulnerable to push fatigue or accidental user approval |
| Number matching | User matches a number displayed in the login session | Reduces some unconscious push approvals | Does not automatically resist phishing without origin binding |
| FIDO2/WebAuthn security key | Physical key, often combined with PIN or biometric | Phishing-resistant via origin binding | Requires device management, backups, and lost-key procedures |
| Smart card/certificate | Card or private key and PIN | Suitable for administrative and enterprise environments | Requires certificate issuance, renewal, and revocation management |

**TOTP** (Time-based One-Time Password) generates codes from a shared secret and time. The server checks codes within an allowed time window and must prevent code reuse within the same validity period.

**FIDO2/WebAuthn** uses public-key cryptography. The authenticator signs a challenge bound to the website context; the browser and authenticator bind credentials to the relying party/origin. This mechanism defends against phishing sites spoofing legitimate domains far better than OTP codes that users can type into fake pages.

Do not describe SMS, email, TOTP, push, and security keys as offering equivalent protection. Policies should prioritize phishing-resistant methods for privileged accounts and high-criticality assets whenever supported by the platform.

## 4. MFA verification architecture

A typical verification flow includes these components:

- **User:** the party requesting access.
- **Client:** browser, mobile app, or desktop app.
- **Identity Provider (IdP):** system authenticating and managing identities.
- **Authenticator:** device or method producing authentication evidence.
- **Relying Party (RP):** application relying on authentication results to grant access.
- **Policy engine:** component determining the required authentication level.
- **Audit service:** component recording events and outcomes.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant I as Identity Provider
    participant A as Authenticator
    participant R as Relying Party
    U->>C: Request login
    C->>I: Start authentication
    I->>U: Prompt for first factor
    U->>I: Supply evidence
    I->>A: Challenge next factor
    A->>U: Request confirmation
    U->>A: Confirm via authenticator
    A->>I: Authentication evidence
    I->>I: Verify and enforce policy
    I->>R: Assertion or token
    R->>R: Verify issuer, audience, signature, expiry, and auth level
    R->>C: Issue session per allowed permissions
~~~

The diagram illustrates a conceptual flow. In actual implementations, verification may reside in the IdP, an authenticator service, or a dedicated authentication component. The application must still validate tokens/assertions according to its protocol and policy.

### 4.1. Server-side verification

Clients must never self-assert that MFA succeeded via a UI variable, header, or request field. An authoritative server or IdP must verify the evidence and issue a verifiable result.

Never trust client-supplied values such as:

- **mfa=true**
- **verified=true**
- **X-MFA-Completed: yes**
- User-controlled JSON fields describing roles or MFA state.

If a gateway injects internal headers after authentication, it must strip or overwrite same-named headers sent by the client, and backends must trust only authenticated gateway sources per architecture.

### 4.2. Binding MFA to the exact identity

MFA evidence must bind to the account and login session being authenticated. Never use one account's outcome to elevate the authentication level of another account.

For TOTP, the server must bind the seed secret to the exact credential and account. For WebAuthn, validate challenge, origin, relying party ID, and signature per protocol rules.

### 4.3. Binding MFA to the exact session and action

MFA outcomes must be tied to a session or token with an appropriate lifetime. If a user completes MFA in one session, another session must not automatically inherit that outcome unless explicitly permitted by SSO architecture and policy.

For sensitive actions, enforce step-up authentication and verify authentication freshness rather than relying on an old existing session.

## 5. Verifying TOTP evidence

TOTP generates one-time codes from a secret shared between the authenticator and the server, combined with a time step.

Conceptual workflow:

1. User enrolls an authenticator using a secret unique to the account.
2. Authenticator app generates a code based on the secret and current time.
3. User enters the code into the authentication flow.
4. Server computes expected values for the allowed time window.
5. Server compares the submitted code securely.
6. If valid, server records the result, timestamp, and usage state.
7. System continues evaluating login conditions and policy.

### 5.1. Time synchronization

TOTP depends on time. Server clock drift can cause valid codes to be rejected or force the system to widen the acceptance window excessively.

Synchronize server clocks using trusted time sources, monitor drift, and configure acceptance windows only as wide as operationally necessary. Do not over-widen time windows merely to mask clock issues.

### 5.2. Replay prevention

TOTP codes can be reused within a short timeframe if the system lacks controls. Track the time step or usage state to reject codes already accepted in the same period.

Limit attempt counts, apply rate limiting, and detect repeated verification failures.

### 5.3. Seed protection

The TOTP seed is a long-term authenticator secret. Encrypt it at rest, restrict which users and services can access it, never log seeds, and never redisplay them after enrollment completes.

If a seed leaks, revoke the old credential and re-enroll using an appropriate identity verification workflow.

## 6. Verifying push notifications

Push MFA sends a request to a registered device. The user reviews the details and approves or denies.

Information to display may include:

- Name of the application or service requesting login.
- Timestamp of the request.
- Approximate location or device info as appropriate.
- Matching number or session-binding info when supported.

### 6.1. Push fatigue

Attackers may generate floods of push prompts to exhaust users into accidentally approving one. This abuse pattern is commonly called MFA fatigue or push bombing.

Mitigations:

- Number matching or explicit challenges.
- Limiting push requests within a time interval.
- Pausing or escalating verification after multiple rejections.
- Displaying login context so users recognize unfamiliar prompts.
- Sending alerts upon anomalous prompt sequences.
- Training users to deny and report requests they did not initiate.

Do not assume a single tap on Approve proves intentional user login without context and additional signals.

### 6.2. Number matching

Number matching requires users to enter or select a number displayed in the login session. It mitigates mindless push approvals, but does not replace origin-bound phishing-resistant mechanisms like WebAuthn.

### 6.3. Checking device state

Push prompts must only go to registered, active devices. When a device is lost, changes owners, or is revoked, the system must stop sending prompts and reject responses from that credential.

## 7. Verifying WebAuthn and security keys

WebAuthn lets websites authenticate users via public-key credentials bound to a relying party. During login, the server creates a challenge; the authenticator signs relevant data; the server verifies the response using the registered public key.

Critical checks include:

- Challenge matches the active authenticating session and is unexpired.
- Challenge has not been reused.
- Origin matches the allowed website.
- Relying Party ID hash matches.
- Signature is valid against the registered public key.
- Credential ID belongs to the exact account.
- User presence and user verification satisfy policy.
- Additional flags and data are checked per implementation requirements.

### 7.1. User presence and user verification

User presence indicates the user interacted with the authenticator as required by the protocol. User verification can be satisfied via PIN or biometrics on the authenticator.

Policy must specify whether user verification is required. Never assume all security keys or all WebAuthn authentications carry identical assurance.

### 7.2. Attestation and device management

Some environments inspect attestation to identify authenticator models or device traits. Attestation impacts privacy and compatibility; collect it only with a clear purpose and policy.

### 7.3. Multi-device credentials

A user may register multiple security keys or use platform-synced passkeys. Maintain a credential inventory, support per-credential revocation, and establish lost-device handling procedures.

## 8. Verifying MFA via SSO and identity federation

In SSO architectures, applications typically do not verify OTPs or security keys directly. The Identity Provider authenticates the user and sends an assertion or token to the application.

Applications must validate the protocol and issuing source rather than merely trusting that the user passed through a login page.

### 8.1. With OpenID Connect

Upon receiving an ID Token, the relying party must validate signature, issuer, audience, expiration, and flow-specific replay protections such as nonce. When evaluating MFA, applications can check claims such as **acr**, **amr**, or **auth_time** according to the contract and interpretation agreed with the IdP.

- **acr** may describe the Authentication Context Class Reference or assurance level.
- **amr** may describe the Authentication Methods References used.
- **auth_time** indicates when the user was authenticated.

Specific claim semantics depend on the IdP and agreed profile. Never assume a string in **amr** automatically proves compliant MFA without a clear contract defining how the IdP issues claims.

### 8.2. With SAML

Applications receiving SAML assertions must validate signature, issuer, audience, recipient, validity period, conditions, and assertion status. If policy mandates a specific authentication level, validate AuthnContext against the profile agreed with the IdP.

Do not trust MFA status passed in an arbitrary attribute without prior agreement, signature controls, and consistent interpretation.

### 8.3. Trust between IdP and application

Organizations must manage:

- List of trusted IdPs.
- Metadata and signing keys.
- Audiences and redirect URIs.
- Token/assertion lifetimes.
- Rules for interpreting authentication assurance.
- Key rotation procedures and handling IdP compromise.
- Behavior when MFA claims are missing or insufficient.

If an application requires strong MFA but the IdP sends only basic authentication info, the application must reject the login or enforce step-up per policy.

## 9. Step-up authentication and re-authentication

Step-up authentication requires a higher authentication level when a user performs high-risk actions or when context changes.

Examples:

- Adding or removing an authenticator.
- Changing recovery email or phone number.
- Creating API keys or granting admin privileges.
- Exporting sensitive datasets.
- Modifying security policies.
- Executing high-value transactions.
- Logging in from an anomalous device or location.

### 9.1. Evaluating authentication freshness

An old authenticated session is not necessarily eligible for sensitive operations. Policy may require recent authentication within a defined timeframe.

Explicitly define:

- Which actions require step-up.
- What assurance level is acceptable.
- Maximum authentication age.
- Which authenticators are permitted.
- Behavior when the user fails to satisfy policy.

### 9.2. Binding challenges to actions

For sensitive operations, challenges should bind to the session and transaction context where supported by the platform. This reduces the risk of reusing authentication from one context to authorize a different action.

### 9.3. Do not use step-up to mask authorization flaws

MFA verifies identity and authentication level. It does not replace authorization. Even a user with valid MFA must never be allowed to access data or functions outside their granted permissions.

## 10. Enrolling and modifying authenticators

Registering authenticators is sensitive because attackers can add their own device to an account if the workflow is unprotected.

Enrollment workflows should:

1. Require an authenticated user at an appropriate assurance level.
2. Require re-verification or step-up when adding a new method.
3. Generate a unique secret or challenge per credential.
4. Bind the credential to the exact account.
5. Confirm completion with a valid authenticator response.
6. Notify the user via a registered channel.
7. Write an audit event with timestamp.
8. Provide visibility and revocation for registered credentials.

Never allow a request sending only a device name or a **verified** flag to enroll an authenticator.

### 10.1. Adding new devices

When adding an authenticator, record type, credential ID, enrollment timestamp, actor, and status. Never store seed secrets or private keys in directly readable form.

### 10.2. Removing or replacing devices

Removing an authenticator must require appropriate verification. If a user loses a device, transition to a dedicated recovery workflow; never skip all verification steps simply because the old device is unavailable.

### 10.3. Change notifications

Send notifications when a new authenticator is added, a device is revoked, MFA methods change, or recovery executes. Notifications should include reporting instructions if the user did not initiate the action.

## 11. Recovery and MFA bypass paths

Recovery is often the weakest link if designed purely to reduce support tickets. Attackers can target email, phone numbers, the help desk, or backup codes instead of attacking the primary MFA method.

### 11.1. Recovery codes

Recovery codes are pre-issued backup codes allowing users to restore access when losing an authenticator.

Control requirements:

- Codes have adequate entropy and cannot be easily guessed.
- Displayed only upon issuance with safe-storage guidance.
- Each code is single-use.
- State is stored in a secret-protecting format.
- Attempt limits and alerts upon usage.
- Issuing a new code set must invalidate the old set per policy.

### 11.2. Help desk recovery

Support personnel must not disable MFA based solely on easily collected info like name, date of birth, or public answers.

Workflows must include:

- Identity verification using multiple appropriate signals.
- Separation of requester and approver for high-risk cases.
- Recording ticket, justification, and evidence.
- Time-limiting exceptions.
- Notifying the account owner.
- Post-recovery review and revocation of temporary access.

### 11.3. Recovery email and phone numbers

If email or phone numbers can reset passwords and disable MFA, they become critical bypass vectors. Protect email accounts, recovery contact changes, and phone verification processes commensurately.

### 11.4. Trusted devices and remember MFA

Remembering devices reduces friction but extends intervals without step-up. Define lifetimes, device-binding mechanisms, revocation capabilities, and invalidation triggers upon risk signals.

Never treat a client-controlled "remember this device" cookie as independent proof of authentication.

## 12. MFA in APIs, mobile apps, and workload identities

### 12.1. User-facing APIs

APIs accepting user tokens must recognize authentication level and authentication timestamp when policy requires it. Backends must inspect claims or states issued by a trusted IdP; never trust client-submitted MFA fields.

For sensitive actions, APIs can require tokens carrying higher authentication levels or trigger appropriate step-up flows.

### 12.2. Mobile apps

Mobile apps must use standard login flows and store tokens in platform-appropriate secure storage. Never build fake MFA by merely showing a code screen without backend verification.

Deep links, notifications, and mobile recovery must be checked to avoid opening auth flows in the wrong app or session.

### 12.3. Service accounts and workload identities

MFA is designed for human users. Never require a service account to interactively enter OTPs like a human.

For machines and workloads, use suitable authentication mechanisms such as workload identity, machine certificates, managed keys, short-lived credentials, or controlled federation. Separate machine identities from user accounts, scope permissions, and manage credential lifecycles.

### 12.4. Privileged and break-glass accounts

Admin accounts require high-assurance MFA methods, multiple controlled backup authenticators, and monitored emergency workflows. Break-glass accounts must be protected, periodically tested, and trigger alerts on every use.

## 13. MFA risks and attack patterns

| Risk | How it occurs | Core controls |
|---|---|---|
| Phishing OTP | User enters code on a spoofed site | Prefer FIDO2/WebAuthn, training, and anomalous login detection |
| SIM swap | Attacker hijacks phone number | Do not rely on SMS for high-risk accounts; verify SIM/channel changes |
| Push fatigue | User approves repeated prompts | Number matching, rate limits, alerts, and denial guidance |
| MFA bypass | A route or API fails to enforce policy | Centralized enforcement and testing all flows |
| Recovery abuse | Help desk or recovery email is exploited | Multi-signal verification, approvals, and auditing |
| Session theft | Token or cookie stolen post-MFA | Session protection, revocation, step-up, and anomaly detection |
| Enrollment takeover | Attacker adds their own authenticator | Step-up, notifications, and enrollment verification |
| Replay | Previously used evidence or code is replayed | Unique challenges, expiration, and anti-replay state |
| Token claim tampering | Client alters or spoofs MFA state | Validate signature, issuer, audience, and claims per protocol |
| Help desk social engineering | Support personnel are manipulated | Verification procedures, separation of duties, and logging |

MFA reduces account takeover risk but does not eliminate all risks. Phishing proxies can steal sessions after authentication completes; device malware can steal tokens; overly broad permissions can still be abused by legitimate users.

## 14. Controlled MFA testing

Testing must determine whether policies are consistently enforced across login, recovery, enrollment, APIs, and sensitive actions.

### 14.1. Scoping preparation

Before testing, confirm:

- Permitted IdPs, applications, tenants, and environments.
- Test accounts and roles.
- Configured MFA methods.
- Flows permitted for testing.
- Timeframes, attempt limits, and stop conditions.
- Contacts if unexpected impact occurs.
- Test data and evidence storage procedures.

Never test using others' real accounts, never brute-force codes or passwords in bulk, and never generate unplanned push requests.

### 14.2. Testing matrix

| Scenario | Expected result |
|---|---|
| Password-only login when policy requires MFA | No high-assurance session issued |
| Valid second factor provided | Authentication succeeds and binds to the exact account |
| Incorrect or expired OTP | Rejected and event logged |
| Reusing an already-accepted OTP | Rejected per anti-replay policy |
| Push rejected | Authentication does not complete |
| Unusual repeated pushes | Throttled or alerted |
| WebAuthn challenge with wrong origin | Rejected |
| Token missing required MFA claim | Application rejects or prompts step-up |
| Assertion with wrong issuer/audience/signature | Rejected |
| Adding a new authenticator | Requires appropriate verification and logs audit |
| Revoking an authenticator | Revoked credential is no longer accepted |
| Already-used recovery code | Cannot be reused |
| Account permissions revoked | Sessions and tokens handled per policy |
| Sensitive action after long idle period | Prompts re-authentication if required by policy |
| Service account calling API | Uses designed workload/service identity mechanism, not simulated human MFA |

### 14.3. Checking all entry points

Inspect all of the following:

- Web login and mobile login.
- SSO and direct login if both exist.
- API token issuance and refresh.
- Password reset and account recovery.
- Enrollment, replacement, and removal.
- Support/help desk workflows.
- Legacy endpoints and older app versions.
- Privileged and break-glass accounts.

An application may have a well-protected primary login flow while a legacy endpoint or recovery workflow still permits access without meeting policy.

### 14.4. Post-change verification

After updating policies, verify both permitted cases and cases that must be rejected. Record configuration version, test accounts, timestamps, outcomes, and verifier.

## 15. Logging, monitoring, and response

MFA events must be logged to detect abuse and support investigations. Logs must carry sufficient context without storing authentication secrets.

### 15.1. Events to record

- MFA challenge generated.
- Verification succeeded or failed.
- Authentication method used.
- Authenticator enrolled, modified, or revoked.
- Recovery codes issued or redeemed.
- Help desk recovery actions.
- Rejected or unusually repeated push prompts.
- Changes to recovery phone/email.
- Step-up requested and outcome.
- Break-glass account usage.
- MFA policy or IdP configuration changes.

### 15.2. Useful log fields

- Identified user ID or subject.
- Application/client ID.
- Session ID or correlation ID.
- Authenticator type and credential reference without exposing secrets.
- Outcome, rejection reason, and timestamp.
- IP, device, or context at appropriate granularity.
- Applied policy/version.
- Actor and approver when recovery or modifications occur.

Never log OTPs, TOTP seeds, private keys, full recovery codes, passwords, or tokens. Limit location and device data per privacy policies.

### 15.3. Signals warranting alerts

- High volume of MFA failures or push requests in a short window.
- New authenticator enrolled immediately after recovery.
- Recovery channel modified alongside login from an unusual context.
- MFA disabled or policy relaxed.
- Privileged account using a method weaker than policy.
- Token issued with authentication claims lower than required.
- Unplanned break-glass account usage.
- Multiple accounts targeted simultaneously.

Alerts need severity levels, assigned owners, and response playbooks. Avoid firing alerts on a single isolated signal if it creates excessive false positives.

## 16. Managing exceptions and MFA policies

Some users or systems may not support standard MFA methods. Exceptions require justification, an approver, an expiration date, and compensating controls.

Exception records should document:

- Applicable identity or group.
- Affected applications and actions.
- Technical or business justification.
- Alternative method.
- Monitoring controls and privilege restrictions.
- Risk acceptor.
- Effective date and expiration date.
- Conditions for closing the exception.

Never leave exceptions indefinite. Re-evaluate when platforms add stronger support or business conditions change.

### 16.1. Risk-based policies

Different authentication levels may be required for:

- Standard users.
- Employees accessing sensitive data.
- System administrators.
- Transaction approvers.
- Emergency accounts.
- Access from unmanaged devices or anomalous contexts.

Requirements should reflect criticality, exposure, and compromise impact. Never use IP address or geolocation as the sole trust signal.

## 17. Real-world example: verifying MFA for cloud admin accounts

An organization uses a central IdP for employees and cloud administrators. Policy mandates phishing-resistant MFA for admin accounts. Several applications accept tokens from the IdP and grant role-based access.

Assessment workflow:

1. **Mapping:** identify the IdP, cloud console, federated apps, admin groups, and break-glass accounts.
2. **Policy definition:** document accepted MFA methods, assurance levels, and max auth age for admin actions.
3. **Check IdP:** verify enrollment, challenges, WebAuthn, and credential revocation procedures.
4. **Check federation:** verify apps validate signature, issuer, audience, expiry, and auth claims per contract.
5. **Test step-up:** use test accounts to confirm IAM changes or credential creation require fresh authentication per policy.
6. **Check recovery:** verify help desk and recovery codes enforce controls, auditing, and notifications.
7. **Check exceptions:** review accounts not yet using phishing-resistant methods and remediation deadlines.
8. **Check monitoring:** confirm logs capture MFA, enrollment, recovery, and break-glass events.
9. **Reporting:** document passing/failing flows, exceptions, owners, and remediation timelines.

The desired outcome is that every path granting admin privileges relies on authentication evidence verified by a trusted IdP and validated against policy by the application.

## 18. Inventory record for MFA

MFA is also part of the identity attack surface. Maintain an inventory of methods, policies, applications, and credential states without storing authentication secrets.

| Field | Content |
|---|---|
| Identity ID | Account or group identifier |
| Application | Application and environment |
| Authentication policy | Enforced MFA policy |
| Required assurance | Required assurance level |
| Allowed methods | Accepted methods |
| Enrolled methods | Registered authenticator types |
| Recovery options | Permitted recovery paths |
| Step-up rules | Actions requiring re-authentication |
| Federation source | IdP or assertion source |
| Exception | Active exceptions and expiration |
| Last review | Review date |
| Owner | Business and technical owners |
| Evidence | Policy, log, or test result references |

Illustrative example data:

~~~yaml
identity_group: cloud-administrators
application: cloud-management-console
environment: production
authentication_policy:
  required: true
  phishing_resistant: true
  max_authentication_age: 10m
allowed_methods:
  - webauthn
  - fido2_security_key
recovery:
  helpdesk_approval: required
  recovery_codes: single_use
step_up_actions:
  - iam_role_change
  - credential_creation
federation:
  provider: enterprise-idp
  required_claims:
    - issuer
    - audience
    - authentication_context
exception:
  active: false
owner: cloud-security
review_date: "2027-05-01"
~~~

Values are illustrative only. Actual policies require approval from owners and identity governance teams. Never store OTP seeds, private keys, recovery codes, or tokens in the inventory.

## 19. Common mistakes

**Equating two steps with two factors:** two passwords or a password plus a security question do not form two independent factor categories.

**Treating all MFA methods as equal:** SMS, email, TOTP, push, and WebAuthn offer differing phishing resistance.

**Checking only the login screen:** enrollment, recovery, resets, APIs, SSO, and sessions can create bypasses.

**Trusting client-submitted MFA status:** outcomes must be verified and issued by a trusted server-side component.

**Ignoring IdP claims:** applications must verify tokens/assertions and interpret authentication levels per contract.

**Allowing overly easy recovery:** weak help desk or email workflows neutralize strong MFA benefits.

**Failing to revoke old devices:** lost or replaced authenticators remain usable if credentials are not revoked.

**Not defending against push fatigue:** repeated prompts can trick users into accidental approvals.

**Using MFA in place of authorization:** authenticated users must still be restricted to their granted permissions.

**Overlooking service accounts:** machine identities need dedicated authentication mechanisms and lifecycle credential management.

**Not logging or logging secrets:** missing events hinder investigation; logging OTPs, seeds, or tokens creates new exposure.

## 20. MFA verification review checklist

- [ ] In-scope applications, IdPs, tenants, and accounts are identified.
- [ ] Policy clearly defines user groups and actions requiring MFA.
- [ ] Two factors belong to independent categories by design.
- [ ] Selected methods match risk levels and phishing-resistance requirements.
- [ ] MFA evidence is verified server-side.
- [ ] Outcomes bind to the exact account, session, and challenge.
- [ ] OTPs enforce expiration, attempt limits, and anti-replay.
- [ ] Push MFA implements MFA fatigue mitigations.
- [ ] WebAuthn verifies challenge, origin, RP ID, and signature.
- [ ] SSO tokens/assertions verify issuer, audience, signature, and expiration.
- [ ] MFA claims are interpreted per IdP contract.
- [ ] Enrollment, replacement, and revocation enforce verification and auditing.
- [ ] Recovery codes are single-use and protected.
- [ ] Help desk recovery enforces verification, approval, and expiration.
- [ ] Step-up applies to sensitive actions and checks freshness.
- [ ] APIs do not trust client-asserted MFA headers or fields.
- [ ] Workload identities use appropriate machine authentication mechanisms.
- [ ] Exceptions have owners, compensating controls, and expiration dates.
- [ ] Logs contain no OTPs, seeds, private keys, recovery codes, or tokens.
- [ ] Alerts and playbooks exist for anomalous events.
- [ ] Testing covers login, SSO, recovery, enrollment, APIs, and sessions.
- [ ] Results are re-verified after policy changes.

## 21. Conclusion

MFA verification is a vital control within the identity attack surface. Systems must verify evidence from independent factors, bind outcomes to the exact identity and session, and enforce policies consistently across login, SSO, APIs, and sensitive actions.

Actual protection depends on the entire lifecycle: enrollment, verification, step-up, recovery, replacement, revocation, and monitoring. Prioritize phishing-resistant methods for privileged accounts, protect recovery paths, validate IdP assertions, and never trust client-asserted MFA state. Scoped testing and thorough auditing enable organizations to identify weaknesses, govern exceptions, and sustain appropriate assurance.

## Key terms to remember

- **MFA:** multi-factor authentication using at least two independent factor categories.
- **Authenticator:** a device or method generating authentication evidence.
- **TOTP:** one-time code derived from a shared secret and time.
- **FIDO2/WebAuthn:** public-key authentication mechanism bound to relying party/origin.
- **Phishing-resistant authentication:** authentication designed to prevent credential replay on spoofed websites.
- **Step-up authentication:** requiring a higher authentication level for risky actions or contexts.
- **Identity Provider (IdP):** system authenticating and issuing assertions/tokens to applications.
- **Relying Party (RP):** application relying on authentication outcomes from an IdP or authenticator.
- **Recovery code:** backup code used to restore access.
- **MFA fatigue:** abusing repeated push prompts to trick users into accidental approval.
- **Replay attack:** re-submitting previously used authentication evidence or messages.
- **Authentication assurance:** level of confidence in the identity verification process.
- **Break-glass account:** emergency account subject to specialized controls and monitoring.
