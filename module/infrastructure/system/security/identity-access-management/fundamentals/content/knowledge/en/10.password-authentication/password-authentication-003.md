# Password complexity — Designing Hard-to-Guess Password Policies

## 1. Goal of Password Policy in IAM

Password complexity is commonly understood as requiring passwords to contain multiple character types: uppercase letters, lowercase letters, digits, and symbols. However, passing a set of syntactic rules does not prove that a password is hard to guess.

In an Identity and Access Management platform, password policy protects one piece of authentication evidence: a secret the user knows. An attacker who obtains this secret can sign in under the victim's identity if no other protective layer remains. The permissions held by the account determine the ensuing consequences.

After this lesson, learners should be able to distinguish syntactic complexity, resistance to guessing, and uniqueness of a password; select policies enforceable in an IAM system; and recognize risks that passwords do not solve.

The scope here is human user passwords. Application secrets, API keys, and workload identities require separate provisioning, storage, and rotation mechanisms. Processes designed for humans to memorize passwords should not be used to design credentials for workloads.

## 2. Three Properties Frequently Conflated

| Property | Question to Answer | Illustrative Example |
| --- | --- | --- |
| Syntactic complexity | Does the string satisfy character rules? | `CongTy2026!` has multiple character classes |
| Resistance to guessing | How many high-probability candidates must an attacker try before finding it? | Company name plus year and exclamation mark is an easy pattern to put in a guess list |
| Uniqueness | Is the password used on other accounts or services? | A randomly generated password still poses risk if shared across email and the HR portal |

Strings disclosed in this lesson are for learning only, not for use as real passwords.

Suppose the UI requires eight characters along with all four character classes. A user may choose the company name, capitalize the first letter, add the year and `!`. The validator returns "valid," yet an attacker who knows the company and current year can prioritize that exact pattern.

A syntactic rule checks properties of the string. It does not know whether the string recently appeared in a breach, is used on another service, or was chosen based on personal information. Therefore, a "meets complexity" label should not be used as the final conclusion about an account's security level.

## 3. Identifying Where the Adversary Attacks

A policy is only meaningful when tied to how passwords are exploited.

| Scenario | What the Attacker Has | Protective Layers to Coordinate |
| --- | --- | --- |
| Guessing via sign-in screen | One or more account names | Rate controls, anomaly detection, MFA |
| Password spraying | A list of many accounts and a few common passwords | Multi-account detection, blocking common choices |
| Credential stuffing | Account and password pairs taken from another service | Unique passwords per service, MFA, risky sign-in detection |
| Offline guessing after database exposure | Password hashes and related data | Suitable password hashing function, salt, and hard-to-guess secrets |
| Tricking users into entering on a fake page | Ability to persuade users to disclose the secret | Phishing-resistant authentication methods and sign-in flow protection |

The table above is a scenario analysis for an IAM system, not a model predicting attempt counts. For example, API sign-in rate limiting does not intervene on the attacker's machine once they already possess a copy of the hashes. Conversely, increasing hash function cost does not address users typing their password into a fake site.

An important design principle is avoiding placing too much responsibility on complexity. Every protective layer must have a specific threat that it reduces.

## 4. Length and Randomness Must Be Considered Together

For a generator choosing independently and uniformly from a set of `A` characters at each position, a password of length `L` has a selection space:

```text
N = A^L
H = log2(N) = L × log2(A)
```

`H` is entropy measured in bits under the stated generation model. For instance, if a generator chooses 20 characters independently from 64 characters, we get `H = 20 × 6 = 120 bits`. This is a consequence of the assumptions about the generator, not a scoring formula for every 20-character string.

For a passphrase of six words chosen independently and uniformly from a 2,048-word list, the model gives `H = 6 × 11 = 66 bits`. If a human chooses six words forming a familiar sentence, the uniformity assumption is broken; one must not keep quoting 66 bits to advertise security.

Theoretical space also does not directly tell "how many years it takes to crack." Estimating time also requires the trial-order distribution, trial speed in a specific environment, and how passwords are stored. Exact time figures should not be displayed on the UI when these assumptions are undetermined.

For users, two practices to consider are using a password manager to generate unique secrets for each account, or using a passphrase with an explicit random word-selection process when memorization is required. Extending a predictable pattern by repeating it is not equivalent to generating additional independent choices.

## 5. Reference Baselines and Concrete Implementation Policy

NIST SP 800-63B-4, section 3.1.1.2, gives these baselines: minimum 15 characters if the password is the sole factor; may be reduced when used only in MFA while still at least 8; should support maximum length of at least 64; do not require mixing character classes; do not force periodic rotation without evidence of compromise. These are requirements and recommendations within the scope of NIST guidance, not automatically an obligation for every product. [Source: NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

To implement a hypothetical HR portal, the design team chooses the following policy. The uniform values 128 and 15 below are decisions for the example, not a mandatory configuration set for every system.

| HR Portal Decision | Explanation for Implementers |
| --- | --- |
| Minimum 15 code points for all accounts | Use one unified threshold, including accounts with MFA enabled |
| Maximum 128 code points after normalization | Set a published limit consistent across UI, API, and storage components |
| Allow spaces and Vietnamese | Support passphrases and the keyboards users actually use |
| Do not require all four character classes | Do not use composition regexes as proof of strength |
| Have a blocklist when creating or changing passwords | Reject common, breached, or contextually predictable candidates |
| Allow pasting and autofill | Avoid obstructing password generation and management tools |

OWASP also instructs using a blocklist, supporting password managers, and not silently truncating input strings. [Source: OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#implement-proper-password-strength-controls).

If a product uses a lower threshold for accounts with MFA, all sign-in and recovery paths for the account must be identified. Do not take an `mfaEnabled` value from the browser request to decide policy. A fallback flow that only checks passwords invalidates the assumption that the password is always used alongside a second factor.

## 6. Blocklists and User Feedback

In the HR portal example, the blocklist includes common passwords, known breached passwords, and contextual candidates such as the service name combined with a year. Checking occurs on the backend during creation, reset, or password change.

Matching requires a clear contract. For instance, checking whether the entire normalized password is in the blocked set differs from rejecting every string containing any word. If all strings containing the company name at any position are blocked, the system may reject even a long passphrase without proper analysis.

Do not send the full password to an external scoring service. A local dataset or a private lookup protocol evaluated for this purpose can be used. If the screening service is unavailable, a clear operational decision is needed: use an updated local dataset, or temporarily defer the password change operation. Never silently treat a check error as a "not compromised" result.

Feedback on the password-setting screen should indicate actionable steps:

```text
This password is on the list of unacceptable values.
Please choose another password that is long and unique to this account.
You can use a password manager to generate a new password.
```

This message serves the password-selection flow and does not replace anti-enumeration sign-in message design. Do not include the rejected password in responses, logs, audit events, or error-tracking tools.

## 7. Unicode and Cross-Flow Consistency

For Vietnamese, an accented character can have multiple equivalent Unicode representations. Java provides `Normalizer` to convert strings to a chosen normalization form; NFC is the canonical composition form. [Source: Java SE 21 — Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html).

For example, the following two encodings can look identical in the UI:

```text
U+00E9           → é
U+0065 U+0301    → e + combining acute accent
```

In the HR portal's policy, both are normalized to NFC before checking length, checking the blocklist, and hashing. The same representation rules must be applied when re-verifying the password. If registration hashes NFC while sign-in hashes the raw input string, users may fail to sign in despite seeing the same password.

NIST recommends NFC when accepting Unicode and specifies counting length in code points. [Source: NIST, Password Verifiers section](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

In Java, one must distinguish `String.length()`, which counts UTF-16 units, from `codePointCount(...)`, which counts code points. A code point outside the BMP can occupy two UTF-16 units. A code point also does not necessarily correspond to one character the user sees, since a character cluster may consist of multiple code points.

Do not automatically call `trim()`, convert to lowercase, or strip Vietnamese diacritics on passwords. Those operations alter the secret according to a rule different from NFC. Web UI, mobile apps, and APIs must agree on processing; input data must also be valid Unicode.

For existing accounts, changing how normalization works is a credential format change. A versioning mechanism or tested migration process is needed, rather than immediately applying the new rule and invalidating all old passwords.

## 8. Java Example: Checking When Setting a New Password

The snippet below illustrates policy checking for the hypothetical HR portal. It accepts a server-configured blocklist-checking predicate. It does not implement hashing, database queries, HTTP, or a complete authentication mechanism.

```java
import java.text.Normalizer;
import java.util.Objects;
import java.util.function.Predicate;

public final class EnrollmentPasswordPolicy {
    private static final int MIN_CODE_POINTS = 15;
    private static final int MAX_CODE_POINTS = 128;

    // Example input resource limit, prior to normalization.
    private static final int MAX_RAW_UTF16_UNITS = 4096;

    private final Predicate<String> isBlocked;

    public EnrollmentPasswordPolicy(Predicate<String> isBlocked) {
        this.isBlocked = Objects.requireNonNull(isBlocked);
    }

    public String validateAndNormalize(String rawPassword) {
        if (rawPassword == null) {
            throw new IllegalArgumentException("PASSWORD_REQUIRED");
        }
        if (rawPassword.length() > MAX_RAW_UTF16_UNITS) {
            throw new IllegalArgumentException("PASSWORD_INPUT_TOO_LARGE");
        }

        String normalized = Normalizer.normalize(
                rawPassword, Normalizer.Form.NFC);
        int length = normalized.codePointCount(0, normalized.length());

        if (length < MIN_CODE_POINTS || length > MAX_CODE_POINTS) {
            throw new IllegalArgumentException("PASSWORD_LENGTH_INVALID");
        }
        if (isBlocked.test(normalized)) {
            throw new IllegalArgumentException("PASSWORD_BLOCKED");
        }
        return normalized;
    }
}
```

The returned result is the normalized secret to be passed immediately to the password-hashing component. Do not place it in an object with an automatic `toString()`, do not log it, and do not return it to the client. The example uses `String` to make Unicode handling clear; immutable `String` does not offer in-place memory wiping, so retention time and copy count must be limited.

The raw input limit of 4,096 UTF-16 units and the business limit of 128 code points serve different purposes: one limit protects processing cost, while the other defines accepted passwords. Request limits must be added at the HTTP layer; do not let the backend receive a multi-megabyte string before calling this function.

The contract of `isBlocked` must properly handle NFC strings and distinguish lookup errors from unblocked results. If it throws an operational error, the application layer must treat it as an error of the password-setting operation, not turn it into "valid password." Account-contextual checks also belong to this server component, rather than having the client self-report results.

Do not invoke the full new-password validation function on every sign-in. A legacy account may have a credential created under an earlier policy; verifying a credential and requiring a policy upgrade are two distinct decisions. At sign-in, use the representation matching the credential version, verify the hash, and check the required authentication factors. If a password change is needed due to an incident, direct the user into an appropriate recovery or password-change flow.

## 9. From Policy to Credential-Creation Flow

A password-setting flow can be organized as follows:

```text
Verify permission to create or change credential
    ↓
Limit request size and decode valid Unicode
    ↓
Normalize according to policy version
    ↓
Check length and blocklist
    ↓
Hash with configured password storage component
    ↓
Save credential and representation version
    ↓
Record audit event without secrets
```

When changing a password, the server must also verify that the actor has permission to change the target account's credential. A request with a very strong new password is still unauthorized if an attacker changes the password for someone else's account.

For storage, use a password-dedicated hash function with a per-record salt; OWASP prefers Argon2id where appropriate. Salt does not turn a predictable password into a strong password. With bcrypt, pay attention to the 72-byte input limit in many implementations to avoid truncating the end of long passwords. [Source: OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

The audit event may record the internal account ID, timestamp, operation type, result, and policy version. There is no need to log the password to prove a credential-change operation succeeded.

## 10. Scenarios for Testing the Design

The scenarios below help implementers evaluate policy consistency, not serve as an absolute strength estimator.

| Scenario | Expected Result for the HR Portal in This Lesson |
| --- | --- |
| 14-code-point string after normalization | Rejected due to length |
| 15-code-point string, not on blocklist | Passes the illustrative check; does not yet mean the user is authenticated |
| Long enough string but on compromised list | Rejected when setting a new password |
| Passphrase with spaces | Not rejected solely because it contains spaces |
| Two Unicode representations equivalent under NFC | Produce the same input representation for the new hashing step |
| 129-code-point string after normalization | Rejected, not truncated to 128 |
| Browser bypasses UI checks and sends directly to API | Backend still enforces the entire policy |
| Blocklist lookup encounters an error | Does not report success based on an unchecked result |
| User pastes from a password manager | UI allows the action |

Test additional real paths: registration, password change, forgot password, admin provisioning, and mobile apps. If one path permits creating a password that another path rejects during verification, the policy is not yet implemented uniformly.

## 11. Connection to the Identity and Access Lifecycle

At account provisioning, users must have a way to set a secret that the provisioning party does not need to know. At credential change, execution permissions must be controlled, sessions handled per policy, and appropriate notifications sent. When there is evidence of password compromise, continued use of the affected credential must be blocked and active sessions evaluated; merely raising complexity requirements for future registrations does not address the current incident.

In an SSO model, one must identify where passwords are actually verified. If the IdP performs authentication and the application only receives the result via OIDC, password policy resides primarily at the IdP. A local administrative account or fallback sign-in flow still needs separate review because it may fall outside SSO policy.

A strong password does not decide which profiles a user can read or which administrative actions they can perform. After authentication, the system still needs RBAC or ABAC, the principle of least privilege, and permission lifecycle management. For privileged accounts, password unpredictability is only one part of a design that also includes MFA, privilege management, and auditing.

When evaluating a password complexity policy, learners should be able to justify each decision with threats and actual flows: who chooses the secret, where it is checked, which representation is used, how it is stored, and which access paths the account has. That is the basis for turning a list of UI rules into an operational credential-protection mechanism in an IAM platform.
