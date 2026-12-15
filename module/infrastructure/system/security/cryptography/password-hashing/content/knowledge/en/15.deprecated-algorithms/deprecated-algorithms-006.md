# Encryption Instead of a KDF

**Encrypting passwords for database storage and decrypting them at login is not an appropriate substitute for a password KDF.** *Encryption* is designed so someone holding the valid key can **recover the plaintext**. Conversely, when an application only needs to check whether a user entered the right password, it typically **does not need to recover the original password**: it can store a derived record using a password KDF with a unique salt and verify candidate passwords at each login.

Within the **Deprecated Algorithms** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, this lesson explains why **"using AES to store passwords"** is a common design mistake, how it differs from direct SHA-256 or dedicated password hashing algorithms, and how to migrate legacy systems. The broader goal is storing and verifying passwords safely against **offline guessing**, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, salting properly, tuning cost, and protecting the login flow.

> **Scope:** here, "password" primarily refers to **user passwords used to authenticate to the application itself**. There are scenarios where a system must retrieve a secret to forward to another service or decrypt data; those may require **authenticated encryption and key management**. That scenario is distinct from storing user login passwords solely for verification.

## 1. Two Different Needs: Verification or Recovery?

Suppose a user creates an account with password `P`. On the next login, the application receives a candidate password `P'`. The application needs to answer the question:

> "Is `P'` a valid password for this account?"

**The application does not need to answer**: "What string is the original password `P` so I can read, display, or send it?"

### Using Encryption to Store Passwords — Do Not Use for Normal Authentication

```text
Registration:
  Password P + Key K --> Encrypt_K(P) --> ciphertext stored in DB

Login:
  ciphertext + Key K --> Decrypt_K(ciphertext) --> P
  Compare P against candidate password P'
```

This scheme creates **a path capable of recovering every original password** for anyone authorized to use the key. Even when the cipher is strong AES-GCM and nonces are handled properly, *decryptability* remains by design.

### Using a Password KDF — Appropriate for Verification

```text
Registration:
  Password P + random salt S + cost parameters C
                |
                v
            Password KDF
                |
                v
  Store {algorithm, params, salt, derived_hash}

Login:
  Candidate password P' + salt/params from record
                |
                v
            Password KDF / verify
                |
                v
  Match/no-match result; never decrypts back to P
```

A password KDF has no **decryption key** turning a password hash back into plaintext. Even so, hashing **is not absolute protection**: if a password is weak, an attacker with a dump of hashes and salts can still test candidates offline. That is why the KDF must carry an **appropriate cost** and users need unique, hard-to-guess passwords.

## 2. Why Is "AES-256 Is Stronger Than a Hash" a Wrong Comparison?

AES-256 is a symmetric encryption algorithm using a **256-bit key**. That describes the AES key size—it **does not mean the user's password gained 256 bits of entropy**, nor does it mean storing passwords with AES is safer than Argon2id.

| Property | Keyed Encryption, e.g., AES-GCM | Password Hashing via KDF, e.g., Argon2id |
| --- | --- | --- |
| Primary goal | Keep data confidential while letting key holders **decrypt** it | Check candidate passwords **without storing recoverable plaintext** |
| Inputs | Plaintext, key, nonce, and mode parameters | Password, salt, and cost parameters |
| Stored output | Ciphertext, nonce, authentication tag, key metadata | Derived hash, salt, algorithm, version, and cost parameters |
| Recovering original password | **Possible**, given the key and valid ciphertext | No decryption operation; only **guess and verify** |
| Key security assumption | Key must remain secret; nonce/mode must be used properly | Unique salt, hard-to-guess password, proper KDF/cost |
| Risk if secret key is compromised | Confidentiality of **all ciphertexts** under that key can be lost | KDF has no such shared decryption key; if a pepper is used, evaluate it separately |
| Cost to test a candidate password | Encryption/decryption is typically designed to be **fast** | KDF is designed to be **deliberately resource-intensive** |

The flaw lies in the **usage model**, not in AES being a weak algorithm. AES-GCM remains a sound authenticated encryption mechanism for many cases **where decryption is needed**. When you only need to check a login password, however, plaintext decryptability creates unnecessary risk and privilege.

**There is no rule that "encryption plus SHA-256 beats Argon2id"** when steps are combined arbitrarily. Identify the actual goal, threat model, allowed operations, and what data must be retained.

## 3. Threat Model: Database Leak vs. Key Leak

Different data breaches cause password storage designs to fail in different ways.

| Incident | If Passwords Are Stored Decryptably | If Passwords Are Stored via KDF with Unique Salt |
| --- | --- | --- |
| **Database leaked only**, encryption key truly isolated and uncompromised | Ciphertext may remain confidential under the cipher's security model and key management; investigate key access paths | Attacker has hashes/salts and can **test candidates offline**, paying the KDF cost per guess |
| **Both database and encryption key leaked** | Adversary can decrypt passwords in that key's scope; impact can occur **en masse** | No shared decryption key to recover plaintext; must still test candidates unless passwords leaked elsewhere |
| **Access to decryption service compromised** even without key export | Can abuse the service to request plaintext decryption where policy/permissions allow | A verification service can also be abused for online guessing; requires limits and monitoring |
| **Login server compromised when user enters password** | Can capture plaintext during processing and hijack sessions | Can likewise capture plaintext during processing and hijack sessions; KDF cannot protect a compromised endpoint |
| **Encryption key leaked without database leak** | Must rotate keys and assess existing or subsequently obtainable ciphertext copies | Standard password hashes do not depend on that encryption key; assess separately if a pepper or auxiliary mechanism is used |
| **Backup containing source code and config keys leaked** | Can expand decryption exposure if backups also hold ciphertexts | Must assess backups holding hashes/salts, secrets, and related permissions |

This **does not** mean a hash dump is harmless. With a password KDF, attackers can still throw powerful hardware and password wordlists at offline guessing. A record with a weak password and overly light KDF parameters can be cracked quickly. **Password hashing limits damage through a different mechanism than encryption**: it removes direct decryption and deliberately increases per-candidate verification cost.

### Why Does a Shared Key Create Broad Blast Radius?

Suppose an application encrypts all passwords using the **same key `K`**. As long as the key is protected and only trusted components can invoke it, the database may prevent attackers from reading passwords. Once `K` is exposed alongside ciphertexts, however, every password in that scope can be **recovered** through normal decryption.

Splitting keys by environment, tenant, or record narrows blast radius, yet **does not change the fact that passwords have a decryption path**. Adding complex key-management infrastructure merely to verify `P'` is not the right default when a password KDF works.

## 4. Fast Encryption Does Not Make a Weak Password Harder to Guess

Symmetric encryption is built to process data efficiently. A password KDF, by contrast, **deliberately spends time and/or memory** so testing large candidate sets becomes expensive.

A common misconception is:

> "If a password is encrypted with AES-256, an attacker has to find the 256-bit AES key, so even a weak password gets 256-bit security."

This argument overlooks two facts:

1. If an adversary gains access to use or recover the **AES key**, they do not brute-force 256 key bits: they **decrypt the stored data**.
2. If the AES key is **derived from a weak password** via a fast transform or predictable seed, attack cost can be bounded by the password space or weak seed, not the AES key length.

For example, a uniformly random 6-digit PIN has only `10^6` candidates (around **19.9 bits of entropy**). Deriving a 256-bit AES key from that PIN does not magically expand `10^6` possibilities into `2^{256}` independent possibilities. When an adversary holds data enabling candidate verification, they can test likely PINs first.

**A password KDF does not increase password entropy**, yet it **raises the cost per attempt**. Unique salts hinder precomputation or reusing work across records; KDFs like Argon2id/scrypt demand extra RAM and compute, while bcrypt/PBKDF2 primarily raise computational cost under each algorithm's model.

## 5. Also Do Not Replace Encryption with a Single Fast Hash

When teams realize AES password storage is misapplied, a hasty fix is switching to `SHA256(password)` or `SHA256(salt || password)`. That eliminates direct decryption, yet still produces **hashes too fast to protect passwords** if an attacker obtains the database.

| Storage Method | Decryptable Back to Plaintext? | Main Issue |
| --- | --- | --- |
| `AES-GCM_Encrypt(K, password)` | Yes, with access to `K` | Bulk password decryption risk if key or decryption access is compromised |
| `SHA256(password)` | No standard decryption | Computes too quickly; unsalted; identical hashes for identical passwords |
| `SHA256(salt || password)` | No standard decryption | Unique salt separates records, yet each candidate guess remains very fast |
| `PBKDF2-HMAC(password, salt, iterations)` | No | Has salt and increases CPU work; requires tuned iteration count |
| `bcrypt(password, salt, cost)` | No | Has salt and cost; many implementations impose a **72-byte input limit** |
| `scrypt(password, salt, N, r, p)` | No | Has memory/compute cost; requires tuning and load control |
| `Argon2id(password, salt, m, t, p)` | No | Tunable memory/compute cost; generally suitable for new systems |

**Argon2id** is usually a strong choice where environment and libraries permit. **scrypt** may fit technical or compatibility requirements. **bcrypt** can be maintained during legacy data migrations, provided its byte limit is understood. **PBKDF2** may be chosen for compliance, compatibility, or platform constraints, with iteration counts reviewed periodically.

No single configuration fits every server. Beyond offline guessing resistance, systems must handle concurrent verifications, resource caps, denial of service, session management, and login latency.

## 6. Password KDF Salts Differ from Encryption Nonces/IVs

Because both password hashing and encryption use "random-looking" values, confusion often arises. **Salts, nonces/IVs, and encryption keys serve different roles.**

| Component | Where Used? | Role | Secret? |
| --- | --- | --- | --- |
| **Salt** | Password KDFs like Argon2id/PBKDF2/scrypt/bcrypt | Separates derivations across records, limits precomputation | No |
| **Nonce/IV** | Encryption modes like AES-GCM | Satisfies uniqueness/format rules of the cipher mode; prevents severe consequences of nonce reuse | No |
| **Encryption key** | AES-GCM or other AEAD | Authorizes encryption/decryption | **Yes** |
| **Pepper** (design-dependent) | Extra layer for password hashing | Increases protection if the DB leaks while the pepper stays secret | **Yes** |

With **AES-GCM**, you must never reuse **the same nonce with the same key**: that can be a severe cryptographic failure compromising confidentiality and authenticity. For salts, the goal is unique random generation per KDF record. These requirements differ; **do not take a `salt` field and assume it works as a safe nonce for any encryption mode**.

Some encryption designs use counter-based or randomly generated nonces depending on protocol and key lifecycle. Conversely, when storing passwords, let a maintained password KDF library **generate a unique random salt** or invoke a CSPRNG through proper APIs.

### Note: AES-CBC, ECB, and AES-GCM Are Not Interchangeable Names

- **ECB** fails to conceal repeated data patterns safely for general data and is never suitable for storing secrets.
- **CBC**, if used, requires proper authentication design, proper IVs, and protection against attacks like padding oracles; never invent custom encryption schemes.
- **GCM** is an authenticated encryption (*AEAD*) mode with strict nonce and key management rules.

Even when using **AEAD properly**, encryption still permits plaintext decryption given the valid key. No AES mode magically converts recoverable login password storage into one-way password hashing.

## 7. Are There Any Cases Where a Password-Like Secret Must Be Encrypted?

**Yes, but you must distinguish purpose.** Not every string labeled "password," "token," or "credential" can be replaced by a non-recoverable hash.

Examples:

1. **Integrating with a legacy third-party system** that requires sending back a password/API credential on every connection. If it cannot be replaced with OAuth, scoped tokens, or other delegation, the app may need to **store a decryptable secret** for outbound use.
2. **Data files encrypted under a passphrase-derived key**: the app needs to derive a key to **decrypt the file**, not to verify a web account login password.
3. **Retrieving an operational secret** that software must present to another system: the secret may belong in a secret manager or as ciphertext under a KMS/HSM-managed key.

In those cases, use **authenticated encryption (AEAD)**, strict key management, least privilege, decryption audit logging, secret rotation/revocation, and retain plaintext in memory only as long as necessary. For third-party integrations, prefer designs that **avoid storing user passwords** whenever the provider supports better auth flows.

**These cases are not a reason to encrypt your own application's login passwords** when the sole goal is checking user-submitted passwords.

### Is "Using PBKDF2 to Derive an AES Key" Different from "Storing a Password Hash"?

Yes. PBKDF2, scrypt, or Argon2id can act as a **KDF deriving an encryption key** from a passphrase in certain designs:

```text
Passphrase + KDF salt + parameters
             |
             v
          Password KDF
             |
             v
         Encryption key
             |
             v
     AEAD_Encrypt(plaintext, nonce, key)
```

Here, the **KDF's purpose is key derivation** to encrypt/decrypt data. To open the file, the user supplies the matching passphrase to re-derive the key. You need a KDF salt, stored parameters, a protocol-compliant independent AEAD nonce, and an authentication tag.

Never interpret this diagram as "encrypt the user's login password itself and store ciphertext for comparison." Using PBKDF2 to derive an AES key also **does not eliminate weak-password risk**: if an attacker obtains the ciphertext, salt, and metadata needed to test guesses, they can check candidates offline at the KDF's per-guess cost.

## 8. Bad vs. Good Account Storage Design Examples

### Anti-Pattern: Database Storing Decryptable Passwords

```python
# PSEUDOCODE - ANTI-PATTERN; DO NOT deploy for password logins.
def register_bad(user_id, password):
    ciphertext = encrypt_with_server_key(password)
    users.store(user_id, ciphertext)

def login_bad(user_id, candidate):
    saved_ciphertext = users.load(user_id)
    actual_password = decrypt_with_server_key(saved_ciphertext)
    return compare(actual_password, candidate)
```

The issue is not just how strong `encrypt_with_server_key` is. If servers or administrators have decryption capability, **many users' original passwords can be recovered**, even though the application only needs a boolean check. The key typically must be deployed to at least one component authorized to use it, creating an extra attack surface.

### Good Example: Storing Hashes via Argon2id with Unique Salts

The Python example below uses `argon2-cffi`. It creates password hashes with **unique random salts**, encodes algorithm/version/parameters into the string, and uses the verification API properly:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

# Illustrative parameters; verify recommendations and benchmark on real infrastructure.
hasher = PasswordHasher(
    type=Type.ID,        # Argon2id
    memory_cost=65536,  # KiB = 64 MiB per hash
    time_cost=3,
    parallelism=1,
)


def create_password_record(password: str) -> str:
    # The library generates a fresh salt for each new record.
    return hasher.hash(password)


def verify_password(candidate: str, encoded_record: str) -> bool:
    try:
        return hasher.verify(encoded_record, candidate)
    except (InvalidHashError, VerificationError):
        return False


record = create_password_record("demo-only-not-a-real-password")
assert verify_password("demo-only-not-a-real-password", record)
assert not verify_password("incorrect-password", record)

# Consider upgrading only after verifying the correct password.
if verify_password("demo-only-not-a-real-password", record):
    if hasher.check_needs_rehash(record):
        new_record = create_password_record(
            "demo-only-not-a-real-password"
        )
        # In a real system: atomic/conditional DB update.
```

**Important notes:**

- `hash()` generates a unique random salt and returns a metadata-rich string; `verify()` reads the salt/parameters from the stored record and **does not generate a new salt to verify**.
- `check_needs_rehash()` detects records needing an upgrade under current policy, yet you must **verify the password first**, then compute the new hash from the valid password.
- Never store passwords in logs, URLs, traces, analytics events, or error records. Sample code uses synthetic data and is not a complete production flow.
- Cost `64 MiB, t=3, p=1` only illustrates configuration syntax; measure latency, CPU, RAM, concurrency, and DoS risk.
- `verify()` does not replace credential stuffing defense, MFA, session controls, reset protection, or anomaly detection.

Unlike the encryption anti-pattern, **the database contains no decryptable password ciphertext**. If leaked, an adversary can still test candidate passwords, but must run the KDF at each record's cost and salt.

## 9. Migrating Legacy Systems: From Password Encryption to Password KDF

When you discover a system encrypting user passwords for verification, do not merely patch a `verify` function. Treat it as a **sensitive authentication data migration** with a threat model and impact-control plan.

### 9.1. Surveying Storage and Where Keys Reside

Document:

- Actual cipher and mode; how nonces/IVs, tags, keys, and key versions are stored.
- Whether passwords are normalized, truncated, or transformed during registration/login.
- Whether encryption keys sit in source code, config files, environment variables, secret managers, KMS/HSM, or are shared across services.
- Besides the primary database, whether backups, test clones, logs, support reports, or ETL pipelines hold ciphertexts/plaintext.
- Whether any evidence indicates **keys or decryption privileges were exposed** alongside the database. If so, handle it as a security incident, not just a refactor.

**Never export plaintext password lists to CSVs, logs, spreadsheets, or analytics tools** for "easy migration." If plaintext must be handled briefly during migration, confine it inside a trusted execution boundary with least privilege, zero logging, and zero intermediate copies.

### 9.2. Choosing Between Core Migration Strategies

| Strategy | How It Works | Conditions and Risks |
| --- | --- | --- |
| **Controlled migration in a trusted environment** | An authorized component decrypts each record and **immediately** computes a new KDF hash with a unique salt; only the new hash is saved | Execute only when decryption workflow and privileges are assessed safe; avoid writing plaintext; manage transactions, auditing, and backups |
| **Gradual migration on valid user login** | During transition, legacy path verifies candidates; if valid, rehashes **the just-submitted password** with new KDF/salt | Not every account logs in; must keep time-bounded legacy support and a reset path for unmigrated accounts |
| **Mandatory password reset** | Avoids continuing to decrypt legacy records to build new hashes; users set new passwords via a secure recovery channel | Preferable when keys/plaintext may be compromised, or legacy storage cannot be trusted; causes operational impact |

**Proactive migration in a trusted environment** is viable only when legitimate plaintext decryption access remains, data-handling permissions exist, and the process risks no new password exposure. Batch decryption is not always mandatory: in severe compromises, **mandatory resets** may be more appropriate.

### 9.3. Gradual Migration Flow

```mermaid
flowchart TD
    A["User logs in"] --> B["Read password record metadata"]
    B --> C{"Record format"}
    C -->|New KDF| D["Verify with stored KDF and salt"]
    C -->|Legacy ciphertext| E["Verify via controlled legacy mechanism"]
    E --> F{"Candidate valid?"}
    F -->|No| G["Generic error response, apply anti-abuse"]
    F -->|Yes| H["Rehash candidate password with Argon2id and new salt"]
    H --> I["Write new record atomically/conditionally"]
    I --> J["Proceed to MFA / session checks"]
    D --> J
```

**Never** re-encrypt ciphertexts under a new AES key and call it migrating to password hashing. That remains decryptable secret storage. Conversely, **never** feed ciphertext directly into Argon2id expecting the new hash to verify user passwords: login input is the original password, not the old ciphertext.

### 9.4. Completing Migration and Retiring the Decryption Path

1. Stop creating decryptable password records on registration or password changes.
2. Track migrated record percentage, failing accounts, dormant accounts, and active legacy mechanisms.
3. Set a deadline to disable the legacy verify/decrypt path; unmigrated users must reset through a secure channel.
4. Revoke unneeded decryption permissions; manage deletion of old ciphertexts in the DB and backup retention per policy. **You cannot revoke** data copies already exfiltrated by an adversary earlier.
5. If signs of key or plaintext exposure exist, evaluate **forced password changes**, session revocation, and incident notifications under applicable policies/regulations.

Post-migration, the system must **no longer offer a "view current password" feature**. The proper forgotten-password feature is a **password reset** after verifying account ownership, not decrypting and emailing old passwords.

## 10. Salts, Peppers, and Key Management After Migration

Stopping ciphertext storage does not mean the server holds zero secrets. Other secrets may still exist: session-signing keys, API tokens, business-data encryption keys, and optional peppers.

### Salt

Salts are **not secret**, and must be freshly generated via **CSPRNG** per password hash. Argon2id, bcrypt, scrypt, and PBKDF2 libraries either generate/store salts automatically or accept them through APIs. Salts ensure records with identical passwords normally yield distinct hashes and cannot share guessing work across salts.

### Pepper

A pepper is an **optional extra secret** that can be integrated into a vetted password hashing scheme. If used, store and manage it **separately from the database**, restrict access, monitor usage, and plan key rotation. A pepper **does not replace** salts/KDFs; if both the pepper and database leak, attackers can again test candidates against the scheme.

Using a **shared AES key** to encrypt passwords does not become "using a pepper" merely by renaming the key. A pepper is an input to protecting a **one-way derived** value, whereas password ciphertext remains decryptable with the corresponding key.

### Purpose-Built Key Management

For data that **genuinely requires decryption**, use a secret manager/KMS/HSM, least privilege, audit logging, and properly configured AEAD. For **login passwords**, use a one-way password KDF and eliminate unnecessary decryption paths. Both policies complement each other but **are not interchangeable**.

## 11. Protecting the Login Flow Remains Mandatory

Moving from encryption to Argon2id reduces fallout if the password database leaks, yet does not protect the entire authentication lifecycle on its own.

| Risk | Does Password KDF Help? | Complementary Controls |
| --- | --- | --- |
| **Offline guessing of leaked hashes** | Raises per-attempt cost; unique salts isolate records | Long random passwords, tuned KDF params, leak prevention |
| **Common/breached passwords** | Each guess costs more, yet likely candidates are tested early | Check common/breached password lists, support password managers |
| **Credential stuffing** | Does not stop plaintext passwords leaked elsewhere from working | Unique passwords per account, MFA/passkeys, anomaly monitoring |
| **Phishing** | Does not stop users from typing passwords on fake pages | Passkeys/WebAuthn, UI protections, education, and spoof detection |
| **Online brute force** | KDF consumes server resources per verify call | Rate limiting, quotas, concurrency caps, anti-bot controls |
| **Plaintext leaks via logs/traces** | No | Never log request bodies with passwords, redaction, log auditing |
| **Session/token theft** | No | Secure cookies/refresh tokens, rotation, and session revocation |
| **Weak password recovery** | No | Single-use short-lived reset tokens, ownership checks, anti-abuse |

**Expensive KDFs** can also be weaponized to exhaust CPU/RAM if attackers flood verification requests. Bound concurrent KDF operations, monitor latency percentiles, and load-test before raising `memory_cost` or iteration counts. Never trade away overall service availability chasing ever-larger parameter numbers.

## 12. Practical Scenario: "Passwords Protected by AES-256"

**Context:** an application advertises "your passwords are encrypted with AES-256," storing `ciphertext` in a `users` table while placing the AES key in environment variables on login servers. At login, code decrypts the ciphertext to compare against the submitted string. One day, operations detects unauthorized access to a database snapshot; it is unclear whether server environment variables were also exposed.

**Analysis Questions:**

1. Can you immediately conclude all plaintext passwords leaked solely because the ciphertext DB was copied?
2. Why is the claim "AES-256" insufficient to show this is appropriate login password storage?
3. If the attacker obtained both the AES key and the DB copy, how does the impact differ from an Argon2id dump with unique salts?
4. If developers replace AES with `SHA256(password)`, has the system properly addressed offline guessing risk?
5. How should data be migrated to Argon2id, and when are password resets needed?

**Analysis:**

- If the DB leaked while the **AES key remained secret**, ciphertexts may still be undecrypted; investigate cipher mode, nonces, key access, backups, and incident scope. There is not enough evidence to assert all passwords leaked immediately.
- The design flaw is **enabling bulk plaintext recovery** when the app only needs true/false verification. AES's strength does not remove that decryption path.
- If the attacker holds both a valid key and ciphertexts, they can decrypt passwords within scope. With Argon2id, salts and hashes offer no equivalent decryption operation; the adversary must guess candidates and pay the per-guess cost.
- `SHA256(password)` is too fast and unsalted; a dedicated password KDF with random salts and tuned parameters is required.
- Operations should preserve evidence, isolate compromised access paths, evaluate key/plaintext exposure risk, and pick **controlled migration**, **rehash on valid login**, or **mandatory reset** based on risk. During migration, never dump plaintext lists to intermediate files, and disable decryption access once complete.

**Desired outcome:** accounts are protected by one-way password hashes with unique salts; the app can verify true/false, upgrade costs when needed, and **has no API to retrieve current passwords**. Accounts at risk of plaintext exposure receive appropriate password-change/session-revocation policies.

## 13. Misconceptions to Avoid

**"AES-256 is stronger than Argon2id because it has 256 bits."** The two algorithms serve different purposes. 256 bits is the AES key length, not password entropy; Argon2id imposes deliberate cost to verify candidates without storing decryptable values.

**"Just keep the AES key on another server and encrypted password storage is optimal."** Separating keys reduces risk for certain DB leaks, yet preserves bulk decryption capability and key-usage governance burden. If the app only needs verification, a password KDF is normally preferable.

**"AES-GCM has an authentication tag, so it also acts as a password hash."** AEAD tags authenticate ciphertext under encryption; plaintext remains **decryptable** with the valid key. It is not a one-way password hash.

**"Using PBKDF2 to derive an AES key means PBKDF2 isn't a password hashing algorithm."** PBKDF2 is a KDF usable for key derivation **or** password verification by design. The usage goal and stored output define the protocol.

**"Salted SHA-256 replaces Argon2id."** Salt reduces work sharing across records, yet standalone SHA-256 remains very fast for guessing. Use a dedicated password KDF with measured, updatable cost.

**"You can feed old AES ciphertext into Argon2id and call migration done."** That does not hash the original password. To verify user-supplied candidates, new records must derive from the **valid original password**.

**"Once rehashed, old dumps are revoked."** Data copies that left the system cannot be recalled. If old keys/plaintext may have leaked, assess password resets and protecting reused accounts.

**"A password KDF stops every form of account takeover."** No. Phishing, credential stuffing, online brute force, malware, recovery bugs, and session theft require separate defensive layers.

## 14. Implementation Checklist and Self-Check Questions

### Password Storage System Checklist

- [ ] Does the app **only need password verification** (never plaintext recovery), and has decryptable storage been eliminated?
- [ ] Is a dedicated password KDF used (preferring Argon2id where suitable), never direct `SHA256(password)`?
- [ ] Does each record have a unique random salt generated by a CSPRNG/library, and does verify use the stored salt?
- [ ] Does metadata capture algorithm, version, salt, and cost to verify legacy data and upgrade over time?
- [ ] Are KDF parameters benchmarked against CPU/RAM, p95/p99, and realistic concurrent verifications?
- [ ] Do systems holding legacy ciphertexts inventory key dependencies, data copies, and a safe migration/rehash/reset plan?
- [ ] Is there no "view password" API, no plaintext exports to CSV/logs, and no passwords sent via email?
- [ ] Does data genuinely needing decryption use AEAD and proper key management, separated from password verification?
- [ ] Are rate limiting, MFA/passkeys, session controls, secure recovery, and breach-response policies active?
- [ ] Is there a plan to disable legacy verification and handle accounts that do not log in during transition?

### Self-Check Questions

1. When a system only needs to verify whether a candidate password is right, why is storing decryptable AES ciphertext an unnecessary privilege?
2. How does a **database-only leak** differ from a **database-plus-AES-key leak**?
3. Why doesn't an AES-256 key give a 6-digit password 256 bits of entropy?
4. Does a password KDF salt serve the same role as an AES-GCM nonce? What can go wrong when reusing a GCM nonce under the same key?
5. Why is `SHA256(salt || password)` still insufficient to replace PBKDF2/Argon2id/scrypt/bcrypt?
6. When does an application genuinely need to store a decryptable secret, and what key protections must accompany it?
7. To migrate AES ciphertexts to Argon2id, can you simply hash the old ciphertexts? When is user verification or password reset required?
8. Why does changing hash storage fail to prevent credential stuffing or phishing?

**Key takeaway:** **decryptable encryption and KDF-based password hashing solve two different problems**. If you only need to verify login passwords, do not store decryptable records that recover plaintext during comparison. Store **one-way password hashes with unique salts, upgradable algorithms/parameters, and tuned cost**, while protecting the login flow, sessions, and account recovery. Use authenticated encryption only when business logic genuinely needs to **recover a secret**, treating key, access, and lifecycle management as inseparable parts of the design.
