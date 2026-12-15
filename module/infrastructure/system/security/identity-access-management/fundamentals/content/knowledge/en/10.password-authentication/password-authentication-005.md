# Password salt

In password-based authentication, a **salt** is data fed into the password hashing function so that each credential record has its own distinct computation. The salt is typically generated randomly when the record is created and stored alongside the hash output. Two people choosing the same password can still have two different hash outputs thanks to two different salts.

In an IAM platform, salt belongs to the storage protection layer for credentials. It helps protect accounts when data is stolen, yet authorization decisions still belong to RBAC, ABAC, or access policies. Successful password verification also does not mean MFA is complete or that all actions are permitted.

After this lesson, learners will be able to explain the effect of salt, recognize incorrect salt usage, describe the data needed to verify passwords, and trace the salt lifecycle in a Java sign-in service.

## 1. Which Computation Does Salt Participate In?

The conceptual model of a password record is:

```text
verifier = PasswordKDF(password, salt, parameters)

storedRecord = {
    algorithm,
    algorithmVersion,
    parameters,
    salt,
    verifier
}
```

Where:

- `password` is the user-supplied password, which only needs to exist within the necessary processing scope.
- `salt` is a unique input for the record being created.
- `parameters` specify the algorithm's computational cost, such as memory, number of passes, or iteration count.
- `verifier` is the result used for comparison at sign-in, not ciphertext to be decrypted to recover the password.

`PasswordKDF` here denotes a password-specific key derivation function or dedicated password-hashing function. It does not stand for calling `SHA-256` once. For new implementations, a library supporting Argon2id and managing record formats may be used; parameters must be selected according to current guidance and server capacity. OWASP clearly distinguishes costly password-hashing functions from fast hash functions used for other purposes. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

The formula `H(password || salt)` is sometimes used to illustrate the role of salt. That formula is not an instruction to design your own password-storage algorithm by concatenating strings. Cryptographic APIs take inputs according to their own rules; applications should pass the salt into the exact parameter required by the library.

## 2. The Problem When Multiple Accounts Use the Same Password

Suppose the system has two accounts:

| Account | Illustrative Password | Record Without a Unique Salt |
|---|---|---|
| An | `mat-khau-minh-hoa` | `H(mat-khau-minh-hoa)` |
| Bình | `mat-khau-minh-hoa` | `H(mat-khau-minh-hoa)` |

If the same algorithm and parameters are used, the two outputs are identical. Someone with a copy of the data can identify groups of accounts sharing the same verifier. They can also compute the result for a candidate password and compare that result across many accounts.

With unique salts:

```text
An:
    salt_A = randomBytes(16)
    verifier_A = PasswordKDF(password, salt_A, parameters)

Bình:
    salt_B = randomBytes(16)
    verifier_B = PasswordKDF(password, salt_B, parameters)
```

When the two salts differ, the inputs to the two computations differ. With a suitable cryptographic function, the two verifiers will differ with very high probability. One should not phrase this as a mathematical guarantee that finite outputs can never collide.

An attacker who knows both salts must still compute with `salt_A` to check An's record and compute with `salt_B` to check Bình's record. The result computed for one record is not directly usable to match the other record.

This is also why salt reduces the value of precomputed hash tables, including rainbow tables: tables built for unsalted inputs or a single fixed salt do not apply directly to every random salt. Salt does not make common passwords disappear from the lists an attacker will try.

## 3. Threat Model: Reading the Database Still Reads the Salt

A useful design model assumes the attacker has obtained a copy of the credential table, including algorithm, parameters, salt, and verifier.

For a specific account, they can perform:

```text
for candidate in passwordCandidates:
    value = PasswordKDF(candidate, stolenSalt, stolenParameters)
    if value matches stolenVerifier:
        candidate may be the account's password
```

This is offline guessing: each attempt does not need to send a request to the sign-in API. Thus, API rate limits do not directly block this loop on the attacker's machine.

Salt creates differentiation across records; the hash function's cost makes each trial more expensive; hard-to-guess passwords increase the number of candidates that must be checked. The three factors play different roles.

Reasoning example: if a list contains `D` candidate passwords and there are `U` records with independent salts, exhaustively checking every candidate against every record requires roughly `D × U` KDF invocations. This is a simplified model to show how result reuse is limited, not a prediction of password-cracking time. An attacker can target a few accounts, stop early, use parallel hardware, and prioritize common passwords.

Salt does not prevent the following scenarios:

| Scenario | Why Are Other Measures Still Needed? |
|---|---|
| Phishing for passwords | The attacker has the real password and can try signing in |
| Credential stuffing | Account and password pairs from another service are sent to the API |
| Keylogging malware | The password is captured before reaching the hashing step |
| Session hijacking | Stolen sessions or tokens have their own lifecycle |
| Execution compromise within the authentication service | The attacker can observe data during processing |

Therefore, an IAM service still needs transport protection, sign-in attempt controls, appropriate MFA, and session management. Never use salt as proof that the entire sign-in mechanism is secure.

## 4. Required Properties of Salt

### 4.1. Generated from a Cryptographic Random Source

In Java, use `SecureRandom` to obtain random bytes. This API provides a cryptographically strong random generator and mechanisms to seed from the implementation's entropy source when used normally. Do not manually seed with the system clock or a constant. [Java SE 21 — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html)

Avoid using convenient yet predictable values as salts, such as sequential numbers, timestamps, emails, or tenant IDs. Email addresses can also change during an account's lifecycle. Deriving salt directly from email makes email-change workflows prone to inadvertently breaking password verification.

### 4.2. Long Enough for Low Collision Probability

A concrete choice for the example in this lesson is **16 random bytes, equivalent to 128 bits**. RFC 9106 recommends a 16-byte salt for password hashing with Argon2 and states that the salt should be unique per password. This is the length of the byte data, not the number of displayed characters. [RFC 9106, section 3.1](https://www.rfc-editor.org/rfc/rfc9106.html#section-3.1)

If generated uniformly in a space of `2^b` values, the probability of at least one duplicate pair among `n` salts can be approximated when the probability is small:

```text
P(collision) ≈ n × (n - 1) / (2 × 2^b)
```

Mathematical example with `n = 1,000,000,000` and `b = 128` yields roughly `1.47 × 10^-21`. This number depends on the assumption of independent draws and good distribution; it does not rescue a program that always returns the same byte array due to an initialization bug.

There is no need to scan the entire account table to pick an unused salt if a suitable generator and a sufficiently large space are used. Conversely, multiple records having identical salts is a signal to investigate generation bugs or data copying.

### 4.3. Unique for Every Password Record Creation

Generate a new salt during registration, password reset, password change, and when proactively creating a replacement hash record. Two accounts in the same tenant or two deployment environments should not share a single configured salt.

When verifying a stored record, the salt belonging to that record must be reused. If a new salt is generated on every sign-in attempt and compared with the old verifier, the computation uses the wrong input.

Salt also does not need to be changed merely because time passes. Every salt change must accompany creating the corresponding verifier; one cannot change the salt column alone and leave the verifier intact.

### 4.4. Need Not Be Secret, Yet Must Be Kept Accurate

Salt can reside in the same table or encoded string as the verifier. Moving salt to a separate table in the same database does not by itself create an independent secret.

Non-secret data still requires integrity controls. If the salt is altered, a valid password may fail verification. If an attacker can replace both salt and verifier, they can replace the account's credential. Write permissions to the credential table must therefore be restricted to responsible components.

## 5. Lifecycle from Registration to Sign-In

```mermaid
sequenceDiagram
    participant U as User
    participant I as IAM Service
    participant K as Password Hashing Library
    participant D as Credential Store
    U->>I: Register or set new password
    I->>K: Create record from password
    Note over K: Generate new salt and use current policy
    K-->>I: Record with algorithm, parameters, salt, verifier
    I->>D: Store record in transaction
    U->>I: Sign in with password
    I->>D: Read account record
    D-->>I: Stored record
    I->>K: Verify password against record
    Note over K: Use stored salt and parameters
    K-->>I: Match or mismatch
    Note over I: Continue MFA and policies if required
```

### When Creating a Credential

1. The service receives the password over a protected channel and applies input policy.
2. The library generates a new salt or receives a new salt from a clearly designated component.
3. The library computes the verifier using the current algorithm and parameters.
4. The application saves sufficient data to reproduce verification in one consistent update.
5. The flow concludes without logging the password in logs, traces, or business events.

### When Verifying

1. Locate the account's credential record.
2. Read the algorithm, version, parameters, and salt from that record.
3. Use the library to verify the candidate password.
4. If it does not match, return a failure outcome per the authentication policy.
5. If it matches, evaluate whether the record needs an upgrade and then proceed with remaining authentication steps.

NIST describes storing passwords in a salted form hashed by a suitable mechanism, while storing the salt and result for verification. Managing algorithm and cost information also helps systems transition protection schemes over time. [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

## 6. Storing Salt and Record Formats

One design may separate the fields:

```text
credential_id
account_id
algorithm
algorithm_version
cost_parameters
salt_bytes
verifier_bytes
credential_version
```

Another design stores a single string output by the library, which already contains the algorithm identifier, version, parameters, salt, and verifier. When using this format, the verification API reads the components back from the string. Do not split and reassemble them in an incompatible format.

Conceptual structure example of an Argon2 string, **not a valid value to feed into a library**:

```text
$argon2id$v=19$m=<memory>,t=<passes>,p=<parallelism>$<salt>$<verifier>
```

Points to distinguish:

- `credential_version` is the application's record version for controlling concurrent updates, distinct from the algorithm version.
- Salt and verifier may be stored in binary form or encoded as text; they must be decoded back to exact bytes when the API expects bytes.
- Base64 and hex merely represent data; they add no entropy and do not conceal the salt.
- A 16-byte salt has 32 hex characters; standard Base64 with padding normally has 24 characters, while unpadded Base64 URL has 22 characters.
- Column length must account for the entire record format and potential algorithm changes, not only the current verifier length.

Losing the salt causes the system to lose a necessary input for verification. Backups must preserve the corresponding salt, verifier, and parameters. Backing up only the verifier and generating a new salt upon restore renders records unusable.

Salt is not login data that needs to be sent separately to the browser in this standard model. Challenge-based authentication protocols or client-side derivation mechanisms are different designs and must be analyzed according to those specific protocols.

## 7. Java Example: Generating Salt and Preserving Byte Data

The following snippet illustrates only generating a salt and representing it in Base64. It does not implement a password-hashing function or a complete authentication service.

```java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

public final class PasswordSaltExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int SALT_BYTES = 16;

    private PasswordSaltExample() {
    }

    public static byte[] newSalt() {
        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);
        return salt;
    }

    public static void main(String[] args) {
        byte[] salt = newSalt();
        String storedSalt = Base64.getEncoder().encodeToString(salt);
        byte[] restoredSalt = Base64.getDecoder().decode(storedSalt);

        if (!Arrays.equals(salt, restoredSalt)) {
            throw new IllegalStateException("Salt round-trip failed");
        }

        System.out.println("Salt length in bytes: " + salt.length);
        System.out.println("Base64 length: " + storedSalt.length());
        System.out.println("Round-trip preserves bytes: true");
    }
}
```

The example output lengths are 16 bytes and 24 Base64 characters. `Arrays.equals` here checks encoding and decoding of a **non-secret salt**. Do not infer from this example that you should replace a library's verifier comparison mechanism with an arbitrary comparison.

A common implementation mistake is forgetting `RANDOM.nextBytes(salt)`. The statement `new byte[16]` only creates 16 zero bytes. It has the right length without the required randomness.

Another mistake is taking the bytes of the Base64 string as the salt at sign-in:

```text
Wrong data flow:
    original salt -> Base64 text -> bytes of the Base64 text itself

Correct data flow:
    original salt -> Base64 text -> Base64 decode -> original salt
```

If the library already generates and packages the salt itself, the application calls the library's record-creation API. Do not manually concatenate salt onto the password and assume the process remains equivalent to a standard configuration.

## 8. Integrating via the Library API

The pseudocode below uses conceptual operations. Function names do not represent the API of a specific Java library:

```text
createCredential(accountId, password):
    encodedRecord = passwordLibrary.create(password, currentPolicy)
    credentialStore.insert(accountId, encodedRecord)

verifyPassword(accountId, candidate):
    record = credentialStore.find(accountId)
    if no record:
        handle per the service's account-enumeration policy
        return failure

    matched = passwordLibrary.verify(candidate, record.encodedRecord)
    if not matched:
        return failure

    if passwordLibrary.needsUpgrade(record.encodedRecord, currentPolicy):
        replacement = passwordLibrary.create(candidate, currentPolicy)
        credentialStore.replaceIfVersionMatches(
            accountId,
            record.credentialVersion,
            replacement
        )

    return valid password; continue MFA checks if required
```

At the verification step, the library extracts the old salt from `encodedRecord`. At the `replacement` creation step, the library creates a new record with a new salt.

The version condition prevents overwriting a password just changed by the user in another request. If the conditional update fails, the service must handle the conflict per authentication policy; do not overwrite the new record with a replacement created from the old password. This is an application concurrency issue, not a property salt provides on its own.

Parameters read from the record must also be validated by the library and lie within operational limits accepted by the service. A corrupt or altered record must not cause the service to allocate unbounded memory or run an unbounded number of iterations.

## 9. How Does Salt Differ from Pepper and Encryption Keys?

| Component | Role | Must Be Secret? | Scope and Management Location |
|---|---|---|---|
| Salt | Creates unique input per password record | No | Unique per record, usually stored with the verifier |
| Pepper | Adds a secret to the password protection design | Yes | May span multiple records, managed separately from verifier store |
| Encryption key | Enables encryption and decryption per an algorithm | Yes | Managed with an appropriate key-management mechanism |
| Cost parameter | Specifies resources required for each computation | No | Stored with record for verification and upgrades |

A fixed configuration string shared across all accounts is not a per-record salt, even if the variable in source code is named `salt`. If that string is a secret used in a pepper design, a unique salt per record and proper secret management are still required.

Pepper has its own key lifecycle. In designs where recomputing the verifier requires both the password and the pepper, you cannot rotate the pepper by editing a single config field and expect all old records to keep verifying. Transition capability or corresponding password resets must be designed.

Salt in password hashing must also not be treated as an IV or nonce that can be substituted arbitrarily in encryption algorithms. Each algorithm defines its own inputs and usage conditions. RFC 8018 presents salt as a parameter in password-based derivation mechanisms; there is no universal string-concatenation rule applicable to every protocol. [RFC 8018, section 4.1](https://www.rfc-editor.org/rfc/rfc8018.html#section-4.1)

## 10. Password Change, Hash Upgrades, and Data Recovery

### Changing or Resetting a Password

When a user sets a new password, create a complete new record. Even if the new password happens to match the previous one, the record-creation process still generates a new salt. Prohibiting password reuse, if present, is a separate policy; it cannot be inferred by directly comparing two verifiers with different salts.

Do not change the salt at the start of every user sign-in. A normal sign-in only reads the stored salt. A new salt is only needed when creating an upgraded record after successful verification.

### Upgrading Algorithms or Cost

A service can verify an old record using the recorded algorithm and parameters, then use the just-verified password to create a record under the new policy. This requires the application to distinguish old and new formats.

One cannot convert all `SHA-256(password)` records to `Argon2id(password, newSalt)` solely from stored SHA-256 values. The system lacks `password` as input. A successful sign-in flow is required for upgrading, or a password-reset flow. Wrapping an outer function around the old verifier produces a different construct, not equivalent to computing on the original password.

### Recovery or System Migration

When migrating credentials to another service, preserve the algorithm, version, parameters, salt, verifier, and input-transformation rules. Changing salt encoding, dropping padding when the decoder does not support it, truncating strings, or confusing parameter units can all cause sign-in failures.

An IdP-based SSO service must also determine who actually owns passwords. If the application is merely a relying party receiving OIDC results, do not create an extra local password table just to have somewhere to store salts. Passwords, login sessions, and federated identity tokens have different managing authorities and protection workflows.

## 11. Analyzing Three Implementation Scenarios

### Scenario A: A Salt Column Exists Yet Every Account Is Identical

The development team put `PASSWORD_SALT` in deployment config and used that value for all accounts. Two accounts choosing the same password and using the same parameters will have identical verifiers. This design does not create unique input per record.

The fix is to use a per-record salt generation mechanism and store the corresponding salt. For legacy accounts, a strategy to verify the old format and then upgrade or reset passwords is needed. Do not bulk-edit the salt column while skipping verifier recomputation.

### Scenario B: Registration Succeeds Yet Sign-In Always Fails

At registration, the application generates `salt_1`; at sign-in, it generates `salt_2` and recomputes. Even when the password is entered correctly, the two computations use different salt inputs.

The fix is to retrieve the salt from the stored record during verification. If the library embeds the salt inside the hash string, pass that entire string into the verification API instead of parsing it out by guesswork.

### Scenario C: Salt Is Correct Yet Accounts Are Still Compromised

The system generates unique salts and uses a costly password-hashing function, yet real passwords are stolen via a phishing page and accounts lack an additional authentication step. Attackers sign in through the legitimate flow, so they have no need to crack verifiers offline.

The takeaway from this scenario is that the exact point of attack must be identified. Improving salt does not replace protecting users from phishing, managing MFA, checking sign-in risk, and revoking sessions when needed.

## 12. Checking Understanding with Invariants

When reviewing the design or code of an authentication service, you can check the following invariants:

1. Every creation of a new password record gets a fresh salt from a suitable source.
2. Verifying a record uses that exact record's salt, algorithm, and parameters.
3. Encoding and decoding the salt must preserve the exact byte data.
4. Changing a salt always accompanies creating the corresponding verifier.
5. Creating a record twice for the same password typically yields different outputs, yet both must verify that password.
6. Incorrect passwords must be rejected, even when the record has a valid structure.
7. Backup records retain sufficient data to verify after restoration.
8. Upgrades do not overwrite a newer credential change.

The fifth point checks two properties simultaneously: record creation has random input, while verification can reproduce the computation from stored data. Never compare two hash strings to decide whether two passwords are equal; use the library's verification API against the record being checked.

In IAM operations, audit events can record the account, time of credential change, policy version, and operation outcome. Do not put the password or full verifier record in logs merely to confirm a salt was generated. The credential store and audit stream must have access permissions aligned with each component's function.
