# Progressive security

**Progressive security** is an approach to designing security controls based on the risk level and sensitivity of an action. The system lets users complete routine tasks with their existing session and authentication method; when context changes or an action carries higher consequences, the system requires stronger or fresher evidence such as a passkey, phishing-resistant MFA, recent re-verification, or independent approval. Protection scales with actual need rather than forcing everyone through the same heavy verification sequence for every operation.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study identity authentication principles ranging from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Progressive security connects these components into a cohesive experience: the system knows what proof already exists, whether that proof is still fresh and strong enough, what risks the upcoming action carries, and when to step up or deny.

Key takeaway: **increasing verification must rely on explicit policy, bounded signals, and clear explanations to the user**. A risk score is not proof of identity; a familiar device never makes an invalid token signature valid; and passing step-up never grants permissions beyond authorization policy. Progressive security only governs how evidence is gathered and the assurance level required for an action.

## 1. What is progressive security?

Progressive security is a model that applies graduated layers of control based on context. Users start with a baseline authentication level appropriate for the account and task. If the system detects conditions requiring stronger protection, it may require re-verification, an additional factor, a stronger authenticator, approval, or denial of the action.

Examples:
- Reading normal content with an active session.
- Requiring recent re-authentication when changing an email address or phone number.
- Requiring an existing authenticator or recovery proofing when adding a new passkey.
- Requiring a passkey or phishing-resistant MFA when exporting sensitive data.
- Requiring step-up and independent approval when granting admin roles.
- Requiring re-verification or revoking per policy when anomalous tokens/sessions are detected.

Progressive security is more than “add MFA when something looks weird”. It spans action classification, assurance/freshness evaluation, session management, recovery controls, transparent messaging, and handling cases where users cannot complete step-up.

### 1.1. Distinguishing progressive security from related concepts

| Concept | Focus | Example |
| --- | --- | --- |
| **Progressive security** | Scaling controls by risk and action sensitivity. | Requiring a passkey when changing recovery methods. |
| **Step-up authentication** | Requiring additional or stronger authentication proof. | Using a security key before granting admin rights. |
| **Risk-based authentication** | Using signals to estimate risk and select policy. | Detecting refresh token reuse or a new device. |
| **Continuous authentication** | Re-evaluating trust throughout a session or on events. | Revoking sessions when credentials are reported leaked. |
| **Progressive profiling** | Collecting additional profile details as needed. | Asking for billing info when a user makes a purchase. |

Progressive profiling is not progressive security. Gathering extra profile data does not inherently increase assurance and can increase privacy risk if done without a clear purpose.

### 1.2. Why is progressive security needed?

If every operation demanded the strongest verification, the experience would become slow and users might seek workarounds or approve prompts mechanically. Conversely, if a single authentication level covered all tasks, a signed-in account could execute sensitive actions without fresh proof.

Progressive security helps:
- Reduce friction on low-risk tasks.
- Increase assurance at high-consequence moments.
- Shrink the window for attackers exploiting hijacked sessions.
- Minimize unnecessary MFA prompts.
- Build explainable, auditable policies.
- Maintain safe recovery paths when authenticators are lost.

## 2. Components of a progressive security decision

A sound decision combines at least four components: principal/session context, action sensitivity, risk signals, and assurance requirements.

### 2.1. Principal and session context

Context may include:
- Principal verified by issuer and subject.
- Authentication method used.
- Timestamp of most recent authentication.
- Assurance class or authentication context.
- Session age, idle age, and absolute expiry.
- Session/device binding if supported by the system.
- Token issuer, audience, scopes, and status.
- Recent events such as recovery, password reset, or authenticator changes.

Use only context verified from trusted sources. Never trust roles or identities asserted in client-supplied headers.

### 2.2. Action sensitivity

Classify actions by impact if performed without authorization:
- Public/read-only.
- Low-sensitivity preference changes.
- Accessing personal data.
- Changing login identifiers or recovery channels.
- Adding/removing authenticators.
- Creating API keys or OAuth grants.
- Funds transfer, signing approvals, or bulk data exports.
- Granting privileges, changing policies, or tenant administration.

Not every endpoint carries the same risk. Reading a profile is less sensitive than changing the email used for password resets.

### 2.3. Risk signals

Signals may include:
- Login failures or credential stuffing patterns.
- Token refresh reuse or session anomalies.
- New devices or changed device posture.
- Coarse-grained IP/ASN/region changes.
- Session age or authentication freshness.
- Recent account recovery activity.
- Recent changes to passwords, passkeys, or MFA factors.
- Anomalous request rates and transaction behaviors.
- Known compromised credentials or verified threat intelligence.

Signals must be evaluated by quality and source. A new IP may simply reflect a VPN or mobile network; a new user agent may stem from a browser update. Never treat a weak signal as proof of compromise.

### 2.4. Assurance requirements

Policy specifies the required evidence:
- Existing session remains valid.
- Re-authentication with a registered credential.
- Additional MFA.
- Phishing-resistant authenticator such as passkey/WebAuthn or security key.
- Certificate/workload identity with appropriate proof.
- Approval from another authorized party.
- Identity proofing or recovery workflow.
- Denial if required assurance cannot be reached.

Requirements must map to the action and threat model. Avoid generic “MFA passed” flags if a factor is phishable or falls short of desired assurance.

## 3. Classifying protection levels by action

An action-to-assurance matrix aligns product, security, and UX teams on when step-up is needed.

| Action level | Examples | Reference controls |
| --- | --- | --- |
| **Level 0 — Public** | Reading public pages. | No authentication required if no private data is involved. |
| **Level 1 — Routine** | Viewing personal dashboard, preferences. | Valid session and standard authorization. |
| **Level 2 — Sensitive** | Viewing private data, downloading personal reports. | Fresh session; step-up when risk rises or policy requires. |
| **Level 3 — Security change** | Changing email, password, adding passkeys, changing recovery methods. | Re-authentication via existing authenticator; notify verified channels. |
| **Level 4 — High impact** | Bulk data export, transaction approval, issuing API credentials. | Phishing-resistant step-up, transaction binding, and explicit confirmation. |
| **Level 5 — Privileged** | Granting admin roles, editing trust policies, managing identity providers. | Strong authenticator, short freshness window, dual control/approval, and audit. |

These tiers illustrate policy design rather than formal assurance standards. Organizations should map them to their risk appetite, legal obligations, assurance frameworks, and authenticator capabilities.

### 3.1. Do not use one factor for every tier

Passwords may suffice for routine flows if policy permits, yet they are not phishing-resistant. SMS OTP may serve as a fallback in certain contexts, but it does not equal phishing-resistant passkeys or security keys. Choose factors by threat model, not API convenience.

### 3.2. Separate authentication from authorization

Step-up proves the user supplied stronger or fresher evidence. It does not grant new roles or scopes. After step-up, the backend must still verify:
- Does the principal have rights to the resource?
- Is the action within current scopes/roles?
- Is tenant/resource mapping valid?
- Are approval or segregation-of-duties requirements met?
- Is the resource locked or denied by policy?

## 4. Authentication freshness and session context

Freshness measures how recently authentication or step-up occurred. A session may still be active while its authentication is too stale for a sensitive operation.

### 4.1. Session age does not equal authentication freshness

A session created at 09:00 may run until evening. If the user re-authenticates at 14:00, freshness for actions after 14:00 differs from initial session creation time. Systems must record actual authentication timestamps and the context of the latest verification.

Distinguish:
- **Session creation time:** when the session was created.
- **Authentication time:** when the principal was verified.
- **Step-up time:** when additional assurance was completed.
- **Last activity:** when the session was last used.
- **Token issue time:** when the token was minted.
- **Token expiry:** when the token ceases to be valid.

Never use last activity to assume authentication happened recently.

### 4.2. Freshness policy

Illustrative examples:
- Routine tasks can use the session within idle/absolute timeouts.
- Changing recovery email requires authentication within the last few minutes.
- Modifying authenticators requires re-authentication with an existing factor.
- Granting admin roles requires fresh phishing-resistant step-up and approval.
- High-value transactions require confirmation bound to the specific transaction.

Actual durations must balance risk and usability rather than picking numbers for configuration convenience.

### 4.3. Using authentication context

In OIDC, applications can inspect claims/context such as `auth_time`, `acr`, and `amr` per verified profiles and mappings. Other protocols use equivalent fields. Never infer assurance solely from method name strings without a clear issuer contract.

If context is insufficient or untrusted, require step-up or deny the action per policy.

## 5. Risk engine and policy decision

The risk engine gathers signals and produces a risk assessment; the policy engine decides the action. Separating them prevents an unexplainable score from directly granting access.

### 5.1. Risk assessment

A simple model may classify:
- Low: no significant anomalous signals observed.
- Medium: one or more signals warrant extra verification.
- High: compromise indicators present or high-consequence action.
- Critical: clear evidence of credential/session compromise or policy violation.

Tiers require clear definitions, signal sources, and handling rules. Never assume risk scores share identical meanings across systems.

### 5.2. Policy decision

Decisions can be:
- Allow with current session.
- Allow with action restrictions.
- Require re-authentication.
- Require a specific step-up factor.
- Require independent approval.
- Delay/hold pending confirmation via a trusted channel.
- Deny and revoke session/credential.
- Escalate to review/helpdesk.

The risk engine should never return “allow” directly while bypassing mandatory authorization and validation.

### 5.3. Explainable policies

Every decision should carry:
- Action/resource.
- Risk category and signal family.
- Assurance requirement.
- Decision and reason code.
- Policy version.
- Timestamp and challenge TTL.
- Handling path if the user does not complete it.
- Audit reference.

Avoid exposing detector details or thresholds to end users when that would aid evasion. However, UX should explain reasons helpfully, e.g., “You need to re-verify before changing your recovery method”.

## 6. Step-up authentication in the user experience

Step-up is a sensitive interaction point. An unclear prompt can trick users into accepting phished requests or confusing their own actions with an attacker’s.

### 6.1. When to prompt for step-up

Require step-up immediately before the protected action, or prior to finalizing a mutable transaction. Avoid asking too early and applying the result to a different action much later.

Step-up should bind to:
- Account/principal.
- Session.
- Action and resource.
- Transaction payload or reference.
- Challenge nonce.
- TTL.
- Required assurance.
- Policy version.

If the user changes the recipient, amount, recovery email, or target role after verifying, the previous challenge must never apply automatically to the modified payload.

### 6.2. Choosing suitable factors

- Passkey/WebAuthn offers RP-ID-bound verification and strong phishing resistance.
- Security keys suit privileged accounts.
- TOTP adds a layer, though codes can be phished or relayed.
- Push approval must show transaction context and resist push fatigue.
- Certificates/mTLS suit workload/service identities.
- Recovery proofing needs dedicated flows when primary factors are lost.

Never accept adding a weaker factor just to finish a flow when policy demands phishing-resistant assurance.

### 6.3. Transaction confirmation

For high-consequence actions, proving “the right person” may not be enough. Users must confirm the exact action:
- Who is the recipient?
- What amount or data will be transferred/exported?
- Which privileges will be granted?
- Which email or phone number will be changed?
- Which device will be registered?

Challenges must bind to the payload. If the payload changes, generate a new transaction/challenge.

### 6.4. Preventing prompt fatigue

- Never send parallel push challenges.
- Never repeat prompts without explanation.
- Include a button to deny or report uninitiated requests.
- Rate-limit challenges and approvals.
- Display enough context to spot unfamiliar requests.
- After repeated denials, evaluate the session/credential per policy.

Never use contextless one-tap “Approve” prompts for sensitive operations.

## 7. Experience when risk increases

A good system explains what is happening without exposing overly detailed detection signals.

### 7.1. User messaging

Messages should:
- State the action needing verification.
- Give a high-level reason for the extra step.
- Guide users toward accepted factors.
- State when the challenge expires.
- Offer a way to cancel or report.
- Never expose tokens, rule IDs, thresholds, or other users’ data.

Example: “To protect your account, verify with your passkey before adding a new sign-in method.”

### 7.2. Avoid alarming messaging

If it is merely a new device or an aging session, do not claim “your account has been attacked”. State clearly that additional verification is required. If evidence of compromise exists, provide specific containment steps and official support channels.

### 7.3. Assisting users without a factor

If a user lost their phone or security key:
- Provide an approved recovery path.
- Never lower assurance automatically without proofing.
- Explain any waiting period or approval step.
- Allow cancelling the request.
- Notify via previously verified channels.
- Never ask users to send OTPs, passwords, or recovery codes to support.

Recovery carries its own risks; attackers may deliberately trigger step-up to push users toward weaker fallbacks.

## 8. Progressive security across the account lifecycle

Progressive controls extend beyond login. They apply throughout the credential, session, and permission lifecycle.

### 8.1. Enrollment

When creating accounts or registering credentials:
- Verify identity at an appropriate level.
- Confirm email/phone via secure flows if used as identifiers/recovery.
- Encourage registering backup methods.
- Require re-authentication before adding factors to active accounts.
- Alert when new authenticators are added.
- Never treat an app-installed device as trusted solely because of a device ID.

### 8.2. Login

- Apply authentication methods per account policy.
- Evaluate risk context.
- Step up on risk signals or high-assurance actions.
- Rate-limit attempts and counter credential stuffing.
- Create sessions with suitable timeouts and bindings.
- Record audit events and safe metrics.

### 8.3. During a session

- Enforce idle/absolute timeouts.
- Re-evaluate when credential, account, or device state changes.
- Require step-up for sensitive actions.
- Revoke on detected compromise.
- Do not extend sessions merely for activity once absolute timeout is reached.
- Do not let background polling simulate user activity unless permitted by policy.

### 8.4. Credential and account changes

Operations like changing passwords, changing emails, adding passkeys, removing MFA, generating API keys, or linking IdPs require dedicated policies. A standard session does not automatically suffice for every change.

### 8.5. Logout and recovery

Logout must revoke server-side per architecture and clearly communicate local vs. global scope. Recovery must verify independent evidence, revoke affected old credentials, and require re-enrollment per policy.

## 9. Progressive security and phishing defense

Progressive security must avoid generating prompts attackers can relay or social-engineer.

### 9.1. Prioritize phishing-resistant authentication

Passkeys/WebAuthn and security keys bound to RP ID/origin resist phishing better than passwords/TOTP. For privileged operations, mandate phishing-resistant authenticators rather than simply adding another OTP.

### 9.2. Display accurate origins and actions

- Never ask users to type OTPs into pages sent by support.
- Never ask users to read recovery codes over the phone.
- Push prompts must display account, action, and transaction context.
- Passkey prompts must appear on the authentic app/site origin.
- Security alerts must reference official domains/apps.
- Provide ways to deny and report unfamiliar prompts.

### 9.3. Step-up is not an absolute phishing shield

MFA can suffer relay attacks, push fatigue, or social engineering. Risk engines assist detection, yet never replace phishing-resistant protocols, origin binding, transaction binding, and user education.

## 10. Privacy and fairness in risk-based UX

Risk signals can touch location, devices, networks, behavior, and habits. Over-collection invades privacy or distorts decisions.

### 10.1. Data minimization

- Use only signals required for authentication.
- Prefer coarse regions/ASN classes over exact location when sufficient.
- Avoid storing broad device fingerprints without clear justification and policy.
- Limit retention of risk features.
- Separate risk data from business content.
- Never include raw user IDs/IPs/tokens in metric labels.
- Document source, purpose, owner, and access control.

### 10.2. False positives and false negatives

False positives can lock out legitimate users, especially when:
- Users switch phones or travel.
- VPNs or mobile carriers shift IPs.
- Browsers update.
- Users have disabilities or use assistive technology.
- Device clocks drift.
- Multiple legitimate users share a device.

False negatives let attackers abuse hijacked sessions or credentials. Monitor both error classes and maintain safe support paths.

### 10.3. Do not use sensitive attributes as arbitrary proxies

Never infer risk from race, religion, health, gender, or other protected characteristics. Do not treat geographic regions or devices as unvalidated proxies for personal traits. Review features, bias, and impact before rollout.

### 10.4. Explanation and appeals

Users need to know:
- Why an action required additional verification.
- How to complete it.
- What to do if lacking a factor.
- How to report an unfamiliar request.
- How to request a review if wrongly blocked.

## 11. Accessibility and inclusive authentication

Security policies should never assume everyone shares the same devices, motor abilities, vision, hearing, or network connectivity.

Consider:
- Passkeys usable across multiple platforms and assistive devices.
- Safe backup methods when users cannot use biometrics or security keys.
- Avoiding drag/drop or visual-recognition challenges where accessible choices exist.
- Supporting screen readers and keyboard navigation.
- Avoiding short timeouts for users needing extra time.
- Never forcing voice-phone codes as the sole option.
- Providing recovery flows when devices break or go missing.
- Error messages explaining remediation instead of raw error codes.

Accessibility never means dropping verification. It requires multiple verification paths offering equivalent assurance aligned with policy.

## 12. Policy state machine for progressive security

A state machine keeps client and server step-up handling consistent.

| State | Meaning | Transitions |
| --- | --- | --- |
| **normal** | Session meets current requirements. | `step_up_required`, `restricted`, or `revoked`. |
| **step_up_required** | Action demands higher assurance/freshness. | `challenge_pending` or `denied`. |
| **challenge_pending** | Challenge generated and awaiting user. | `verified`, `failed`, `expired`, or `cancelled`. |
| **verified** | Step-up proof valid for specific transaction. | `action_authorized` or `restricted`. |
| **action_authorized** | Explicit authorization verified for action. | `completed` or `failed`. |
| **restricted** | Session permitted only a limited action set. | `normal` after re-auth, `revoked`, or `expired`. |
| **denied** | Policy denies action. | `normal` if session unaffected; review if needed. |
| **revoked** | Session or credential no longer trusted. | Recovery/re-enrollment via dedicated flow. |
| **expired** | Session/challenge exceeded lifetime. | New authentication/recovery. |

### 12.1. Transaction binding

Challenges must bind:
- Principal and session.
- Action/resource.
- Transaction ID and payload hash/reference.
- Nonce/challenge ID.
- Required authenticator/assurance.
- Issued-at and expiry.
- Policy version.
- One-time consumption state.

Never allow a challenge verified for “add passkey” to approve “change email” or a different transaction payload.

### 12.2. Idempotency and race conditions

Multiple requests may submit the same challenge via retries or tabs. The server must:
- Consume challenges atomically.
- Check state and version.
- Use idempotency keys for actions with side effects.
- Block replays and double submissions.
- Prevent stale responses from overwriting newer session state.
- Cancel challenges if the account/session is revoked.

## 13. Progressive security in real-world scenarios

### 13.1. Signing in from a new device

- Verify credentials per policy.
- Evaluate risk signals of appropriate confidence.
- Require passkey or additional MFA if needed.
- Never auto-link identities by email.
- Notify of new sign-ins via verified channels.
- Mint sessions with suitable scopes/timeouts.

### 13.2. Changing recovery email

- Check session and authentication freshness.
- Re-authenticate using a previously registered factor.
- Verify the new email in a separate transaction.
- Notify the old email or registered trusted channels.
- Apply delay/review if risk is elevated.
- Never let the new email self-verify ownership of the existing account.

### 13.3. Adding a passkey

- Require re-authentication or step-up.
- Bind the WebAuthn challenge to RP ID/origin and account.
- Display device/credential enrollment context.
- Confirm enrollment completes before activating.
- Notify and allow revoking unfamiliar credentials.
- Never remove the last authenticator before a recovery path exists.

### 13.4. Creating API keys or client credentials

- Allow creation only by authorized roles.
- Require phishing-resistant step-up for high-privilege keys.
- Display scopes, expiry, and owner.
- Show the secret once by design.
- Record audit references without logging secrets.
- Support revocation/rotation and inventory.

### 13.5. High-value transactions

- Validate token/session, freshness, and authorization.
- Require appropriate step-up.
- Display actual recipient/amount or payload.
- Bind approval to the transaction.
- Reject payload edits after confirmation.
- Record evidence of method, outcome, and transaction reference.

### 13.6. Privileged administration

- Phishing-resistant authenticators.
- Short freshness windows.
- Dual control when granting privileges or editing trust configuration.
- Separate requester and approver.
- Shorter lifetimes on privileged sessions.
- Full auditing and periodic reviews.
- Break-glass access with dedicated scope/time limits.

## 14. When step-up fails or cannot be completed

Not every challenge succeeds. Systems need clear rules so users do not get stranded and bypasses are not created.

### 14.1. Distinguishing outcomes

- User denies challenge.
- User fails to respond and challenge times out.
- Authenticator unavailable.
- Invalid proof or replay.
- Provider outage.
- Network timeout.
- Policy denial due to high risk.
- Account/session already revoked.
- Challenge invalidated because transaction changed.

Each reason demands distinct handling. A network outage is not a user failure; invalid proofs must not allow infinite retries; revoked accounts require recovery or support per policy.

### 14.2. Fallbacks

Use a fallback only when:
- Pre-approved by policy.
- Assurance matches the action.
- It does not rely on the same compromised source.
- Rate limits and audits are enforced.
- No silent downgrade occurs.

For instance, a backup security key can substitute for a passkey on a broken device. Never silently fall back from a phishing-resistant requirement to SMS OTP if policy forbids it.

### 14.3. Safe cancellation

If the user cannot finish:
- Do not execute the pending action.
- Preserve form data safely if appropriate.
- Cancel challenges at TTL expiry.
- Avoid partial side effects.
- Explain how to retry or use a recovery path.
- Log outcome and reason codes without secrets.

## 15. Metrics and auditing for progressive security

Track policy effectiveness without turning telemetry into an identity warehouse.

### 15.1. Operational metrics

Measure:
- Step-up challenges issued.
- Step-up success/failure/timeout.
- Challenge latency.
- Abandonment rate.
- Fallback rate by method class.
- Actions denied due to freshness/assurance.
- Sessions revoked by risk decisions.
- False-positive review rate.
- Provider errors and challenge delivery failures.
- Transaction completion after step-up.

Labels should be bounded enums like action class, auth method class, result, reason, and environment. Never use user IDs, emails, session IDs, tokens, or raw IPs as labels.

### 15.2. Audit evidence

Record:
- Actor/principal reference.
- Action/resource and transaction reference.
- Approved risk category or signal family.
- Assurance requirement and authentication context.
- Challenge issued/completed/denied.
- Policy version and reason code.
- Approval/recovery reference if applicable.
- Outcome and timestamp.

Do not log raw risk features or tokens/OTPs in audit logs unless explicitly approved.

### 15.3. Evaluating effectiveness

Review:
- Step-up rate by action class.
- Completion and abandonment rates.
- False positives and support tickets.
- Related incident/ATO rates.
- Task completion times.
- Weak fallback rates.
- Disparate impact across user groups.
- Repeated prompts or push fatigue.
- Accessibility impact.

The goal is not maximizing step-up frequency. The goal is achieving required assurance with acceptable friction, privacy, and false-positive rates.

## 16. Threat model for progressive security

| Threat | How it happens | Impact | Controls |
| --- | --- | --- | --- |
| **Step-up phishing** | Attacker spoofs prompts to steal OTPs or approvals. | Credentials relayed or user approves by mistake. | Passkeys/security keys, origin binding, transaction context, and anti-phishing UX. |
| **Push fatigue** | Flooding user with approval prompts. | User approves just to stop interruptions. | Rate limits, number matching/context, deny/report, and alerts. |
| **Risk signal spoofing** | Client self-asserts device/location/risk context. | Wrong policy decision. | Server-verified signals, trusted sources, and bounded features. |
| **Risk score over-trust** | A score directly grants access. | Bypasses authentication/authorization. | Separate risk assessment, assurance, and authorization. |
| **Fallback downgrade** | Step-up fails, switches to weak factor. | Lowers assurance of sensitive action. | Minimum assurance and explicit fallback policy. |
| **Challenge replay** | Reusing an already-verified challenge. | Executes action outside transaction. | Nonces, TTL, one-time consumption, and transaction binding. |
| **Payload substitution** | Altering recipient/amount/role after approval. | User confirms one action, another executes. | Payload hash/reference binding and re-approval on changes. |
| **Session fixation/theft** | Attacker uses hijacked session to call actions. | Skips login step yet still operates. | Session rotation, binding, revocation, and action-level step-up. |
| **False positive lockout** | Risk engine misclassifies legitimate user. | Loss of access, support burden. | Review, recovery paths, and fairness monitoring. |
| **Privacy over-collection** | Collecting excessive fingerprints/location. | Data exposure and tracking. | Data minimization, purpose limitation, and retention. |
| **Accessibility exclusion** | Supporting only one factor or interaction. | Users unable to finish authentication. | Equivalent-assurance alternative factors and accessible flows. |
| **Stale assurance** | Reusing old step-up for a new action. | Sensitive action allowed on stale proof. | Freshness TTL, action binding, and policy versions. |
| **Concurrent challenge race** | Two tabs/requests consume same challenge. | Duplicate action or inconsistent state. | Atomic consumption, idempotency, and state machines. |

## 17. Practical scenario: adding a passkey after signing in from a new device

**Context:** Linh signs into the HR portal from a new laptop using password and TOTP. The session is established. Linh wants to add a passkey for faster future logins. The system sees a new device, a young session, and a password reset on the account earlier that same day.

**Analysis:**

1. Successful login does not prove a request to add a new authenticator is safe.
2. The recent password reset is a signal requiring evaluation; it could be legitimate or part of an account takeover.
3. A new device raises uncertainty without proving compromise on its own.
4. Adding a passkey is a credential change that establishes persistent access.
5. Current recovery methods should be checked before permitting new credential additions.

**Progressive security flow:**

- Policy classifies the action as a security change requiring higher assurance than a routine session.
- System requires re-authentication using a previously registered authenticator—per policy, an existing passkey/security key or sufficiently strong proofing.
- Challenge binds to the account, RP ID/origin, transaction, and credential enrollment.
- UI explains that verification is needed before adding a new sign-in method.
- If Linh no longer has old authenticators, route to an approved recovery workflow; never auto-downgrade to a newly added email or SMS.
- Once enrollment finishes, send notifications to verified channels.
- Audit logs record actor, factor class, policy version, target credential reference, and outcome without private keys or raw assertions.
- Linh can review and revoke the new credential if unrecognized.

**Question:** Because Linh just passed password and TOTP, can step-up be skipped for adding a passkey? Not automatically. Policy must weigh freshness, risk signals, action sensitivity, and assurance requirements. The two login factors may satisfy policy if explicitly specified; otherwise, additional proof or recovery proofing is needed.

## 18. Progressive security design checklist

- [ ] Classify actions by impact and accessed data.
- [ ] Define assurance/freshness requirements per action class.
- [ ] Distinguish session age, authentication time, step-up time, and last activity.
- [ ] Define risk signals, sources, confidence, owners, and retention.
- [ ] Never substitute risk scores for signature, issuer, audience, or authorization checks.
- [ ] Separate risk assessment from policy decision and authorization.
- [ ] Prefer phishing-resistant authenticators for sensitive/privileged actions.
- [ ] Bind challenges to principal, session, action, resource, and transaction payload.
- [ ] Use nonces, TTL, one-time consumption, and idempotency against replay/races.
- [ ] Never reuse a challenge across different actions or payloads.
- [ ] Clearly display high-level reason, action, and accepted factors.
- [ ] Prevent push fatigue with rate limits, context, and deny/report options.
- [ ] Provide pre-approved fallbacks maintaining minimum assurance.
- [ ] Maintain safe recovery paths when authenticators are lost.
- [ ] Never auto-link identities by email or device ID.
- [ ] Enforce idle/absolute timeouts, revocation, and session rotation.
- [ ] Protect privacy via data minimization and bounded metric labels.
- [ ] Review false positives/negatives, bias, and accessibility impact.
- [ ] Support screen readers, keyboards, reasonable timeouts, and multiple factors.
- [ ] Audit policy version, reason, actor, target, challenge, and outcome.
- [ ] Measure step-up completion, abandonment, latency, fallbacks, and support burden.
- [ ] Test phishing, replay, payload substitution, stale assurance, and concurrency.
- [ ] Drill provider outages, recovery, account compromise, and break-glass flows.
- [ ] Review policies periodically as threats, product actions, or authenticators evolve.

## 19. Self-check questions

**1. What is progressive security?**  
An approach that scales verification strength to action risk and sensitivity based on policy and authentication proof.

**2. How does progressive security differ from step-up authentication?**  
Progressive security is the overarching strategy; step-up is a technique within that strategy to request additional proof.

**3. Why is an active session not always sufficient for sensitive actions?**  
The session may still be valid while authentication is stale, assurance is insufficient, or risk context has changed.

**4. Can a risk score grant permissions on its own?**  
No. It only informs assessment; validators and authorization policies must still be enforced independently.

**5. When is transaction binding required?**  
Whenever step-up approves an action with a payload such as funds transfer, email change, passkey addition, or role grant; changing the payload must require a new challenge.

**6. Should the system fall back to SMS OTP if passkey step-up fails?**  
Only if pre-approved by policy and assurance-appropriate. Never silently downgrade sensitive actions.

**7. How do you reduce push fatigue?**  
Limit challenge frequency, display context/number matching, allow deny/report, and monitor anomalous prompts.

**8. Why measure false positives?**  
Overly sensitive policies can lock out legitimate users, increase support burden, and exclude people using diverse devices or assistive technologies.

**9. Does progressive security replace authorization?**  
No. Step-up proves assurance; authorization still decides whether the principal may perform the action on the resource.

**10. What must happen after adding a new authenticator?**  
Log an audit event, notify via verified channels, allow review/revocation, check recovery paths, and handle old sessions/credentials per policy.

**Takeaway:** Progressive security balances assurance and experience by increasing verification at the right time, for the right action, and at the right risk level. Classify actions, evaluate trusted signals, enforce clear freshness/assurance requirements, prioritize phishing resistance, bind challenges to transactions, protect privacy, and provide recovery/accessibility paths. Risk scores are not identities, step-up is not authorization, and every fallback must preserve policy-approved minimum protection.
