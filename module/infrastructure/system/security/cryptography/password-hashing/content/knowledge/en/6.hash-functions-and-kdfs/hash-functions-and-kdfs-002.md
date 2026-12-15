# Key Derivation Functions

An application wants to verify login passwords, a backup tool wants to derive an encryption key from a passphrase, and a security protocol wants to derive separate keys for encryption and authentication from a single initial secret. All three involve a **key derivation function (KDF)**, yet they cannot share the same algorithm and configuration without examining the **input source** and **output purpose**.

This lesson sits in the **Hash Functions and KDFs** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module focuses on storing and verifying passwords securely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salting, cost tuning, hash upgrades, and login flow protection. Building on that foundation, this lesson explains what a KDF is, when to use a **password-based KDF**, when to use **HKDF**, and how to protect derived keys.

## 1. What Problem Does a KDF Solve?

A **KDF** is a cryptographic function or process that takes an **input secret** (*input keying material*, IKM) and associated parameters to produce one or more **output keys** suited for their intended use. Given the same inputs and parameters, a standard KDF generally produces the same result; thanks to this determinism, a system can recompute the key when needed without storing the derived key in plaintext.

However, "KDF" names a **family of problems**. The two most important scenarios are:

1. **The input is a human-chosen password.** Passwords can have low entropy and be easy to guess. You need a **password-based KDF** or password hasher with sufficiently high computational cost, such as Argon2id, scrypt, or PBKDF2.
2. **The input is a high-entropy cryptographic key or secret.** For example, a shared secret from a key exchange. The system needs to extract and derive purpose-separated subkeys. **HKDF** is the typical tool; it is designed for a different problem than stretching weak passwords.

A KDF does not by itself turn a predictable input into a genuinely high-entropy secret. For instance, deriving 32 bytes from the password `123456` does not make the original password a 256-bit secret: an attacker can still try candidates, derive the corresponding key, and check the result if they hold the relevant data.

### "Hash" and "KDF" Are Not Two Names for the Same Operation

| Mechanism | Typical Purpose | Notable Characteristics |
| --- | --- | --- |
| **Fast cryptographic hash** (SHA-256, SHA-512) | Produce digests for integrity checks, act as primitives in other cryptographic constructions | Designed to compute quickly; unsuitable for storing passwords via `SHA-256(password)` |
| **Password hasher** (e.g., Argon2id in verifier format) | Store a password verification value without storing plaintext | Combines salt, cost parameters, and hash output; typically returns a self-describing string for login verification |
| **Password-based KDF** (raw-byte Argon2id, scrypt, PBKDF2) | Derive keys from passwords while making each guess expensive | Takes password, salt, cost, and output key length; can be used to produce encryption keys |
| **HKDF** | Derive purpose-specific subkeys from suitable, typically high-entropy IKM | Uses HMAC with *extract* and *expand* steps; does not replace a password-based KDF |
| **Authenticated encryption** (e.g., AES-GCM) | Provide data confidentiality and integrity with an existing key | Requires a suitable key and proper nonce rules; does not itself stretch passwords |

**Distinguishing terminology:** Argon2id can be used to create a password verifier and can also serve as a KDF outputting raw key bytes. By contrast, **bcrypt** is typically a password hashing mechanism; you should not extract the bcrypt string (containing salt, cost, and hash) as an AES key. Some ecosystems provide a separate `bcrypt_pbkdf`, but that is a distinct interface from calling `bcrypt.hash(password)` for login verification.

## 2. Two Distinct Key Derivation Flows

```mermaid
flowchart TD
    A[Input secret] --> B{Nature of input?}
    B -->|User password, guessable| C[Password-based KDF: Argon2id / scrypt / PBKDF2]
    C --> D[Derived key or password verifier]
    B -->|High-entropy IKM| E[HKDF Extract + Expand]
    E --> F[Subkeys separated by application and context]
    D --> G[Application: encryption or verification]
    F --> H[Application: encryption / MAC / protocol]
```

To make the right decision, ask three questions before choosing a library:

- **Can the input be guessed via dictionary attacks?** If yes, you need password hashing or a password-based KDF with appropriate cost; HKDF alone is insufficient.
- **What will the output be used for?** Storing a login verifier differs from obtaining a raw 256-bit key for AES-256-GCM.
- **How must keys be regenerated, rotated, or revoked later?** Salt, algorithm version, parameters, password encoding, and purpose identifiers must be managed consistently.

## 3. Structure of a Password-Based KDF

A password-based KDF can be represented conceptually as:

```text
derived_key = KDF(
    password_bytes,
    salt,
    cost_parameters,
    output_length,
    algorithm_version
)
```

Where:

| Input / Attribute | Role | How Should It Be Stored or Protected? |
| --- | --- | --- |
| **Password bytes** | Initial secret; typically UTF-8 encoding of the user password | Never write to DB, logs, URLs, or telemetry; handle transiently |
| **Salt** | Unique random value per derivation/context so identical passwords yield different outputs | **Does not need to be secret**; store alongside metadata and generate with a CSPRNG |
| **Cost parameters** | CPU/time cost, memory, parallelism, or iteration count | Not secret; must be stored to re-derive and tune later |
| **Output length** | Number of key bytes needed for the use case, e.g., 32 bytes for an AES-256 key | Matches the requirements of the key-consuming algorithm |
| **Algorithm/version** | Computation method and compatible version when re-deriving the key | Record explicitly; do not infer from output length or patterns |
| **Derived key** | Key generated from the password and the parameters above | **Secret**; never log and never store in plaintext alongside encrypted data |

If the salt and parameters remain unchanged, the same password and algorithm version re-derive the **same key**. Changing the salt, parameters, or password generally changes the output. For data already encrypted with an old key, this means the system must have a strategy to **decrypt with the old key and re-encrypt or re-wrap the data key** when changing passwords or configuration, rather than simply updating a metadata field.

### Salts Must Be Random and Context-Specific

For a new application, a random salt of, say, **16 bytes (128 bits)** is a common practical choice; let a reputable library generate the salt when it supports doing so. Two users choosing the same password with distinct salts receive different outputs. Salts reduce the effectiveness of precomputed lookup tables and reusing a single computation across multiple records.

A salt **does not make a password inherently harder to guess**. When an attacker obtains a record, they typically know both the salt and parameters because those are required for verification. If a password is weak, the attacker can still guess offline, though they must compute against the corresponding salt and cost.

Do not use an email address, username, predictable timestamp, or a single shared constant across all accounts as a "random salt." A file encryption system can use a different salt per file or key-creation event; when doing so, the salt must be stored with the file so the key can be re-derived later.

### Cost Is Both a Security and Operational Parameter

Higher cost forces **each password candidate** to consume more resources. It also makes legitimate logins, file unlocks, or password resets slower and more memory-intensive.

- **Argon2id:** has memory, iteration count, and parallelism parameters.
- **scrypt:** has parameters controlling memory and computational cost, commonly denoted `N`, `r`, `p`.
- **PBKDF2:** the iteration count of a PRF such as HMAC-SHA-256 is the primary parameter; mainly raises computational cost.
- **bcrypt:** has an exponential (power-of-two) cost factor for password hashing; note the typical input limit of **72 bytes**, depending on the library.

There is no universal "best" parameter set for every server. You must measure on real infrastructure, considering concurrent login volume, denial-of-service risk, container memory limits, acceptable latency, and future upgradeability. Never carry parameters from a learning example straight into production without benchmarking.

## 4. Common KDFs and Password Hashing Algorithms

| Algorithm | Used Directly for Passwords? | Slowdown / Key-Separation Mechanism | Appropriate Use Cases |
| --- | --- | --- | --- |
| **Argon2id** | Yes | Combines memory and computation; configurable time, memory, and parallelism | Usually preferred for password verifiers and password key derivation in new systems when supported |
| **scrypt** | Yes | Configurable memory and computational requirements | Password KDF when Argon2id is unavailable or the ecosystem already has strong scrypt support |
| **PBKDF2-HMAC-SHA-256** | Yes | Repeats a PRF many times; cost is primarily computational | Compatibility, long-lived deployments, or specific standardization/compliance requirements |
| **bcrypt** | Yes, primarily for password hashing | Cost factor and salt; has an input byte limit | Verifying passwords in systems using bcrypt; do not use the hash string as an encryption key |
| **HKDF-SHA-256** | **Should not be used alone to stretch weak passwords** | Extracts and expands from IKM using HMAC; uses `info` for context separation | Deriving subkeys from high-entropy secrets or suitable keying material |
| **SHA-256(password)** | **No** | Very fast; no salt or work factor when used directly | Neither a password storage mechanism nor an offline-guessing-resistant KDF |

A few implementation notes:

**Argon2id** is a hybrid variant combining properties of Argon2i and Argon2d to balance defense against attacks involving memory access and parallel hardware. Do not implement the Argon2 core yourself or invent an "equivalent variant"; use a maintained library and the appropriate interface for password hashing or raw key derivation.

**scrypt** aims to make guessing memory-intensive; if configured too low, its defensive advantage diminishes. The parameters `N`, `r`, and `p` have specific meanings and cannot be compared directly to PBKDF2 iteration counts.

**PBKDF2** relies on a PRF, commonly HMAC. It is widely standardized and deployed; however, purely computational cost can favor specialized hardware compared to a memory-hard KDF, depending on configuration and context. Even so, PBKDF2 remains relevant in environments with specific compatibility or compliance/validation requirements.

**bcrypt** remains valuable in existing authentication systems when configured properly. However, a bcrypt verifier string is not a general-purpose API for generating AES keys. For long or Unicode passwords, explicitly define the byte conversion and library input limits; strictly avoid silently truncating passwords.

## 5. HKDF: Deriving Subkeys from High-Entropy Secrets

**HKDF** (HMAC-based Extract-and-Expand Key Derivation Function, RFC 5869) structures key derivation into two stages:

1. **Extract:** takes the IKM and an optional salt to produce a *pseudorandom key* (PRK).
2. **Expand:** uses the PRK, desired output byte length, and the `info` field to generate the required keying material.

```text
PRK       = HKDF-Extract(salt, IKM)
key_enc   = HKDF-Expand(PRK, info="my-app/v1/encryption", L=32)
key_mac   = HKDF-Expand(PRK, info="my-app/v1/authentication", L=32)
```

`info` serves as **domain separation**. From the same root secret, distinct keys can be derived for different purposes using unambiguous, versioned, context-specific labels. Do not arbitrarily reuse the same key across encryption, HMAC, token signing, and independent components.

**HKDF is not a password hasher.** It is optimized for cases where the IKM already has adequate entropy and has no work factor designed to impede bulk guessing of weak passwords. If you feed `HKDF(password)` directly into a stored verifier or data encryption, an attacker with the record can guess rapidly. For password inputs, apply a suitable Argon2id, scrypt, or PBKDF2 **first**; if multiple subkeys are needed, HKDF can be chained on the derived keying material, accompanied by clear architectural review and key management.

Note that HKDF also **does not create new entropy** out of a weak password even after a password KDF. Combining HKDF separates key usage; resistance to password guessing still depends primarily on the original password and the cost of the password KDF.

## 6. Password KDFs and Password Verifiers: Same Family, Two Goals

In login authentication, we usually only need to answer **"Is the submitted password correct?"** A password hashing library can generate a self-describing verifier, for example:

```text
$argon2id$v=19$m=<memory>,t=<iterations>,p=<parallelism>$<salt>$<hash>
```

The illustrative string contains the algorithm name, version, parameters, salt, and hash. This is **not a decryptable password**. Typical flow:

```mermaid
flowchart LR
    P[User-submitted password] --> H[Password hasher]
    H --> V[Verifier: algorithm + cost + salt + hash]
    V --> DB[(Database)]
    IN[Password on subsequent login] --> VERIFY[verify API]
    DB --> VERIFY
    VERIFY --> RESULT{Valid?}
    RESULT -->|Yes| LOGIN[Establish secure session]
    RESULT -->|No| DENY[Reject with generic error]
```

For login applications, prefer high-level APIs such as `hash(password)`, `verify(verifier, password)`, and `needsRehash(verifier)`. They handle salts, formatting, parameters, and upgrades. Do not manually compare digest strings in an error-prone way or build your own authentication protocol when the library already provides an appropriate API.

Conversely, a **password-based file encryption** tool needs **secret key bytes** for an authenticated encryption algorithm such as AES-GCM. In that case, use a password KDF API that produces keying material of the requested length, while protecting transient keys in memory, handling nonces properly, and storing sufficient metadata to reopen the file.

| Requirement | Recommended Approach | What to Store |
| --- | --- | --- |
| Login password verification | Password hasher such as verifier-mode Argon2id | Verifier with salt, cost, version; **never store plaintext passwords** |
| Derive encryption key from password to unlock files | Password KDF producing raw key, then AEAD | KDF name/version, salt, cost, AEAD parameters, nonce, ciphertext, and tag |
| Generate subkeys for multiple functions from one key secret | HKDF with purpose-specific `info` | Context/version needed for derivation; never expose the root secret |

Specifically, encrypting data with a password-derived key creates an **offline guessing target**: anyone holding the ciphertext and associated parameters can test a password candidate and check whether decryption succeeds via the authentication tag. Salts and slow KDFs reduce guessing speed, but do not make weak passwords unconditionally safe.

## 7. Practical Example: Deriving an Encryption Key with Argon2id

The following Python example illustrates step by step: generating a random salt, using Argon2id to derive a 32-byte key, using **AES-256-GCM** to encrypt content, and storing metadata to re-derive the key. The example uses the `argon2-cffi` and `cryptography` libraries; it is solely for learning principles and is not a complete production file format or key management system.

```python
import json
import secrets

from argon2.low_level import Type, hash_secret_raw
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# argon2-cffi memory_cost unit is KiB: 65,536 KiB = 64 MiB.
# This is an illustrative configuration; benchmark before real deployment.
PARAMS = {"time_cost": 3, "memory_cost": 65536, "parallelism": 1}


def derive_key(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=PARAMS["time_cost"],
        memory_cost=PARAMS["memory_cost"],
        parallelism=PARAMS["parallelism"],
        hash_len=32,
        type=Type.ID,  # Argon2id
        version=19,     # Pin the algorithm version
    )


def header_bytes(header: dict) -> bytes:
    # Deterministic representation so AES-GCM authenticates the metadata as well.
    return json.dumps(
        header, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def encrypt_note(password: str, plaintext: bytes) -> dict:
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    header = {
        "format": 1,
        "kdf": "argon2id",
        "argon2_version": 19,
        "params": PARAMS.copy(),
        "cipher": "AES-256-GCM",
        "salt": salt.hex(),
        "nonce": nonce.hex(),
    }

    key = derive_key(password, salt)
    ciphertext_with_tag = AESGCM(key).encrypt(
        nonce, plaintext, header_bytes(header)
    )
    return {**header, "ciphertext": ciphertext_with_tag.hex()}


def decrypt_note(password: str, record: dict) -> bytes:
    fields = ("format", "kdf", "argon2_version", "params", "cipher", "salt", "nonce")
    header = {name: record[name] for name in fields}
    # Only accept versions and costs evaluated by the application.
    # Real implementations need a version parser with resource bounds.
    if (header["format"] != 1 or header["kdf"] != "argon2id"
            or header["argon2_version"] != 19
            or header["cipher"] != "AES-256-GCM"
            or header["params"] != PARAMS):
        raise ValueError("Unsupported encryption format or KDF params")

    salt = bytes.fromhex(header["salt"])
    nonce = bytes.fromhex(header["nonce"])
    if len(salt) != 16 or len(nonce) != 12:
        raise ValueError("Invalid salt or nonce length")

    key = derive_key(password, salt)
    return AESGCM(key).decrypt(
        nonce, bytes.fromhex(record["ciphertext"]), header_bytes(header)
    )
```

With the same password, salt, and configuration, `derive_key` reproduces the exact 32-byte key for decryption. Each newly created record uses a fresh salt and nonce; encrypting with AEAD detects tampering in either the ciphertext or the header. If the wrong password is entered or data is modified, AES-GCM decryption fails tag authentication (typically raising an exception such as `InvalidTag`). The application should handle errors appropriately without leaking sensitive details.

This example hardcodes `PARAMS` for **format 1**, so it can only read records with that exact configuration. To support multiple versions, you need explicit decryption branches keyed by metadata with **bounds on valid parameters**, after which you can decrypt with the old configuration and re-encrypt with the new one. Never pass untrusted parameters from a file directly into a KDF: an excessively large memory value can exhaust application resources. Production systems also require data size limits, error handling, safe file storage, versioning, and key rotation workflows.

**Do not put this code on a login server as a replacement for a high-level password hasher.** Login verification requires a verifier; this use case requires an encryption key, and the two lifecycles are different.

### What Happens When a User Changes Their Password?

Suppose a file was encrypted with `key_old = Argon2id(password_old, salt_old, params_old)`. After the user changes to a new password, you cannot simply overwrite the account's `password_hash` or replace the salt string in the file header and expect the file to decrypt with the new password.

There are two design approaches:

1. **Re-encryption:** while the old password/key is still accessible, decrypt the file and re-encrypt it with a key derived from the new password, a new salt, and the new configuration.
2. **Envelope encryption:** generate a random **data encryption key (DEK)** to encrypt the data; use the password-derived key as a **key-encryption key (KEK)** to wrap the DEK. On password change, once the DEK is unwrapped with the old KEK, it can be re-wrapped with the new KEK without re-encrypting large data volumes.

Envelope encryption simplifies lifecycle management, but requires proper authentication, protection of wrapped keys, nonce handling, and suitable algorithms. It does not solve data recovery if the user loses their old password and the system has no independent recovery mechanism.

## 8. Assessing Offline Guessing Threats

An actor holding a **password verifier** or ciphertext encrypted with a password-derived key can pick a candidate, run the KDF with the salt and parameters taken from the record, and check whether the candidate matches or decrypts cleanly. In an offline context, the attacker uses their own hardware; API login rate limits **do not directly slow down** those attempts.

Therefore, separate the following concerns:

- **Password strength:** unpredictability of the password generation source and actual user selection distribution.
- **KDF cost:** time, memory, and parallelism paid per trial on the relevant hardware.
- **Exposure scope:** how many verifiers/ciphertexts and salts were leaked, and whether a pepper or other secrets were also exposed.
- **Post-compromise defenses:** MFA, login monitoring, session revocation, recovery flows, and anomaly alerting.

A quantitative illustration purely to understand the relationship: if **one processing thread** takes an average of 200 ms per trial, one million candidates require roughly `1,000,000 × 0.2 = 200,000 seconds`, or **55.6 hours sequentially**. Do not treat this number as a real-world cracking time prediction: specialized hardware, parallel execution, memory constraints, and guess ordering can yield very different results, and common passwords may appear among the very first tries.

Well-designed verifier storage also enables **algorithm/cost migration**. For example, after successful verification against a legacy hash, the system checks `needsRehash` and generates a new hash with a fresh salt and current parameters. For encrypted files, KDF migration requires key-management approaches like those above rather than merely updating metadata.

## 9. Common Mistakes and Fixes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Using `SHA-256(password)` as an encryption key or password verifier | Very fast offline guessing; lacks salt and dedicated cost | Use a suitable password KDF, a unique salt, and measured cost settings |
| Using `HKDF(password)` instead of Argon2id because the output is 32 bytes | HKDF has no cost-stretching mechanism for weak passwords | Use a password KDF first; add HKDF only when subkey derivation is needed |
| Using the same constant salt for all accounts | Identical inputs yield identical outputs, aiding shared guessing work | Generate a unique random salt per verifier/context |
| Hiding the algorithm or salt as the sole secret | Relies on "security by obscurity"; records can reveal the configuration | Use vetted algorithms; store parameters transparently, protect passwords and any pepper |
| Using a bcrypt verifier string as an AES key | String is formatted for verification, not raw keying material with suitable semantics | Use a documented raw-key KDF API designed for key generation |
| Assuming a 256-bit output has 256 bits of entropy | Overestimates the unpredictability of weak passwords | Assess input distribution, password generation, cost, and attack scenarios |
| Updating only the salt/cost of an encrypted file on password change | Unable to re-derive the old key, causing decryption failure | Decrypt and re-encrypt, or re-wrap the DEK with the new KEK |
| Accepting unbounded KDF parameters from a file/token | Can be abused to exhaust CPU/memory | Validate format, version, and resource bounds before executing the KDF |
| Treating rate limiting as a substitute for password hashing | Offline attacks bypass the login API | Combine rate limiting, MFA, password hashers, and data protection |

## 10. Thought Exercises and Design Checks

**Scenario A:** A service needs to store user password verifiers. The development team proposes `HKDF-SHA256(password, salt)` because it outputs 32 bytes. **Assessment:** Inappropriate. HKDF does not make bulk testing of weak passwords resource-intensive the way a password KDF does. Use Argon2id/scrypt/PBKDF2 or a dedicated password hasher with appropriate salt and cost, preferring verify/rehash APIs.

**Scenario B:** An app encrypts notes using the user's password. After raising Argon2id parameters, old notes fail to decrypt. **Root cause:** With the same password and salt, **different cost parameters generally yield a different key**. You must store the original configuration, decrypt under the old parameters, and perform a controlled data/key migration.

**Scenario C:** A protocol has a random 32-byte session key and needs two independent keys for two purposes. **Solution:** Use HKDF with distinct `info` labels such as `app/v1/encryption` and `app/v1/authentication`; keep the IKM secret and do not reuse the same key across arbitrary purposes.

**Scenario D:** An operations staff member obtains a DB backup containing Argon2id verifiers, salts, and parameters, but has no server access. **Assessment:** Offline password guessing risk still exists. Salts are not secret; the KDF only makes each trial resource-intensive. Enforce access controls to limit verifier exposure, set appropriate costs, run incident response, and protect logins with MFA.

**Scenario E:** An app accepts Unicode passwords, uses bcrypt, and silently truncates inputs at 72 bytes without informing users. **Assessment:** Long strings can become indistinguishable beyond the truncation point, depending on the library. Avoid silent truncation, understand byte limits, and choose an appropriate algorithm and input policy.

## 11. Key Principles to Remember

- **KDFs derive keys from an initial secret; choose the KDF based on the nature of the secret source.** Human-chosen passwords differ from random cryptographic keys.
- **For passwords, use a password-based KDF or password hasher** with a salt, suitable cost parameters, and a maintained library. Argon2id is typically preferred when deployment conditions allow; scrypt and PBKDF2 have their own use cases.
- **For high-entropy secrets requiring subkey separation, use HKDF** with clear context labels. HKDF alone is not a defense against offline password guessing.
- **A long output key does not increase the entropy of a weak password.** Salts impede shared guessing work; work factors make each trial resource-intensive; a pepper is an extra layer if managed separately.
- **Login verification and data encryption have different lifecycles.** Verifiers can be rehashed after successful login; encrypted data requires re-deriving the old key to decrypt before migrating.
- **Store complete metadata and validate input parameters.** This is required to re-derive keys, upgrade safely, and prevent resource-exhaustion abuse.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): choosing Argon2id, scrypt, bcrypt, PBKDF2; salts, peppers, cost, and upgrades.
- [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106): Argon2 design, variants, and parameters.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869): two-step extract/expand and the role of `info`.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt structure and parameters.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2 and password-based key derivation.
