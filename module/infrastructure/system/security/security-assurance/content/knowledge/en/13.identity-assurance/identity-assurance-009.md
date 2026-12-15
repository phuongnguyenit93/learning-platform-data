# Identity recovery: Restoring identity without degrading assurance

## 1. What is identity recovery?

**Identity recovery** is the set of workflows and security controls enabling a legitimate subject to **regain the ability to prove and use their digital identity** when losing access, losing a device or authenticator, experiencing an account lock, facing suspected compromise, or during authentication system outages. A sound recovery flow must get the **right subject** back into the service while **never creating a weaker access path** for attackers to hijack accounts.

For example: a user registered a **passkey or TOTP app** yet lost their phone. They can no longer use the old factor to log in or enroll a new device. The service must decide **what alternative evidence suffices to confirm account control**, who may approve recovery, how recovery sessions are restricted, and what happens to active sessions/tokens.

**Core principle:** recovery is not merely updating a database field. It can **change the authentication identity linked to an account**, especially when a new device becomes the trusted factor for future logins.

In the **SECURITY_SECURITY_ASSURANCE** module, Identity recovery must be treated as an **evidence-based chain of requirements and verification**:

**Risk scenarios → security objectives → recovery policy → recovery controls → testing and monitoring → assurance evidence → detection → remediation and reassessment.**

A "Forgot Password" button working in the UI **is insufficient** to conclude identity recovery is secure. One must verify anti-spoofing, anti-takeover, scope limits, post-recovery states, and audit quality.

### 1.1. Security goals vs. usability goals

A recovery flow must balance:

- **Legitimate recovery:** rightful owners have a way to recover when losing devices, authenticators, or normal login paths.
- **Preventing account takeover (ATO):** third parties cannot exploit compromised emails/phones, easily known personal info, or support manipulation to take over accounts.
- **Maintaining trust levels:** recovery evidence and new-authenticator enrollment must align with account risk and post-recovery actions.
- **Limiting exposure duration:** challenges, tokens, approvals, and recovery sessions must have lifetimes, scopes, and revocation mechanisms.
- **Traceability and response:** ability to investigate who/which path requested, processed, approved, completed, or canceled recovery without leaking secrets.
- **Availability and fairness:** avoid permanently locking out legitimate users just for losing one device, yet refuse to grant access when evidence is too weak.
- **Privacy protection:** collect only necessary identifying data and restrict retention of sensitive documents.

**Functionally working recovery** differs from **assurance-compliant recovery**. If anyone knowing a birth date and phone number can take over an account, legitimate users recover easily while the system suffers a severe vulnerability.

## 2. Distinguishing scenarios commonly lumped under "recovery"

| Scenario | What the user lost or encountered | Handling objective | Notable risks |
| --- | --- | --- | --- |
| **Password reset** | Forgot password, suitable recovery channel intact | Set new credential | Email or reset channel compromised |
| **Authenticator recovery** | Lost TOTP app, security key, or device passkey | Enroll new authenticator after sufficiently strong proof | MFA bypass or assurance downgrade |
| **Account recovery** | No remaining normal login path | Restore rightful account control | Account takeover via alternate flow |
| **Identity re-proofing** | Insufficient basis linking requester to registered identity | Re-verify identity per risk and applicable regulations | Document forgery, inaccurate data, PII exposure |
| **Account unlock** | Account locked due to policy or anomalous behavior | Unlock once safe conditions are met | Unlocking for an attacker attempting takeover |
| **Compromised-account recovery** | Signs of account/credential/session compromise | Isolate unauthorized access then restore legitimate rights | Attacker keeps lingering sessions, OAuth grants, or backup factors |
| **Federated identity recovery** | Unable to log in via enterprise IdP/SSO | Recover at appropriate tier and sync state | App opens weak login path outside IdP |
| **Workload identity recovery** | Lost key/secret, expired certificate, compromised service principal | Re-issue machine identity and restore service | Overbroad credentials, keeping exposed credentials active |

Not every case requires **full identity re-proofing from scratch**. If a user can still log in with one remaining strong authenticator, adding a new factor can go through approved **step-up authentication**. If all factors are lost, a proof-of-control or re-verification workflow matching the assurance level is required.

### 2.1. Identity proofing vs. authentication and recovery

- **Identity proofing:** collecting and verifying evidence to establish or confirm the link between a person and a claimed identity. Not all apps require legal identity.
- **Authentication:** proving the accessing person controls an authenticator bound to the account.
- **Authorization:** determining which actions that person is permitted to perform.
- **Recovery:** re-establishing one or more means/proofs so the subject can resume valid authentication.
- **Rebinding authenticator:** linking a new authenticator to an account; a sensitive operation enabling long-term login capability.

**Changing recovery phone numbers, emails, passwords, or authenticators is not an ordinary action** when it shifts who controls the account. Such edits must undergo appropriate policies and audits.

## 3. Identity assurance level concepts

Organizations may classify trust levels according to application, asset, and login session risk.

In **NIST SP 800-63** terminology, distinctions include:

| Concept | Focus | Link to recovery |
| --- | --- | --- |
| **IAL – Identity Assurance Level** | Assurance level of verifying identity and binding it to a subject | When re-proofing is needed, define evidence types and flows sufficient for the target level |
| **AAL – Authentication Assurance Level** | Confidence that the person logging in controls the account's authenticator | Prevent weak recovery channels from unconditionally bypassing strong auth requirements |
| **FAL – Federation Assurance Level** | Assurance level of federation protocols and auth-data protection between IdP and RP | When IdP handles recovery, relying apps must know whether post-recovery signals/sessions fit risk |

Exact names and rules depend on the **NIST document edition**, system type, and compliance profile. Never self-declare a workflow meets IAL/AAL/FAL levels merely for using email, SMS, or MFA. Consult the official criteria of the organization-selected edition and evaluate evidence within exact scope.

### 3.1. Is recovery assurance the "weakest link"?

Recovery paths can become a **shortcut to account takeover** if they allow replacing strong authentication factors using easily forged evidence.

Example: an account mandates a phishing-resistant security key, yet helpdesk resets all factors when callers provide a name, birth date, and last four phone digits. Attackers need not defeat the security key—they attack the helpdesk.

Evaluate the **trustworthiness of each recovery step relative to the protected risk**, not just normal login paths.

### 3.2. Step-up authentication

**Step-up** demands strong or additional authentication proof before sensitive actions like:

- Adding/removing authenticators.
- Changing recovery email/phone.
- Granting admin rights or unlocking sensitive data access.
- Rotating secrets/certificates, setting up new login keys.
- Disabling MFA or downgrading from a strong method to a weaker one.

Step-up must be checked at the **server and real session**; a UI button or "confirmed" alert is insufficient. If users lost all authenticators, you cannot ask for **the lost factor itself**; provide an alternate recovery branch with matching evidence and heightened risk controls.

## 4. Threat modeling for identity recovery

The following scenarios show why recovery must be engineered as a **security boundary**.

| ID | Threat scenario | Consequence | Controls needed |
| --- | --- | --- | --- |
| **REC-01** | Attacker who compromised email requests password reset and binds new MFA | Persistent takeover | Do not assume email is sufficient proof for all account types; out-of-band alerts, risk assessment |
| **REC-02** | SIM swap/number hijacking exposes SMS OTP | Unauthorized recovery | Consider limiting SMS by risk, detecting anomalous signals |
| **REC-03** | Caller impersonates user at helpdesk using public personal data | Support grants access to wrong person | Strong verification workflow, independent approver for high-risk cases, audits |
| **REC-04** | Predictable, long-lived, reusable reset tokens, or tokens leaked in logs/URLs | Account takeover | High-entropy tokens, single-use, TTL, secret and log protection |
| **REC-05** | Two requests use one recovery token before it is marked consumed | Race-condition replay | Atomic consumption, transaction/CAS, concurrency tests |
| **REC-06** | API returns "email not found" or exposes recovery metadata | User enumeration, assists phishing | Indistinguishable responses, rate limits, and safe logging |
| **REC-07** | Authenticator swapped yet hijacked sessions stay alive | Attacker retains access | Risk-based session/token revocation, review OAuth grants and devices |
| **REC-08** | Attacker floods recovery requests to lock out legitimate user | Denial of service, social engineering | Abuse protection, appropriate thresholds, preventing lockout abuse |
| **REC-09** | Customer support can bypass any MFA unchecked | Insider risk or helpdesk compromise | Least privilege, SoD, approvals, PAM, and post-audits |
| **REC-10** | Sensitive account recovered via path weaker than policy | Assurance downgrade | Risk tiering, post-recovery action restrictions, and re-verification |
| **REC-11** | Owner compromised and attacker alters recovery email to block recovery | Hard to recover, prolonged takeover | Verify recovery contact edits, notify old channel, dispute workflows |
| **REC-12** | SSO account auto-linked to local account via matching unverified email | Account linking takeover | Bind via trusted IDs, never rely solely on self-declared email |

These scenarios are hypotheses for design and testing. **Threat modeling does not prove a bug exists**; inspect live systems and document explicit evidence.

### 4.1. Single-control-channel risks

If email serves as **both login factor and recovery mechanism**, compromising email may defeat multiple controls. Similarly, sending recovery OTPs to a phone number showing SIM-swap signs heightens risk.

Examine:

- Is the recovery channel **independent** of the lost/compromised factor?
- Can an assumed attacker simultaneously control email, phone, device, or sessions?
- Are multiple pieces of evidence **without a shared point of failure** needed for high-risk accounts?
- Are unusual edits to recovery contacts or device bindings detected?
- What policy applies when a user has zero remaining trusted channels?

**Multiple steps do not equal independent evidence.** Sending both email and SMS to the same compromised phone does not match the strength of two independent channels.

## 5. Common identity recovery methods

### 5.1. Backup recovery codes

Pre-issued **recovery codes** let owners recover when losing an authenticator. Secure designs typically require:

- Codes generated by a cryptographic random generator, unpredictable.
- Each code **single-use**, with explicit functional scope.
- Store **protected derivatives** rather than plaintext; restrict server-side viewing/retrieval.
- Instruct users on safe storage—never send codes into support chats.
- Regenerate or invalidate old codes per workflow upon suspected leaks.
- Rate-limit guesses and prevent enumeration/rate abuse.
- After using a code, require **binding a new authenticator** and reviewing active sessions.

If codes are stored only on the lost device, recovery fails. If support can easily read every code from an admin panel, codes become a vulnerability.

### 5.2. Backup authenticators and passkeys

A **backup authenticator** can be a second security key, another passkey, or an approved method. Pre-registering multiple authenticators reduces reliance on weak recovery channels.

Some **synced passkeys** replicate across provider ecosystems with their own device recovery flows. While aiding re-access, that **does not prove** all service-account recovery risks are solved: inspect sync account protection, authenticator behavior, and app policies.

**Adding a new authenticator** must demand appropriate proof, verify the new device/key via matching challenges, and log audit state.

### 5.3. Email recovery links or OTPs

Email may suit low-risk accounts or conditional recovery flows, yet **mailbox trustworthiness** and takeover consequences must be assessed.

A recovery link/token should:

- Carry **high entropy** from a CSPRNG.
- Carry a **short TTL** aligned with purpose and risk.
- **Bind** to account, purpose, and challenge.
- Be **single-use**; consumed atomically.
- Never appear in analytics, access logs, crash reports, Referrers, telemetry, or third-party scripts.
- Never alter account state via GET requests, as email scanners/link previews may fetch links.
- Never create a **full login session** upon link click if verification and authenticator binding still remain.

UIs should separate **opening a link** from **completing proof and binding**. A GET can render a confirmation screen; sensitive mutations require controlled requests protected by CSRF/session architecture.

### 5.4. SMS/voice recovery

SMS and voice can suffer **SIM swaps, number porting, device compromise, carrier social engineering**, and other risks. Organizations must evaluate them against risk context and applicable security standard editions, avoiding assuming SMS OTP equals phishing-resistant authenticators.

Where permitted:

- Limit purpose and account sensitivity.
- Enforce TTLs, attempt caps, rate limits, and anti-replay.
- Monitor recent phone number changes and anomalous signals where feasible.
- Consider delays/extra checks before swapping authenticators or releasing sensitive rights.
- Mask full phone numbers and keep OTPs out of logs.

### 5.5. Helpdesk and assisted recovery

When users lose all authenticators, **assisted recovery** via trained support may be necessary.

This flow faces particularly high **social engineering** risks. Principles include:

1. Tier accounts and consequences of granting to the wrong person.
2. Verify via approved workflows; never rely solely on names, birth dates, addresses, or easily found security questions.
3. Minimize support staff viewing secrets or setting authenticators on users' behalf.
4. For high-risk accounts, require **independent review/dual control** and added evidence.
5. Record case ID, support agent, approvals, methods, limits, timestamps, and decisions.
6. Support pausing/escalating on fraud signals or ownership disputes.
7. Grant only **recovery-limited capabilities**, never automatically full admin rights.
8. Audit and monitor unusual request volumes by specific agents or account groups.

Never treat ID document photos or video calls as **infallible proof**. Quality depends on inspection procedures, authenticity checks, anti-spoofing, and personal data protections.

### 5.6. Re-proofing when no trusted recovery path remains

If no sufficiently trusted authenticator or registered channel remains, systems may need **identity re-verification** via other evidence sources. This workflow must align with:

- Account type: anonymous, verified-identity, employee, or admin accounts.
- Risk tier and current obligations.
- Permitted evidence/verification sources and required confidence level.
- Minimal data collected, protection, retention periods, and deletion rights.
- Spoofing resistance, anti-social-engineering, and appeal mechanisms.
- Approval authority and independence for special cases.

If required confidence cannot be achieved, **keep the account restricted** and route through safer support channels. Do not lower standards by default merely to ensure 100% of recovery requests succeed.

## 6. Designing a multi-stage recovery flow

Practical designs separate **recovery requests**, **evidence verification**, **issuing limited binding capabilities**, **enrolling new authenticators**, and **post-recovery state checks**.

~~~mermaid
flowchart TD
    A["User requests recovery"] --> B["Response avoids disclosing account existence"]
    B --> C["Anti-abuse / risk / account state checks"]
    C --> D["Select policy-permitted recovery path"]
    D --> E["Collect and verify evidence or approval"]
    E --> F{"Evidence sufficient for risk level?"}
    F -- "No" --> X["Deny, restrict, or escalate to assisted review"]
    X --> Y["Audit and support/appeal mechanism"]
    F -- "Yes" --> G["Consume proof once"]
    G --> H["Issue bind-only recovery session"]
    H --> I["Verify new authenticator via challenge"]
    I --> J{"Binding succeeded?"}
    J -- "No" --> K["Cancel/expire grant, monitor, retry per policy"]
    J -- "Yes" --> L["Finalize change, review old sessions and factors"]
    L --> M["Notify via right channels, audit, and monitor"]
    M --> N["Reassess risk and evidence"]
~~~

**Every critical step must be verified server-side.** A client-sent "verified" state holds zero value if the backend fails to store and verify evidence.

### 6.1. Phase A – Receiving the request

Inputs may be username, email, or account identifier. Return no distinguishable differences between "account exists" and "nonexistent."

Example response:

> "If the details match an eligible account, we will send recovery instructions via your registered method."

Note that **response timing, HTTP codes, email contents, response sizes, and rate-limit thresholds** can create indirect enumeration. No single message string solves it alone; inspect technical behavior end to end.

### 6.2. Phase B – Risk assessment and choosing the recovery path

Base decisions on:

- Account type and current privileges.
- Any remaining trusted authenticators.
- Unusual login or recovery-contact edit signals.
- Active ownership disputes or unresolved incidents.
- Types of protected assets/business functions.
- Independence of the recovery channel.
- Identity provider or enterprise constraints.

An account viewing low-sensitivity content can take a different recovery path than a cloud admin or payment-authorized account. **Risk-based branching must be designed, tested, and monitored**, never left to helpdesk intuition.

### 6.3. Phase C – Verifying proof and issuing a bounded capability

Once proof is valid, issue a **recovery-limited session/capability** usable solely to **complete new authenticator enrollment**. By default, it grants zero permission to:

- Read customer data.
- Export data or execute payments.
- Create API tokens or grant admin roles.
- Alter recovery emails/phones outside dedicated rules.
- Erase security audit trails.

Capabilities need **short TTLs, narrow scopes, account binding, anti-replay, and anti-abuse**. Enforce permissions at every endpoint rather than relying on users only seeing the recovery page.

### 6.4. Phase D – Binding and verifying the new authenticator

Adding authenticators should occur via the technology's **challenge–response** mechanism.

- Passkey/WebAuthn: validate challenge, origin, RP ID, public key credential, auth attributes, and account bindings per requirements.
- TOTP: verify a code generated from the new secret, enforce anti-replay by design, store secrets securely, and restrict read access.
- Other devices/security keys: confirm real participation of the new authenticator before marking it active.

**Never merely store a client-submitted public key or seed and declare enrollment proven.** Binding must complete per protocol, server-side, preventing registering on someone else's behalf.

### 6.5. Phase E – Finalizing recovery and post-processing

Upon completion:

1. Determine which **old authenticators** stay, revoke, or get flagged as suspected compromised.
2. Determine which sessions/tokens/OAuth grants must terminate per scenario and policy; incidents may require broad revocation.
3. Evaluate returning to normal privilege levels and require **step-up** for sensitive operations.
4. Send **secret-free notifications** via right channels, including old channels when justified and feasible.
5. Update audits, risks, device inventories, and review flags.
6. Give users a channel to report "I did not perform this recovery."
7. Reassess if consecutive recoveries or attack indicators occur.

Notifications should **never be the sole safeguard validating legitimate recovery**; they assist detection and response.

## 7. Security rules for recovery tokens, codes, and sessions

### 7.1. Tokens must be unpredictable

Recovery secrets must come from a **CSPRNG** with sufficient entropy. Never use:

- Sequential IDs, timestamps, usernames, or emails as tokens.
- Predictable PRNGs or short numeric codes lacking rate limits.
- Long-lived JWTs lacking proper purpose, revocation, and replay controls simply because they're "easy."

One design uses **32 random bytes** (256 bits of source entropy) encoded as the user token. Tokens carry **purpose, subject, challenge ID, TTL, and server-side single-use state**.

### 7.2. Do not store retrievable plaintext tokens

Store **protected derivatives** to match tokens:

- For high-entropy random tokens, use digests protected via **HMAC with server-side secrets**; manage keys and rotation.
- For short/low-entropy codes, fast hashing alone cannot defeat offline guessing; enforce rate limits, storage protection, and suitable defenses.
- Keep tokens/codes out of application logs, analytics, tracing, exceptions, email template previews, and support tickets.

Hashing tokens alone does not solve mailbox compromise. Evaluate the **threat model of the entire recovery channel**.

### 7.3. Single-use consumption must be atomic

If two concurrent requests submit the same token, **only one request** may transition it to consumed. Use:

- Transactions with row locks.
- Atomic compare-and-set (CAS) in the database.
- Conditional updates checking state, expiry, purpose, and digest; verify updated row count.

Test **race conditions**, not just sequential requests. Single-use state must be enforced server-side, never just client-side.

### 7.4. Attempt limits and avoiding denial of service

Distinguish limits by:

- Account or recovery identifier.
- IP/network/device and behavioral signals.
- Challenge and code-entry attempt counts.
- Link/code resend counts.
- Helpdesk cases and authorized staff actions.
- Cooldown windows and legitimate user support capacity.

Overly harsh rate limits can be weaponized to **persistently lock out users**. Combine abuse detection, safe unlocking, and privacy protections.

### 7.5. Preventing token leaks via URLs and browsers

When sending magic links, account for:

- Reverse proxy/CDN and web server logs.
- Referrers sent to third-party resources.
- Browser history, clipboards, and screenshots.
- Automated email security scanners fetching links.
- Redirects and open redirects.
- Caching or saving recovery pages containing secrets.
- Analytics/telemetry scripts running on recovery pages.

Avoid placing tokens in URLs where designs allow; if URLs are necessary, use short TTLs, safely exchange tokens into restricted sessions, scrub URLs, and block third-party loads before handling secrets. **Opening a link via GET must not automatically swap authenticators or transfer privileges.**

## 8. Java/Spring Boot practical example: MFA recovery for Orders API

### 8.1. Context

An ordering platform has a web app and an **Orders API** written in **Java/Spring Boot**. Users registered MFA, yet lost the device holding their authenticator. The system supports pre-issued recovery codes to establish a **session permitted solely to enroll a new authenticator**, granting no immediate rights to read orders or edit shipping addresses.

**Security claim REC-CLAIM-01:**

> "A valid recovery code can be used only once to create a new-authenticator-binding capability for the exact account; others cannot reuse codes, alter accountId, or access business functions using that capability."

**Security claim REC-CLAIM-02:**

> "New authenticators must be protocol-verified before taking effect; post-recovery must include audits and risk-policy handling of old sessions/authenticators."

### 8.2. Trust boundary model

~~~mermaid
flowchart LR
    U["User / Browser"] -->|"Request recovery"| API["Recovery API - Spring Boot"]
    API --> LIMIT["Abuse / Rate-limit control"]
    API --> DB[("Recovery Challenge Store")]
    API --> POLICY["Recovery Policy / Risk Engine"]
    API --> BIND["Authenticator Binding Service"]
    BIND --> AUTH[("Authenticator Registry")]
    API --> AUDIT[("Protected Audit Store")]
    BIND --> AUDIT
    API -->|"Secret-free notification"| NOTIFY["Notification Service"]
~~~

Trust boundaries include **client → backend**, **backend → recovery store**, **backend → authenticator registry**, **notification channel**, and **identity/session service**. Emails or user-supplied account IDs must never be treated as verified identities on their own.

### 8.3. Recovery challenge state machine

A state model should avoid jumping straight from "request received" to "account recovery complete."

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROOF_PENDING
    PROOF_PENDING --> PROOF_VERIFIED: Valid proof, consumed once
    PROOF_PENDING --> EXPIRED: Timed out
    PROOF_PENDING --> REJECTED: Attempts or risk exceeded
    PROOF_VERIFIED --> BIND_PENDING: Issue limited capability
    BIND_PENDING --> COMPLETED: New authenticator verified
    BIND_PENDING --> EXPIRED: Capability expired
    REQUESTED --> CANCELLED: Valid cancellation
    PROOF_PENDING --> CANCELLED: Valid cancellation
    COMPLETED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

**PROOF_VERIFIED** does not equal **AUTHENTICATED_FOR_ALL_PURPOSES**. Capabilities in **BIND_PENDING** may reach only protected binding endpoints.

### 8.4. Java code illustrating atomic single-use proof

Assume recovery codes were pre-issued with high entropy and the server stores protected digests. The method below demonstrates only the **invariant** of single-use consumption.

~~~java
@Service
public class RecoveryProofService {
    private final RecoveryProofRepository repository;
    private final RecoverySecretVerifier verifier;
    private final RecoveryCapabilityIssuer capabilityIssuer;
    private final RecoveryAudit audit;

    public RecoveryProofService(
            RecoveryProofRepository repository,
            RecoverySecretVerifier verifier,
            RecoveryCapabilityIssuer capabilityIssuer,
            RecoveryAudit audit) {
        this.repository = repository;
        this.verifier = verifier;
        this.capabilityIssuer = capabilityIssuer;
        this.audit = audit;
    }

    @Transactional
    public RecoveryCapability verifyOneTimeProof(
            UUID challengeId, String submittedCode, Instant now) {

        RecoveryProof proof = repository.findByIdForUpdate(challengeId)
            .orElseThrow(RecoveryDeniedException::new);

        if (!proof.isPending()
                || !proof.expiresAt().isAfter(now)
                || !verifier.matches(submittedCode, proof.protectedDigest())) {
            throw new RecoveryDeniedException();
        }

        // Row lock + transaction: only one request consumes successfully.
        proof.markConsumed(now);

        // This capability only permits starting new authenticator binding.
        // Not an access token for Orders API or admin accounts.
        RecoveryCapability capability =
            capabilityIssuer.issueBindingOnly(
                proof.subjectId(), now.plus(Duration.ofMinutes(10)));

        audit.recordProofAccepted(proof.subjectId(), challengeId, now);
        return capability;
    }
}
~~~

**This is design-illustrative code**, not a standalone runnable module. You must implement `RecoveryProofRepository`, `RecoverySecretVerifier`, `RecoveryCapabilityIssuer`, `RecoveryAudit`, `RecoveryDeniedException`, transactions, and persistence mappings; invalid challenges/errors must return **generic responses with attempt limits and monitoring** at protected layers.

Implementation details requiring care:

1. **`findByIdForUpdate`** must enforce genuine database/transaction isolation locking. Run concurrency tests with two requests—never assume atomicity from a method name.
2. **`Verifier`** must protect secrets; low-entropy codes need extra controls, not simple digests.
3. **Logging/Auditing** must ensure `submittedCode` is never stored. Write audits via transactions/outboxes so success events align with commits without losing trails.
4. Prevent attackers from supplying another's **`subjectId`**; subjects must come from the issued, properly verified challenge.
5. **`RecoveryCapability`** must bind server-side to scope, account, state, TTL, anti-replay, and permitted endpoints. Issuing it must never create a regular user login session by default.
6. Handle **transaction rollbacks after issuing capabilities**, external token caches, and audit-service failures. Real designs must prevent capabilities from working before proof state commits cleanly.
7. **Failed attempt counters** must persist via mechanisms immune to unintended rollbacks—never just increment inside a transaction and throw an exception that rolls back the counter.
8. Subsequent authenticator binding must verify its own challenge and commit cleanly in the registry; never auto-activate solely from proof.

### 8.5. API and authorization for recovery-limited sessions

Illustrative endpoint design:

| Endpoint | Required identity/permission | Behavior to protect |
| --- | --- | --- |
| POST /recovery/requests | Not necessarily logged in | Generic responses, rate limits, anti-enumeration |
| POST /recovery/proofs/verify | Challenge + policy-valid proof | Verify once, limit attempts, and audit |
| POST /recovery/authenticators/options | Recovery capability **BIND_ONLY** | Generate binding challenge, bind account/session |
| POST /recovery/authenticators/complete | BIND_ONLY + valid binding proof | Enroll new authenticator, consume capability |
| POST /recovery/cancel | Appropriate cancel policy | Revoke/cancel challenge and audit |
| GET /api/orders | **Regular login session** and data rights | BIND_ONLY cannot access business APIs |
| POST /api/admin/roles | Appropriate admin rights, not BIND_ONLY | Cannot grant privileges via recovery capability |

Specifically, if using JWTs for recovery capabilities, validate **audience, purpose/scope, issuer, expiry, and revocation status** on the backend. Never let one authentication converter treat a recovery capability as a standard access token merely because it carries a `"sub"` claim.

### 8.6. Test cases for Orders API

| Test case | Expected outcome | Proves |
| --- | --- | --- |
| Recovery request for nonexistent email | Public response reveals no account existence | Anti-enumeration in responses |
| Repeated recovery requests | Rate-limited per policy without data leaks | Abuse control |
| Wrong or expired code | Denied, no BIND_ONLY issued | Proof validation |
| Valid code for Account A | Capability binds A, never B | Account binding |
| Two near-simultaneous requests with same code | **Exactly one** request consumes successfully | Replay/race protection |
| Code reused after success | Denied | One-time enforcement |
| BIND_ONLY calls GET /api/orders | Business access denied | Recovery session least privilege |
| BIND_ONLY attempts role change | Denied | Escalation prevention |
| BIND_ONLY tries binding to Account B | Denied | Cross-account binding |
| Forged/replayed binding challenge | Denied | Authenticator binding integrity |
| Capability expires before binding | Denied, authenticator stays inactive | TTL enforcement |
| Recovery completes successfully | New authenticator verified; audit logged | Workflow integrity |
| Old sessions/tokens on compromise branch | Revoked or handled per policy | Post-recovery security |
| Notification fails | No inconsistent recovery state; proper retry/monitoring | Failure handling |
| Unauthorized helpdesk override | Denied and audited | Governance/SoD |

Cases must run against **relevant versions and configs** with both positive and negative tests. MockMvc results only verify the configured test path; they do not prove email, IdP, WebAuthn, token revocation, or production are completely accurate.

## 9. Helpdesk recovery and approval authority

Assisted recovery must be treated as a **privileged operation**, because support staff can indirectly change who controls an account.

| Role | Responsibility | Limits |
| --- | --- | --- |
| **User/account owner** | Supplies proof via secure channel, reports suspected takeover | Never shares passwords or recovery secrets with staff |
| **Support agent** | Intakes cases, guides workflow, logs states | Cannot waive policies or enroll authenticators on user's behalf |
| **Recovery approver** | Approves conditional or high-risk cases | Must hold authority and independence where SoD applies |
| **Identity/IAM owner** | Designs policies, proofing, binding, sessions, and revocation | Does not hold blanket authority to accept residual risk across all systems |
| **Application/control owner** | Ensures apps hold no recovery bypasses | Never blindly trusts client/helpdesk claims |
| **Risk owner** | Decides risk treatment/acceptance within authority | Does not replace technical assessment of proof validity |
| **Security assurance/auditor** | Inspects evidence quality and in-scope findings | Maintains independence aligned with risk |

### 9.1. Controls needed for helpdesk

- **Least privilege:** staff cannot alter arbitrary customers' authenticators without valid cases.
- **Support step-up:** require strong authentication and temporary privileges for sensitive actions.
- **Separation of duties:** require peer reviews for privileged accounts or suspected fraud cases.
- **Case binding:** actions tie to tickets, subjects, scopes, rationales, and checked evidence.
- **No secret exposure:** support never reads recovery codes or tokens users must keep private.
- **Auditing:** record actor, approver, action, subject, time, outcome, and rationale without storing unnecessary documents/secrets.
- **Exception governance:** never treat bypasses as "routine exceptions"; require bounds and approvals.
- **Monitoring:** detect support agents resetting excessive accounts, repeated failures, or time/location anomalies.

### 9.2. Account ownership disputes

If two parties claim account ownership or signs of compromise exist, **do not simply restore to whoever contacted most recently**. Instead:

1. Restrict sensitive actions where appropriate.
2. Preserve audits and dispute evidence.
3. Trigger a controlled verification/approval workflow.
4. Disclose no account data to either party until rights are verified.
5. Notify and process per regulations while supporting appeals.
6. Record decisions, authority, conditions, and review paths.

## 10. Recovery after suspected account compromise

**Compromised-account recovery** differs from "forgot password." The primary danger is attackers **still retaining alternate access paths** even after a user swaps one authenticator.

Workflows should consider:

- **Isolating suspicious access:** revoke sessions/tokens, lock suspected compromised credentials, restrict actions per policy.
- **Inspecting enrolled factors:** did attackers add MFA, passkeys, trusted devices, or new recovery contacts?
- **Reviewing third-party grants:** OAuth consents/grants, app passwords, API keys, delegations, and other sessions.
- **Re-verifying account owner:** never use the suspected compromised channel/device as sole proof.
- **Binding clean authenticators:** verify new authenticators and usage rights.
- **Removing suspicious info/devices:** determine what to delete, block, or alert on.
- **Inspecting impacted data:** check edits to email, payments, roles, exports, content, and response/compliance obligations.
- **Post-recovery monitoring:** detect anomalous logins, repeated recoveries, or re-takeover.

Cases may require **incident response** rather than just a support ticket. When signs of sensitive data exposure exist, coordinate accountable parties and truly applicable notification obligations.

## 11. Privileged, enterprise, and federated identity recovery

### 11.1. Admin account recovery

For accounts able to modify IAM, cloud, databases, artifacts, or major payments, recovery must defend against:

- Helpdesk social engineering.
- Impersonating approvers.
- Adding authenticators to seize control immediately.
- Downgrading phishing-resistant methods.
- Lingering privileged grants after suspected compromise.
- Audits altered/deleted by the recovering party.

Risk may warrant **stronger proofs, independent approvers, recovery-limited states, waiting periods, or extra checks**. Never turn arbitrary waiting periods into universal rules; policies must explain objectives and emergency exceptions.

### 11.2. Enterprise and SSO identity recovery

When applications rely on an **Identity Provider (IdP)**:

- Recovery of the **primary identity** should occur where identity authority resides.
- Relying apps must never open a weak **email-only password fallback**.
- Apps must inspect claims, sessions, and authentication contexts matching sensitive operations.
- IdP-level recovery can alter authentication context; relying parties must know **when to enforce reauthentication/step-up** per protocol and policy.
- Use stable linkage identifiers rather than unverified email matching.

**IdP recovery success notices do not prove** all app sessions were revoked. Inspect real token/session architectures.

### 11.3. Break-glass differs from account recovery

**Break-glass** is emergency access to restore administration when normal systems fail, carrying **dedicated controls, alerts, and post-audits**. **Account recovery** restores control of an account to its rightful subject.

Never use break-glass as a routine way for staff to regain accounts. Conversely, never force slow routine recovery workflows to replace approved incident response plans during critical outages.

### 11.4. Workload identity recovery

When a service account or machine credential is lost/compromised:

1. Identify affected system, owner, permission scope, and blast radius.
2. Create new identities/credentials via trusted provisioning mechanisms.
3. Update dependencies in a controlled manner and test services.
4. Revoke old keys/tokens/certificates when safe, coordinating cutovers to avoid needless outages.
5. Check IAM scopes, deployment artifacts, and monitor behavior.
6. Preserve rotation/revocation evidence without recording plaintext secrets in tickets.
7. On suspected compromise, investigate where credentials were used and treat residual risk.

Machine recovery must never happen by pasting plaintext secrets into emails or team chats.

## 12. Assurance: how to prove recovery controls are effective?

### 12.1. Three assessment layers

| Layer | Question | Available evidence |
| --- | --- | --- |
| **Design effectiveness** | Does the recovery path resist takeover and match the risk tier? | Threat model, recovery policy, proofing/risk design, state machine, failure-mode reviews |
| **Implementation effectiveness** | Are tokens, session scopes, retries, binding, approvals, and revocation properly built? | Code/config reviews, integration tests, IAM settings, architecture evidence |
| **Operating effectiveness** | During the period, did real cases verify, revoke, audit, and handle exceptions cleanly? | Helpdesk cases, access/change logs, rebind events, review outcomes, incident records |

Having a signed recovery policy **does not prove** the system enforces it. Conversely, passing integration tests in a test environment **does not prove** production state and assisted recovery paths pass.

### 12.2. Measurable security claims

| Security claim | Required control | Minimum evidence |
| --- | --- | --- |
| Recovery secrets cannot be guessed/read from storage | CSPRNG, protected digests, secret storage | Design review, implementation checks, DB read tests |
| Codes/tokens usable only once | Atomic consumption, state transitions | Concurrency tests and replay tests |
| Challenges expire properly | TTL and server validation | Clock-manipulation/time-bound tests |
| BIND_ONLY cannot access business resources | Scope/audience checks | Negative authorization tests |
| Rebinding targets exact account owner | Subject binding, authenticator challenges | Cross-account tests, WebAuthn/TOTP verification tests |
| No policy bypass via helpdesk | SoD, approvals, and least privilege | Case sampling, audits, and role tests |
| Recovery is auditable post-event | Protected audit trail and correlation | Log structure, integrity/access reviews |
| Compromise leaves no lingering unauthorized access | Policy revocation, session/factor/grant audits | Post-recovery tests, incident drills |
| No account enumeration | Generic responses, timing/abuse reviews | API behavior tests, rate-limit verification |
| Legitimate subjects have appropriate support paths | Approved backup/re-proofing paths | UX/operational tests, case workflow reviews |

### 12.3. Evaluating evidence and scope

Evidence must be:

- **Relevant:** tied directly to security claims and threats.
- **With provenance:** who/what tool generated it, when, and how verified.
- **Version-accurate:** matching builds, configs, recovery policies, and standard editions.
- **Environment-accurate:** staging does not automatically represent production.
- **Reasonably broad:** covering success, failure, replay, races, support overrides, session revokes, and compromises per risk.
- **Repeatable:** preserving test runs, case refs, outcomes, and methods.
- **Protected:** avoiding leaks of recovery tokens, PII, documents, or exploitable support details.
- **Independently reviewed where needed:** especially for high-privilege accounts.

Testing only email password resets without testing helpdesk or backup codes cannot justify concluding **full Identity recovery is effective**.

### 12.4. Conclusion statuses

- **Effective in assessed scope:** sufficient evidence for checked criteria and recovery paths.
- **Partially effective:** some flows pass, while gaps or deviations remain elsewhere.
- **Ineffective:** evidence shows controls fail critical claims.
- **Insufficient evidence:** lacking basis to conclude.
- **Exception approved:** valid exception decision and residual risk; never morphs into "passing."
- **Not applicable:** approved rationale why requirements do not apply.

**Zero account takeover incidents in logs does not prove recovery is safe**, especially when detection may not cover all behavior.

## 13. Recovery assessment record template

The YAML below contains **illustrative data**, with no actual test outcomes yet:

~~~yaml
assessment_id: "IDENTITY-RECOVERY-DEMO-009"
service: "orders-api"
control_id: "CTRL-IDENTITY-RECOVERY-01"
policy_ref: "POL-IDENTITY-ASSURANCE"
standard_ref:
  id: "STD-ACCOUNT-RECOVERY"
  version: "demo-1.0"
risk_owner: "Orders Product Owner"
control_owner: "Identity Platform Owner"
scope:
  account_type: "customer"
  recovery_paths:
    - "preissued recovery code"
    - "assisted recovery"
  environments:
    - "integration"
  build: "demo-build-not-yet-verified"
security_claims:
  - id: "REC-01"
    requirement: "Recovery proof one-time and expires"
  - id: "REC-02"
    requirement: "Recovery capability limited to binding"
  - id: "REC-03"
    requirement: "Authenticator binding verifies challenge"
  - id: "REC-04"
    requirement: "Revocation and audit after recovery"
evidence_plan:
  - "Atomic replay/concurrency tests"
  - "Negative tests for cross-account capability"
  - "Binding challenge verification"
  - "Helpdesk approval and SoD review"
  - "Session and authenticator revocation checks"
evidence_refs: []
design_review: "PENDING"
implementation_review: "NOT_VERIFIED"
operating_review: "NOT_VERIFIED"
assurance_conclusion: "INSUFFICIENT_EVIDENCE"
confidence: "LOW"
findings: []
next_action: "Run recovery security tests and attach evidence"
exception:
  approved: false
  approver: null
~~~

In real projects, add **assessed_at, owner, reviewer, build ID, test run ID, environment, data scope, limitations, risk decision, expiration, and protected evidence paths**. Never place real recovery codes or user documents into routine audit dossiers.

## 14. Monitoring recovery via KPIs/KRIs

| Metric | Governance signal | Caveats to remember |
| --- | --- | --- |
| **Legitimate recovery completion** | Ability of valid users to recover via permitted paths | High rates do not automatically prove security |
| **Time to recover by risk tier** | Delay experienced by legitimate users | Speeding up must never trade away controls for bypasses |
| **Suspicious recovery attempts** | Detecting anomalous, repeated, cross-account requests | Depends on detection quality |
| **Token replay rejection** | Tests/monitoring showing used codes cannot be reused | Production may have race variants needing separate evaluation |
| **Expired proof/capability rejection** | TTL control effectiveness | Inspect clock skew, caches, and environment |
| **Recovery-limited scope enforcement** | Capabilities cannot access other functions | Count tests with accurate denominators |
| **Factor rebind audit coverage** | Ratio of rebinds with valid audit events | Complete logs do not prove the rightful subject acted |
| **Session/revocation verification** | Ability to terminate suspicious access post-recovery | Separate lost-factor vs. compromise branches |
| **Helpdesk assisted recovery exceptions** | Volume and aging of high-risk exceptions | Inspect individual cases, not just counts |
| **False denial / support burden** | Legitimate users improperly denied | Appeals must not leak data |
| **Repeated recovery and takeover signals** | Re-takeover risks, recovery abuse | Distinguish legitimate needs from attacks |

Hypothetical example: out of 100 token recovery tests, 98 PASS and 2 permit reusing tokens after consumption. Never conclude "98% effective" if **two replay bugs** enable account takeover; log critical findings by impact and remediate.

Another number: 30 recovery scenarios require checking, with valid evidence for 20. **20/30 = 66.7% coverage** describes verification completeness only—**never that the system is 66.7% secure**.

## 15. Responsibility assignment and risk decisions

| Role | Responsibility | Distinctions to keep |
| --- | --- | --- |
| **Identity policy owner** | Defines recovery requirements, risk tiers, and allowed paths | Cannot self-declare system operations pass |
| **Identity/IAM control owner** | Designs and maintains proofs, grants, authenticator binding, revocation | Must supply evidence of actual controls |
| **Application owner** | Prevents recovery tokens from bypassing business authorization | Owns app integration paths |
| **Support/helpdesk owner** | Training, assisted recovery workflows, support agent controls | Cannot arbitrarily skip proofing/approvals |
| **Security analyst/incident response** | Fraud detection, compromise handling, preserving evidence | Coordinates without replacing risk owner authority |
| **Risk owner** | Decides risk treatment/acceptance within authority | Does not substitute for technical verification |
| **Assurance reviewer/auditor** | Evaluates evidence sufficiency and independence, scoped conclusions | Does not automatically remediate controls |
| **Privacy/compliance** | Reviews identity/document data and applicable obligations | Never assumes one technical solution is valid across all scopes |

Illustrative **RACI**:

| Activity | Identity owner | App owner | Helpdesk | Risk owner | Assurance reviewer |
| --- | --- | --- | --- | --- | --- |
| Design recovery policies/controls | **A/R** | C | C | C | C |
| Enforce BIND_ONLY inside apps | C | **A/R** | I | I | C |
| Workflow-compliant assisted recovery | C | I | **A/R** | C | C |
| Verify evidence and conclude independently | C | C | C | I | **A/R** |
| Remediate identity platform gaps | **A/R** | C | C | C | C |
| Risk decisions within risk owner authority | C | C | C | **A/R** | I |

Adapt RACI to the organization; if the same person approves assisted recovery and reviews themselves, assess risk-based independence requirements.

## 16. Common mistakes

### 16.1. Turning recovery into a weaker login path

**Wrong:** accounts mandate strong authenticators yet allow resetting MFA with public personal info.

**Right:** evaluate every recovery path by risk, demand matching evidence, restrict rights prior to binding, and monitor edits.

### 16.2. Treating email OTP as absolute identity proof

Mailboxes can be hijacked; email does not prove legal owners or tenant rights. **Must** evaluate trustworthiness and independent channels by risk.

### 16.3. Giving helpdesk unrestricted power to swap authenticators

Vulnerable to social engineering, insider abuse, and weak accountability. **Need** least privilege, case binding, SoD, approvals, and audits.

### 16.4. Weak token cryptography or missing attempt limits

Easy to guess, replay, and abuse. **Need** sufficient entropy, TTLs, single-use, rate limiting, safe storage, and anti-race design.

### 16.5. Opening a GET link completes recovery

Link scanners or browser previews can trigger unintended mutations. **Must** separate display/verification from sensitive edits; never use GET to bind authenticators.

### 16.6. Treating recovery capabilities as normal access tokens

A subject claim can trick systems into granting full user privileges. **Need** distinct purpose/audience/scopes, server-side enforcement, and negative authorization tests.

### 16.7. Resetting password while leaving hijacked sessions alive

Attackers retain sessions, OAuth grants, or self-registered authenticators. **Need** compromised-account recovery flows, session/factor reviews, and matching revocations.

### 16.8. Viewing or storing recovery codes in tickets/logs

Creates secondary secret leaks. **Must** mask and protect tokens, keeping audit metadata separate from secret values.

### 16.9. Testing only happy paths

Misses replays, races, wrong accounts, expired tokens, helpdesk overrides, denied flows, browser scanners, and revocations. **Need** threat-aligned test matrices.

### 16.10. Locking out everyone on suspicious requests

Attackers can spam requests to cause DoS. **Need** abuse protection balancing usability and legitimate user recovery paths.

### 16.11. Concluding safety from seeing zero alerts

Rules may be missing or logs dropped. **Must** simulate detections and test event routing and scenario responses.

### 16.12. Reusing old results for new flows

Adding passkeys, swapping IdPs, or changing support tools/email providers shifts trust boundaries. **Must** re-review designs and retest exact versions.

## 17. Identity recovery design and assessment checklist

- [ ] Identified account types and risk levels, including customer, staff, admin, and workload.
- [ ] Clearly distinguished forgotten passwords, lost authenticators, compromise, and federated recovery.
- [ ] Maintained a **recovery policy** with scope, conditions, authority, and version.
- [ ] Each recovery path has a threat model and testable security claims.
- [ ] Public personal info is never accepted as proof of control.
- [ ] Backup authenticators/codes or suitable paths exist when users lose devices.
- [ ] Tokens/codes have adequate entropy and storage protection, attempt limits, TTLs, and single-use.
- [ ] Consuming recovery proof is verified **atomically**, resisting replay and races.
- [ ] Recovery requests avoid easily exploitable account enumeration.
- [ ] Clients cannot pick subjects or mark themselves as having passed proof.
- [ ] **Recovery-limited capabilities** have tight account bindings, purposes, and narrow scopes.
- [ ] BIND_ONLY cannot invoke business APIs or grant special privileges.
- [ ] New authenticators verify via protocol/challenges before activation.
- [ ] Old sessions, tokens, OAuth grants, and authenticators are handled per recovery type.
- [ ] Proper notifications, unauthorized-change reporting, and post-audits exist.
- [ ] Helpdesk maintains least privilege, approvals/SoD, and case audits.
- [ ] Cases lacking sufficient evidence route to escalation/support without silent fail-open.
- [ ] SSO systems open no out-of-policy fallback login paths.
- [ ] Admin account recovery carries protections commensurate with blast radius.
- [ ] Evidence excludes recovery secrets or unnecessary documents/PII.
- [ ] Tests cover replays, races, wrong accounts, TTLs, CSRF/browser previews, and failure modes.
- [ ] Assurance conclusions state scope, environment, build, policy revision, and limitations.
- [ ] Findings have owners, deadlines, retest criteria, and authorized residual risk decisions.
- [ ] Reassessment triggers exist for changes to authenticators, IdPs, support workflows, or incidents.

Checklists organize work; checking all boxes **is not proof** that all recovery paths are secure.

## 18. Self-check questions

1. How does identity recovery differ from password resets and identity proofing?
2. Why can recovery channels be the weakest link in a strong MFA login mechanism?
3. When a user loses TOTP yet still holds a registered passkey, is document re-proofing needed? On what conditions does that depend?
4. Which dimensions do AAL, IAL, and FAL describe; how does recovery relate?
5. Why might multiple steps over the same email/phone number fail to provide independent evidence?
6. Can a single-use recovery code work twice under two concurrent requests? What mechanisms prevent that?
7. Why should a recovery capability only hold `BIND_ONLY` rights rather than calling the Orders API?
8. When binding a new passkey, what components must the server verify per protocol?
9. If account compromise is suspected, why might merely changing the password be insufficient?
10. Why is helpdesk considered a privileged access path?
11. What risk arises from returning "account does not exist" on recovery endpoints? Beyond response bodies, what channels can leak it?
12. What risks arise from email scanners, Referrers, history, and logs when sending tokens in URLs?
13. In the Spring Boot example, why must proof consumption be atomic and capability issuance consider transaction commits?
14. If the notification service fails while finalizing recovery, what invariants must the system protect?
15. Are staging integration test results sufficient to declare production recovery compliant?
16. When all authenticators are lost and no trusted method remains, what should organizations rely on to decide recovery?
17. Should admin accounts, regular customers, and machine identities share the same recovery workflow? Why?
18. Write a security claim and three negative tests for a compromised recovery email scenario.
19. Why does an approved exception not automatically mean recovery controls are effective?
20. What changes should trigger out-of-cycle reassessment of identity recovery?

## 19. Summary

**Identity recovery** is the process of **restoring digital identity control to the rightful subject without opening weaker account takeover paths**. Sound design separates forgotten passwords, lost authenticators, account compromises, enterprise SSO, and workloads; selects recovery proofs commensurate with risk; bounds tokens, lifetimes, privileges, and reuse; verifies new authenticators before activation; handles old sessions and credentials; and safeguards helpdesk, audits, and response channels. In **SECURITY_SECURITY_ASSURANCE**, a workflow's worth is confirmed only through **security claims, negative tests, design–implementation–operations evidence, and post-finding retests**, with conclusions stating exact scope and residual risk. Good recovery does not just get users back in—it preserves all trust established around their identities and access rights.
