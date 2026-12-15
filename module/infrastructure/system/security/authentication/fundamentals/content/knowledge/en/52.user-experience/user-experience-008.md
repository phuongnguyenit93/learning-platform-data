# Reducing friction responsibly — Designing convenient yet secure authentication experiences

## 1. What is friction in authentication?

**Friction** is the effort, time, and interruption users endure to complete an action. In authentication, friction can mean typing passwords, fetching a phone for an OTP, waiting for push prompts, verifying emails, solving CAPTCHAs, signing in repeatedly, or recovering an account. Some steps are necessary to protect identity; others stem from poor design, improperly preserved state, or controls applied at the wrong moment.

**Reducing friction responsibly** means removing steps that add no meaningful security assurance while keeping or strengthening verification where risk is genuinely high. For example, a user who signed in with a passkey on a familiar device can continue reading low-sensitivity content without re-entering a password on every screen. When they want to change a recovery email or transfer funds, the system can require re-verification via a passkey with user verification.

Within the **User Experience** chapter of **SECURITY_AUTHENTICATION_FUNDAMENTALS**, this topic connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, account linking, and recovery. Learners must understand that authentication verifies identity, authorization decides permissions, while UX determines whether users can complete those steps smoothly and as intended. Good experiences support defense against phishing, replay, and login abuse without introducing dangerous shortcuts.

**Fewer steps do not automatically mean safer or more usable.** A vague “Approve” button may be fast yet trick users into approving attacker-initiated pushes. A CAPTCHA on every single login annoys users without effectively stopping bots. The goal is placing the right step at the right time with enough clarity for users to make sound decisions.

## 2. Distinguishing necessary friction from unnecessary friction

| Friction type | Example | How to handle |
| --- | --- | --- |
| **Valuable protection** | Step-up before changing MFA or performing a sensitive transaction. | Retain it, explain why, and offer suitable methods. |
| **Needless repetition** | Asking for a password on every page while the session is valid. | Use bounded sessions and clear policy; re-verify only when needed. |
| **Poor design** | OTP expires too quickly, errors fail to state fixes. | Improve timeouts, resends, and error messages. |
| **Lack of accessibility** | MFA requires drag/drop or supports only one sense. | Provide alternative methods with equivalent assurance. |
| **System inconsistency** | One node remembers the device while another constantly prompts for MFA. | Fix session/context consistency and sync policies. |
| **Attacker-exploited friction** | CAPTCHA or lockout easily weaponized to lock victims out. | Evaluate abuse cases, limit via multiple signals, and provide recovery. |

Never strip away friction merely because it reduces conversion. Before removing a step, determine which asset it protects, which threat it prevents, and whether a less obstructive mechanism can achieve equivalent assurance.

## 3. Principles for designing authentication experiences

A well-designed flow generally follows these principles:

1. **Ask only when needed:** avoid re-asking for info or credentials the system can already verify safely.
2. **Progressive assurance:** increase verification as action risk or sensitivity rises.
3. **Clear intent:** state clearly whether the user is signing in, linking accounts, adding a credential, or approving an action.
4. **Predictable behavior:** identical states and policies should produce consistent experiences across devices and services.
5. **Accessible alternatives:** never depend exclusively on a single device, sense, or interaction.
6. **Safe recovery:** when primary methods are lost, provide controlled, understandable recovery paths.
7. **Privacy by design:** do not request unnecessary personal data or device permissions.
8. **Security feedback:** explain errors clearly enough for remediation without exposing info that helps attackers enumerate accounts.
9. **User control:** let users view and manage sessions, devices, credentials, and granted permissions.
10. **Measure outcomes:** measure completion rates, errors, support burden, and security outcomes—not just click counts.

## 4. Risk-based friction model

Not every request needs the same level of verification. Categorize by session assurance, credential, device, behavior, resource, and action consequences:

| Risk/action level | Example | Appropriate UX |
| --- | --- | --- |
| Low | Reading normal content inside a valid session. | Continue session; avoid pointless re-authentication. |
| Medium | Changing a low-sensitivity personal preference. | May ask for explicit confirmation or check session freshness. |
| High | Adding a passkey, changing recovery email, viewing sensitive data. | Step-up with a sufficiently strong factor and explain why. |
| Very high | Changing admin privileges, transferring funds, revoking all credentials. | Strong reauthentication, transaction detail confirmation, and possibly extra approval. |
| Anomalous | Sign-in from risky context, token reuse, or MFA fatigue. | Pause, issue suitable challenge, deny, or route to recovery per policy. |

Risk-based authentication must treat signals like IP, location, device, or time carefully. VPNs, cellular networks, roaming, and shared devices can shift signals. Never treat a single signal as conclusive proof of compromise or block legitimate users solely on it.

## 5. Progressive assurance and step-up authentication

**Progressive assurance** lets users start with a flow suited to their current task, then demands stronger verification when they move to sensitive actions.

~~~mermaid
flowchart TD
    A["User opens application"]
    B["Initial authentication"]
    C{"What assurance level does the action require?"}
    D["Routine task<br/>use current session"]
    E["Step-up authentication"]
    F{"Do factor and context meet policy?"}
    G["Allow action"]
    H["Deny / safe recovery"]
    A --> B --> C
    C -->|"Low"| D --> G
    C -->|"High"| E --> F
    F -->|"Yes"| G
    F -->|"No"| H
~~~

Examples:

- Viewing a dashboard: current session may suffice.
- Adding an MFA method: require reauthentication via an existing factor.
- Changing recovery email: require step-up and notify previously verified channels.
- Granting admin rights: require phishing-resistant verification and policy approval.

Do not treat step-up as a generic popup. The interface must state which action is being protected, why verification is needed, and which factors are accepted.

## 6. Passkeys reduce effort but require proper design

Passkeys reduce friction because users do not have to memorize, type, or manage separate passwords per service. With WebAuthn/FIDO, the authenticator signs a challenge bound to RP ID/origin, offering stronger phishing resistance than passwords or OTPs that can be entered on fake sites.

Good experiences:

- Present passkeys prominently when supported by the device and browser.
- Use brief explanations: sign in with screen lock, biometrics, or a security key.
- Make clear which account/service the passkey is being created for.
- Handle cancelled prompts or unsupported environments calmly; offer policy-compliant alternatives.
- Allow enrolling multiple authenticators or backup methods.
- Display a list of registered passkeys/devices for user management.
- Notify when credentials are added or removed.

Never claim passkeys always live on a single device. Passkeys can be device-bound or syncable depending on the platform. Accurately describe the model and explain what to do if a user loses a device or sync account.

### Avoiding friction when passkeys are unavailable

If the browser does not support passkeys or the authenticator finds no credential:

- Explain briefly and offer other registered methods.
- Do not force restarting the entire flow if the transaction remains valid.
- Keep state secure briefly and defend against replay.
- Never silently downgrade assurance to a weaker channel disallowed by policy.
- Provide clear recovery if no authenticators remain.

## 7. Password managers, autofill, and password sign-in

Password managers reduce memorization burden and support unique passwords. Interfaces should support:

- Standard autofill and password pasting.
- Never blocking paste or password managers via unnecessary JavaScript.
- Avoiding arbitrary composition rules like mandating multiple character classes when misaligned with current guidance.
- Allowing long passwords and supporting Unicode characters per policy.
- Clearly indicating when Caps Lock is on or entry mistakes occur if helpful.
- Not wiping password fields on network errors unrelated to credentials.
- Avoiding periodic password rotation without signs of compromise or specific policy requirements.

Error messages must balance UX and account enumeration. For example, prior to verifying the identifier, use generic wording like “Invalid sign-in details”. Once authenticated and the account is known, provide more specific guidance.

Never apply CAPTCHAs by default to everyone. Show challenges only upon abuse signals, ensure accessible alternatives, and remember CAPTCHAs never replace rate limiting.

## 8. Designing usable MFA that resists fatigue

MFA raises assurance yet causes disruption if prompted at the wrong times or without alternatives:

- Prefer phishing-resistant factors such as passkeys/security keys where appropriate.
- Keep TOTP or other methods as policy-aligned backup choices.
- Allow copy/pasting OTPs and support OS autofill.
- Display remaining time and how to request a new code without confusion.
- Do not expire codes faster than realistic user interaction allows.
- For push, use number matching or display transaction context when available.
- Apply cooldowns and rate limits to prevent push bombing.
- Allow denying and reporting uninitiated requests.
- Explain why MFA is needed and how to configure backup methods.

Never allow indefinite “Remember this device”. If offering device remembering, explain its scope, duration, revocation, and risks on shared devices. Remembering a device must never skip step-up for all sensitive actions.

## 9. Session management to reduce repeated logins

Good sessions spare users from re-authenticating on every request while capping lifetime and permissions:

- Use secure cookies with `Secure`, `HttpOnly`, and appropriate `SameSite` attributes for browser sessions.
- Configure idle and absolute timeouts based on risk.
- Rotate session IDs after login and privilege changes.
- Support logging out the current session and logging out all sessions.
- Display active devices/sessions and permit revocation.
- Keep session state consistent across nodes/regions.
- Prevent refresh token rotation race conditions from causing spurious logouts.
- Reauthenticate when sessions grow stale or actions require fresh assurance.

UX should warn users when a session is about to expire and preserve unsubmitted work when possible. Never auto-extend sessions indefinitely just to avoid re-authentication.

### Secure “Remember me”

If supporting “Remember me”:

- Use random, revocable, rotating tokens.
- Bind to account/session and limit lifetime.
- Never store plaintext passwords.
- Never treat a remembered browser as user verification for sensitive actions.
- Provide a device/session inventory and revocation controls.
- Account for shared devices and organizational policies.

## 10. Reducing friction during device changes and credential management

Users should manage sign-in methods themselves without contacting support for every change:

- Security page displays passkeys, security keys, TOTP, devices, and sessions.
- Understandable, editable device names that are never used as identity proof.
- Each credential displays status, date added, and a revoke action.
- Adding a new credential requires verifying with an existing method or recovery policy.
- When a device is lost, users can revoke that specific binding without forcing global logout unless needed.
- When replacing devices, guide enrolling the new credential and verifying backup methods.
- Send notifications via previously verified channels on major security changes.

Never let users delete their last factor without a recovery path or proper verification. Interfaces should clearly warn of consequences and require deliberate confirmation.

## 11. Error messages: clear without over-disclosing

Good error messages tell users the next step without handing attackers useful details:

| Situation | Appropriate message |
| --- | --- |
| Wrong identifier/password prior to account verification | “Invalid sign-in details. Please check and try again.” |
| Wrong MFA code | “Code is invalid or expired. Check your device and try a fresh code.” |
| Push timeout | “Confirmation not received. You can try again or choose another registered method.” |
| Rate limit | “Too many attempts. Please wait a moment before trying again.” |
| Provider outage | “Verification service is temporarily unavailable. Your account has not been signed in.” |
| Passkey unavailable | “No passkey found for this account on this device. Select another registered method.” |
| Session expired | “Your session has expired. Sign in again to continue; unsent work will be preserved if possible.” |

Never show stack traces, database errors, detailed account states, or internal provider names. Once authenticated, more specific guidance can be displayed inside protected areas.

## 12. Accessibility and alternative methods

An authentication flow is usable only if diverse user groups can complete it:

- Support screen readers and clear form labels.
- Never rely solely on color to signal status.
- Maintain logical keyboard navigation and focus order.
- Never enforce overly short timeouts without safe extension paths.
- Never mandate drag/drop, image recognition, or audio listening as the sole method.
- Allow paste and autofill.
- Provide alternative factors with suitable assurance when users cannot use biometrics or specific hardware.
- Frame errors in plain, translatable language without blaming users.

Alternative methods must not become weak backdoors by default. Evaluate assurance, threat models, and matching recovery evidence; users with disabilities must never be forced onto less secure channels due to poor UI support.

## 13. Understandable yet hijack-resistant account recovery

Recovery is where UX and security often collide. Overly complex flows lock users out; overly easy flows invite social engineering.

Design practices:

- Guide setting up multiple backup methods immediately after registration.
- Show recovery readiness status and prompt adding safe methods.
- Use single-use recovery codes and instruct storing them offline or in a password manager.
- Allow initiating recovery without exposing account existence.
- State steps, waiting times, and information to prepare.
- Send alerts via previously verified channels when policy allows.
- Never ask support to read out or resend OTPs/recovery codes.
- Maintain pending, review, completed, and rejected statuses plus support links.
- After recovery, revoke old credentials/sessions per policy and notify of the result.

Never promise “instant recovery” if manual review or cooldowns are required. State honest time estimates and how users can track requests.

## 14. Clear account linking and consent

When linking accounts with IdPs, apps, or other tenants, users need to understand:

- Which account is being linked.
- Which provider/issuer will share information.
- Which data or scopes are granted.
- Whether the link enables sign-in or API access.
- How to revoke consent or unlink.
- Consequences if the external account is compromised.

Never use vague “Continue” buttons to request broad scopes. Display verified app names, exact permissions, and reasons. If the currently signed-in account is not the one the user intends to link, allow backing out without losing the whole flow.

## 15. Transaction confirmation for sensitive actions

A confirmation step adds value when users see the exact details they are approving:

- Display beneficiary, amount, currency, or resource/action.
- Bind challenges/signatures to the exact transaction data being confirmed.
- Never use generic text like “Did you request a sign-in?” for a funds transfer.
- Allow cancelling without ambiguous side effects.
- Enforce step-up per policy and session freshness.
- After confirmation, display actual outcomes and reference codes.

If transaction details change after user confirmation, the prior challenge must never be reused. Both UI and backend must bind to the exact same transaction context so attackers cannot swap details between display and execution.

## 16. Separating UX friction from anti-abuse controls

Measures like rate limits, risk challenges, and throttling add time yet may remain necessary:

- Rate limits should slow abuse without locking out large numbers of legitimate users.
- CAPTCHAs/challenges should trigger on signals and provide accessible options.
- Progressive delays must not pin workers or exhaust resources indefinitely.
- Account lockouts must resist weaponization to lock out victims.
- OTP resends need explicit cooldowns and quotas.
- Push MFA needs limits and number matching.
- Risk-based step-up must explain enough for users to spot unfamiliar activity.

Never remove rate limiting simply because users complain logins feel slow. Instead, measure false positives, isolate failure sources, tune adaptive policies, and support phishing-resistant authentication.

## 17. Privacy in adaptive authentication

Adaptive authentication may examine devices, IPs, approximate locations, behavior, and timing. These signals can be sensitive or noisy:

- Minimize collection and state valid purposes.
- Avoid invasive fingerprinting when unnecessary.
- Never treat IP/geolocation as exact identity.
- Limit retention and access to risk profiles.
- Check for bias or disparate impact across user groups.
- Provide support paths when the risk engine misclassifies.
- Never reveal sensitive risk-model details to attackers.

UX should not say “You are blocked because you are in country X” when location is merely an IP guess. Use “Additional verification needed to protect your account” alongside safe factors.

## 18. Reducing friction in mobile apps and browsers

### Browser

- Use standard redirect flows and maintain `state`/`nonce` safely.
- Support password managers, autofill, and passkey APIs.
- Do not build custom password fields that break autofill.
- Restrict post-login redirects to an allowlist.
- Avoid forcing extra tabs or redundant identifier re-entry.
- Clearly notify when sessions expire or step-up is needed.

### Mobile

- Use platform-recommended system browsers/authentication sessions for OAuth/OIDC.
- Use secure token storage matching the threat model.
- Support verified deep links / Universal Links / App Links.
- Preserve login transactions across app switches with expiry and replay defenses.
- Support OS passkey/biometric prompts.
- Handle app backgrounding, network switches, and process restarts without ambiguous transactions.

Never embed static client secrets in mobile apps. Smooth UX must never trade away PKCE, redirect validation, TLS, or token protection.

## 19. Language, notifications, and microcopy

Concise wording keeps users oriented:

- Use concrete verbs: “Add passkey”, “Revoke device”, “Verify with security key”.
- Clarify consequences prior to hard-to-reverse actions.
- Distinguish “Sign-in succeeded” from “Verification request sent”.
- Keep technical terms like “nonce invalid” or “claim mismatch” out of general UI messages.
- Provide non-secret support reference codes.
- Guide next steps and alternative methods.
- Avoid alarming or blaming language.

Examples:

| Instead of | Use |
| --- | --- |
| “Authentication failed: AADSTS/nonce error.” | “Unable to complete sign-in. Try again or select another registered method.” |
| “Approve?” | “You are signing in to [service name] on a new device. If this wasn’t you, deny.” |
| “Invalid user.” | “Unable to verify these details. Check them or use a recovery method.” |
| “MFA required.” | “To protect this security change, re-verify with a passkey or registered method.” |

## 20. Measuring friction and security outcomes

Do not judge UX solely by screen counts or click rates. Metrics should include:

| Metric | Meaning |
| --- | --- |
| Login completion rate | Share of legitimate users finishing sign-in. |
| Time to authenticate | Total time to complete auth, separating user wait from provider latency. |
| Challenge abandonment | Drop-off rate on MFA/step-up and underlying reasons. |
| Retry rate | Re-entry or resend request counts. |
| Recovery completion/time | Ability and duration to recover accounts. |
| False rejection | Legitimate users wrongly blocked. |
| Support contact rate | Support tickets tied to login/MFA/recovery. |
| Phishing-resistant adoption | Share of users enrolling and using passkeys/security keys. |
| MFA fatigue signals | Denied pushes, timeouts, or anomalous prompt repetition. |
| Account takeover / abuse rate | Post-auth takeover or abuse incidents. |
| Revocation effectiveness | Time before revoked sessions/credentials are rejected. |

Segment by device, browser, accessibility needs, region, and user cohort only with valid purpose, reliable data, and privacy controls. Never boost conversion by weakening MFA or dropping risk checks without impact review.

## 21. Experimenting with UX without weakening security

A/B testing can compare layouts or option ordering, but must never quietly alter assurance:

- Test copy, layout, or passkey instructions.
- Compare placement of password manager/passkey options.
- Test explanations for MFA and recovery setup.
- Measure completion time and error rates by cohort.
- Keep policy, challenge validation, and rate limits identical across variants.
- Enforce guardrails for account takeover, false rejection, and support load.
- Halt experiments if security metrics degrade beyond thresholds.

Never put a test cohort into a “skip MFA” variant to raise conversion without dedicated research design and security sign-off. Never experiment on live accounts in ways that lock users out or expose credentials.

## 22. Pseudocode: selecting appropriate verification levels

Pseudocode illustrating friction decisions by action and policy:

~~~text
authorizeUserJourney(session, action, context):
    require sessionIsValid(session)
    risk = evaluateTrustedRiskSignals(
        session = session,
        action = action,
        device = context.deviceSignals,
        network = context.networkSignals
    )

    requiredAssurance = policy.requiredAssurance(
        resource = action.resource,
        operation = action.operation,
        risk = risk
    )

    if session.assurance >= requiredAssurance
       and session.authenticationIsFresh(requiredAssurance.maxAge):
        return allowWithCurrentSession()

    options = availableAuthenticators(
        principal = session.principal,
        minimumAssurance = requiredAssurance,
        phishingResistance = requiredAssurance.phishingResistance
    )

    if options.isEmpty:
        return offerSecureRecoveryOrSupport()

    result = requestStepUp(
        purpose = action.operation,
        audience = action.resource,
        transaction = action.transactionReference,
        allowedAuthenticators = options
    )

    if verifyStepUpAndTransactionBinding(result):
        return allowAction()
    return denyWithClearNextStep()
~~~

In production implementations:

- The risk engine uses only evaluated signals within privacy bounds.
- Policies never downgrade assurance simply because a provider errors or a user cancels a challenge.
- Step-up proofs must bind to exact purpose, audience, and transaction.
- Session freshness must rely on trustworthy authentication timestamps.
- If no suitable factor exists, route to controlled recovery or deny temporarily.
- All credential/session changes require auditing and appropriate notifications.

## 23. Practical scenario: cutting routine friction while protecting sensitive edits

A records portal lets employees sign in daily. Previously, it demanded password and OTP on every page load—even when users had just authenticated and were only viewing routine info. Many ignored MFA prompts, reused passwords, or called helpdesk over lost devices.

### New design

1. Offer passkeys as the preferred sign-in method on compatible devices.
2. Support password managers/autofill and policy-aligned backup methods.
3. Maintain sessions with explicit idle/absolute timeouts and proper `Secure`/`HttpOnly`/`SameSite` cookies.
4. Stop re-prompting MFA on every page during valid sessions.
5. Require step-up when adding passkeys, changing recovery email, exporting data, or editing roles.
6. Clearly display devices/sessions with revocation controls.
7. Guide enrolling backup authenticators and recovery codes right after onboarding.
8. Send security notifications via verified channels when credentials or recovery methods change.

### Measuring results

- Login completion and time-to-authentication.
- Passkey adoption and MFA challenge abandonment rates.
- Helpdesk tickets regarding passwords/MFA.
- False rejections and failed recoveries.
- Account takeovers, phishing reports, and credential stuffing rates.
- Revocation propagation when users report lost devices.

If logins get faster while account takeovers rise or users cannot revoke lost devices, the change has failed. Evaluate usability and security outcomes together.

## 24. Testing responsible friction reduction

| Situation | Expected result |
| --- | --- |
| User holds valid passkey | Completes login with minimal effort; RP ID/origin/challenge validated properly. |
| Browser supports password manager | Autofill/paste work; not arbitrarily blocked. |
| Passkey unavailable | Policy-approved backup offered without silently lowering assurance. |
| User cancels MFA | No session created if mandatory factor remains incomplete. |
| Push MFA spammed | Cooldowns/rate limits and number matching curb fatigue. |
| Valid session, low-sensitivity action | No pointless repeated logins required. |
| Stale session, sensitive action | Step-up demanded per freshness policy. |
| Adding passkey or changing recovery method | Reauthentication, purpose binding, and notification enforced. |
| Lost device | User can revoke exact binding/session and recover safely. |
| Screen reader user | Forms, focus, error messages, and factor choices accessible. |
| CAPTCHA/challenge unusable | Accessible alternative offered; user never locked out over accessibility. |
| Nonexistent identifier | Error response leaks no account enumeration. |
| Inaccurate risk signal | Supplemental verification/support path offered rather than relying solely on IP/location. |
| Broad OAuth consent scopes | UI states exact permissions and revocation path. |
| Transaction modified post-confirmation | Old challenge rejected for altered content. |
| Recovery provider fails | Identity proof never skipped; transaction pending or safe alternative guided. |
| UX A/B test | Assurance and security guardrails remain intact. |
| Logout/revoke | Old sessions and tokens rejected; UI displays accurate state. |

## 25. Authentication experience design checklist

- [ ] Identify which friction defends against specific threats vs. friction born of poor design.
- [ ] Apply progressive assurance scaled to action risk and sensitivity.
- [ ] Prefer passkeys/phishing-resistant methods where appropriate.
- [ ] Support password managers, autofill, and paste.
- [ ] Avoid obstructive password composition rules or unnecessary CAPTCHAs.
- [ ] Ensure MFA offers backups, cooldowns, and push-fatigue defenses.
- [ ] Enforce consistent session timeouts, refresh, logout, and revocation.
- [ ] Make step-up clearly state the action, purpose, and accepted factors.
- [ ] Guide recovery upfront, show statuses, and preserve assurance.
- [ ] Provide credential/device inventory so users can manage and revoke items.
- [ ] Display clear issuer, scopes, and unlink controls for account linking/consent.
- [ ] Bind transaction confirmations to executed payloads.
- [ ] Keep error messages clear while preventing account enumeration.
- [ ] Support screen readers, keyboards, reasonable timeouts, and alternative methods.
- [ ] Minimize risk signal collection and assess reliability and privacy impact.
- [ ] Measure completion, latency, abandonment, false rejection, and abuse.
- [ ] Ensure A/B tests never silently lower assurance or skip security controls.
- [ ] Test lost devices, provider outages, replay, session revocation, and recovery.

## 26. Self-check questions

**Q1.** Does reducing friction mean dropping MFA?

**Hint:** No. Repeated MFA prompts inside valid sessions can be reduced while still requiring step-up on sensitive actions and keeping mandatory factors.

**Q2.** Why can passkeys simultaneously strengthen security and cut steps?

**Hint:** Authenticators sign challenges bound to RP ID/origin, cutting out phishable passwords/OTPs and freeing users from memorizing secrets.

**Q3.** Why avoid showing CAPTCHAs on every login?

**Hint:** They add friction and accessibility barriers without replacing rate limits or risk controls; trigger them only on suitable signals.

**Q4.** When is step-up authentication required?

**Hint:** When an action carries high impact, session authentication has gone stale, current assurance is insufficient, or reliable risk signals demand extra verification.

**Q5.** Does “Remember this device” bypass all future verification?

**Hint:** No. It carries bounded scope and lifetime; sensitive actions may still require user verification or step-up.

**Q6.** How do you keep recovery usable without turning it into a bypass?

**Hint:** Pre-enroll backup factors, use single-use recovery codes, require independent evidence, show clear states, and avoid arbitrarily lowering assurance.

**Q7.** Why measure both UX and security outcomes?

**Hint:** Faster logins paired with rising account takeovers, false rejections, or recovery abuse mean the design missed its goal.

## 27. Key Takeaways

**Reducing friction responsibly means placing verification at the right time and level rather than removing essential protections.** Cut repetitive work with passkeys, password managers, autofill, and bounded sessions; enforce progressive assurance and step-up for credential edits, recovery, sensitive data, or high-risk transactions; deliver understandable MFA and recovery with accessible options; and defend against phishing, push fatigue, enumeration, replay, and session abuse. Track completion rates, authentication times, abandonment, false rejections, support load, and account takeovers together. An experience truly succeeds only when legitimate users achieve their intent with minimal needless barriers while the system preserves every trust boundary.
