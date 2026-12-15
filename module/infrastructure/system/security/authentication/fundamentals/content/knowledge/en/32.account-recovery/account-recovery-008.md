# Recovery Abuse: Detecting and Preventing Account Takeover via Recovery

> **Chapter:** Account recovery  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity linking, and account recovery. This lesson analyzes how attackers abuse recovery workflows to hijack accounts, bypass MFA, replace authenticators, or maintain access; and explains how to design recovery with appropriate assurance, notifications, delays on sensitive changes, and revocation of affected credentials.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why account recovery is a high-risk authentication path that can become the weakest point in a system.
2. Identify common recovery abuse patterns: email takeover, SIM swap, helpdesk social engineering, account enumeration, recovery code theft, and MFA reset abuse.
3. Distinguish recovery, authentication, re-authentication, identity proofing, and authenticator enrollment.
4. Design recovery policies based on assurance, account type, protected assets, and independent evidence.
5. Protect recovery tokens/codes with entropy, hashing, expiry, single-use, and anti-replay controls.
6. Apply rate limiting, delays, notifications, reviews, and risk signals to reduce takeovers.
7. Revoke downstream sessions, refresh tokens, authenticators, and privileges post-recovery or on suspected compromise.
8. Build helpdesk/admin recovery workflows with separation of duties and auditing.
9. Implement a recovery flow in Java/Spring and build an abuse testing matrix.

## 2. What Is Account Recovery?

**Account recovery** is the process of restoring access when users lose, damage, or lose control of their registered authentication methods. Examples include a forgotten password, a lost TOTP phone, a lost passkey, a lost security key, or lost access to a recovery email or phone number.

Recovery can allow users to:

- Reset a password.
- Enroll a new authenticator.
- Remove or replace a lost authenticator.
- Restore a login session.
- Update a recovery email or phone number.
- Unlock an account.
- Restore administrative privileges or organizational accounts.

This operation alters the root of trust of an account. If recovery is weak, attackers do not need to break passkeys or MFA; they simply abuse the recovery path to replace the victim's authenticators with methods under their own control.

Recovery does not automatically mean the user has proven identity at the highest assurance level. Systems must define what the recovery flow proves, which evidence is accepted, and which permissions reopen once it completes.

## 3. Why Does Recovery Become an Attack Target?

Normal login typically requires an enrolled authenticator and protocol-verified proof. Recovery must work even when the user no longer holds that authenticator. Consequently, systems often create alternative paths via email, SMS, security questions, helpdesk, or identity documents.

These alternative paths can be weaker:

- Recovery email can be compromised independently of the primary account.
- SMS is vulnerable to SIM swapping, forwarding, or carrier social engineering.
- Security questions often have guessable or publicly searchable answers.
- The helpdesk can be manipulated with public personal info or forged records.
- Recovery codes can be photographed, stored in cloud drives, or sent over chat.
- A weak session can be used to change the recovery channel and seize the account long-term.

Recovery abuse occurs when an attacker exploits recovery workflows or evidence to gain unauthorized access, weaken MFA, or alter account-control attributes.

## 4. Threat Model and Trust Boundaries

Recovery often spans multiple parties: user, browser/mobile app, recovery service, email/SMS provider, helpdesk, identity provider, and relying applications. Each party adds a trust boundary.

~~~mermaid
flowchart TD
    U["Account owner"] --> C["Browser / mobile client"]
    C --> R["Recovery service"]
    R --> P["Recovery policy and evidence verifier"]
    P --> E["Email / SMS / recovery code"]
    P --> H["Helpdesk / identity proofing"]
    P --> I["Identity and authenticator store"]
    I --> S["Session and token revocation"]
    I --> N["Security notification"]
    S --> A["Relying apps and APIs"]
    X["Attacker: phishing, SIM swap,<br/>social engineering, automation"] -.-> E
    X -.-> H
    X -.-> C
~~~

Questions to answer:

1. Who is authorized to initiate recovery, and for which accounts?
2. What evidence proves the requester controls the account?
3. Is that evidence independent of the lost credential?
4. Who is authorized to approve MFA resets or recovery channel changes?
5. How are recovery tokens bound to account, purpose, session, and expiry?
6. Post-recovery, how are old sessions, tokens, and authenticators handled?
7. Through which channels is the user notified, and can they contest the transaction?
8. If a recovery provider or helpdesk is compromised, what is the blast radius?

## 5. Distinguishing Recovery from Related Operations

| Operation | Purpose | Key conditions |
|---|---|---|
| Authentication | Prove control over an enrolled authenticator | Valid proof from credential |
| Re-authentication | Re-verify close to the time of an action | Existing authenticator and freshness policy |
| Account recovery | Restore access when methods are lost | Recovery evidence per assurance policy |
| Identity proofing | Verify real-world identity or identity attributes | Defined evidence and proofing workflow |
| Authenticator enrollment | Bind a new authenticator to an account | Sufficiently trusted session and registration proof |
| Password reset | Replace current password | Purpose-bound recovery grant/token |
| MFA reset | Remove/replace MFA authenticator | Higher assurance or supplemental review |

An email link may authorize resetting a password per policy, yet not automatically suffice to delete all passkeys or restore admin access. Each operation needs its own assurance baseline.

## 6. Common Recovery Abuse Patterns

### 6.1. Email Account Takeover

Attackers compromise a recovery mailbox via phishing, password reuse, malware, or weak recovery on the email provider itself. They then request a password reset and intercept the recovery link.

Controls:

- Do not treat email as sole evidence for sensitive recovery.
- Protect recovery email with MFA/passkeys and change alerts.
- Send notifications to the old channel when the recovery email changes.
- Never allow changing recovery email and immediately resetting MFA within the same weak session.
- Enforce delays/reviews for high-impact changes.

### 6.2. SIM Swap and SMS Interception

Attackers persuade a mobile carrier to port a phone number to an attacker-controlled SIM/eSIM, or abuse forwarding/message theft. SMS recovery messages then route to the attacker.

Controls:

- Never use SMS as the sole method for sensitive or admin accounts.
- Use passkeys/security keys or stronger methods as recovery paths where possible.
- Monitor phone number/SIM change signals from legitimate trusted sources, treating them as risk signals.
- Notify previously registered channels whenever a phone number changes.
- Enforce a waiting period before a newly changed number can be used for sensitive recovery.

### 6.3. Helpdesk Social Engineering

Attackers call support, impersonate an employee or account owner, and cite a lost device, travel, or an emergency to demand an MFA reset.

Controls:

- Never rely on public personal information as evidence.
- Enforce a multi-step verification workflow grounded in authoritative records and independent evidence.
- Separate request intake agents from privileged reset approvers.
- Record calls/logs per policy while protecting data.
- Never let support staff skip controls due to time pressure.
- Perform callbacks to previously registered contacts/channels; never treat an attacker-supplied callback number as evidence.
- Scope helpdesk permissions strictly by role and account tier.

### 6.4. Account Enumeration

Attackers probe large lists of emails/usernames to discover which accounts exist, which recovery channels are configured, or which MFA types are enrolled.

Controls:

- Keep public responses uniform in wording and structure.
- Avoid timing differences that betray account existence.
- Rate-limit across multiple dimensions, not just IP.
- Never display full recovery email/phone values; mask partially per policy.
- Never leak authenticator counts or enrolled factor types to unauthenticated callers.

### 6.5. Recovery Code Theft

Recovery codes get photographed, saved in cloud drives, pasted into chat, or stolen from compromised devices.

Controls:

- Single-use codes with high entropy.
- Store only verifiers/hashes; never store plaintext for re-viewing.
- Display the set once and instruct users on safe storage.
- Invalidate all old codes whenever a new set is generated.
- Notify whenever a code is consumed or a code set is regenerated.

### 6.6. MFA Reset Abuse

Attackers exploit a weak recovery flow to strip a victim's strong authenticators and enroll their own.

Controls:

- Require higher assurance for MFA resets than for password resets.
- Require independent evidence or review when all factors are lost.
- Send alerts to the old channel.
- Revoke active sessions/tokens and enforce delays on sensitive changes.
- Never allow one recovery grant to cover password reset, MFA reset, and email changes simultaneously.

## 7. Recovery Evidence and Assurance

No single recovery method fits all accounts. Policy must weigh sensitivity, asset value, loss likelihood, and the impact of mis-granting access.

| Evidence | Value and limitations |
|---|---|
| Still-controlled passkey/security key | Strong evidence if assertion is valid and credential uncompromised |
| Unused recovery code | Usable per policy; bearer secret requiring anti-replay |
| Email link | Proves mailbox control at that moment; does not definitively prove identity |
| SMS OTP | Can assist low-risk recovery; vulnerable to SIM swap/interception |
| Helpdesk knowledge questions | Weak when relying on public or guessable info |
| Identity document/proofing | Can support proofing per workflow; requires anti-forgery and PII protection |
| Manager approval | A workflow control, not automatic identity proof |
| Device/session context | Supporting signal; does not replace proof-of-possession |

Do not stack multiple weak factors sharing the same compromise path and label that high assurance. For instance, email and SMS might both be hijacked via a single social-engineering attack; two channels are not necessarily independent.

### Recovery Assurance Must Match the Action

- Password reset: can use recovery proof per risk tier.
- Adding a new passkey: bind enrollment to account/session with appropriate step-up.
- Removing all MFA: requires high assurance, review, or supplemental proofing.
- Recovering an admin account: requires dedicated workflow, independent approval, and auditing.
- Changing recovery email/phone: protect the old channel and enforce a delay before the new channel can drive sensitive recovery.

## 8. Secure Recovery Tokens

Recovery links usually carry a bearer token. Anyone possessing a valid token can attempt to complete the associated recovery action.

Tokens must:

- Be generated with a CSPRNG and sufficient entropy.
- Be bound to a specific account and a specific purpose.
- Have a short validity window aligned with risk.
- Be single-use and consumed atomically.
- Contain no PII or directly readable privilege claims.
- Be stored server-side only as hashes/verifiers where feasible.
- Never appear in logs, analytics, referrers, or tickets.
- Be invalidated if password/recovery state changes or a newer token supersedes them per policy.

~~~text
Recovery grant:
  account_id = A-104
  purpose = PASSWORD_RESET
  token_hash = SHA256(random_token)
  created_at = server_timestamp
  expires_at = short_deadline
  consumed_at = null
  state_version = 12
~~~

A token issued for `PASSWORD_RESET` must never be accepted for `REMOVE_ALL_AUTHENTICATORS`. Purpose binding stops a recovery proof from being escalated to a higher-privilege action.

### Hashing Tokens

Recovery tokens typically carry high random entropy; storing a secure hash limits damage on database disclosure. When a user submits a token, the server hashes the input and matches it against the stored verifier.

Never use weak hashes or low-entropy tokens. If a token is a short guessable code, apply suitable password hashing/KDF or strict rate limiting; better yet, design tokens with high entropy so offline/online brute force is infeasible.

## 9. Recovery Flow and One-Time Consumption

A recovery flow can include:

1. User requests recovery.
2. Server returns a response revealing nothing about account existence.
3. Server checks rate limits, account state, and recovery policy.
4. Server creates a grant scoped to purpose and account, storing hash and expiry.
5. Notification is sent via a verified channel per policy.
6. User opens the link or submits the code.
7. Server checks hash, expiry, purpose, account state, and risk constraints.
8. User executes the permitted action.
9. Server atomically consumes the grant and updates credential/account state.
10. Server revokes appropriate sessions/tokens, notifies, and writes audit logs.

~~~mermaid
sequenceDiagram
    autonumber
    actor User
    participant App as Recovery UI
    participant R as Recovery service
    participant Store as Recovery store
    participant Notify as Verified channel

    User->>App: Request recovery
    App->>R: Submit identifier
    R->>R: Apply generic response and rate limits
    R->>Store: Create purpose-bound one-time grant
    R->>Notify: Send recovery link/code if policy allows
    Notify-->>User: Recovery instruction
    User->>App: Present token and complete proof
    App->>R: Submit recovery token + new credential
    R->>Store: Lock and validate pending grant
    R->>R: Verify purpose, expiry, account and risk policy
    R->>Store: Consume grant and update account
    R->>Store: Revoke sessions/tokens as required
    R-->>App: Recovery result
    R->>Notify: Send completion/security alert
~~~

One-time consumption must execute via a transaction or conditional update. If two concurrent requests submit the same token, only one may succeed.

## 10. Password Reset Must Not Automatically Reset MFA

A common design flaw is bundling every recovery action into one shared workflow. Password resets, email changes, MFA resets, and admin recoveries carry very different impacts.

Policy should distinguish:

| Action | Risk | Additional controls |
|---|---|---|
| Password reset | Attacker could take over password login | Purpose-bound token, rate limits, revoke sessions per policy |
| Change recovery email | Attacker controls future recovery channel | Verify new channel and notify old channel; delay |
| Reset TOTP | Removes a factor from the account | Higher assurance, revoke old seed, notify |
| Delete all passkeys/security keys | Strips phishing-resistant protection | Strong proof/review, never email link alone |
| Admin recovery | Control-plane compromise risk | Dual control, identity proofing, and break-glass policy |

A grant issued for password reset must never be escalated by adding `action=RESET_MFA` in the request body. The server must read the purpose from its stored record and enforce separate policies.

## 11. Recovery Delays and Cooling-Off Periods

A **recovery delay** is a waiting period before a sensitive change takes effect. It gives the rightful account owner time to spot alerts and contest unauthorized requests.

Delays can apply to:

- Changing recovery email/phone.
- Removing all authenticators.
- Enrolling a new authenticator after weak recovery.
- Recovering admin accounts.
- Elevating privileges right after credential changes.

Delays are not authentication evidence and do not replace step-up authentication. They serve as a containment measure reducing immediate attacker gain.

Policies must specify:

- Delay duration by risk tier and account type.
- Which events allow cancelling or freezing the request.
- Notifications to both old and new channels.
- Which actions are restricted during the waiting window.
- Handling when the user has also lost the old notification channel.
- Emergency handling with independent review.

Avoid mechanically applying long delays to every user, as that can lock legitimate users out. Offer controlled alternative recovery paths calibrated to impact.

## 12. Notifications and Contesting Recovery

Notifications should be sent when:

- Recovery is requested.
- A recovery token is used.
- A password is reset.
- MFA/passkeys are removed or added.
- Recovery email/phone changes.
- Recovery is cancelled or blocked due to suspected abuse.

Notifications should:

- Go to previously verified channels whenever possible.
- Exclude recovery tokens, OTPs, or secrets.
- State the action, timestamp, and how to reach official channels.
- Provide a way to report "I did not make this request."
- Avoid links capable of directly resetting MFA when the user merely wants to report abuse.

If a user reports a request they did not make, enforce containment: hold changes, revoke recovery grants, revoke suspicious sessions, require reauthentication, and escalate for review if warranted.

Notifying only a newly added channel is insufficient; an attacker may control that exact channel. The old channel is an essential warning path, though cases where it is also lost must be handled carefully.

## 13. Rate Limiting and Anti-Automation

Recovery endpoints are frequent targets of automated abuse:

- Trying many usernames/emails to enumerate accounts.
- Triggering high volumes of emails/SMS to incur costs or harass victims.
- Brute-forcing OTPs or recovery codes.
- Generating numerous recovery grants for one account.
- Distributed attacks across many IPs.
- Automated bots probing tokens or forcing account lockouts.

Controls:

- Rate-limit by normalized account identifier, IP/network, device/session, and globally.
- Cap active pending recovery grants per account.
- Enforce cooldowns between email/SMS dispatches.
- Limit token/code verification attempts with backoff.
- Uniform public responses to curb enumeration.
- Distributed monitoring and cross-account pattern detection.
- Defend against SMS/email bombing with quotas and abuse detection.
- Do not permanently lock accounts simply because attackers flood recovery requests.

IP-only rate limiting fails against botnets, while account-only rate limiting lets attackers lock out victims. Combine multiple dimensions with safe unlock mechanisms.

## 14. Helpdesk and Manual Recovery

The helpdesk can be a valid recovery path for enterprise accounts, yet it is routinely targeted by social engineering. Support agents should never judge identity based on caller confidence, job title, or internal trivia attackers can discover.

### Process Controls

1. Identify request type and privilege tier requiring recovery.
2. Verify account ownership via approved independent sources.
3. Never rely on manager name, employee ID, birth date, or public info as sole evidence.
4. Use callbacks to pre-registered contacts or controlled proofing workflows.
5. Separate intake agents from approvers for privileged resets.
6. Restrict the helpdesk to opening recovery requests; only the service/policy engine decides whether to issue grants.
7. Audit agent, approver, reason, evidence types checked, and outcome.
8. Notify users via old channels on changes.
9. Revoke temporary access and verify post-completion.

### Dual Control

For admin accounts or high-impact systems, require two independent approvers. Dual control lowers the risk of a single compromised or manipulated staff member, though it does not replace identity proofing and must not degrade into rubber-stamping.

## 15. Recovery for Passkeys and Security Keys

Passkeys may sync across devices via credential providers or remain bound to a specific authenticator depending on the ecosystem. A user losing one device may still hold a passkey on another device or a backup key.

Recovery should guide users to:

- Try another enrolled authenticator/passkey.
- Use a backup security key if available.
- Check synced passkey devices they still control.
- Use recovery codes or an approved proofing workflow if no authenticators remain.

Do not automatically wipe every passkey when a user reports losing one device. If theft or account compromise is suspected, revoke affected credentials by scope, revoke sessions/tokens, and require reauthentication.

In WebAuthn, the server stores the public key and credential metadata. Revoking a credential marks it inactive on the server; remotely erasing private keys on an authenticator is neither needed nor universally possible.

## 16. Recovery Codes and Backup Codes

Recovery codes are typically generated in sets. Each code must:

- Be sufficiently random and unguessable.
- Be single-use.
- Be stored as a hash/verifier.
- Track `used`/`revoked` status.
- Invalidate all prior codes when a new set is created.
- Never be re-sent in plaintext after initial display.

If a user loses their code set, route them through another recovery flow; never provide a "view old recovery codes" feature pulling from the database.

Recovery codes must not become an everyday sign-in method or a helpdesk bypass where staff read codes out of a system. If a user suspects code exposure, revoke the entire set and generate a fresh set after strong authentication.

## 17. Sessions, Tokens, and Authenticators After Recovery

Post-recovery, decide which old credentials remain trustworthy:

- Current session may be revoked to force fresh sign-in.
- Other sessions may require revoking all if compromise prompted recovery.
- Refresh token families must be revoked so attackers cannot mint new tokens.
- Self-contained access tokens may stay valid until `exp` unless introspection, denylists, or version checks apply.
- Old TOTP seeds must be invalidated upon TOTP reset.
- Lost passkeys/security keys must be marked revoked.
- Old recovery codes must be consumed or revoked.
- Downstream API keys, app passwords, or credentials may need rotation if exposed.

Not every password reset mandates logging out every device in every system; policy should weigh recovery cause and risk. When account takeover is suspected, prioritize containment and revoke potentially attacker-controlled sessions and credentials.

### Recovery Must Not Leave Attacker Sessions Alive

If an attacker established a session prior to the victim's recovery, merely changing the password may leave the attacker's session active. Revoke active sessions per policy, increment account/session versions, or apply equivalent mechanisms to block old credentials.

## 18. Risk-Based Recovery and Waiting Periods

The recovery service can factor in:

- Time of last recovery.
- Recent email/phone modifications.
- Recent authenticator or password changes.
- Failed recovery attempt counts.
- Session age and authentication freshness.
- Active device-bound credentials.
- Abuse signals from email/SMS/helpdesk.
- Account type and privilege level.

Signals like IP, location, and `User-Agent` are risk inputs, not identity proof. Do not lock accounts solely because a user travels or switches networks.

Policy examples:

| Situation | Suggested action |
|---|---|
| User still has another enrolled passkey | Authenticate with that passkey, then handle the lost method |
| User holds a valid recovery code | Allow recovery within code scope, then notify |
| Recovery email recently changed | Delay before the new email can authorize MFA resets |
| Burst of recovery requests from unusual sources | Rate-limit, restrict, or escalate to review |
| Admin account lost all factors | Proofing workflow and dual control |
| Confirmed credential compromise | Containment, revoke sessions/tokens, and high-assurance recovery |

## 19. Java/Spring: Recovery Grant Model

The following example illustrates persisting a recovery grant with purpose, account, token hash, and expiry. This covers application modeling; email/SMS dispatch and proof verification must integrate appropriate providers.

~~~java
enum RecoveryPurpose {
    PASSWORD_RESET,
    TOTP_RESET,
    AUTHENTICATOR_REPLACEMENT,
    RECOVERY_CONTACT_CHANGE
}

enum RecoveryStatus {
    PENDING,
    CONSUMED,
    REVOKED,
    EXPIRED
}

record RecoveryGrant(
    UUID id,
    UUID accountId,
    RecoveryPurpose purpose,
    byte[] tokenHash,
    Instant expiresAt,
    RecoveryStatus status,
    long accountSecurityVersion
) {}
~~~

### Creating Recovery Tokens

~~~java
@Service
class RecoveryGrantService {
    private final SecureRandom random = new SecureRandom();
    private final RecoveryGrantRepository grants;
    private final RecoveryNotifier notifier;

    RecoveryGrantService(
            RecoveryGrantRepository grants,
            RecoveryNotifier notifier) {
        this.grants = grants;
        this.notifier = notifier;
    }

    void requestRecovery(UUID accountId, RecoveryPurpose purpose) {
        byte[] raw = new byte[32];
        random.nextBytes(raw);

        String token = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(raw);

        byte[] tokenHash = sha256(token);
        Instant expiresAt = Instant.now().plus(Duration.ofMinutes(15));

        RecoveryGrant grant = grants.createPending(
            accountId,
            purpose,
            tokenHash,
            expiresAt
        );

        notifier.sendRecoveryInstruction(grant, token);
    }

    private byte[] sha256(String token) {
        try {
            return MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
~~~

This example generates 256-bit random tokens, making a SHA-256 verifier appropriate for high-entropy tokens; never apply this storage approach to passwords or short guessable codes. The raw token is passed only to the notifier for one-time delivery, never persisted in plaintext or logged.

### Consuming Tokens Once

~~~java
@Transactional
void completePasswordReset(String rawToken, String newPassword) {
    byte[] suppliedHash = sha256(rawToken);
    RecoveryGrant grant = grants.lockPendingByHash(suppliedHash)
        .orElseThrow(InvalidRecoveryException::new);

    if (grant.purpose() != RecoveryPurpose.PASSWORD_RESET
            || grant.status() != RecoveryStatus.PENDING
            || grant.expiresAt().isBefore(Instant.now())) {
        throw new InvalidRecoveryException();
    }

    accountSecurity.requireVersion(
        grant.accountId(),
        grant.accountSecurityVersion()
    );

    passwordService.setNewPassword(grant.accountId(), newPassword);
    grants.consumeAtomically(grant.id());
    sessionService.revokeSessionsByRecoveryPolicy(grant.accountId());
    refreshTokenService.revokeByRecoveryPolicy(grant.accountId());
    audit.recordRecovery(grant.accountId(), "PASSWORD_RESET", "COMPLETED");
}
~~~

This is pseudocode: the repository must lock/consume the grant via conditional update so only one request succeeds; `passwordService` must use proper password hashing; session/token revocation may span distributed systems requiring outbox/retry and partial-state handling. Never pass the raw token into audits. Never let a request body alter the grant's purpose.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Email as sole proof for MFA reset | Email takeover leads to full account hijack | Higher recovery assurance and independent evidence |
| Password reset automatically wipes MFA | Attackers bypass strong factors | Separate purposes and policies per action |
| Non-expiring recovery tokens | Exposed links stay valid long-term | Short TTL and state-change revocation |
| Reusable recovery tokens | Replay and repeated resets | Atomic one-time consumption |
| Storing plaintext tokens | Database leak grants recovery capability | Store hashes/verifiers |
| Responses leaking account existence | Account enumeration | Generic responses and rate limits |
| Helpdesk resetting MFA using personal info | Social engineering takeover | Independent proofing, dual control, and audit |
| Clearing only cookies post-recovery | Attackers keep old sessions | Server-side session/token revocation |
| Allowing newly changed email/phone immediate full recovery | Attacker switches channel then resets MFA | Verify, notify old channel, and cooling-off |
| Treating SMS as phishing-resistant | SIM swap/interception | Use passkeys/security keys for high assurance |
| Storing plaintext recovery codes | Database leak exposes backup codes | Hashing, single-use, and rotation |
| Missing notifications | Owners fail to notice takeovers | Alert previously verified channels |
| IP-only rate limiting | Botnet bypass or collateral user lockouts | Multi-dimensional throttling and abuse detection |
| No partial-failure handling | Users assume all tokens/sessions were revoked | Outbox/retries, explicit pending states, and auditing |

## 21. Recovery Abuse Testing Matrix

| Test case | Expected outcome |
|---|---|
| Non-existent identifier sent to recovery | Response does not disclose account existence |
| Burst of recovery requests for one account | Rate-limited/cooled down and pending grants capped |
| Invalid recovery token | Rejected without altering account |
| Expired token | Rejected |
| Already used token resubmitted | Rejected |
| Two concurrent requests using same token | Only one succeeds |
| `PASSWORD_RESET` token used for `TOTP_RESET` | Rejected |
| Account security version changed post-issuance | Old token invalidated per policy |
| Recovery email recently changed | Cooling-off or step-up enforced per policy |
| SMS code after SIM-swap signal | Risk policy applied; SMS not accepted as sole proof |
| Helpdesk agent resets admin MFA without approver | Rejected |
| Already used recovery code | Rejected on subsequent attempts |
| New recovery code set generated | Old code set revoked |
| Password reset after suspected takeover | Sessions/tokens revoked per containment policy |
| Old refresh token post-recovery | Authorization server rejects if revoked |
| Old access JWT post-recovery | Handled per revocation/version/introspection/lifetime policy |
| User reports uninitiated recovery | Pending changes held/revoked and incident created |
| Email/SMS provider timeout | Recovery not marked complete until required dispatch/verification finishes |
| Alert sent solely to new channel | Test catches missing alert to old channel per policy |
| Recovery grant logged | Secret scanner flags it; logs must be redacted |
| Attacker probes many accounts across many IPs | Multi-dimensional abuse controls detect it |
| Legitimate user changes networks or travels | Not auto-locked solely based on IP/geolocation |
| Admin account recovery | Requires proofing/dual control and auditing |
| Partial token revocation failure | UI/API reports pending/partial with monitored retry |

Test in test environments using simulated accounts, emails, phone numbers, and tokens. Never place real recovery links, OTPs, recovery codes, or real identity data into tickets or logs.

## 22. Analytical Case Studies

### Case A: Email Takeover Leading to MFA Reset

An uses email as their sole recovery channel. An attacker compromises the mailbox, resets the password, deletes TOTP, and enrolls their own passkey.

**Analysis:** the recovery chain shares a single trust root—email. Separate password resets from MFA resets, require higher assurance to delete authenticators, notify old channels, and revoke old sessions/tokens.

### Case B: Helpdesk Manipulation

An attacker calls support knowing An's manager's name and employee ID. Helpdesk resets MFA after hearing a lost-phone story.

**Analysis:** internal trivia is not independent proof. Require proofing workflows, callbacks to pre-registered contacts, dual control for sensitive accounts, and auditing of agents and approvers.

### Case C: Recovery Token Replay

A password reset link is captured in proxy logs. An attacker submits the token after the user has already set a new password.

**Analysis:** tokens must be single-use and consumed atomically. Post-reset, bump security version or revoke old grants; redact logs and scope any token exposure.

### Case D: Attacker Changes Recovery Email and Waits

An attacker with a weak session changes the recovery email to their own mailbox. The system activates the new email immediately.

**Analysis:** verify the new email, notify the old channel, and enforce cooling-off for sensitive actions. When compromise signals appear, hold changes and revoke suspicious sessions.

### Case E: User Loses All Authenticators

An admin loses both phone and security key. The helpdesk proposes sending an SMS alone to reset MFA.

**Analysis:** admin accounts carry a large blast radius. Enforce dedicated proofing workflows, dual approval, controlled break-glass methods, and notifications/audits. SMS must never automatically substitute for high assurance.

## 23. Design and Operations Process

Before releasing a recovery flow, define:

1. Which recovery scenarios are supported and which actions may be performed?
2. What assurance baseline and independent evidence apply to each purpose?
3. What trust boundaries govern email, SMS, recovery codes, helpdesk, and identity proofing?
4. Do responses prevent account enumeration?
5. Do recovery tokens have high entropy, hashing, short TTL, purpose binding, and single-use consumption?
6. Are active grant caps, rate limits, and multi-dimensional cooldowns enforced?
7. Do email/phone/MFA changes trigger old-channel notifications and cooling-off?
8. Are freshly completed recoveries restricted further until new authenticators are enrolled?
9. Under which policy are old sessions, refresh tokens, access tokens, and authenticators revoked?
10. Does the helpdesk enforce separation of duties, dual control, and auditing?
11. Do service/provider outages produce clear partial/pending states and safe retries?
12. Are there reporting paths for uninitiated recovery and containment workflows?
13. Are PII, recovery codes, tokens, and logs protected per retention policies?
14. Are email takeover, SIM swap, helpdesk social engineering, and MFA reset abuse rehearsed?

## 24. Key Takeaways

- **Recovery is a critical authentication path.** If substantially weaker than login, attackers will target recovery to bypass MFA.
- **Separate purpose and assurance.** Password resets must not automatically permit MFA resets, recovery channel swaps, or admin recovery.
- **Email/SMS/helpdesk have limits.** Never use a single weak channel as sole proof for high-impact actions.
- **Recovery tokens must be random, purpose-bound, short-lived, and single-use.** Store verifiers/hashes, consume atomically, and prevent replay.
- **Old-channel alerts and cooling-off help detect and mitigate takeovers.** They do not replace proofing.
- **The helpdesk requires workflows and separation of duties.** Never approve based on public personal info or urgency pressure.
- **Post-recovery, examine sessions, refresh tokens, access tokens, and old authenticators.** Changing a password does not automatically terminate attacker sessions.
- **Rate limits must stop automation without creating easily weaponized lockouts.**
- **Risk signals are not identity proof.** IP and geolocation only inform policy.
- **Privileged account recovery requires higher assurance and auditing.**

Secure account recovery restores control to the rightful subject with only the necessary privileges while invalidating access paths an attacker may control. When purpose, evidence, tokens, delays, notifications, and revocation are designed as one cohesive lifecycle, recovery ceases to be a shortcut past authentication controls.
