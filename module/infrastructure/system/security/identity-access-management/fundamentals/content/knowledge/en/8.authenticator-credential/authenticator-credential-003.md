# Knowledge Factor

## 1. What Is a Knowledge Factor?

A **knowledge factor** is an authentication factor category based on a secret that the user knows. Passwords and passphrases are familiar examples. When logging in, the user proves they have the secret bound to the account, rather than merely declaring a name or email address.

The word "knowledge" here does not mean educational background or expertise in a topic. Answering a quiz question correctly does not become an authentication factor unless the system has established an appropriate secret to verify account control. Public data such as a date of birth also does not become a secret simply because it is placed in a Q&A box.

For example, in the Harbor HR portal:

- `linh.nguyen` helps the system locate the account the user is claiming.
- A password helps verify control over a secret bound to that account.
- The `payroll-admin` role partially determines access permissions after authentication.
- Employee ID and date of birth are profile information; they do not by themselves prove the person entering them is the account owner.

A knowledge factor does not prove the legal identity of the person sitting in front of the machine. If two people know the same password, the password verifier may not be able to tell them apart. This is a limitation that must be understood when designing IAM and action auditing.

## 2. Distinguishing Factor, Authenticator, and Credential

These three concepts are related but not synonymous:

| Concept | Question It Answers | Example in Password Login |
|---|---|---|
| Factor | What category does the evidence belong to? | Something the user knows |
| Authenticator | Which mechanism or secret is used to authenticate? | The established password |
| Credential and binding data | Which identity is the secret or authenticator bound to? | Relationship between the account and password verification data |
| Verifier | Which component checks the evidence? | Authentication service verifying the password |
| Authorization policy | What is permitted after authentication? | Permission to read payroll |

Usage of the word "credential" can be broader in a specific product, such as a username/password pair. When discussing design, specify whether you mean the login name, the secret, the verification data stored on the server, or the binding to the account.

One account can be bound to multiple authenticators. The number of authenticators does not directly determine the number of factor categories. Two different passwords still belong to the same knowledge category.

## 3. Common Manifestations

### 3.1. Password

A password is a string secret used in an authentication process. It can be chosen by the user or randomly generated and managed with an appropriate tool.

A password stored in a password manager is still a password in the authentication protocol. The system must not automatically count an extra possession factor just because the user opened a password manager app to fill out a form.

If the service only receives and verifies a password, the evidence the service receives still belongs to the mechanism based on that secret. Requiring a fingerprint on the user's device to open the password manager does not automatically let the remote service know that an MFA step was performed under the service's contract.

### 3.2. Passphrase

A passphrase is a typically longer secret that may consist of multiple words and spaces. It is not a new factor category: it is still a knowledge factor.

A famous quote or a sentence taken from a personal profile can be easy to guess even if long. Conversely, a sequence of words chosen independently from a random source can create a larger search space. What matters is not just seeing many characters, but how the secret is generated and how predictable it is to an attacker.

Never use an example phrase from documentation as a real password. Public examples are already in datasets attackers can try.

### 3.3. PIN

A PIN is usually a short secret, often represented using digits. To evaluate it, ask **where the PIN is verified and what capability it unlocks**.

| Case | What Needs Analysis |
|---|---|
| PIN sent to the server as the primary login secret | Remote guessing risk, attempt limits, and how verification data is stored |
| PIN unlocking an authenticator on a device | Key protection mechanism and attempt limits at the activation point |
| Password followed by a static PIN, both sent to the server | May still be two secrets belonging to the same knowledge factor |
| Short code just sent by the system over another channel | Cannot be classified solely from the user typing digits |

NIST calls a secret used locally to activate a multi-factor authenticator an **activation secret**; it is retained within the authenticator and associated endpoint rather than acting as a password sent to a remote verifier. [NIST SP 800-63B-4, Section 3.2.10](https://pages.nist.gov/800-63-4/sp800-63b.html#activation).

In a flow using a cryptographic key with a local PIN, the server verifies the cryptographic proof and protocol-provided attributes. A design must not simply count "has a PIN field" and conclude MFA is present. It must verify whether the authenticator actually requires and enforces an appropriate activation factor.

### 3.4. Security Questions

Questions like "What was your elementary school?" were once used to check information users remember. The problem is that answers can be known by relatives, appear on social media, or be inferred from leaked data.

True information about a person is not synonymous with a secret only that person controls. Changing capitalization of the school name does not create a reliable recovery mechanism either.

OWASP recommends against using security questions as the sole mechanism for password resets because answers are often easy to guess or collect. [OWASP Forgot Password Cheat Sheet — Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#security-questions).

## 4. Things That Must Not Automatically Count as a Knowledge Factor

Classify by how control is proven, not by UI gestures:

| Situation | Appropriate Understanding |
|---|---|
| Entering a username or email | Declaring an identifier, not yet proving a secret |
| Entering an established password | Using a knowledge factor |
| Entering the password a second time to confirm | Confirming an action; does not add a factor category |
| Typing a TOTP code from an authenticator | Evidence related to control of the code-generating authenticator; does not turn into a knowledge factor merely because it is typed |
| Typing a code received over an external channel | Must evaluate control of the channel and the specific mechanism |
| Solving a CAPTCHA | Automation control, does not prove account ownership |
| Entering an answer taken from a public profile | Identifying information, not inherently a secret |
| Memorizing a recovery code | Must be evaluated under the recovery design; memorizing the code does not create an extra factor |

A one-time code may pass through memory for a few seconds. That does not make it the same mechanism as a long-lived password. The system cares about how the code is issued, generated, verified, and consumed.

## 5. Why Do Two Secrets Not Make MFA?

MFA requires factors from different categories according to the authentication mechanism being used. Adding another screen or asking for another secret does not automatically satisfy that.

Consider three options for Harbor:

| Option | Analysis |
|---|---|
| Password followed by a security question | Both steps rely on information the user knows; the question may even be weaker than the password |
| Password followed by a static PIN sent to the server | Adds another secret without evidence of a different factor category |
| Password plus evidence from a possessed authenticator | Can combine knowledge and possession if each mechanism is properly verified |

Independence is also a practical issue. If an attacker obtains the password and uses that same password to view the second factor inside the same unprotected system, the account-takeover resistance of the entire design is reduced.

Two factors do not automatically guarantee phishing resistance. A fake page can collect a password and relay a one-time code in real time. When phishing resistance is required, choose a mechanism with the corresponding properties instead of just counting steps.

With a multi-factor authenticator using a cryptographic key and an activation secret, a single authenticator can combine factors within the same mechanism. Conversely, multiple input screens may still rely on only one factor category. The unit to evaluate is the evidence and how it is enforced, not the number of devices or forms.

## 6. Length, Predictability, and Search Space

### 6.1. Random Secrets Differ from Human-Chosen Secrets

If a secret is chosen uniformly from a set of `N` possibilities, the ideal amount of information is:

```text
H = log2(N)
```

If each position is chosen independently and uniformly from an alphabet of `A` symbols with string length `L`:

```text
N = A^L
H = L × log2(A)
```

Mathematical examples:

| Generation Method | Possibility Space | Ideal Information Content |
|---|---|---|
| 4 uniformly chosen digits | 10^4 | About 13.3 bits |
| 6 uniformly chosen digits | 10^6 | About 19.9 bits |
| 6 words chosen independently from a 2,048-word list | 2048^6 | 66 bits |

These numbers are not an automatic security score for every PIN or passphrase of the same length. They hold only under the stated selection assumptions.

If a user picks a birth year, phone number, or familiar phrase, the possibilities are no longer uniform. Attackers typically try high-probability patterns first rather than iterating through every string in full dictionary order.

### 6.2. Online and Offline Guessing Are Two Different Problems

**Online guessing** goes through the authentication service. The server can apply attempt limits, delays, abuse detection, and additional verification requirements.

**Offline guessing** occurs when an attacker possesses stolen verification data and can test many candidates on their own. In that scenario, the login form's failure counter does not limit the number of attempts on the attacker's machine. How the password is hashed and the computational cost become critical.

Therefore, you cannot argue "a short password is still safe because only a few attempts per minute are allowed" while ignoring database breach risks. Nor can you merely raise hashing cost and omit all abuse controls on online endpoints.

## 7. Threat Model of the Knowledge Factor

| Threat | What the Attacker Has | Why Knowledge Factors Are Affected |
|---|---|---|
| Phishing | Fake page or flow | Users may voluntarily supply the secret to the wrong party |
| Credential stuffing | Account and password pairs leaked elsewhere | Reused passwords may work on the new service |
| Password spraying | A set of common passwords | Attacker tries a few candidates across many accounts |
| Targeted guessing | Data about a person or organization | Secrets based on personal info are easy to deduce |
| Malware or keylogger | Ability to observe the endpoint | Secrets can be captured before traversing an encrypted channel |
| Verification data breach | Hash, salt, and related metadata | Attacker can perform offline guessing |
| Log or ticket exposure | Data recorded by systems or support staff | Secrets can be copied into systems outside the auth flow |

TLS protects data in transit, but it does not turn a fake website into a real one. Password hashing protects stored data, but it does not stop a keylogger from reading input as the user types. Each control addresses part of the threat model.

A password manager helps create and use distinct passwords for each service, reducing the need to memorize them all. It does not eliminate all risks at the endpoint, the password vault, or recovery processes.

## 8. How Should a System Verify Passwords?

### 8.1. No Need to Store Recoverable Plaintext Passwords

To verify future logins, a typical service stores verification data produced by an appropriate password hashing function, along with a salt and required parameters. It does not need the ability to recover the original password.

OWASP recommends slow, adaptive password hashing functions such as Argon2id; a plain fast hash like SHA-256 is unsuitable for password storage. Per-record salts and cost configuration are important components. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

A conceptual data model might include:

```text
PasswordRecord
  account_id
  encoded_password_hash
  credential_version
  changed_at
```

`encoded_password_hash` can include format, salt, and parameters according to the library used. Do not assemble strings or design cryptographic algorithms yourself when a vetted library already provides a standard format.

A salt is not a second password and generally does not need to be kept secret like a password. Different salts prevent the same password from producing the same hash across records under that mechanism. It does not stop an attacker from guessing candidates one by one and checking them.

If a pepper is used, it is an additional system-managed secret, not a user factor. You must define where it is held, who can access it, and how it can be rotated; do not assume it replaces a password hashing function.

### 8.2. Verification Flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Authentication Service
    participant D as Credential Store
    U->>A: Identifier and password over protected channel
    A->>A: Input validation and abuse limits
    A->>D: Read verification data for account
    D-->>A: Credential record
    A->>A: Verify using password library
    A->>A: Check account status and login policy
    A-->>U: Failure, next MFA step, or session per policy
```

In the diagram, a "correct password" result does not necessarily lead to a full-privilege session. If policy requires MFA, the system only records that the knowledge factor step succeeded and waits for the remaining evidence.

For nonexistent accounts, the service should design responses and processing paths to limit account enumeration. Do not promise that every request takes strictly identical wall-clock time; evaluate observable differences and abuse-prevention costs.

Do not let the request choose the hashing algorithm or verification cost. Those values come from managed records and trusted configuration.

## 9. Password Policies Should Support Users

NIST SP 800-63B-4 requires at least 15 characters when a password is a single-factor mechanism, and permits at least 8 when the password is only part of MFA. The document recommends permitting a maximum length of at least 64 characters and not imposing character composition rules. These requirements have specific scopes, not a way to self-certify that every system achieves a given AAL. [NIST SP 800-63B-4, Section 3.1.1](https://pages.nist.gov/800-63-4/sp800-63b.html#password).

At the application design level, address these points clearly:

- Allow long secrets without silently truncating them.
- Support password managers, pasting, and autofill.
- Block common or known-breached choices using an appropriate mechanism.
- Define consistent Unicode handling across setup, change, and verification.
- Do not strip spaces or change letter casing outside the published contract.
- Require changing the secret when there is evidence of compromise or an event matching policy.

Do not treat an exclamation mark at the end as proof that a password is hard to guess. If users are always forced to satisfy a fixed pattern, attackers can try that pattern early.

Supporting password managers is part of login form design, not an exception meant only for power users. OWASP provides guidance so forms work smoothly with password management tools. [OWASP Authentication Cheat Sheet — Password Managers](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#password-managers).

Maximum length also needs a finite bound and consistent measurement to protect processing resources. Do not use a limit so small that it cuts off valid secrets, nor an enormous limit without evaluating resource cost.

## 10. Lifecycle of a Knowledge Factor

A complete design covers creation, use, modification, and loss of the secret:

| Stage | Design Question |
|---|---|
| Initial setup | Who is permitted to bind a password to the right account? |
| Login | What evidence is verified, and is MFA required next? |
| Change while logged in | Is the current session sufficient to change it, or is reauthentication required? |
| Forgot password | What recovery evidence is accepted? |
| Suspected exposure | What happens to the password, active sessions, and tokens? |
| Account disablement | Which check path prevents the old secret from creating new sessions? |

### 10.1. Password Change and Password Reset

Changing a password while still controlling the account differs from recovery when the user has lost the secret. Do not use "knowing the username" as the condition for setting a new secret.

Recovery usually grants limited permission to set a new password after verifying appropriate evidence. The recovery path must not become a bypass around all other account controls.

A service that stores passwords properly does not send back the "current password" to the user. It allows setting a new secret. Support staff do not need to ask users to read out passwords or local PINs to resolve a ticket.

### 10.2. Impact on Sessions and Tokens

Replacing a password hash in the database does not automatically clear every issued cookie or JWT. If policy requires terminating sessions after an incident, an enforcement mechanism must exist across the relevant session and token types.

Similarly, a disabled account must not be issued a new session simply because the password still matches. Secret verification results must be combined with account lifecycle status.

## 11. Synthesis Scenario: Adding a PIN to Harbor

The product team proposes: "After the password, ask for a six-digit PIN and call it MFA."

Before implementing, the IAM team asks:

1. How is the PIN set up and recovered?
2. Is the PIN verified on the server or used locally to activate an authenticator?
3. If the server receives both the password and the PIN, is there any evidence belonging to a different factor category?
4. Can an attacker capture both using the same fake page?
5. Can the recovery flow replace both using weaker information?

If the PIN is a static secret stored and verified on the server, the new design still relies on the knowledge factor. The team should describe the actual benefit of a second secret rather than labeling it MFA.

If the PIN is used locally to activate a cryptographic key, the team must evaluate the authenticator, attempt limits, and the evidence the protocol transmits to the server. That is a different architecture from adding a `pin_hash` column to the users table.

For payroll users, Harbor can require a password plus a registered authenticator of another factor category. For stronger phishing resistance, the team selects a mechanism with the corresponding properties. Selection is based on risk and verifiable evidence, not on the number of input boxes.

## 12. Check Your Understanding

### Question 1: Do two different passwords create two factors?

No. There are two secrets, but they still belong to the same knowledge category. To claim MFA, you must look at the factor categories and how they are enforced.

### Question 2: Is a six-digit PIN always weaker than any long password?

You cannot conclude solely from length. You must examine choice distribution, where verification occurs, attempt limits, and offline guessing feasibility. A local PIN has different protection mechanisms from a PIN used as a remote password.

### Question 3: Does opening a password manager with a fingerprint automatically give the website MFA?

No. If the website only receives the password, it has no protocol evidence that unlocking the vault occurred under the website's policy. Do not add user-side actions together and count them as service-side factors.

### Question 4: Is a leaked password hash harmless because it cannot be decrypted?

No. An attacker can test candidate passwords and check the output. Proper password hashing makes that more expensive; it does not turn a weak secret into something unguessable.

### Question 5: Are username, password, and CAPTCHA three factors?

No. Username is an identifier; CAPTCHA is an automation control. In this combination, the secret verification mechanism is still a knowledge factor.

### Question 6: Does entering the right password always allow reading payroll?

No. You must also check account status, MFA policy, session, and permissions on the resource. Authentication provides evidence for access decisions; it does not replace authorization.

The knowledge factor verifies control over a secret bound to an account. Its value depends on how the secret is created, how it is verified, abuse resistance, and recovery paths. When adding another factor, evaluate genuinely independent evidence rather than merely adding another question the user must remember.
