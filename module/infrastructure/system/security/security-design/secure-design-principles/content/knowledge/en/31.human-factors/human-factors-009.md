# Designing Recovery for Users

> **Context:** This lesson belongs to the **Human factors** chapter of module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Its focus is applying least privilege, secure defaults, defense in depth, trust-boundary identification, and attack surface reduction to access recovery. Recovery must be strong enough to resist account takeover while remaining clear enough that a user experiencing an issue can still complete it.

## 1. Recovery Is Part of the Authentication System

**Recovery** (regaining access) is the set of workflows helping an account owner restore service access when normal authentication cannot be completed: forgotten passwords, lost passkey devices, lost MFA apps, changed phone numbers, lost email access, or suspected account compromise.

Recovery is often a low-frequency path with high impact: if an attacker bypasses recovery, primary login protections become meaningless. Conversely, if recovery is overly hard or inaccessible, legitimate users get locked out permanently, pressuring support staff and incentivizing unsafe workarounds.

Design goals must achieve four things simultaneously:

1. **Right person:** only someone presenting commensurate proof may modify authentication factors or regain control.
2. **Right permissions:** recovery proof authorizes only the specific recovery action, never automatically granting full login-session privileges.
3. **Right timing:** proofs expire and are single-use; sensitive changes may require supplemental checks or waiting periods.
4. **Right experience:** users understand current status, have a safe path forward, and retain reasonable options when one channel is lost.

### Cases to Distinguish

| Scenario | Actual Problem | Handling Approach |
| --- | --- | --- |
| Forgot password, still has MFA | Lost one login secret | Reset password with sufficient proof; retain or re-verify MFA per policy |
| Lost phone, still has passkey on another machine | Lost one auth method | Sign in via working method and replace the device |
| Lost MFA, still remembers password | Cannot complete second factor | Use backup codes or an MFA replacement flow with commensurate assurance |
| Lost both password and MFA | No normal sign-in path remains | Use pre-prepared backup recovery or stepped-up verification |
| Recovery email no longer accessible | Notification/proof channel lost | Switch to an independent method; never blindly trust phone numbers or support staff |
| Account shows signs of compromise | Current proofs may be in attacker’s hands | Temporarily restrict sensitive actions, verify further, inspect sessions and logs |

**Common confusion:** resetting a password, replacing MFA, changing an email address, and unlocking an account are distinct actions. Clicking one email link must never serve as a blanket license for all of them.

## 2. Start from the Threat Model and Trust Boundaries

Good recovery design answers: what does the system trust, where does proof come from, who can control that channel, and what may the user do after verification?

### Assets to Protect

- Account ownership, personal data, billing details, and stored secrets.
- Authentication factors: passwords, passkeys, security keys, TOTP, backup codes, registered devices.
- Recovery channels: email, verified devices, offline recovery codes, support procedures.
- Active sessions and tokens, which may stay alive after password changes unless clear revocation policies exist.
- Security change evidence and history, supporting investigations and disputes.

### Trust Boundaries

| Boundary | What Must Not Be Trusted Blindly | Required Controls |
| --- | --- | --- |
| Browser → recovery API | Entered email, current device, IP address, confirmation fields | Server-side checks; rate limiting; neutral responses |
| Email/SMS → recipient | Is the current reader the owner? Is the device shared, SIM-swapped, or compromised? | Evaluate assurance level; require extra proof for critical factor edits |
| Link/code → recovery session | Is the code valid, scoped, unused, and uncompromised? | Unpredictable tokens, expiry, single-use, server validation |
| Recovery session → account | Does recovery proof justify full access? | Restrict session strictly to granted action; require extra checks when needed |
| Support agent → system | Could the agent be tricked or abuse rights? | Authorization, structured verification, independent approval, audit trail |
| System → user | Could notices be missed or read by attackers? | Minimal content, dedicated alert channels, way to dispute changes |

### What Can Attackers Do?

1. **Account enumeration:** probing many email addresses to discover valid accounts.
2. **Channel hijacking:** taking over mailboxes, SIM swapping, gaining access to phones or open sessions.
3. **Phishing users:** spoofing urgent alerts, asking for OTP codes, or luring users to fake links.
4. **Support abuse:** impersonating account owners and claiming urgency to skip verification steps.
5. **Replay or racing:** reusing consumed codes, firing parallel requests, automated brute-forcing.
6. **Denial of service:** triggering mass recovery flows to lock out, spam, or exhaust real users’ verification attempts.

Crucially, **recovery channels are not necessarily independent from login channels**. If a user reads email on a compromised phone, sending another code to that same phone does not yield two independent factors. Assurance must consider whether an attacker can control multiple proofs at once.

## 3. Security Invariants to Uphold

Before sketching screens, agree on non-negotiable rules:

1. **Never grant broad access from a single weak signal.** Email recovery may suffice for a low-risk account per policy, yet never automatically authorizes replacing MFA, transferring assets, or taking admin privileges.
2. **Never infer identity solely from easily known facts.** Names, birth dates, public phone numbers, secret questions, and emailed ID photos carry severe limits; never treat them alone as definitive proof.
3. **Never rely on a single fallback path.** Users should be able to prepare backup codes, a second passkey, a backup security key, or options suited to their account tier.
4. **Never turn a recovery token into a general access token.** Post-verification, grant narrow permissions strictly for the needed action and close the flow upon completion.
5. **Never reuse proofs.** Tokens must expire, be consumed atomically, and bind to purpose and context.
6. **Never leak accounts through error messages.** Keep initiation responses uniform even for nonexistent addresses; curb obvious timing or secondary-channel differences.
7. **Never disable protections just to cut support volume.** When proof is insufficient, route into a safe restricted branch and offer an appeals process.
8. **Never leave users uninformed during critical changes.** Send appropriate notices, support activity review, and allow disputing suspicious requests.
9. **Never write secrets into telemetry.** Never log OTPs, full links, recovery codes, passwords, cookies, or raw tokens.
10. **Never let parallel operations break guarantees.** Handle concurrent recovery sessions, dual MFA edits, or simultaneous email changes consistently.

These invariants directly express **least privilege**, **secure defaults**, **defense in depth**, **separation of duties**, and **fail-secure** design.

## 4. Preparing Recovery During Account Registration

Recovery design should not start after a user has lost every authentication method. Registration and routine logins are the right times to build fallback paths.

### Mechanisms to Consider

| Method | Strengths | Limits and Caveats |
| --- | --- | --- |
| Backup passkey / security key | Preserves strong cryptographic proof without passwords | Must support registering multiple devices/keys and guide safe storage |
| One-time recovery codes | Works when phone is lost; storable offline | Display once, store server-side via safe derivation, revoke after use |
| Active trusted session | Helps add new factors after step-up verification | Session could be hijacked, stale, or on a shared device |
| Verified email channel | Common, accessible, useful for alerts | Mailboxes can be hijacked; do not assume strong independence |
| Controlled support flow | Handles total loss of self-service paths | Resource-heavy, prone to social engineering; needs monitoring and two-person checks for high risk |

Example in security settings:

> **Save a recovery option before you need it.** Add a passkey on a second device or store your recovery codes somewhere safe. Each code works once. Our service will never ask for these codes by phone, email, or chat.

Interfaces should show which methods are configured, which may become unreachable, and how to test fallbacks. Adding, removing, or regenerating recovery codes requires commensurate authentication and change alerts.

**Trade-off:** forcing every account to register multiple hardware devices excludes single-device users. Offer several risk-equivalent options instead of one rigid path for everyone.

## 5. Matching Assurance Levels to Actions and Risk

No single “verification code” fits every account type. Identify the requested action first, then select the right combination of evidence and controls.

| Action / Circumstance | Main Risk | Illustrative Controls |
| --- | --- | --- |
| Password reset on standard personal account | Outsider controls recovery channel | Time-limited single-use link, alerts; extra checks when anomalies appear |
| Replace or remove existing MFA | Downgrading protection so attacker can sign in | Pre-issued recovery codes or independent factor; consider waiting period and before/after alerts |
| Change recovery email | Redirecting future account control | Verify new channel, alert old channel, step-up auth per risk |
| Recovery for admin accounts | Can impact many users and systems | Stronger proof, independent approval workflow, restricted actions, audit logs |
| Recovery with multiple takeover indicators | Attacker may hold part of the proofs | Hold sensitive tasks, review evidence, revoke sessions per policy, guide incident steps |

Parameters like short link lifetimes, waiting periods, attempt caps, and verification steps **must come from your threat model and service characteristics**, not arbitrary copied numbers. Waiting periods help catch takeovers, yet legitimate users facing real emergencies or wrongful lockouts still need urgent escalation paths.

## 6. Standard Recovery Flow and State Machine

A flow can be structured in eight steps:

1. **Identify the problem:** ask “Which sign-in method can you no longer use?” instead of expecting users to understand terms like TOTP or WebAuthn.
2. **Initiate:** accept identifier, create an internal recovery request, and return a neutral message; never reveal account existence.
3. **Propose methods:** show only masked hints or valid options; avoid exposing full emails/phone numbers prior to sufficient proof.
4. **Collect proof:** verify tokens, backup codes, security keys, or policy-defined proofs; rate-limit guessing.
5. **Assess risk:** inspect requested action, account state, abuse signals, factor independence, and recent changes.
6. **Issue restricted recovery session:** allow changing only the needed factor or taking the next permitted step.
7. **Complete transaction:** commit atomically, invalidate used proof; handle existing sessions per event type and policy.
8. **Notify and conclude:** confirm outcome, prompt reviewing active devices/sessions, re-registering backups, and reporting unauthorized activity.

```mermaid
flowchart TD
    A["Recovery request"] --> B["Neutral response<br/>Create bounded request"]
    B --> C{"Suitable proof<br/>available?"}
    C -->|Yes| D["Verify proof and evaluate risk"]
    C -->|Not yet| E["Guide alternative option<br/>or controlled support"]
    D --> F{"Sufficient assurance?"}
    F -->|No| E
    F -->|Yes| G["Grant scoped recovery permission"]
    G --> H["Update permitted factor"]
    H --> I["Consume proof<br/>Update sessions"]
    I --> J["Notify and close"]
    B --> K["Expired / cancelled"]
    E --> K
    G --> K
```

Every state needs explicit rules: who can transition it, allowed actions, timeouts, and server/network error behavior. Passing verification **never** implies a recovery session can read private data or swap billing methods immediately.

### State Semantics

| State | Meaning | Allowed Actions |
| --- | --- | --- |
| `requested` | Request received | Return neutral reply and issue challenge if valid |
| `challenge_issued` | Awaiting proof | Verify, resend within limits, cancel |
| `proof_verified` | One proof passed | Evaluate assurance and risk; no full access yet |
| `restricted` | Sufficient proof for specific action | Perform only the granted recovery action |
| `pending_review` | Requires support/approval | View safe progress, submit policy-defined extra proof |
| `completed` | Change committed | View confirmation only; proofs cannot be reused |
| `expired` / `cancelled` / `rejected` | Cannot continue | Start a new valid flow or appeal |

If two requests run concurrently, policy must define whether the newer request invalidates the older one so codes from one flow never accidentally affect another.

## 7. Designing Interfaces and Language for Users in Distress

Recovery often happens when users are tired, panicked, or down to a single device. Interfaces must minimize guesswork and slips without leaking security data.

### Presentation Principles

- **Use problem-centered phrasing:** “I lost my phone” is clearer than “I need to reset my authenticator”.
- **State the current step clearly:** users know which device to check, what alternatives remain, and what to do if a code fails to arrive.
- **Explain limits concisely:** say “This link works once” and “We never ask for codes by phone” without exposing detailed fraud-detection rules.
- **Do not force unavailable channels:** avoid relying solely on SMS or paid phone calls; consider international travelers, lost SIMs, or dead zones.
- **Support accessibility:** clear field labels, screen-reader compatibility, keyboard navigation, pasting from password managers, and no reliance on color or drag-and-drop.
- **Usable timeouts:** security expirations must pair with code-resend options, clear errors, and pacing suited to diverse user speeds.
- **Keep shared devices private:** never show full emails, phone numbers, or account data in public notices.
- **Provide exits:** allow cancelling, returning to login, or switching methods when stuck.

### UI Copy Examples

| Scenario | Recommended Copy | Rationale |
| --- | --- | --- |
| Email just submitted for recovery | “If this matches an account, we will send instructions to your registered channel.” | Limits account enumeration |
| Link expired | “This link has expired or is no longer valid. You can request a new link.” | Prevents dead-ends |
| Lost phone | “If you still have recovery codes or a passkey on another device, pick one of those options.” | Suggests independent paths |
| Too many attempts | “Please try again later or choose another method.” | Guides forward without leaking detection signals |
| Pending review | “Your request is under review. Track status using the provided case code.” | Cuts repeat support calls without making uncertain time promises |
| MFA changed | “Your authentication method was updated. If this wasn’t you, use the account protection link in this notice.” | Enables takeover detection |

Never place OTPs, reset links, backup codes, or secrets inside URLs tracked by analytics, support tools, error screenshots, or logs. Avoid putting recovery codes in push notifications visible on lock screens.

### Balancing Security and Timing

Neutral responses are essential at initiation, yet **once a user proves appropriate authority**, messages can become specific to help resolve errors. Avoid reusing one vague line across every step, which increases mistakes, resends, and support tickets.

## 8. Handling Real-World Scenarios

### Scenario A: Forgot Password While Keeping MFA

**Setup:** user accesses registered email and MFA device, but forgot their password.

1. User chooses “Forgot password”; system returns neutral reply.
2. System sends a time-limited challenge over the registered channel with anti-spam and rate limits.
3. After verifying proofs per risk policy, system grants permission **solely to reset the password**.
4. User sets a new password meeting current rules; server updates the secret without logging plaintext.
5. Send password-change alert; enforce policy on revoking or retaining active sessions, especially if compromise indicators exist.
6. Guide login and verify remaining recovery options.

**Design flaw to avoid:** letting a password-reset link log the user straight in with full privileges or auto-removing MFA without sufficient proof.

### Scenario B: Lost Phone Holding the MFA App

**Setup:** user knows their password but cannot retrieve codes from the old phone.

1. Offer recovery codes, a passkey/key registered on another device, or an appropriate support path.
2. Each recovery code must be single-use. Upon use, mark consumed and prompt generating a fresh set.
3. To enroll a new MFA factor, verify at the assurance level defined for **replacing MFA**.
4. Notify about removing or replacing MFA. Where needed, enforce a cooldown before sensitive privilege elevations.
5. Verify the new MFA works before completion and guide storing backups.

**Design flaw to avoid:** an “I no longer have my phone” button that drops MFA using only a password—the exact factor an attacker may already have stolen.

### Scenario C: Lost Password, MFA, and Email

**Setup:** no registered self-service channel remains.

The system must acknowledge there may be **insufficient proof for immediate recovery**. Support workflows can weigh account type, prior proofs, known activity, and privacy-respecting data—evaluated for spoofability so they never devolve into weak “secret questions”.

For high-risk accounts, apply enhanced proofing, separation of duties, change-dispute windows, and post-recovery privilege limits. If proof remains insufficient, deny safely with a clear appeals path. Never guarantee every account can always be recovered.

### Scenario D: User Suspects Compromise

Separate **emergency containment** from **full recovery**:

- Put “report suspected compromise” in an easy-to-find location.
- Consider temporarily restricting sensitive actions and revoking suspicious sessions based on report trust.
- Once the user regains verified control, prompt reviewing passwords, MFA, signed-in devices, emails, third-party app grants, and recent changes.
- Never send sensitive full instructions over a channel suspected of compromise.
- Let users dispute a recovery request they did not start, verifying the disputer securely.

### Scenario E: Organizational Admin Accounts

Admin privileges affect many users, so personal-account flows cannot simply be copied. Define independent approvers, strong proof requirements, phased post-recovery privileges, and tamper-resistant audit trails. If the sole administrator loses every factor, the organization needs a pre-tested backup procedure.

## 9. APIs, Data Models, and Least Privilege

Reference architecture comprises a **Recovery API**, request state store, proof/authentication verifier, risk evaluator, notification service, and security logs. All verification decisions execute server-side; the UI must never decide “proof is sufficient”.

### Purpose-Separated Endpoints

| Illustrative Endpoint | Purpose | Guarantees |
| --- | --- | --- |
| `POST /recovery/requests` | Initiate request | Anti-enumeration, rate limits, grants no login |
| `POST /recovery/requests/{id}/proofs` | Submit proof | Checks state, purpose, expiry, attempt limits |
| `POST /recovery/requests/{id}/exchange` | Exchange proof for bounded grant | Checks assurance/risk, creates short-lived purpose-bound session |
| `POST /recovery/requests/{id}/complete` | Commit permitted change | Binds action, CSRF protection, atomic transaction |
| `POST /recovery/requests/{id}/cancel` | Cancel request | Revokes temporary rights, logs event |
| `GET /recovery/requests/{id}/status` | View permitted progress | Never leaks identity/sensitive state to unverified callers |

This illustrates privilege separation; exact names, formats, and assurance rules depend on real system design.

### Compact Data Model

```text
RecoveryRequest
  id                : random opaque identifier
  account_id        : internal identifier (never exposed in public response)
  requested_action  : RESET_PASSWORD | REPLACE_MFA | CHANGE_RECOVERY_EMAIL
  state             : requested | challenge_issued | proof_verified
                      | restricted | pending_review | completed
                      | cancelled | rejected | expired
  assurance_level   : result of policy evaluation
  created_at, expires_at
  verified_at, completed_at
  risk_decision_id  : link to restricted audit evidence

RecoveryProof
  request_id
  purpose           : action-specific
  token_digest      : keyed digest or safe one-way representation
  expires_at, consumed_at
  attempts_count

RecoveryGrant
  request_id
  allowed_action    : narrowly scoped operation
  expires_at, consumed_at
  device_binding    : optional, only if supported by threat model
```

If using random tokens in recovery links, ensure high entropy, transmit over protected channels, **store only safe server-side derivations**, and bind to the exact request and purpose. Low-entropy short codes/OTPs require brute-force protections, quotas, and proper storage; never assume hashing an OTP alone defeats offline guessing.

**Critical constraint:** tokens in URLs leak via browser history, Referer headers, screenshots, reverse proxy logs, and third-party scripts. Landing pages should exchange tokens into server-side state promptly, strip tokens from analytics, set strict Referrer-Policy headers, and minimize third-party content on recovery pages.

### Atomic Token Consumption

Concurrent requests must never spend the same token twice. Illustrative SQL executed inside a transaction using database time:

```sql
UPDATE recovery_proofs
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :digest
  AND request_id = :request_id
  AND purpose = :expected_purpose
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING request_id;
```

If zero rows update, the proof is no longer valid. Even afterward, verify the complete **proof set** and **action authorization** before altering passwords or MFA. In real designs, state updates and temporary grant issuance belong inside one transaction or equivalent atomic boundary to avoid partial states.

### Execution Authorization Check Example

```typescript
// Pseudocode: helpers depend on your existing authentication system.
async function completeRecovery(requestId: string, newFactor: NewFactor) {
  return database.transaction(async (tx) => {
    const request = await tx.lockRecoveryRequest(requestId);
    if (!request || request.state !== "restricted") {
      throw new RecoveryUnavailable();
    }
    if (request.expiresAt <= tx.now()) {
      throw new RecoveryUnavailable();
    }

    const grant = await tx.getUnusedRecoveryGrant(requestId);
    if (!grant || grant.allowedAction !== "REPLACE_MFA") {
      throw new RecoveryUnavailable();
    }

    await tx.replaceMfaFactor(request.accountId, newFactor);
    await tx.consumeRecoveryGrant(grant.id);
    await tx.markRecoveryCompleted(requestId);
    await tx.enqueueSecurityNotification(request.accountId, "MFA_REPLACED");
    // Revoke/restrict sessions per security policy and risk indicators.
  });
}
```

This illustrates **checking state, purpose, and consuming the grant inside one transaction**. Production code must also verify API session auth, CSRF protection, proof of new-factor enrollment, durable notification dispatch, and transaction errors. Never use pseudocode directly in production.

### Layered Defenses

- **Web layer:** HTTPS, secure temporary session cookies (e.g., HttpOnly, Secure, SameSite per architecture), CSRF protection for cookies, never accept client auth decisions.
- **API layer:** exact permission checks per endpoint, state and purpose validation, uniform public responses.
- **Anti-abuse layer:** limits per account, IP, device, region, and global volume; handle shared NATs without mass lockouts.
- **Data layer:** never store plaintext tokens, use atomic updates, isolate recovery data access from general account data.
- **Operations layer:** immutable or tamper-evident logs as appropriate, anomaly monitoring, staff account controls, incident handling.
- **Notification layer:** confirm sensitive edits over appropriate channels, limit sensitive content, never ask users to read codes to agents.

## 10. Cases Requiring Manual Support

Support-assisted recovery is a prime target for social engineering. Procedures must hold firm even when callers sound panicked, claim seniority, or cite emergencies.

1. **Structured intake:** create a case ID, record problem type and urgency; never ask for user passwords, OTPs, or recovery codes.
2. **Evidence review:** cross-check authorized sources, recency, and spoofability; inspect recent unusual account changes.
3. **Conflict-of-interest checks:** for privileged accounts or high-risk cases, separate verifier and approver per policy.
4. **Scoped outcomes:** support can authorize only replacing the approved factor—never reading private user data or moving assets.
5. **Logging and notification:** record agent, decision basis, applied change, and how the user can appeal.

Never maintain a “god-mode admin account” or secret API letting agents skip all recovery checks. Any emergency mechanism needed for operations must predefine authorized triggers, monitoring, duration limits, and audits.

## 11. Notifications, Sessions, and Post-Recovery Actions

Recovery does not end at a “Success” banner. Decide policy explicitly per action:

| Change | Post-Transaction Considerations |
| --- | --- |
| Password change | Revoke or retain existing sessions per policy; inspect suspicious sessions and connected apps |
| MFA replacement | Invalidate old factor within scope; confirm new factor works, encourage generating fresh backup codes |
| Recovery email change | Verify new address, alert old address where appropriate; block sensitive actions during cooldown if needed |
| Recovery post-compromise | Review sessions, security settings, devices, and third-party app grants |
| Admin account recovery | Re-evaluate privileges, heighten monitoring, and audit org-impacting changes |

Good designs send alerts informative enough for owners to spot unauthorized edits without leaking new secrets. Notices must include a controlled link to report suspicious activity rather than asking users to reply with codes or click untrusted links.

## 12. Measuring Quality: Safety and Usability

Measuring only recovery completion rate incentivizes lowering verification bars. Measuring only denial rate ignores legitimate user pain. Track both together.

| Measurement Area | Suggested Metrics | Interpretation |
| --- | --- | --- |
| Completion | Valid completion rate by method, time to success | Locate UX bottlenecks; separate low/high-risk accounts |
| Drop-off | Abandonment rate by state, resend counts | Detect confusing steps, slow mail, or missing fallbacks |
| Support | Manual case count, causes, appeal success rate | Catch rules wrongly locking out real users |
| Anti-fraud | Anomalous code guesses, enumeration probes, recovery-linked takeovers | Verify defense effectiveness without exposing detection rules |
| Post-recovery safety | Post-change suspicious-event rate; backup-method enrollment rate | Evaluate long-term resilience |
| Equitable access | Completion variance by device, assistive tech, or region where lawful/appropriate | Spot groups excluded by rigid workflows |

Analyze metrics in aggregated/pseudonymized form as needed, limiting reader permissions and retention. Never use real account numbers, tokens, or private data as metric labels. Every “fraud” signal requires verification; getting blocked once does not prove someone is an attacker.

## 13. Testing Behavior and Adversarial Scenarios

### Correctness Tests

- Valid tokens work once; under two concurrent requests, at most one consumes it.
- Expired, wrong-purpose, or mismatched `request_id` tokens fail.
- `RESET_PASSWORD` grants cannot invoke `REPLACE_MFA`; recovery sessions cannot read account data.
- Replacing MFA cannot skip proving the new factor; mid-transaction failures never leave half-old/half-new states.
- Initiation with existing vs. nonexistent emails yields equivalent public responses; secondary endpoints do not leak existence.
- Rate-limited users retain valid self-service or support paths without infinite lockout loops.

### Security Tests

- Reuse links, replay old links after new requests, swap email or MFA mid-flow.
- Forge requests from another browser; test CSRF, session fixation, and session-purpose switching.
- Guess OTPs across IPs, flood one email, test shared-NAT behavior.
- Simulate compromised mailboxes, SIM swaps, attackers holding passwords without MFA, and social-engineered support agents.
- Inspect logs, analytics, monitoring tools, and error pages for leaked tokens, identifiers, or secrets.
- Test notification service or DB faults: never grant access from uncommitted state.

### User Testing

Run sessions with non-technical users, single-device users, and assistive-technology users. Ask them to simulate forgotten passwords, lost phones, missing emails, and suspicious alerts. Observe: do they know the next step, which messages mislead them, where do they give up, and are they tempted to share codes?

Never use real accounts or real secrets in testing. Use synthetic data, isolated test environments, and simulated workflows.

## 14. Practice Scenario: Online Learning App with Paid Courses

**Context:** An online learning app signs students in with password and TOTP. Students register an email, yet some own only one phone. Instructor accounts access student submissions, class data, and course settings.

A student loses their phone; they remember their password but lack TOTP or recovery codes. That same day, an instructor reports a lost phone and calls support demanding MFA removal immediately to fix grades.

**Design Tasks:**

1. Classify assets and blast radius if a student vs. instructor account is compromised.
2. Propose two independent recovery methods preparable before device loss; note limits of each.
3. Sketch separate flows for students and instructors covering proof, risk checks, temporary rights, post-review, and appeals.
4. Draft a message for missing codes that avoids revealing account existence.
5. Define support policy when users lose all factors yet deserve fair treatment.

**Reference Approach:** encourage one-time recovery codes and a backup passkey/device while signed in. For students losing all proofs, route into a defined enhanced-verification workflow while protecting data during the wait. For instructors, require independent approval or stronger verification, restrict privileges immediately post-recovery, and audit grade-related actions. Never let support remove MFA solely over an urgent phone call.

### Design Review Checklist

- [ ] Distinguished password reset, MFA replacement, email change, and compromise recovery.
- [ ] Threat model and trust boundaries are explicitly listed.
- [ ] At least one target-appropriate backup option can be prepared upfront.
- [ ] Recovery proofs are purpose-bound, expiring, and single-use.
- [ ] Recovery sessions grant only the exact required permissions.
- [ ] Mitigates enumeration, brute force, social engineering, and race conditions.
- [ ] Clear, accessible guidance handles loss of a single channel.
- [ ] Includes change alerts, post-recovery session handling, and disputing invalid changes.
- [ ] Manual support cases enforce authorization and auditing.
- [ ] Tested simultaneously for security, real-user completion rates, and incident recovery.

## 15. Takeaways

Recovery must be engineered as a **controlled privilege-transfer protocol**. Every recovery route is a new front door into authentication, requiring its own proof bar, temporary permissions, time bounds, monitoring, and failure handling. Usability does not oppose security: clear instructions, prepared backups, and transparent support paths help legitimate users recover without handing shortcuts to attackers.
