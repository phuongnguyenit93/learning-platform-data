# Notifying users when passwords are breached: accurate, timely, and actionable communication

**User notification** is an essential part of detecting and responding to **breached password** risks. When an account's password may have appeared in leaked data, or when a system breach exposes credentials, organizations must help users understand **what is known, what remains unknown, what risks the account faces, and what actions to take next**.

Good notification is more than an urgent email subject line. It must be backed by **appropriately verified evidence**, working password-change and session-revocation mechanisms, trustworthy communication channels, phishing defenses, user support capabilities, and updates as investigations evolve.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, we cover storing and verifying passwords with uniquely salted password KDFs, distinguishing one-way hashes from decryptable encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, tuning work factors, upgrading hashes, and securing login flows. This lesson in the **Breached Passwords** chapter focuses on **communicating with users after a confirmed or suspected password exposure**, rather than solely on computing password hashes.

**Core message:** distinguish **“the password a user chose matches an entry in leaked data”**, **“this specific account's login credentials were exposed”**, and **“our own system was compromised.”** These three conclusions differ in certainty, affected parties, and required actions.

## 1. Why is notification a security control?

A good password KDF makes **offline** guessing costlier when adversaries steal a database copy of hashes and salts. However, KDFs cannot stop users from **reusing a breached password across services**, cannot revoke stolen sessions, and do not automatically alert account owners to anomalous events.

Example:

~~~text
T0: User sets a password identical to one from a prior data breach.
T1: System detects that the password sits in a known-breached dataset.
T2: System requires a password change, yet shows only a vague message.
T3: User ignores it because they do not understand the risk.
~~~

If a notice concisely explains why, guides the user to a secure password-change flow, and warns against password reuse, risk reduction improves substantially. Conversely, a vague email featuring a “verify password” button can **condition users to fall for phishing** or surrender passwords to spoofed sites.

Notification design should meet four objectives:

1. **Accurate:** state the certainty level of findings without blaming causes lacking evidence.
2. **Timely:** act promptly against exploitable risks without waiting for every secondary detail if delay increases harm.
3. **Actionable:** tell users where to go, what to do, and how to confirm changes took effect.
4. **Creates no new risks:** emails, SMS, push alerts, web pages, and support desks must never become vectors for password harvesting or fake account recovery.

## 2. Classifying signals: “breached” can mean several things

Before drafting a notice, determine the **information source and confidence level**.

| Signal | What can be inferred? | What must not be assumed? |
|---|---|---|
| Proposed password is in a breached-password list | This password should not be used as it likely sits in attacker candidate sets | That the current account was definitely compromised |
| Checker reports active password matches a breached set | High-risk password value; rotate per policy | That our service was necessarily the leak source |
| Email/password pair found in a vetted breach source | Grounds for concern that that specific credential was exposed | That all account sessions were taken over, lacking evidence |
| High volume of failed logins or credential stuffing | Guessing or credential replay is occurring | That the valid password leaked or logins succeeded |
| Session active that the account owner does not recognize | Takeover indicator warranting investigation | That all account data was accessed before verification |
| Investigation confirms unauthorized access to password hash DB | Hashes/salts may have been copied; assess offline guessing risk | That plaintext passwords were read, if only hash exposure is evidenced |
| Investigation confirms plaintext passwords or auth secrets readable | Direct, severe risk requiring immediate action | That every user is affected identically if scope is unclear |
| Only rumors of a data leak | Requires investigation and source validation | That a concrete incident has been confirmed |

In this lesson, “breached password detection” is a **risk category name**, not an assertion that every match in leaked datasets was already used to hijack an account.

### Separating external leaks from internal incidents

Suppose a user sets a password matching a breached value from another service. Their account on our system may have **no unauthorized logins**, and their local password hash remains protected by Argon2id. Still, the password is no longer a sound choice.

By contrast, if **our own system's password hash database is stolen**, the organization must evaluate record scope, algorithms, salts, work factors, offline cracking risk, and **incident notification obligations**. Saying only “please pick a stronger password” is inadequate.

## 3. Risk modeling before deciding to notify

Factors to evaluate include:

- **Evidence:** is the finding confirmed or a preliminary signal? Are source, timing, and reliability known?
- **Data type:** plaintext, username/password pairs, session tokens, salted password hashes, or emails only?
- **Protective algorithms:** direct fast hashes, unsalted hashes, legacy-cost bcrypt, Argon2id, scrypt, PBKDF2; was a separate pepper used?
- **Blast radius:** one account, a group, or the whole service; standard users or privileged accounts?
- **Exploitation evidence:** anomalous logins, unrecognized devices, recovery-channel changes, or unauthorized transactions?
- **Exposure window:** was data leaked long ago or actively accessed? Are existing sessions/refresh tokens still valid?
- **Action readiness:** are secure password change/reset flows, MFA support, and session revocation already operational?
- **Legal/contractual duties:** applicable laws and partner agreements may specify deadlines, contents, and recipients.

These factors separate the **urgency of protective action** from the **certainty of root-cause claims**. Organizations may lock accounts or require resets proactively under high risk before every detail is settled, yet must clearly tell users which facts are **verified** versus **precautionary measures**.

### Illustrative response matrix

| Situation | Account action | Notification approach |
|---|---|---|
| New password in common/breached dataset | Reject at creation/change | Immediate inline form feedback explaining why to choose another |
| Check reveals current password in breached dataset | Require or advise rotation per policy; monitor risk | Clearly state password is no longer suitable without claiming takeover |
| Credential-stuffing activity without successful logins | Rate limit, heighten checks, consider risk-based defenses | Notify when meaningful to users; avoid sparking unnecessary mass panic |
| Credible evidence a specific credential leaked or was misused | Evaluate forced reset, session revocation, MFA, and investigation | Priority alert detailing actions taken and steps user should take |
| Confirmed password hash DB leak | Incident response, hash-strength assessment, risk-calibrated protections | Notify per known scope and update as investigation progresses |
| Confirmed plaintext password readability | Treat as high risk; reset, revoke sessions, monitor takeover | Clearly state risk and urgent actions without exposing extra secrets |

This is neither a legal classification framework nor an automated rulebook. Final decisions depend on the incident, internal policies, and applicable legal guidance.

## 4. Notices must accurately reflect verification state

Misleading phrasings:

~~~text
WRONG when only a common-password match occurred:
"Your account has been hacked."

WRONG when only the hash database was stolen:
"All users' plaintext passwords were read."

WRONG before investigating an incident:
"Our data is 100% secure."
~~~

More measured phrasings:

~~~text
"The password you are using appears in a dataset of previously
exposed passwords. We recommend choosing a new password unique
to this service."

"We detected unusual login activity on your account. As a
precaution, some sessions were signed out and we require you
to reset your password."

"An investigation confirmed unauthorized access to part of our
authentication data. Exact scope and per-account risks are
currently being verified."
~~~

No single template fits every incident. When scope remains uncertain, **state clearly what is under investigation** and where users can find verified updates.

### Distinguishing “password in a breached list” from “password exploited”

A popular password can appear in dozens of dumps without proving an adversary entered the current account. Conversely, absence from a breach list **does not prove a password was never breached anywhere**. Screening data can be incomplete, stale, or missing a specific leak.

Therefore:

- A **match** is a serious enough risk signal to trigger policy-driven password change.
- A **non-match** is not a certificate of absolute password safety.
- An **inconclusive** check needs separate handling rather than turning into a confident claim.

## 5. When should you notify?

Mass emails are not always appropriate. Notices can appear right **at the user's decision point** or through an independent security channel.

| Timing | Appropriate channel | Goal |
|---|---|---|
| User is picking a new password | Inline notice directly in form | Prevent picking breached password; no need to log/export passwords |
| User logs in successfully yet current password is flagged risky | Post-auth security step, in-app security center | Guide to password change and session review |
| Suspected active takeover | Pre-registered trusted channel + in-app | Shrink window for adversary abuse |
| Confirmed security incident affecting auth data | Vetted incident notice matching scope and obligations | Transparency, protective guidance, and progress updates |
| User hasn't logged in for days | Email/push or appropriate trusted channel | Avoid relying purely on the user revisiting the app |
| After risk-driven reset, change, or session revocation | Security event notice on trusted channel | Help owner spot unauthorized actions or errors |

If an incident may be causing active harm, **do not delay risk mitigation just to wait for a polished root-cause report**. Equally, avoid sweeping scope assertions while evidence is incomplete. Issue an **initial notice** followed by **subsequent updates** as findings solidify.

### Avoid quoting generic legal deadlines without scope

Breach-notification regulations vary by jurisdiction, sector, data type, user residence, and contracts. This lesson prescribes no universal hour/day deadline. Information security and legal teams must define **obligations, recipients, clock start times, and notification proof retention** under applicable law.

## 6. What should a good notification contain?

A helpful notification answers:

1. **What happened?** Was the chosen password on a breached list, was unauthorized use suspected, or was system data accessed?
2. **How certain is it?** Confirmed or under investigation; what cannot yet be concluded?
3. **Which data/accounts may be affected?** State known scope concretely without baseless overreach.
4. **What has the organization done?** Blocked sessions, enforced password resets, upgraded KDFs, stepped up monitoring, patched vulnerabilities, or isolated systems.
5. **What must the user do now?** Open the app via a familiar address, set a unique password, review sessions/devices, enable MFA, and inspect sensitive actions.
6. **Should passwords change elsewhere?** If reused, recommend changing them directly on those services' official sites.
7. **What if they cannot complete the steps?** Safe account-recovery instructions, support channels, and how to report unrecognized activity.
8. **When is the next update?** Investigation status and official update channels if applicable.

**Never include original passwords, recovery codes, OTPs, peppers, session tokens, or usable recovery secrets inside notifications.** Even if investigators somehow encounter an exposed password, never quote it back to “prove” the incident.

### Sample in-app notice when a chosen password is breached

> This password has appeared in breached-password data and can be easily guessed. Please choose a long, unique password for this account. You can use a password manager to create and save a new password.

Such messaging stays right at password selection without asserting account takeover. Products should block non-compliant passwords **before hashing for storage** when creating credentials.

### Sample alert for evidenced account risk

> We detected signs of unusual login activity on your account. To protect your account, we have required re-verification and may revoke affected sessions. Please open our app or visit our official website using your known address, review recent activity, and set a new password if prompted. We will never ask you to send passwords or verification codes via email or support calls.

Make statements about completed actions **only when the system has genuinely executed them**; never write “all sessions have been revoked” when a revocation job was merely pushed to an unprocessed queue.

### Sample notice for a confirmed password hash exposure

> Our security investigation confirmed unauthorized access to certain authentication data, including password hashes. A password hash is a derived value used to check passwords; it is not a readable plaintext password, though it carries offline guessing risk. We are verifying the exact scope and have applied appropriate account protections. Please visit the in-app security center to view your status, change your password if prompted, and review active sessions. Updates will be published through our official channels.

This notice is **only a structural example**. Tailor wording to confirmed facts: if exfiltration is certain, drop hedging words like “may”; if affected users are not yet delimited, do not state everyone was impacted. Include incident dates, data categories, risks, and support contacts as required.

## 7. Delivery channels: trustworthy without training phishing habits

Adversaries routinely exploit “password breached” news by sending spoofed emails with reset buttons leading to credential-harvesting sites. Therefore, **how notifications are delivered is part of the threat model**.

### Safe notification principles

- Encourage users to **open the app directly or type the familiar website address**, rather than relying on shortened links or unfamiliar email domains.
- If links are included, use verified official domains, clear paths, HTTPS, and open-redirect protections.
- Avoid attachments asking users to run executables, install extensions, or enter passwords on external forms.
- Emails/SMS must never ask users to **reply with passwords, OTPs, backup codes, reset tokens, or login-code screenshots**.
- Provide an in-app security/notification center where users can verify email alerts independently.
- Configure sender authentication and anti-spoofing (SPF/DKIM/DMARC) appropriately, while **not treating a “legitimate-looking” email as absolute proof**.
- Push notifications should show minimal sensitive details, since lock screens can be visible to bystanders.
- Account for screen-reader users, multiple languages, and delayed email delivery.

### What if the contact channel itself is compromised?

When signs suggest the owner's mailbox is compromised, **sending an email to that mailbox alone does not guarantee the owner saw the alert**. The adversary can read/delete emails and keep requesting reset tokens.

Depending on risk, combine in-app alerts, pre-enrolled devices/keys, trusted backup channels, and controlled support processes. Never silently redirect alerts to a phone/email **newly supplied during a recovery request** as if it were an independent trusted channel.

## 8. Tying notifications to verifiable protective actions

A notice demanding a password change fails if users land on broken forms, or if resetting wipes MFA and opens another takeover path.

~~~mermaid
flowchart TD
    A["Breached password / suspicious activity signal"] --> B["Verify and classify risk"]
    B --> C{"Requires immediate intervention?"}
    C -->|Yes| D["Revoke sessions/restrict privileges/force reset per policy"]
    C -->|Insufficient grounds| E["Monitor and assess further"]
    D --> F["Record event and generate tailored notice"]
    E --> F
    F --> G["Send via trusted channel + display in-app"]
    G --> H["User opens official security center"]
    H --> I["Verify authority to change/reset password"]
    I --> J["Hash new password with fresh salt and current cost"]
    J --> K["Commit credential and update sessions/MFA"]
    K --> L["Completion notice + audit"]
~~~

**Not every signal requires a forced reset.** A newly proposed password not yet saved simply needs rejection at the form. Conversely, confirmed plaintext exposure warrants stricter measures than a generic advisory.

### Authenticated password change

When the user holds a trusted session and knows their current password, the change flow typically:

1. Re-authenticates appropriately; high-sensitivity accounts may require MFA.
2. Verifies the current password against the **stored hash**, using the old salt and parameters; **never generate a fresh salt during verification**.
3. Checks the new password meets length, non-breached status, and policy requirements.
4. Generates a **fresh CSPRNG salt** and creates the password hash via Argon2id/bcrypt/scrypt/PBKDF2 per current policy.
5. Atomically updates the credential record with versioning/CAS to prevent concurrent password changes overwriting each other.
6. Revokes/adjusts sessions and tokens per risk evaluation and sends a completion notice.

### Password reset when unable to log in

If forced reset applies or the user lacks access, use a **recovery flow** featuring high-entropy challenges, TTLs, single-use tokens, rate limits, and channel ownership verification. A GET request to a reset link must never alter credentials; email scanners often pre-fetch links. On completion, consume the token **atomically** alongside writing the new hash and adjusting sessions.

Never email **temporary plaintext passwords** and call that safe recovery. Never allow support agents to disable MFA solely because a caller knows an email/birthdate or claims urgency.

## 9. Why must the password change, rather than just changing the salt?

Suppose a copy of an old password hash was stolen. Later, the service rehashes the same plaintext with a fresh salt and higher cost:

~~~text
T0: leakedHash = bcrypt(P_old, salt_A, cost_weak)
T1: currentHash = Argon2id(P_old, salt_B, currentPolicy)
~~~

The live hash is now stronger, yet **the T0 copy still exists**. If an adversary cracks `P_old` from T0 data, they can still enter that password on the account if the user never rotated the plaintext.

Therefore distinguish:

- **Hash upgrade:** updating algorithm/cost/salt improves live storage; requires knowing the valid plaintext at creation time.
- **Actual password rotation:** the user selects a fresh, unique secret instead of continuing to rely on potentially exposed `P_old`.
- **Session revocation:** stops adversaries from keeping existing sessions/refresh tokens.
- **MFA:** adds defense if passwords leak, yet never excuses skipping rotation of a confirmed-compromised password.

**A fresh salt does not make an already-known password secret.** Once T0 data was copied, updating the live database cannot force adversaries to “forget” their copy.

### Password hashing still needs to be strong

| Algorithm | Role when creating new hashes post-incident | Key considerations |
|---|---|---|
| **Argon2id** | Commonly preferred for new systems with vetted salt/memory/time costs | Requires RAM/CPU budgets and concurrent KDF caps |
| **bcrypt** | Suitable where supported, using built-in salts and benchmarked costs | Many libraries process at most the **first 72 bytes** of passwords |
| **scrypt** | Memory-hard password KDF tuned via N/r/p | Monitor RAM and record compatibility |
| **PBKDF2-HMAC** | Fits platform/compliance mandates when properly configured | Primarily CPU-bound; needs unique salts and sufficient iterations |
| **Direct MD5, SHA-1, SHA-256** | Unsuitable for hashing human passwords | Too fast and/or lack required salts/work factors |

Never lower work factors automatically when many users rotate passwords simultaneously post-incident. Instead, manage capacity, prioritize legitimate login paths, rate-limit, and bound KDF queues.

## 10. Notifications must not expose passwords or sensitive data

Checking passwords against breach sources can introduce risk if carelessly built.

**Avoid:**

- Sending user plaintext passwords to external lookup services without proper protective/authorization models.
- Putting passwords, raw reset tokens, peppers, or full credentials into emails, logs, traces, analytics, or support tickets.
- Saving a list of “breached” user plaintext passwords in an internal reporting DB for convenience.
- Sending hashes of active passwords externally under the belief that hashes are always harmless; unsalted fast hashes can be dictionary-cracked.
- Letting clients control lookup service URLs or notification recipient addresses arbitrarily.

**Consider:**

- Using a securely managed local checking dataset with update, access, and trusted-source controls.
- Using a disclosure-limiting lookup protocol (such as **hash-prefix k-anonymity**) when querying external breach sets, after assessing mechanics, metadata, and privacy risks.
- Keeping checks inside protected paths without retaining plaintext longer than needed.
- Storing only necessary **risk state or policy decisions** rather than passwords, e.g., `password_rotation_required` and rule versions.

With prefix-based lookups, crucially **never transmit full hashes or plaintext by default**, never treat disclosure-limiting schemes as complete anonymity, and separate fast hashes used as **breach-list indexes** from password KDFs used to **store credentials**. A source using SHA-1 to index breached passwords **does not** make raw SHA-1 safe for password storage.

## 11. Anti-phishing in notifications and support desks

Adversaries can craft convincing fake notices demanding “verify your account within 10 minutes” at an unofficial login site.

To reduce user deception risk:

| Notification design | Risk level | Better practice |
|---|---|---|
| Email asking users to reply with current password | Very dangerous | Never collect passwords via email/chat/support |
| Email containing shortened links or unfamiliar domains | Easily spoofed/hard to verify | Instruct opening the app or typing official domain |
| Attaching a “password checker tool” to install | Potential malware | Use built-in product features only |
| Support asking user to read OTP or recovery code | Creates takeover path | Secrets entered solely in dedicated auth flows |
| Notice saying only “act now or lose your account” | Pressure makes users skip verification | State action, reason, urgency, and how to verify |
| Message absent from in-app security center | Hard to verify authenticity | Surface event status inside the app when feasible |

**Urgency justifies verifiable protective action, not lowering authentication standards.** When helping users locked out of email or MFA, follow a trustworthy account-recovery flow—never disable protections merely because a caller recites personal details.

## 12. Do not turn notifications into spam or account-enumeration tools

Endpoints such as `/forgot-password`, `/send-security-alert`, or `/resend-verification` can be abused repeatedly to:

- Flood a victim with thousands of emails/SMS messages.
- Probe which emails have accounts via differing responses.
- Spawn multiple reset tokens, confusing email arrival order.
- Exhaust email, KDF, database, or support budgets.

Recommended controls:

1. **Multi-dimensional rate limiting:** by source, account or normalized target identifier, flow, alert type, and global quota.
2. **Deduplication/cooldown:** coalesce identical requests within a sensible window without dropping genuine critical alerts.
3. **Idempotency:** sender retries must not duplicate messages endlessly.
4. **Neutral responses:** on public endpoints, avoid revealing email existence via body, HTTP status, or timing.
5. **Separate system-detected security events** from client-triggered resends; clients must never forge official “breached password” alerts.
6. **KDF cost quotas:** if flows involve password change/reset, prevent unauthenticated requests from running Argon2id/scrypt unboundedly.

Never let rate limits suppress a **truly critical incident alert**. Use priority queues and fallback paths when one contact channel fails.

## 13. Tracking notification states: sent does not mean received

A notification can be **created**, **queued**, **accepted by the email provider**, **delivered to a mailbox**, **opened**, or **acted upon by the user**. These states are not equivalent.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: Decide to notify
    CREATED --> QUEUED: Write outbox
    QUEUED --> PROVIDER_ACCEPTED: Provider accepts request
    PROVIDER_ACCEPTED --> DELIVERED: Delivery signal received
    PROVIDER_ACCEPTED --> BOUNCED: Delivery failed
    QUEUED --> RETRY_PENDING: Retryable send error
    RETRY_PENDING --> PROVIDER_ACCEPTED: Retry within quota
    DELIVERED --> ACTIONED: User completes protective step
    DELIVERED --> UNCONFIRMED: No action observed yet
    BOUNCED --> ALTERNATE_CHANNEL: Handle via alternate channel per policy
~~~

**Never declare “all users successfully notified” merely because an event was inserted or an email API returned HTTP 202.** Providers can accept requests yet messages bounce, hit spam, or arrive late. Conversely, “email opened” does not prove a human read it: mail scanners and tracking blockers skew open rates.

### Conceptual data model

~~~text
credential_security_event
  event_id
  account_id
  event_type                 # breached-password-match / suspected-ATO / confirmed-incident
  evidence_level
  observed_at
  policy_version
  required_action            # rotate / reset / review / notify-only
  action_state               # pending / enforced / resolved

security_notification
  notification_id
  event_id
  account_id
  template_version
  channel
  recipient_reference        # Need not store plaintext email in logs.
  delivery_state
  created_at
  last_attempt_at
  provider_reference
  dedupe_key

security_outbox
  message_id
  notification_id
  delivery_payload_reference # Contains NO password, OTP, or token.
  retry_count
  next_attempt_at
~~~

This schema purely illustrates separating **security decisions**, **notifications**, and **enforcement actions**. Never infer `ACTIONED` just from an email open. Confirm via trustworthy actions like **incremented `credential_version` after a password-change commit**, plus session/MFA updates per policy.

### Consistency when dispatching notifications

When forcing password resets due to an incident, write the **forced-reset state** and **notification outbox** within one short transaction. Workers dispatch asynchronously through quota- and retry-controlled queues. Login restrictions must be **enforced by the auth system**, independent of whether emails arrived.

Separate alert notices from **recovery tokens**. If sending a recovery link, give it high entropy, TTL, single use, URL protection, and resend anti-abuse. An alert email must never automatically grant a full-privilege session.

## 14. Pseudocode: risk classification and notification triggering

This pseudocode shows the **decision and dispatch flow**. It neither dictates an exact sequence for every incident nor serves as production code.

~~~text
function processCredentialRiskSignal(signal):
    requireTrustedSignalSourceAndSchema(signal)
    if isDuplicateSignal(signal.id):
        return alreadyProcessed()

    assessment = classifyEvidenceAndRisk(signal)
    # Never turn a breach-list match into confirmed account takeover automatically.
    requireApprovedPolicyVersion(assessment.policyVersion)

    accountScope = determineAffectedAccountsWithEvidence(assessment)
    for account in accountScope:
        action = chooseProportionateProtection(account, assessment)

        begin short transaction
            recordSecurityEvent(
                account.id,
                assessment.evidenceLevel,
                assessment.safeSummary,
                action,
                assessment.policyVersion
            )
            if action.requiresPasswordRotation:
                markRotationRequiredAndAdvanceSecurityEpoch(account)
            if action.requiresSessionRevocation:
                markRevocationRequirementWithEffectivePolicy(account)
            enqueueSecurityNotificationOutbox(
                account,
                approvedTemplateFor(assessment, action),
                dedupeKey = securityEventAndRecipientKey()
            )
        commit

    return acceptedForDeliveryAndMonitoring()

function deliverSecurityNotification(outboxEvent):
    enforceDeliveryQuotaAndRetryPolicy(outboxEvent)
    recipient = resolveTrustedContactChannel(outboxEvent.accountId)
    message = renderVersionedTemplateWithoutSecrets(outboxEvent)
    sendViaApprovedProvider(message, recipient)
    recordProviderAcceptedOrError()
    # Do not mark DELIVERED merely because provider accepted request.

function completeRequiredPasswordReset(accountId, recoveryProof, newPassword):
    requireValidRecoveryAuthorityAndRateLimits(recoveryProof)
    validateNewPasswordAndBreachedPasswordPolicy(newPassword)
    withBoundedKdfPermit():
        replacement = currentPasswordHasher.hash(
            newPassword, approvedCurrentHashPolicy
        ) # Fresh CSPRNG salt.

    begin short transaction
        requireRecoveryProofStillValidUnusedAndUnexpired(recoveryProof)
        consumeProofAndReplaceCredentialAtomically(accountId, replacement)
        advanceCredentialVersionAndRevocationState(accountId)
        enqueuePasswordChangedNoticeWithoutSecrets(accountId)
    commit

    return safeCompletionResponse()
~~~

**Important note:** recovery tokens can expire while computing the KDF, so change authority must be **re-verified at commit**. If the update fails, never mark the token consumed or send a “password change complete” email. For revoked sessions, downstream token consumers must enforce epochs/revocation rather than updating a DB flag while honoring stale access tokens indefinitely.

## 15. Post-notification monitoring: what proves risk dropped?

Do not use “email open rate” as the sole metric. Systems need metrics tied to **actual protective actions**:

| Metric | Meaning | Interpretation limits |
|---|---|---|
| Confirmed accounts in blast radius | Baseline for knowing whom to notify | Scope may shift as investigations evolve |
| Outbox write rate | Measures dispatch-request creation | Does not prove email delivery |
| Provider accepted/delivered/bounced rates | Tracks delivery channel health | Delivered does not prove user read it |
| Time from detection to forced reset or session revocation | Measures speed of risk-mitigating enforcement | Must verify enforcement downstream |
| Share of users who rotated passwords post-notice | Tracks remediation progress | Does not prove strong new passwords if policy is weak |
| MFA adoption rate post-alert | Measures secondary defense uptake | Does not replace rotating breached passwords |
| Blocked unauthorized logins | Signal of control effectiveness | Distinguish bot traffic from true account compromises |
| Support ticket volume and recovery time | Measures user friction | High volume may indicate overly broad resets |
| Suspected phishing report rate | Spots spoofed-notice campaigns | Never store secrets accidentally sent by users |
| False blocks / locked-out users | Measures cost of preventive policies | Never use security as an excuse for indefinite lockouts |

Telemetry and logs must not include plaintext passwords, recovery codes, tokens, peppers, or full credential hashes unnecessarily. Where incident evidence must be retained, restrict read rights, retention, and usage scope.

## 16. Handling users who miss notices or cannot sign in

Email-only notifications fail when users lose mailbox access, mailboxes are hijacked, or emails bounce. Scenarios to plan for:

- **Email bounces:** fall back to other pre-registered channels per policy; never send secrets to unverified new addresses.
- **Travelers or users lacking SIM access:** offer alternative recovery or risk-calibrated support instead of relying solely on SMS OTP.
- **Privileged accounts:** require higher-assurance recovery; never let basic support disable MFA.
- **Assistive-technology users:** ensure alerts and password-change flows support screen readers, keyboard navigation, and accessible alternatives.
- **Broad forced resets:** allocate KDF and email capacity so valid users aren't trapped in unbounded queues.
- **Long-inactive accounts:** retain risk/forced-reset states upon return rather than assuming unread emails completed remediation.

If a user reports “I never requested a password change,” treat that as a **security signal worth investigating**. Never ask them for passwords or OTPs to check the report; direct them to the security center via the official app.

## 17. Scenario exercises

### Scenario A — Password in corpus, no takeover evidence

Screening finds a user's proposed new password in breached data. The team plans to email: “Your account was taken over by hackers.”

**Analysis:** Overstated conclusion. Reject the password inline at the form, explain it is unsuitable because it appeared in leaked data, and advise picking a unique password. There is no basis to say the current account was compromised.

### Scenario B — Internal hash database copied

Investigation confirms unauthorized access to a credential table using legacy-cost bcrypt. Comms wants to write: “Don't worry, passwords are encrypted.”

**Analysis:** Password hashing is not decryptable encryption, and hashes still face offline guessing risk. The notice must accurately describe hash/salt exposure, evaluate cost strength and salt policies, list remediation steps, and require password changes calibrated to risk. Never claim plaintext leaked without evidence.

### Scenario C — Alert email links to a brand-new domain

Post-incident, marketing sends a campaign from a domain unfamiliar to users with a “Re-enter password” button.

**Analysis:** Easily mistaken for phishing and teaches unsafe habits. Use verified official domains, in-app alerts, instruct users to navigate to the official site manually, and never host password forms on third-party sites.

### Scenario D — Emails queued, tokens unrevoked

Ops reports “all accounts protected” after pushing 50,000 events to the email queue. Refresh tokens on some accounts remain active.

**Analysis:** Queuing alerts does not invalidate sessions. Separate outbox/provider/delivery status from **enforced revocation**. Verify all token-consuming services honor session epochs/revocation policies.

### Scenario E — Rehashing while keeping a known-breached password

A system upgrades low-iteration PBKDF2 to Argon2id with fresh salts, yet never asks users to change passwords confirmed in a breach.

**Analysis:** Stronger hashes resist offline attacks better, yet if original passwords are known or common, attackers can replay them online or elsewhere. Confirmed-insecure passwords require **actual secret rotation** plus login controls.

### Scenario F — Reset link opened by email scanner

An organization sends forced-change emails. A security scanner follows the GET link and the backend automatically consumes the token.

**Analysis:** Real users hit “link already used.” GET should only render the page; token consumption and credential updates must require an intentional POST re-verifying TTL/single-use inside an atomic transaction.

### Scenario G — Notification fatigue causes users to ignore alerts

The system re-sends “password may be breached” emails every time a matching signal arrives, even when an open event exists.

**Analysis:** Deduplicate by event/account/policy with sensible cooldowns. Consolidate status in the security center without suppressing genuine risk escalations or newly confirmed takeovers.

### Scenario H — Support asks for an OTP to “confirm alert”

A user calls support after getting a breached-password notice. The agent plans to ask for their incoming verification code to quickly lock the account.

**Analysis:** Asking for OTPs over calls sets a social-engineering precedent and enables takeovers. Use dedicated verification workflows; staff never need to hear or store secrets. Provide role-restricted, audited risk-lock actions.

### Scenario I — Alert sent only to new email after attacker changed recovery email

An adversary changed the account email and triggered a reset; the system notified only the new email.

**Analysis:** The attacker likely controls the new email. Changing recovery channels is a sensitive event that should notify the **prior trusted channel** when feasible, with a dispute mechanism. Never assume the current email is always independent of an incident.

## 18. Acceptance test suite

| Test case | Expected result |
|---|---|
| New password matches breached dataset | Blocked or handled per policy with calibrated message, without claiming ATO |
| Check finds no match | Never claims “guaranteed never breached” |
| Risk flagged from unverified source | Does not issue confirmed-incident accusation; routes to investigation |
| Confirmed hash leak without plaintext | Describes hashes, salts, and offline risk accurately; never claims plaintext leaked |
| Confirmed plaintext exposure | Triggers urgent response, forced resets, and session management |
| Account has MFA and suspected ATO | Never lets MFA excuse ignoring breached passwords/sessions |
| In-app, email, and official page notices | Consistent content, trusted access paths, no requests for passwords/OTPs |
| Email provider returns accepted only | Never marks delivered or user actioned |
| Email bounces or lacks valid channel | Fallback/escalation per policy; never sends to unverified new addresses |
| Attacker spams resend/security alert API | Rate limits, dedup, quotas, and anti-enumeration hold |
| Multiple outbox retries | No infinite duplicate notices; status and idempotency enforced |
| New password set post-alert | Approved KDF, fresh salt, current cost; verifies cleanly |
| Breached existing password | Policy enforces **plaintext secret rotation**, not just rehashing |
| Expired, wrong-purpose, or used reset token | Safely rejected; cannot replay |
| Email scanner pre-fetches GET link | Does not consume token or mutate credentials |
| Concurrent reset requests with same token | At most one transaction updates credential |
| Credential update conflicts with rehash | CAS prevents overwriting new passwords or restoring old ones |
| Forced reset active before email arrives | Login enforcement keys off security state, not email delivery |
| Post-incident session/refresh token revocation | Enforced across token consumers, not just the database |
| Non-existent account | Public responses leak nothing via body, status, or timing |
| KDF pool saturated during mass reset | Bounded queues; never lowers work factor or stores plaintext |
| Alert sent to old channel after recovery-email change | Appropriate warning/dispute mechanism fires |
| Support handles user phishing report | Never requests passwords/OTPs via chat; follows standard verification |
| User lost email/MFA access | Reliable recovery path without authentication bypass shortcuts |
| Logs, queues, analytics, crash reports | Free of plaintext passwords, recovery codes, raw tokens, peppers |
| Incident scope shifts during investigation | Notices update cleanly with clear versions and timestamps |
| Data-access and audit review | Sensitive views restricted; decision history protected |

Testing must include **unit tests for evidence classification**, **integration tests for credential and notification workflows**, **load tests for mass resets**, UX/phishing exercises, and tabletop drills with support, legal, and InfoSec. Sending one email successfully in staging **does not prove** users are protected.

## 19. Breached-password notification implementation checklist

- [ ] Separate breach-list matches, suspected credential stuffing, ATO, internal hash leaks, and real plaintext exposures.
- [ ] Explicitly state certainty levels, verified scope, and what remains under investigation in notices.
- [ ] Avoid delaying urgent protective actions solely to finish a full narrative, while avoiding over-claiming.
- [ ] Define delivery channels, timing, and legal/contractual obligations for incidents.
- [ ] Direct users to open official apps/sites manually; never request passwords or OTPs via email/chat.
- [ ] Surface alerts in an in-app security center so users can verify authenticity where feasible.
- [ ] Provide clear steps to pick a new, unique password, run breach checks, and discourage reuse elsewhere.
- [ ] Hash new passwords with approved Argon2id/bcrypt/scrypt/PBKDF2, fresh CSPRNG salts, and benchmarked work factors.
- [ ] Enforce change/reset flows with TTL/single-use tokens, MFA protections, and support anti-social-engineering rules.
- [ ] Maintain policies for session/refresh-token revocation and high-privilege account handling calibrated to risk.
- [ ] Never treat rehashing with a fresh salt as eliminating risk from an already-leaked hash copy.
- [ ] Keep breached-password checks from leaking plaintext or full hashes externally when unnecessary.
- [ ] Enforce authorization, rate limits, email/SMS quotas, deduplication, and anti-account-enumeration controls.
- [ ] Persist and sync security events, forced-reset state, outboxes, and delivery state consistently.
- [ ] Never mark “notified” upon mere queuing; track bounces, retries, and alternate contact paths.
- [ ] Measure password-rotation progress and session enforcement, not just email open/click rates.
- [ ] Plan for undeliverable emails, lost MFA, privileged accounts, and spoofed-alert reports.
- [ ] Exclude plaintext passwords, OTPs, recovery tokens, and peppers from audit/telemetry data.
- [ ] Test synthetic incidents, race conditions, consumed challenges, heavy reset loads, false positives, and shifting scope.

**Conclusion:** When passwords face breach risk, user notifications must be **backed by evidence, calibrated in urgency, delivered over trustworthy channels, and tied to actions that genuinely lower risk**. A password matching a leaked dataset does not prove account takeover; a password hash leak does not guarantee plaintext was read. Organizations must communicate these distinctions transparently, guide users toward unique passwords, apply freshly salted and costed password KDFs, protect resets/MFA, and revoke sessions when warranted. **Security notifications are not emails sent to check off a KPI—they are an integral part of restoring and protecting user access.**
