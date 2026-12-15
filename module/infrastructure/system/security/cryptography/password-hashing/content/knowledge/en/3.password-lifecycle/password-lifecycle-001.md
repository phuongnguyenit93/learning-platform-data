# Password Creation

**Password creation** is the opening step in the lifecycle of a credential: the user chooses or generates a secret, and the application receives that secret and transforms it into a record that can be verified later. The quality of this step directly affects how difficult guessing attacks are, especially if the password database is exposed.

In the **Password Lifecycle** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, the goal does not stop at generating a string with special characters. We need to understand **which passwords are hard to guess**, **how applications should accept and guide password selection**, and **how to turn a new password into a secure hash** using a salt and an algorithm such as Argon2id, scrypt, bcrypt, or PBKDF2. Subsequent steps in the lifecycle include login verification, hash upgrades, password change/reset, and incident response.

## 1. A password is created on two sides

There are two distinct but closely related tasks:

1. **User side:** create a secret that is sufficiently hard to predict, unique to this account, and reliably stored or remembered.
2. **Application side:** receive the secret over a secure channel, apply a sensible policy, generate a random salt, process it with a password KDF, and store a **hash record**, never the plaintext password.

A typical registration flow:

```text
User or password manager
       |
       | Create a new, unique password for the account
       v
Registration form over HTTPS
       |
       | Policy check, common/breached password check
       v
Server generates a random salt using a CSPRNG
       |
       | Password KDF (e.g., Argon2id) + cost parameters
       v
Record {algorithm, version, parameters, salt, hash}
       |
       v
Account database
```

On subsequent logins, the system uses the password provided by the user to **verify** against the stored record. Password hashing differs from general encryption: encryption can be decrypted with the appropriate key, whereas password hashing is designed to check candidates without recovering the original password.

## 2. A "strong" password is one that is hard to guess

Strength comes primarily from **resistance to candidate prediction**, not from visual complexity. Two scenarios usually need to be distinguished:

- **Online guessing:** an attacker attempts to log in through the application. The system can rate-limit requests, detect anomalies, and require additional authentication factors.
- **Offline guessing:** an attacker obtains a stolen salt/hash record and tests candidates on their own infrastructure. Rate limits on the login endpoint **do not apply** to this process. The more expensive the KDF and the harder the password is to guess, the harder it is to find the right candidate.

Strings such as `Password123!`, a relative's name plus birth year, a company name followed by `!`, or a common phrase written without spaces often follow patterns that are tried early. Satisfying "uppercase + lowercase + digit + special character" does not by itself prove that the string is hard to guess.

An effective password needs the following properties:

| Property | Practical meaning |
| --- | --- |
| **Unpredictable by common patterns** | Avoid common password lists, personal information, simple variants, and patterned sequences |
| **Sufficiently long with a good source of randomness** | Increases the number of possible candidates when randomly generated; length alone cannot rescue an easily guessed pattern |
| **Unique to each account** | A password leaked at one service does not automatically unlock accounts at other services |
| **Reliably usable** | Support password managers, paste/autofill, and secure account recovery rather than forcing users to write passwords down in unprotected places |

### Preferred option: password manager-generated passwords

For most accounts, a **reputable password manager** can generate and store a random, unique string for each service. Users can choose passwords of 16–20 characters or longer if the application supports it; the key is that the generator uses a **cryptographically secure random source**, has sufficiently diverse distribution, and the password is not reused. This is a practical recommendation, not a threshold guaranteeing protection against every attack.

An illustrative example of generating a string from an allowed character set in Python:

```python
import secrets
import string

alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
password = "".join(secrets.choice(alphabet) for _ in range(20))

# Store directly in the user's secure password vault.
# Do not print, log, or include real passwords in telemetry.
```

`secrets.choice` draws from a random source suitable for security purposes. The example above illustrates **how to generate**, not a requirement that every system enforce every character class. If a service supports it, users can choose a wider character set or greater length. Password generators should avoid general-purpose pseudorandom number generators intended for simulation, such as Python's `random` module.

### When memorization is needed: randomly chosen passphrases

A **passphrase** is a sequence of multiple words. A passphrase can be easier to type and remember than a long random character string, but a distinction must be made:

- **Words chosen independently and randomly from a sufficiently large word list:** can form a strong secret, provided there are enough words and the source of randomness is trustworthy.
- **Self-invented sentences, quotes, slogans, song lyrics:** often follow linguistic patterns or are publicly known; they are not equivalent to randomly drawn words.

For example, if a word list contains **7,776** words and each selection is uniformly random, six independent selections yield `7,776^6` possibilities. This is an example of evaluating the *generation method*; it does not mean every six-word phrase invented by a user has equivalent unpredictability. Never use a public example passphrase from documentation or UI placeholders as a real password.

### Understanding entropy properly

If each character is chosen **independently and uniformly** from a set of `N` choices, a string of length `L` characters has theoretical entropy:

\[
H = L\log_2(N) \quad \text{bits}
\]

If one word is chosen at random from a list of `W` words at each step, the analogous formula is `H = K × log₂(W)` for `K` selections. Under ideal assumptions, 20 characters chosen independently from a 62-character alphanumeric set have about 119 bits; six independent words from a 7,776-word list have about 78 bits. These values describe the **assumed random selection space**, do not directly measure the entropy of human-chosen passwords, and are not a guarantee of hash-cracking time.

Actual security also depends on the KDF algorithm, cost parameters, how attackers prioritize candidates, and their computing power. Do not conclude "any 20 characters have 119 bits" if the string was created using a predictable pattern.

## 3. Password creation policies should support secure behavior

Both the UI and the backend determine whether users can create good secrets. A policy that merely forces special characters can push users toward predictable variants.

**Do:**

- Allow long passwords and passphrases with spaces; support a generous maximum length (for example, at least 64 characters) and do not silently truncate. Set a reasonable processing limit to prevent extremely large inputs from exhausting resources.
- Prioritize enforcing a **minimum length aligned with authentication policy**, encourage longer strings, and check against common, easily guessed, or known-breached passwords. Exact rules should follow applicable standards, threat models, and deployment requirements.
- Allow pasting, autofill, password managers, and show/hide password toggles; provide password confirmation with a convenient UX when needed.
- Validate using the same rules on both client and server; the backend is the authority that decides acceptance or rejection.
- Clearly communicate the **policy reason** upon rejection, e.g., "This password is too common, please choose another password", without logging or sending the raw password to analytics systems.
- Consider MFA or passkeys/WebAuthn to reduce reliance on passwords, especially for high-risk accounts.

**Avoid:**

- Forcing periodic password rotation on an arbitrary schedule without evidence of compromise or a specific policy requirement; users typically only modify a small part of the string.
- Requiring "must have exactly one digit, one uppercase letter, and one symbol" while still allowing breached strings.
- Setting maximum length limits so short that users cannot use long random strings or passphrases.
- Silently stripping whitespace, lowercasing, or altering the password before hashing. If the system has a Unicode normalization rule, that rule must be intentionally designed, applied consistently, clearly documented/communicated, and not unexpectedly reduce password distinguishability.

For Unicode passwords, it is necessary to understand the difference between **characters, displayed graphemes, and bytes**. Some characters can be represented by multiple code point sequences; policy checks and verification flows must be consistent, avoiding situations where inputs are treated as "the same at registration, different at login". Do not silently truncate strings by byte count.

## 4. From a newly created password to a hash record

When the server receives a new password, **do not store the plaintext password** and do not use a fast hash function like standalone SHA-256 or SHA-512 to store passwords. You must use a **password KDF designed to have computational cost**, paired with a unique salt and appropriate parameters.

### Salts must be generated independently by the system

A salt is a random string from a **CSPRNG**, generated uniquely for each record. A salt does not need to be secret; it is usually stored alongside the hash. With a per-record salt, two accounts using the same password do not produce the same hash record under standard implementations, and attackers cannot easily reuse a single precomputed hash table across all users.

A salt **does not change the intrinsic strength of a password** and does not stop per-candidate guessing against an exposed hash record. Do not use a shared static salt, email, username, or predictable timestamp in place of a random salt. Prefer KDF library APIs that automatically generate and encode the salt in their record format.

### Choosing a KDF while accounting for operational limits

| Algorithm | When to consider | What to watch at password creation |
| --- | --- | --- |
| **Argon2id** | Generally preferred for new systems if the environment supports it | Tune memory, iterations, parallelism, and concurrent request limits; do not use overly weak configurations |
| **scrypt** | Memory-hard option when Argon2id is unavailable or when the system has standardized on scrypt | Must benchmark CPU/RAM load and parameters on real infrastructure |
| **bcrypt** | Common in legacy systems, mature library implementations | Some implementations only use the **first 72 bytes** of the password; must understand library behavior and avoid silent truncation |
| **PBKDF2** | Suitable when specific compatibility or compliance requirements apply | Primarily increases CPU cost; iteration count must be tuned and upgraded over time |

There is no single immutable parameter set suited for every server. Setting costs too low makes offline candidate testing cheaper; setting them too high can cause registration/login latency and make the service vulnerable to overload under heavy traffic. Measure on real hardware under concurrent load, put abuse protections in place, and review periodically.

### Records need enough information for verification and upgrades

A conceptual record:

```text
password_record = {
  algorithm: "argon2id",
  version:  "...",
  params:   {memory_cost, time_cost, parallelism},
  salt:     "<random bytes encoded for storage>",
  hash:     "<derived bytes encoded for storage>"
}
```

This is a **logical model**: libraries typically store those fields in a single formatted hash string. You do not necessarily need to build five separate columns. What matters is that the system can verify accurately using the parameters that created the record, and detect when a record needs to be **rehashed** under a new policy when the user logs in validly.

### Illustrative example of library integration

The pseudocode below separates policy validation, storage, and verification. `hash_password` and `verify_password` must be APIs from a dedicated, configured, and benchmarked KDF library:

```python
def register_account(email, raw_password):
    # Enforce server-side policy, including checking overly common passwords.
    validate_password_policy(raw_password)

    # The KDF library generates a salt via CSPRNG and embeds required metadata.
    encoded_hash = password_kdf.hash_password(raw_password)

    # Store only the hash; never store raw_password in DB, logs, or analytics events.
    users.insert(email=email, password_hash=encoded_hash)
    return registration_success()


def authenticate(email, candidate_password):
    user = users.find_for_auth(email)
    if user is None:
        return generic_auth_failure()

    if not password_kdf.verify_password(user.password_hash,
                                        candidate_password):
        return generic_auth_failure()

    # Abuse controls, MFA, and session issuance per system design.
    if password_kdf.needs_rehash(user.password_hash):
        users.update_password_hash(
            user.id, password_kdf.hash_password(candidate_password)
        )
    return continue_authentication(user)
```

This snippet is a **flow illustration**, not a complete production implementation: real systems must handle library errors, write races during account updates, session control, anti-enumeration responses, rate limiting, and appropriate timing-leak mitigations. Exact APIs and salt/metadata handling depend on the specific library. Creating a hash in the registration function is **not** encryption intended for later decryption.

### A pepper can be added, but does not replace a KDF and salt

If the threat model warrants it, a system may use a **pepper**: a secret managed separately from the database, typically in a KMS/HSM or appropriate secret store, as part of a vetted integration design. A pepper can make a database-only dump harder to exploit, though if the application or pepper store is compromised, that benefit diminishes significantly. Rotating a pepper usually requires a dedicated procedure because the original password cannot be recovered from hashes for bulk rehashing. Do not arbitrarily concatenate salt, pepper, and password into ad-hoc cryptographic constructions.

## 5. Protecting passwords at creation and in transit

Password hashing protects **data at rest**; the password still exists in plaintext while the user enters it and the system receives it. Therefore, at registration time, the following paths must be protected:

| Touchpoint | Risk | Required control |
| --- | --- | --- |
| Registration UI | Spoofed forms, malicious scripts, unsafe copy/paste | HTTPS, appropriate frontend security policies, do not put passwords in URLs, support password managers |
| Network transit | Eavesdropping or tampering | Properly configured and verified TLS, never send passwords over insecure channels |
| Request handling | Debug logs recording request bodies, exceptions containing arguments | Filter/redact sensitive data; never write plaintext to logs, traces, queues, or analytics |
| Storage | Stolen database dump | KDF with appropriate cost, unique per-record salt, DB access controls, infrastructure encryption at rest as needed |
| New accounts | Bots creating large numbers of accounts and exhausting KDF resources | Rate limiting, abuse controls, and proper resource capacity design |

When checking passwords against breached password lists, use a source or solution with **privacy-preserving handling**, avoiding sending the new plaintext password to a third-party service. Avoiding password logging must apply to both successful checks and registration failures.

A long random password can still be compromised if a user enters it into a phishing page. MFA reduces the impact of a stolen password in many cases; passkeys/WebAuthn are designed to resist many types of phishing and can replace passwords in supported systems. These are complementary layers in the authentication flow, not a substitute for secure hash handling while the application still accepts passwords.

## 6. Three scenarios to evaluate choices

**Scenario A — A password that looks "complex" yet is predictable.** A user picks a familiar name, birth year, and `!` at the end. The password has letters, digits, and a symbol, yet sits close to patterns tried early by guessing tools. Fix: use a password manager to generate a new random string, or use a passphrase made of independently and randomly chosen words.

**Scenario B — A strong password that is reused.** A user uses the same random password for email and a forum. If the forum leaks passwords by another route, attackers can try that password directly on the email account; they do not need to crack the email account's hash. Fix: create a different secret for each account, store them in a password manager, and enable MFA whenever possible.

**Scenario C — UI accepts long strings, backend silently truncates.** A user creates a 100-byte password, while the bcrypt version in use actually only considers the first 72 bytes. Two strings sharing the same 72-byte prefix can verify identically in that implementation. Fix: review library behavior and limits, avoid silent truncation, and choose a mechanism compatible with long-password policies. Do not tack on a pre-hash step before bcrypt without explicit design, documentation, and edge-case handling.

These scenarios show that secure passwords require **proper generation practices, user-friendly policies, and correct cryptographic handling**. Any one of the three alone is not enough.

## 7. Checklist when designing password creation

**For users:**

- Is the password randomly generated or a sufficiently strong randomly selected passphrase, not based on personal info or public examples?
- Does each service have a unique password, with a secure storage mechanism and account recovery that does not force reuse?
- Is MFA enabled or a passkey used if the service supports it?

**For implementers:**

- Does the server check length and common/breached passwords, and support paste/autofill without enforcing rules that weaken passwords?
- Is the new password transmitted over TLS, kept out of URLs/logs/analytics, and never stored in plaintext?
- Does the KDF library generate a per-record salt using a CSPRNG, and are algorithm, version, and parameters stored for future verification?
- Have Argon2id/scrypt/bcrypt/PBKDF2 parameters been selected based on algorithm characteristics, benchmarked on infrastructure, and paired with an upgrade plan?
- Is handling defined for Unicode input, large lengths, library byte limits, and consistency between registration and login?
- Are procedures ready for password change, rehash on login, and incident response if hash records are stolen?

## 8. Self-check questions

1. Why is `MatKhau2026!` not necessarily stronger than a random string with fewer character classes but greater length?
2. Why can a salt be stored publicly and still remain useful, and why does a salt not make an easily guessed password hard to guess?
3. What changes between online guessing and offline guessing if the hash table is stolen?
4. What bug can occur in a system that requires letters, digits, and special characters yet silently truncates passwords at 72 bytes?
5. When creating a new account, why must the KDF algorithm and parameters (or a hash string encoding that metadata) be stored?

**Takeaway:** password creation is the process of establishing a **hard-to-guess, unique, and securely manageable** secret, then turning that secret into a **salted hash record with appropriate computational cost**. Password quality and password hashing quality complement each other: a weak password can still be found if hashes leak, while a strong password can still be stolen via phishing, logs, or unprotected login flows. Therefore, password creation must be designed as one link in the entire authentication lifecycle.
