# Version-Checking APIs: Determining When a Password Hash Needs an Upgrade

**Chapter:** Libraries and APIs  
**Topic:** Version-Checking APIs  
**Module Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understanding how to store and verify passwords securely against offline guessing threats; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, work factors, hash upgrades, and login flow protection.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **library version**, **algorithm version**, **format version**, **cost parameters**, **input profile version**, and **credential version**.
2. Explain the role of **check_needs_rehash / password_needs_rehash / upgradeEncoding** APIs and why they differ from **password verification**.
3. Read trusted metadata from password verifiers to identify Argon2id, bcrypt, scrypt, or PBKDF2-HMAC while **bounding costs before KDF execution**.
4. Use library APIs rather than re-implementing cryptography; evaluate what the API handles versus what application policy must still enforce.
5. Perform password verifier upgrades **after successful verification**, using a fresh salt, current KDF policy, and **compare-and-swap (CAS)** to prevent overwriting concurrent password changes.
6. Design multi-version application rollouts, legacy hash migrations, pepper and Unicode policies, monitoring, rollbacks, and testing.
7. Identify **downgrade, algorithm confusion, rehash loop, enumeration, timing difference, and resource exhaustion** bugs.

## 1. Why does an application need a version-checking API?

A service may operate for many years. KDF parameters considered adequate early on can become insufficiently strong over time, or the system may transition from an older scheme to a modern choice.

Example:

~~~text
Years ago:
  bcrypt cost=10 for older users

Today:
  Argon2id chosen for new hashes
  with m/t/p benchmarked against server capacity

Account A: legacy bcrypt hash
Account B: Argon2id hash with older settings
Account C: Argon2id hash with current settings
~~~

A system needs to **verify legacy data** while **creating new records only under current policy**. This raises the question:

> After verifying an existing password, how do we know whether this verifier needs to be regenerated under the new configuration?

Many libraries provide APIs with names such as:

- **check_needs_rehash(encoded_hash)**.
- **password_needs_rehash(encoded_hash, algorithm, options)**.
- **upgradeEncoding(encodedPassword)**.
- Target-scheme / policy-version checks provided by authentication frameworks.

These APIs **compare the verifier's configuration against a target policy**; they do not know whether the user's password is valid.

### Three tasks to separate

| Operation | Inputs | Result | Requires plaintext password? |
| --- | --- | --- | --- |
| **Identify/parse** | Stored record | Scheme, format, cost metadata, or error | No |
| **Verify** | Stored verifier + candidate password | Match/mismatch or error | **Yes** |
| **Needs upgrade** | Stored verifier + new policy | Should a new verifier be created? | Usually **no** |
| **Rehash** | Verified password + new policy | New verifier with fresh salt/cost | **Yes** |

Version-checking APIs perform the **needs upgrade** step—they neither replace **verify** nor execute **rehash** themselves.

## 2. "Version" has multiple meanings: do not confuse them

A basic mistake is seeing a version number inside a hash and assuming it is the library version or security policy version.

| Version type | Example | What does it represent? | Used directly to decide rehash? |
| --- | --- | --- | --- |
| **Library/package version** | argon2-cffi version X, PHP runtime version Y | Software release | Not directly |
| **Algorithm version** | Argon2 PHC v=19 | Internal algorithm/format version | Can be one condition |
| **Algorithm variant** | argon2id, argon2i, bcrypt | Specific algorithm variant used | Yes, via allowlist |
| **Hash parameters** | Argon2id m/t/p; bcrypt cost | Cost of a specific verifier | Yes, compared with policy |
| **Record/schema version** | password-record-v2 | How the app stores metadata | Potentially, during format migrations |
| **Unicode input profile** | utf8-nfc-v1 | Text-to-bytes rule prior to KDF | Potentially, not stored by default in PHC |
| **Pepper key version** | pepper-key-2026-q4 | Auxiliary secret key required | Potentially, with separate rotation workflow |
| **Credential version** | account credential_version=17 | Sequence of credential updates in DB | Guards against races, **not** KDF cost |
| **Authentication policy version** | password-policy-v5 | Set of rules for new hashes and legacy verification | Authoritative comparison baseline |

### Argon2id example

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
          └──┘ └──────────────┘
         version  parameters
~~~

In this example:

- **argon2id** is the variant.
- **v=19** (decimal, corresponding to 0x13) is the Argon2 version recorded in the PHC string.
- **m=65536** normally represents memory in KiB in Argon2 format—approximately 64 MiB.
- **t=3** is the time cost; **p=1** is parallelism.
- Salt and digest are encoded in the following fields.

You cannot look at `v=19` and conclude the parameters are strong. Two hashes both bearing `v=19` can have **vastly different m/t/p**. Likewise, you cannot infer from `v=19` that the password was NFC-normalized.

### bcrypt example

~~~text
$2b$12$<encoded-salt-and-hash>
│   │
│   └── cost
└────── variant/prefix
~~~

bcrypt has historical prefixes like `2a`, `2b`, and `2y` depending on provider/ecosystem. A library supporting a prefix does not automatically mean **application policy permits it**. Likewise, **cost=12** is not a package version.

### PBKDF2 and scrypt example

There is no single PHC representation shared across all PBKDF2 or scrypt frameworks. A record might contain:

~~~text
PBKDF2-HMAC:
  scheme = pbkdf2-hmac-sha256
  iterations = [record iteration count]
  salt = [random bytes]
  dk_length = [derived-key length]

scrypt:
  scheme = scrypt
  N = [CPU/memory cost]
  r = [block-size parameter]
  p = [parallelization parameter]
  salt = [random bytes]
  dk_length = [derived-key length]
~~~

When checking versions, the application must understand **its framework's exact storage format**. Never assume every hash starts with a `$` prefix or infer schemes from digest length alone.

## 3. Version-checking APIs cannot "measure password age"

Several misconceptions must be eliminated:

**Misconception A:** a hash created in 2020 is definitely weak; a hash created in 2026 is definitely strong.

Creation time is administrative metadata. Protection depends on scheme/cost, password quality, salting, exposure, and attacker capabilities. An older hash **may** still satisfy policy, while a poorly created recent hash **can** be very weak.

**Misconception B:** if `check_needs_rehash` returns false, the account is definitely secure.

This function typically checks only **a subset of configuration parameters**. It does not know whether the password was breached, the database was stolen, MFA was bypassed, a buggy library generated poor salts, or a pepper was leaked.

**Misconception C:** if a hash lacks `v=19`, the system can edit the DB text to `v=19`.

No. Version can alter how the algorithm computes; **modifying metadata text does not produce a valid digest**. Rehashing requires a verified candidate password or a new password-setting flow.

**Misconception D:** simply upgrading the package dependency automatically strengthens everyone's password hashes.

No. Existing verifiers still carry old schemes, salts, and costs. The new library may **verify** them, yet will not replace them with new hashes unless the application runs an appropriate rehash flow.

## 4. States when comparing a verifier against policy

A boolean **needs_rehash** API is helpful, yet at the system layer a richer model is often needed:

| State | Meaning | Behavior |
| --- | --- | --- |
| **CURRENT** | Record meets current verifier creation policy | Verify normally; no rehash needed |
| **LEGACY_ALLOWED** | Old scheme/cost permitted for controlled verification | Verify accurately, then evaluate upgrade |
| **UPGRADE_REQUIRED** | Verifiable, but configuration is below target | Rehash after password is verified |
| **FORMAT_INVALID** | Syntax error or inconsistent metadata | Fail closed, alert; never guess blindly |
| **SCHEME_FORBIDDEN** | Scheme not in allowlist | Do not verify; route to recovery/migration |
| **COST_TOO_EXPENSIVE** | Metadata demands RAM/CPU beyond safe threshold | Reject before KDF and handle record |
| **NEWER_OR_STRONGER** | Record has a newer/different policy or higher cost | Never silently downgrade to older/lower settings |
| **INPUT_PROFILE_UNSUPPORTED** | Unknown Unicode or preprocessing version | Fail closed; do not try arbitrary variants |
| **PEPPER_VERSION_UNAVAILABLE** | Required older key is unavailable | Never drop pepper or switch to weak scheme |
| **REHASH_DEFERRED** | Password matched, but cannot write yet or conditions unmet | Keep state; retry safely on an appropriate login |

When an API returns only true/false, the application needs a surrounding **policy engine** or adapter to distinguish **needs upgrade**, **disallowed for verify**, and **must not downgrade**.

### Policies for accepting old hashes vs. creating new hashes are separate sets

~~~text
Allowed for VERIFY:
  argon2id v=19 within approved resource thresholds
  vetted legacy bcrypt prefixes/costs
  legacy PBKDF2-HMAC with valid metadata

Allowed for CREATE:
  argon2id v=19 with current m/t/p and fresh salt
~~~

This enables gradual migration. Do not keep creating new bcrypt hashes solely because the system still verifies legacy bcrypt hashes; and do not drop legacy verification support before having an account recovery plan.

## 5. A login flow with a version-checking API

~~~mermaid
flowchart TD
    A["POST login: identifier + password"] --> B["Validate size, source/global budget"]
    B --> C["Lookup account / resolve aliases"]
    C --> D["Account rate limit before KDF"]
    D --> E["Identify scheme and validate format/cost/input profile"]
    E --> F{"Record allowed for verify?"}
    F -->|No| X["Fail closed and internal telemetry"]
    F -->|Yes| G["Library verify using stored verifier"]
    G --> H{"Password matches?"}
    H -->|No| Y["Generic auth failure"]
    H -->|Yes| I["MFA, account status, risk policy"]
    I --> J{"Authentication conditions met?"}
    J -->|No| Z["Pre-auth or deny per policy"]
    J -->|Yes| K["Check needs-upgrade against target policy"]
    K --> L{"Should upgrade?"}
    L -->|No| M["Keep current verifier"]
    L -->|Yes| N["Rehash verified password, fresh salt"]
    N --> O["CAS update on credential version"]
    O --> P{"CAS succeeded?"}
    P -->|No| Q["Do not overwrite concurrent change"]
    P -->|Yes| R["Emit rehash audit event (distinct from password change)"]
    M --> S["Issue session if state still valid"]
    Q --> S
    R --> S
~~~

The diagram illustrates overall logic; the exact ordering among session issuance, event logging, and rehashing must fit the system's **transaction and session policy**. Most importantly: **never rehash before verification succeeds**, and never overwrite a newer credential from another request.

### Why check versions after verifying?

The needs-upgrade check itself may **not need the password** and can run earlier while inspecting metadata. However, **creating and writing a new hash is only safe after the password has been verified**.

If an app rehashes before verifying, an adversary could send a wrong password and trick the system into replacing the credential with a password of their choosing. That is a severe **account takeover**.

In environments with MFA, you may choose to persist the rehash only after all authentication factors pass, or after password verification with appropriate transaction/session semantics. Never let rehashing become a way to modify passwords on locked accounts.

## 6. Argon2id: `check_needs_rehash()` in `argon2-cffi`

Python's **argon2-cffi** library provides the **PasswordHasher** class with:

- **hash(password)**: creates a new encoded verifier including a random salt.
- **verify(encoded_hash, candidate)**: verifies a password against the stored verifier.
- **check_needs_rehash(encoded_hash)**: compares an encoded hash against the current `PasswordHasher`'s parameters.

A simple example:

~~~python
# Example: python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Illustrative m/t/p values, not mandatory config.
target = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,    # KiB (about 64 MiB)
    time_cost=3,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def create_hash(password: str) -> str:
    # Apply separate Unicode/password input policy.
    # PasswordHasher generates the salt automatically.
    return target.hash(password)

def verify_and_check(stored_hash: str, candidate: str) -> tuple[bool, bool]:
    # Production: scheme allowlist and cost bounds must be checked
    # before verification, which can consume significant RAM/CPU.
    try:
        matched = target.verify(stored_hash, candidate)
    except VerifyMismatchError:
        return False, False
    except (InvalidHashError, VerificationError) as exc:
        # Malformed records or backend errors must be handled internally.
        raise RuntimeError("Stored verifier invalid/unavailable") from exc

    if not matched:
        return False, False

    # This compares stored parameters against target settings.
    # It DOES NOT update the DB or prove a downgrade is safe.
    should_review_upgrade = target.check_needs_rehash(stored_hash)
    return True, should_review_upgrade


fixture_password = "test-only-unicode-café"
stored = create_hash(fixture_password)

ok, check = verify_and_check(stored, fixture_password)
assert ok
assert not check

bad, check_bad = verify_and_check(stored, "wrong-value")
assert not bad
assert not check_bad
~~~

### What does the API check?

`PasswordHasher.check_needs_rehash()` is designed to detect when **the parameters of an encoded Argon2 hash differ from the target `PasswordHasher` configuration**. For example, a hash created with lower memory/time will need rehashing under the new settings.

However, application policy must still evaluate:

- Does the record use the permitted **Argon2id variant**?
- Is there **abnormal metadata or cost above resource thresholds** before verifying?
- If the record already has higher cost than target, should it be **kept** rather than lowered?
- Did the **Unicode input profile** or pepper scheme change in ways this API does not track?
- When multiple hosts run different policies, which API is authorized to **write** new hashes?

**Important:** `check_needs_rehash` returning true means "parameters do not match target," not "the old hash is weaker than target in every respect." Never treat the boolean output as an automatic command to downgrade.

### Why shouldn't every controller parse m/t/p itself?

PHC strings have specific syntax and complex resource constraints. Applications should centralize logic inside a **password verifier adapter** built on a reviewed library/format parser rather than scattering custom regexes across controllers.

If `m/t/p` must be read before KDF execution to prevent DoS, build a minimal validation layer that is thoroughly tested/fuzzed and enforces a version/variant allowlist. **A library's verify API does not guarantee blocking all extreme cost metadata from a tampered DB.**

## 7. PHP: `password_needs_rehash()` and `password_verify()`

PHP provides high-level password hashing APIs:

- **password_hash()** to create a verifier.
- **password_verify()** to verify a candidate password.
- **password_needs_rehash()** to ask whether an encoded verifier matches a target algorithm/options.
- **password_get_info()** to inspect algorithm/options recognized by PHP.

Example using **Argon2id when supported by the PHP environment**:

~~~php
<?php
// Production must check provider/extension, version, options,
// and benchmark; values below are illustrative only.
$options = [
    'memory_cost' => 65536, // KiB per PHP Argon2 options
    'time_cost' => 3,
    'threads' => 1,
];

$targetAlgo = PASSWORD_ARGON2ID;
$plainCandidate = 'test-only-password';

// Create verifier with salt auto-generated by password_hash.
$storedHash = password_hash($plainCandidate, $targetAlgo, $options);

// Always verify before having authority to rehash.
if (!password_verify($plainCandidate, $storedHash)) {
    throw new RuntimeException('Authentication rejected');
}

$needsRehash = password_needs_rehash(
    $storedHash,
    $targetAlgo,
    $options
);

if ($needsRehash) {
    $replacement = password_hash($plainCandidate, $targetAlgo, $options);
    // Write $replacement via CAS on credential version.
    // Never blind-UPDATE and never log password/hash.
}
~~~

**PHP handles a crucial piece**: `password_verify` reads PHP-supported encoded hashes without needing to hash the candidate with a new salt to compare strings.

However, **`password_needs_rehash()` does not know account-level policies** such as MFA status, revoked sessions, reset purpose, or input profiles outside PHP's format. Nor does it replace checking whether a stored record has abnormal cost or uses a forbidden scheme.

### Regarding `PASSWORD_DEFAULT`

`PASSWORD_DEFAULT` is an option that can change in future PHP versions. While convenient for some apps, it also means:

- New-hash creation settings can change upon a runtime upgrade.
- An older PHP instance in a multi-instance deployment might fail to verify a new format created by another runtime version.
- Default costs may also change across releases.

If using `PASSWORD_DEFAULT`, maintain a **compatibility and capacity rollout plan** rather than assuming package versions are harmless. Even when specifying algorithm/options explicitly, update them per security policy and benchmarks.

### If using bcrypt in PHP

`PASSWORD_BCRYPT` can be selected with an explicit cost, but remember the **72-byte** behavior in legacy bcrypt and version-dependent library behavior. Never truncate passwords or rehash suffixes not proven to have participated in verification.

## 8. Java/Spring Security: `upgradeEncoding()`

In Spring Security, **PasswordEncoder** provides common operations:

- **encode(rawPassword)**: generates a new encoded password.
- **matches(rawPassword, encodedPassword)**: verifies.
- **upgradeEncoding(encodedPassword)**: indicates whether an encoded password needs upgrading per the encoder.

**Architecturally illustrative** example, not a complete Spring service:

~~~java
import org.springframework.security.crypto.password.PasswordEncoder;

public final class PasswordLoginService {
    private final PasswordEncoder encoder;
    private final CredentialRepository credentials;

    public PasswordLoginService(
            PasswordEncoder encoder,
            CredentialRepository credentials) {
        this.encoder = encoder;
        this.credentials = credentials;
    }

    public boolean verifyAndConsiderUpgrade(
            String accountId,
            CharSequence candidate) {

        CredentialSnapshot snapshot = credentials.read(accountId);

        // Production also needs format/scheme/cost allowlists,
        // rate limits, MFA, session policies, and input profiles.
        if (!encoder.matches(candidate, snapshot.encodedPassword())) {
            return false;
        }

        if (encoder.upgradeEncoding(snapshot.encodedPassword())) {
            String updated = encoder.encode(candidate);
            credentials.compareAndSwap(
                accountId,
                snapshot.credentialVersion(),
                snapshot.encodedPassword(),
                updated
            );
        }
        return true;
    }
}
~~~

**`CredentialRepository`/`CredentialSnapshot` are pseudocode types**, not built-in Spring classes. Implement DB transactions, account state checks, MFA, concurrency locking, and session policies before production use.

### DelegatingPasswordEncoder

A framework may support encoded formats prefixed with an ID, such as:

~~~text
{bcrypt}$2a$...
{argon2}...
{pbkdf2}...
~~~

These curly-brace prefixes are a **framework dispatch mechanism**, not a universal cross-provider standard. They only carry meaning within a specific configured encoder map.

A common setup:

- **matches()** routes to an allowed encoder based on the record's ID.
- **upgradeEncoding()** determines whether the encoding is no longer the target encoding or needs a cost upgrade.
- **encode()** creates a new verifier with the active encoder.

Never configure a default fallback "no-op encoder" or "plaintext encoder" for unknown IDs to preserve compatibility. That creates a **password authentication downgrade** path.

### Caution about default API implementations

Upgrade-checking methods can have different default implementations across interfaces, providers, and versions. Never assume **every `PasswordEncoder` actually checks cost**. Always test the exact encoder configured in your project.

## 9. Other framework APIs: compare semantics, not just names

Beyond Python/PHP/Java, frameworks may use names such as:

- **needsRehash** in some framework hash facades.
- **must_update** or a setter hook inside `check_password` in certain password hasher systems.
- **isOutdated**, **requiresUpgrade**, or an adapter-provided equivalent.

Different or similar names do not guarantee identical semantics.

| Question when reading API docs | Why does it matter? |
| --- | --- |
| Does the function require the candidate password? | Needs-upgrade usually inspects metadata only; verify needs the password |
| On a corrupt record, does it return true/false or throw? | Prevents treating malformed formats as actionable rehash requests |
| Does it compare **algorithm** or only **parameters**? | Might miss bcrypt → Argon2id migrations |
| Does it treat parameters **higher than target** as "outdated"? | Prevents cost downgrades |
| Can newer library versions parse older hashes? | Migration compatibility |
| Does it cover pepper, Unicode profile, or record schema? | Usually not |
| Does it auto-rehash upon valid verification? | Need to understand side effects, transactions, and races |
| Do defaults change across releases? | Avoids rehash loops and incompatible deployments |

**Do not equate "version checking" with "checking package CVEs."** Tracking package versions and security advisories is supply-chain governance; checking whether a password verifier needs an upgrade is a **per-record** policy decision.

## 10. Policy version: model it at the application layer

A system supporting multiple verifier types should store its **active password policy** in a structured way.

~~~text
CURRENT_PASSWORD_POLICY:
  id: auth-password-policy-2026-v3
  create_scheme: argon2id
  argon2_variant: id
  argon2_version: 19
  memory_cost_kib: [benchmarked value]
  time_cost: [benchmarked value]
  parallelism: [benchmarked value]
  salt_length: [per policy]
  hash_length: [per policy]
  unicode_input_profile: utf8-nfc-v1
  pepper_scheme: [if used]
  pepper_key_version: [if used]

VERIFY_ALLOWLIST:
  legacy argon2id under max resources
  vetted legacy bcrypt
  legacy scrypt/PBKDF2 if the system genuinely has them
~~~

Each field represents a distinct decision:

- **Policy ID** supports auditing/rollouts and comparisons when multiple services issue hashes.
- **Scheme/variant/version** determines which verifiers are permitted.
- **Cost/salt/hash length** defines newly created configurations.
- **Input profile** defines how Unicode text converts to bytes.
- **Pepper scheme/key ID** identifies the system secret used during verification.

Every library does not have to embed the policy ID inside the encoded hash. It can live in an external **metadata column**; what matters is ensuring metadata and the encoded verifier never contradict each other.

### Do not compare only the policy ID string

A record labeled with a new policy ID yet containing low-cost bcrypt **must not be trusted as secure**. Always validate **concrete metadata** and record integrity.

Conversely, a legacy record lacking a policy ID may still hold a valid scheme and cost. Establish a plan to classify legacy records via trusted provenance/format rather than blindly stamping a new policy ID onto everything.

## 11. Beware of downgrades: lower cost vs. higher cost

Suppose one deployment's Argon2id target uses 64 MiB memory cost, while an older record uses 128 MiB. If the library API merely checks **"differs from target configuration,"** it may report "needs rehash."

That **is not proof the older record is weaker**. A record consuming more memory can impose higher brute-force costs along that axis, though time cost, parallelism, version, and environment also matter.

~~~text
Hash record:
  Argon2id v19, m=131072 KiB, t=3, p=1

New target on instance A:
  Argon2id v19, m=65536 KiB, t=3, p=1

API "parameters differ" may return true.
Do not automatically infer it should be replaced with m=65536.
~~~

### Upgrade policy needs an explicit ordering

- If a hash belongs to a **forbidden scheme**, never leave it untouched merely because its cost is high.
- If the approved target is **stronger** than the legacy config per policy, upgrade after verification.
- If a record has a **different configuration where strength ordering is unclear**, retain it or route to policy review rather than converting blindly.
- If a record demands too much RAM to verify safely, never execute the KDF solely because its cost is high; require protected reset/step-up instead.
- If application instances carry different target policies, **never let them rehash back and forth** on every login.

**Argon2id `m/t/p` has no trivial weak-to-strong ordering based on individual numbers alone.** Parameters must be evaluated as benchmarked, approved configurations rather than asserting security by comparing single fields arbitrarily.

## 12. Bound costs before calling the verification API

One risk of multi-version support is **stored metadata driving KDF resource usage**.

Example of an abnormal record:

~~~text
$argon2id$v=19$m=999999999,t=999,p=8$...
~~~

If the application passes this directly to verification, the library may attempt to allocate RAM/CPU far beyond budget.

Design requirements:

1. Limit **total record length** prior to parsing.
2. Accept only allowlisted **algorithms/variants/versions**.
3. Validate syntax and metadata encoding with a reviewed parser.
4. Enforce **min/max cost or approved legacy configurations**; never accept an arbitrary `m/t/p` tuple.
5. Limit service-wide **KDF concurrency**.
6. Enforce account/source/global admission limits prior to the KDF.
7. When a record exceeds resource caps, **fail closed** and route to recovery/ops handling; never edit `m/t/p` text and verify.
8. Distinguish format errors from password mismatches in internal telemetry while returning non-enumerating public responses.

Do not turn this into re-implementing parsers and cryptography from scratch. If the library API lacks safe pre-verify metadata reading, the adapter may need a minimal parser that is thoroughly tested, fuzzed, and reviewed against the official format.

### Why not just trust the database?

The database is protected by access controls, yet can still hold bad data after migrations, corruption, or integrity incidents. A password hash is also **data that directly drives CPU/RAM consumption during verification**. Input validation therefore remains necessary at the verifier's trust boundary.

## 13. Rehash after verification: fresh salt, never mutate metadata

A proper workflow:

~~~text
stored = legacy bcrypt hash
candidate = user-supplied password

verify_bcrypt(stored, candidate) → true
policy_check(stored) → NEEDS_UPGRADE
argon2id_hash(candidate, fresh_random_salt, target_params) → new_hash
CAS update DB → success or conflict
~~~

**Never manually alter** encoded records like this:

~~~text
WRONG:
  bcrypt cost "$2b$10$..." → edit text to "$2b$12$..."
  Argon2id m=32768 → edit text to m=65536
  PBKDF2 iterations=100000 → change metadata to 600000
~~~

KDF output depends on parameters and salt. Altering metadata without recomputing the digest prevents the hash from verifying.

**Every rehash must use a fresh salt** generated by a CSPRNG or the library. Never reuse the old salt just because it is "the same password"; the goal is a new verifier under the active scheme and cost.

### Rehashing is not changing a password

When a user uses the **same password** and only the algorithm upgrades from bcrypt to Argon2id or the cost increases, that is a **password verifier rehash**. Do not automatically send a "Your password was changed" alert as if the user chose a new secret.

Emit a **security audit event** for the rehash and track migration metrics. If a specific policy requires notifying users of security upgrades, describe the action accurately.

## 14. CAS and credential version: never overwrite newer password changes

Two requests can run concurrently:

~~~text
T0  Login A reads legacy bcrypt hash, credential_version=10
T1  Password change B creates Argon2id hash of new password
T2  B commits credential_version=11
T3  A finishes verifying old password and wants to rehash
T4  If A runs a blind UPDATE → overwrites B's new password
~~~

The safe approach is **compare-and-swap**:

~~~sql
-- Illustrative SQL.
UPDATE account_credentials
SET password_verifier = :new_encoded_hash,
    password_scheme = :target_scheme,
    input_profile = :new_input_profile,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_hash;
~~~

Treat the rehash write as successful only if **exactly one record** updated. If 0 records updated:

- Do not retry a blind UPDATE.
- Do not overwrite the newer record using the old password.
- Re-check the latest credential/session state before issuing a session.
- Defer rehashing to a later valid login, or follow an approved recovery workflow.

**CAS using `credential_version`** protects DB write consistency. It is completely distinct from Argon2 PHC `v=19` and from `password-policy-v3`.

### Should rehashing increment `credential_version` and invalidate sessions?

This is an **application-specific decision**. Some systems version every verifier write; others separate **`verifier_revision`** from **`password_secret_changed_version`** so rehashing does not accidentally revoke all sessions or trigger password-change alerts.

If one version field drives revocation, rehashing will carry side effects. Design carefully to avoid unintended mass session revocations. Regardless of design, updates must still **guard against concurrent password resets and changes**.

## 15. Unicode input profiles are a separate version

Password hashing libraries operate on text or bytes depending on the API. In Unicode, **the same visual character** can have multiple code-point representations.

Example:

~~~text
Composed:
  "é"         → U+00E9      → UTF-8 C3 A9

Decomposed:
  "e" + U+0301              → UTF-8 65 CC 81

If NFC is applied consistently:
  both representations produce identical bytes before KDF.
~~~

A profile such as **utf8-nfc-v1** may be current policy, whereas older records used **utf8-raw-v0**.

**Argon2id's `check_needs_rehash()` does not know the Unicode profile** if stored in a metadata column outside PHC. To upgrade profiles:

1. Verify using the **stored profile of the old hash**.
2. After valid verification, normalize the candidate under the **new profile**.
3. Create a new KDF verifier with a fresh salt.
4. Update **hash + profile ID** together in a CAS transaction.
5. Never try raw, NFC, NFKC, lowercasing, and accent-stripping simultaneously hoping one branch matches.

### Legacy 72-byte bcrypt

Many legacy bcrypt implementations use only the **first 72 bytes** of a password. A candidate longer than 72 bytes can report valid verification even though the suffix never entered hash computation.

Therefore, even when **`needs-upgrade = true`**, never automatically convert the full long candidate into Argon2id as though the suffix had been verified. Identify the exact legacy behavior, and require step-up or controlled password reset when needed.

**Version checks cannot undo historical truncation.** They only signal configuration differences; migration logic must account for legacy verifier limitations.

## 16. Pepper versions and secret managers: not just hash cost

Some systems use a **pepper**: an extra secret managed outside the password DB, such as in a secret manager, KMS, or HSM.

A record may store **`pepper_key_id`** without storing the secret itself. When rotating peppers, password verifiers may need to be regenerated under the new scheme/key.

~~~text
Stored record:
  algorithm = argon2id
  KDF params = current
  input_profile = current
  pepper_key_id = pepper-v1

Current policy:
  pepper_key_id = pepper-v2

KDF parameters may be unchanged,
yet policy rotation still requires handling.
~~~

The default `check_needs_rehash` API of an Argon2id library **does not automatically know** application-layer pepper models.

### Proper workflow

- Define the **pepper scheme** before/after the KDF, explicitly versioned and reviewed.
- Verify older records using the **exact older key** from the secret manager while still permitted.
- Generate a verifier under the new key/scheme only after the password is verified.
- Plan to retain older keys during migration along with revocation procedures for incidents.
- If the KMS lacks a key, **fail closed**; never drop the pepper and verify against a weaker hash.
- When using an HSM with APIs that execute operations without exposing raw keys, evaluate the supported scope.

Never concatenate pepper + password via an unversioned formula lacking domain separation; that easily causes encoding bugs and scheme confusion.

## 17. Why shouldn't you try every algorithm when version checking fails?

A common anti-pattern:

~~~python
# WRONG EXAMPLE: do not use for authentication.
def insecure_verify(candidate, stored):
    if try_argon2(candidate, stored):
        return True
    if try_bcrypt(candidate, stored):
        return True
    if try_pbkdf2(candidate, stored):
        return True
    if try_sha256(candidate, stored):
        return True
    return False
~~~

Problems:

- A corrupt record might accidentally hit a disallowed verifier.
- A fast single-round SHA-256 branch enables **downgrade**.
- Every wrong request can execute multiple expensive KDFs, causing **CPU/RAM DoS**.
- Timing differences leak record/scheme metadata.
- Verification behavior becomes nondeterministic, hard to audit, and hard to migrate.
- Clients may try to influence the algorithm via submitted fields.

Better approach:

~~~text
server-validated stored metadata
    ↓
validate scheme/version/format/cost
    ↓
allowlist dispatch to exactly one verifier
    ↓
verify candidate once using stored profile
    ↓
mismatch, success, or specific data error
~~~

If a record does not belong to a valid scheme, the system **must not invent fallbacks to rescue logins**. Use data investigation and recovery procedures.

## 18. Changing library state and rehash loops

A subtle operational hazard occurs when multiple application instances have **different target configurations**:

~~~text
Instance A:
  argon2id m=65536, t=3, p=1

Instance B:
  argon2id m=32768, t=4, p=1

Account logs in via A:
  A sees hash from B "differs from target" → rehashes for A

Next login via B:
  B sees hash from A "differs from target" → rehashes for B

Bouncing back and forth, wasting CPU/RAM and DB writes.
~~~

Prevention:

1. Maintain a **single authoritative password policy**, explicitly versioned, centrally configured, and deployed in a controlled manner.
2. Validate the target policy on each instance; alert on drift.
3. Prevent older instances from **writing new hashes under older policies** once the target has officially advanced.
4. Separate **allowed for verify** from **allowed for create**.
5. For phased rollouts, use a **server-controlled write gate/feature flag** to enable writing the new format only after all necessary nodes can verify it.
6. Never automatically lower parameters just because `check_needs_rehash` reports differences.
7. Monitor rehash rates and accounts rehashed repeatedly in short windows.

### Library defaults can also introduce drift

A library can change **default parameters** across releases. If an application relies on defaults across instances and upgrades packages unevenly, target policies drift unpredictably.

For password hashing, configure explicit benchmarked parameters or bind to a reviewed policy profile rather than assuming runtime defaults stay constant.

## 19. Multi-version rollouts: verify first, create later

When changing hash formats or schemes, roll out in two phases:

**Phase A — Read/verify capability:**

- All relevant auth service versions understand the new format.
- Supporting libraries/providers are deployed.
- Cost validation, rate limits, and concurrency guards are in place.
- Test fixtures verify both old and new hashes.
- Broad creation of new hashes is not yet enabled.

**Phase B — Create hashes under the new target:**

- Enable new hashing for signup, password change, and reset.
- Enable rehashing after successful verification if safe.
- Monitor verification failure rates, cost, latency, RAM, and CAS conflicts.
- Rollback plans recognize that records **already written in the new format** may not be supported by older app versions.

### Rollbacks must not break data compatibility

Suppose only 10% of instances are upgraded to support Argon2id; if they begin creating Argon2id hashes while 90% of instances only know bcrypt, users will experience **random login failures** depending on load balancing.

Compatibility testing must verify:

- Can older nodes read new hashes?
- Can older nodes stay verify-only or avoid creating hashes?
- Must all providers upgrade before migration?
- Is temporary traffic shifting or sticky routing needed?
- On rollback, how will already-committed new hashes be handled?

Never alter PHC strings or change prefixes to trick older providers. That is not a migration solution.

## 20. Version checking in multi-service architectures

An organization might run:

- Auth API.
- Password service / identity provider.
- Mobile backend.
- Admin service.
- Background workers handling password resets.
- Customer support tooling.

If all of them can **create password verifiers**, they must all honor the exact same target policy. Ideally, minimize the places allowed to create verifiers by establishing a **central password service** or unified adapter with a clear API contract.

Example contract:

~~~text
create_password_verifier(password, input_profile_context)
  → encoded_hash, scheme, policy_id, credential_metadata

verify_password(stored_record, candidate)
  → verified | mismatch | invalid_record | backend_failure

assess_password_verifier(stored_record, target_policy)
  → current | upgrade_required | forbidden | invalid | resource_blocked

rehash_after_verified_password(candidate, observed_record, policy)
  → new_record (not yet persisted)

compare_and_swap_credential(observed_version, new_record)
  → updated | conflict
~~~

Outcomes should be represented by **meaningful enums**, not a single boolean covering every scenario.

### Who may invoke version-checking APIs?

Any trusted process authorized to read metadata can **assess upgrade needs** without the original password. However, **executing a rehash** requires a verified candidate password or an authorized password-setting flow.

Never expose a public endpoint like:

~~~text
POST /rehash-account
{"account_id":"victim","new_password":"attacker-value"}
~~~

without re-authentication. That is an unauthorized password-change endpoint, not a "maintenance API."

## 21. Observability: measuring migration without leaking secrets

A hash upgrade campaign needs progress visibility **without storing plaintext passwords or full hashes** in telemetry.

| Metric/event | Purpose |
| --- | --- |
| **password_verifier_scheme_total** | Distribution of records by scheme/variant |
| **password_verifier_policy_status_total** | Counts of current, legacy, forbidden, and invalid records |
| **password_rehash_attempt_total** | Attempts to upgrade after verification |
| **password_rehash_success_total** | Successful CAS updates |
| **password_rehash_conflict_total** | Conflicts from concurrent credential changes |
| **password_rehash_deferred_total** | Deferred upgrades due to policy or outages |
| **password_kdf_verify_duration_seconds** | p50/p95/p99 verification latency by scheme family |
| **password_kdf_inflight** | Concurrent KDF runs, tracking RAM pressure |
| **password_kdf_resource_denied_total** | Records with abnormal costs or exceeding budget |
| **password_policy_drift_detected_total** | Nodes running mismatched target policy versions |
| **password_verifier_invalid_total** | Corrupt or disallowed records |
| **password_legacy_remaining_estimate** | Aggregate migration progress estimate |

Never attach **passwords, hashes, peppers, tokens, raw emails, or account IDs** as metric labels. Use bounded labels such as scheme, outcome, policy version, region, or approved tenant tiers.

Internal security audits may need account IDs or correlation IDs for investigation, but must enforce separate access controls, retention, and data protection.

### When should alerts fire?

- Login failure rates spike after deploying a new library.
- An account is rehashed repeatedly in an abnormal pattern.
- Higher Argon2id costs saturate the KDF pool.
- Forbidden/invalid scheme records surge.
- CAS conflicts spike due to race bugs.
- A node on an old target policy is still writing new verifiers.
- A KMS/pepper key version becomes unavailable.
- Legacy bcrypt/PBKDF2 percentages stop dropping despite valid logins.

Alert thresholds must reflect organizational scale and operational targets; there is no single universal rehash SLA across all apps.

## 22. Testing version-checking and migration APIs

The test suite should span **four layers**: library APIs, policy adapters, DB writes, and end-to-end authentication.

### Test matrix

| Test case | Expected result |
| --- | --- |
| Argon2id hash just created with target | `check_needs_rehash` returns false |
| Argon2id hash with permitted old parameters | Detected as needing upgrade after valid verification |
| Wrong password against upgrade-eligible hash | No rehash and no DB write |
| Hash with differing parameters that are stronger/ambiguous | Not automatically downgraded merely because bool is true |
| Valid Argon2id `v=19` record | Parsed/verified per policy |
| Argon2i or Argon2d record | Verified only if legacy allowlist permits |
| Malformed/truncated PHC | Fails closed with distinct internal error |
| Huge PHC `m/t/p` | Blocked prior to KDF |
| Valid legacy bcrypt prefix/cost | Verified with proper provider, then rehashed if policy allows |
| Legacy bcrypt password >72 bytes | Unverified suffix is not silently rehashed |
| scrypt `N/r/p` exceeding resource cap | Rejected per policy |
| PBKDF2 PRF/iterations outside allowlist | Never blindly tries other schemes |
| DB scheme column conflicts with encoded verifier | Classified as conflict; never falls back |
| Same password hashed twice | Fresh salts yield two distinct encoded verifiers |
| Composed/decomposed Unicode under NFC profile | Uses exact stored policy |
| Legacy raw UTF-8 hash | Verified with legacy profile; controlled migration |
| Old permitted pepper key version | Verified with exact key and evaluated for rotation |
| Missing pepper key / KMS outage | Fails closed; never drops pepper |
| Rehash concurrent with password change | CAS does not overwrite new password |
| Rehash concurrent with password reset | CAS does not overwrite reset |
| Rehash after verify while MFA incomplete | Does not prematurely issue full session |
| Two instances with different target policies | Drift detected; no rehash loop |
| Old node receives format written by new node | Compatibility tested before rollout |
| Library rollback after writing new hashes | Plan exists for verification or recovery |
| Login to nonexistent account | No obvious account enumeration via timing/throttling |
| Many concurrent KDF executions | Concurrency/RAM budgets respected |
| Metrics and logs | Contain no passwords, raw hashes, or peppers |
| Library check API throws error | Never swallowed as verify success or auto-rehash |
| Library version changed while keeping policy | Does not alter cost/config uncontrollably |
| Rehash completed | Distinct audit event; not masqueraded as password change |

### Required fixtures

A fixture set should contain **purpose-built synthetic hashes**:

1. Current Argon2id.
2. Legacy low-cost Argon2id.
3. Argon2id with higher cost than target to test anti-downgrade policy.
4. Legacy bcrypt with short ASCII password.
5. Legacy bcrypt with Unicode near/over 72 bytes to detect truncation.
6. Legacy PBKDF2-HMAC or scrypt if genuinely supported by the system.
7. Malformed hashes, unknown schemes, unsupported Argon2 variants.
8. Records switching Unicode profiles.
9. Records with old or invalid pepper key IDs.
10. Two credential versions to test CAS.

**Never use real user passwords** or production dumps as fixtures. Do not commit raw peppers/keys in test repositories either; use controlled dummy keys and test accounts.

## 23. Exercise: designing `UpgradeDecision` instead of a bare boolean

The following Python-like architectural exercise is **pseudocode** focused on decision modeling, not implementing cryptography.

~~~python
from dataclasses import dataclass
from enum import Enum

class UpgradeStatus(Enum):
    CURRENT = "current"
    UPGRADE_REQUIRED = "upgrade_required"
    LEGACY_ALLOWED = "legacy_allowed"
    FORBIDDEN = "forbidden"
    INVALID = "invalid"
    RESOURCE_BLOCKED = "resource_blocked"
    MANUAL_REVIEW = "manual_review"

@dataclass(frozen=True)
class Policy:
    policy_id: str
    create_scheme: str
    input_profile: str
    target_argon2_params: tuple[int, int, int]
    pepper_key_id: str | None

@dataclass(frozen=True)
class StoredCredential:
    scheme: str
    encoded_hash: str
    input_profile: str
    pepper_key_id: str | None
    credential_version: int

def assess_version(record: StoredCredential, policy: Policy, validators):
    # validators is a reviewed adapter for libraries/formats.
    parsed = validators.identify_and_validate(record)

    if parsed.invalid:
        return UpgradeStatus.INVALID

    if not validators.within_resource_bounds(parsed):
        return UpgradeStatus.RESOURCE_BLOCKED

    if not validators.is_allowed_for_verify(parsed):
        return UpgradeStatus.FORBIDDEN

    if parsed.scheme != policy.create_scheme:
        return UpgradeStatus.LEGACY_ALLOWED

    if record.input_profile != policy.input_profile:
        return UpgradeStatus.UPGRADE_REQUIRED

    if record.pepper_key_id != policy.pepper_key_id:
        return UpgradeStatus.UPGRADE_REQUIRED

    comparison = validators.compare_against_target(parsed, policy)

    if comparison == "equal":
        return UpgradeStatus.CURRENT
    if comparison == "approved_upgrade":
        return UpgradeStatus.UPGRADE_REQUIRED
    if comparison == "ambiguous_or_stronger":
        return UpgradeStatus.MANUAL_REVIEW

    return UpgradeStatus.INVALID
~~~

### Why return an enum?

- **CURRENT:** no further action needed.
- **UPGRADE_REQUIRED:** once password is verified and policy permits, create a new hash.
- **LEGACY_ALLOWED:** verifiable, yet requires a legacy-scheme migration plan (possibly extra steps).
- **FORBIDDEN/INVALID:** never attempt arbitrary fallbacks.
- **RESOURCE_BLOCKED:** never execute uncontrolled expensive KDFs.
- **MANUAL_REVIEW:** never assume a strength ordering across differing parameter tuples.

The example also highlights the **boundary between metadata and crypto**. The `validators` object is supplied by vetted libraries/frameworks/adapters, not ad-hoc regexes embedded inside this function.

### What is still missing for production code

- Format-compliant parser/validator/allowlist implementations.
- Rate limits, KDF semaphores, error handling, and auditing.
- Password verification and MFA enforcement.
- Database compare-and-swap, transactions, and session state.
- Valid Unicode profile and pepper scheme handling per record.
- Anti-account-enumeration and timing-leak policies.
- Library/KMS outage handling.

**Never copy pseudocode and treat it as a complete secure API.**

## 24. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing Argon2 `v=19` with `argon2-cffi` version | Wrong security posture conclusions | Distinguish algorithm vs. library |
| Checking only for an `argon2id` prefix | Misses overly low or huge costs | Validate variant/version/cost/format |
| Assuming `needs_rehash=true` means the password matched | Rehashing wrong passwords or account takeover | Verify first, upgrade afterward |
| Comparing new and old hashes by string equality | Fresh salt causes mismatch even on valid passwords | Use the verify API |
| Editing `m/t/p/iterations` text in the DB | Digest mismatch breaks login | Generate new verifier from verified password |
| Assuming higher cost than target must be lowered | Unintended security downgrade | Let policy define upgrade direction |
| Relying on unpinned library defaults | Policy drift across multi-version deploys | Explicit policy/profile |
| Parsing PHC independently in every controller | Format bugs, bypasses, and DoS exposure | Centralized adapter with reviewed parser |
| Letting clients choose algorithm/profile | Algorithm confusion and downgrades | Dispatch from stored record |
| Trying MD5/SHA256 on unknown records | Opens weak authentication branch | Fail closed and run separate recovery |
| Rehashing immediately upon reading an old record | No verified password available yet | Never rehash before authentication |
| Rehashing via `UPDATE` without CAS | Overwrites recent password changes/resets | Compare-and-swap on credential revision |
| Not versioning Unicode input | Old logins can fail silently | Bind input profile to each record |
| Blindly upgrading bcrypt >72 bytes to Argon2id | Locks in an unverified suffix | Step-up or policy-driven reset |
| Dropping pepper during KMS outages | Authentication downgrade | Fail closed and handle outage |
| Enabling new hash creation before all nodes can verify | Random login failures | Verify-first, write-later rollout |
| Marking rehash as `password changed` | False alerts and unintended session revocations | Separate audit events and version semantics |
| Not capping KDF concurrency | CPU/RAM exhaustion across accounts | Admission control + semaphore |
| Putting full encoded hashes in metrics | Exposes auth data / PII | Aggregate metrics and restricted audits |
| Assuming `check` API returning false guarantees security | Ignores reuse, breaches, MFA | Defense-in-depth |

## 25. Scenario exercises

A system is migrating from bcrypt to Argon2id. Existing password verifiers fall into three groups:

- **Group A:** bcrypt `cost=10`, stored for many years.
- **Group B:** Argon2id `v=19` with `m=32768 KiB, t=3, p=1`.
- **Group C:** Argon2id `v=19` with `m=131072 KiB, t=3, p=1`.

The new target benchmarked for a cluster is Argon2id `v=19, m=65536 KiB, t=3, p=1`. Two application versions run side by side; the older version uses a different target.

### Question 1. Which groups definitely share the target's algorithm version?

**Hint:** Both B and C carry Argon2id `v=19` in the example. However, their **`m`** parameter differs from target. Never use `v=19` alone to conclude whether rehashing is needed.

### Question 2. Can Group A get a new Argon2id hash as soon as the app reads the DB?

**Hint:** No. The application does not possess the original password to derive a new verifier. It must successfully verify a candidate password or execute an authenticated password reset flow.

### Question 3. Why can Group B be upgraded to target?

**Hint:** If B is in the legacy allowlist, passes format/resource bounds, and the password verifies, the app can create a new Argon2id hash under target with a fresh salt and CAS-update.

### Question 4. For C, could `check_needs_rehash` return true? Should `m` be lowered automatically to 65536?

**Hint:** An API comparing configurations may return true. Never infer that C is weaker. Policy must evaluate it and prevent automatic downgrades.

### Question 5. If the older application version cannot verify the new hashes, what happens?

**Hint:** A user may log in through a new node, get rehashed, and then fail to log in through an older node. Roll out verify-first before enabling create/rehash.

### Question 6. If the user changes their password concurrently while a login rehash is running, how does CAS help?

**Hint:** Prevents the login request from overwriting the newer password verifier. When the version changes, the stale rehash must not commit.

### Question 7. If a record has `m=999999999`, should you call verify and catch the error?

**Hint:** No. Enforce resource bounds **before the KDF**, because even a single request could trigger exhaustion.

### Question 8. If the library check returns false yet the pepper key rotated, does the record still need attention?

**Hint:** Possibly yes. KDF APIs do not track application-level pepper versions; the app must evaluate pepper scheme/rotation outside hash metadata.

### Question 9. Why is logging a rehash event different from logging `password changed`?

**Hint:** Rehashing only replaces the password verifier for **the same verified secret**. The user did not select a new password, so falsely notifying "password changed" is misleading.

### Question 10. If consecutive logins keep rehashing the same account, what should be investigated?

**Hint:** Policy drift across instances, differing library defaults, encoder format mismatches, repeated CAS failures, or buggy `check-needs-rehash` logic.

## 26. Self-check questions

**1. Does a version-checking API verify whether a password is correct?**  
No. It typically compares stored metadata against target policy. Password verification is a separate step.

**2. Does Argon2 PHC `v=19` mean the hash uses modern cost parameters?**  
No. Cost parameters `m/t/p` must be checked separately.

**3. Is the library version the same as the hash version?**  
No. Packages can change while existing hashes retain old versions and costs.

**4. If `check_needs_rehash` returns true, can you rehash directly from the old encoded hash?**  
No. You need a verified candidate password or an authorized reset.

**5. Why does a new hash normally differ from an old hash even with the same password and parameters?**  
Because a **fresh salt** is generated by a CSPRNG.

**6. Why shouldn't a needs-upgrade API automatically downgrade hashes whose cost differs from target?**  
Because "different" does not mean "weaker"; policy must define valid upgrade directions.

**7. When legacy bcrypt and Argon2id coexist, how should the verifier be selected?**  
From trusted scheme/format metadata and a server allowlist; never from a client-sent algorithm parameter.

**8. Why must cost metadata be bounded before verification?**  
To prevent corrupt or tampered records from forcing excessive CPU/RAM usage.

**9. Why is CAS needed during rehashing?**  
To avoid overwriting concurrent password changes or resets.

**10. When should new hash creation be enabled in a multi-node rollout?**  
After all required nodes support verifying the new format and compatibility has been tested.

**11. Does Argon2id's `check-needs-rehash` automatically detect Unicode profile changes?**  
No, if the profile is stored outside the encoded hash; the application must evaluate that version separately.

**12. When the pepper KMS is unavailable, should you fall back to hashing without pepper?**  
No. Fail closed and handle the outage per policy without opening a weak authentication path.

## Key takeaways

**A version-checking API answers "does this password verifier still conform to our target configuration?", not "is the entered password valid?", and it does not upgrade the hash itself.** Distinguish library version, algorithm/PHC version, variant, work factors, Unicode input profile, pepper version, and credential version. Read records using a reviewed parser/adapter, accept only **allowlisted schemes**, and block abnormal costs **before running the KDF**. When upgrading, **verify the password successfully → apply anti-downgrade policy → create a new hash with a fresh salt → CAS update**. Roll out **verify-first, create-later** across instances to prevent rehash loops and compatibility failures. Maintain Argon2id/scrypt/bcrypt/PBKDF2, rate limits, KDF concurrency, MFA, and session management: a version-checking API is just one link in a secure authentication system.

## References

- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — `hash`, `verify`, and `check_needs_rehash`.
- [PHP — password_needs_rehash](https://www.php.net/manual/en/function.password-needs-rehash.php) — comparing an encoded hash's algorithm/options against target settings.
- [PHP — password_verify](https://www.php.net/manual/en/function.password-verify.php) — verifying passwords against stored hashes.
- [PHP — password_get_info](https://www.php.net/manual/en/function.password-get-info.php) — inspecting algorithm/options in PHP-supported hashes.
- [Spring Security PasswordEncoder Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/crypto/password/PasswordEncoder.html) — `encode`, `matches`, and `upgradeEncoding`.
- [Spring Security Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html) — `DelegatingPasswordEncoder`, schemes, and migration.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, peppers, work factors, and verifier upgrades.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login verification, throttling, MFA, and enumeration mitigation.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — managing and rotating system secrets.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 algorithm, versions, parameters, and memory-hardness.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — `N/r/p` and scrypt properties.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC and metadata.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets, authenticator management, and online attack defenses.
