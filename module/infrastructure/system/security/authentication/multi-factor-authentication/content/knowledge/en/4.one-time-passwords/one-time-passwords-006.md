# Protecting, Storing, and Replacing OTP Secrets

## 1. Why Is an OTP Secret More Critical Than a Six-Digit Code?

An authenticator app displays an OTP code for only a brief moment. Yet that code is typically generated from a **long-lived underlying secret**, known as an *OTP secret*, *seed*, or *shared secret*. If an attacker obtains the seed, they can generate valid future codes **without needing to steal the user's phone**.

This lesson belongs to the **One-Time Passwords** chapter on multi-factor authentication (MFA). It presents general security principles for online services, enterprise accounts, and authentication devices, **independent of any programming language**.

After this lesson, you will know how to distinguish a seed from an OTP code, protect seeds from creation and enrollment through revocation, design user-side and server-side storage, migrate devices securely, and respond when secret exposure is suspected.

**Opening scenario:** Minh switches phones. The OTP app on his old phone holds a work account. Minh takes a screenshot of the enrollment QR code and emails it to his personal address to scan on the new phone. While transferring codes this way looks convenient, **a QR image can contain the seed needed to clone the authenticator**. Anyone accessing that image can generate codes identical to Minh's app. This is far more serious than losing a single one-time code.

## 2. Identifying Exactly What Needs Protection

| Component | Role | Lifetime | How to Protect |
|---|---|---|---|
| **OTP seed** | Underlying secret used to generate/verify HOTP or TOTP codes | Typically until replaced or revoked | Keep confidential; protect during provisioning, storage, and backup |
| **OTP code** | Computed output presented in a single auth event | Short; depends on time or counter | Never share; enforce attempt limits and replay protection |
| **Binding record** | Links authenticator to account, algorithm, and config | Matches authenticator lifecycle | Control change permissions, track history |
| **Recovery code** | Backup secret when authenticator is lost | Until used, replaced, or revoked | Store separately; typically verified via suitable hash |
| **Session cookie/token** | Maintains session post-authentication | Per session policy | Prevent leakage and support revocation; not an OTP seed |

**HOTP (RFC 4226)** generates codes from a seed and counter; **TOTP (RFC 6238)** generates codes from a seed and time step. Both are OTP forms based on shared-secret cryptography. OTPs sent over **SMS/email** do not necessarily use a TOTP/HOTP seed on the receiving device: the system can generate a random code, transmit it over a channel, and verify that code. Thus, the **shared-seed** protection rules below apply primarily to HOTP/TOTP; SMS/email OTPs require additional delivery-channel protection, server-side code state, and channel-change workflows.

### Brief Example

```text
Minh's Authenticator                  Verification Service
  Holds secret K                        Holds protected secret K
  K + time/counter                      K + time/counter
            \                            /
            -> Compute OTP <-  (same algorithm)
                    |
          Minh enters code into service
                    |
          Verify + replay protection
```

The six-digit code is merely the **output**, whereas `K` is the critical secret material. Masking the code on screen does nothing if the seed leaks during enrollment or backup.

## 3. Lifecycle of an OTP Secret

```mermaid
flowchart LR
    A[Generate seed securely] --> B[Enroll and bind]
    B --> C[Store and use]
    C --> D[Audit / protected backup]
    D --> E{Device changed or leak suspected?}
    E -- No --> C
    E -- Yes --> F[Verify replacement request]
    F --> G[Enroll new seed]
    G --> H[Verify new authenticator]
    H --> I[Revoke old seed]
    I --> C
```

Each phase has distinct risks:

1. **Generation:** weak or colliding seeds can be guessed or reused.
2. **Provisioning and enrollment:** seed leaks via QR, URL, screenshots, logs, or shoulder surfing.
3. **Storage:** device, database, backups, or decryption keys are compromised.
4. **Verification:** codes are guessed, replayed, or relayed through a phishing website.
5. **Replacement:** attackers exploit a “lost phone” workflow to bind their own authenticator.
6. **Revocation:** the old seed continues to be accepted after the user thought they switched devices.

Overarching principle: **each authenticator has its own secret**, with its own identifier and state; authority to replace/revoke must be guarded like a sensitive operation. Never use a single global seed across multiple accounts or devices.

## 4. Generating Seeds and Binding Them to Accounts

### 4.1. Use a Cryptographic Random Source

Seeds must be generated with a **cryptographically secure pseudorandom number generator (CSPRNG)**, with length and entropy fitting the applicable algorithm/standard. Never derive seeds from usernames, phone numbers, timestamps, sequential numbers, or user passwords. Never invent custom OTP algorithms when standardized HOTP/TOTP and vetted libraries/protocols meet requirements.

Many HOTP/TOTP designs use 160-bit seeds and may use other lengths per algorithm and standard requirements; ensure sufficient entropy. More important than any single bit length is **never reusing**, never exposing, and protecting the seed's entire lifecycle.

### 4.2. Enrollment Must Be Verified

Typical TOTP enrollment flow:

1. User visits the service at the **legitimate address** and is authenticated at an appropriate level.
2. Service creates a unique seed for the new authenticator in an **inactive (pending)** state.
3. Seed is delivered to the authenticator app over a protected channel, typically a QR inside a valid enrollment session.
4. User scans the code and enters the first OTP to prove the new app received the seed.
5. Service **activates** the authenticator only after verification succeeds, records the enrollment event, and sends a change alert.

**Never treat displaying a QR as completed enrollment.** If the user closes their browser or an attacker grabs the QR image, the pending seed must expire/cancel per policy. When enrollment fails, never leave “pending” seeds hanging indefinitely such that they could be activated later.

### 4.3. Enrollment QRs and URIs Are Secrets

Many apps use URIs following the `otpauth://` convention with parameters like account name, issuer, algorithm, digits, period/counter, and **seed**. The QR typically encodes this exact URI.

**Never copy real URIs or QRs into emails, support tickets, analytics, web logs, chat histories, screenshots, or source code.** Prevent enrollment payloads from appearing in referrers, loggable HTTP URLs, browser caches, or improper storage. Use HTTPS, restrict access to the enrollment page, enforce short session lifetimes, and disable caching of sensitive content.

A QR is merely a **seed transport format**, not an inherently secure channel. A copied QR can create a cloned authenticator even while the user keeps the original device.

## 5. Storing Secrets in Authenticator Apps and Server-Side

### 5.1. On Phones or Hardware Tokens

Seeds must reside in protected storage commensurate with device and app capabilities: screen lock, encryption at rest, isolation from other apps, and OS key-protection facilities. With hardware tokens, some designs restrict or prevent exporting secrets.

Users should:

- Install authenticator apps from trusted sources, keep OS/apps updated, and enable screen locks.
- Never grant device or backup access to others just to “help fetch a code”.
- Never screenshot/save seeds or enrollment QRs in photo galleries, unencrypted notes, or shared cloud drives.
- Understand their OTP app's **sync and export policy**: recoverability helps, yet widens where seeds live.

**OTP sync is not insecure by default**, but you must know who can decrypt the backup, how the sync account is protected, and how old devices/copies can be revoked. Restoring one seed onto multiple devices means those devices can all generate valid codes; an HOTP/TOTP server generally cannot deduce *which physical device* produced a code.

### 5.2. On the Verification Server

Unlike passwords, which typically store a **salted hash verifier** without recovering plaintext, an HOTP/TOTP verifier needs **the ability to use the seed** to compute or verify expected codes. Therefore, **storing only a one-way hash of a seed is normally insufficient** for standard HOTP/TOTP verification.

Typical design encrypts seeds at rest, protects decryption keys with a key management system, and decrypts/uses them only within the authorized authentication service boundary.

| Protection Layer | Recommended Practice |
|---|---|
| Data at rest | Encrypt seeds with vetted cryptography; minimize plaintext copies |
| Encryption keys | Manage in KMS/HSM or isolated key system; never co-locate keys with data so anyone reading the DB can decrypt |
| Access control | Only the verifier service has least-privilege access to use seeds; separate profile-view access from decryption rights |
| In transit | Authenticated, protected connections; limit seed transit; never emit seeds to monitoring tools |
| Backups/replicas | Backups and replicas must also be encrypted, access-controlled, with retention and deletion policies |
| Logs and support | Never write seeds, `otpauth://` URIs, QRs, OTP codes, or decryption keys to logs/tickets |
| Revocation | Track `pending/active/revoked` status, change timestamps, auditing, and policy-driven deletion |

**Example storage model (conceptual data layout only, not a mandatory schema):**

```text
Account: u-204
  Authenticator A:
    type = TOTP
    status = active
    secret = <encrypted ciphertext>
    key_id = <reference to key in KMS>
    algorithm / digits / period = bound configuration
    last_accepted_step = <replay-protection metadata if used>

  Authenticator B:
    type = TOTP
    status = revoked
    revoked_at = <timestamp>
```

Metadata may require privacy protection yet **does not replace seed protection**. Never assume “encrypted in the database” suffices if staff, app servers, or pipelines can both read ciphertext **and** arbitrarily request decryption of any seed without controls.

### 5.3. Preventing Leaks Through Overlooked Places

Seeds can accidentally proliferate during testing, debugging, database restores, QR screenshots, customer exports, or phone backups. Audit caches, crash dumps, DB copies, error messages, and support tools. When handling seeds in memory, minimize plaintext scope/lifetime within platform capabilities; **do not claim every copy can be wiped from RAM**.

Never use production seeds in development, demos, or documentation screenshots. Every illustrative code/URI must be dummy data and **unusable for real accounts**.

## 6. Verifying OTPs Without Weakening the Secret

Good storage is not enough if the OTP checker permits bulk code guessing or accepts the same code repeatedly.

### 6.1. For TOTP

- Verifier and authenticator clocks should stay reasonably synchronized; accept a **small, controlled skew window**, never widen excessively.
- Verify the right account, authenticator, algorithm, period, and digit count registered.
- Rate-limit attempts by account, session, and risk context; stop brute force without making mass user lockouts trivial for attackers.
- When design requires an OTP to be **single-use**, store and check metadata of the accepted time step to block replay within the same window, even across multiple servers.
- Never log submitted OTPs or expected codes for “easy troubleshooting”.

Example: a TOTP verified at 10:00:12 must not remain acceptable repeatedly within the same time step just because a UI lets users resubmit a form. Handle concurrency across requests/replicas rather than tracking state solely in one server's memory.

### 6.2. For HOTP

HOTP uses a **counter** instead of a clock. The verifier must manage the corresponding counter, verify it, and **atomically update** it upon acceptance to prevent reuse. Counter resynchronization requires a bounded search range and anti-guessing controls; never open an unlimited window merely to avoid errors when users press generate repeatedly.

### 6.3. Do Not Confuse Replay Prevention with Phishing Resistance

Even when a code is accepted strictly once, a victim can still be tricked into entering it and an attacker can spend it **before** the victim. OTPs do not bind themselves to a domain or transaction. For high-risk accounts, consider **phishing-resistant FIDO2/WebAuthn** instead of just lengthening codes or tightening TOTP periods.

## 7. Moving OTP to a New Phone: Two Different Paths

### Path A — Transferring or Restoring Data Inside an OTP App

Some apps support direct account transfer or restoring an encrypted synced backup. This may preserve the **same seed** on the new device.

Pros: minimal user disruption. Limits: if the old phone retains a copy, **both devices can generate identical codes**; if the seed was ever exposed, moving to a new phone **does not make the old seed safe again**. Assess backup protections, sync account access, and ability to wipe the old device.

### Path B — Enrolling a New Authenticator with a New Seed

This is the preferred path when needing to **reliably revoke** the old device's code-generation capability or when seed compromise is suspected:

1. User starts a device-change request from the **legitimate website/app address**.
2. Service requires reauthentication commensurate with risk; never rely merely on public info or an easily hijacked email.
3. Service generates a **fresh, independent seed** and presents enrollment steps in a protected session.
4. User confirms one OTP from the new authenticator; service activates only upon success.
5. Service revokes the old seed per policy, notifies via registered channels, and logs the event.
6. User verifies login with the new factor and saves issued recovery options.

**Key decision point:** if an app only **copies the old seed** to the new phone, the old seed has not changed. To invalidate copies on lost or compromised devices, **replace the seed at the verifier** and stop accepting the old seed.

### Comparison

| Criterion | Transferring Seed Copy | Enrolling New Seed |
|---|---|---|
| Can old device still yield valid codes? | **Yes**, if a copy persists | **No**, once verifier properly revokes old seed |
| Suitable for normal device swap? | Possibly, per app policy | Yes |
| Suitable if seed leak suspected? | **Insufficient** | **Recommended**, alongside investigating and securing account |
| Requires MFA-change privilege on service? | Possibly not, if just copying same seed | **Yes** |
| Disruption risk | Lower if transfer succeeds | Requires clear verification and recovery flow |

## 8. Policy-Driven Seed Replacement, Rotation, and Revocation

**Device replacement** and **seed rotation** are not always identical. Rotation (*rotation/re-enrollment*) means the service generates, enrolls, and begins **accepting a new seed**, while stopping acceptance of the old seed per policy.

### 8.1. Routine Rotation

A workflow might include:

1. User requests authenticator replacement after trusted login and appropriate **reauthentication**.
2. Service creates a new authenticator record in `pending` state without overwriting the active seed.
3. User enrolls the new seed in their chosen app, enters a confirmation OTP, and verifies the outcome.
4. Service activates the new record and revokes the old record **under a clear security policy**.
5. Service notifies of the change via previously registered channels, writes an audit event, and provides recovery instructions.

If **two authenticators are temporarily active simultaneously** to avoid user lockouts, cap the duration/scope, track clearly which devices retain access, and enforce termination of the old seed. For privileged accounts or suspected compromise, **avoid unnecessary overlap windows**.

### 8.2. When a Device Is Lost and No OTP Remains

You cannot ask a user for a code from a lost phone. Therefore, the service needs **pre-prepared recovery paths**, such as:

- A separately registered and independently protected backup authenticator.
- Pre-generated **recovery codes**, stored safely and consumed once.
- Organization-approved identity verification procedures with risk assessment, restricted support privileges, and auditing.

Never allow “send an ID photo and read your phone number” as an unreviewed auto-unlock shortcut. Nor should support staff ever read out an old seed to generate codes for a user: **nobody needs to know a seed to assist legitimate recovery**.

### 8.3. Distinguishing Recovery Codes from OTP Seeds

Recovery codes are typically generated independently and used **once** for backup access or recovery. If the design only needs to check exact value validity, the service can store a **properly salted/keyed hash verifier** instead of keeping plaintext recovery codes. That differs from TOTP/HOTP seeds, which generally must be recoverable to compute HMAC.

Recovery codes must have strong entropy, attempt limits, one-time display per policy, revocability, and **must not serve as routine OTPs**. Once a code is used, destroy its ability to be reused; when generating a new set, revoke the old set.

### 8.4. Rotating Encryption Keys Differs from Rotating Seeds

A server can **re-encrypt seeds with a new KMS/HSM key** while keeping the underlying seed values unchanged. That is *rotation of encryption keys*, improving storage key hygiene; it **does not invalidate leaked copies of an OTP seed**.

Conversely, replacing a seed requires re-enrolling the user's authenticator and updating the verifier. If a seed was ever copied, merely rotating database encryption keys or deleting the current QR image **cannot stop an attacker from generating OTPs** using their existing seed copy.

## 9. Incident Response When OTP Secrets May Be Exposed

### Hypothetical Example

An employee accidentally uploads a TOTP enrollment QR screenshot to a widely visible internal support ticket. The next day, the system logs unusual sign-ins. While it cannot be confirmed as the sole cause, the seed may have been viewed or copied by unauthorized parties.

**Prioritized response steps:**

1. **Contain further exposure:** restrict ticket/copy permissions, stop sharing QRs/URIs, alert security per procedure. Never re-post the QR image in incident reports “as evidence”.
2. **Scope impact:** which accounts and authenticators had exposed seeds; do seeds appear in backups, logs, support systems, or device syncs?
3. **Cut off unauthorized access:** revoke or disable suspected-compromised authenticators per policy; use valid backup authenticators/recovery to keep access open for the legitimate user.
4. **Enroll a new seed:** perform appropriate reauthentication, issue a new seed, verify operation, and ensure the old seed **is no longer accepted**.
5. **Check sessions and account changes:** review unusual logins, revoke sessions/tokens where needed, check for unauthorized newly added authenticators, and inspect privilege or recovery-address changes.
6. **Fix root cause:** stop seeds from reaching logs/tickets, tighten access controls, and audit enrollment/backup workflows.

**Do not just change the password.** Passwords and TOTP seeds are distinct secrets; changing a password does not revoke an exposed seed. Conversely, if the incident indicates passwords or sessions were also exposed, remediate **each credential type** within its respective scope.

### Warning Signs Worth Investigating (Though Inconclusive Alone)

- User receives unexpected OTPs or MFA-change notifications.
- Logins from unrecognized devices or contexts.
- Account gains a new seed or backup factor not requested by the owner.
- Spikes in failed code guesses, altered code-usage cadence, or abnormal HOTP counter drift.
- Documents containing QRs/URIs/seeds discovered in unauthorized repositories.

**Distinguish root causes:** a TOTP relayed through a phishing page does not necessarily mean the seed leaked; likewise, seed exposure need not be preceded by phishing. Investigate based on evidence, and whenever evidence shows a seed was copied, replace the seed rather than waiting for the current code to expire.

## 10. SMS or Email OTPs: Differences in Storage and Replacement

For codes **randomly generated by the server and sent over SMS/email**, users normally hold no HOTP/TOTP seed. The server manages the active code or a **corresponding verifier**, along with expiration, account, authentication purpose, used status, and attempt count.

Key safeguards include:

- Generate unpredictable codes using a secure random source; avoid sequential or timestamp-based codes.
- Bind each code to the **right account, purpose, and context**; never allow a password-reset code to authorize a separate login action.
- Enforce expiration, attempt limits, rejection of used codes, and resend throttling so multiple active codes do not pile up unchecked.
- Never log plaintext codes or let support staff read active codes.
- When changing a receiving phone number/email, verify authorization securely, notify the old channel where appropriate, and consider cooling-off periods for high risk.

**Note:** SMS/email OTPs carry SIM-hijacking, mailbox-compromise, and phishing-relay risks. Even with solid code management, these are not phishing-resistant MFA by default. When changing a number/email after suspected compromise, inspect both the **communication channel** and **issued sessions**, not just a single code.

## 11. Three Practical Scenarios with Solutions

### Scenario A — Switching Phones While Forgetting the Old Device

**Prompt:** Lan uses a synced TOTP app to open her account on a new phone. Later, Lan sells her old phone without being certain she wiped app data.

**Analysis:** If both phones hold the **same seed**, codes on the old phone can still be valid. Switching phones does not mean the verifier deactivated the old authenticator.

**Resolution:** To cut off the old device or whenever clean wipe cannot be guaranteed, use the **service's new-seed enrollment flow**, verify a new code, and revoke the old seed. Also review sync account access and revoke other logged-in devices as needed.

### Scenario B — Database Stores Encrypted Seeds

**Prompt:** A service keeps TOTP seeds encrypted in its database, yet any support agent can invoke an API to decrypt any user's seed.

**Analysis:** Encryption at rest is insufficient if permissions to **use the decryption key** are overly broad. Support staff do not need to see a user's seed to help replace an authenticator.

**Resolution:** Separate roles by function, restrict decryption to the verifier service, enforce service identity controls with KMS/HSM, audit access, and remove seed-display features from support tools. Provide a verified reset/re-enrollment workflow instead.

### Scenario C — Rotating the KMS Key After an Incident

**Prompt:** A TOTP QR copy leaked. Operations re-encrypts the database with a new KMS key and concludes accounts are safe.

**Analysis:** The TOTP seed itself **did not change**, so the leaked seed copy can still generate codes. Rotating encryption keys protects stored data, not cloned authenticators.

**Resolution:** Revoke the old seed records, re-enroll users with fresh seeds through a protected flow, verify functionality, and inspect sessions/audits. Also remediate where the QR leaked and manage encryption keys properly.

## 12. Checklists for Users and System Designers

**For Users**

- [ ] Enroll OTP only on the real website/app; never send QR images or enrollment URIs to others.
- [ ] Lock and update devices; understand your OTP app's sync/backup policies.
- [ ] Prepare secure backups before changing or losing your phone.
- [ ] When an old device is no longer trusted, request a **new seed** rather than just copying codes to the new phone.
- [ ] If seed exposure or phishing is suspected, report the incident, review sessions, and replace the authenticator per official guidance.

**For Service Providers**

- [ ] Generate seeds with a CSPRNG, giving each authenticator an independent seed; never reuse across accounts.
- [ ] Enroll within trusted sessions, verify the first OTP, and expire pending records.
- [ ] Protect QRs/URIs; keep seeds out of caches, logs, tickets, and analytics.
- [ ] Encrypt seeds at rest, guard decryption keys, enforce least privilege, and protect backups.
- [ ] Verify TOTP/HOTP per configuration, enforce attempt limits, and prevent code replay.
- [ ] Support re-enrollment, `revoked` states, change notifications, and auditing.
- [ ] Ensure recovery is not significantly weaker than primary MFA; keep recovery codes single-use.
- [ ] Distinguish **rotating encryption keys** from **rotating OTP seeds** during incident response.
- [ ] Maintain capability to revoke sessions and scope impact when a seed or device is compromised.

## 13. References

- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counter-based OTP mechanism, secret protection, sync, and attempt limits.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time-based OTP mechanism, seeds, and validation window management.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator lifecycle, replay resistance, attempt limits, and authentication assurance.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): enrollment, replacement, recovery, MFA factors, and operational risks.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret protection, access control, key management, and rotation.

**Conclusion:** A short-lived OTP code is merely the visible tip of a **long-term secret**. To keep HOTP/TOTP secure, you must protect the seed during generation, provisioning, storage, and use; enforce attempt limits and replay protection during verification; and provide **fresh enrollment plus old-seed revocation** upon device change or suspected compromise. Copying OTPs to a new phone, deleting a QR image, or rotating database encryption keys **does not replace the seed**. Understanding that distinction preserves genuine MFA and limits account takeover risk.
