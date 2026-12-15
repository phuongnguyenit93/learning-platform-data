# Evaluating passwordless authentication

## 1. What is passwordless and what needs to be evaluated?

**Passwordless authentication** is a way of authenticating users without requiring them to enter a password shared with the server at every sign-in. Instead, the system can rely on cryptographic keys in an authenticator, on-device confirmation, certificates, single-use sign-in links, or another account-bound method.

Passwordless is not a single protocol, nor does it automatically mean **phishing-resistant**, **MFA**, or high assurance. An email sign-in link needs no password yet still depends on mailbox security; an SMS OTP is also passwordless yet can be phished or relayed. Conversely, WebAuthn/passkeys bind to the relying party and origin, offering strong phishing resistance when the verifier is implemented properly.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, evaluating passwordless must cover the entire identity lifecycle: enrollment, credentials, authentication, sessions/tokens, IdP linking, device replacement, and recovery. The goal is selecting methods matching risk, accessibility, UX, and operational capacity while defending against phishing, replay, and login abuse.

After this lesson, learners can:

- Distinguish passwordless from MFA and phishing-resistant authentication.
- Evaluate methods such as passkeys, magic links, OTPs, push, and certificates.
- Identify trust boundaries across registration, login, key syncing, and recovery.
- Compare security, user experience, compatibility, and operational costs.
- Plan a passwordless transition with safe fallbacks and recovery.
- Define metrics measuring rollout quality rather than simply counting enrolled passkeys.

## 2. Passwordless is not an assurance level

At least three concepts must stay separate:

| Concept | Question | Example |
| --- | --- | --- |
| **Passwordless** | Must the user enter a password to authenticate? | Passkey, magic link, email OTP, client certificate |
| **MFA** | Did the flow verify independent factors per policy? | On-device key + local PIN/biometric user verification, if requirements are met |
| **Phishing-resistant** | Is proof bound to the exact relying party/origin so it cannot easily be relayed to a spoofed site? | WebAuthn/FIDO2 verified properly for origin and RP ID |

A method can be passwordless without being phishing-resistant. A method can be phishing-resistant while whether it qualifies as MFA or a given assurance tier depends on the ceremony, authenticator type, user verification, enrollment, and applicable standards.

For example:

- **Email magic link:** the user clicks a link to sign in without typing a password. An attacker controlling the mailbox or intercepting/forwarding the link can hijack the flow.
- **SMS OTP:** needs no password, yet codes can be phished into spoofed sites, relayed, or intercepted via SIM swap.
- **Passkey:** uses cryptographic keys bound to the relying party. With proper WebAuthn checks, assertions bind to challenge and origin, giving much stronger phishing resistance than OTPs.
- **Client certificate:** authenticates a device or workload via proof of possession of a private key; does not automatically prove human identity or resource authorization.

Therefore, the evaluation question is not merely "did we remove passwords?", but **"what proof is verified, who and which recipient is it bound to, at what trust level, and is the recovery path weaker?"**

## 3. Common passwordless methods

| Method | Proof verified | Strengths | Risks / limits |
| --- | --- | --- | --- |
| **Passkey/WebAuthn** | Signature over challenge using registered key; checks RP ID, origin, and authenticator flags | Origin-bound phishing resistance; no shared secret sent to server; strong UX | Needs platform support, sync or device migration; recovery and enrollment must stay secure |
| **FIDO2 security key** | Signature from physical security key | Dedicated hardware often suited to high-risk accounts; phishing-resistant | Device loss, distribution cost, spare keys, and compatibility |
| **Email magic link** | Random token/link sent to mailbox | Simple rollout, low friction, no password needed | Relies on email; forwarded links, log/Referer leaks, mailbox phishing, delays, and deliverability |
| **Email OTP** | Short code sent via email | Easy to use across devices separate from email | Codes easily phished/relayed; email takeover yields login |
| **SMS/voice OTP** | Code sent to phone number | Ubiquitous, requires no separate app | SIM swap, number porting, interception/relay, carrier and coverage dependency |
| **Push approval** | User approves on a registered device | Fast UX, can show context | MFA fatigue, accidental approvals, push relay, compromised device; not phishing-resistant by default |
| **Client certificate/mTLS** | Proof of possession of private key tied to certificate | Fits service-to-service or managed devices | PKI, provisioning, rotation, revocation; doesn't necessarily identify human users |
| **Device-bound key / platform authenticator** | Signature from key tied to device or secure enclave | Can limit key copying | Device loss/failure, platform lock-in, needs replacement workflow |

This table compares typical characteristics rather than assigning AAL levels automatically. Configuration, protocols, verifiers, policies, and recovery can alter actual assurance.

## 4. Passkeys and WebAuthn: core evaluation criteria

Passkeys are credentials built on public/private key pairs. The relying party stores the public key and credential metadata; the authenticator keeps the private key. At sign-in, the server issues a challenge, the authenticator signs relevant data, and the server verifies the response.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / OS
    participant A as Authenticator
    participant S as Relying Party Server
    U->>S: Start sign-in
    S-->>B: Challenge and RP details
    B->>A: Request authentication
    A-->>U: User verification / consent if required
    A-->>B: Signed assertion
    B->>S: Assertion
    S->>S: Verify challenge, origin, RP ID, signature, UP/UV
    S-->>B: Result and session if policy passes
~~~

Mandatory verification criteria:

1. **Challenge:** server-generated randomness, expiring, flow-bound, and accepted strictly once.
2. **Origin:** server confirms client data origin is in an allowlist. Never trust an origin claimed in another client field.
3. **RP ID:** verify the RP ID hash matches the expected relying party.
4. **Signature:** verify with the registered public key for that credential, checking algorithm and signed payload.
5. **User Presence (UP):** proof of user presence/interaction when required by policy.
6. **User Verification (UV):** proof that the authenticator verified the user locally per configuration; never infer from UI popups or client claims.
7. **Credential binding:** credential was bound to the exact principal via an authenticated enrollment flow.
8. **Credential state:** handle revoked, deleted, replaced, or uncontrolled credentials properly.
9. **Backup/sync policy:** understand how keys may be synced, backed up, or used across devices.

**Never simply decode the response and trust it.** The server must validate all required WebAuthn fields. Verifying signatures while skipping challenge, origin, or RP ID strips critical protocol guarantees.

### 4.1. Synced vs. device-bound passkeys

The two key-management approaches bring different trade-offs:

| Property | Syncable passkeys | Device-bound credentials |
| --- | --- | --- |
| Multi-device usability | Seamless when ecosystem supports syncing | Usually requires enrolling credentials per device |
| Recoverability on device loss | Recoverable via sync account per provider policy | Needs a backup authenticator or separate recovery flow |
| Trust boundary | Includes vendor and sync account | Focused on the key-holding device/hardware |
| Key control | Depends on sync implementation, encryption, and sync account security | Can prevent key export if platform supports it |
| Best fit | Consumers needing convenience across devices | Managed-device environments or strict hardware-key mandates |

Never assume "synced" means insecure or "device-bound" means unbreakable. Assess the key-protection model, vendor account recovery, endpoints, and assurance needs. If policy mandates non-exportable hardware keys, verify technical evidence and standards rather than relying on the "passkey" label.

### 4.2. Attestation and privacy

WebAuthn can include attestation in certain configurations to help relying parties inspect authenticator provenance or type. Attestation helps in managed environments, yet carries privacy implications and cross-device user correlation risks. Require and retain attestation only with clear justification; specify accepted attestation types, trust anchors, metadata updates, and fallback handling when attestation is absent.

## 5. Evaluating magic links and OTPs

Magic links and OTPs are easy-to-deploy passwordless methods, but generally provide lower phishing assurance than passkeys.

### 5.1. Magic links

A magic link should carry a strong random token bound to account, purpose, flow, and expiration. The server should store a token verifier/hash rather than the raw bearer value where design allows, consume tokens once, and revoke older links as needed.

Risks:

- Mailbox compromise or access on an untrusted device.
- Links forwarded to others.
- Tokens appearing in logs, browser history, analytics, or `Referer` headers.
- Email security scanners automatically opening links and burning tokens.
- Tokens sent to wrong redirect URIs or redeemed across flows.
- Users opening links on another device, complicating session binding and UX.

Mitigations include short TTLs, single-use tokens, flow binding, blocking token leakage to third parties, stripping external resources on callback pages, and careful email-scanner handling. Never let a bare "GET link open" perform sensitive actions without confirmation/extra controls.

### 5.2. Email/SMS OTPs

OTP codes need adequate entropy, TTLs, attempt caps, resend caps, and replay protection. Servers must bind codes to the exact principal, flow, and purpose. Short codes have a finite guessing space, making rate limiting mandatory.

Email or SMS OTPs **do not resist origin phishing**. Users can enter codes into fake sites while attackers relay them before expiration. SMS also relies on phone-number and carrier security. If OTP serves as a fallback, remember that the backup path can become the account's weakest link.

## 6. Push authentication and on-device confirmation

Push approval sends a request to a registered app where the user accepts or denies it. This is convenient, yet you must distinguish "tapped approve" from "verified the right transaction."

Evaluation questions:

- Which sign-in flow and challenge is the push bound to?
- What context does the user see: approximate location, device, app, time, or action?
- Is there number matching or confirming a value from the login screen?
- How does the server cap push count, stop spam, and handle duplicate approvals?
- Can it be relayed via a compromised device or abused via push fatigue?
- Is the approval response signed or bound to a registered device/key?

Number matching helps users connect the login screen to the device prompt, cutting accidental taps. However, it does not provide strict origin binding like WebAuthn and must not be sold as absolute phishing protection.

## 7. Certificates and device keys

In enterprise or service-to-service settings, passwordless can rely on certificates and private keys:

- **mTLS:** both sides verify certificates during the TLS handshake; verifiers inspect chain, validity, key usage, subject/SAN, and proof of possession.
- **Client certificates:** browsers or devices use a private key to authenticate to a server.
- **Workload identity:** workloads obtain short-lived credentials from an issuer to authenticate to peer services.

Benefits include removing interactive passwords and automating credential lifecycles. In exchange, organizations must run a PKI or workload identity issuer and manage private keys, rotation, revocation, trust anchors, inventory, and lost-device response.

A valid certificate **does not automatically grant authorization**. The server must map the verified identity to a principal and enforce authorization. Also distinguish device/service identity from the human operator at the keyboard.

## 8. Passwordless evaluation matrix

Never select a method simply for a quick demo or fewer password prompts. Evaluate candidates against product needs with a structured matrix:

| Criterion | Evaluation question | Evidence or measurement |
| --- | --- | --- |
| **Phishing resistance** | Is proof bound to the exact relying party/origin? | Spoofed-site tests, OTP relay tests, wrong origin/RP ID tests |
| **Replay resistance** | Can tokens/challenges be reused? | Attempt resubmitting consumed assertions, OTPs, magic links |
| **Authenticator binding** | Are credentials bound to the right principal? | Inspect enrollment, account linking, credential swaps |
| **Key protection** | How are private keys stored, exported, or synced? | Platform docs, policies, attestation where appropriate |
| **User verification** | Does the authenticator verify the user per policy? | UP/UV flags and verifier results |
| **Recovery** | How do users recover when losing a device? | Threat model and takeover tests via recovery |
| **Cross-device UX** | Is signing in from a new device clear and safe? | Completion rate, errors, duration, support load |
| **Compatibility** | Which browsers, OSes, devices, and enterprise environments work? | Real device matrix, fallback paths |
| **Privacy** | What attestation, telemetry, or personal data is collected? | Data inventory, retention, access controls |
| **Operations** | Can enrollment, revocation, rotation, and support be operated? | Procedures, audits, SLAs, support cost |
| **Accessibility** | Can users use accessible alternatives? | Testing with assistive tech and device-loss scenarios |
| **Assurance/compliance** | Which standards/policies do the method and flow satisfy? | Mapping to standard revisions and audit evidence |

Internal scoring (e.g., 1–5) can help compare options if scores and weights are clearly defined. Never turn an internal composite score into a formal AAL/IAL claim; assurance tiers must be evaluated against the governing standards.

## 9. Threat model: passwordless can still be attacked

| Threat | Example | Control |
| --- | --- | --- |
| **Phishing** | Fake site captures OTP or relays magic link | Use WebAuthn/passkeys where phishing resistance is needed; domain/origin checks |
| **Replay** | Reusing links, OTPs, or challenge responses | Random tokens, TTL, single-use, challenge binding, and verifier checks |
| **Mailbox takeover** | Attacker controls mailbox receiving magic links | Don't assume email is strong by default; protect recovery mailbox, step-up |
| **SIM swap** | Hijacking phone number receiving OTPs | Limit SMS for high-risk actions; provide stronger alternatives |
| **Push fatigue** | Spamming approval prompts until user taps yes | Rate limits, number matching, context, reporting, and flow locks |
| **Enrollment takeover** | Session-hijacking attacker adds their own passkey | Re-authentication, step-up, alerts to prior channels, and auditing |
| **Sync account takeover** | Passkey sync account is compromised | Evaluate sync account protection, vendor MFA, and recovery |
| **Lost/stolen device** | Key-holding device goes missing | Revoke credentials, securely enroll new device, manage sessions |
| **Recovery bypass** | Weak email reset bypasses strong passkeys | Assurance-matched recovery, attempt limits, reviews, and alerts |
| **Session hijacking** | Cookies/tokens stolen post-passwordless login | Secure sessions, TTLs, rotation, revocation, and step-up |
| **Cross-account linking** | Merging two accounts merely on matching email | Link via `issuer+subject` and authenticated verification of the existing account |
| **Verifier implementation bug** | Skipping origin/challenge checks or bad signature verification | Protocol tests, standard libraries, verifier audits |

Passwordless eliminates certain risks around password reuse and password databases, **but does not eliminate phishing, account takeover, session theft, or recovery abuse**. Threat models must span from credential creation through deletion or recovery.

## 10. Designing enrollment, recovery, and lifecycle

This area often determines the real-world security of passwordless.

### 10.1. Enrollment

When adding a new passkey or authenticator:

1. Resolve the principal from a verified session.
2. Require appropriate re-authentication/step-up before sensitive changes.
3. Generate a registration challenge bound to the exact flow.
4. Validate the WebAuthn response for RP ID, origin, challenge, and attestation if policy mandates.
5. Store public key/credential metadata securely; never store authenticator private keys.
6. Write audits, notify of changes, and let users inspect/revoke credentials.
7. Prevent stale sessions or weak recovery flows from attaching authenticators outside policy.

### 10.2. Recovery and backup devices

Users can lose phones, security keys, or access to sync accounts. Decide upfront:

- Can users register multiple passkeys/backup keys?
- Are recovery codes offered? If so, do they have sufficient entropy, secure storage, and single-use consumption?
- Are there identity-proofing or manual support flows for high-risk accounts?
- Are notifications sent to registered channels before swapping credentials?
- On recovery success, which old sessions/tokens/credentials must be revoked?
- Can users recover without falling back to a significantly weaker channel?

Never leave email magic links as the sole recovery path for passkey-protected accounts without evaluating email security. If a weaker fallback exists, pair it with commensurate privilege limits, waiting periods, alerts, and extra verification.

### 10.3. Revocation and replacement

Credentials need a clear lifecycle: created, active, suspended, revoked, deleted, and replaced. Users should be able to view registered authenticators appropriately, see last-used timestamps if available, and report loss. The server must be able to revoke related sessions/tokens whenever credential compromise is detected.

## 11. Transitioning from passwords to passwordless

Do not drop passwords across an entire product overnight without understanding user behavior and system dependencies. A phased roadmap might look like:

~~~mermaid
flowchart TD
    A[Assess users, devices, and threat model] --> B[Choose methods and policies]
    B --> C[Pilot: opt-in passkey enrollment]
    C --> D[Measure enrollment, sign-in, and recovery]
    D --> E{Results satisfactory?}
    E -- Not yet --> F[Fix UX, compatibility, support, and policy]
    F --> C
    E -- Yes --> G[Expand by user cohort]
    G --> H[Controlled step-up or password fallback]
    H --> I[Gradually reduce password reliance]
    I --> J[Re-evaluate recovery, incidents, and operations]
~~~

### 11.1. Practical phases

**Phase 1 — Baseline:** measure login failure rates, password resets, credential stuffing, support tickets, and device distribution. Identify privileged accounts and high-risk operations.

**Phase 2 — Pilot:** let a target cohort enroll passkeys while keeping existing methods during evaluation. Test browsers/OSes, syncing, new devices, roaming authenticators, and recovery.

**Phase 3 — Expansion:** refine enrollment guidance, detect existing credentials, support multiple authenticators, and issue clear alerts. Segment by user needs rather than assuming everyone owns identical hardware.

**Phase 4 — Reducing password dependency:** once coverage, support, and recovery mature, require passwordless for specific groups/actions, tighten password fallback, or retire passwords where policy permits.

**Phase 5 — Operations:** track takeovers, lost devices, credential revocations, sync/recovery incidents, and platform shifts. Keep rollback or controlled backup procedures ready.

### 11.2. Fallbacks require the same threat-model rigor

A passkey flow is undermined if "Try another way" sends users to unprotected SMS OTPs or email resets. Fallbacks do not need identical UX or mechanisms, yet the permissions they grant must match their evidence and risk.

When an alternative method provides lower assurance, restrict actions, require extra checks, apply cooldowns, alert prior channels, or invoke manual review. Never silently elevate authentication state merely because a stronger method was temporarily unavailable.

## 12. Evaluating user experience and accessibility

Passwordless can lower friction, yet can challenge users who lack compatible devices, use shared workstations, own no personal smartphone, or rely on assistive technology.

Verify:

- **Discoverability:** can users find their passkeys on the current device?
- **Cross-device sign-in:** are platform QR/Bluetooth or cross-device flows supported? Do users understand which website they are authenticating to?
- **Roaming security keys:** are physical keys supported for specialized environments or shared machines?
- **Shared devices:** never cache personal credentials uncontrollably on public machines; guide proper logout and credential cleanup.
- **Accessibility:** do biometric prompts, PINs, physical keys, and dialogs work with assistive technologies?
- **Account recovery:** do users who lose devices have understandable, secure, and accessible recovery paths?
- **Localization:** are error messages, enrollment prompts, and domain names clear in the user's language?
- **Support:** do support teams follow verification workflows without asking users to read out private keys, OTPs, or recovery secrets?

Never force users to share devices or biometrics. Provide accessible alternatives with commensurate protections that do not open exploitable bypasses.

## 13. Metrics for evaluating passwordless rollouts

Counting how many users "enabled passkeys" does not show whether a rollout succeeded or improved security. Measure multiple metric groups:

| Group | Suggested metrics | Question answered |
| --- | --- | --- |
| **Adoption** | Share of accounts with passwordless credentials; credentials per user | How far has enrollment progressed? |
| **Usage** | Share of logins using passkeys; fallback rate to password/OTP | Which methods are users actually using? |
| **Success** | Sign-in completion rate, assertion failures, challenge timeout rate | Does the flow run reliably? |
| **Friction** | Sign-in time, step count, retries, enrollment drop-offs | Did UX improve? |
| **Recovery** | Recovery rate, resolution time, manual support cases | Does device loss cause lockouts or bypasses? |
| **Security** | Phishing, credential stuffing, account takeover, replay, and session theft | Did risk actually decrease? |
| **Operations** | Support cost, revocations, device replacements, incidents, and SLAs | Can the organization sustain operations? |
| **Accessibility/coverage** | Share of users needing fallback, unsupported device cohorts | Is any group locked out of the service? |

Define denominators, scopes, and instrumentation clearly for every metric. For instance, passkey sign-in success among **started attempts** differs from the share of accounts holding a passkey. Also separate user-canceled prompts from server errors or invalid credentials.

## 14. Decision framework for choosing methods

A practical selection guide:

| Context | Direction to consider | Critical conditions |
| --- | --- | --- |
| Broad consumer app, many devices | Multi-platform, syncable passkeys | Sync-account recovery, new devices, fallbacks, and support |
| Privileged/admin accounts | Passkeys or security keys with strict policy; consider spare keys | Controlled enrollment, step-up, revocation, auditing, and strict recovery |
| Managed corporate workstations | Platform authenticators, security keys, or certificates | Device management, PKI, rotation, offboarding |
| Service-to-service | Workload identity, mTLS, or short-lived tokens | Protected private keys, audience, TTL, rotation, and trust anchors |
| Fast sign-in, low-risk service | Scoped magic links or suitable lightweight method | Mailbox protection, TTL, single-use, bar from sensitive tasks if insufficient |
| Users without passkey support | Policy-accepted alternative methods | Prevent weak fallbacks from becoming bypasses |
| Financial/sensitive operations | Phishing-resistant methods, freshness, and proper transaction confirmation | Authorization, risk engine, and independent transaction controls |

No single method fits every product. Choose based on **threat model, assurance needs, device landscape, recoverability, privacy, and support cost**.

## 15. Passwordless review checklist

| Question | Sign of solid design |
| --- | --- |
| Is the method genuinely passwordless? | No password required in that flow; factors and proof are clearly specified |
| Is it phishing-resistant? | Bound to relying party/origin and verified properly server-side |
| Is it replay-resistant? | Challenges/tokens have entropy, TTL, binding, and consumption rules |
| Are credentials bound to the right principal? | Enrollment requires an authenticated session and proper verification |
| Are UP and UV distinguished? | Server checks flags per policy rather than inferring from UI |
| Are keys syncable/exportable? | Key properties are understood and match assurance requirements |
| Does recovery create a weak bypass? | Recovery threat-modeled, privilege-scoped, step-up enforced, and audited |
| Are multiple authenticators or spares supported? | Clear flows for adding, revoking, and replacing |
| Are sessions/tokens protected? | Proper TTL, rotation, revocation, audience/scope, and storage |
| Are multiple devices and browsers supported? | Tested in practice with controlled fallbacks |
| Is privacy protected? | Minimal attestation and telemetry, clear retention and access policies |
| Is it accessible? | Safe accessible alternatives tested with users |
| Are operational metrics tracked? | Measures adoption, success, fallback, recovery, takeovers, and support |
| Was the threat model tested? | Phishing, replay, sync takeover, enrollment, recovery, and session theft |

### Self-check scenarios

**Scenario 1:** An app sends email magic links and removes its password form. Can it be called passwordless? Yes. Can it be declared phishing-resistant? No. Mailbox access and link-token security remain core risks.

**Scenario 2:** Users have passkeys, yet at sign-in the server skips verifying origin and challenge. Does the flow preserve expected WebAuthn guarantees? No. The verifier must enforce full protocol bindings.

**Scenario 3:** A user loses their device, completes SMS recovery, and receives a session with privileges equal to a security-key login. Is that a safe default? No. Evaluate recovery assurance and enforce risk-based limits/step-up.

**Scenario 4:** An organization mandates employee passkeys and measures only enrollment rate. Is that enough to evaluate the rollout? No. Also measure usage, sign-in success, fallbacks, recovery, takeovers, support load, and compatibility.

**Scenario 5:** A valid client certificate is used in mTLS. Can we conclude the human end user authenticated with MFA? No. The certificate may authenticate a workload or device; check identity binding and human ceremony if any.

## 16. Key takeaways

**Passwordless is a login design approach, not an automatic security guarantee.** Properly verified passkeys/WebAuthn deliver phishing resistance by binding to the relying party and challenge; magic links, email/SMS OTPs, and push carry distinct risks around relay, channel takeover, and abuse. Certificates suit devices/workloads when PKI and key lifecycles are managed properly.

A complete evaluation covers **enrollment -> authentication -> session/token -> recovery -> revocation**, alongside UX, accessibility, privacy, and operations. Measure success by actual usage, completion rates, fallback rates, recovery outcomes, and security incidents—not just the number of accounts with passwordless enabled.
