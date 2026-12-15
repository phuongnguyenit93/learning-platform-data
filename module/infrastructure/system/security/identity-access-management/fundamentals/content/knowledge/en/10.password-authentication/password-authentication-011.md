# Password reuse

**Password reuse** is using the same password across multiple accounts, multiple services, or multiple periods of the same account. Risk arises when a secret exposed in one place still unlocks access elsewhere, or when a replaced password becomes the active password again.

In IAM, one must distinguish the scope a system can control: an application can check several prior passwords of that same account if a history policy exists, yet generally does not know what passwords users use on independent services. Protecting against reuse therefore requires combining credential design, user experience, and defenses in the sign-in flow.

After this lesson, learners will be able to distinguish forms of reuse, explain the relationship with credential stuffing, describe proper password-history checking, and recognize limitations that salt, blocklists, or MFA do not solve on their own.

## 1. Forms of Reuse to Distinguish

| Form | Illustrative Example | Actionable Scope |
|---|---|---|
| Across independent services | Same password for personal email and a forum | Unique passwords per service, password managers, sign-in defenses |
| Across accounts within an organization | Regular account and admin account use the same secret | Identity policies, separating privileged accounts, MFA, and credential governance |
| Over time within the same account | Changing from A to B and then back to A | Bounded history policy if the system needs to enforce it |
| Sharing one password among multiple people | A whole team uses one account and knows its password | Provision individual identities, authorization, and per-person auditing |
| Using predictable variants | Changing a digit or appending the service name to the same pattern | Guide choosing independent passwords; do not treat minor variants as a security guarantee |

Predictable variants are not necessarily **character-for-character** reuse, yet still carry guessing risk. For instance, old and new passwords differing by one digit may pass an equality check while still sitting in high-likelihood candidate sets.

Account sharing also causes traceability problems: logs see only a shared identity, not which individual performed an action. Rotating a shared password whenever someone leaves the team also does not replace per-identity access revocation procedures.

## 2. Why Can an Incident at One Service Spread to Another?

Suppose An has two independent accounts at forum A and HR portal B. An uses the same email address and the same password in both places.

```mermaid
flowchart LR
    A[Credentials at service A are leaked] --> B[Identifier and password pairs are collected]
    B --> C[Replay that pair at service B]
    C --> D{Was the password reused?}
    D -->|Yes| E[Passes the password step at B]
    D -->|No| F[Credential pair does not match]
    E --> G{Is there an independent verification step?}
    G -->|Yes| H[Must pass the additional step]
    G -->|No| I[May establish an access session]
```

System B may not have suffered a database breach. The attacker merely submits currently valid credentials through B's normal endpoint. Protecting B's hash store remains necessary, yet does not directly stop a user from having chosen the same secret at A.

If the email account is compromised, impact can be broader because email is also used for notifications or recovering other accounts. Do not assume the email channel is definitely still safe merely because the initial incident was detected at another application.

This illustrates blast radius: the same secret appearing across multiple trust boundaries turns one leak into multiple places of further exploitation. Independent passwords reduce that dependency.

## 3. How Does Credential Stuffing Differ from Password Spraying?

| Attack Type | Primary Input |
|---|---|
| Credential stuffing | Identifier and password pairs taken from another breach |
| Password spraying | One or a few weak passwords tried across many accounts |
| Single-account password guessing | Many candidates tried for one target account |

OWASP distinguishes these three forms by how trial data is organized. Cross-service password reuse creates a specific opportunity for credential stuffing: the attacker holds a pair that once worked elsewhere. [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)

Rejecting reuse of an account's three previous passwords cannot tell whether a new password is being used on another forum. Conversely, a user might use unique passwords per website yet still revert to an old password on one website. The two issues require different measures.

When describing product capabilities, avoid a blanket label like "complete reuse prevention" if the actual feature only checks local history.

## 4. Salt and Hashes Do Not Prove a Password Is Unique

A password storage system typically follows the model:

```text
verifier = PasswordKDF(password, salt, parameters)
```

Unique salts make hashing inputs differ across records. They help protect stored data, rather than turning the password the user enters into a different secret when signing into another service.

Example:

```text
Service A:
    password P, salt A -> verifier A

Service B:
    password P, salt B -> verifier B

verifier A and verifier B normally differ.
The password the user supplies to both is still P.
```

OWASP recommends unique salts and password-hashing functions with suitable cost to protect stored credentials. These measures reduce the utility of precomputed results and increase offline guessing cost; they are not a test of password independence across services. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

From this follow two consequences when building history checks:

1. Two different hash strings do not prove two passwords differ.
2. To know whether a candidate password matches an old record, the verification API must be used against that old record.

Do not work around this by sharing one salt across all users to make hash strings easy to compare. Doing so defeats the purpose of per-record inputs and enables unnecessary cross-account correlation.

## 5. Password History Checks Only a Finite Scope

**Password history** is the set of old verifier records retained to check new passwords under a specific policy. This feature needs a clear goal and bounds, because keeping extra verifiers increases the volume of credential data that must be protected.

Illustrative policy example:

```text
Check the current password.
Check at most the H most recently replaced passwords.
Do not treat H as a universal number applied to every system.
```

Under this definition, `H = 3` means at most three old records **in addition to** the current record. The total number of records that may need verification is four. Document the counting convention clearly so UI, backend, and QA teams share the same scope.

History does not guarantee banning returning to a password forever. Once a record ages out of the retention window, the system no longer has that history record to check. An independent blocklist can still block that value if it belongs to the rejected set.

A longer history also carries higher costs: more password hashes per check, more sensitive data, and more legacy-algorithm management requirements. Do not choose depth merely because a bigger number feels safer.

### Data to Retain

Each historical record must contain sufficient information to allow verification:

```text
subject_id
encoded_password_record
superseded_at
history_order or stable sort key
```

`encoded_password_record` can include algorithm, parameters, salt, and verifier packaged by the library. Plaintext passwords must not and need not be stored to serve this feature.

If old records used a pepper, the application also depends on being able to verify with the corresponding pepper version. You cannot delete old keys and automatically treat every new password as never used merely because historical records can no longer be verified. Key-scheme changes and history retention periods must be designed together.

## 6. Checking History with a Java Library

In Spring Security, `PasswordEncoder.matches(rawPassword, encodedPassword)` verifies a candidate password against a one-way encoded record. The encoder must be configured to understand formats the system still needs to verify. [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html)

The example below is a local checking method, not a complete password-change flow:

```java
import java.util.List;
import org.springframework.security.crypto.password.PasswordEncoder;

public final class PasswordReuseCheck {
    private PasswordReuseCheck() {
    }

    public static boolean wasUsed(
            CharSequence candidate,
            String currentEncoded,
            List<String> previousEncoded,
            PasswordEncoder encoder) {

        if (encoder.matches(candidate, currentEncoded)) {
            return true;
        }

        for (String previous : previousEncoded) {
            if (encoder.matches(candidate, previous)) {
                return true;
            }
        }

        return false;
    }
}
```

Assume inputs are structurally validated, `previousEncoded` is bounded per policy, and all records belong to the exact account. A `true` result only means the candidate matched at least one record in this check set.

Do not use the following comparison:

```text
encode(candidate).equals(previousEncoded)
```

A fresh `encode` call can generate a new salt, making two strings differ even for the same password. Also never re-hash an old verifier and treat that as a record of the original password under a new algorithm.

If a historical record is corrupt, lacks a required key, or uses an unsupported format, handle the verification error. Never turn every exception into `false`, as that turns corrupt data into permission to bypass policy.

Because the snippet stops upon finding a match, processing time can vary by match position. Evaluate this in the context of an authenticated flow with proper error-info and resource limits; do not treat this as a complete timing-attack defense.

### Computational Cost

If no match is found, the maximum number of verifications in the example is `H + 1`. With per-verification cost roughly `C`, total cost is approximately:

```text
historyCheckCost ≈ (H + 1) × C
```

This is an estimate for resource planning, not a fixed duration. Records may use different parameters. History size, input size, and request frequency must be bounded before allowing a client to trigger many expensive hashes.

## 7. Updating Credential and History in the Same Transaction

Checking properly yet saving inconsistently can still violate policy. For example, the application replaces the current password yet errors before adding the old record to history. A recently used password could be missed on the next change.

An illustrative flow:

```text
1. Verify requester and permission to change credential.
2. Consistently read current credential, history to check, and version.
3. Validate new-password policy and blocklist.
4. Verify candidate against current record and history records.
5. If matching a disallowed record: reject.
6. Create new record with fresh salt.

begin transaction
    check account state and valid proof
    replace current credential with expectedVersion
    if version mismatch: rollback and report conflict
    add replaced credential to history
    keep at most H old records in deterministic order
    update session/revocation state per policy
    write necessary events without secrets
commit
```

Components writing credentials and history must use the same locking or versioning convention to preserve the checked dataset. If all history changes coordinate through credential version, checking version detects stale snapshots. Checking a version unrelated to history changes is insufficient.

Two concurrent requests can both pass checks against stale state. Conditional updates or appropriate locking ensure only one request completes on that state. Never auto-retry by swapping the version while skipping re-checking the updated history set.

Password-reset and password-change flows should have consistent history rules. If account recovery has a business exception, that exception must be explicitly designed; do not let one endpoint skip checking merely because it was written by another team.

Upgrading the hash for the same password should not count as changing to a new password in history. If every upgrade adds an entry, the history window fills up with multiple verifiers of the same secret and loses its intended meaning.

## 8. Password History Differs from Breached Password Blocklists

| Mechanism | Question Answered | Limitation |
|---|---|---|
| Local history | Does the candidate match prior records of this account? | Knows only retained historical data |
| Blocklist | Is the candidate in the set of rejected values? | Depends on dataset and update timing |
| Anomalous sign-in detection | Does a credential usage request show signs of risk? | Does not prove whether the password is used elsewhere |

NIST requires checking passwords being set or changed against a blocklist of common, guessable, or compromised values. This is a different requirement from storing a user's full personal history. [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

A password appearing in breach data does not prove the account under review was breached: many people can independently pick the same string. Conversely, not finding a password in known data does not prove it has never been exposed or is not used on another service.

### Checking Without Sending Plaintext Passwords Externally

A local dataset or data-minimizing lookup mechanism can be used. For example, Pwned Passwords accepts the five-character prefix of a SHA-1 hash and returns suffixes for the caller to match. Documentation advises against querying on every keystroke. [Pwned Passwords API](https://haveibeenpwned.com/API/v3#SearchingPwnedPasswordsByRange)

SHA-1 in this lookup is a dataset-matching format, not a choice for storing login passwords. The prefix mechanism reduces disclosed data yet is not an absolute anonymity guarantee.

Systems with external integrations must define how to handle timeouts, data updates, and provider failures. When lookup fails, never assign a "not compromised" result to an incomplete check. Retrying or using a fallback local source per chosen policy can be used.

Never send a user's password to other websites to try logging in to check for reuse. Such behavior exceeds application scope, exposes secrets, and can constitute unauthorized access. Systems should only process data and screening sources designed for their own purpose.

## 9. Why Do Scheduled Rotation or Reuse Bans Not Solve Everything?

Someone forced to change passwords frequently may cycle through a few values or only change a suffix. Equality checks catch an exact old string yet cannot measure independence of every new variant.

NIST does not require arbitrary scheduled periodic password changes and requires forced changes when evidence of authenticator compromise exists. Do not interpret this as having to rotate every few dozen days to consider a system secure. [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

If an organization requires retaining history, specify the exact goal and applicable window. Do not assign a depth or minimum waiting interval between changes as a universal mandatory IAM parameter.

A cooldown interval can curb rapid cycling to push a password out of history, yet can also block someone who just discovered a leak from changing immediately. A design with recovery conditions must resolve this without bypassing identity verification.

Passwords should also never be stored in plaintext to check "new password differs from old password by at least N characters." One-way hash storage does not allow recovering the old string to compute character distance. If additional pattern rules exist, evaluate their value and required data rather than creating a readable password store.

## 10. Defense Layers Matched to Each Scope

### Unique Passwords per Service

Password managers help users generate and fill independent secrets without memorizing related patterns. Services must support this behavior instead of blocking paste or imposing restrictions that push users back to short, memorable passwords.

For primary email accounts and administrative accounts, separating secrets prevents a low-trust account from opening a direct path into a higher-impact identity. Separating permissions still requires authorization policies, not just different passwords.

### MFA and Passwordless Methods

An independent authentication factor can stop a reused password pair from sufficing to complete sign-in. A second password or security questions still belong to knowledge evidence; they do not become MFA simply by adding another input screen.

Passkeys can eliminate sending reusable passwords at supporting services, yet designs must still protect devices, sync mechanisms, method enrollment, and account recovery. If a weak recovery path lets someone seize full authority, strong sign-in methods do not eliminate that path.

### Defenses at the Sign-In Endpoint

Apply limits and anomaly detection across multiple signals: account, request source, session, device, and overall behavior. A bot can use many IP addresses, so limiting solely on one IP misses much of the attack.

Never hard-lock every account merely because outsiders send multiple wrong attempts; the lockout mechanism itself can be abused to cause disruption. Responses should match risk and have protected recovery paths.

### Protecting Sessions After Credential Exposure

If an attacker has already established a session, changing the password does not automatically ensure that session expires. Policies for revoking sessions, refresh tokens, and related proofs are required, along with knowing which components check revocation status.

A self-contained access token may still be accepted by recipients until expiry without an early revocation awareness mechanism. Incident response must account for this limit rather than looking only at the password column's state.

## 11. SSO, Privileged Accounts, and Workload Identities

### SSO Centralizes Authentication, Not Password Copying

In an OIDC-based SSO design, applications receive authentication results from the IdP per protocol. They do not need to store copies of user passwords to provide a unified login experience.

Password history policy belongs where credentials are managed, usually the IdP if the IdP owns passwords. Relying applications should not ask for the IdP password merely to check against local history.

Centralizing authentication reduces the need to create many passwords across related apps, while making the IdP a component requiring tight protection. Authorization, MFA, session revocability, and recovery still need corresponding design.

### Privileged Accounts

Never use the same secret for a daily-work account and an admin account when two identities are separated to limit blast radius. Exposure in a lower-trust context should not automatically open an administrative context.

Least privilege also requires managing granted permissions, usage duration, and approvers. Setting two different passwords while leaving standing admin privileges on for every task does not fully address privilege risk.

### Workloads

Sharing a static password across many services also creates coupling: when exposed or needing rotation, many components are affected and it is hard to track who uses the secret. Provision appropriate identities and credentials for each workload when architecture supports it.

Machine secret rotation must follow credential type and dependencies. Do not copy human password-history windows verbatim onto short-lived tokens, certificates, or federated workload identities.

## 12. Monitoring and Handling Suspected Reuse of Compromised Passwords

Signals must be interpreted in context. For example, multiple accounts having valid password logins from unfamiliar sources that fail at MFA may suggest credentials are known. This is an investigative signal, not automatic proof of the leak source or reuse at a specific website.

A handling flow may include verifying the account owner, changing affected passwords, checking recovery methods, and revoking necessary sessions. If email is also suspected compromised, do not rely solely on a notification sent to that exact email to conclude the incident is resolved.

Auditing may store policy type, rejection outcome, and request correlation ID:

```text
eventType: PASSWORD_CHANGE_REJECTED
reason: LOCAL_HISTORY_MATCH
subjectId: internal account identifier
requestId: correlation ID
policyVersion: active policy version
```

Never log candidate passwords, history verifiers, full lookup hashes, or sensitive full results. Rejection counts help evaluate policy; retaining user secrets to analyze reuse behavior is not necessary.

Restrict reading history data to the verification component. Support staff need only see necessary results or statuses, not permission to retrieve all old verifiers. When purging history per policy, understand data may remain in backups under separate backup lifecycles; do not promise instant deletion of all copies if the system lacks that capability.

## 13. Scenarios to Check Understanding

1. **Two records with different salts yet the same password:** hash strings can differ; the verification API must still recognize a candidate matching each record.
2. **New password not in history yet present in blocklist:** passing history check does not mean passing the entire policy.
3. **Password not in blocklist:** cannot conclude it has never been exposed or is not used elsewhere.
4. **H old records stored:** must know whether H includes the current record and check the exact published scope.
5. **Old record no longer verifiable:** explicit error handling or policy transition is required, never implicitly treat as non-matching.
6. **Two concurrent change requests:** updates must stay consistent between credential and history, without overwriting from stale snapshots.
7. **Account with MFA enabled:** exposed passwords still need remediation; MFA is an additional defense layer.
8. **System is only an SSO application:** do not collect IdP passwords to build a local history outside your responsibility.

When evaluating an anti-reuse mechanism, identify precisely which dataset it knows and which decision it is authorized to make. Local history, blocklists, independent passwords, and sign-in defenses address different parts of the credential lifecycle; one mechanism's result does not replace all the others.
