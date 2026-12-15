# MFA enrollment

MFA enrollment is the process of registering and binding one or more additional authentication factors to a user or workload identity. This is the point where the system decides which factors will be trusted in subsequent logins, so the registration workflow directly governs the security of the entire MFA mechanism.

In identity attack surface management, MFA enrollment must be viewed as a set of sensitive entry points and actions: initiating registration, verifying the factor, activating, adding a second factor, replacing a device, changing a phone number, removing a factor, issuing recovery codes, and restoring access. If an actor can add their own factor to an account after passing only a weak authentication step, MFA is effectively bypassed even though the system still shows MFA as enabled.

The objective is to ensure factors bind accurately to the account owner, protect registration secrets, verify factor possession, control modifications, and provide recovery workflows with equivalent assurance. The inventory must describe endpoints, identity flows, factor types, activation conditions, required privileges, dependencies, and monitoring events.

## 1. What is MFA enrollment?

Multi-Factor Authentication (MFA) requires users to prove identity using at least two factors from distinct categories, typically something the user knows, something the user has, or a biometric characteristic. MFA enrollment is the process of setting up and attaching an authentication factor to an account or identity.

Actions typically within the enrollment lifecycle:

- Initiating MFA setup after login or during onboarding.
- Selecting a factor type supported by the organization.
- Generating registration data, such as a TOTP secret, passkey challenge, or push registration request.
- Verifying that the user controls the factor via a valid proof.
- Binding the credential to the exact account, tenant, and authenticator.
- Activating the factor and updating login policies.
- Adding, replacing, renaming, or removing registered factors.
- Generating and using recovery codes or backup methods.
- Revoking factors when a device is lost, personnel depart, or compromise is suspected.

Enrollment does not end at scanning a QR code or clicking "Enable MFA." The system must verify the factor is configured, store state securely, notify the account owner, and govern subsequent changes. A factor should only be marked active after completing proof of verification appropriate to the authenticator type.

## 2. Why is enrollment a critical part of the identity attack surface?

MFA is often treated as a login protection layer, yet the factor registration and modification workflow can become a bypass around that layer. If attackers hijack a weak login session or deceive support staff, they can enroll a factor they control, remove the victim's factor, or alter recovery methods.

Common risk scenarios:

- **Insufficient verification during enrollment:** a password or an old session alone suffices to add a new authenticator.
- **Hijacked session:** attackers use an already-logged-in session to register their own device.
- **MFA fatigue:** users receive repeated push prompts and accidentally approve an unexpected request.
- **Recovery weaker than MFA:** lost-device workflows allow recovery using guessable details or unreliable identity proofing.
- **Unalerted factor modifications:** the account owner is unaware a new factor or phone number was added.
- **Abused helpdesk:** support workflows reset MFA without sufficiently strong identity evidence.
- **Enrollment race conditions:** concurrent registration requests or setup tokens can be reused, bound to the wrong account, or bypass pending state.
- **Exposed secrets:** TOTP seeds, QR codes, recovery codes, or registration tokens appear in logs, telemetry, screenshots, or tickets.

Risk must be evaluated based on an actor's ability to alter the trusted factor set, take over the account post-change, and the scope of systems accessible to that account.

## 3. Factor types and security characteristics

Each method has different enrollment mechanics and risks. Inventories should record authenticator type, verification method, phishing resistance, recovery mechanism, and enforced policy.

| Factor type | Common registration method | Characteristics and risks to consider |
|---|---|---|
| TOTP authenticator app | Server generates shared secret; user adds to app via QR or manual entry; verifies first code | Time-based codes; secret must be protected; susceptible to phishing or cloning if seed leaks |
| Push notification | Device app is registered and bound to account; verified via challenge | Convenient but risks push fatigue; requires context, number matching, or explicit confirmation |
| SMS OTP | Verify phone number via code sent over SMS | Easy to deploy but exposed to SIM swap, message forwarding, and phone hijacking |
| Voice OTP | Call to a verified phone number | Similar risks to SMS and telecom network dependency; unsuitable as a strong option for all accounts |
| FIDO2/WebAuthn security key | Server issues challenge; authenticator creates credential key pair and signs challenge | Phishing-resistant via origin/RP ID binding; requires multi-key management and lost-key workflows |
| Passkey | Create WebAuthn credential on device or synced ecosystem | Can be phishing-resistant; must understand vendor sync and recovery models |
| Smart card/certificate | Issue or bind hardware certificate/credential | Requires PKI lifecycle, issuance, revocation, hardware, and PIN management |
| Recovery code | Generate single-use code set after verifying enrollment | Serves as recovery method; anyone holding codes can regain access, so protect as sensitive secret |

Not all methods carry equivalent assurance. SMS and voice OTP can serve as transition or policy-governed fallback options, but must not be equated with phishing-resistant methods like WebAuthn/passkeys. Allowing weak fallbacks can lower protection across the entire account.

## 4. General enrollment flow

A secure enrollment flow must tie the request to a verified identity, create the credential in a pending state, verify proof of possession, and only then activate it.

```mermaid
flowchart TD
    A[Authenticated user] --> B[Step-up or re-authentication]
    B --> C[Select authenticator type]
    C --> D[Generate registration challenge/secret]
    D --> E[User sets up factor]
    E --> F[Proof of possession]
    F --> G{Valid proof?}
    G -->|No| H[Keep pending or cancel enrollment]
    G -->|Yes| I[Bind credential to account]
    I --> J[Activate and log audit event]
    J --> K[Notify account owner]
    K --> L[Update inventory and MFA status]
```

Critical steps:

1. Identify the exact account, tenant, and requester initiating the change.
2. Require re-authentication or step-up commensurate with the action's sensitivity.
3. Generate a challenge or secret with adequate entropy, bound to the account and short-lived.
4. Display or transmit enrollment material over a protected channel.
5. Verify proof of possession per the authenticator's protocol.
6. Transition the credential from pending to active atomically.
7. Record factor type, credential identifier, and required metadata without logging secrets.
8. Send an independent notification to the account owner regarding the change.

If enrollment fails or expires, pending credentials must be canceled or purged per policy. Never leave an unverified setup secret alive indefinitely or activatable after the original session expires.

## 5. Verifying identity before enrolling factors

Enrollment alters how the account authenticates in the future, so it must verify the requester is authorized to make that change. Merely holding a valid session is not necessarily enough, especially if the session is long-lived or originated from a low-assurance login.

Measures to apply:

- Require password re-entry or verification with an existing factor before adding a new factor.
- Enforce step-up authentication for privileged accounts or high-impact actions.
- Check the recency of authentication and the assurance level of the current session.
- Bind the enrollment transaction to a specific account, session, tenant, authenticator type, and challenge.
- Verify the device or notification channel per organizational policy.
- Apply cooling-off periods or extra verification for high-risk changes, such as adding a recovery phone number or deleting the last factor.
- Require a dedicated proofing workflow when a user loses all existing factors.

Do not rely on easily discoverable personal details like date of birth, address, or security questions as the sole proof to reset MFA. Such information can often be known, guessed, or gathered from other sources.

### Enrollment during onboarding

For new accounts, organizations must verify identity before or during provisioning at an appropriate assurance level. Sending an invitation to a corporate email does not automatically prove the person opening it is the intended employee if the mailbox or invitation token is compromised.

Invitation tokens must have high entropy, limited lifetimes, be single-use, and bind to the account and purpose. If onboarding mandates MFA setup before granting access to sensitive systems, verify no alternative route or API allows bypassing the mandatory enrollment state.

## 6. TOTP enrollment and protecting shared secrets

TOTP generates one-time codes from a shared secret and current time. During enrollment, the server creates a secret for an account, delivers provisioning info to the authenticator app, and asks the user to enter a code proving successful setup.

Basic flow:

1. User completes re-authentication.
2. Server generates a random secret and creates a pending record bound to the account.
3. Server displays QR/provisioning URI over a protected session.
4. User scans the QR code using an authenticator app.
5. User enters the current code generated by the app.
6. Server verifies the code within the configured time window.
7. If valid, server activates the TOTP factor and notifies the user.

The shared secret is a long-term secret. If exposed, an actor can generate valid codes for as long as the secret remains active. Therefore:

- Generate secrets using a cryptographically secure random source.
- Never write secrets or provisioning URIs to application logs, analytics, crash reports, or support tickets.
- Display secrets only within an authenticated, time-limited enrollment flow.
- Protect secrets at rest, such as encrypting with securely managed keys or equivalent safeguards.
- Purge pending secrets when enrollment fails or expires.
- Rate limit code attempts and handle replay per policy.
- Never reuse the same TOTP secret across multiple accounts or users.

QR codes contain provisioning data equivalent to the secret. Screenshots, clipboards, browser extensions, or support tools can expose them; the UI should remind users never to share QR codes or send them through support channels.

## 7. Push enrollment and preventing MFA fatigue

Push enrollment links a device or authenticator app to an account. Depending on the product, the device may generate a key pair or registration token so the server can dispatch challenges to that specific device.

Controls to consider:

- Require re-authentication before linking a new device.
- Verify the registration response using the device's credential rather than relying solely on a displayed code.
- Bind the device to a specific account, tenant, and application identifier.
- Record necessary device metadata such as user-assigned name, registration timestamp, and status; minimize unnecessary privacy data collection.
- Notify the account owner when a new device is linked.
- Allow viewing and revoking registered devices.
- Limit device counts and push request rates per policy.

MFA fatigue occurs when users receive numerous push prompts and may approve one just to stop the notifications. To reduce risk:

- Use number matching or challenges displaying login context where supported by the platform.
- Show sufficient context for users to spot unexpected requests, such as application name or approximate location.
- Rate limit push requests and detect abnormal sequences of rejections or expirations.
- Do not send infinite repeated pushes when the user does not respond.
- Instruct users to deny requests they did not initiate and report incidents.

Push approval should never be a contextless "Allow" button for every login. For high-risk accounts, consider phishing-resistant methods and additional verification requirements.

## 8. WebAuthn, FIDO2, and passkey enrollment

WebAuthn allows websites to register public-key credentials with an authenticator. During enrollment, the server generates a challenge and parameters like RP ID, user handle, and authenticator requirements; the client passes the request to the authenticator; the authenticator creates a credential key pair and returns an attestation/credential response; the server verifies it and stores the public key with needed metadata.

Checks to verify:

- Challenge is randomly generated, single-use, time-limited, and bound to the exact session/account.
- RP ID and origin are accurately configured to the application's domain.
- Server validates origin, RP ID hash, challenge, user presence/user verification flags, and signature per WebAuthn rules.
- Credential ID is bound to the exact user and cannot be mismatched across tenants.
- Private keys are never sent to or stored on the server; the server stores only the public key and credential metadata.
- User verification and authenticator attachment policies match assurance requirements.
- Attestation is requested only when there is a clear device-management rationale; avoid collecting excess attestation data.
- Users can register multiple passkeys or security keys per policy to mitigate single-device loss.

Passkeys may sync across devices depending on the ecosystem. Organizations must understand provider sync and recovery models as well as managed-device policies. Passkeys provide phishing resistance via origin/RP ID binding, yet protecting account recovery and devices remains essential.

## 9. Enrollment APIs and sensitive entry points

Enrollment workflows are often implemented across multiple APIs or endpoints. Every entry point needs an owner, authentication method, authorization rules, limits, and lifecycle states.

| Endpoint group | Example actions | Controls to verify |
|---|---|---|
| Enrollment initiation | Start TOTP/passkey/push registration | Re-authentication, CSRF, rate limits, transaction binding |
| Challenge/secret retrieval | Fetch QR, TOTP provisioning URI, or WebAuthn options | Session/account binding, TTL, no caching, no secret logging |
| Enrollment verification | Verify OTP, assertion, or device response | Single-use challenge, retry limits, protocol validation |
| Factor activation | Transition pending factor to active | Atomic state transition, authorization, audit |
| Factor listing | List registered factors | Account owner or authorized admin only; never expose secrets |
| Factor rename | Rename device/factor | Appropriate re-auth, audit, and no change to credential identity |
| Factor removal | Delete or revoke factor | Step-up, disallow removing last factor outside recovery flow |
| Recovery code generation | Generate new recovery code set | Step-up, invalidate old set, single-time display |
| Phone/email change | Change OTP or recovery channel | Verify new channel and protect identity modifications |
| Helpdesk reset | Support agent resets MFA | Proofing, separation of duties, approval, and audit |

An API like `POST /mfa/enroll/verify` can be a more critical entry point than the MFA settings page because it determines which credential becomes active. Inspect both backend APIs and the UI; hiding a button in the UI does not replace server-side authorization.

## 10. Designing an MFA enrollment inventory

The inventory should describe each flow and entry point without storing authenticator secrets.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identification | Enrollment flow ID, endpoint ID, application ID | Link to applications and APIs |
| Factor type | TOTP, push, SMS, WebAuthn, passkey, smart card | Identify supported methods |
| Initiation | Initiation endpoint, session requirement, step-up rule | Define who can start |
| Verification | Challenge type, proof method, retry/TTL policy | Define how factors are proven |
| Binding | Account, tenant, device/credential ID | Define whom the credential binds to |
| Activation | Pending/active/revoked state, activation condition | Track lifecycle state |
| Recovery | Recovery codes, helpdesk, alternate factor, proofing | Assess recovery paths |
| Change controls | Add/remove/replace, re-auth, notification, cooling-off | Protect factor modifications |
| Exposure | Internet, internal, admin, partner | Determine reachability |
| Ownership | IAM owner, application owner, support owner | Assign accountability |
| Monitoring | Event types, alerts, audit destination | Monitor anomalies |
| Evidence | Source, observed_at, review date, policy reference | Traceability and freshness assessment |

Example enrollment flow record:

```yaml
enrollment_flow_id: workforce-webauthn-enrollment
application: workforce-identity-portal
factor_type: webauthn_passkey
endpoints:
  initiate: /api/v1/mfa/webauthn/options
  verify: /api/v1/mfa/webauthn/verify
  remove: /api/v1/mfa/factors/{credentialId}
exposure: internet
preconditions:
  authenticated_session: required
  recent_reauthentication: required
challenge_policy:
  single_use: true
  ttl_seconds: 300
binding:
  account_and_tenant: enforced
  credential_state: pending_then_active
change_controls:
  notify_account_owner: true
  audit_event: required
recovery:
  helpdesk_proofing: approved_process
owner: identity-platform
lifecycle_status: active
```

Values are illustrative only. The inventory must never contain TOTP secrets, private keys, raw recovery codes, session cookies, access tokens, or QR provisioning URIs. Store only metadata and references to credential management systems if needed.

## 11. Recovery codes and fallback methods

Recovery codes let users regain access when they lose an authenticator or cannot use their primary factor. They are part of the attack surface because anyone holding a valid code can bypass the MFA step under recovery policy.

Design considerations:

- Generate codes using a cryptographically secure RNG with adequate entropy.
- Make each code single-use and invalidate it after redemption.
- Store secure verifiers/hashes rather than readable raw codes.
- Display the code set only upon creation; instruct users to store it safely.
- When generating a new set, invalidate the old set within a consistent transaction.
- Require strong authentication before generating or rotating codes.
- Notify the account owner when recovery codes are generated or used.
- Rate limit attempts and alert on repeated failures.

Recovery workflows must not permit creating a new factor solely via email or SMS if those channels have lower assurance than the factor protecting the account. When manual verification is required, enforce dedicated proofing workflows, approvers, evidence, auditing, and anti-social-engineering controls.

## 12. Modifying, replacing, and removing factors

Adding or removing factors directly alters account takeover feasibility. These operations must be treated as sensitive actions and protected accordingly.

Principles:

- Require step-up or re-authentication before adding, replacing, or removing factors.
- Notify via previously registered channels when new factors are added or recovery channels change.
- Disallow removing the last factor if the account still requires MFA, except through an approved recovery workflow.
- When replacing a device, verify an existing factor or use recovery proofing with appropriate trustworthiness.
- Apply cooling-off periods or extra verification for privileged accounts and high-risk modifications.
- Revoke lost or suspected compromised credentials and update state immediately.
- Consider revoking sessions/refresh tokens or requiring re-login after sensitive changes.
- Write audit events for both successful and failed requests.

Removing a factor must never silently weaken the account's MFA policy. If a user removes their last passkey, the system must require a replacement method or transition to a controlled recovery flow.

## 13. Helpdesk and MFA reset workflows

Helpdesks frequently assist users who lost devices or cannot log in. If the reset workflow is weaker than initial enrollment, support becomes an account takeover bypass.

Controls should include:

- Identity verification workflows grounded in organization-approved evidence, not merely public details or guessable questions.
- Distinguishing user-initiated requests from requests submitted by managers or other departments.
- Confirmation via pre-existing contact channels on file prior to the event when appropriate.
- Separating intake agent and approver roles for privileged or high-value accounts.
- Recording ticket, reason, proofing evidence, executor, approver, and timestamp.
- Granting time-bound, narrow-scope reset permissions limited to a single specific account.
- Directly notifying the account owner after reset or new enrollment.
- Monitoring repeated requests, off-hours requests, and patterns targeting multiple accounts.

Never ask users to send passwords, OTPs, recovery codes, or QR secrets to support personnel. Support personnel do not need secret codes to verify identity or guide setup.

## 14. Trust boundaries in MFA enrollment

Enrollment crosses multiple trust boundaries: user and browser, browser and identity service, identity service and authenticator, application and push/SMS providers, and helpdesk and administrative systems. Each boundary carries different data or proofs.

```mermaid
flowchart LR
    U[User / Browser] -->|Session and re-auth| I[Identity Service]
    I -->|Challenge / provisioning| A[Authenticator]
    A -->|Proof of possession| I
    I -->|Credential metadata| S[(Credential Store)]
    I -->|Audit event| L[Security Logging]
    I -->|Enrollment notification| N[Notification Service]
    H[Helpdesk] -->|Approved recovery request| R[Recovery Workflow]
    R --> I
```

At each boundary, answer:

- How is the sender's identity verified?
- Can challenges or secrets leak via URLs, logs, clipboards, analytics, or support tickets?
- Is data encrypted in transit and at rest?
- Is the credential bound to the exact account, tenant, and transaction?
- Can intermediaries tamper with, replay, or redirect the proof?
- Who is authorized to create, activate, revoke, or reset credentials?
- Are events logged and notified to the account owner?

When using SMS or push providers, understand provider responsibilities, shared data, API credentials, callbacks, and response verification. Receiving a "sent" response from a provider does not prove the user received it or controls the device.

## 15. Common attack paths

An attack path often chains sessions, enrollment workflows, recovery, and account privileges.

```mermaid
flowchart TD
    A[Hijack session or password] --> B[Access MFA management page]
    B --> C[Enrollment lacks step-up]
    C --> D[Add attacker's authenticator]
    D --> E[Re-login with new factor]
    E --> F[Access authorized data or functions]
```

This is a hypothetical analytical chain; each step must be verified in the specific environment. Other scenarios:

- **SIM swap/recovery channel takeover:** phone number is hijacked and used to receive OTPs or reset factors.
- **Helpdesk social engineering:** attacker impersonates an employee and persuades support to reset MFA.
- **TOTP seed exposure:** QR code or provisioning URI is stored in logs or shared screenshots.
- **Push fatigue:** user approves a push request they did not initiate.
- **Recovery code theft:** recovery codes are stored in email, cloud files, or broadly accessible tickets.
- **Pending enrollment reuse:** expired or used challenges can still activate credentials.
- **Concurrent enrollment:** simultaneous state-mutating transactions activate a credential on the wrong account or create inconsistent MFA state.
- **Factor downgrade:** attacker adds a weaker method or deletes the strongest method to leverage a fallback.

When analyzing, document the starting point, prerequisites, required privileges, verified steps, impact, and controls that sever the path. Never infer an entire attack path from a single anomalous enrollment log alone.

## 16. Protecting enrollment transactions and state

Enrollment is a multi-step sequence, requiring explicit state management and challenge replay protection.

A state model may include:

| State | Meaning | Valid transitions |
|---|---|---|
| Not enrolled | No corresponding factor exists | Start enrollment after verifying authorization |
| Pending | Challenge/secret generated but unverified | Verification succeeds or expires/cancels |
| Active | Credential verified and bound | Revoke, replace, or remove per policy |
| Suspended | Paused due to risk or admin action | Reactivate after verification or revoke |
| Revoked | Credential no longer accepted | New enrollment with a new transaction |
| Expired | Challenge or temporary credential expired | Initiate a new transaction |

Technical requirements:

- High-entropy, short-TTL, single-use challenges bound to account/session.
- Server-side state transition validation; never trust client-submitted states.
- Atomic activation to prevent partial states.
- Idempotency or transaction identifiers to handle retries safely.
- Disallow verifying a challenge that has been consumed, revoked, or expired.
- Cap pending transactions per account and purge stale ones.
- Handle concurrency so two requests cannot overwrite or activate unintended credentials.
- Validate CSRF for state-changing actions submitted from browser sessions.

## 17. Logging, auditing, and anomaly detection

MFA enrollment requires clear auditing because factor modifications are high-significance security events. Logs should record essential metadata without storing secrets.

Events to track:

- Enrollment started, verification failed/succeeded, factor activated.
- Factor added, renamed, replaced, suspended, removed, or revoked.
- Recovery codes generated, rotated, or used.
- Recovery phone/email channel changed.
- Helpdesk reset requested, approved, denied, and completed.
- Re-authentication/step-up failed or bypassed.
- Challenge expired, reused, or multiple verification failures.
- Changes to MFA policies or fallback methods.
- First login after adding a new factor.

Useful metadata includes account ID, tenant, factor type, credential reference, non-sensitive session ID, appropriate source context, minimal device metadata, timestamp, result, reason code, approver, and correlation ID.

Never log raw TOTP secrets, QR payloads, OTPs, recovery codes, private keys, session cookies, access tokens, or full assertions. Logs must have restricted access, tamper protection, and policy-compliant retention.

Signals to examine:

- Factor added immediately after logging in from a new device or location.
- Multiple enrollment or recovery failures in a short period.
- Removing a strong factor immediately after adding a weaker one.
- Multiple accounts reset by the same helpdesk operator or same anomalous source.
- Changing recovery phone/email followed immediately by an MFA reset.
- Enrollment challenge reused or verified past expiration.
- Push request spikes or repeated user rejections.
- Privileged accounts adding factors without policy-mandated step-up or approval.

A single signal does not necessarily indicate compromise. Correlate with login risk, device posture, helpdesk events, and post-enrollment activity to set priority.

## 18. Scoped MFA enrollment testing

Testing should use approved test accounts, devices, and synthetic data. The goal is verifying enrollment and factor-modification workflows cannot be bypassed or unexpectedly reused.

A test plan must specify:

- In-scope applications, tenants, environments, and endpoints.
- Factor types tested: TOTP, push, WebAuthn, SMS, or recovery.
- Test accounts, roles, and initial MFA states.
- Permitted operations: initiate, verify, activate, remove, revoke, and recovery.
- Attempt counts, rate limits, TTLs, and connection limits.
- Test data/secrets and evidence storage locations.
- Excluded actions such as resetting real accounts, sending SMS to personal numbers, or altering production policies.
- Points of contact, stop conditions, and test-state restoration procedures.

Test cases may include:

1. Enrollment without a valid session is rejected.
2. Stale sessions or sessions lacking step-up cannot add factors per policy.
3. Invalid, expired, or already-used challenges cannot activate credentials.
4. Pending credentials cannot be used to log in prior to verification.
5. Credentials bind strictly to the right account and tenant.
6. One user cannot delete another account's factor by tampering with request IDs.
7. Removing the last factor requires a replacement method or recovery flow.
8. Recovery codes are single-use and old sets are invalidated upon rotation.
9. Factor changes produce audit events and notifications per policy.
10. Revoking a session or credential invalidates related connections per design.
11. Concurrent requests do not yield faulty MFA states or activate credentials outside transactions.
12. Secrets do not appear in logs, analytics, error messages, or tickets.

Never test by taking over real accounts, requesting out-of-process helpdesk resets, or sending unapproved pushes/SMS. If unauthorized enrollment capability is discovered, stop at the minimum necessary proof and notify the owner.

## 19. Managing MFA lifecycle and changes

MFA enrollment spans the identity lifecycle from onboarding to offboarding.

| Phase | Actions required | Inventory updates needed |
|---|---|---|
| Onboarding | Verify identity, require appropriate factors, and complete enrollment | Factor type, status, policy, and owner |
| Operations | Review factors, devices, recovery methods, and anomalous activity | Last review, device/credential reference, status |
| Device replacement | Verify user, enroll new factor, and revoke old device | Old/new credential relationship and audit |
| Lost device | Use recovery proofing, revoke lost credential, and re-enroll | Incident/recovery reference, factor status |
| Role change | Update MFA requirements for the new privilege tier | Applicable policy and step-up requirements |
| Suspension | Revoke sessions or factors per policy | Suspended/revoked state and reason |
| Offboarding | Revoke factors, sessions, recovery methods, and related permissions | Revoked/retired with timestamp |

When a user moves into a privileged role, policy may mandate stronger methods or multiple backup factors. When personnel leave the organization, account deactivation must cover credentials, sessions, trusted devices, recovery channels, and related integrations.

## 20. Prioritizing risks in MFA enrollment

Prioritize remediation by the ability to alter the factor set, verification assurance, account value, and post-takeover impact.

| Factor | Assessment question |
|---|---|
| Account value | Does the account hold admin privileges, access sensitive data, or control infrastructure? |
| Enrollment proof | Must the requester prove identity with an existing factor or step-up? |
| Factor strength | Is the added method phishing-resistant and compliant with policy? |
| Recovery assurance | Is recovery significantly weaker than active MFA? |
| Transaction binding | Is the challenge bound to account/session and single-use? |
| Change notification | Is the account owner independently notified? |
| Privilege and scope | Can the new factor be used across multiple applications or tenants? |
| Monitoring | Are auditing, alerts, and responders in place? |
| Abuse resistance | Are rate limits, safe lockouts, and anti-social-engineering controls enforced? |

Cases typically requiring high priority:

- Adding a new factor using only a password or stale session.
- Removing a strong factor without re-verification.
- Recovery or helpdesk resets lacking reliable proofing and auditing.
- TOTP secrets or recovery codes logged or exposed outside secure sessions.
- Privileged accounts able to use SMS or weak fallbacks to bypass stronger policy.
- Challenges reusable or attachable to the wrong account.
- Missing alerts when factors or recovery channels change.

## 21. Practical example: detecting weak enrollment for employee accounts

An organization requires employees to enable MFA after logging into the portal. During review, the team discovers the TOTP addition endpoint only checks the session cookie; it does not require re-authentication and does not notify users after activation. Sessions can persist for hours on shared devices.

Team analysis:

| Observation | Risk | Remediation direction |
|---|---|---|
| Enrollment relies solely on current session | Hijacked sessions can enroll attacker-controlled factors | Require appropriate re-auth/step-up prior to enrollment |
| TOTP secret displayed on setup page | Screenshots or client-side logs can expose seeds | Limit display, never log provisioning URIs, and purge pending secrets |
| No notification after adding factor | Account owners struggle to spot unauthorized changes | Send independent notification and audit event |
| No limit on verification attempts | Codes can be guessed repeatedly | Rate limit, retry cap, and alerting |
| Recovery requires only email | Compromised email becomes an MFA bypass | Design recovery proofing with appropriate assurance |

The team creates test accounts, verifies sessions without step-up are rejected, expired challenges cannot activate, secrets do not appear in logs, and notifications are sent after enrollment completes. Post-remediation, the team updates endpoint inventory, factor policies, owners, and helpdesk procedures.

## 22. Common mistakes

- **Treating "MFA enabled" as complete:** failing to audit how factors are registered, replaced, and recovered.
- **Requiring only a password when adding a factor:** ignoring hijacked sessions or stale authentication.
- **Activating before verification:** pending credentials can be used unintentionally.
- **Using recovery weaker than login:** creating a bypass around MFA policies.
- **Treating SMS as equivalent to phishing-resistant methods:** ignoring phone hijacking and fallback downgrades.
- **Trusting contextless push approvals:** increasing MFA fatigue risk.
- **Storing TOTP seeds or recovery codes in logs:** turning telemetry into a secret source.
- **Not binding challenges to account/session:** causing replay or misbinding.
- **Allowing removal of the last factor without a recovery flow:** stripping mandatory protection from the account.
- **Failing to notify on changes:** account owners miss unauthorized enrollments.
- **Helpdesk resets without proofing:** creating a social engineering vulnerability.
- **Failing to revoke old sessions and credentials:** lost devices or compromised accounts retain access.

## 23. MFA enrollment management checklist

- [ ] All factor types and enrollment endpoints are inventoried.
- [ ] Account owner is verified before starting enrollment.
- [ ] Sensitive actions require appropriate re-authentication or step-up.
- [ ] Challenges/secrets have proper entropy, TTL, binding, and single-use state.
- [ ] Credentials activate only after valid proof of possession.
- [ ] TOTP secrets, QR codes, tokens, and recovery codes never appear in logs or tickets.
- [ ] WebAuthn/passkeys verify challenge, origin, RP ID, and credential binding accurately.
- [ ] Push enrollment enforces device controls and MFA fatigue mitigations.
- [ ] Origin, session, CSRF, and authorization are validated on enrollment APIs.
- [ ] Add/remove/replace factor operations enforce step-up, audit, and notification.
- [ ] Recovery codes are single-use, stored securely, and have rotation procedures.
- [ ] Helpdesk resets enforce proofing, approval, separation of duties, and auditing.
- [ ] Challenge replay, concurrent enrollment, and pending states are controlled.
- [ ] Sessions/credentials are revoked on lost device, offboarding, or incidents.
- [ ] Alerts exist for enrollment, factor removal, recovery, and anomalous changes.
- [ ] Testing uses approved test accounts/devices with clear scope and stop conditions.
- [ ] Inventory, policies, and documentation are updated when enrollment flows change.

MFA enrollment is the root of trust for authenticators. When identity is verified, challenges are bound, credentials activate only after valid proof, recovery is protected, and every modification is monitored, organizations can reduce the risk of attackers adding their own factors, downgrading MFA, or taking over accounts via support workflows.
