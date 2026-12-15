# How Does a Pepper Differ from a Salt?

## 1. Problem Statement: If the Password Hash Database Is Exposed

A login application must verify passwords without storing the original (*plaintext*) password. The standard approach is to use a dedicated **password hashing** algorithm such as Argon2id, scrypt, bcrypt, or PBKDF2, paired with a random salt and cost parameters. However, if an attacker obtains the database, they typically also obtain the salts and hashes to attempt **offline** password guessing (*offline cracking*).

A **pepper** is an additional system-managed secret that can be used alongside password hashing to reduce offline guessing capability when **only the database** is exposed. In contrast, a **salt** is a unique random value per password hash and **is allowed to be public**.

This difference between **public** and **secret**, along with how the two values are generated and managed, determines which types of attacks they defend against.

> **Key takeaway:** A salt prevents reusing guessing effort across multiple records; a pepper forces an attacker who only has the database to also obtain a secret outside the database in order to test candidates, provided it is integrated properly. Neither **replaces** Argon2id or a dedicated KDF, hard-to-guess passwords, and login flow protections.

## 2. What Is a Salt?

A **salt** is a random byte string generated **independently for each password hash creation**. The password hashing algorithm processes the password, salt, and cost parameters to produce verification data.

\[
\text{verifier} = \operatorname{PasswordKDF}(\text{password},\text{salt},\text{cost})
\]

For example, Alice and Bob happen to set the same password, but the system generates two different salts:

~~~text
Alice: KDF("same-password", salt_A, cost) => hash_A
Bob:   KDF("same-password", salt_B, cost) => hash_B

salt_A != salt_B   =>   hash_A usually != hash_B
~~~

A salt provides two prominent benefits:

1. **Reduces the ability to spot duplicate passwords** by comparing hash values across accounts.
2. **Defends against shared precomputed tables**, including rainbow tables: a table computed for Alice's salt cannot be directly reused for Bob's different salt.

A salt **is not a secret**. An Argon2id record typically includes the algorithm name, version, cost, salt, and hash. An attacker who obtains the database knows the salt, yet still must test each candidate against the corresponding salt. That is by design.

Let the password hashing library generate the salt using a cryptographic random generator, typically at least **128 bits** per library design. When a user changes or resets their password, generate a new salt. When **verifying**, reuse the record's stored salt; generating a new salt during verification will produce a mismatching hash.

## 3. What Is a Pepper?

A **pepper** is a **system-side secret value** incorporated into the computation of password verification data. A pepper can be shared across many users, per group/tenant, or per key version depending on the design; it **does not need to be independently random per record like a salt**.

A pepper must be generated from a cryptographic random source and stored in a **different protection boundary from the password hash database**, such as a secret manager, HSM, or access-controlled key management system. Do not store the pepper in the same password hash table, in the same unencrypted backup, in source code, in container images, or in widely distributed configuration files.

In a design using a secret key, you can picture it as:

~~~text
Password + unique salt + cost
             |
             v
         Argon2id
             |
             v
        KDF output  ----> HMAC with secret pepper ----> verifier stored in DB

Secret pepper is fetched from the secret manager.
DB stores only salt, parameters, key ID, and protected verifier.
~~~

**HMAC** (*hash-based message authentication code*) is a message authentication mechanism based on a secret key and a hash function. In this example, the pepper acts as the **HMAC key**. Crucially, the application must not additionally store a hash **unprotected by the pepper** if that value is sufficient for an attacker to verify passwords independently.

A pepper is neither a "second salt" in the sense of replacing a salt, nor a key used to **decrypt** passwords. Password hashing remains a one-way process for creating verification data; the original password is not stored in the database.

## 4. Comparing Salt and Pepper

| Criterion | Salt | Pepper |
| --- | --- | --- |
| **Secret?** | **No**; permitted to be stored publicly next to the hash | **Yes**; must be protected like a secret key |
| **Scope of use** | Unique **per hash creation** | Typically shared per system, group, or key version |
| **Generation source** | Cryptographic random generator | Cryptographic random generator, with enough entropy for a long-term secret |
| **Storage location** | Inside the hash record or metadata in the same DB | Separate from the DB, e.g., secret manager/HSM |
| **Primary function** | Prevents identical hashes and reuse of precomputed tables across records | Increases protection when an attacker only steals the DB without the system secret |
| **If attacker knows the value?** | Can still use the known salt to guess against a single record | If both the pepper and hash are known, the added protection may be lost |
| **Rotation** | Generated fresh on password set/change or rehash | Rotated per key policy or suspected compromise |
| **If value is lost** | Present in the record, so verification normally still works | Without the required pepper, old hashes may become **unverifiable** |
| **Replaces KDF?** | No | No |

Example: a system stores 100,000 accounts with different salts and **one pepper version P1**. An attack that only obtains the DB encounters public salts while lacking P1. However, if an attacker compromises an application authorized to read P1 or can invoke an unrestricted HMAC service, the added protection can degrade significantly.

## 5. Threat Model: What Do Salt and Pepper Defend Against?

A solution must be evaluated according to **what an attacker actually possesses**.

| Scenario | How does salt help? | How does pepper help? | Remaining risk |
| --- | --- | --- | --- |
| **Only a DB copy leaked** containing hashes and salts | Limits shared precomputed tables across records | If the pepper stays secret and records are designed properly, the attacker cannot test candidates normally | Other DB data is still exposed; must assess weak passwords and potential older backups |
| **DB and corresponding pepper leaked** | Still reduces computation reuse across accounts | Added protection from the pepper is lost | Offline guessing remains possible; Argon2id/scrypt/... cost and strong passwords remain critical |
| **Only pepper leaked** | Unchanged | Not enough to derive passwords without account verifiers/salts | Key leak must be handled because the DB could be exposed at another time |
| **Application authorized to use pepper compromised** | Salt does not stop code-execution compromise | Secret manager/HSM may restrict key export but may not block invocation abuse | Vulnerable to API/HMAC oracle attacks or credential theft during processing |
| **Online guessing via login form** | Does not prevent submitting direct guesses | Does not replace attempt limits | Requires rate limiting, MFA, TLS, anomaly detection |

**Common misconception:** An HSM can make it hard to **export** a key, but if a compromised application can still call the HSM to compute HMACs without limits, an attacker can try to use it as a "password testing service." Therefore, invocation permissions, rate limits, auditing, and proper key interface design are essential.

When only the DB is exposed, a properly designed pepper can make offline guessing attacks **impossible to execute independently using only that DB data**. This does not mean every password is completely safe or that password resets are never required after an incident.

## 6. How to Combine a Pepper with Password Hashing?

There are multiple ways to combine a pepper, and they have **different security, compatibility, and operational properties**. Avoid inventing formulas from arbitrary string concatenations.

### 6.1. Protecting the KDF Output with a Keyed HMAC

One design can do the following:

\[
\begin{aligned}
z &= \operatorname{Argon2id}(\text{password},\text{salt},\text{cost}),\\
t &= \operatorname{HMAC}_{\text{SHA-256}}(\text{pepper},z).
\end{aligned}
\]

Here:

- \(z\) is the intermediate output of the password KDF.
- \(t\) is the HMAC tag stored as verification data.
- **Store only \(t\), the salt, KDF parameters, and the pepper version ID**; do not store \(z\) or the full Argon2id string containing the unprotected hash.
- At login, retrieve the correct version of the pepper from the secret store, recompute \(z'\) from the user-submitted password, and compare the HMAC using a constant-time comparison.

~~~mermaid
flowchart TD
    A["User password"] --> B["Argon2id: unique salt + cost"]
    S["Salt and parameters from DB"] --> B
    B --> C["Intermediate KDF output z"]
    P["Secret pepper from secret manager"] --> D["HMAC-SHA-256 with pepper key"]
    C --> D
    D --> E["HMAC tag stored in DB"]
    E --> F["Verify by recomputing + constant-time comparison"]
~~~

**Dangerous mistake:** If the DB stores **both** \(z\) (or the original Argon2id hash string) **and** the HMAC protecting \(z\), an attacker simply uses \(z\) to guess passwords with Argon2id without needing the pepper. In that case, the pepper layer **no longer serves its intended purpose** in a DB-only exposure scenario.

### 6.2. Pepper at the KDF Input

Another design applies a keyed HMAC to the password as a pre-processing step, then passes the result into Argon2id:

\[
u=\operatorname{HMAC}_{\text{SHA-256}}(\text{pepper},\operatorname{UTF8}(\text{password})),
\qquad
\text{verifier}=\operatorname{Argon2id}(u,\text{salt},\text{cost}).
\]

This approach can also prevent an attacker who only has the DB from verifying candidates if the pepper remains secret. However, it raises questions regarding byte formatting, Unicode normalization, algorithm migration, library compatibility, and key management. Do not casually concatenate strings like `pepper + password` and assume it is as secure as a keyed HMAC.

Some low-level Argon2 implementations support a dedicated secret input, but common APIs do not necessarily expose that parameter. **Do not assume** the password hashing API you are using supports a pepper unless the library documentation confirms it.

### 6.3. When Should You Use a Pepper?

A pepper is an **optional** layer. It is useful when the application can reliably manage secrets outside the DB and operate rotation, backup/recovery, and incident response processes. Without the ability to govern secrets and invocation permissions, adding a pepper can introduce the risk of **unverifiable passwords** or an extra dependency in the login path.

First priority is always proper salting and a dedicated password KDF with appropriate cost parameters. A pepper only enhances protection; it does not "fix" a system storing direct MD5/SHA-256 hashes or allowing overly common passwords.

## 7. Python Example: Argon2id Combined with a Pepper Properly

The example below demonstrates **storing an HMAC tag instead of storing an unpeppered KDF output**. The `argon2-cffi` library provides the low-level `hash_secret_raw()` API for byte output; Python's `hmac` uses a secret key and `compare_digest()` to compare tags.

The code receives the pepper via a parameter from a server-side secret management component. **Never hardcode a real pepper**, never send the pepper to the client, and never place it in the DB. The cost configuration in the example is illustrative only: benchmark on real infrastructure.

~~~python
# Install: pip install argon2-cffi
import base64
import binascii
import hashlib
import hmac
import secrets
from argon2.low_level import Type, hash_secret_raw

# Illustrative configuration only; do not apply blindly to all systems.
MEMORY_KIB = 65536   # 64 MiB
TIME_COST = 3
PARALLELISM = 1
SALT_BYTES = 16
RAW_HASH_BYTES = 32


def derive_raw(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=TIME_COST,
        memory_cost=MEMORY_KIB,
        parallelism=PARALLELISM,
        hash_len=RAW_HASH_BYTES,
        type=Type.ID,
    )


def create_record(password: str, pepper: bytes, pepper_id: str) -> dict:
    salt = secrets.token_bytes(SALT_BYTES)
    raw = derive_raw(password, salt)
    tag = hmac.new(pepper, raw, hashlib.sha256).digest()

    # Do not store raw: an attacker with the DB could use raw for offline guessing.
    return {
        "scheme": "argon2id-hmac-sha256-v1",
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "tag_b64": base64.b64encode(tag).decode("ascii"),
        "pepper_id": pepper_id,  # Identifier only, not a secret.
        "m_kib": MEMORY_KIB,
        "t": TIME_COST,
        "p": PARALLELISM,
    }


def verify_record(password: str, record: dict, get_pepper) -> bool:
    # Accept only application-supported formats/costs to prevent arbitrary
    # inputs from forcing excessive server resource usage.
    if record.get("scheme") != "argon2id-hmac-sha256-v1":
        return False
    if (record.get("m_kib"), record.get("t"), record.get("p")) != (
        MEMORY_KIB, TIME_COST, PARALLELISM
    ):
        return False
    try:
        salt = base64.b64decode(record["salt_b64"], validate=True)
        stored_tag = base64.b64decode(record["tag_b64"], validate=True)
        if len(salt) != SALT_BYTES or len(stored_tag) != 32:
            return False
        pepper = get_pepper(record["pepper_id"])  # Secret manager / HSM.
    except (KeyError, ValueError, TypeError, binascii.Error):
        return False
    if pepper is None:
        return False  # Secret infrastructure failures must be reported and monitored separately.

    raw = derive_raw(password, salt)
    expected_tag = hmac.new(pepper, raw, hashlib.sha256).digest()
    return hmac.compare_digest(expected_tag, stored_tag)
~~~

**Application usage:** when creating a password, fetch the active `pepper_id` and corresponding `pepper` from the key manager, then call `create_record()`. At login, read the record from the DB, call `verify_record()` with a server-only callback to retrieve the exact pepper version, and only then check MFA and issue a session.

**Limitations of the example:** The code hardcodes a single Argon2id configuration and does not implement cost upgrade policies, Unicode normalization, multi-version management, full infrastructure error handling, timeouts, abuse prevention, or transactional DB updates. Real applications need a version-controlled record format, support for old configurations on an allowlist, and handling of secret manager permissions/availability. Do not treat failure to fetch the pepper as "wrong password" in operational monitoring; the user may receive a generic message, but the system must record the service failure separately without leaking secrets.

### Why Must Both Cost Configuration and Version Be Validated?

Records contain metadata for future verification, but values like `m_kib` or `t` read from untrusted data must not be trusted unconditionally. An attacker with DB write access could try setting an enormous cost to exhaust memory/CPU. In real systems, the verifier accepts only **allowlisted configurations** per version/algorithm and rejects any out-of-bounds parameters.

## 8. Pepper Lifecycle: Storage, Access Control, and Rotation

Salts can be regenerated upon rehashing. **A pepper is different**: if the secret needed to verify old records is lost, the system may no longer be able to verify those passwords, even if users remember the right password.

A minimal pepper management plan includes:

1. **Key generation:** create the pepper from a cryptographic random source (e.g., at least 256 bits for an HMAC-SHA-256 key); do not use self-invented phrases, service names, or sample environment variable values.
2. **Isolated storage:** use a secret manager, HSM, or key store with strict access control, encryption at rest and in transit, and access monitoring; do not place it in the same access boundary and backup set as the DB.
3. **Least privilege:** only the authentication process needs to use the right pepper version; restrict read/export and key-usage permissions by function, environment, and tenant as appropriate.
4. **Version identifier:** store `pepper_id` in the DB to identify the required key. This ID is not a secret and must not be used in place of the key.
5. **Planned rotation:** generate a new pepper and use it for all new records; retain verification capability for the old version during a controlled transition window.
6. **Auditing and monitoring:** track key access, HMAC/verification call volume, key-not-found errors, and anomalies; never log peppers, passwords, or intermediate data.
7. **Backup/recovery:** ensure a proper, tested, and access-controlled key recovery procedure exists; total loss of an old pepper can force users to reset their passwords.

### Can Rotation Happen Without Knowing the Old Password?

With a design that **stores only an HMAC tag of the KDF output**, changing the pepper **cannot be performed properly for an account from the old tag alone** without the password (or the intermediate KDF output, which should not be stored). This property is part of the protective goal.

Common approach:

- Create key version **P2** as the active key; from then on, all new passwords are protected with P2.
- For accounts still on **P1**, verify using P1 when the user logs in legitimately.
- Immediately after successful verification, create a new record using the **password the user just entered**, a fresh salt, the current cost, and P2; perform a conditional update to avoid overwriting a concurrent password change.
- Retain P1 in the key store during a controlled transition period, then expire it; accounts that do not log in during that period require a **password reset** flow.

~~~mermaid
flowchart TD
    A["Account still has pepper_id = P1"] --> B["User enters password at login"]
    B --> C["Verify using P1 from secret store"]
    C --> D{"Verification succeeded?"}
    D -->|"No"| E["Reject / apply login throttling"]
    D -->|"Yes"| F["Generate new salt, Argon2id + HMAC with P2"]
    F --> G["Update record with version check"]
    G --> H["Next login verifies using P2"]
~~~

If pepper P1 **was leaked alongside a database copy**, merely rotating to P2 **does not eliminate the attacker's ability to guess against the old data** they already hold. You must run incident response, consider forcing password resets, revoke at-risk sessions, fix the leak vector, and notify per policy.

If pepper P1 **is lost** while DB records protected by P1 remain, you cannot recover passwords from the HMAC tag. Do not create a "skip pepper" path so users can log in. Instead, use a secure password recovery/reset flow via independent verification methods.

## 9. How Do Salt, Pepper, and Computational Cost Work Together?

In a secure password hashing system, each factor solves a different problem:

| Factor | Question It Addresses |
| --- | --- |
| **Hard-to-guess password/passphrase** | "Can an attacker's candidate easily match the real secret?" |
| **Random salt, unique per hash** | "Can precomputed hash tables be shared across multiple records?" |
| **Argon2id/scrypt/bcrypt/PBKDF2 and proper cost** | "How many resources does each candidate guess consume?" |
| **Secret pepper, stored separately from DB** | "If only the DB is leaked, does the attacker have enough data to test candidates independently?" |
| **Rate limiting, MFA, and monitoring** | "How do we limit the attacker from testing directly at the login portal?" |
| **Hash upgrades, resets, and session revocation** | "When parameters become weak or secrets leak, how do we invalidate old authentication capability?" |

A pepper **does not increase the entropy of a user-chosen password**. If both the DB and pepper are obtained, an attacker can still try common passwords; at that point, the cost of Argon2id/scrypt/bcrypt/PBKDF2 and the actual unpredictability of the password become the primary barrier.

Conversely, a very long password is no excuse to store `SHA256(password)` directly or use decryptable symmetric encryption for passwords. Password hashing, salts, and lifecycle management remain necessary.

## 10. Common Implementation Mistakes

**"A pepper is each user's secret salt."** Inaccurate. A salt must be unique and stored publicly; a pepper is a secret in a separate protection boundary, typically broader in scope. You can design per-group/per-account keys, but that entails key management overhead and is not the standard definition of a salt.

**"Just add a pepper and drop the salt."** Wrong. Without unique salts, records with the same password can produce identical verification data; reusing precomputed results becomes advantageous if the pepper leaks.

**"We can store both the raw Argon2 hash and its HMAC for convenient lookup."** Dangerous. The raw Argon2 hash allows guessing passwords **without knowing the pepper**, bypassing the secret protection layer.

**"Put the pepper right in the same users table and call it a secret."** Wrong. Someone stealing the DB gets the pepper too, and the separate protection boundary vanishes.

**"A pepper slows down hashing so we don't need to raise the cost."** Wrong. A pepper usually adds only a relatively cheap keyed operation and does not replace the time/memory mechanisms of a password KDF.

**"We can rotate the pepper by computing an HMAC over the old tag."** Does not preserve verification of the original password under the design above. You must reprocess the password after valid verification or require a reset.

**"If an HSM holds the key, a compromised server is completely safe."** Wrong. An attacker with application execution access can still call the key-usage service if permissions are not properly restricted and monitored.

**"Just rotating the pepper after an incident makes leaked passwords safe again."** Wrong. If an attacker holds a copy of the hashes **and** the old key, they can still crack the stolen data. An incident response policy and possibly forced password resets are required.

## 11. Pre-Deployment Design Checklist

- [ ] Generate an independent random salt for **every** password hash using a trusted library.
- [ ] Use a suitable password KDF; prefer Argon2id when feasible, or scrypt/bcrypt/PBKDF2 per system requirements.
- [ ] Benchmark cost parameters on real infrastructure, accounting for concurrent logins and CPU/RAM exhaustion risks.
- [ ] Add a pepper only when a secret store and operational processes can meet the requirements.
- [ ] Pepper is randomly generated with high entropy, protected under least privilege, and **separated from the DB and DB backups**.
- [ ] Do not store an unpeppered hash that can serve as an independent verifier if the goal is resisting DB-only guessing.
- [ ] Explicitly identify the pepper version; restrict accepted algorithms and costs from record metadata.
- [ ] Verify using appropriate cryptographic APIs and constant-time tag comparison; never log passwords, peppers, or intermediate data.
- [ ] Have procedures for pepper rotation, loss, and compromise, including unmigrated records, inactive accounts, and password resets.
- [ ] Protect online login flows with TLS, rate limiting, MFA, and anomaly detection.
- [ ] If a combined DB+pepper breach occurs, treat old hashes as crackable and trigger appropriate incident response.

## 12. Self-Check Questions

1. **How do salt and pepper fundamentally differ?** A salt is public, random, and unique per hash; a pepper is a system secret managed separately from the DB.
2. **Why doesn't a salt need to be secret?** Its purpose is to give each record a distinct computation, preventing reuse of precomputed results; an attacker knowing the salt still has to test each candidate.
3. **Why does storing both the Argon2 raw hash and the HMAC tag defeat the pepper against a DB leak?** Because an attacker can use the raw hash to verify guessed passwords without needing the HMAC key.
4. **If an attacker has both the database and the pepper, is Argon2id still needed?** Yes. KDF cost and password unpredictability become critical layers of defense.
5. **How do you rotate a pepper for accounts that haven't logged in again?** Keep the old version during a controlled transition window or require a password reset; you cannot regenerate a new tag from the old tag without the required input data.
6. **If a pepper is completely lost, should you bypass the pepper layer to verify?** No. Use a secure recovery workflow; bypassing breaks the protection model.
7. **Why are MFA and rate limiting still needed even with a pepper?** Because a pepper primarily mitigates damage in a DB leak scenario and does not stop direct attempts against the login endpoint.

**Remember:** A **salt** is **random, per-hash, and does not need to be hidden**; a **pepper** is an **additional secret managed by the system and stored separately from the database**. Properly combining both with a password KDF, appropriate cost, and key management processes can reduce damage from password hash leaks, but does not eliminate the need for strong passwords, login protection, and incident response.
