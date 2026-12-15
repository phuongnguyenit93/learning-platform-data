# Identifying Weak Formats During Password Hash Inventories

## 1. Why Identify Hash Formats Before Upgrading?

In the **Deprecated Algorithms** chapter, the lesson **"Identifying Weak Formats"** tackles a recurring task in long-lived systems: a database holds thousands or millions of password records created across multiple software generations, yet not all records use an appropriate password hashing algorithm.

Sometimes a column named `password_hash` holds 32 hex characters; elsewhere it contains `$2b$...`; an LDAP service holds values starting with `{SSHA}`. Seeing the word "hash," operators might assume every record enjoys comparable protection. In reality, storage formats reflect vastly different choices in **fast hashes, salts, work factors, algorithms, versions, and offline guessing resistance**.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is storing and verifying passwords safely, distinguishing password hashing from encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, practicing salting, cost tuning, hash upgrades, and login flow defense. Accurately identifying deprecated formats prepares the ground to **migrate without breaking authentication**.

**Learning outcomes:**

- Distinguish data representation format, algorithm name, and actual security strength of password hashes.
- Recognize common indicators of **MD5, SHA-1, fast SHA-256/SHA-512, NTLM, LDAP hashes, Unix crypt, bcrypt, and PHC Argon2**.
- Understand why **a 32/40/64/128-character hex string is insufficient to identify an algorithm with certainty**.
- Determine the roles of **salts, cost parameters, versions, peppers, and hash management policies** during assessment.
- Produce inventory reports containing only aggregate metadata, never exposing passwords or raw hashes.
- Build a safe **legacy verify → rehash** path or password reset flow without introducing security downgrades.

## 2. Start from the Threat Model, Not the Algorithm Name

A hash record is only one piece of an authentication mechanism. Security evaluation must answer: **If an attacker obtains a copy of the credential store, at what cost can they test candidate passwords?**

Fast hash functions like MD5, SHA-1, SHA-256, and SHA-512 have many legitimate uses outside password storage. However, they are engineered to compute digests relatively quickly. Using them directly as password hashes makes each offline guess cheap, even when the algorithm has other cryptographic properties valuable for integrity checking.

**Password KDFs** like Argon2id, scrypt, bcrypt, and PBKDF2 are used to raise the cost of each password test. Among them, Argon2id/scrypt are memory-hard; bcrypt/PBKDF2 primarily increase computational work.

```mermaid
flowchart TD
    A["Credential store exposed"]
    B["Inspect format, salt, cost, and provenance"]
    C{"Password KDF with appropriate cost?"}
    D["High offline guessing risk: fast hash / deprecated design"]
    E["Still assess weak passwords, outdated cost, implementation bugs"]
    F["Prioritize inventory and controlled migration"]
    A --> B --> C
    C -- "No or unclear" --> D --> F
    C -- "Yes" --> E --> F
```

**Distinction:** risk from **fast hash algorithms** differs from a known **collision** flaw in SHA-1/MD5. Finding two colliding messages and testing common passwords to match a digest are different problems. For password storage, rapid guessing against predictable passwords is usually the more direct factor.

If users reuse passwords breached at another service, even a strong password KDF will not stop someone holding the right password from logging in online. Therefore, hash upgrades must accompany **MFA/passkeys, common/breached password checks, and login attempt limits**.

## 3. What Does "Weak Format" Mean?

A **weak password hash format** may belong to one or more of these groups:

1. **General-purpose, fast hash functions:** directly storing `MD5(password)`, `SHA1(password)`, `SHA256(password)`, or `SHA512(password)`.
2. **No unique salt:** identical passwords can produce identical digests across accounts, aiding precomputed lookup tables and reuse of guessed results.
3. **Static, predictable, or shared salts:** a salt field exists without providing the needed per-record independence.
4. **Older password hashing schemes:** e.g., DES-crypt, MD5-crypt, or legacy system formats no longer suitable for creating new hashes.
5. **Overly low cost:** even bcrypt, PBKDF2, scrypt, or Argon2id require parameter review; seeing the algorithm name alone **does not prove adequate protection**.
6. **Formats lacking metadata:** unknown exact algorithm, password encoding, salt, or iteration count, creating verification and migration risks.
7. **Flawed implementation:** silent password truncation, poor RNG, home-grown algorithm chaining, or skipped error checks.
8. **Plaintext or reversible encryption:** this is not purpose-built password hashing, even if the column is named "password hash."

Conversely, a string with a modern prefix is **not automatically safe**. For instance, `$argon2id$...` must still be checked for memory/time costs and implementation correctness; bcrypt may have a low work factor or hit the 72-byte input cap; PBKDF2 may use an iteration count below current policy.

**Identification principle:** format tells you **which direction to investigate**; actual protection requires metadata, application history, and implementation verification.

## 4. Indicators for Identifying Legacy Formats

The table below gives **structural indicators**, not a "decoder" or definitive proof. Illustrative strings depict structure only and are **not real credentials**.

| Common Indicator | Possibility to Investigate | Weaknesses / Caveats |
|---|---|---|
| **32 hex characters**, no prefix | Could be hex MD5, NT hash/NTLM, or another value | **Ambiguous**: never conclude "definitely MD5"; check provenance |
| **40 hex characters** | Could be hex SHA-1 or other data | If truly direct SHA-1 for passwords, it is far too fast |
| **64 hex characters** | Could be hex SHA-256, HMAC, a token, or other data | Digest length says nothing about password entropy or KDF |
| **128 hex characters** | Could be hex SHA-512 or other data | Length alone gives no evidence of salt/cost |
| `{MD5}` or `{SHA}` | Some LDAP formats storing fast digests in Base64 | Not a password KDF designed with a work factor |
| `{SSHA}` | Common LDAP salted SHA-1 | Salted, yet still a fast hash without a work factor like Argon2id |
| **13 characters in traditional crypt alphabet** | Could be Unix DES-crypt | Algorithm and salt characteristics are limited; treat as legacy |
| `$1$...` | Unix **md5-crypt** | Salted/iterated, yet a legacy scheme; not equivalent to plain hex MD5 |
| `$apr1$...` | Apache MD5-crypt variant | Historical format; do not use for new credentials |
| `$5$...` | Unix **sha256-crypt** | Not plain SHA-256; uses its own salting/iteration rules |
| `$6$...` | Unix **sha512-crypt** | Not plain SHA-512; check rounds and legacy policy |
| `md5` + **32 hex characters** | Could be legacy PostgreSQL MD5 authentication format | Derivation incorporates username; never treat as `MD5(password)` |
| `$2a$`, `$2b$`, `$2y$` | Common bcrypt variants | Work-factored password hash; check cost, variant, and input length |
| `$2x$` | Indicator of a bcrypt variant with compatibility/bug history needing special handling | Do not verify automatically via unsupported adapters |
| `$argon2id$...` | Argon2id in standard PHC format | Inspect version, memory/time/parallelism; do not assume sufficient strength |
| `$argon2i$...`, `$argon2d$...` | Argon2 variants other than Argon2id | Do not interchange arbitrarily; check purpose, version, and policy |
| Prefix with `pbkdf2` or iterations/PRF fields | Framework-dependent PBKDF2 scheme | Must know exact serialization; iteration count and salt can vary |
| Prefix with `scrypt` or N/r/p columns | Could be application/framework-stored scrypt KDF | No single serialization standard across all libraries |

### 4.1. Hex Strings Are Not "Algorithm Signatures"

A string of exactly 32 `0-9a-f` characters is **insufficient proof** of MD5. An NT hash in the Windows ecosystem also appears as 32 hex characters, yet uses a different calculation involving UTF-16LE passwords and MD4. Tokens or integrity values can also share the exact same length.

Likewise, 64 hex characters could derive from SHA-256, HMAC-SHA-256, 32 random bytes, or a custom scheme. **Never pick a verifier by string length** and assume it verifies passwords under that algorithm.

In particular, NTLM/NT hashes, LM hashes, and network protocol authentication formats carry specific contexts. Never lump them all together as "MD5" or assume they behave like standard web application password hashes.

### 4.2. LDAP: Salted Is Not Enough

Some legacy LDAP directories use `{MD5}`, `{SHA}`, or `{SSHA}`. In `{SSHA}`, the salt is stored alongside the digest in encoded bytes. However, **a salt separates records; it does not create a high work factor**. Thus, a salted SHA-1 variant still warrants priority inventory and upgrading when protecting passwords against offline guessing.

LDAP servers may also support `{CRYPT}` or custom schemes. Prefix names are **not a universal lookup table**: inspect server version, password policy config, and plugin behavior.

### 4.3. Unix crypt: Distinguishing Families Sharing Prefix Syntax

On some Unix systems, a `$id$` prefix spans multiple `crypt` family schemes. Thus:

- `$1$` corresponds to **md5-crypt**.
- `$5$` corresponds to **sha256-crypt**.
- `$6$` corresponds to **sha512-crypt**.
- Common bcrypt uses `$2...` markers.
- Classic DES-crypt may have no `$...` prefix at all.

The `sha256-crypt` and `sha512-crypt` schemes have specific salting and iteration rules; they are **not** raw `SHA256(password)` or `SHA512(password)`. Even so, having iterations and salts does not make them equivalent to modern Argon2id or scrypt.

When legacy verification is necessary, use a vetted `crypt` implementation and evaluate platform limits; avoid re-implementing algorithms manually with string concatenation or arbitrary hash loops.

### 4.4. bcrypt Also Requires Checking Variants and Cost

A bcrypt string typically follows this structure:

```text
$2b$<cost-two-digits>$<encoded-salt-and-digest>
```

Some versions carry `$2a$`, `$2y$`, or other historical prefixes. Compatibility details, bug behavior, and byte encoding **depend on the library**. Bcrypt imposes a **72-byte input limit** in many implementations; libraries may silently truncate or reject long passwords depending on version.

Classifying something as "bcrypt" is only step one: inspect cost, input limits, salt, library version, and upgrade policy. Never route every `$2...` prefix through an unchecked single verify path.

## 5. Indicators for Identifying Modern Password KDF Formats

### 5.1. Argon2id and the PHC Format

An Argon2id string can look like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

This is a **syntax template**; `<...>` fields are placeholders, not valid hashes. In standard PHC format, `m` expresses memory cost in KiB, `t` is time cost, and `p` is parallelism. They tell the verifier which parameters were used and indicate whether a hash needs upgrading.

A parser must verify:

1. Whether the variant is policy-approved **argon2id**.
2. Whether version and numeric fields are valid/supported.
3. Whether memory/time costs sit within **safe verifiable resource bounds**.
4. Whether salt/digest follow expected format and acceptable sizes.
5. Whether the active library can verify that record and support upgrading.

**Never conclude "Argon2id prefix means every record is strong."** Overly low cost settings or reused salts still require remediation.

### 5.2. scrypt and PBKDF2 Have No Universal Prefix Across All Systems

Do not build a scanner that searches only for `$scrypt$` or `$pbkdf2$` and assumes everything else is weak. Many frameworks use custom scheme names, N/r/p fields, iterations, PRFs, or encoders; some store metadata across **multiple columns** rather than packing everything into one string.

At a **logical description** level, a record might look like:

```text
scheme = "scrypt"
version = 1
n = 32768
r = 8
p = 1
salt = <encoded-random-salt>
digest = <encoded-derived-key>
```

This is an **illustrative data model**, not a universal wire format across all scrypt libraries. Similarly, PBKDF2 needs iteration count, PRF/HMAC, salt, and digest. During inventory, rely on **authoritative app/framework metadata** rather than guessing with regexes.

### 5.3. Some Values Are Not Login Password Hashes

Data stores may also hold API token hashes, reset token digests, HMACs, signatures, or integrity values. Do not lump all of them into "weak password hashes" merely because of hex lengths or cryptographic prefixes.

First confirm **that the column genuinely verifies user passwords** and which code paths create/verify it. When faced with raw strings lacking provenance, the only accurate label may be **"undetermined."**

## 6. Strength Depends on Both Salt and Cost

Two records sharing an algorithm name can carry vastly different risk levels. Evaluate at least four dimensions:

| Dimension | Healthy Indicator | Indicator Requiring Investigation |
|---|---|---|
| **Algorithm** | Dedicated password KDF, supported version | Raw fast hash; legacy scheme; custom home-grown algorithm |
| **Salt** | Generated uniquely via CSPRNG with full metadata stored | Unsalted, bulk salt reuse, static/predictable salt |
| **Work factor** | Benchmarked parameters meeting current policy | Cost too low or unknown; cost exceeds safe verification capacity |
| **Workflow** | Verified with accurate library; upgrade policy; login controls | Silent truncation, unverified byte encoding, guessed formats, unmonitored errors |

Examples:

- Salted `SHA256(salt || password)` with unique salts is still **not** a slow password KDF.
- Bcrypt with an old, overly low cost may need upgrading despite valid salt and formatting.
- PBKDF2 with a low iteration count remains vulnerable to guessing; never trust the name PBKDF2 blindly.
- An Argon2id record with valid memory/time parameters, if lacking concurrency limits in the app, can cause **DoS**.
- Duplicate salts do not prove duplicate passwords, yet undermine isolation across accounts.

**No single cost number applies across all algorithms or hardware.** Argon2id/scrypt impose different RAM limits than bcrypt/PBKDF2; safe configurations must be tested on real hardware alongside resource caps.

## 7. Safe Inventory Process Before Migration

The goal of an inventory is creating a **map of formats and risk tiers**, not collecting user passwords or exporting raw password hashes elsewhere.

```mermaid
flowchart TD
    A["Identify data sources and actual verify paths"]
    B["Read metadata within authorized scope"]
    C["Recognize structure / schema with confidence tiers"]
    D{"Sufficient evidence of scheme?"}
    E["Label undetermined, investigate provenance"]
    F["Group by algorithm, cost, salt, record age"]
    G["Prioritize risk and test legacy verifiers"]
    H["Plan controlled reset or rehash"]
    A --> B --> C --> D
    D -- "No" --> E --> G
    D -- "Yes" --> F --> G
    G --> H
```

### Step 1. Identify Sources and Access Boundaries

Locate the **active credential tables**, external directories, LDAP stores, or identity providers used by the application. Distinguish active records, password history tables, backups, and disabled accounts.

Operate strictly on authorized data/systems. Never copy hash stores to personal laptops, chat, public tickets, or unauthorized analysis tools. Even though hashes are not plaintext passwords, they remain **sensitive data** usable for offline guessing.

### Step 2. Collect Minimal Metadata

Useful fields (where present or safely extractable via trusted parsers):

- Internal record ID—**omit from aggregate dashboards**.
- Scheme/algorithm and version.
- Cost parameters: rounds, iterations, m/t/p, or N/r/p.
- Salt presence, salt length, and duplicate salt clusters.
- Hash creation/update timestamp, app version, credential origin path.
- Whether it is verifiable by current libraries.

Do not read plaintext passwords or dump raw hash samples into reports. If evidence must be retained for investigation, use an isolated secure vault with least privilege, retention limits, and access auditing.

### Step 3. Tag Confidence Levels

Separate three confidence tiers:

1. **Confirmed:** the app/framework explicitly records the scheme and the parser succeeds, or metadata is verified from the hash creation path.
2. **Probable:** structure/prefix matches a known scheme, yet creation provenance is not yet verified.
3. **Undetermined:** only hex length or custom structure exists; insufficient evidence to choose a verifier.

Never promote "probable" to "confirmed" when reporting weak-algorithm ratios. Doing so can skew migration plans and lock out accounts.

### Step 4. Risk Assessment and Prioritization

Prioritize **unsalted fast hashes, deprecated algorithms, active undetermined formats, and overly low costs**. Account for user counts, privileged accounts, breach likelihood, MFA coverage, password reuse exposure, and operational disruption from forced resets.

Modern formats with adequate cost still need periodic review, yet should not take precedence over an active unsalted MD5/NTLM store used for authentication.

## 8. Python Example: Structural Identification Without Guessing Passwords

The code below illustrates only a **preliminary classifier** over synthetic strings or authorized inventory data. It **never tests passwords, computes hashes, or confirms a string is a valid credential**. Output consists purely of structural labels to guide deeper inspection with parsers and application evidence.

```python
import re
from collections import Counter

HEX = re.compile(r"^[0-9a-fA-F]+$")
BCRYPT = re.compile(r"^\$2([abxy])\$(\d{2})\$[./A-Za-z0-9]{53}$")
POSTGRES_MD5 = re.compile(r"^md5[0-9a-fA-F]{32}$")

def classify_structure(value: str) -> str:
    if not isinstance(value, str) or len(value) > 4096:
        return "invalid_or_oversized"

    # Pattern indicator only; performs no password verification.
    if value.startswith("$argon2id$"):
        return "argon2id_phc_candidate"
    if value.startswith(("$argon2i$", "$argon2d$")):
        return "other_argon2_variant_candidate"

    bcrypt_match = BCRYPT.fullmatch(value)
    if bcrypt_match:
        variant, cost = bcrypt_match.groups()
        return "bcrypt_" + variant + "_cost_" + cost + "_candidate"

    if value.startswith("$apr1$"):
        return "apache_md5_crypt_candidate"
    if value.startswith("$1$"):
        return "md5_crypt_candidate"
    if value.startswith("$5$"):
        return "sha256_crypt_candidate"
    if value.startswith("$6$"):
        return "sha512_crypt_candidate"

    if value.startswith("{SSHA}"):
        return "ldap_salted_sha1_candidate"
    if value.startswith("{SHA}"):
        return "ldap_sha1_candidate"
    if value.startswith("{MD5}"):
        return "ldap_md5_candidate"

    if POSTGRES_MD5.fullmatch(value):
        return "postgres_md5_candidate"

    if value and HEX.fullmatch(value):
        by_size = {
            32: "hex32_ambiguous_md5_nt_hash_other",
            40: "hex40_ambiguous_sha1_other",
            64: "hex64_ambiguous_sha256_other",
            128: "hex128_ambiguous_sha512_other",
        }
        return by_size.get(len(value), "other_hex_unclassified")

    # Do not guess custom PBKDF2/scrypt from a few characters.
    return "unknown_needs_schema"

# Synthetic data: repeated characters show shape only, not valid hashes.
samples = [
    "0" * 32,
    "0" * 64,
    "md5" + "0" * 32,
    "$2b$12$" + "A" * 53,
    "$argon2id$v=19$m=65536,t=3,p=1$placeholder$placeholder",
    "not-a-hash",
]

# Emit counts only; never output raw hashes or attach account IDs.
counts = Counter(classify_structure(sample) for sample in samples)
for label, count in sorted(counts.items()):
    print(label, count)
```

### Limitations of This Example

- The bcrypt regex checks **shape**, not whether the salt/digest are cryptographically valid bcrypt values.
- Any string starting with `$argon2id$` is labeled only a **candidate**; a formal PHC parser must still validate every field.
- A 32-hex string cannot distinguish MD5 from NT hashes or other data on its own.
- Unix DES-crypt, PBKDF2, scrypt, and custom LDAP variants **are not covered**; `unknown` is the proper output when schema is missing.
- Never use this output to decide **which verifier to run during login**. Verifier selection must rely on trusted metadata and explicitly allowed schemes, never regex guessing.
- Never place raw hashes in logs, reports, or broadly accessible tools. In real environments, enforce strict read and data-access limits.

## 9. Aggregating Inventory Reports Without Exposing Hashes

Suppose an internal pipeline has extracted metadata using a tested parser into an authorized staging table with logical fields:

```text
credential_audit (
    internal_id,
    scheme,
    confidence,
    cost_profile,
    salt_present,
    salt_length_bytes,
    is_current,
    created_at
)
```

A SQL report (illustrated in PostgreSQL syntax) can aggregate counts instead of exporting raw credentials:

```sql
SELECT
    scheme,
    confidence,
    cost_profile,
    salt_present,
    COUNT(*) AS record_count
FROM credential_audit
WHERE is_current = TRUE
GROUP BY scheme, confidence, cost_profile, salt_present
ORDER BY record_count DESC;
```

**Note:** this is a hypothetical audit table, **not an existing system table**. Never create or write to production DBs without authorization. `scheme` and `cost_profile` must be built from parser/metadata evidence, **not regexes alone**.

Report additional metrics for undetermined share, parse failures, missing salts, and low-cost groups per **algorithm-specific policy**. Never collapse different cost models onto one numeric scale: `bcrypt cost=12` and `Argon2id t=3` are not comparable in the same unit.

Grouping by creation time helps track legacy scheme decline after rollout. Avoid emitting counts for tiny buckets if doing so could single out a specific individual or sensitive account.

## 10. Remediation Priority Classification

| Finding Group | Security Assessment | Appropriate Action |
|---|---|---|
| Confirmed **plaintext or reversible encryption** for passwords | Secrets can leak directly if data/keys are stolen | Prioritize incident handling and migrate to proper password hashing |
| Confirmed **unsalted plain MD5/SHA-1/SHA-2** for passwords | Offline guessing is very cheap; computation reused across records | Prioritize upgrade/reset and tighten DB access |
| Salted fast hash, or LDAP `{SSHA}` | Salted, yet still lacks an adequate work factor | Migrate to managed password KDF and audit configuration |
| DES-crypt, MD5-crypt, historical schemes | Protection misses modern design goals; compatibility risks possible | Keep legacy verifier strictly scoped only during migration |
| bcrypt/PBKDF2/scrypt/Argon2id with **low cost** | Valid format, yet below current policy | Benchmark new cost, perform controlled rehash |
| **Ambiguous** format or missing metadata | Cannot pick a safe verifier or confirm protection level | Investigate origin, schema, and creation code; resets may be needed |
| Supported KDF, unique salt, adequate cost | Better baseline defense against offline guessing | Continue managing cost, DB access, MFA/passkeys, and periodic reviews |

This is a **prioritization framework**, not an absolute risk score. A system that already suffered data exfiltration may require immediate password changes and session revocation even if records carry modern prefixes.

### Weak Passwords vs. Weak Formats

- Low-entropy passwords are a **user selection** issue.
- Weak hash formats are a **cost and storage/verification design** issue.
- Both can coexist; raising cost slows offline guessing, yet cannot turn a weak password into a hard-to-guess one.
- When a password is suspected compromised, rehashing **the same old password** does not stop it from being used at login.

## 11. Migrating from Weak Formats to a Modern Password KDF

Any safe migration must account for the fact that **original passwords cannot be derived from stored password hashes**, even when legacy schemes are weak. There is no general transformation from `MD5(password)` to `Argon2id(password)` without the input password.

### 11.1. From Legacy Verification to New Hash

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant DB as Credential store
    participant KDF as Allowed verifier

    U->>A: Log in with password
    A->>A: Anti-abuse and input checks
    A->>DB: Read credential with scheme/version
    DB-->>A: Metadata + legacy hash
    A->>A: Pick verifier from trusted metadata
    A->>KDF: Verify using exact legacy algorithm
    KDF-->>A: Verification result
    alt Match and eligible to proceed
        A->>A: Check MFA, risk, account status
        opt Record needs upgrade
            A->>KDF: Hash submitted password with new KDF + fresh salt
            KDF-->>A: New hash string
            A->>DB: Conditional update
        end
        A-->>U: Issue session after full auth
    else Mismatch or untrusted scheme
        A-->>U: Safe response / appropriate reset flow
    end
```

Key requirements:

1. **Schemes must be identified reliably**, never guessed from hash length alone.
2. Retain only legacy verifiers **genuinely needed** for a bounded transition period with a retirement date.
3. Upon successful verification, create a **new hash from the user's submitted password**, with a fresh salt and current cost.
4. Use conditional updates (e.g., matching old version/hash) so you do not overwrite a password just changed in another session.
5. If a legacy verifier had quirks (such as silent bcrypt truncation >72 bytes), **do not treat unverified bytes as trusted**; use a proper step-up or password-change flow.
6. For long-inactive accounts or schemes that cannot verify safely, require a **password reset** via an identity-verified channel.
7. Monitor migration progress and errors without logging full passwords or hashes.

**Do not:** compute `Argon2id(old_hash)` and treat it as a hash of the original password. Wrapping legacy digests may serve as a transitional measure in separately evaluated designs, yet **is not equivalent to true migration** and does not erase risk from an old dump.

### 11.2. Never Create Automatic Downgrade Paths

A classic security bug is: "If Argon2id doesn't match, try MD5/SHA-1/NTLM for the same account." Allowing multiple verifiers based on user input or format guessing creates unintended downgrade paths, algorithm confusion, and loss of control.

Run only **one scheme dictated by trusted metadata** for a record on each verification attempt. Switching to another scheme must be a **controlled data update** following successful authentication or valid password reset.

If a hash is malformed or carries an unsafe excessive cost, return an error or controlled recovery path—**never skip cost checks or fall back to weaker algorithms**.

### 11.3. Rollout, Canary, and Rollback

Before rollout:

- All instances must support **verifying new hashes** generated during canary deployment.
- New Argon2id/scrypt/bcrypt/PBKDF2 parameters must be benchmarked on real hardware.
- Enforce concurrent KDF caps, bounded queues, and pre-hash anti-abuse controls.
- Put an account recovery flow in place for legacy hashes that fail verification.
- Define dates to **stop creating** old schemes and criteria to retire legacy verifiers.

Code rollbacks do not revert upgraded hashes back to previous schemes. Rolling back to a version unable to verify new hashes can lock users out of logging in.

### 11.4. When the Credential Store Has Already Leaked

If evidence shows password hashes were stolen, handle it as an actual security incident rather than purely an algorithm upgrade: investigate access vectors, secure DB and backups, assess affected accounts, force password changes as needed, revoke suspicious sessions, and enforce MFA/passkeys. **Upgrading current hashes does not make old hash copies held by attackers harder to crack.**

## 12. Practice Exercise: Mixed Inventory After Multiple Upgrades

An internal application migrated across platforms has the following credential store (**hypothetical** numbers):

| Record Group | Count | Available Info | Investigation Step |
|---|---:|---|---|
| Group A | 12,000 | 32 hex chars, no scheme field | **Undetermined**: could be MD5, NT hash, or other data |
| Group B | 18,000 | `{SSHA}` prefix, confirmed from old LDAP server | Legacy salted SHA-1; plan verifier migration |
| Group C | 24,000 | `$2b$` prefix, mixed costs | Analyze cost distribution, library, and input policy |
| Group D | 36,000 | Argon2id PHC with m/t/p | Review cost, salt, library, and server capacity |
| Group E | 10,000 | `scheme=scrypt`, N/r/p in separate columns | Check profile, source version, and RAM limits |

### The Problem

Operations wants to unify everything onto one approved scheme. **Do not** run a blanket script that "guesses hash types by length and converts them by hashing digests again."

Sound execution plan:

1. **Group A:** trace provenance from the hash-creating application; if reliable metadata cannot be recovered, prepare a safe password reset instead of trying speculative verifiers.
2. **Group B:** keep the legacy LDAP verifier strictly for a time-limited transition; upon valid verification, upgrade to the new KDF.
3. **Group C:** never assume bcrypt is automatically strong enough; audit costs, versions, and potential input truncation, then upgrade per policy.
4. **Group D:** use the Argon2id library to parse parameters, benchmark costs, and rehash records needing upgrades; preserve ability to verify older hashes.
5. **Group E:** preserve exact N/r/p and cap memory; test concurrent scrypt load to avoid OOM crashes.

**Desired output:** a summary report by scheme, confidence, cost profile, salt status, and remediation plan—**containing zero raw hashes or passwords**. After each phase, monitor legacy hash decline, reset rates, verify errors, login latency, and KDF load.

## 13. Common False Assumptions

| Misconception | What to Understand Properly |
|---|---|
| "32 hex is definitely MD5" | The same length can be an NT hash, token, or other data |
| "SHA-512 is longer, so it's safer password storage than SHA-256" | Both are fast; digest length does not replace a password KDF |
| "Having a salt prevents brute force" | Salts thwart precomputed tables and cross-record reuse, not per-guess speed |
| "`$6$` is raw SHA-512" | Usually sha512-crypt with its own salt/iteration loop and format |
| "`$2b$` means no review needed" | Bcrypt still requires checking cost, library, and input length limits |
| "`$argon2id$` is always strong enough" | Must inspect m/t/p, salt, version, and server resources |
| "PBKDF2 or scrypt always uses one standard prefix" | Serialization depends on framework/API and may span multiple columns |
| "If a regex matches a prefix, the verifier can trust it" | Regexes only hint at structure; parsers and trusted metadata decide |
| "Hashing the old digest completes migration" | True password hashing requires valid password input or reset |
| "Higher cost is always better with no downsides" | Expensive KDFs can overload CPU/RAM without limits and benchmarks |
| "Changing schemes today fixes a DB dump leaked last month" | The old dump retains old hashes/costs and needs dedicated incident response |

## 14. Audit Checklist and Self-Check Questions

**Checklist:**

- [ ] Verified actual data sources and password verification paths, without confusing token hashes for password hashes.
- [ ] Accessed credential data strictly within authorized scope; never exported raw hashes to logs/dashboards/chat.
- [ ] Tagged scheme labels with confidence levels: confirmed, probable, or undetermined.
- [ ] Never concluded algorithms solely from 32/40/64/128-char hex length.
- [ ] Identified indicators for LDAP, Unix crypt, PostgreSQL MD5, bcrypt, Argon2id, and custom framework formats.
- [ ] Audited salts, work factors, versions, input limits, and metadata lengths.
- [ ] Maintained an allowlist of **permitted** legacy verifiers with a deprecation policy, avoiding arbitrary fallbacks.
- [ ] Planned rehash from valid passwords, conditional updates, and safe resets when unverifiable.
- [ ] Benchmarked new algorithms on real hardware with resource caps and anti-abuse controls.
- [ ] Enabled MFA/passkeys, weak/breached password checks, and breach-response policies.
- [ ] Ensured canary/rollback plans preserve verification of newly created hashes across all instances.
- [ ] Reported aggregate metrics tracking legacy hash reduction across rollout phases.

**Self-Check Questions:**

1. Why are 32 hex characters insufficient to identify a record as MD5?
2. What does the salt in LDAP `{SSHA}` help with, and why does it still not replace a cost-based password KDF?
3. What is the difference between `SHA512(password)` and a Unix `$6$...` string?
4. Why does bcrypt `$2b$` with an overly low cost still require upgrading?
5. Which fields in an Argon2id PHC string must be verified before concluding a record is properly configured?
6. Why must regex-based scheme hints never act as the direct verifier selector on login requests?
7. If an application has only 32 hex characters and zero provenance metadata, what safe options exist?
8. Why does raising cost leave a previously stolen DB copy unchanged?
9. When moving to Argon2id, why retain verification support for approved legacy bcrypt/scrypt/PBKDF2 records?
10. Why is "try a weaker verifier when the strong verifier fails" dangerous?
11. Does a static salt achieve the same security as a unique random salt per record?
12. What distinguishes a **weak format**, a **guessable password**, and an **unprotected login flow**?

**Key takeaway:** identifying weak hash formats combines **data provenance evidence, trusted parsers, salt inspection, KDF cost, version checks, and application behavior**. Prefixes and string lengths are merely initial clues, never absolute proof. When deprecated schemes are present, establish a clear migration path: **safe legacy verification → new hash from valid password with proper salt and cost**, or password reset when verification is impossible—while protecting credential stores and the login flow across multiple layers.
