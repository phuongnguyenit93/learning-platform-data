# Single-Use Recovery Codes: Secure Generation, Storage, and Verification

You lose your phone containing your authenticator app and cannot receive MFA codes. If the service only allows resetting MFA via an easily compromised email address, an attacker can bypass the strong sign-in mechanism. Conversely, if there is no fallback option at all, legitimate users can permanently lose access. **Single-use recovery codes** (sometimes called *backup codes*) solve this situation: the user stores a number of random secrets in advance and can present **an unused code** according to policy when they lose their regular authenticator.

A recovery code is not a “permanent secondary password.” It is a **sensitive pre-incident credential** that must be sufficiently unpredictable, securely stored, verified once, revocable, and must not become a weaker sign-in path that attackers can easily exploit. In particular, **a valid code does not by itself prove that the person entering it is the real-world identity owner, nor does it automatically confirm that the account has met every MFA assurance level**.

This lesson belongs to the **Access Recovery** chapter of the multi-factor authentication module, intended for understanding MFA and its related factors. This is general information security knowledge, **not tied to any programming language, operating system, or product vendor**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish between **recovery codes**, login OTP codes, SMS/email-delivered codes, and registered backup authenticators.
2. Explain how to generate codes using a **cryptographically secure pseudorandom number generator (CSPRNG)**, evaluate entropy, and choose a format that is easy to store yet hard to guess.
3. Design workflows for **issuance, display, storage confirmation, rotation, and revocation** without leaking codes in logs or support channels.
4. Describe how a verifier stores a **secret-protecting verification representation**, enforces attempt limits, and **atomically consumes codes** to prevent reuse under concurrent requests.
5. Analyze risks of **losing the code list, leaking screenshots, sync vault compromise, phishing, session hijacking, and recovery abuse**.
6. Define the permissions granted by a recovery code: restricted sign-in, authenticator replacement, or controlled recovery.
7. Build a checklist and test matrix for valid cases, invalid codes, used codes, distributed attacks, revocation, and factor changes.

## 2. What Is a Recovery Code and What Is It Not?

A **single-use recovery code** is a secret issued by the system or established through an approved mechanism, kept by the user outside the everyday authentication flow. When a recovery situation occurs, the verifier checks the code against the corresponding account and policy. After successful use, **that exact code must not be accepted again**.

| Mechanism | How is it created/used? | Key distinction |
| --- | --- | --- |
| **Single-use recovery code** | Pre-issued, stored as a backup; used only once for a defined recovery flow | Does not periodically regenerate new codes; used codes must be invalidated |
| **TOTP** | Authenticator uses a seed and time to generate successive short codes | Losing the seed/authenticator may require recovery; TOTP is not a recovery code |
| **HOTP** | Authenticator uses a seed and a counter | Uses a counter synchronization mechanism different from static backup codes |
| **SMS/email OTP** | Service generates a fresh code and sends it over a delivery channel | Channel-dependent; not a pre-issued set of codes kept for storage |
| **Backup passkey/FIDO2 security key** | A separately registered authenticator/credential | Can be a strong backup method, but is not a “paper code” |
| **Reusable backup password** | A secret that can be reused | Lacks *single-use* semantics; different risk profile and should not be misnamed |

**A recovery code is not inherently an independent MFA factor.** It is a secret that the user can save, copy, share, or have stolen. When used to **replace the second factor**, the assurance level of the recovery flow must be evaluated strictly according to policy. In particular, if the code is stored alongside a compromised password, a single vault compromise can expose both secrets.

### 2.1. Two Common Purposes Must Be Clearly Defined

- **Backup sign-in:** the user presents a password (or other evidence) and a recovery code in place of an unavailable authenticator; the system determines subsequent session privileges according to policy.
- **Authenticator re-issuance:** the user uses a recovery code in a sufficiently strong verification flow to revoke the old factor, register a new factor, and restore access.

A single code **should not automatically grant all privileges**: if designed only to initiate recovery, it must not automatically allow money transfers, audit deletion, or administrative role assignment without additional controls.

## 3. Threat Model: What Does an Attacker Want to Achieve?

To design properly, it is necessary to identify assets and abuse paths.

~~~text
Goal: unauthorized access via the recovery path
|
+-- A. Obtain an actual code
|    +-- Screenshots of the code list, printouts, unprotected storage files
|    +-- Compromise of password manager/sync vault/backups
|    +-- Phishing or impersonating support staff to ask for codes
|
+-- B. Guess codes online
|    +-- Codes too short or generated with insufficient randomness
|    +-- No attempt limits; rotating IPs/requests to keep guessing
|
+-- C. Reuse a single code multiple times
|    +-- Failing to update the used state
|    +-- Two concurrent requests both accepted
|    +-- Replaying a code in another session/account
|
+-- D. Abuse the code issuance/rotation workflow
|    +-- Hijacking a session to view/generate a new code list
|    +-- Changing MFA via recovery without permission checks
|    +-- Helpdesk resetting MFA based on easily known information
|
+-- E. Abuse privileges after recovery
     +-- Retaining sessions issued before the code was revoked
     +-- Adding the attacker's authenticator and maintaining persistence
~~~

**Protecting only the string comparison step is insufficient**. Protection must cover the entire issuance lifecycle, where users store codes, state at the verifier, recovery permissions, and post-completion sessions.

### 3.1. Trust Boundaries to Draw

1. **User and code storage location:** paper sheet, physical safe, password manager, or personal device.
2. **Issuance/display channel:** authenticated account management page, protected transport, browser/application.
3. **Verifier:** where information is stored to validate codes, attempt counters, and used/revoked state.
4. **Account management service:** where authenticators are revoked, new ones are registered, sessions are issued, or recovery info is reset.
5. **Support path:** helpdesk, alternative recovery mechanisms when the user loses both codes and authenticators.

## 4. Standard Lifecycle of a Code Batch

~~~text
   User authenticates strongly enough to manage recovery
                         |
                         v
              Generate random code list
                         |
                         v
       Store verification representation at verifier
                         |
                         v
         Display securely to the user ONCE
                         |
                         v
                      Active
                  /      |      \
                 /       |       \
                v        v        v
          Use a code  Revoke    Rotate to
                |      batch    new batch
                v        |        |
          Code consumed  v        v
                |     Revoked  Old batch revoked
                v
     Controlled recovery / factor-replacement flow
~~~

Each code belongs to an appropriate state such as **active**, **consumed**, **revoked**; **expired** may be added if policy specifies an expiration. Do not let a consumed code revert to active merely because the user signs in successfully or the system restarts.

A batch may consist of **multiple single-use codes** to handle different incident occurrences. “Single-use” applies **to each individual code**, not necessarily that the entire batch can only be used once. However, the system may mandate **rotating the entire batch after a high-risk recovery event**; this policy must be explicit.

## 5. Code Generation: Sufficiently Random, Unpredictable

Codes must be generated using a **CSPRNG** capable of producing independent and unpredictable secrets. Do not use:

- Incrementing counters, dates, phone numbers, or account IDs.
- Non-cryptographic random functions.
- Values derivable from issuance timestamp, email address, or previous codes.
- A weak seed used to issue the same code sequence to multiple users.

### 5.1. Understanding Entropy Instead of Just Counting Characters

If a secret is chosen **uniformly** from a set of \(N\) values:

\[
H=\log_2(N)\ \text{bits}
\]

With an alphabet of \(A\) independent characters, where each code has \(L\) uniformly chosen characters:

\[
H=L\log_2(A)
\]

| Ideal random code format | Approximate entropy | Notes |
| --- | ---: | --- |
| 6 decimal digits | 20 bits | Better suited for short-lived OTPs with strict attempt controls, should not be assumed sufficient for long-term recovery |
| 12 decimal digits | 40 bits | Requires particularly rigorous evaluation of attempt limits and verifier leaks |
| 20 characters from a 32-character alphabet | 100 bits | Can be grouped for easier user reading/copying |
| 26 characters from a 32-character alphabet | 130 bits | Example of a long secret format, strong against guessing space |
| 32 random hex characters | 128 bits | Fairly long for manual entry but easy to represent |

These numbers only hold if **every character is chosen independently and with equal probability** or the code is encoded without losing entropy from true random bits. **Adding hyphens, predictable prefixes, or public checksums does not increase entropy**.

**Design example:** generate 128 random bits using a CSPRNG, represented as 32 hex characters or another encoding that preserves entropy. This is a **learning example**, not a mandatory legal/standard threshold for every service. The entropy level must align with retention lifetime, risk profile, risk of verification data leakage, and attempt budget.

### 5.2. Each Code, Account, and Issuance Must Be Isolated

- Generate **independent codes** for each slot in the batch; avoid duplicates within a batch and across scopes that require protection.
- Bind codes to the **exact account/tenant and purpose** at the verifier.
- When re-issuing, generate a **completely new batch**; do not compute new codes by modifying the last characters of old codes.
- Do not include seeds or code-generation secrets in logs/analytics.

## 6. Usable Formatting Without Leaking Secrets

Codes can be grouped into short blocks to reduce manual transcription errors. **Illustrative example only, not real codes**:

~~~text
Recovery code 1: R7QX-M4PN-K8TC-5V2H-9JFD-W6AY
Recovery code 2: U3BN-8QWV-F6TR-X2CH-7KMP-L5DA
~~~

**Do not infer the entropy of example strings** without knowing the alphabet, generation rules, and true random length. Codes in documentation have no authentication value.

Presentation principles:

1. Choose an alphabet that avoids confusing characters like **O/0, I/1** when aligned with accessibility needs.
2. Allow **secure copying, printing, or saving** with guidance; support screen readers when needed.
3. Explicitly specify normalization of **case, whitespace, and grouping separators** before verification; do not apply normalization that inadvertently alters the secret.
4. **Sequence labels** can be used so users can mark “code #3 used”; the label is metadata, not a secret, and must not be used as the sole element for verification.
5. If using a public checksum to detect entry errors, ensure **checksum bits are not counted toward security entropy** and still verify the entire code per policy.

There is no need to force users to re-enter a long code multiple times just to prove they saved it; storage can be confirmed appropriately without causing them to **hand the secret to support staff**.

## 7. Code Issuance: Re-authenticate Before Creating or Rotating a Batch

The ability to view or create new recovery codes can be **equivalent to granting future login access**. Therefore, the recovery management page is a sensitive operation.

Reference flow:

1. The user accesses the **official security page** over a protected session.
2. The service identifies the **exact account, tenant, and management permissions**.
3. If policy requires, perform **recent authentication/step-up** using a sufficiently strong existing authenticator.
4. The verifier generates a new code batch and **verification representation**, bound to the exact account.
5. Display the code batch to the user over a protected connection, with a warning that it is **shown only once**.
6. The user stores it in a safe place; the system provides a way to acknowledge instructions without collecting the codes via support channels.
7. When the system records the active batch, log an **audit** event and notify known security channels.

**Do not allow a hijacked old session to view all currently active codes in plaintext.** If the design stores a one-way verification representation, the system **cannot and should not “re-display old codes”**. When the user no longer has the codes, the solution is typically to **revoke and issue a new batch after appropriate verification**.

### 7.1. Distinguishing “Create New” from “Re-view Codes”

| User request | Secure behavior |
| --- | --- |
| “Let me see the issued codes again” | Do not return old secrets if the system only stores verification representations; guide them to generate a new batch |
| “Generate a new batch to replace the old one” | Reauth/step-up, confirm impact, and replace batch per policy |
| “Lost printout” | Determine if a secure copy remains; if not, revoke and re-issue |
| “Suspected code exposure” | Emergency revocation, investigate sessions and recovery; do not continue using suspected exposed codes |

## 8. Display, Delivery, and Storage: Shared Responsibility

### 8.1. On the Service Side

- Display codes via an **authenticated interface over a protected connection**, minimizing caching or browser history retention.
- Avoid transmitting codes via **URLs/query strings**, plain email, push notifications, logs, analytics tools, or crash errors.
- Prevent codes from appearing in support tickets/chats or on screens of staff who have no need to see them.
- Enforce policies protecting the display page against **XSS, access from hijacked sessions**, and automated content scraping.
- Store only the necessary **issuance evidence, state, and verification representation**; do not keep plaintext for convenience of “resending.”

**Display once** is a risk-reduction principle, but error states must be handled sensibly: if the page disconnects before the user receives the codes, the system can cancel the request and re-issue after verification, rather than leaving an active batch that the user never received.

### 8.2. On the User Side

Storage methods may be suitable depending on risk:

| Storage location | Advantages | Risks to consider |
| --- | --- | --- |
| **Printout in controlled physical storage** | Works without Internet/phone | Loss, physical viewing by others, copying |
| **Protected password manager** | Easy retrieval, secure backup options | Depends on vault and sync account; risk of exposure alongside passwords |
| **Organization-managed secrets vault** | Access control, auditing, and handover processes | Must control who can view codes and break-glass procedures |
| **Separate, well-managed encrypted file** | Usable offline | Managing decryption keys, backups, and the device holding the file |

Avoid storing in **public notes, unprotected photos, group chats, forwarded emails, or broadly shared drives**. Do not tape the code batch onto the very device at risk of being lost along with the authenticator if the goal is backing up against losing that device.

**The goal is not always device separation at all costs**: a well-protected password manager can be a reasonable choice for many users. However, if both the primary password and recovery codes can be exposed in a single vault compromise, **the practical independence of the backup option decreases**.

## 9. Verifier Storage: No Need to Keep Plaintext Codes

The verifier needs to check whether **a presented code is in the list of valid codes for the right account**, rather than reading the code back as text.

Storage designs can use:

- **High-entropy random codes** and a corresponding **secure hash**, stored with account/batch/state metadata.
- Or **server-side keyed HMAC/digest** with keys protected separately, when suited to the architecture and risk model.
- Metadata: **account ID, tenant, batch ID, code reference, state, issued/consumed/revoked timestamps**, policy version.

**Recovery codes should not be stored in plaintext in the database for support convenience.** However, there is an important caveat: codes with only a few digits can be brute-forced **offline** very quickly if the hashes leak. **Storing a hash cannot compensate for weak entropy**. With sufficiently random and long codes, protected digests/HMACs alongside access controls are reasonable design choices; the specific approach must be evaluated against the threat model.

### 9.1. Example Record Structure — Not a Standard Schema

~~~yaml
recovery_code_record:
  account_id: "<account-id>"
  tenant_id: "<tenant-id>"
  batch_id: "batch-example-08"
  code_ref: "code-example-03"
  verifier_digest: "<protected-digest-not-plaintext>"
  state: "active"
  issued_at: "<server-time>"
  consumed_at: null
  policy_version: "recovery-policy-example"
~~~

Do not log user-entered codes or sensitive security digests to public logs. **If choosing keyed digests**, the key must have a lifecycle, access controls, rotation, and operational procedures for key loss.

## 10. Secure Code Verification: Right Account, Right Purpose, Single Use

A correct verifier must check:

1. The user is in an **allowed recovery flow**, not an unrelated API.
2. The target **account/tenant** is securely identified; A's code cannot unlock B's account.
3. The batch and specific code are **still active**, not revoked, expired, or previously consumed.
4. The code matches the **verification representation** using an appropriate comparison method, avoiding timing-leak logic where risk exists.
5. **Attempt budgets** by account/recovery flow/source have not been exhausted.
6. The current request has a valid **nonce/request ID, expiration, and purpose**, when policy uses these attributes.
7. Upon acceptance, the system **marks the code as used atomically** prior to or within the same transaction granting the recovery outcome; do not allow two requests to consume the code simultaneously.

~~~text
User enters code C to recover account U
                    |
                    v
   Check account state + recovery permission
                    |
                    v
   Check multi-dimensional attempt budgets
                    |
                    v
   Compare C against U's active code list
              /                 \
           Invalid             Valid
             |                   |
             v                   v
     Log error, throttle   Atomic consume C
             |                   |
             v                   v
      Safe response      Grant recovery access per policy
                                 |
                                 v
                     Audit + notify + review sessions
~~~

**Do not merely delete the code row after issuing a session** if another concurrent request could verify the same code. It must be guaranteed that **only one request can transition the code from active to consumed and receive the corresponding privilege**.

## 11. Preventing Replay and Race Conditions

Typical flaw:

~~~text
Request A                         Request B
    |                                 |
    v                                 v
Read code C = active             Read code C = active
    |                                 |
    v                                 v
Allow recovery                   Allow recovery
    |                                 |
    +---------------+-----------------+
                    |
                    v
       Same code accepted twice
~~~

A better design is **an atomic check-and-transition operation** keyed by the code record and account/request, conceptually:

~~~text
BEGIN ATOMIC OPERATION
    if code_record.account != requested_account:
        REJECT
    if code_record.state != ACTIVE:
        REJECT
    if request/policy is no longer valid:
        REJECT
    mark code_record.state = CONSUMED
    record recovery authorization / transaction outcome
COMMIT
~~~

**This is pseudocode, not directly executable transaction syntax.** Real systems must handle **idempotency, rollbacks, disconnects, retries, and multiple servers** so they neither “consume the code” while issuing duplicate privileges, nor grant privileges while leaving the code active.

### 11.1. Network Error Outcomes After Code Consumption

If the server consumed the code but the success response was lost, the user might see a “Network error,” retry entering it, and get rejected. This may be correct single-use security behavior, but UX needs to:

- Explain not to retry the old code indefinitely.
- Provide a mechanism to query the **authenticated recovery status** or resume from the recorded transaction, if supported by the design.
- Not grant privileges a second time just because the client resent the same request.
- Offer another code or an appropriate support path when the user has not completed recovery.

## 12. Attempt Limits: Long Codes Still Need Abuse Prevention

High entropy defends against secret guessing, but does not replace **rate limiting**. Some controls:

| Limit dimension | Purpose | Notes |
| --- | --- | --- |
| **Account/tenant** | Block concentrated attempts against a single victim | Avoid permanent lockouts that are easy to exploit for DoS |
| **Recovery flow/request** | Limit attempts on a specific request | Do not reset the total budget when creating a new request |
| **Source/device/network address** | Prevent abuse and high load | Do not equate IP with identity; NAT may be shared |
| **Recovery method** | Detect guessing across multiple backup codes or fallback paths | Prevent attackers from switching channels to gain fresh attempts |
| **Batch creation/rotation** | Prevent continuous issuance/rotation | Reauth, request limits, and audit |

Example **for tabletop exercise only**, not a default threshold: maximum **5 incorrect entries per recovery request**, plus an account-level failure budget within a time window, followed by cooldown or additional verification. Actual limits depend on entropy, risk profile, and user support capacity.

**Do not disclose via API** “4th code is valid but already used” to unauthenticated users; detailed responses can help infer the code batch and account state.

### 12.1. Do Not Turn Rate Limits into a Victim Lockout Tool

Attackers might deliberately enter wrong codes to block legitimate users. Therefore:

- Prefer **time-bounded throttling/cooldown** and risk controls over indefinite automatic hard locks.
- Have a support workflow to **verify the requester** when recovery access needs to be reopened.
- Maintain per-account and per-source limits, but do not lock out thousands of users just for sharing an IP.
- Monitor both **distributed guessing patterns** and continuous creation of new requests.

## 13. After a Code Is Accepted, What Is the User Allowed to Do?

This is the most critical **recovery policy** decision, and there is no single answer for all systems.

| Model | Privileges after using a code | Necessary conditions |
| --- | --- | --- |
| **Substitute second factor to sign in** | Can complete sign-in if the **first factor** is satisfied and policy allows | Valid code, replay protection, flow assurance evaluation |
| **Restricted recovery session** | Allowed into the recovery UI, **no automatic access to all resources** | Only permits factor registration/replacement under appropriate controls |
| **Sensitive account recovery** | Only initiates a workflow with additional checks | Additional identity proofing/reauth or approval per policy |
| **Privileged administrative account** | May require a separate recovery workflow with multiple approvers | Do not let a single secret unilaterally bypass all strong factors |

A recovery code can be a **lookup secret** or system-defined recovery evidence, but **does not by itself prove high AAL** or phishing resistance. For privileged accounts, using a code instead of a strong authenticator may need to be treated as a **controlled temporary downgrade event**.

### 13.1. Recommended Recovery Flow

~~~text
Normal authenticator missing or lost
                    |
                    v
       User opens official recovery
                    |
                    v
   Verify remaining evidence + backup code
   (according to policy and risk level)
                    |
                    v
         Atomic single-use code consume
                    |
                    v
  Grant restricted recovery or appropriate permissions
                    |
                    v
     Revoke lost/exposed factor if needed
                    |
                    v
      Register and test new authenticator
                    |
                    v
    Review sessions, notify, and audit
~~~

Do not force users to present a **lost authenticator**, yet do not **drop all identity and permission checks** either. If both codes and authenticators are lost, a **managed alternative recovery path** must be used—never disable MFA automatically.

## 14. Locking Recovery Sessions and Transactions to the Right Scope

An exposed recovery code could be tried from multiple devices. Therefore, when a code is valid:

- The verification outcome must belong to the **exact account/tenant and recovery session**.
- The **permitted purpose** must be defined: replace TOTP, revoke lost passkey, unlock account, or finish one login attempt.
- If granting restricted privileges, allow only **APIs required for recovery**; do not trust the client self-declaring a “recovered” role.
- Require the user to **confirm the exact change** to be executed.
- Maintain a **request ID/challenge and expiration state** so the result of request A cannot be used for B.
- When recovery finishes, **destroy or terminate temporary recovery permissions**; do not let a used code become a long-lived administrative session.

**A single-use code is different from a multi-request session.** A code might be used once to create a short-lived recovery session, but that session still requires **expiration, least privilege, CSRF protection, and revocation mechanisms**.

## 15. Rotating a Batch: Controlled Rotation and Revocation

Users need to generate a new batch when:

- The code list is nearly exhausted.
- The printout/file is lost while the primary authenticator is still available.
- Codes are suspected exposed via photos, chat, computers, or sync vaults.
- Organizational policy changes or a sensitive recovery event occurs.

**Batch rotation** should include:

1. Verifying permissions based on risk level, typically via **reauth/step-up**.
2. Generating an **independent new batch** using a CSPRNG.
3. Clearly communicating that the **old batch will be invalidated** when the new batch takes effect.
4. Ensuring the user has the opportunity to store the new batch securely; standard workflows may use a pending state and acknowledgment of receipt.
5. **Consistently activating the new batch and revoking the old batch**, avoiding multiple active batches simultaneously unless policy permits.
6. Logging audit events and notifying a previously verified channel.

### 15.1. If Old Codes Are Suspected Compromised, Do Not Wait for New Code Confirmation

In urgent risk cases, **immediately revoke the suspected batch per incident response procedures**, then re-issue or switch to managed recovery. Do not keep suspected compromised codes active just waiting for the user to print a replacement list.

### 15.2. Can a Used Code Be Re-issued?

**No.** Re-issuance must generate **independent secret values**, not revert a `consumed` code back to `active`. Marking a code as “unused” in the UI does not make the verifier forget its consumed state.

## 16. Lost Codes, Lost Device, and Suspected Leak: Three Different Scenarios

### 16.1. Lost Code List, Primary Authenticator Still Available

The user signs in with their existing method, performs sufficiently strong reauth, **revokes the old code batch, and issues a new batch**. Do not allow the system to resend old codes by email.

### 16.2. Lost Authenticator, Backup Codes Still Available

The user follows the **official recovery flow**, enters an active code along with additional evidence when required by policy. After the code is consumed, the system supports revoking the lost authenticator and registering a new one. Active sessions on the lost device must be evaluated.

### 16.3. Lost Both Authenticator and Code Batch

**There are no registered secrets left to automatically reopen the account.** Use an alternative ownership/identity recovery workflow commensurate with risk, with auditing and support staff controls. Do not allow knowing an email, birth date, or public information to automatically replace all factors.

### 16.4. Suspected Code Screenshot or External Exposure

Treat active codes remaining in the batch as potentially copied. Required steps:

1. Revoke the suspected batch from a trusted channel.
2. Review history of **which codes were used**, what recoveries occurred, and which authenticators/sessions were added.
3. Revoke anomalous sessions and authenticators if there are signs of account takeover.
4. Issue a new batch after appropriate reauth/recovery.
5. Review storage locations and how users/staff previously handled the batch.

**Changing the password does not automatically invalidate recovery codes** if the verifier still accepts them; the exact target object must be revoked.

## 17. Independence and Choosing Where to Store Codes

Recovery codes can reduce the risk of account lockout after device loss. However, **shared dependencies** with active factors must be evaluated.

| Storage design | Benefit | Correlated risk |
| --- | --- | --- |
| Printed codes in separate storage, phone holds TOTP | Usable when phone is lost | Risk of someone accessing the printout |
| Codes stored in the same vault as the primary password | Easy to find when needed | If one vault breach exposes both password and codes, both backup layers weaken together |
| Codes in the photo album of the same phone | Convenient to use | May be lost with the phone or synced uncontrollably |
| Codes in an enterprise vault with RBAC | Access control and auditing possible | People with vault viewing permissions become part of the threat model |
| Codes only on the lost device | No separate storage to remember | **Fails to solve** the loss of that device |

There is no single storage location suitable for everyone. Guidance should offer **clear risk models and feasible options**, avoiding having users hide codes so secretly that they cannot retrieve them when they lose their authenticator.

## 18. Privacy, Logging, and Customer Support

To investigate recovery abuse, the system should log:

| Audit field | Purpose |
| --- | --- |
| Protected account/tenant and batch/code reference | Know which batch/account a code belongs to |
| Issuance, consumption, revocation timestamps, and state | Lifecycle traceability |
| Verification result and internal rejection reason | Detect code guessing and replay |
| Request ID, source/context per policy | Correlate anomalous attempts |
| Reauth/step-up or recovery method applied | Evaluate restored privileges |
| Authenticators/sessions replaced, added, or revoked | Investigate post-recovery account takeover |
| Handler/approver when support staff are involved | Accountability and auditability |

**Do not log plaintext recovery codes**, even partially enough to assist further guessing; do not put codes into crash reports, telemetry, tickets, or support records. Restrict access permissions and audit retention according to security/privacy policies.

### 18.1. Support Staff Do Not Need to Hear the Codes

Users should not be asked to **read recovery codes over the phone, send via email, take photos, or paste into chat**. Users enter secrets only into the **official authentication interface**. Support staff can guide the workflow and verify **secret-free completion status**.

If special assistance is needed when all factors are lost, an **independent vetting and approval workflow** must exist, rather than turning reading codes to support staff into a default practice.

## 19. Sample Policy: Balancing Security and Recoverability

An **illustrative policy example, not a universal rule**:

| Decision | Reference policy |
| --- | --- |
| **Batch issuance condition** | User is sufficiently strongly authenticated and authorized to manage recovery |
| **Number of codes in batch** | A set of independent codes, e.g., 8 codes, each single-use |
| **Secret strength** | Each code generated via CSPRNG with risk-appropriate high entropy, e.g., 128 bits |
| **Display** | Only upon issuance; no plaintext re-viewing later |
| **Verifier storage** | Secret-protecting verification representation and state, no plaintext code retained |
| **Verification** | Right account/tenant/purpose, active, rate-limited, and atomic consume |
| **After use** | Grant session/factor-replacement capability per policy, not full permissions by default |
| **Rotation** | Reauth, generate independent new batch; consistently revoke old batch |
| **On suspected exposure** | Immediate revocation, investigate sessions/authenticators, and safely re-issue |
| **Privileged accounts** | May require additional approval/identity verification rather than a single code |

Numbers and choices are **inputs for threat modeling**. Production policies must evaluate **target authentication strength, code lifetime, attempt budgets, user needs, privacy, and applicable standard requirements**.

## 20. Security Test Matrix

Execute only against **authorized test accounts, mock codes, and lab systems**. Do not attempt to guess codes or hijack the recovery process of real accounts.

| ID | Test case | Expected result |
| --- | --- | --- |
| **T1** | Issue batch without reauth/sufficient permissions | Rejected per policy |
| **T2** | Valid batch issuance | Distinct, unpredictable codes bound to the right account |
| **T3** | View batch after prior issuance | Old codes are not returned in plaintext |
| **T4** | Valid, active code matching account and recovery flow | Consumed once and grants only appropriate recovery permissions |
| **T5** | Invalid code | Rejected, counted as one attempt; leaks no info about other codes |
| **T6** | Account A's code used for B | Rejected even if A's code is active |
| **T7** | Consumed code re-entered | Rejected |
| **T8** | Two concurrent requests with the same code | At most one request granted privileges under atomic state |
| **T9** | Expired recovery request/mechanism | Does not complete merely because the code is valid |
| **T10** | Multiple invalid codes across different IPs/requests | Account-level budget still enforces limits |
| **T11** | Sending code via query string/test logs | Design does not leak plaintext via URLs, telemetry, or audits |
| **T12** | Delete/revoke code batch | All old codes are no longer accepted |
| **T13** | Routine rotation | New batch works; old batch invalidated after state transition |
| **T14** | Suspected leak, emergency revocation | Old codes no longer accepted while issuing new batch |
| **T15** | Code used for factor recovery calls another admin API | Does not automatically possess privileges beyond recovery scope |
| **T16** | Disconnect after code is consumed | Does not grant privileges twice; safe UX/retry handling |
| **T17** | User has only a code and no authenticator | Follows recovery policy properly without demanding the lost factor |
| **T18** | Lost both codes and authenticator | Recovered only via another approved process |
| **T19** | Attempt limit deliberately exhausted | Does not cause permanent lockout without a safe support path |
| **T20** | Use recovery code to add new authenticator | Enforces permission checks, binding, audit, and session review |
| **T21** | Valid code belonging to another tenant | No cross-tenant recovery |
| **T22** | Multiple servers processing the same code | Consistent consumed state, no double consumption |

### 20.1. Security Invariants

- **Insufficient permissions to generate batch** → do not issue new secrets.
- **Inactive/used/revoked code** → must not be accepted.
- **Account A's code** → never grants access to account B.
- **One accepted code** → transitions to non-reusable state, even under concurrent requests.
- **Exhausted attempt budget** → switching to a new request or IP must not reset the overall limit.
- **Sign-in/recovery via code** → permissions and assurance level must follow policy, not full privileges by default.
- **Rotating or deleting batch** → must not leak plaintext via UI, logs, or support staff.

## 21. Three Real-World Scenarios

### 21.1. Still Has Password, Lost TOTP Phone

The user has a valid password, stored backup codes on paper in a safe place, and lost the phone containing the TOTP app. They sign in through the official recovery flow, present an unused backup code, and register a replacement authenticator.

**Checklist points:** code is consumed exactly once; does the TOTP seed on the lost device need revocation; are there sessions on the lost device that must be terminated; after recovery, does the account still have a sufficiently good backup option?

### 21.2. Code List Photographed, User Still Signs In Normally

A screenshot containing all recovery codes synced to an untrusted photo vault. The user has not seen anyone try to sign in yet.

**Checklist points:** do not wait for unauthorized sign-in before revoking. Treat the codes as **potentially compromised**, revoke the old batch, re-issue via a trusted session/reauth, and review recovery history, sessions, and authenticators.

### 21.3. Support Staff Asks User to Read Code Over the Phone

A user calls support because they lost their security key. Someone claiming to be staff asks them to read a backup code to “verify identity.”

**Checklist points:** this is a **recovery secret disclosure** risk scenario. Users should not read codes to anyone; support staff must direct them to an official interface or an independent identity proofing workflow. If a code has been disclosed, treat it as a potentially compromised secret.

## 22. Practice Exercises

**Exercise 1 — Batch Design.** Propose a code format with sufficient entropy and ease of entry for a general-audience service. Specify the randomness source, number of codes in a batch, grouping scheme, and why prefixes/checksums are not entropy.

**Exercise 2 — Storage Design.** Describe a verifier record containing account ID, batch/code reference, digest, and state. Explain why plaintext is not stored and why hashing cannot rescue overly short secrets.

**Exercise 3 — Atomic Consume.** Two requests present the same unused recovery code to two different servers. Draw a state flow ensuring at most one request succeeds and consistent audit logging.

**Exercise 4 — Post-Recovery Privilege Policy.** Compare a low-risk forum account and an admin account. What privileges does a single recovery code grant, what additional checks are needed, and should sessions be revoked?

**Exercise 5 — Lost Both Recovery Paths.** A user lost their phone and cannot find their paper codes. Design a valid support workflow that does not require knowing old codes and does not downgrade identity controls.

**Exercise 6 — Testing and Evidence.** Select eight cases from Section 20 and describe preconditions, requests, before-and-after state, responses, audit records, and evidence proving single-use enforcement.

## 23. Self-Check Questions

**Q:** Are single-use recovery codes the same as TOTP?

**A:** No. TOTP is recomputed from a seed and time; recovery codes are pre-issued, stored as backups, and permanently consumed upon use per policy.

**Q:** Can a sufficiently long code omit attempt limits?

**A:** No. High entropy prevents guessing, but rate limiting, API abuse protection, anti-enumeration, and recovery controls are still needed.

**Q:** Does storing codes alongside passwords in a vault negate all their value?

**A:** No absolute conclusion can be drawn. A vault can be well-protected and convenient, but **correlated compromise risk** rises if a single vault breach exposes both passwords and recovery codes.

**Q:** Can issued codes be resent by email if the user forgot to save them?

**A:** They should not be. The service does not need to store plaintext. When the user no longer has the codes, verify permissions and **issue a new batch, revoking the old batch**.

**Q:** Why not just verify the code is valid and mark it “used” after issuing the session?

**A:** Two concurrent requests could both use the same code. State must transition **atomically** coupled with the authorization decision.

**Q:** Does changing a password automatically invalidate old recovery codes?

**A:** Not by default. Codes or batches must be revoked at the verifier per policy; sessions and at-risk authenticators should also be reviewed.

**Q:** Does a valid recovery code by itself prove the user achieved phishing-resistant MFA?

**A:** No. Codes can be copied or phished. Assurance depends on the full flow, other evidence, recovery permissions, and account policy.

**Q:** If both authenticators and recovery codes are lost, can a service ask for a birth date and delete MFA?

**A:** Easily known information should not serve as the sole evidence. A managed recovery process with ownership/identity verification commensurate with risk is required.

**Q:** Can a consumed recovery code ever be re-issued with the exact same value?

**A:** No. A consumed code must never return to active; the next issuance must generate **new random secrets**.

## 24. Summary

A secure recovery codes system requires protection **from code generation through post-consumption**:

1. **Generate:** use a CSPRNG and appropriate entropy, with independent, unpredictable codes.
2. **Issue:** require appropriate permissions and re-authentication; display plaintext only upon issuance with safe storage instructions.
3. **Store:** users choose protected storage retrievable upon authenticator loss; verifiers retain **verification representations**, state, and metadata without plaintext.
4. **Verify:** exact account, purpose, request, attempt limits; **atomic consumption** to block reuse and race conditions.
5. **Recover:** grant appropriate privileges, potentially restricted to factor replacement; protect sessions and confirm new authenticators.
6. **Revoke:** on loss or suspected leak, rotate batches, inspect history, and address at-risk access.
7. **Audit:** record sufficient events for investigation without logging secrets or leaking them in support channels.

**Key takeaway:** **Recovery codes are not a shortcut to bypass security, but a pre-prepared and governed recovery mechanism.** They are only valuable when **sufficiently unpredictable, securely stored, accepted only once, revocable, and scoped strictly to recovery privileges**. A strong MFA design can still be defeated if an attacker hijacks a weak recovery path; therefore, treat recovery codes and their lifecycle as part of the **authentication system**, not an afterthought printed out and forgotten.
