# Why Not Store Plaintext Passwords

A login system needs to verify that **the user knows the password**, rather than keeping the password itself in a readable form. If a database contains *plaintext passwords*, a single data breach can turn into a direct exposure of credentials for every affected account. Users may also reuse that password across email, work tools, or other services, extending the impact beyond the compromised application.

This is the starting point of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module: understanding the difference between **password hashing** and reversible encryption, why **salt** and **computational cost** are necessary, how to choose among **Argon2id, bcrypt, scrypt, and PBKDF2**, as well as hash upgrades and login flow protection. This lesson focuses on the foundational question: *Why must passwords never be stored in a readable form, and how can a system authenticate without doing so?*

## 1. What Is a Plaintext Password, and Where Does It Appear?

A **plaintext password** is the raw password value entered by the user before being transformed by an appropriate protection mechanism. The example below is purely fictional data illustrating an **insecure** design:

```text
users
--------------------------------------------------------
id     email                  password
42     alice@example.test     mat-khau-vi-du-123
43     bob@example.test       mat-khau-khac-456
```

A database query, backup file, or CSV export containing this table would reveal passwords immediately. This issue does not only occur with a column named `password`. Plaintext values can also accidentally appear in HTTP logs, error logs, trace observability tools, analytics events, message queues, support emails, screenshots, test datasets, or memory dumps.

Distinguish between **transient password processing** and **plaintext password storage**. The server must receive the password sent by the user over a protected connection (such as HTTPS/TLS) and process that value in memory for verification. What must be avoided is writing it to persistent storage or copying it into unnecessary downstream systems. Encrypting transport with TLS does not automatically make a `password` column in the database safe.

## 2. Why Can One Data Breach Become a Cascading Incident?

Consider an application with 50,000 accounts. An attacker does not need to control the login UI: they only need to read an old backup, exploit a query vulnerability, compromise an administrative account, or obtain a dataset in a testing environment.

If that copy contains **plaintext passwords**, the attacker immediately has identifier–password pairs ready for login attempts. They can access the application, impersonate users, exploit **password reuse** across other services (*credential stuffing*), or locate higher-privileged staff accounts. Passwords are reusable secrets; therefore, exposing one row of data can cause damage across multiple systems.

Even if the application deletes the original table after an incident, backups, logs, and prior exports may still exist. There is no reliable way to "revoke" a password once someone else has read it. When plaintext password exposure is suspected, the system must assess the blast radius and force password resets for affected accounts; merely patching the code to hash going forward is not enough.

Common entry points include:

- **Application or configuration vulnerabilities:** such as SQL injection, overly broad database permissions, or publicly accessible backup buckets.
- **Internal or third-party leaks:** exports for analytics, customer support, monitoring systems, or testing environments seeded with production data.
- **Loss of device or credential control:** compromised admin accounts, or backup files falling into unauthorized hands.
- **Credential sprawl:** users reusing the same password across multiple sites; one compromised service threatens the remaining services.

Therefore, a secure design must assume that **stored data may be read without authorization** at some point. The right defense is to reduce the value an attacker gains from a stolen copy of the data.

## 3. How Does Online Login Differ from Offline Guessing?

There are two very different attack contexts:

| Aspect | Password guessing through the login screen (*online*) | Password guessing from stolen data (*offline*) |
| --- | --- | --- |
| What does the attacker have? | A login interface and a list of passwords to try | Password hashes, salts, and algorithm parameters in a data copy |
| Where does each attempt run? | On the application's servers | On machines controlled by the attacker |
| Direct defenses | Rate limiting, anomaly detection, MFA, appropriate lockouts/delays | Password hashing with unique salts and properly tuned computational cost |
| What the system cannot control | Attackers may attempt to distribute requests | The number of attempts and hardware speed of the attacker once data is stolen |

In an **offline** attack, the attacker picks a candidate password, runs the exact algorithm with the stored salt and parameters, and compares the result against the stolen hash. They can repeat this across huge numbers of candidates **without calling the login API**. Thus, failed-login attempt limits, CAPTCHA, or MFA do not directly slow down hash trials on their hardware. MFA remains very useful for reducing account takeover when a password is guessed, but it does not replace proper password storage.

```mermaid
flowchart TD
    A[Stolen copy of account data] --> B{How are passwords stored?}
    B -->|Plaintext| C[Passwords are readable immediately]
    B -->|Dedicated salted hash| D[Pick a candidate password]
    D --> E[Recompute hash with stored salt and parameters]
    E --> F{Matches stolen hash?}
    F -->|No| D
    F -->|Yes| G[Password guessed]
```

**Password hashing does not make weak passwords unguessable.** It forces the attacker to pay a cost for each attempt. If a user chooses an overly common password, that password can still be found; that is why systems also need reasonable password policies, checks against common or breached passwords, and other defensive layers.

## 4. Why Not Just Encrypt or Call SHA-256 Once?

Four storage methods are frequently confused:

| Storage method | Can the original value be recovered? | When only the database is leaked | Assessment |
| --- | --- | --- | --- |
| **Plaintext**: store the password directly | Yes, readable immediately | Passwords are exposed directly | Unacceptable |
| **Symmetric encryption**: store ciphertext and retain decryption key | Yes, if the key is available | Not immediately readable while the key remains secret; if the key also leaks or the server is compromised, mass decryption is possible | Not a standard choice for password verification |
| **Fast general-purpose hash**: `SHA-256(password)` | No direct decryption operation | Extremely high candidate throughput at low cost; identical passwords produce identical outputs without a salt | Unsuitable for storing passwords |
| **Dedicated password hash**: Argon2id, scrypt, bcrypt, or PBKDF2 with salt and proper configuration | No direct decryption operation | Still guessable, but each attempt consumes more resources and salts make sharing guessing work harder | Appropriate approach |

### Reversible encryption differs from password hashing

Encryption serves data that the application **needs to recover**: for example, a field that must be displayed in plaintext to an authorized user. An authentication system **does not need to know what the old password is**; it only needs to conclude whether the entered password matches the stored record. Consequently, retaining a key to decrypt passwords creates an extra secret to protect and adds mass-exposure risk, without providing any benefit needed for authentication.

The "one-way" property of a hash function **does not mean passwords cannot be guessed**. An attacker can test candidate passwords, hash each value, and compare. The practical difference is that a good password storage algorithm makes guessing **significantly more expensive** than running SHA-256 or MD5 directly.

### Base64, masking with asterisks, and "double hashing" do not solve the problem

`Base64(password)` is merely an easily reversible **encoding**, not a password protection measure. Showing `••••` in the UI only hides characters from someone looking at the screen. Concatenating a few rounds of SHA-256, adding a fixed string, or inventing a "secret" algorithm does not replace a vetted, cost-tunable password hashing library.

## 5. What Do Salt and Computational Cost Change?

A secure system typically stores a record shaped like this (the value below is a **structural illustration**, not a real hash for production use):

```text
id: 42
email: alice@example.test
password_hash: "$argon2id$v=19$m=<memory>,t=<iterations>,p=<parallelism>$<salt>$<hash>"
```

This information allows the library to verify a newly entered password without storing plaintext. The encoded output usually contains the **algorithm name, version or parameters, salt, and hash**; the exact format depends on the library. The system's goal is to store a *password verifier*, not a readable secret.

A **salt** is a random value unique to each password hash generation, usually generated automatically by a reputable library. Two users setting the same password still receive different hashes when their salts differ. Salt prevents directly applying a single precomputed hash table across all users and reduces the effectiveness of attacks that reuse work across multiple accounts. **Salt does not need to be kept secret** and can be stored next to the hash. It does not make a password stronger on its own, nor does it replace a sufficiently slow hashing algorithm.

**Computational cost** (*work factor/cost parameters*) makes each password check consume additional processing time, memory, or both. This imposes a cost on both the legitimate application and the attacker. The system must select parameters based on real performance benchmarks, infrastructure capacity, and expected login load; setting cost too low favors the attacker, while setting it too high can cause bottlenecks or be abused to exhaust server resources.

At a high level, common choices are:

| Algorithm | Characteristics regarding offline guessing risk | Notes when choosing |
| --- | --- | --- |
| **Argon2id** | Configurable memory, time, and parallelism costs; designed to make attacks using specialized hardware expensive | Typically the preferred choice for new systems if well supported by the platform |
| **scrypt** | Uses significant memory per configuration parameters | Strong option when Argon2id cannot yet be used |
| **bcrypt** | Has a work factor and salt; long-established adoption | Must understand the input length limit (typically 72 bytes) and how the library handles that limit |
| **PBKDF2** | Iterates a cryptographic function over many rounds; primarily computation-bound | Can be suitable when specific deployment ecosystems or compliance requirements apply |

No single work factor value fits every system forever. You must benchmark, monitor load, update libraries, and upgrade parameters as hardware power evolves. If the organization has standardization or compliance requirements, check which algorithms and implementations are accepted in that context.

A **pepper** is an optional additional defense layer: a server-side secret stored separately from the database, such as in a secrets manager or HSM. Do not confuse pepper with salt: salt can be public, whereas pepper must be protected like a secret key. A pepper cannot replace salt, password hashing, or sound authentication flow design.

## 6. What Should Registration and Login Flows Look Like?

Minimal conceptual flow:

```mermaid
flowchart LR
    A[User submits password over TLS] --> B[Authentication server]
    B -->|Register / change password| C[Password hasher generates salt and hash]
    C --> D[(Database: hash + parameters + salt)]
    B -->|Login| E[Fetch hash record]
    D --> E
    E --> F[Library verifies against entered password]
    F --> G[Success or failure]
```

**Pseudocode** example, independent of any specific language or API:

```text
register(identifier, password):
    validate_password_against_policy(password)
    password_hash = passwordHasher.hash(password)
    # Trusted library automatically generates random salt and records required parameters.
    database.save(identifier, password_hash)
    # Never write password to logs, analytics, error events, or database.

login(identifier, entered_password):
    record = database.find(identifier)
    valid = record_exists_and_verify_safely(
        record, entered_password, passwordHasher.verify
    )
    if not valid:
        return_generic_message("Invalid credentials")

    if passwordHasher.needsRehash(record.password_hash):
        database.updateHash(identifier, passwordHasher.hash(entered_password))
    create_secure_login_session()
```

In a real implementation, `record_exists_and_verify_safely` must handle library exceptions and minimize information leakage about whether an account exists, including via error messages and timing differences. Use the equivalent `hash`, `verify`, and `needsRehash` APIs of a trusted library rather than assembling or comparing hash strings manually with a custom protocol.

Supporting measures must be applied simultaneously:

1. **Protection in transit:** receive passwords over TLS; never place passwords in URLs, query strings, or locations prone to history logging; avoid storing sensitive data in logs and monitoring tools.
2. **Online login controls:** apply thoughtful attempt rate limiting by account and request source, detect anomalous behavior, and support MFA; never reveal whether an account exists through error messages.
3. **Lifecycle management:** when a user forgets their password, provide a reset workflow using a random, single-use, time-limited token; **never** implement a "resend old password" feature.
4. **Algorithm and parameter upgrades:** store enough metadata to distinguish legacy hashes; after a successful verification, generate a new hash with the current configuration. Accounts that have not logged in for a long time need an appropriate strategy, potentially requiring a password reset.
5. **Incident blast-radius reduction:** control access to DBs and backups, limit production data in test environments, avoid logging passwords, monitor anomalous access, and establish an incident response plan.

## 7. Misconceptions That Easily Lead to Flawed Designs

**"The database already uses disk encryption, so storing plaintext passwords is fine."** Disk encryption helps protect against data exposure if storage media is physically lost. It does not stop an application account, DB query, CSV export, or log with read access from seeing decrypted rows. Password hashing addresses a different layer of risk.

**"We have a 5-failed-attempt limit, so attackers cannot guess passwords."** Attempt limits are valuable for the online flow. If an attacker obtains the hashes, they can run offline trials on their own hardware. Therefore, proper password storage is also required.

**"Hashes are one-way, so leaked data is completely harmless."** One-way means there is no direct decryption function. Attackers can still find passwords by guessing high-probability candidates. Common passwords and overly low hash costs sharply increase risk.

**"Just adding a salt makes SHA-256 enough."** Salt solves duplicate hashes and precomputed lookup tables; it does not turn SHA-256 into a high-cost password storage algorithm. A mechanism such as Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate parameters is needed.

**"To support users, the system has to be able to view old passwords."** Support teams do not need—and should not—know passwords. The right workflow is verifying a password reset request and letting the user create a new password, while controlling reset tokens and active sessions.

**"Once hashed, it never needs upgrading."** Hardware grows faster and libraries evolve. Organizations must have a migration strategy from older configurations to stronger ones, monitor compatibility errors, and avoid forcing users to submit passwords over insecure channels just to "upgrade."

## 8. Practical Scenario: Evaluating a Login Design

Suppose an engineering team proposes three ways to handle the `users` table:

| Option | When an operator accidentally publishes a DB backup | Decision |
| --- | --- | --- |
| A. Store `password` in plaintext, enable TLS and failed-login rate limiting | The backup already contains every password; TLS and attempt limits do not prevent others from reading them | **Reject** |
| B. Store `SHA-256(password)`, without salt | Plaintext is not directly exposed, yet offline guessing can run very fast; identical passwords produce identical hashes | **Reject** |
| C. Store Argon2id hashes with random salts and benchmarked cost; manage logs/backups and secure the login flow | Attackers must guess per record at significant cost; incident response and weak-password assessment are still required | **Prefer** |

If a system currently stores plaintext passwords, stop writing new records in the old way, switch to password hashing implemented via a trusted library, purge unnecessary copies, and audit everywhere plaintext values were received. When there are signs that legacy data was accessed without authorization, treat it as an actual credential compromise: identify affected accounts, invalidate/reset credentials according to risk severity, and notify per the incident response process. Merely converting an existing column into hashes **does not** erase the damage of previously exposed plaintext copies.

## 9. Takeaways for System Design

- **No need to recover old passwords for authentication.** The system only needs to safely compare what the user just entered against the stored password hash.
- **Assume data copies can leak.** Password hashing with unique salts and appropriate computational cost slows offline guessing; it does not guarantee every password is unguessable.
- **Do not conflate protection layers.** TLS protects transit, access controls protect the DB, rate limiting/MFA protect login, and password hashing protects password values when verification data is stolen.
- **Protect the entire lifecycle.** Pick an appropriate algorithm, tune cost via benchmarks, avoid logging sensitive data, use a secure password reset flow, and upgrade hashes over time.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): distinguishes hashing and encryption, salt/pepper, selecting Argon2id, scrypt, bcrypt, PBKDF2, and tuning costs.
- [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): requirements for storing password verifiers as salt + hash resistant to offline guessing, storing parameters to support upgrades, and throttling failed login attempts.
