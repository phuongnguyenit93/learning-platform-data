# Strong Authentication

## Context

Authentication is the first checkpoint between an identity and the resources that identity wants to use. An account can expose multiple attack surfaces: login interfaces, token issuance APIs, admin portals, identity federation systems, account recovery flows, endpoints, and workload credentials. If authentication is weak at any of these points, attackers can bypass other hardening layers to gain access.

Strong authentication means designing and operating authentication mechanisms commensurate with resource sensitivity while protecting the entire credential lifecycle. The goal is not merely requiring users to type an extra code. The system must accurately verify the subject, resist credential theft or replay, throttle brute-force guessing, control factor enrollment and recovery, and revoke access upon signs of compromise.

Within attack surface management, strong authentication narrows identity-based attack paths. It must be applied consistently across applications, APIs, cloud infrastructure, privileged accounts, identity providers, and service accounts. Policies may vary by risk, yet every exception must have an owner, justification, expiration, and compensating controls.

## Target Outcomes

After this lesson, learners can:

- Distinguish single-factor, multi-factor, and phishing-resistant authentication.
- Select authentication methods suited to the sensitivity of accounts and resources.
- Design enrollment, login, step-up authentication, recovery, and factor revocation flows.
- Protect sessions, tokens, and machine identities against hijacking or reuse.
- Test common attack paths and monitor the effectiveness of authentication controls.

## 1. What Does Strong Authentication Protect?

Authentication answers the question "who is the accessing subject?". Authorization answers "what is that subject permitted to do?". The two functions are closely related but do not replace each other. Strong authentication cannot fix an overly broad authorization policy; conversely, good authorization cannot stop an attacker logging in with a compromised identity.

An authentication factor typically belongs to one of three categories:

| Factor Category | Examples | Risks to Consider |
|---|---|---|
| Something you know | Password, PIN | Phishing, reuse, leaks, guessing |
| Something you have | Security key, code-generating device, device certificate | Device loss, secret duplication, weak enrollment or recovery flows |
| Something you are (biometrics) | Fingerprint, face | Sensor spoofing, biometric data exposure, reliance on device protection |

Multi-factor authentication (MFA) combines at least two independent factor categories. Two security questions, two passwords, or a password plus a PIN sharing one secret do not constitute MFA. Requiring multiple steps also does not automatically strengthen authentication if all steps can be stolen over the same channel.

Assurance also depends on how factors are generated, stored, transmitted, and verified. A one-time code reduces password reuse risk, yet manually entered codes can still be relayed by a real-time phishing site. Push notifications can be abused via repeated prompts until a user accidentally approves. Therefore, evaluate phishing resistance, replay resistance, binding to the intended service, and the security of recovery processes.

## 2. Building Risk-Based Policies

Not every account carries the same impact if compromised. Before selecting authentication methods, inventory identity types and resources:

- General users accessing low-sensitivity functions.
- Users authorized to view or modify sensitive data.
- Administrators, cloud operators, identity admins, and emergency accounts.
- Vendor, partner, and support personnel accounts.
- Machine identities: services, workloads, deployment pipelines, agents, and automated jobs.

For each group, assess compromise impact, Internet reachability, privilege scope, data sensitivity, and availability requirements. From there, set minimum policies. For instance, administrative accounts should use phishing-resistant methods and managed devices; actions altering recovery details or granting special privileges may require re-authentication. A low-sensitivity internal application may use a different policy, yet must still enforce brute-force throttling and session management.

Policies should clearly specify:

1. Accepted primary methods and fallback methods.
2. Actions requiring step-up authentication.
3. Conditions for enrolling, replacing, and removing authentication factors.
4. Recovery workflows when users lose a device or lose access.
5. Session lifetimes, revocation conditions, and who can approve exceptions.

Do not rely on a single signal like IP address or geolocation as proof of identity. Risk signals can inform step-up decisions, but they can be skewed by VPNs, mobile networks, shared devices, or attackers controlling part of the environment.

## 3. Prioritizing Phishing-Resistant Methods

### Passkeys and WebAuthn

Passkeys rely on cryptographic key pairs. The device or credential manager holds the private key; the service stores the public key to verify responses. In the WebAuthn model, credentials are bound to the service's origin. This prevents browsers from presenting a valid credential to a different phishing domain.

Passkeys typically deliver convenient sign-in experiences and strong phishing resistance. When deploying, verify:

- Domains, origins, and RP IDs are configured accurately across all environments.
- Enrollment requires a user already authenticated via a sufficiently trusted method.
- Public keys are bound to the right account and can be revoked when a device is lost.
- Passkey syncing, if enabled, aligns with device and syncing-account policies.
- Safe fallback options exist without degrading the entire account down to the weakest method.

Ecosystem-synced passkeys can improve recovery and usability. For highly privileged accounts, organizations may require hardware security keys or tighter device management. Decisions should be based on threat model, operational capability, and the risk of the syncing account.

### Hardware security keys

FIDO2/WebAuthn security keys or equivalent cryptographic devices provide a phishing-resistant possession factor. For admin groups, provision at least one protected, inventoried backup key. Losing a key must trigger revocation of the corresponding credential and a review of active sessions.

### Authenticator apps and push notifications

TOTP codes from authenticator apps improve on passwords alone, though codes can be phished or relayed in real time. Limit validity windows, throttle attempts, protect seed secrets during enrollment, and never log seeds or codes.

Push notifications must display adequate context, enforce rate limits, and prefer number matching or explicit confirmation actions. Users must have a way to report prompts they did not initiate. For high-risk accounts, plain push notifications should not be considered phishing-resistant.

### SMS, voice calls, and email

SMS and voice calls face SIM swapping, carrier hijacking, interception, or forwarding risks. Email may share recovery mechanisms with the primary account and is typically not a sufficiently strong independent factor. Use these channels only after risk assessment, restrict scope, clearly communicate assurance levels, and maintain a roadmap to migrate to stronger methods. Never let a weak fallback become an easy bypass for privileged accounts.

## 4. Protecting Passwords When Still Required

Passwords may remain part of authentication systems. Support long passphrases, allow password managers and pasting, and avoid arbitrary character-composition rules that hurt memorability without meaningfully increasing security. Check new passwords against common or breached password lists, without disclosing which password matched in error messages.

Never store passwords in plaintext or reversible encryption. Use a dedicated password hashing function with per-account salts and cost parameters suited to system capacity. Protect hash stores, restrict operational access, and monitor configuration changes. Upon evidence of compromise, force resets on affected credentials and revoke related sessions.

Rate-limit logins across multiple signals such as account, source, device, and behavioral clusters. Avoid permanent account lockouts solely from failed attempts, as attackers can abuse them for denial of service. Use progressive delays, risk-based CAPTCHAs, security alerts, and controlled unlock procedures. Error messages should avoid confirming whether an account exists.

## 5. Protecting the Authentication Factor Lifecycle

### Initial enrollment

Attackers can hijack accounts right at factor enrollment. Allow adding factors only after verifying the current session is sufficiently trusted; for sensitive accounts, require re-authentication with an existing factor or workflow approval. Display the newly enrolled device name, timestamp, and method. Send alerts via verified channels and provide a way to report unauthorized activity.

### Replacing or removing factors

Changing factors is sensitive because it can enable persistent takeover. Require step-up authentication, risk checks, and waiting periods or additional approvals where appropriate. Notify users when factors are added or removed. When removing the last factor, enforce minimum policy requirements for the account's group.

### Account recovery

Recovery is often the weakest link in MFA. Avoid security questions with guessable or publicly searchable answers. Recovery codes must have high entropy, be shown only once, be stored securely, and be revocable. When using support desks, require independent verification workflows, record approvers, and control employee or user impersonation risks.

After recovery, the system should revoke or re-evaluate active sessions, notify the account owner, and allow incident reporting. Do not permanently disable MFA simply because a user lost their device. Recovery workflows must be tested as regularly as primary login flows.

### Revocation

When a device is lost, personnel depart, secrets are suspected compromised, or an account is breached, revoke the corresponding factor, active sessions, refresh tokens, and related credentials. Revocation must propagate to applications relying on the identity provider within committed SLAs. Record who requested, who approved, timestamp, and revocation scope.

## 6. Step-Up Authentication and Session Protection

Re-authentication is not required for every action. Identify high-impact actions such as changing MFA methods, adding API keys, creating admin users, exporting sensitive data, modifying payment details, or deploying to production. Before such actions, require step-up authentication using an appropriate method and bind the verification result to the specific session or transaction.

One successful login does not guarantee a session remains safe. Session cookies require `Secure` and `HttpOnly` attributes, appropriate `SameSite` settings, and CSRF protection on state-changing operations. Regenerate session IDs after login or privilege elevation to prevent session fixation. Limit idle timeouts and maximum lifetimes; weigh risks before allowing long-lived sessions on shared devices.

Access tokens should have short lifetimes aligned with operational capabilities. Refresh tokens must be protected, rotated, and monitored for anomalous reuse. Never place tokens in URLs, logs, error messages, or inappropriate browser storage. In native apps, use platform secure storage. On logout or revocation, clearly define which tokens are invalidated immediately, which expire over time, and how services receive revocation signals.

Never log passwords, OTPs, TOTP seeds, private keys, recovery codes, or full tokens. Authentication event logs should capture event ID, internal account ID, timestamp, outcome, method, source, and correlation IDs; mask or hash sensitive data per policy. Protect logs from tampering and restrict read access.

## 7. Machine Identities and APIs

Strong authentication also applies to workloads, services, and pipelines. Do not share a single password or long-lived API key across multiple applications. Prefer platform-issued workload identities, short-lived certificates, mTLS, or narrowly scoped identity federation. Every workload needs its own identity, least privilege, and independent revocation capability.

If API keys must be used, generate cryptographically strong random keys, show them only at issuance, store them in a secret manager, bind them to an owner and specific purpose, and restrict scope and lifetime. Never embed keys in source code, container images, public config files, or CI/CD logs. Maintain processes for rotation, leak detection, and checking unused keys before revocation.

For mTLS, validate the certificate chain, SAN identity, validity period, key usage, and revocation status per architecture. Avoid merely checking that "a certificate is present"; verify the certificate belongs to the exact workload authorized to call the API. For inter-service tokens, validate issuer, audience, scope, expiration, and signature; reject tokens with valid signatures issued for a different service.

## 8. Identity Federation and External Providers

When using SSO or federating with external identity providers, applications must verify signatures, issuer, audience, expiration, and protocol anti-forgery parameters. In OAuth/OIDC flows, enforce exact redirect URI matching, use `state` and `nonce` as appropriate, use PKCE for public clients, and never place client secrets in apps incapable of keeping secrets. In SAML, validate assertion signatures and conditions, validity windows, recipient, and audience.

Provider MFA policies must be verified via claims or assurance contexts that the system genuinely trusts. Never infer a user completed MFA simply because they signed in via SSO. If a provider is compromised or federation settings change, organizations need the ability to pause federation, revoke sessions, and switch to a tested emergency procedure.

## 9. Reference Flow

The diagram below illustrates a login flow with step-up authentication. Every step must include server-side checks; the UI only supports user experience and must never determine access rights.

```mermaid
flowchart TD
    A[User requests sign-in] --> B[Application redirects to IdP]
    B --> C[IdP verifies credentials]
    C --> D{Valid factors and assurance level?}
    D -- No --> E[Throttle attempts, log event, deny]
    D -- Yes --> F[Issue authentication result]
    F --> G[Application verifies issuer, audience, signature, and expiry]
    G --> H[Create secure session]
    H --> I{High-risk action?}
    I -- No --> J[Execute per granted permissions]
    I -- Yes --> K[Step-up authentication]
    K --> L{Step-up succeeded?}
    L -- No --> M[Deny action and log event]
    L -- Yes --> N[Check permissions and transaction binding]
    N --> O[Execute action]
```

Example: an administrator signs in to a cloud portal using a security key. After verification, the system issues a time-bound session. When the administrator attempts to create a new access key, the portal requires re-authentication, verifies admin privileges, logs the reason, and sends a notification. If the security key is reported lost, the revocation workflow disables that factor and related sessions, then requires re-enrollment through a controlled verification process.

## 10. Testing and Verifying Controls

Testing must cover both valid paths and failure branches. Tests can be organized into these categories:

| Test Category | Scenarios to Verify | Expected Result |
|---|---|---|
| Login | Repeated wrong passwords, credential stuffing, account enumeration | Rate limiting active, messages do not reveal accounts, events logged |
| MFA | Reusing OTP, expired OTP, push bombing, rejecting unknown pushes | Old codes rejected, frequency throttled, anomalous behavior alerted |
| Phishing resistance | Requesting passkey from a page with a different origin | Browser refuses to present credentials for mismatched origin |
| Factor enrollment | Attempting to add a key from a weak or expired session | Server demands re-authentication or denies |
| Recovery | Using spent recovery code, spoofing support request | Spent code rejected; support process requires evidence and approval |
| Sessions and tokens | Reusing old refresh token after rotation, wrong-audience token | Token rejected; reuse detected; no cross-service access granted |
| Revocation | Revoking factor while sessions are active | Related sessions and tokens handled within published revocation SLA |
| Machine identity | Expired certificate or another workload's token | Connection rejected and event traceable |

Testing must occur in authorized environments and scopes. Never run credential stuffing against real accounts or external services without explicit authorization and strict boundaries. Use test accounts, synthetic data, and simulated scenarios to avoid impacting users.

Beyond functional testing, review configurations of the IdP, applications, API gateways, secret managers, logging systems, and support workflows. Inspect backup paths, emergency accounts, and legacy integrations, as these are often where new policies have not been fully applied.

## 11. Operational Metrics

Metrics help detect gaps between policy and reality:

- Percentage of sensitive accounts enrolled in phishing-resistant methods.
- Percentage of required login points and APIs enforcing MFA.
- Count of accounts still using SMS, email, or weak fallback methods.
- Counts of anomalous logins, brute-force attempts, MFA fatigue prompts, and refresh token reuse.
- Mean time from lost-device report to factor and session revocation.
- Percentage of accounts with valid backup factors and tested recovery.
- Count of expired, shared, ownerless, or purposeless API keys or certificates.
- Count of overdue or ownerless policy exceptions.

Do not optimize metrics by forcing users through rushed enrollment or weakening verification steps. Track completion rates, false lockout rates, support turnaround times, and recovery incidents to balance security with usability.

## 12. Common Mistakes

**Enabling MFA while leaving recovery weak.** Attackers bypass MFA by taking over email, social-engineering support, or exploiting security questions. Test the entire lifecycle and protect recovery channels proportionally.

**Treating all MFA as equal.** OTPs and pushes can be relayed or abused; phishing-resistant methods bind strongly to the service. Policies must differentiate assurance levels.

**Forgetting privileged and machine accounts.** Some accounts never log in via a UI yet hold broad privileges in cloud, CI/CD, or APIs. Include them in identity inventories and lifecycle management.

**Not revoking sessions after incidents.** Changing a password does not necessarily invalidate issued tokens. Response procedures must cover sessions, refresh tokens, API keys, certificates, and federation links.

**Relying blindly on an SSO provider.** SSO reduces password sprawl and centralizes policies, yet misconfiguration or compromised IdP admin accounts can affect many applications. Protect IdP administration, monitor config changes, and test emergency procedures.

## 13. Implementation Checklist

- [ ] User, privileged, vendor, and workload identities are inventoried.
- [ ] Each identity group has a minimum authentication level tied to compromise impact.
- [ ] Privileged accounts use appropriate phishing-resistant methods.
- [ ] Factor enrollment, replacement, removal, and recovery require strong evidence.
- [ ] Passwords use dedicated hashing; logins enforce throttling and monitoring.
- [ ] Sessions, cookies, access tokens, and refresh tokens are protected and revocable.
- [ ] APIs and workloads have distinct identities, least privilege, and lifecycle-managed credentials.
- [ ] SSO federation validates issuer, audience, signature, expiration, and anti-forgery parameters.
- [ ] Logs exclude authentication secrets and trace critical events.
- [ ] Phishing, recovery, lost device, revocation, and emergency account scenarios are tested.
- [ ] Exceptions have an accountable owner, reason, compensating controls, and expiration date.

## 14. Applied Exercise

A company operates a cloud admin portal, a customer management app, and a deployment pipeline. Employees use passwords plus OTP codes; administrators can recover accounts via email; the pipeline uses a single static API key shared across multiple projects.

Create a hardening plan following these steps:

1. List identities, login points, and resources affected if credentials are compromised.
2. Select minimum authentication methods for employees, administrators, and workloads; explain why assurance levels differ.
3. Redesign MFA enrollment, recovery, and revocation when a device is lost.
4. Propose how to replace the shared API key with workload identities or per-project keys with scope and expiration.
5. Write at least five test cases covering phishing, weak recovery, replayed tokens, and session revocation.
6. Choose metrics to verify post-deployment that identity-based attack paths have narrowed.

A strong plan explains both how controls operate and what evidence proves effectiveness. Explicitly state assumptions, owners, dependent systems, and incident response timelines.

## Conclusion

Strong authentication is a set of controls spanning the entire identity lifecycle. Prioritize phishing-resistant methods for sensitive accounts, protect passwords and sessions where still in use, tightly control enrollment and recovery, and manage machine identities as part of the attack surface. When primary flows, fallback flows, and revocation procedures are all tested, organizations significantly reduce the chance of an attacker turning an exposed credential into persistent access.
