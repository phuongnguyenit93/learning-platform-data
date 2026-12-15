# Secure Password Creation in the IAM Identity Lifecycle

## 1. What Is Password Creation and Where Does It Sit in the Identity Lifecycle?

**Password creation** is the act of choosing or generating a secret that a user or system will use as a **knowledge-based authentication** factor: the authenticating party must prove it knows that exact secret. In an **Identity and Access Management (IAM)** system, password creation can occur during initial user registration, new account activation, account recovery, authentication method changes, or initializing a credential for a legacy system.

This lesson belongs to the **Passwords** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, connecting account creation and access provisioning with **Joiner–Mover–Leaver (JML)**, **Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, auditing, and revoking residual access**.

A password is an **authentication credential**, not an **identifier** and not a **business permission**:

- **Identity proofing** establishes confidence that the enrolling person is the subject of the claimed identity.
- **Enrollment** binds an account to an authentication method, which may include setting a password.
- **Authentication** verifies whether the party signing in can prove possession of the secret per protocol.
- **Authorization** checks whether the authenticated identity/session is permitted to perform an action on a resource.
- **Lifecycle management** governs when accounts and credentials are created, changed, restricted, and disabled.

**Creating a strong password does not automatically prove the owner's identity, does not guarantee the security of every session, and does not grant access permissions.** Conversely, when an employee leaves, changing the password alone is not enough to replace disabling the account and revoking tokens, sessions, and permissions across target systems.

### Password Creation Scenarios

| Context | Who Initiates? | What Must Be Protected |
|---|---|---|
| Self-service account registration | User, subject to system conditions | Right person, password policy, no secret leakage |
| Enterprise Joiner | HRIS/IAM/IdP orchestrate invitation; user chooses password | No shared password sent to new hires; bound to correct record |
| Proactive password change | Authenticated user | Sufficiently strong session verification, anti-hijacking |
| Reset due to forgetting | Controlled recovery workflow | Prevent impersonators from replacing credentials |
| Temporary password for legacy app | System-generated per policy, narrow scope | Expiration, delivery channel, forced change where appropriate |
| Service account credential | Technical owner and secret management system | Random secret, vault, least privilege, rotation |
| Emergency (break-glass) account | Approved special procedure | Vault, access control, auditing, and periodic testing |

## 2. Which Risks Do Strong Passwords Defend Against?

An attacker can obtain or guess a password through multiple paths:

| Threat | How It Happens | Implication for Password Creation |
|---|---|---|
| **Online guessing** | Trying many passwords through a sign-in page | Block common passwords and throttle attempt rates |
| **Password spraying** | Trying a few common passwords against many accounts | Do not use common patterns or default passwords |
| **Credential stuffing** | Replaying username/password pairs leaked from another service | Each account needs a **unique password** |
| **Offline guessing** | Attacker holds password hashes and guesses on their own hardware | Increase unpredictability; server must hash with a dedicated algorithm |
| **Phishing** | User enters password on a fake page | Long passwords can still be exposed; use phishing-resistant auth and MFA where appropriate |
| **Malware/keylogger** | Device is compromised and secrets are stolen | Strong passwords do not replace device/session protection |
| **Operational exposure** | Credential appears in email, logs, tickets, or repositories | Never provision/store/transmit via insecure channels |
| **Social engineering/recovery abuse** | Outsider abuses support processes to reset a password | Recovery must verify identity and maintain an audit trail |

**Password strength resists guessing**, but it does not completely prevent phishing, malware, or improper server-side secret handling. Password creation must therefore be designed alongside authentication and lifecycle controls.

## 3. Core Principles for Creating Passwords

An appropriate password should possess these properties:

1. **Sufficient length:** length expands the search space, especially with strings chosen randomly from a large character set or passphrases drawn from a sufficiently large word list.
2. **Unpredictability:** not derived from names, birthdates, company names, phone numbers, product names, or keyboard patterns.
3. **Unique per account:** never reused between work and personal applications or across internal systems.
4. **Absent from breached or overly common lists:** system checks a *blocklist* per policy.
5. **Created and stored via trusted tools:** password manager, cryptographic random generator, or controlled provisioning workflow.
6. **Never transmitted or stored like public data:** avoid chat, unprotected email, shared documents, source code, logs, and screenshots.
7. **Compatible with the login mechanism:** verify technical limitations of legacy systems beforehand without accepting silent password truncation.

**Multiple character types do not automatically guarantee a good password.** A string with uppercase, lowercase, numbers, and symbols following a predictable pattern remains weak. Conversely, a long randomly generated string or a genuinely randomly selected passphrase can be both easier to use and harder to guess.

### Two Questions for Self-Assessment

- Could someone guess it from **personal information, organization details, a dictionary, or a predictable structure**?
- Has the password appeared in **another account or a prior breach**?

If the answer is yes or unsure, generate a new password using a trusted tool.

## 4. Three Common Approaches to Creating Passwords

### 4.1. Using a Password Manager for Random Generation

A **password manager** is the convenient choice for most accounts: the tool can generate a random, unique string, store it in a protected vault, and autofill it on the right application.

How to do it:

1. Choose an organization-approved password manager or a trusted tool for personal accounts.
2. When creating credentials for the specific application, use **Generate password**.
3. Prefer a long random password compliant with the service's policy; do not tweak a few characters around a personal pattern.
4. Save the credential alongside the exact domain or application identifier in the manager.
5. Verify the password is saved and works in the right place before ending the setup session.
6. Do not share copies over messages, documents, or tickets just as a "backup."

A password manager does not eliminate every risk: the manager account, the device in use, recovery capabilities, and vault synchronization still must be protected per policy.

### 4.2. Passphrases Consisting of **Randomly Selected** Words

A **passphrase** is a multi-word phrase. It can be easier to memorize than a jumbled string of characters, but it provides strong resistance to guessing only when **each word is chosen randomly and independently from a sufficiently large list**.

For example, using a Diceware-style process: rolling physical dice or using a cryptographic random number generator to pick words from a well-designed word list. Avoid song lyrics, famous quotes, slogans, or sentences you make up yourself, because familiar phrases easily appear in attack dictionaries.

If choosing \(k\) words independently and uniformly at random from a list of \(N\) words, ideal entropy is approximately:

\[
H \approx k \log_2(N)\ \text{bits}
\]

For example, **six words** chosen independently from a **7,776-word** list yield about **77.5 bits** of ideal entropy, assuming the selection process is genuinely random and the attacker knows the method/list but not the outcome. This is a mathematical example, **not an absolute security guarantee**; real-world attack resistance also depends on verifier protection, rate limiting, data exposure, and usage.

### 4.3. User-Chosen Passwords Without a Generator

When manual selection is unavoidable, prioritize **length, uniqueness, and unpredictability**, avoiding common memorable patterns like capitalizing the first letter, appending digits at the end, or using a project name plus year. Whenever possible, switch to random generation and memorize through practice or store in a password manager.

Users should never be required to create multiple passwords differing by just one character to meet periodic rotation schedules. Patterned variants create severe cross-guessing risk.

## 5. Length, Randomness, and Predictable Passwords

The **search space** of a password generated uniformly from a character set \(A\) with each position independent is \(A^L\) for length \(L\). Ideal entropy:

\[
H = L\log_2(A)
\]

Theoretical examples:

| Generation Method | Assumed Conditions | Ideal Guessing Resistance |
|---|---|---|
| 12 random characters from 62 characters | Cryptographic generator, uniform distribution | About 71.5 bits |
| 20 random characters from 62 characters | Cryptographic generator, uniform distribution | About 119 bits |
| 6 words chosen independently from 7,776 words | Wordlist and random selection process | About 77.5 bits |
| Project name + year + special character | Human-invented following common pattern | **Cannot be assigned ideal entropy like a random string** |

The numbers illustrate the difference between randomness and predictable patterns. Do not turn them into claims like "this password takes X years to crack," because attack speed depends on cryptography, hashing configuration, online attempt limits, attacker resources, and data leaks.

A **long password with a common structure** can still be weak. A **hard-to-type but short** password is not inherently strong either. Length combined with the **creation process** largely determines resistance to guessing.

## 6. Organizational Password Creation Policy

Password policy must be based on the **threat model and current guidance**, not solely historical rules such as mandatory monthly rotation or forced special characters.

Practices worth considering when designing a verifier:

| Item | Design Goal | What to Avoid |
|---|---|---|
| Minimum length | Choose based on assurance level, MFA, and applicable standards/policies | Accepting overly short passwords just because they contain many character classes |
| Maximum length | Allow long passwords and passphrases; support at least the level required by applicable standards | Silent truncation or unreasonably low caps |
| Blocklist | Reject common, compromised, or service-derived predictable passwords | Checking only for uppercase/numbers/symbols |
| Composition rules | Prioritize length and blocklists over rigid character formulas | Forcing predictable uppercase, digit, and symbol placement |
| Password change | Require upon exposure, suspected compromise, recovery, or justified policy | Unconditional periodic rotation causing sequential patterns |
| Paste/autofill | Allow pasting and password manager usage | Blocking paste, forcing easy-to-type weak passwords |
| Unicode and spaces | Handle consistently per standard, system behavior, and input/verify parity | Unclear secret transformations or byte-level truncation |
| Rate limiting | Throttle online guessing and detect attacks | Relying on password length to skip login protections |

For example, when an organization applies **NIST SP 800-63B**, it must check the **currently adopted edition and single-factor vs. multi-factor conditions** when setting minimums. Do not claim a system complies with a standard merely because it matches one row in a table; standards also include verification, verifier protection, and operational requirements.

**Do not force users to change passwords on a schedule without risk indicators or justified mandates**, as doing so fosters predictable variations. When credential compromise or suspected takeover is detected, trigger change/revocation promptly without waiting for the next cycle.

## 7. Is the Password Compromised or in a Blocklist?

When a user sets a password, the verifier should **check against lists of weak and known-compromised values** using a workflow designed to protect the secret. Lists may include:

- Passwords frequently appearing in breach datasets and common attack dictionaries.
- Passwords published from credential leaks.
- Contextually predictable strings: service name, organization name, username, and simple variants where policy dictates.
- Extremely common patterns such as keyboard walks and sequential strings.

If a password is rejected, user feedback should explain **the reason at a safe level** and guide creating a stronger one. Never echo the raw password in messages or logs.

**Never casually send plaintext passwords to external breach-checking APIs.** If external checking is needed, use an organization-vetted solution and privacy-preserving model—such as prefix-based hash lookup or an equivalent mechanism where suitable—while understanding security boundaries and outbound data exposure.

## 8. Generating Passwords with a Cryptographic Generator

For system-generated passwords, use a **Cryptographically Secure Pseudorandom Number Generator (CSPRNG)**. In Java, **SecureRandom** is a standard choice; never use **Math.random()**, timestamps, personal names, or an ordinary pseudorandom generator to produce security credentials.

Java example generating a random password from an allowed alphabet:

~~~java
import java.security.SecureRandom;

public final class PasswordGenerator {
    // Choose characters accepted by the target system; e.g., alphanumeric only.
    private static final char[] ALPHABET =
            "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
                    .toCharArray();
    private static final SecureRandom RNG = new SecureRandom();

    private PasswordGenerator() {}

    public static char[] generate(int length) {
        if (length < 16) {
            throw new IllegalArgumentException("Length below local policy");
        }

        char[] password = new char[length];
        for (int i = 0; i < length; i++) {
            password[i] = ALPHABET[RNG.nextInt(ALPHABET.length)];
        }
        return password;
    }
}
~~~

### Why Is This Pattern Suitable for Illustration?

- **SecureRandom** provides a cryptographic random source appropriate for security operations in a properly configured and operated Java environment.
- **nextInt(bound)** selects indices across the alphabet without hand-rolled modulo arithmetic that introduces bias.
- The alphabet is explicitly defined; it does not depend on randomness derived from timestamps or IDs.
- The password is returned as a **char[]** so the caller can attempt to zero out the buffer after use. Even so, **char[] does not guarantee every copy in the runtime/SDK is wiped**.
- The example uses a **16-character minimum as an illustrative code policy**, not a mandatory baseline for every system or standard.

### Limitations to Watch Out For

**Do not log, print to console, email, or store passwords in source code.** The snippet only generates a secret; it does not prove that **issuance, delivery, storage, rotation, or revocation** is secure.

If a target system mandates specific character classes, design the algorithm to meet policy without inadvertently reducing entropy or creating undesirable distributions. Consider revising policies if legacy composition rules harm usability without meaningful security gain.

**Do not re-implement cryptographic algorithms or random generators** when trusted, approved libraries exist. For human user accounts, it is normally better to let **users set their own password via an IdP flow** or use a password manager, rather than the organization generating and distributing plaintext.

## 9. Password Creation During Joiner and Identity Enrollment

When a new employee joins, the workflow can run **HRIS → IAM/IGA → IdP → applications**. Password creation is **one enrollment step** within that flow and should not become "IT creates the same password and emails it out."

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM / IGA
    participant IDP as IdP / Enrollment
    participant U as User
    participant APP as Target App
    HR->>IAM: Joiner event + identity ID + effectiveAt
    IAM->>IAM: Verify source, relationship, baseline permissions
    IAM->>IDP: Prepare identity / policy
    IDP-->>U: Invite into approved enrollment channel
    U->>IDP: Verify conditions and create own password
    IDP->>IDP: Check policy + blocklist, store verifier securely
    IDP-->>IAM: Verified enrollment state
    IAM->>APP: Provision account + permissions per RBAC/ABAC
    APP-->>IAM: Result / status reconciliation
    IAM-->>U: Scoped completion notice
~~~

### A Safer Flow Than Sending Initial Passwords

1. HR source creates the record and contact channel verified per policy.
2. IAM verifies identity and eligibility before provisioning the account.
3. The IdP issues a **scoped, time-bound invitation**, rather than sending a fixed password to an entire Joiner cohort.
4. The recipient completes required identity/channel verification, then sets a **unique password** per policy or enrolls an alternative authenticator.
5. The IdP enforces policy and stores an **appropriate verifier**, never sending plaintext passwords back to the HRIS, IAM, SCIM connectors, or managers.
6. IAM grants permissions per role/attribute and confirms completion only when required steps pass.

**Sending an email does not prove the right person received the invitation.** Enrollment and proofing channels must ensure password registration cannot be intercepted by someone else.

## 10. Temporary Passwords: When and How to Use Them

Some legacy systems still require a **temporary password** on user creation. This should be a controlled fallback, not the default choice for modern IdP systems.

| Temporary Password Risk | Appropriate Control |
|---|---|
| IT staff may know the password | Prefer flows that avoid exposing plaintext; restrict visibility when unavoidable |
| Password sent to the wrong person | Verify channel and identity before handover |
| Password persists too long | Short expiration, revoke if unused or if relationship is canceled |
| Password is reused | Generate randomly and uniquely per account; never use shared values |
| Used to bypass proofing | Require identity-binding/login verification steps before delivering credential |
| Left unchanged after activation | If temporary workflow is used, force setting a personal credential per policy |
| Credential stays valid after Leaver | Deactivate, revoke sessions/tokens, handle local apps, and reconcile |

A **temporary password**, even if random, can still act as a bearer secret: whoever holds it can use it. Therefore, do not assume **"force change on first login"** is sufficient if an attacker can redeem the temporary password before the invited user does.

When direct password setup at the IdP is impossible, use an organization-approved dedicated handover method, verify the right person, enforce time limits, and record evidence **without raw passwords**.

## 11. How Are Passwords Stored on the Verifier Side?

**Password creation and password storage are distinct but tightly coupled problems.** The verifier should never retain plaintext passwords for direct comparison or for support staff to "look up."

Instead, the system uses a **dedicated password hashing/KDF function with a unique random salt**, with cost parameters chosen and maintained for the environment—such as **Argon2id, scrypt, bcrypt, or PBKDF2** depending on platform and compliance requirements. Never use plain SHA-256 or plain MD5 as a password storage solution.

### High-Level Architecture

~~~mermaid
flowchart LR
    U[User creates password] --> T[HTTPS flow and policy checks]
    T --> H[Password KDF + unique salt + cost parameters]
    H --> DB[Store verifier, salt, algorithm, and parameters]
    DB --> A[Future sign-in check]
    A --> C{Auth result + rate limit}
    C -->|Valid| S[Issue policy-compliant session]
    C -->|Invalid| R[Reject / brute-force controls]
~~~

A **salt** does not need to be secret, but must be sufficiently random and unique to defeat precomputed lookup tables and prevent comparing identical passwords across accounts. A **pepper** is an optional verifier-side secret when required by design, stored separately in a protected boundary like an HSM/secret manager; it **does not replace a salt or a proper KDF**.

### Implementation Notes

- Generate a **unique salt** per credential; never use a single organization-wide static salt.
- Choose computational difficulty based on policy and server capacity, backed by load testing and tuning plans.
- Store metadata on algorithm, parameters, and version for future upgrades.
- With bcrypt, note implementation input limits (commonly **72 bytes**); never silently truncate long passwords. Check libraries/pre-processing mechanisms carefully.
- For Unicode, enforce consistent processing rules between creation and verification per applicable standards/policies; avoid unintended differences that break verification.
- Protect transport and intermediate hops; prevent plaintext output in logs, traces, error messages, or crash dumps.
- Control access to verifier data, backups, and restore processes; **hashing does not turn a credential database into public data**.

In enterprise platforms, an application using **SSO** generally **does not need its own employee password**. Where possible, use an IdP and federation to minimize passwords created and stored in target applications.

## 12. Differences Among Passwords, MFA, and Passkeys

A **password** is a "something you know" factor. It can serve as a component of **Multi-Factor Authentication (MFA)** when combined with another independent factor as required.

**Passkeys/FIDO2/WebAuthn** use public-key cryptography; in proper designs, they can provide stronger phishing-resistant authentication than traditional passwords. Nonetheless, rollout, syncing, recovery, and provisioning still require policy governance.

| Method | Strengths | Limitations / Additional Needs |
|---|---|---|
| Long, unique password | Broad support, simple deployment | Vulnerable to phishing, leakage, or reuse |
| Password + appropriate MFA | Adds proof layer if password is known | Not all MFA methods are phishing-resistant |
| Passkey/WebAuthn | Public-key authentication bound to RP origin | Requires enrollment, device/key management, recovery |
| Workload identity/short-lived secrets | Suited for machine-to-machine, reduces static passwords | Requires trusted infrastructure and issuance/revocation policy |

**Choosing strong passwords remains necessary where passwords are still used**, but passwords should never be treated as the sole security control for administrative privileges or sensitive data.

## 13. Password Changes and Account Recovery

**Password change** is initiated by a properly authenticated user; **password reset** may occur when the user can no longer prove the old secret. The two workflows carry different risk profiles.

### Password Change Flow

- Verify the current session and require **step-up authentication** when risk or policy demands.
- Validate the new password against length, blocklist, and applicable requirements.
- Prevent credential reuse per policy without storing plaintext history.
- Store the new verifier with an appropriate KDF; update metadata and log **without password values**.
- Evaluate revoking or refreshing sessions/tokens per risk policy and system capabilities.
- Send change alerts over a trusted channel where appropriate so the account owner notices unexpected actions.

### Password Reset Flow

Reset can be an **account takeover** vector if a helpdesk sends links or credentials to an impersonator. Require identity/channel verification commensurate with risk, single-use time-bound tokens, rate limiting, and auditing.

**Do not use predictable security questions** such as school name or date of birth as strong security proof. Avoid resetting a password merely because someone knows a user's email or phone number. In particular, if an attacker controls a personal email inbox, merely emailing a reset link may not meet requirements for sensitive accounts.

### When Password Compromise Is Suspected

A new password must be set through a trusted flow; simultaneously assess **active sessions, refresh tokens, devices, MFA registrations, recovery methods, other accounts at risk of password reuse**, and anomalous logs. Changing a password without addressing hijacked sessions or tokens can leave active access paths open.

## 14. Password Creation in Joiner–Mover–Leaver

### 14.1. Joiner: Starting with Individual Credentials

HRIS emits a Joiner event, IAM/IGA establishes the identity, and the IdP creates the account per policy. New hires should **set their own password through secure enrollment** or receive another approved authenticator, rather than using a value known beforehand by an administrator. Any temporary password must be random, unique, short-lived, and delivered via an approved workflow.

Business permissions are granted per **RBAC/ABAC** and approvals, not based on whether the user "changed their password." **Enrollment completed** and **access provisioning confirmed** are independent milestones.

### 14.2. Mover: Changing Roles Does Not Automatically Require Changing All Passwords

A user transferring from Sales to Finance must have **Sales permissions revoked** and valid Finance permissions granted. A role change **does not inherently weaken the current password** and does not by default necessitate forcing a full password change.

However, evaluate strengthening authentication or rotating credentials if:

- The user is receiving privileged access and policy requires stronger factors or step-up.
- The password shows signs of exposure, was previously shared, or a prior holder might know the credential.
- Device changes, security policy updates, or authentication anomalies occur.
- The user previously held secrets, shared accounts, or credentials no longer needed in the new role.

**Old permissions must be revoked independently**, even if the user does not need to change their password.

### 14.3. Leaver: Disable and Reconcile, Do Not Just Change Passwords

Upon receiving an effective Leaver event, IAM must handle **IdP accounts, sessions/tokens, target system permissions, API keys, SSH keys, VPN, local apps, and related credentials** per policy.

Changing only the employee's password may fail to block:

- Already issued SSO or application sessions.
- Valid refresh tokens and access tokens.
- SSH keys or PATs bound directly to services.
- Separate local accounts or unsynchronized cloud accounts.
- Shared secrets known by the departing user.

Prioritize **timely access cutoff and target-by-target verification**. If a record must be retained to preserve data, its state must disallow usage outside approved scope.

### 14.4. Rejoiner: Avoid Reusing Old Credentials

If a former employee returns, the original identity record may be reused to preserve history, but IAM must verify the new relationship, policy-compliant proofing/enrollment, credential status, and new permissions. Never automatically reopen an old account with its old password/tokens/roles.

## 15. Passwords for Service Accounts and Devices

**Service accounts, bots, devices, and workload identities** differ from employee accounts. Where possible, prefer **workload identity federation, managed identities, certificates, or short-lived tokens** over static passwords. When legacy apps still mandate passwords, manage them strictly.

| Issue | Practice |
|---|---|
| Multiple services share one password | Issue unique credentials per service/workload and environment where possible |
| Secrets in source code or CI logs | Use a secret manager/vault and workload-identity-based retrieval |
| Departing employee knew the password | Review owner, permissions, rotate necessary secrets, and check dependencies |
| Expiring password breaks batch jobs | Planned rotation, deploy to dependent apps first, then verify |
| Secret remains valid after workload retires | Revoke credential and target permissions; check for orphaned accounts |
| Device re-provisioned/decommissioned | Revoke certificates, device accounts, secrets, and related network policies |
| Rarely used emergency accounts | Protect in a vault, monitor, test, and review per policy |

For service account passwords, **CSPRNG generation, long lengths per target capability, vault access control, and risk-based rotation** are essential principles. Automated rotation must be tested to avoid disrupting production connectivity.

Do not confuse an account's **owner** with the **only entity allowed to use it**; a bot may legitimately continue running when its owner changes. An owner's Leaver event should trigger **ownership transfer and secret remediation** rather than blindly deleting every service account.

## 16. UX Design for Password Creation Screens

A good password-setting screen protects the system **and** helps users choose valid credentials:

- Clearly display length requirements, technical limits, and recommendations to use a password manager/passphrase.
- When blocklist checks fail, show safe feedback without echoing the entered value.
- Allow **paste/autofill** to support long random passwords.
- Provide a client-side show/hide password toggle where needed, designed to avoid accidental exposure.
- Emphasize **uniqueness and guessing resistance**, not just a "strength" meter based on counting uppercase letters/digits.
- Never send raw password values to analytics, error monitoring, or unprotected networks.
- Use recognizable change/reset flows with alerts on unexpected credential changes.
- Protect against brute-force and enumeration without locking users in ways that create uncontrolled DoS vectors.
- Ensure accessibility support, mobile keyboards, spaces, and input methods within policy.

**Warning on password strength meters:** a "strong" bar cannot fully assess secret leakage or real-world guessability. Never substitute it for a blocklist and verifier-side policy.

## 17. Common Mistakes and How to Fix Them

| Mistake | Why Unsafe | Fix |
|---|---|---|
| Using company name plus year | Easily appears in contextual guessing lists | Random generation or random passphrase |
| One password across many systems | A leak in one place enables credential stuffing elsewhere | Unique secret per account |
| Enforcing only uppercase/digits/symbols | Users create predictable patterns | Prioritize length, blocklists, attempt throttling |
| Mandatory unconditional monthly rotation | Encourages sequential variants and unsafe external notes | Change on risk triggers or appropriate policy |
| Generating passwords with Math.random() | Unsuitable for cryptographic secrets | Use a CSPRNG such as SecureRandom |
| Sending temporary passwords via shared email | Others can read or forward them | Direct enrollment flow, verified handover channel if unavoidable |
| Printing passwords into logs | Secrets copied into observability systems | Redact, never log secrets |
| Storing plain SHA-256/MD5 | Too fast against offline guessing | Use a salted password KDF with suitable parameters |
| Silently truncating long passwords | Two different secrets become equivalent | Enforce clear limits, never truncate silently |
| Blocking copy/paste | Hampers password managers and encourages easy-to-type weak passwords | Allow paste/autofill |
| Letting helpdesk reset passwords via email alone | Recovery easily impersonated | Risk-appropriate verification, authoritative channels |
| Changing only passwords on Leaver | Sessions, tokens, and other permissions may stay active | Deprovision + revoke + readback across entire scope |
| Shared secrets for bots | One exposure impacts multiple workloads | Individual secrets, vault, least privilege, and rotation |

## 18. Real-World Scenario: From Joiner to Leaver

Suppose **Lan** joins an organization on **December 1, 2026** as a data analyst.

**Step 1 — Joiner:** HRIS sends a policy-verified profile with a durable person ID. IAM orchestrates IdP account initialization in a state aligned with the start date, without emailing a shared password.

**Step 2 — Enrollment:** Lan receives an invitation via a verified channel, opens the official IdP portal, completes proofing as needed, and generates a unique random password via a password manager. The IdP checks policy and blocklists and stores a protected verifier; Lan enrolls MFA as required.

**Step 3 — Provisioning:** IAM computes baseline RBAC/ABAC and syncs the account and groups to apps via SCIM or relevant connectors. Setting a password successfully **does not automatically grant permission to view reports**; that permission exists only once the target system confirms it.

**Step 4 — Mover:** Three months later, Lan moves to a team handling sensitive data. IAM revokes old groups and grants new ones after approval. Policy may require a stronger authenticator or step-up; a password change is not forced solely for transferring departments without cause.

**Step 5 — Incident:** The system detects Lan's password appeared in leaked data or shows signs of compromise. IAM requires changing the credential via a secure flow and assesses active sessions, refresh tokens, devices, MFA registrations, anomalous logs, and accounts at risk of reuse.

**Step 6 — Leaver:** Lan leaves the company. The IdP account is disabled at `effectiveAt`, sessions and tokens are handled per system capability, and other accounts/permissions are deprovisioned and read back. If Lan knew the password of a sync bot, operations transfers ownership and rotates the secret as needed.

**Step 7 — Rehire:** A year later Lan returns. Although the identity ID may be retained to link history, the organization must verify the new relationship and handle enrollment/credentials per policy, without automatically reusing previously revoked passwords, sessions, or permissions.

This scenario shows that password creation is only the **starting point of the credential lifecycle**, not a control covering the entire access lifecycle.

## 19. Checklist for Designing a Password Creation Workflow

1. **Which accounts need passwords?** Can SSO, passkeys, managed identities, or federation replace separate passwords?
2. **Who creates the password?** Does the user set it via the IdP or must the system generate a temporary password? Is there a right-person verification process?
3. **Sufficiently unpredictable?** Is the password CSPRNG-generated or a random passphrase, of proper length, and free of personal information?
4. **Unique?** Are there guidance and tools preventing reuse across services?
5. **Sound policy?** Are there length requirements, blocklists, and clear messages; avoiding unjustified composition/rotation mandates?
6. **Input protection?** HTTPS, anti-enumeration/brute-force controls, no secrets sent to analytics/logs?
7. **Storage protection?** Does the verifier use a password KDF with unique salt and reasonable parameters, never plaintext or fast hashes?
8. **Password managers?** Are paste/autofill allowed and long credential creation supported?
9. **Initial passwords?** Do they have narrow scope, expiration, revocation, and verified handover channels, without sending shared plaintext?
10. **Reset and change?** Are identity/session checks properly graded, sessions handled, and alerts sent on suspected compromise?
11. **JML?** Does Joiner create proper credentials, Mover review roles, and Leaver lock accounts/sessions/tokens and permissions rather than just changing passwords?
12. **Non-human?** Are service/device secrets in a vault or machine identity mechanism with proper owners and rotation?
13. **Reconciliation?** After creation/change/revocation, is actual state checked at the IdP and target apps?
14. **Auditing?** Are events, outcomes, and actors logged **without raw passwords**?
15. **User experience?** Can users follow the workflow correctly without sharing secrets, using weak passwords, or relying on unverified channels?

### Key Takeaway

**Good password creation means producing a long, unpredictable, unique secret and protecting it from the moment it is chosen until it is replaced or revoked.** For users, password managers and randomly selected passphrases generally serve better than self-invented patterns; for systems, CSPRNGs, trusted enrollment workflows, proper verifier hashing, and avoiding plaintext leaks are essential. In the **IAM Identity Lifecycle**, passwords must be governed alongside **IdP/SSO, MFA, RBAC/ABAC, provisioning, and Joiner–Mover–Leaver**, especially **revoking and verifying all residual access paths when a relationship ends**.
