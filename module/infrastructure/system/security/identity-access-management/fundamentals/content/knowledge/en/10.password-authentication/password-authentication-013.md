# Do Not Store Plaintext Passwords

## 1. Principle and Scope in IAM Systems

A plaintext password is a password in a form that can be read or used directly, unprotected by an appropriate password storage mechanism. For example, a `password` column holding the exact string a user typed is plaintext storage. A CSV file exported from that column, a log line capturing a login request, and an event containing a `rawPassword` field also create plaintext copies.

In a password-based authentication system, the server needs to answer the question: "Does the supplied password match the account's credential?" The server does not need a feature to read back the user's current password. Storage design must therefore serve **verification**, rather than serving **recovering the original secret**.

OWASP recommends protecting passwords with a dedicated salted hash function instead of storing plaintext or using reversible encryption for ordinary sign-in verification. [Source: OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#hashing-vs-encryption).

"Do not store plaintext" does not mean the password never appears in memory. In a standard password authentication flow, the user enters the secret on a device and the verification component must process that input. The goal is reducing intake points, lifetime, and copy counts while preventing secrets from being persisted beyond necessary purpose.

After this lesson, learners should identify where passwords get copied, design credential storage boundaries, and explain how to migrate a system violating this principle.

## 2. Why Does a Plaintext Column Cause Consequences Beyond the Database?

Consider a hypothetical HR portal. Initially the development team had only an accounts table, yet over time the system gained backups, data sync, support tools, and error analytics platforms.

```text
Registration request containing password
    ├── Accounts table
    │     ├── Replica
    │     ├── Backup
    │     └── Operational support export
    ├── Application request logs
    └── Error-tracking and trace tools
```

If input is stored as-is, every branch becomes a place that must be protected like a secret vault. An account with only log-read permissions could inadvertently gain the ability to retrieve passwords, even without permission to read the credential table.

Consequences can also spread to other services if users reuse passwords. An incident at the HR portal could then supply data to attempt sign-ins on email or external systems. The system has no reliable way to know where else users reused the secret.

Restricting database read permissions remains necessary, yet does not solve the whole problem. Application vulnerabilities, mis-shared backups, overly broad support permissions, or compromised operator accounts can all move data outside intended boundaries.

## 3. Measures Easily Mistaken for Replacing Plaintext

| Storage or Protection Method | What It Actually Does | Assessment for Sign-In Passwords |
| --- | --- | --- |
| Storing raw input string | Keeps original secret | Unacceptable |
| Base64, hex, or string reversal | Changes representation | Easily recoverable; provides no password protection |
| Splitting password across two columns | Changes data layout | Anyone reading both can reassemble it |
| Encryption with decryption key | Allows key-based recovery | Creates read-back capability ordinary verification does not need |
| Disk or database encryption | Protects certain storage-layer access cases | Does not stop applications granted read access from reading plaintext |
| HTTPS/TLS | Protects data in transit when configured properly | Does not determine what the application writes to database or logs |
| Salted password hash with suitable cost | Creates verification data, raises offline guessing cost | The necessary verifier storage mechanism for local password flows |

A single pass of SHA-256 over a password is also not an appropriate storage design. Do not replace a plaintext column with a very fast hash and claim the issue is fully solved. Password hashing requires a dedicated algorithm and configuration chosen for the operational environment. [Source: OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

NIST requires storing password verifiers in a way that resists offline attacks, using a salt and an appropriate password-hashing mechanism; records must contain enough info to verify and support changing algorithms or costs. [Source: NIST SP 800-63B-4, Password Verifiers section](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

None of the mechanisms in the table eliminates the responsibility to protect the running application. If an adversary controls the verification component, they can observe inputs when users supply passwords. Hashing stored data primarily limits the impact of verifier exposure, not guaranteeing a compromised server remains safe.

## 4. Store Only Data Sufficient to Verify

A conceptual data model can separate account info from credentials:

```text
account
  id
  login_name
  account_status

local_password_credential
  account_id
  encoded_verifier
  credential_version
  changed_at
```

`encoded_verifier` is a record generated by the library containing or referencing algorithm details, salt, cost parameters, and the hash result. "Encoded" here describes how the verifier is packaged; it does not mean Base64 of the password.

Never add fields like `original_password`, `password_backup`, `last_plain_password`, or secret-containing `password_hint` to aid support. If password reuse must be prevented within a specific policy scope, design credential-history data for that purpose; never store lists of old passwords in plaintext.

Salt is not a password and is usually stored with the verifier. If the architecture adds a pepper or secret key transforming credentials, manage that secret in a separate boundary. Never treat hiding the salt as a substitute for a proper hashing algorithm.

Verifiers are also sensitive data: someone with a copy can attempt offline guessing. Never include verifiers in profile API responses, support dashboards, logs, or analytics datasets merely because they are not plaintext.

## 5. Registration and Sign-In Flows Without Reading Passwords Back

### 5.1. When Creating or Changing a Password

```text
Receive password over protected channel
    ↓
Verify operation permission and check policy
    ↓
Create verifier with password-hashing library
    ↓
Save verifier to credential store
    ↓
Finish input handling; do not carry password to business events
```

When changing a password, the actor must have permission to change that exact account's credential. A new password satisfying policy does not prove the password-change request is authorized.

### 5.2. When Signing In

The authentication component reads the account's verifier and uses the library's verification function to match the candidate password. It does not decrypt the verifier into the original password. Nor does it create a hash with a new random salt and compare two resulting strings, because two verifier creations can use different salts.

The match result confirms only one piece of authentication proof. The account must still meet conditions such as active status, MFA requirements, and risk policies before a session is issued. Resource access permissions remain governed by authorization mechanisms.

Never keep passwords in sessions to "auto re-authenticate" on every request. After sign-in, the application uses session or token mechanisms per design; those tokens must also be protected as credentials in their own right.

## 6. Java Example: Maintaining the Boundary Between Input and Verifier

Spring Security provides `PasswordEncoder` to create stored values via `encode(...)` and match via `matches(...)`. The encoder must be configured for an actual password-storage algorithm; the interface name does not guarantee a specific configuration is safe. [Source: Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html).

The example below illustrates only verifier operations, not a complete registration or sign-in endpoint:

```java
import java.util.Objects;
import org.springframework.security.crypto.password.PasswordEncoder;

public final class PasswordVerifierOperations {
    private final PasswordEncoder encoder;

    public PasswordVerifierOperations(PasswordEncoder encoder) {
        this.encoder = Objects.requireNonNull(encoder);
    }

    public String createVerifier(CharSequence suppliedPassword) {
        Objects.requireNonNull(suppliedPassword);
        return encoder.encode(suppliedPassword);
    }

    public boolean verify(CharSequence candidate, String savedVerifier) {
        Objects.requireNonNull(candidate);
        Objects.requireNonNull(savedVerifier);
        return encoder.matches(candidate, savedVerifier);
    }
}
```

At the calling layer, only the return value of `createVerifier(...)` is written to the credential store. Inputs are policy-checked and representation-normalized consistently prior to calling these operations. Never configure a no-op encoder, never accept plaintext storage format in production, and never enable fallback mechanisms treating unrecognized data as raw passwords.

The `verify(...)` method does not handle account lookup, anti-enumeration, rate limiting, or MFA. Those responsibilities must exist in the full authentication flow; never use the example to omit them.

In Java, `String` is immutable and provides no in-place content wiping. Using `char[]` allows clearing an array owned by the application, yet does not prove the framework, request decoder, or library made no copies. Practical measures are limiting variable scope, avoiding unnecessary conversions and copies, never caching secrets, and controlling access to heap dumps and diagnostic tools.

## 7. API Boundaries: Accepted Passwords Must Not Be Reflected Back

A common design mistake is sharing one object across registration requests, database entities, and responses. Then a `password` field can ride along into serialization, `toString()`, or mappers in ways the original author did not intend.

Design separate contracts for each data direction:

| Object or Flow | Required Data | Data That Must Not Be Carried |
| --- | --- | --- |
| Credential creation request | Suitable identifier and new password | Data outside operation's purpose |
| Credential record | Account ID, verifier, and needed metadata | Original password |
| Account profile response | Account ID, display name, and publicly allowed fields | Password, verifier, and secret keys |
| `PasswordChanged` event | Account ID, timestamp, credential version | New or old password |
| Audit event | Subject, action, outcome, suitable correlation ID | Request body containing credentials |

Registration responses do not need to echo the password back to prove the server received it correctly. Likewise, never put passwords into URLs or query strings of login actions, as URLs can appear across many logging layers.

On the browser side, distinguish users explicitly saving credentials in a password manager from the application itself copying passwords into `localStorage`, behavioral analytics tools, or sync data. In this lesson's design, the application does not keep such copies itself.

If the frontend sends a fixed hash and the backend accepts that hash as the login credential, the hash can become a replayable password-equivalent secret. Client-side transformation does not by itself replace a protected transport channel or server-side verifier storage.

## 8. Logs and Telemetry Must Be Controlled at Collection Time

Merely avoiding direct `log.info(password)` calls does not prove passwords never enter logs. They can leak through request loggers, exception collectors, proxies, WAFs, APM, or automatic local-variable capture mechanisms.

OWASP lists authentication passwords among data that should never be logged directly. [Source: OWASP Logging Cheat Sheet, Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

For the hypothetical HR portal, operations can establish a collection contract as follows:

| Collection Point | Design Decision |
| --- | --- |
| Sign-in, registration, password-change endpoints | Do not capture request bodies |
| Authentication flow traces | Record only permitted attributes, such as operation type and outcome |
| Input validation exceptions | Use error codes that do not embed password values |
| SQL logs or query observability tools | Do not log parameters that may contain secrets and restrict verifier collection |
| Support dashboard | No button to view current password or download verifier |
| Browser session-replay tools | Do not capture credential field contents, even when user toggles password visibility |

Masking passwords on a dashboard UI after data has already been shipped to a telemetry vendor still leaves copies at the collector. Filter or strip before emitting events, and verify configurations of every layer capable of recording data.

Do not log the first few characters, last few characters, or exact length of a password for debugging. Also do not replace plaintext with a fast hash of the password in logs: that creates an extra dataset for guessing or unnecessary correlation. To correlate requests, use an ID independent of credentials.

An illustrative event sufficient for auditing purposes can be:

```json
{
  "eventType": "PASSWORD_CHANGED",
  "accountId": "u-104",
  "actorType": "ACCOUNT_OWNER",
  "outcome": "SUCCESS",
  "credentialVersion": 7,
  "correlationId": "req-demo-42"
}
```

The values above are mock data for the example. Log read permissions, retention periods, and permitted identifiers must still match operational needs.

## 9. Account Recovery Must Set a New Secret

A system storing verifiers properly has no "resend current password" feature. If support staff can open a profile and read a user's password, the architecture has retained a way to recover the original secret somewhere.

The forgot-password process must verify recovery proof, let the user set a new password, and store a new verifier. Recovery tokens must have an appropriate lifecycle, be protected, and become invalid after use; change-notification emails must not contain the new password. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

For the HR portal's account-provisioning flow, admins can send a credential-setup invitation instead of choosing a long-lived password they know. The invitation link is a secret granting setup authority; therefore never log the full link or token into logs, support tickets, or analytics systems that do not need it.

After an account-takeover incident, changing the password does not automatically revoke all sessions or restore altered MFA settings. Recovery flows must inspect remaining adversary access paths and apply matching session policies.

## 10. Migrating a System Currently Storing Plaintext

Discovering plaintext in a legacy system must lead to a controlled remediation plan. Adding a hash column only for new accounts leaves the full risk intact on legacy data.

### 10.1. Preventing New Copies

First identify all credential-writing paths: registration, password change, HR imports, admin tools, and background jobs. Bring them onto the same verifier-creation mechanism. Never dual-write both plaintext and hash for "easy rollback"; doing so continues generating the exact data the migration aims to eliminate.

In parallel, fix places capturing input such as request logs or events containing passwords. If only the database is migrated while request bodies keep getting logged, the system keeps producing new copies right after migration.

### 10.2. Handling Existing Credentials

Depending on incident scope and data trustworthiness, organizations can choose forced password resets or controlled conversion of existing plaintext records into verifiers. Conversion requires an appropriately isolated environment, least privilege, progress tracking by ID, and no intermediate files containing passwords.

If a user changes their password concurrently with migration, the job must never overwrite the new credential with a verifier built from the old password. Version-conditional updates or a pre-designed write-coordination scheme are required.

Converting plaintext into hashes does not make an exposed password secret again. If there are signs data left the boundary, decisions on password resets and session handling must rest on that incident rather than merely on migration success.

### 10.3. Handling Backups, Replicas, and Restore Paths

After migration, old snapshots can still contain plaintext. Inventory replicas, dumps, export files, CDC streams, test environments, and support documents that ever received this data.

For immutable backups or data retained for forensics, do not assume immediate selective deletion is possible. Restrict access, manage keys, set retention limits, and follow handling procedures per applicable policy. Before bringing a service back from an old backup, ensure data and software are brought to the migrated state; otherwise, restoring can reintroduce plaintext into production.

Rollback plans should also not restore an application version that keeps writing raw passwords. Safe rollback must be designed during the migration phase rather than relying on keeping the original secret in a fallback column.

## 11. Responding When Passwords Enter Logs or Leak Externally

This is a credential-exposure incident, not merely a data-formatting bug. Responders must identify what data was collected, the timeframe, affected accounts, data destinations, and who had access.

Coordinated actions include stopping continued logging, restricting access to affected copies, preserving evidence per procedure, rotating credentials as needed, and evaluating active sessions. Never copy passwords into tickets to prove the bug. Field types, record ranges, and a verification marker not disclosing real secrets can be recorded.

If logs also contain service or privileged-account credentials, handle them separately according to their own lifecycles. User passwords, session tokens, API keys, and workload secrets do not necessarily share the same revocation mechanisms.

After changing configurations, verify the bug is gone on both success and failure paths. A request rejected by validation might still have its full payload logged by an exception handler.

## 12. Scenarios to Verify Design

The checks below use test accounts and mock secrets created specifically for the test run. Never use real user passwords as search test data.

| Scenario | Expected Evidence |
| --- | --- |
| Test account registration succeeds | Credential store has only verifier; response and events contain no password input |
| Registration fails due to validation or storage error | Logs and error records contain no request password |
| Valid or invalid sign-in | Outcome recorded with needed metadata, without credentials |
| Password change and reset | Verifier replaced; old and new passwords do not appear in logs or emails |
| Serializing account object | Only permitted response fields appear |
| Emitting business events | Payloads contain no plaintext or unnecessary verifiers |
| Restoring old backup in isolated environment | Migration and verification steps run before serving traffic |
| Diagnostic log level enabled | Configuration still prevents credential collection |

Not finding a mock string in one log file does not prove the entire system stores no plaintext. Evidence must cover every place data actually traverses: collectors, queues, centralized log stores, exception records, and third-party tools within design scope.

## 13. Connecting to Identity, Privileges, and Least Privilege

In an OIDC SSO model, applications relying on an IdP generally do not need to receive or store user passwords. If an application still asks for a password copy for internal sync, review each component's responsibilities. Local fallback accounts must be managed as a separate authentication path.

For RBAC or ABAC, permission to read profiles should not imply permission to read verifiers. Separating identity administration rights, credential-change rights, and authentication-data access rights limits the blast radius of each role. Support staff can assist password-reset flows without needing to know current passwords.

An application required to hold a secret to sign into a legacy system is a separate secret-management problem requiring controlled retrieval and evaluation of replacing it with delegation or identity federation when feasible. Never use that case to justify storing user passwords in profile tables or config files.

For workloads, prefer credential designs and lifecycles suited to machine identities, such as short-lived credentials when supported by architecture. Least privilege applies to secret-usage permissions, store-read permissions, and access to diagnostic tools able to observe secrets in memory.

## 14. Applied Exercise

An HR portal already hashes passwords in the database, yet APM is logging registration requests and a support tool has a button to download the entire account entity. A backup from six months ago still contains a plaintext column.

Propose a plan answering four questions:

1. Which places currently hold or can export credentials, and which permissions grant access to them?
2. How must request, response, event, and telemetry contracts change to prevent generating new copies?
3. How must affected credentials and backup-restore paths be handled so plaintext is never reintroduced into operations?
4. What evidence is needed to confirm registration, sign-in, and password-reset paths all comply with the design?

The plan must specify secret data paths and each component's responsibility. Eliminating a `password_plaintext` column is a necessary condition, yet a system only upholds the principle when copying and credential-usage paths are also controlled.
