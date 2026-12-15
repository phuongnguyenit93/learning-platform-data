# Recovery Is an Authentication Path That Must Maintain Appropriate Assurance

A system requires users to sign in with a **phishing-resistant passkey**, yet when a phone is lost, they just click “Forgot password,” receive a link via email, and **delete all MFA**. Attackers need not break the passkey: they only need to compromise the mailbox. This illustrates a foundational authentication security principle: **an account recovery path is also a path to gain control of an identity**.

Account recovery must let legitimate users return when devices are lost, while **never turning a weak fallback into a bypass around all MFA requirements**. That does not mean every support step must use the lost device; instead, organizations must design **alternative evidence aligned with risk and the assurance level being restored**, tightly govern new factor binding, restrict privileges while evidence is insufficient, and leave audit trails.

This lesson belongs to the **Access Recovery** chapter within general **multi-factor authentication (MFA) security**, independent of programming languages, operating systems, or specific products.

> **Core principle:** Never judge a system solely by its strongest sign-in screen. Ask: **what path can someone lacking existing MFA factors take to add a new factor, mint a new session, or regain administrative privileges?** That path must be treated as part of the authentication and identity management mechanism.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **access recovery**, **MFA factor recovery**, **password reset**, **identity re-proofing**, and **new factor enrollment**.
- Explain why the **weakest recovery path** can degrade protection of the primary sign-in path.
- Relate **Authentication Assurance Level (AAL)**, **Identity Assurance Level (IAL)**, and access policies to recovery workflows.
- Compare backup factors, recovery codes, recovery contacts, email/SMS, helpdesk, and identity re-proofing by their specific risks.
- Design states **request → verify → restricted access → bind new factor → recovery completed**.
- Defend against code exposure, helpdesk impersonation, SIM swaps, mailbox takeover, contact-channel swaps, and abuse of live sessions.
- Determine when to **revoke factors, sessions/tokens, and alert over independent channels**.
- Test normal and abnormal cases with explicit criteria for **restored assurance**.

## 2. Password Reset Does Not Equal Secure Recovery

Several operations are often lumped under a “Recover account” button despite having distinct objectives:

| Operation | What changes | What must be protected |
| --- | --- | --- |
| **Password reset** | Replaces a *knowledge* factor | Reset authority, single-use tokens, alerts, and sessions |
| **MFA factor recovery** | Adds/replaces a lost authenticator | Authority to bind a new factor to the **exact account** |
| **Access recovery** | Lets users regain one or more services | Evidence sufficient for **granted privilege and action levels** |
| **Identity re-proofing** | Re-verifies requester identity when old evidence fails | Trustworthiness of verification beyond lost factors |
| **Compromised factor revocation** | Disables old credentials/seeds/tokens | Stops others from continuing to use leaked factors or sessions |
| **Recovery via IdP/SSO** | Restores authentication at federated identity source | Impact on **all applications depending** on that source |

An email link can **test mailbox access or start a reset flow**, yet **reading email does not by itself prove the requester satisfies initial MFA assurance**. Similarly, someone who knows a password after losing a FIDO2 key should not be allowed to bind a new key without appropriate verification.

## 3. Assurance Levels Must Tie to an Actual Authentication Event

**AAL (Authentication Assurance Level)** describes the assurance of an **authentication event**, not a permanent badge on an account. **IAL (Identity Assurance Level)** reflects the quality of identity verification and binding at registration or re-proofing. **FAL (Federation Assurance Level)** reflects protocol/assertion assurance between IdP and RP.

Three concepts must remain distinct:

- Someone thoroughly identity-proofed **does not automatically get a strong MFA session** if they just signed in with a weak method.
- A passkey can authenticate strongly **yet still be bound to the wrong account** through an insecure recovery/enrollment flow.
- A validly signed SSO assertion **does not prove a recovery method met the RP's required assurance**, if the RP fails to check authentication context and recency.

### What Does “Maintaining Appropriate Assurance” Mean?

1. **Never auto-elevate assurance:** after verifying via a weak channel, do not mark the session as high AAL merely because the account previously required MFA.
2. **Protect credential re-issuance rights:** bind new factors only after proving account control commensurate with risk.
3. **Never grant privileges exceeding evidence:** if strong recovery is incomplete, restrict privileges or deny sensitive actions per policy.
4. **Apply special cases on valid grounds:** standards have specific recovery/re-enrollment rules; **never assume the lost factor itself must always be presented**.
5. **Restore high assurance via fresh authentication:** after binding new factors, the user must authenticate per policy before receiving the corresponding assurance claim.

**Note:** There is no universal rule that “email + 24-hour wait equals AAL2/AAL3.” When claiming NIST compliance, verify exact provisions for **account recovery, authenticator binding, re-proofing, and AAL** in the applicable standard edition.

## 4. Threat Model: Who Can Exploit Recovery?

| Actor / capability | Attack goal | Targeted weakness |
| --- | --- | --- |
| Holder of **leaked password** | Add their own MFA instead of breaking existing MFA | “Sign in with password then add device” |
| Hijacker of **mailbox** | Use reset email to take over account | Treating email as sufficient to disable MFA |
| Perpetrator of **SIM swap** | Intercept SMS recovery codes | Switching SIM/number ownership or number porting |
| Holder of **stolen web session** | Delete authenticators, change recovery email | No reauthentication required before security edits |
| Holder of **leaked recovery code** | Bypass lost factor | Non-single-use or unthrottled codes |
| Impersonator calling support | Trick staff into resetting MFA | Public-info checks, missing procedures |
| Abusive insider | Alter another person's factors | Overbroad reset rights, lacking audits/approvals |
| Disruptive actor | Lock out rightful owner via fake recovery requests | Lacking anti-DoS protections |
| IdP controller | Mint sessions across multiple dependent apps | Compromised central identity/recovery administration |

**Assets to protect** go beyond passwords to include: federated identities, registered MFA factors, backup methods, recovery channels, recovery codes, session/refresh tokens, admin privileges, logs, and change histories.

### Quick Diagnostic Questions

If an attacker holds **the password without MFA**, can they register new MFA? If they hold **email without password/MFA**, can support help them wipe MFA? If they hold an **old session**, can they swap recovery channels before adding a new device?

Any “yes” answer must be justified by explicit **evidence, conditions, and privilege limits**, not by a workflow having multiple UI screens.

## 5. Common Recovery Paths and Their Limitations

| Recovery path | Useful when | Risks / assurance to evaluate |
| --- | --- | --- |
| **Registered backup authenticator** | Losing one of several keys/devices | Verify exact active factor, auth strength, and factor-change rights |
| **Single-use recovery code** | Primary method lost, pre-issued code batch kept | Copyable/phishable; enforce entropy, storage, single-use, rate limits |
| **Recovery via another authenticator** | Another bound factor of adequate level remains | One remaining factor may not satisfy every policy; inspect assurance |
| **Email verification** | Contacting, alerting, supporting partial recovery | Does not automatically equate to MFA; email can be hijacked or synced |
| **SMS/voice** | User lacks app, has registered number | SIM swap/porting; PSTN is a restricted OOB method per NIST |
| **Recovery contact** | Pre-designed supplementary verification mechanism | Vulnerable to collusion, social engineering; simple confirmation is not MFA |
| **Controlled helpdesk** | No valid factors left; manual assessment needed | Identity spoofing, privilege abuse, human error |
| **Identity re-proofing** | Lacking old credential usage evidence | Must defeat forged IDs, leaked data, and account mis-linking |
| **Break-glass** | Severe outage affecting special ops accounts | Must be separately governed; never an ordinary recovery path |

**Sensible priority order:** leverage **registered, sufficiently assured backup methods first** before turning to complex or weaker identity re-verification paths.

## 6. Overall Workflow: Recovery Is Not a “Skip MFA” Button

```mermaid
flowchart TD
    A["User requests recovery"] --> B["Assess account and risk"]
    B --> C{"Policy-compliant backup method remains?"}
    C -->|"Yes"| D["Authenticate with backup method"]
    C -->|"No"| E["Approved recovery / re-proofing workflow"]
    E --> F{"Sufficient evidence and authority?"}
    F -->|"No"| X["Deny or safe support"]
    F -->|"Yes"| G["Controlled recovery state"]
    D --> H["Register and verify new method"]
    G --> H
    H --> I["Revoke untrusted methods"]
    I --> J["Handle sessions/tokens + independent notice"]
    J --> K["Re-authenticate at privilege-required level"]
    K --> L["Restore appropriate access + close case"]
```

Stages must be **server-side stateful**, not merely UI pages. Users must never gain high-privilege sessions merely by **initiating** recovery or receiving an “in progress” email.

### Illustrative States

```text
RECOVERY_REQUESTED
    |
    v
EVIDENCE_PENDING -- cancelled / expired / exceeded limit --> CLOSED_DENIED
    |
    | Appropriate evidence verified
    v
RECOVERY_AUTHORIZED
    |
    | Bind and verify new authenticator
    v
NEW_FACTOR_VERIFIED
    |
    | Revoke old factors + review sessions/tokens
    v
RECOVERY_COMPLETED

Any state: if takeover indicators appear -> SUSPENDED_FOR_REVIEW
```

The **RECOVERY_AUTHORIZED** state does not mean a new MFA session exists. It permits only policy-defined recovery steps.

## 7. Preparing Before Device Loss

A secure recovery process starts **at MFA enrollment**, not post-incident.

- Encourage enrolling **at least one backup authenticator** when policy and usability allow.
- Issue **recovery codes** safely if supported and accepted; explain they are **secrets capable of regaining access**.
- Define **verified contact channels**, channel update procedures, and change alerting.
- Offer suitable methods for users **without smartphones**, assistive-tech users, or those needing accessibility accommodations.
- For critical accounts, consider **two separate keys** kept in distinct places; avoid uncontrolled OTP seed copying.
- Publish support procedures, owners, verification practices, and timelines/conditions per policy.

**Avoid paradoxes:** requiring authentication with the very lost factor in order to enroll a backup factor. Users should be prepared before that happens.

## 8. Backup Authenticators: Minimal Assurance Degradation When Done Right

Suppose an employee registered **two FIDO2 keys** at the IdP. One is lost while the other still works.

A feasible flow:

1. User accesses the service via official channels.
2. Signs in/authenticates with the **still-valid backup key** at the policy-required level.
3. Require **reauthentication** before adding a replacement key if the action is classified sensitive.
4. Enroll the new key using a **dedicated challenge**; confirm new credential belongs to the right account.
5. Revoke the lost key, notify of the change, and inspect at-risk sessions.
6. Record recovery evidence and finish.

In many cases, this is **authenticator replacement** rather than an assurance-lowering exception, because the user still holds a strong registered method.

**Distinction required:** two phones sharing one **copied TOTP seed** do not equal two independently revocable authenticators. If one device holding a shared seed is compromised, **rotate the shared seed** per policy.

## 9. Single-Use Recovery Codes: Small Yet Especially Sensitive

**Recovery codes** are typically issued pre-incident for storage independent of the primary device. They differ from TOTP:

- Not time-derived from a shared TOTP seed.
- Typically a **single-use consumable backup code**, not a 30-second rolling code.
- Can serve as basis for **a recovery step**, without granting all privileges or elevating auth state to high AAL by default.

### Security Requirements

1. Generate via **CSPRNG**, with entropy matching risk and applicable standards.
2. Issue within a **sufficiently trusted session**, explaining safe offline storage independent of the primary device.
3. Server-side, store **protected verification values**; for sufficiently random high-entropy codes use proper hashes or HMACs, avoiding plaintext retrieval storage.
4. Rate limit attempts, monitor anomalies, and prevent enumeration; **never reset failure counts arbitrarily on each new code request**.
5. Enforce **expiration, state, and single-use** by design; successful use must **atomically** invalidate the code.
6. Notify when codes are used or batches regenerated; never send real batches via tickets/chat.
7. Allow revoking old batches, issuing new ones after proper verification, and logging events.

### Usage Rule Example

```text
recovery_request: REQ-1042
account: ACCOUNT-42
requested_action: REBIND_MFA
recovery_code_status: AVAILABLE

If code matches and unused:
    mark CONSUMED atomically
    allow proceeding to bind new method
    do not auto-grant admin session or assume strong MFA satisfied

If code invalid/expired/used:
    reject, log attempt count, and apply protection policy
```

**Recovery codes are phishable like any typed secret.** If handed to a fake site, attackers can spend them first. Do not rely purely on codes being “hard to guess” to stop phishing.

## 10. Email, SMS, and Phone Numbers: Contact Channels Are Not Recovery Authority

### Email

A reset email can prove the **requester currently accesses the mailbox**. It **does not prove** the owner still controls old MFA factors, legal identity, or a recent multi-factor authentication.

Risks include: leaked email password, open mail sessions on other devices, auto-forwarding rules, shared mailboxes, and hijacked sync accounts.

### SMS/Voice

Phone numbers face **SIM swaps, number porting, subscriber transfers, or call forwarding**. Per NIST SP 800-63B-4, using PSTN for **out-of-band authentication** is a **restricted** method requiring review of specific conditions and controls.

### Consequences for Recovery

- Email/SMS can serve as **notification channels or one piece of a verification workflow**, never defaulting alone to stripping MFA.
- Changing notification emails/numbers is a **sensitive action**; do not let a newly changed channel serve as sole proof for subsequent operations.
- When old channels are lost, use a **separate workflow** with commensurate verification instead of sending a link to a self-supplied new address.
- Delivery failure or lack of reply **never implies user consent**.

**Never market “email recovery” as an AAL2 MFA event simply because email has its own inbox.**

## 11. Changing Recovery Channels Is a Sensitive Authentication Action

An attacker holding a stolen session could execute:

1. Change recovery email from A to attacker-controlled B.
2. Request MFA factor reset.
3. Receive code at B.
4. Enroll new passkey/TOTP and delete old devices.

If the system fails to treat **channel changes** as sensitive, login-page MFA protections are bypassed.

### Recommended Controls

- Require appropriate **reauthentication/step-up** before changing critical contact channels.
- Notify via the **pre-change verified channel** where possible and per policy.
- Evaluate **consecutive change chains**; never let a new channel immediately approve replacing other factors.
- Restrict privileges during high-risk windows or enforce controlled waiting periods when appropriate.
- Log old and new channels in privacy-preserving audit trails.
- If the owner reports “Not me,” launch **incident response** rather than just re-sending emails.

**A new address confirming email receipt does not prove the address change was requested by the legitimate owner.**

## 12. Helpdesk and Human-Handled Recovery

Manual support is helpful when all methods are lost, yet remains a prime target for **social engineering**.

**Minimum workflow should specify:**

- **Requester identity** and target account grounded in trusted sources; not just name, DOB, department, or public info.
- **Policy-accepted recovery evidence**, potentially including risk- and regulation-aligned re-proofing.
- **Support staff authority:** who can initiate, who approves, who executes resets.
- **Separation of duties** or dual-party approval for privileged accounts when needed.
- **User participation steps** per verification flow, rather than staff arbitrarily setting a password or adding credentials.
- **Independent notifications** and clear ticket logs of operator, reason, and outcome.
- **Request rate limits**, anti-harassment/DoS controls, and appeal channels.

### Practices to Avoid

- “Reciting DOB and last four phone digits earns an MFA reset.”
- “Support agents can delete all authenticators without logging a reason.”
- “Send the user's OTP to staff so they can check it.”
- “Post-reset, grant full admin account access immediately without reauthentication.”

**Helpdesk is not an exception outside security.** It is part of the **authentication/recovery path**, requiring commensurate identity checks, authorization, and traceability.

## 13. Identity Re-Proofing When All Factors Are Lost

If a user **has no valid authenticators or recovery codes**, organizations may need to re-proof identity per published policy.

Design considerations:

1. **Independent evidence sources:** what data verifies identity beyond the lost email/number?
2. **Anti-spoofing:** documents, videos, calls, biometrics, or profile data can be forged, replayed, or leaked.
3. **Accurate linking:** verified identity maps to the **exact internal account**, avoiding same-name mixups.
4. **Privacy:** collect only needed data; restrict purpose, viewing rights, and retention.
5. **Assessor/provider capability:** does the workflow meet required IAL/legal standards?
6. **Decision evidence:** store audit-grade outcomes and approval sources; avoid storing bulk ID photos without basis.
7. **Accessibility:** offer paths for users unable to supply one document/device type or verify online.

**Re-proofing does not equal “signing in with MFA.”** It may verify account ownership to **permit enrolling a new authenticator**, after which the user must perform a **fresh authentication event** at the required level.

See proofing concepts in [NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html).

## 14. Recovery Contacts and Social Attestation

Some products use **recovery contacts**: pre-designated people helping the owner upon device loss.

Benefits: avoids total reliance on one inbox or phone number, accessible for people lacking multiple devices.

Risks:

- Contacts can be deceived, compromised, or collude.
- Friends/colleagues may not know how to verify the requester.
- Contacts may leave organizations, change numbers, pass away, or become unsuitable.
- A simple “approve” tap might be mistaken for owner authentication.

**Recommended controls:** register contacts in advance while the account is trusted; restrict contact edits; notify on changes; consider multiple contacts or extra proof by risk; restrict contact power to **assisting recovery**, never direct owner login.

**Never automatically treat an acquaintance's confirmation as AAL-compliant proof.** Cross-check recovery rules and actual assurance design.

## 15. Policy Tiering by Risk Level

A **recovery decision matrix** keeps operations from acting arbitrarily:

| Scenario | Remaining potential evidence | More appropriate handling | Post-initial-step privileges |
| --- | --- | --- | --- |
| Lost one key, backup FIDO2 key remains | Active bound authenticator | Strong auth then replace key | Per actual auth strength and roles |
| Lost TOTP, recovery code remains | Pre-issued recovery code | Single-use code check, risk assessment, bind new factor | Only policy-allowed recovery steps until sufficient assurance |
| Lost device and suspected email compromise | Do not trust email as sole channel | Temporarily restrict, verify identity via independent flow | No immediate special privileges |
| Standard employee account lost all factors | No authenticators left | Authorized helpdesk/re-proofing | Restricted while evidence incomplete |
| Admin account lost all factors | Very high risk | Separated-approval recovery, monitoring, fresh strong auth | No auto-granting admin via email |
| Locked/suspected compromised account | Old evidence suspicious | Incident response first, independent verify and revoke credentials | Block or restrict per policy |
| Departed partner/employee | Access rights may have ended | Verify contract/role status pre-recovery | Do not restore revoked rights |

This table **does not mandate a universal evidence count for all AALs**. Systems requiring standard compliance must enforce exact **recovery categories, identity tiers, and auth rules** of the effective edition.

### When to Deny?

- Cannot verify right person for account, or unresolved spoofing indicators exist.
- The only channel the requester controls **is the suspected compromised channel**.
- Recovery would restore revoked or policy-violating rights.
- No method reaches the assurance needed for sensitive resources.
- Requested process breaches legal/contractual obligations or mandatory controls.

**Refusing a weak recovery path** does not mean abandoning users: provide secure support routes and transparency on required steps.

## 16. Recovery Sessions Are Not Full-Service Sessions

Users may need to perform recovery steps while lacking normal MFA. However, scope must be **purpose-restricted**.

Server-side **recovery grant** concept:

```yaml
recovery_request_id: "REC-2048"
subject_id: "ACCOUNT-42"
purpose: "REBIND_AUTHENTICATOR"
status: "EVIDENCE_VERIFIED"
allowed_actions:
  - "REGISTER_NEW_AUTHENTICATOR"
  - "VERIFY_NEW_AUTHENTICATOR"
expires_at: "2030-06-10T09:15:00Z"
max_uses: "policy-defined"
assurance_claim: "recovery-only; not an AAL elevation"
```

This is a **conceptual model**, not a raw token to ship to clients.

Core rules:

- Grants have **expiration**, bound to account/request and potentially valid sessions.
- Grants **cannot read sensitive data, alter permissions, transfer funds, or swap other channels**.
- New binding calls require an authorized grant/session; enforce CSRF, replay, and concurrency protections.
- If recovery is cancelled, expired, or suspected hijacked, **invalidate the grant**.
- Once enrolled, the user must authenticate with the new method **per real policy** before receiving corresponding access.

**“Allowed to re-enroll MFA” does not mean “MFA verified for all features.”**

## 17. Binding New Authenticators: Separate Approval from Activation

Once recovery is approved, **enrolling the new factor** still requires independent verification steps.

### Passkey Example

1. Verifier identifies exact account from the **approved recovery request**.
2. Issues a **dedicated WebAuthn registration challenge**, matching RP ID and origin.
3. Authenticator creates a new credential; app verifies registration response, challenge, and UV/attestation rules per policy.
4. Stores credential ID/public key bound to the right account, ignoring client-altered account IDs.
5. Ends pending state only after valid registration checks pass.
6. Notifies pre-change trusted channels where feasible.

### TOTP Example

1. Generate a **new seed via CSPRNG**, never reusing lost/exposed seeds.
2. Display QR inside the protected recovery session, never emailing QRs or using public QR generators.
3. Hold seed in **PENDING** state.
4. Require and server-verify the first TOTP code before switching to **ACTIVE**.
5. Revoke untrusted old seeds, handling replays/rate limits and audits.

**Recovery approves starting enrollment; registration proof confirms the new authenticator is properly bound.** Never skip the latter simply because helpdesk marked a ticket “approved.”

## 18. Device Loss and Device Compromise Are Two Different Scenarios

**Device lost, no compromise evidence:** risk remains; check screen lock/key protection, backup authenticators, and account sensitivity.

**Suspected compromise or leak evidence:** prioritize **incident response** and treat related credentials/sessions as untrusted.

| Action | Device lost, compromise unclear | Device compromised or strong leak suspicion |
| --- | --- | --- |
| Authenticate with backup method | Prioritize if remaining | Use only methods assessed **uncompromised** |
| Revoke old method | Per risk policy, may be needed early | Prioritize revocation and block reuse |
| TOTP seed shared across devices | Assess if seed rotation needed | **Rotate seed** if exposure suspected |
| Sessions/refresh tokens | Inspect, revoke by risk | Prioritize invalidating potentially exposed sessions/tokens |
| Notify account owner | Yes | Alert and instruct safe actions |
| Inspect recent activity | Recommended | Investigate per incident response procedures |
| Sensitive permissions | Re-authenticate before use | Temporarily restrict until verification finishes |

**Do not restore a new device while leaving old sessions alive unconditionally.** Changing authenticators does not inherently invalidate **old cookies, access tokens, or refresh tokens**; separate policy and revocation mechanisms are required.

## 19. Revoking Factors and Sessions Post-Recovery

A successful recovery should trigger a review:

- Which authenticators **are lost, suspected exposed, or no longer user-controlled**?
- Were any rogue credentials **not registered by the legitimate user** added?
- Are sessions on unknown devices, old session cookies/refresh tokens, or step-up grants still alive?
- Were contact emails/numbers, recovery contacts, backup codes, or trusted devices altered?
- Does current access still fit the role, contract status, and newly achieved assurance?

Designs may enforce **re-login** post-recovery. For high-risk or suspected-takeover accounts, consider **signing out other sessions**, revoking refresh tokens, and post-incident monitoring per policy.

### Federation

If the IdP handles recovery, RPs may still keep **separate sessions**. Never assume “reset MFA at IdP” automatically terminates sessions across every app. Inspect event propagation, logout, token revocation, and enforcement latency at each RP.

## 20. Independent Notifications for Owners to Detect Unauthorized Recovery

**Events worth considering for alerts:**

- Initiation of high-severity recovery requests.
- Recovery code consumption.
- Helpdesk MFA approvals or resets.
- Adding/removing authenticators.
- Changing recovery emails/numbers or contacts.
- Privilege changes post-recovery.

**Alert channels** should favor **pre-change verified channels** while still trusted, rather than solely newly added channels. If old channels are gone, systems need audited alternatives and must never mark “owner received” merely because a message was queued.

### Sample Alert

> **Security Notice: Sign-in Method Changed**
>
> A new MFA method was registered for account **n•••@example.test** at **09:30 on 10/06/2030 (UTC+7)** via the recovery process.
>
> If you performed this recovery, review your active methods and sessions in the official app. If **this was not you**, open the known app/service URL and select **Report compromised account** or contact official support.
>
> Never share passwords, OTP codes, recovery codes, or PINs with anyone to “confirm an alert.”

**Notifications are a detection and response layer**, not a substitute for proof required **prior to** adding a method.

## 21. Recovery Across IdP and Federated Applications

With SSO, identify **who owns identities and authenticators**:

| Case | Typical recovery owner | Application-side responsibility |
| --- | --- | --- |
| Login MFA managed at IdP | IdP/IAM | Check assertions/tokens, auth time/assurance, account status, and RP sessions |
| App holds **dedicated passkey** for sensitive actions | App/RP | Manage local credential rebind, recovery, and revocation |
| App uses central MFA, local transaction signing | IdP recovers auth; app protects transactions | Never treat IdP recovery as **transaction approval** |
| Partner signs in from external IdP | Partner IdP per contract; RP sets trust level | Verify issuer, identity mapping, `acr/amr` meaning, recovery risks |
| Workload/service accounts | Dedicated machine identity policy | Manage keys/certs/managed identities; don't force human MFA resets |

**An `acr` claim or fresh token timestamp does not prove recovery restored required assurance.** RPs must validate **actual auth events, methods, and assurance** per the IdP–RP contract, alongside account permissions and session age.

If an organization uses multiple IdPs, do not rely on a generic `acr=strong` string assuming all recovery flows offer equivalent assurance.

## 22. Mitigating Phishing, Harassment, and Fake Account Lockouts

Recovery paths are abused not only for takeovers but also for **denial of service**:

- Attackers spam reset requests to flood users with emails/SMS.
- Recovery forms leak account existence via differing error messages.
- Attackers submit bad requests locking out legitimate owners entirely.
- Recovery links get leaked via URL logs, browser history, or tracking tools.
- Phishing impersonates “account requires immediate verification” alerts.

### Controls

1. Return request outcomes that **resist account enumeration**.
2. Rate limit by sensible context without indefinitely locking legitimate users over stranger-sent bad requests.
3. Reset tokens/links need **high entropy, short lifetimes, single-use**, and protection in transit/at rest.
4. Keep tokens out of logs, analytics, third-party URL histories, or uncontrolled email forwarding.
5. Protect forms against CSRF, automation, and bulk guessing per risk.
6. Guide users to **open official websites themselves**, never entering codes on strange pages.
7. Provide support paths when recovery is spammed or codes fail to arrive.

**Never treat a sent email as proof the user received, read, or consented to account recovery.**

## 23. Applied Scenario A: User Loses TOTP Phone

**Context:** an employee had only a TOTP app on a lost phone, yet was previously issued **recovery codes** and the company runs centralized identity.

### Practices to Avoid

- Support asks for the account password and disables MFA indefinitely.
- Re-sending the old TOTP seed via email to scan on a new phone.
- Treating anyone who reads a recovery code as immediately authorized for all admin rights.

### Controlled Flow

1. User opens official recovery page; system records request bound to the **exact account**.
2. Verify **pre-issued** recovery code, rate limit attempts, and consume atomically once.
3. Check policy: does this code permit **starting new MFA enrollment** or require extra evidence by risk?
4. Grant restricted permissions for rebinding, never opening all functions automatically.
5. Generate **new TOTP seed**, protected QR, and verify first code.
6. Revoke lost phone's old seed; inspect sessions/tokens.
7. Notify still-trusted channels, audit, and require policy-compliant re-authentication before app use.

**Expected result:** rightful user returns with a new authenticator while the old seed stops working; no step turns a recovery code into a high-assurance session without sufficient proof.

## 24. Applied Scenario B: Admin Account Loses FIDO2 Key

**Context:** an administrator retains mailbox access only, having lost both primary and backup FIDO2 keys. Policy requires **phishing-resistant methods** for admin accounts.

### Challenges

- Email does not prove ownership of lost keys.
- Admin accounts can alter identity configurations for many users.
- Opening a password or SMS bypass severely drops protection.

### Feasible Workflow

1. **Temporarily restrict admin operations** and assess if urgent tasks must move to another compliant admin.
2. Initiate recovery via **official channels**, verifying identity and authority under a controlled workflow.
3. Apply **separated approval / dual control** if privileged-account policy requires.
4. Issue or bind a **new key** via independent checks and auditing; never just bind a caller-supplied key.
5. Revoke old keys and at-risk sessions/tokens.
6. Require signing in/re-authenticating with the policy-compliant new method before restoring admin privileges.
7. Alert trusted channels and conduct post-review.

**If evidence is still insufficient:** withhold full admin rights; route work through another approved operator/path. That is a secure decision, not a support failure.

## 25. Implementation Pitfalls to Avoid

| Error | Consequence | Right control |
| --- | --- | --- |
| Email reset suffices to wipe all MFA | Mailbox takeover → account takeover | Appropriate recovery proof and privilege limits |
| Treating recovery codes as strong MFA by default | Self-elevated assurance | Separate recovery grants from auth events |
| Non-single-use recovery codes | Replay | Atomic consumption state and rate limiting |
| Re-issuing old TOTP seed on device swap | Exposed seed stays usable | Generate new seed, revoke old seed |
| User changes recovery email via weak session | Cookie holder diverts channel | Reauthentication, alert old channel |
| Helpdesk resets via public info | Social engineering | Evidence-based re-proofing/approval workflow |
| Support agent self-approves own requests | Privilege abuse | Risk-based separation of duties |
| Recovery finishes while old sessions remain | Attacker retains access | Review and revoke sessions/tokens |
| New channel is sole alert recipient | Old owner remains unaware | Independent alerts over pre-trusted channels |
| Missing IdP/RP account mapping check | Binds new factor to wrong account | Subject binding and issuer validation |
| Recovery grant accepted by any API | Scope bypass | Short-lived, rebind-only scope enforced at APIs |
| Any bad request locks out account | Easy DoS disruption | Balanced rate limiting and support path |
| Retaining recovery ID photos indefinitely | Privacy risk | Data minimization and policy retention |
| Marking “recovered” without testing new factor | User still cannot sign in | Verify new credential prior to completion |
| Strong web recovery yet legacy API bypasses | Same account still hijackable | Audit all client/legacy/helpdesk paths |

## 26. Acceptance and Negative Testing

Execute only within **authorized accounts, environments, and devices**.

| Test case | Expected result |
| --- | --- |
| User retains policy-compliant backup authenticator | Permitted to swap factor via proper auth/step-up |
| Valid recovery code entered first time | Grants only defined recovery scope |
| Consumed recovery code reused | **Rejected** |
| Two concurrent requests with same code | No double acceptance violating policy |
| Guessing multiple wrong codes | Attempt limits, appropriate alerts |
| Password known without MFA | Cannot self-enroll new authenticator |
| Compromised email alone | Cannot drop MFA and gain high-privilege session |
| Change recovery email then immediately add passkey | Sequence controls enforced, old channel alerted |
| Attempt using recovery grant to view sensitive data | **Rejected out of scope** |
| Attempt binding credential to different account | **Rejected** |
| Unverified new passkey/TOTP | Remains un-ACTIVE, unusable as full factor |
| Old seed/key revoked | Old authenticator no longer accepted |
| Session created prior to recovery | Handled per revoke/reauth policy |
| Recovery cancelled, expired, or suspected exposed | Grant no longer valid |
| Helpdesk without approval permissions | **Cannot execute reset** |
| Staff impersonation via public info | Workflow does not auto-grant access |
| Notification email bounces | Error logged and handled per policy, not marked read |
| “Not me” alert response | Triggers incident response, asks for no OTPs |
| Locked session completes re-proofing | Does not restore revoked rights against policy |
| IdP recovery succeeds while RP keeps old session | RP enforces timeout/revocation per design |
| Admin account recovers via weak channel | Does not auto-restore admin rights |
| User cannot use smartphone/biometrics | Viable alternative exists without defaulting to dropping assurance |

**Evidence per test:** before/after account and authenticator state, actual achieved method/assurance, session/token validity, audits, notifications, and allow/deny verdicts. Never record **real recovery secrets** in test reports.

## 27. Self-Check Exercises

**Q1.** A system requires passkeys with UV to sign in, yet anyone receiving a reset email can delete passkeys and log in with password only. Where is the weakest defense?

**A:** **Account recovery**. It grants factor binding/removal rights lacking commensurate proof, allowing the login passkey layer to be bypassed.

**Q2.** A user keeps a valid backup FIDO2 key. Need MFA policy be lowered to replace the lost key?

**A:** Usually **no**. Authenticate with the policy-compliant backup method and execute enrollment/revocation per workflow.

**Q3.** Why not re-issue the old TOTP seed by email?

**A:** A seed generates many future OTPs. If the old device was lost or compromised, resending the old seed perpetuates a potentially exposed secret; issue a **new seed** and revoke the old one.

**Q4.** A recovery code was used to begin enrolling a new passkey. Has the user already reached the new passkey's AAL?

**A:** **Not automatically**. The code proves only what the **recovery workflow** permits. The new passkey must be validly enrolled/verified and the user must complete a policy-compliant auth event before receiving corresponding access.

**Q5.** Helpdesk asks birth date and manager name, then resets MFA on an admin account. Key risk?

**A:** **Social engineering and lack of independent proof**. Such facts are often discoverable; privileged account resets require tighter verification, RBAC, and approvals.

**Q6.** Post-IdP recovery, a user finds an unknown-device session still working in an app. Why?

**A:** IdP and RP can maintain **separate sessions**. Revoking authenticators or resetting at the IdP does not inherently revoke cookies/tokens at every RP; coordination mechanisms and policies are required.

**Q7.** Someone lacks a phone and cannot use fingerprints. Should an indefinite MFA-off exception be granted?

**A:** No. First offer an **alternative method still meeting assurance**, such as a PIN-protected security key or organization-approved mechanism. Accessibility must be designed upfront.

## 28. Secure Recovery Design Checklist

- [ ] Modeled recovery as **an authentication and authenticator-binding path**, not merely password reset.
- [ ] Distinguished **AAL, IAL, FAL**, and actual post-recovery event assurance.
- [ ] Identified which resources/user groups need stricter recovery policies.
- [ ] Prioritized **sufficient-assurance backup authenticators** over assurance-lowering paths.
- [ ] Secure recovery codes if supported: **entropy, storage protection, single-use, rate limits, audits**.
- [ ] Never treat email/SMS or public-info knowledge as **default strong MFA evidence**.
- [ ] Email, phone number, and recovery contact edits treated as sensitive actions.
- [ ] Helpdesk enforces risk-based identity verification, RBAC, and approvals.
- [ ] If re-proofing is needed, includes anti-spoofing, exact account mapping, and PII protection.
- [ ] Recovery grants **authorize only recovery steps**, never auto-granting transaction/admin rights.
- [ ] Challenges/codes/tokens expire, bind to request/account, and resist replay and race conditions.
- [ ] New authenticators must be **enrolled, verified, and activated** strictly per protocol.
- [ ] Lost or suspected exposed seeds/credentials are properly revoked/rotated.
- [ ] Post-incident sessions/refresh tokens and temp rights evaluated and revoked as needed.
- [ ] Considered separate IdP/RP sessions and logout/revocation mechanics.
- [ ] Recovery/factor-change notifications sent over **pre-change trusted channels** when possible.
- [ ] Mechanisms exist for “Not me” handling, escalation, and post-review.
- [ ] Protected against enumeration, request spam, token leaks in URLs/logs, and DoS.
- [ ] Suitable recovery paths exist for users without smartphones or unable to use biometrics.
- [ ] Recovery paths never restore revoked rights or violate contractual/legal policies.
- [ ] Tested **cross-account, wrong method, compromised email/SIM, replay, old sessions, helpdesk, and legacy/API bypass**.
- [ ] Clear owners, sufficient logs, sensible retention, and recovery case closure evidence.

## Key Takeaways

- **Account recovery is a path back to identity control**, needing protection equal to authentication itself.
- **Losing MFA does not mean dropping MFA**; favor backup methods, securely issued recovery codes, and independent verification workflows.
- **Recovery does not auto-elevate AAL.** Grant only access commensurate with actually verified evidence and effective policy.
- **Email, SMS, helpdesk, and recovery codes carry distinct risks**; never treat one alone as equivalent to a strong passkey.
- **Permitting rebinding differs from granting full sessions**; new methods must be verified before activation.
- **When device compromise is suspected, address credentials, recovery channels, and sessions/tokens**, not just swapping one factor.
- **Independent notifications, audits, and incident-reporting paths** help owners detect unauthorized recovery.
- **Secure recovery paths must both protect users and remain accessible**, with decisions aligned to risk and applicable standards.

### References

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): account recovery, authenticator binding, protecting codes and recovery methods, session management, and assurance levels.
- [NIST SP 800-63A-4 – Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): identity proofing, identity evidence, and re-proofing considerations.
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): IdP/RP relationships, protecting identity federation, and dependent app sessions.
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, anti-enumeration, request limits, alerts, and session safety.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recovery, changing authenticators, preventing MFA downgrade, and backup methods.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, attack detection, and login path protection.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookies, session/token revocation, and reauthentication.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): passkey management, cryptographic authentication, and ecosystem recovery capabilities.

**Scope of use:** Flowcharts, data structures, and scenarios here are educational examples. Real-world recovery design must check **assurance levels, legal requirements, effective standards, and organizational authority**; never claim a recovery flow is compliant merely because it includes multiple verification steps.
