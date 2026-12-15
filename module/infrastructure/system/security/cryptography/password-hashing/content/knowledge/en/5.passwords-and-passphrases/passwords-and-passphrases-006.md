# Password manager

A **password manager** is a tool that generates, stores, organizes, and fills login credentials instead of requiring users to memorize numerous individual passwords. When used properly, it gives every account a **long, random, and unique** password, reducing the risk of password guessing and password reuse after a data breach.

In the **Passwords and passphrases** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, a password manager bridges the creation of unpredictable secrets and password storage/verification mechanisms. Users can generate strong passwords for each service; the server side must still **store hashes**, generate salts, and tune costs with Argon2id, bcrypt, scrypt, or PBKDF2. The password manager itself must typically protect a **vault that can be unlocked and read back**, so it relies on data encryption and key management. These two problems must be kept clearly distinct.

## 1. Why is a password manager needed?

A person with dozens of accounts typically faces three poor options: reusing one password, inventing memorable variants like `TenToi@2026`, or writing passwords down in insecure places. If one website leaks passwords, attackers can test those username/password pairs on other services (*credential stuffing*). If passwords follow predictable structures, attackers can also try them early in offline guessing lists.

A password manager changes this habit. The user only needs to memorize a **master password** (*master password/master passphrase*) or use a trusted unlock mechanism per the product's design; individual passwords can be randomly generated and kept inside the **vault**.

| Need | Tool support | What the user still needs to do |
| --- | --- | --- |
| Generate strong secrets | Generates long, random strings from a secure random source | Choose adequate length; do not modify with predictable patterns |
| Avoid password reuse | Stores per-account entries, flags duplicates | Replace old passwords reused across multiple sites |
| Reduce manual typing | Fills credentials matched to the website/app | Verify domain names and watch out for phishing |
| Sync | Transfers the encrypted vault across devices, depending on product | Protect the sync account, devices, and recovery flow |
| Identify risk | Some products warn on weak, duplicate, or potentially breached passwords | Review alerts and rotate at-risk passwords |
| Team sharing | Some products support access permissions and secure sharing | Restrict recipients and revoke access promptly |

A password manager **does not automatically fix** weak hashing algorithms on a service's servers and **does not automatically protect** against malware reading an unlocked vault on the device.

## 2. How does a password vault differ from a service's hash table?

### 2.1. Service passwords: use password hashing for verification

When a user logs into a website, the server only needs to know whether the submitted password is correct. The server should store a password hash string containing the algorithm, cost parameters, a unique random salt, and the hash digest. On login, the library runs `verify`; the original password never needs to be recovered from the database.

Password hashing algorithms are intentionally resource-intensive to slow offline password guessing. Argon2id is typically the right choice for new systems where supported; scrypt is also memory-hard, bcrypt is widespread though its byte-based input limit requires care, and PBKDF2 mainly scales CPU iterations and may fit certain compatibility/compliance requirements. Never use raw SHA-256 or MD5 to store passwords.

### 2.2. Password manager vaults: must retrieve passwords to fill them

A password manager must **recover** the exact password for a website when authorized by the user. Therefore, it must protect vault contents using **reversible encryption** under a secure key-management design, typically with **authenticated encryption**. Storing only a one-way hash of each website password would prevent the tool from ever filling that password again.

A typical, illustrative architecture:

1. The app generates a **random data key** to encrypt the vault contents.
2. The master password is processed through a *password-based KDF* with a random salt and cost parameters; the derived key can be used to protect or unlock the data key.
3. The encrypted vault and unlock metadata are stored on the device or synced. Plaintext data and keys must be controlled while the app is active.
4. Once unlocked, the app decrypts the needed password for filling and minimizes holding secrets in memory once locked again, within platform capabilities.

Products may use different architectures: directly derived data keys, device-bound keys, *key wrapping*, hardware keys, or recovery mechanisms. **Never assume every product shares the exact same key path**; inspect product design documentation and the specific version.

```mermaid
flowchart TD
    A[User unlocks vault] --> B[Password manager]
    B -->|KDF / protected key| C[(Encrypted vault)]
    B -->|Decrypts and fills unique password| D[Login page over TLS]
    D --> E[Website server]
    E -->|Verifies via Argon2id / scrypt / bcrypt / PBKDF2| F[(Hash, salt, and parameters)]
```

| Criterion | Password manager | Service server |
| --- | --- | --- |
| Goal | Protect **and retrieve** passwords across many accounts | **Verify** one password without retrieving it |
| Core mechanism | Vault encryption, key management, KDF for master password where applicable | Password hashing with unique salt and appropriate cost |
| When stored data is stolen | May face master-password guessing to open ciphertext | May face password cracking against leaked hashes |
| Upgrades | Can raise KDF cost, re-wrap keys, or re-encrypt per design | Rehash after successful verification or force password reset |

Some vendors advertise a **"zero-knowledge"** architecture, meaning by design the server does not hold the material needed to decrypt vault contents. The actual scope of that promise depends on syncing, sharing, authentication, recovery, metadata, and client code. The label alone does not prove the provider cannot observe **any** data or that no client-device risks exist.

## 3. Threat model for password managers

A password manager concentrates many credentials in one place. That centralization brings the benefit of unique passwords while demanding strong protection for the master password, devices, and backups.

| Scenario | Asset an attacker may obtain | Characteristic risk |
| --- | --- | --- |
| Website leaks its password hash table | Hashes and salts of one service | Offline cracking; unique passwords limit blast radius to other services |
| Manager sync server leaks encrypted vault | Ciphertext and required metadata | Offline master-password guessing if the design permits |
| Master password leaked via phishing or logs | Unlock secret, subject to additional protections | Vault may be opened directly; a strong KDF does not mitigate plaintext exposure |
| Computer infected with keylogger or malicious extension | Keystrokes, screen, decrypted passwords, tokens, or sessions | Can extract secrets the moment the user unlocks the vault, bypassing at-rest protection |
| Spoofed site resembling the real one | Credentials manually typed or pasted by the user | Account takeover even when the password is randomly generated |
| Loss of an already logged-in device | Local vault copy, active session, or unlocked data | Risk depends on device lock, unlock mechanism, and session revocation |
| Shared-access recipient leaves the team | Previously viewed passwords or exports | Revoking access cannot erase copies of secrets already seen |

### 3.1. Offline guessing against an encrypted vault

Suppose an attacker acquires the vault ciphertext and public KDF parameters. If they can test candidate master passwords on their own hardware, this is **offline guessing**: login rate limiting on the vendor's endpoint cannot block it. Unique salts reduce the value of precomputed lookup tables; the KDF makes each guess costly; an **unpredictable master password** expands the candidates to search.

Argon2id and scrypt are memory-hard; PBKDF2 scales cost via iteration count without comparable memory hardness; bcrypt has specific behavior and input limits to understand. Never treat a specific iteration count as universally safe across every device. Evaluate both desktop and mobile devices unlocking the vault, RAM cost, unlock latency, and upgradeability over time.

**Salt does not add entropy to the master password:** if a user sets a predictable phrase, an attacker can still put that phrase in their guessing list. Conversely, if the plaintext master password is stolen via keylogger, malware, or phishing, KDF iteration count is no longer the main obstacle.

### 3.2. An unlocked device is a distinct weakness from encrypted storage

Vault encryption protects data at rest; the app still needs to decrypt secrets when filling them. Keyloggers, malware, untrusted browser extensions, or screen-recording tools can observe data **after decryption**. Therefore OS updates, screen locks, restricting extensions, trusted devices, and session management are core parts of the threat model, not secondary tasks.

### 3.3. Phishing and tricking user actions

A fake site may use a look-alike domain, identical branding, or misleading subdomains. A password manager can help by suggesting autofill only for matching origins, yet **it is not an absolute anti-phishing tool**. Users can still manually copy and paste a password onto a fake page; faulty matching rules or embedded frames can also weaken protection.

## 4. Choosing and protecting a master passphrase

A master password must be **unique**, hard to guess, and reliably retyped. One trustworthy generation method is choosing **independent, uniformly random** words from a sufficiently large word list using fair dice or a cryptographically secure random number generator (*CSPRNG*). A long passphrase copied verbatim from song lyrics, quotes, or personal interests remains far easier to guess than random generation.

With a 7,776-word list and `k` independent draws with replacement, theoretical entropy is:

\[
H = k\log_2(7776) \approx 12.925k\ \text{bits}.
\]

For example, **six words** chosen via this process yield roughly **77.5 bits**. This is the entropy of the **generation process**; it cannot be attributed to arbitrary six-word sentences users invent themselves. Fixed separators, predictable capitalization, or appending `123!` do not automatically add independent random bits.

Practical guidelines:

- Generate the master passphrase with a trusted generator; never derive it from old passwords or reuse it on email or other websites.
- Enable MFA on the sync account where available, preferring phishing-resistant methods when feasible. **Sync-service MFA does not necessarily slow offline guessing against an already stolen encrypted vault.**
- Never record the master password in logs, screenshots, tickets, chat messages, or public notes.
- Prepare recovery material per the product's mechanism and protect it separately from devices likely to be lost together; do not store the **only** recovery key inside the very vault it is meant to unlock.
- Understand PIN, biometric, or trusted-device unlock: they can protect locally stored keys without necessarily replacing the master password and recovery path entirely.
- Verify the product's Unicode, length, and space rules; avoid arbitrarily mutating or truncating passphrase input.

### Does changing the master password change all service passwords?

**No.** Changing the master password may re-derive the vault-protecting key, re-wrap the data key, or re-encrypt the vault depending on architecture. The website passwords stored inside remain unchanged. If an attacker has already read the vault in plaintext, changing only the master password will not revoke the website passwords they already know.

Any **recovery mechanism without knowing the master password** requires an alternative path to keys or data. Investigate who can invoke that path, trigger conditions, event logging, and consequences if the recovery account or device is compromised.

## 5. Choosing the right type of password manager

| Type | Advantages | What to check |
| --- | --- | --- |
| Built into browser or OS | Convenient, low friction, syncs within ecosystem | Protection if device or ecosystem account is compromised, export, and recovery |
| Standalone app with sync | Cross-browser/cross-device support, rich features | Key design, encryption, metadata, MFA, audits, and update cadence |
| Local or self-hosted vault | Control over storage location and sync | Backup responsibility, device protection, file conflicts, and recovery |
| Team/organization tool | Item sharing, permissions, revocation, audit logs | Admin privileges, data export, offboarding flows, and shared secret protection |

Evaluation criteria should be grounded in the **specific product version and documentation**:

1. **Cryptography:** which authenticated encryption is used, how keys are structured, whether the master password KDF uses salts and a cost-upgrade policy.
2. **Access controls:** MFA, device recognition, auto-lock, session management, new-device login, and revocation mechanisms.
3. **Recovery:** workflows when forgetting the master password, losing a device, or corrupting backups; who can unlock via recovery?
4. **Autofill:** does it check website/app origin, warn on mismatches, and avoid filling passwords into untrusted contexts?
5. **Data and operations:** what metadata can the vendor see, how long is it retained, who can export, and is there a vulnerability disclosure and patching process?
6. **Portability:** support for secure export/import, encrypted backups, and migrating to another product if needed.

Open source, audit reports, or certifications can inform evaluation, yet do not guarantee every version, client, and configuration mode is secure. Similarly, "zero-knowledge" claims must be interpreted strictly within the technical scope the product actually proves.

## 6. Setup and daily usage

### Step 1 — Create the vault and recovery plan

Pick an actively maintained application from official release channels; verify browser extensions come from the legitimate publisher. Create an unpredictable master passphrase, enable MFA on the sync account if available, and set up recovery methods/encrypted backups. **Test recovery** per the product's instructions before relying completely on the vault. Never store the sole recovery code inside the vault it unlocks.

### Step 2 — Generate independent passwords for every service

Use the manager's generator to create a long, random password compatible with the website's policy. For stored and autofilled logins, random character strings are ideal; random passphrases suit logins that must be typed manually often.

The Python example below illustrates **password generation** only, not vault encryption:

```python
import math
import secrets
import string


def generate_password(length: int = 24) -> tuple[str, float]:
    alphabet = string.ascii_letters + string.digits  # 62 characters
    if length < 16:
        raise ValueError("Example requires at least 16 characters")

    # secrets.choice uses a CSPRNG and samples uniformly from alphabet.
    password = "".join(secrets.choice(alphabet) for _ in range(length))
    theoretical_bits = length * math.log2(len(alphabet))
    return password, theoretical_bits


# password, bits = generate_password(24)
# Save password via a trusted UI/vault; never print or log the value.
```

With **24 characters** drawn uniformly and independently from 62 characters, theoretical entropy is about `24 × log₂(62) ≈ 143 bits`. This does not measure human-chosen passwords. If a site forbids certain characters, adjust the alphabet to actual policy and recalculate possibilities; do not tack on fixed patterns and assume entropy increased.

### Step 3 — Import old accounts and replace weak passwords

Import data through official features. Browser exports in **plaintext CSV** are highly sensitive: never send them over chat/email, never store them in shared folders, and securely clean them up after verifying import. Beware of residual copies in backups, file history, or auto-synced folders.

Prioritize rotating **reused, weak, or breached** passwords plus critical email/sync accounts. Putting a weak password into a manager does not make it strong; generate and save a new password.

### Step 4 — Log in safely

- Open sites from trusted bookmarks/links and verify the real domain, not just layout or logos.
- Use autofill when the manager accurately recognizes the website/app. If it does not suggest the expected entry, verify the address before copying/pasting.
- Minimize clipboard use since other apps or clipboard history may read it; use auto-clear clipboard features when appropriate.
- Lock the vault when stepping away, lock your screen, keep browsers/OS updated, and limit extensions.
- Enable MFA and passkeys where supported. Especially for high-value accounts, consider authentication factors protected independently of the same vault.

### Step 5 — Periodic review

Review authorized sync devices, shared items, duplicate/breached password alerts, and recovery readiness. Revoke access when team members depart. You do not need to rotate all passwords on a fixed schedule without cause; prioritize rotation when there is evidence of compromise, account takeover, or relevant access changes.

## 7. Autofill, passkeys, and verification codes

### Is autofill an anti-phishing tool?

Autofill helps spot suspicious sites because the app typically binds credentials to a specific website or app. If the address does not match, the manager may refuse to autofill. However, this is **not an absolute guarantee**: matching logic varies across products, phishing pages can use deceptive techniques, and users can manually paste passwords onto spoofed sites.

Therefore verify addresses before entering credentials, avoid clicking unexpected links, use phishing-resistant MFA/security keys where possible, and restrict extensions with page-reading permissions.

### How do passkeys differ from passwords?

**Passkeys** use public-key cryptography and can be stored and synced by a password manager or OS. When properly implemented, authentication is bound to the target service and significantly reduces phishing compared to typing passwords into web forms. Still, devices, sync accounts, and keys/recovery paths must be protected. Not every service supports passkeys yet.

### Should you also store TOTP codes inside the manager?

Storing both passwords and TOTP secrets in one vault improves convenience. In exchange, an attacker who breaches the vault obtains **both factors**. For high-risk accounts, weigh hardware security keys or a separate authenticator tool based on recovery needs and operational reality.

## 8. Logs, debugging, sharing, and backups: easily overlooked leak paths

Strong vault encryption cannot rescue passwords logged in plaintext. Applications, extensions, crash collectors, and login services must avoid:

- Writing master passwords, service passwords, recovery codes, sync tokens, cookies, or decrypted vault outputs to logs or telemetry.
- Logging raw request bodies, `Authorization` headers, `password`/`newPassword` fields, SQL bind values, or exceptions dumping local variables.
- Sending plaintext vault exports via email, chat, file-sharing tools, support tickets, or unprotected auto-sync directories.
- Recording encryption keys, key-derivation material, or peppers (if used) in crash reports or accessible dumps.

Prefer **allowlist logging**: unlock success/failure events, aggregate latency, controlled error categories, and technical correlation IDs; never log secret inputs. Sensitive-field redaction filters are only a supplemental defense because they can miss renamed fields, nested objects, or exception traces.

When sharing passwords with colleagues, prefer the product's controlled sharing feature. Even after revoking access, anyone who previously viewed an entry could retain a copy, so **rotate passwords or revoke tokens** once secrecy is no longer trusted.

## 9. Responding to common incidents

| Finding | Action to consider | Reason |
| --- | --- | --- |
| A website reports a password breach | Change that website's password if at risk; check any past reuse and suspicious sessions | Unique passwords limit cascading account takeovers |
| Manager vendor reports encrypted vault leak | Scope impact, assess KDF and master password strength, follow security advisories; rotate critical secrets per risk | Ciphertext may be subject to offline guessing depending on design |
| Master password may be exposed | Remediate device or phishing root cause, change master password from a trusted device, assess stored passwords for exposure | Changing master password does not invalidate website passwords already read |
| Lost device with synced vault | Revoke device/sessions if supported; verify screen lock and whether vault was unlocked | An unlocked session may be riskier than locked ciphertext |
| Device infected with malware | Stop entering secrets on that machine, clean/rebuild per procedure, rotate passwords and revoke related sessions from a clean device | Malware can harvest data once the vault is decrypted |
| Someone with shared secret access leaves org | Revoke access; rotate passwords/tokens they could access | Removing access does not erase known copies |

Assess incidents by **the type of data actually exposed**, access scope, exposure window, and likelihood of copying. Never enter a master password into a site linked from a "security check" email or unsolicited request claiming to be support.

## 10. Knowledge and practice self-check

**Question 1.** Why can't you just store SHA-256 hashes of service passwords inside a vault and use them for autofill?

**Explanation:** One-way hashes do not yield the plaintext password needed for filling. A vault must use reversible encryption when authorized, whereas website servers should use password hashing for verification.

**Question 2.** If a vault is encrypted and the sync account has MFA enabled, can you use an easily guessable master password?

**Explanation:** No. If an attacker obtains the ciphertext and can test master passwords offline, sync-service MFA does not necessarily rate-limit attempts. An unpredictable master passphrase and appropriate KDF remain necessary.

**Question 3.** Is reusing the same complex password for email, a forum, and a bank safe from credential stuffing if stored inside a password manager?

**Explanation:** No. A manager does not make duplicate passwords independent. Replace them with random passwords **unique to each account**.

**Question 4.** The password manager fails to autofill on a website. Can you conclude for certain that the site is fake?

**Explanation:** No; it could be configuration, a different domain, or autofill mechanics. Still, treat it as a signal to verify the URL and avoid pasting passwords before confirming legitimacy.

**Question 5.** Does changing the master password after malware read an unlocked vault protect every account inside?

**Explanation:** No. The attacker may already hold service passwords or tokens. Remediate the device, revoke sessions, and rotate at-risk secrets.

### Implementation checklist

- [ ] Every important website uses a unique, random password.
- [ ] Master passphrase is unpredictable, never reused, and backed by a protected recovery plan.
- [ ] Sync account and devices have MFA/screen locks and up-to-date software.
- [ ] Vault encryption, KDF, salts, recovery paths, and vendor access scope are understood.
- [ ] Autofill matches websites/apps accurately; users know how to spot phishing.
- [ ] Exports, backups, recovery codes, and sharing are protected with a revocation process.
- [ ] Logs, debugging, APM, and customer support never record passwords, tokens, or keys.
- [ ] An incident plan covers device, vault ciphertext, and service account compromise.

A password manager helps users **create and maintain many unpredictable passwords**, while password hashing lets servers **verify without retaining plaintext passwords**. When designing systems, ask simultaneously: "If a website's hash table leaks, are other accounts affected?", "If vault ciphertext is stolen, how far do the master password and KDF protect it?", and "If an unlocked device is compromised, which secrets must be revoked?".
