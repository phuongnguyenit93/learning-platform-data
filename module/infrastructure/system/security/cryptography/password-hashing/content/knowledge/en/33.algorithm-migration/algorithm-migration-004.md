# Proactive Rehashing: Upgrading Password Hashes Under Control Without Losing Login Access

**Proactive rehashing** (*proactive password rehashing*) is the practice of **actively identifying password hash records that no longer meet current protection policies, planning, and triggering the creation of secure replacement hashes**. The goal may be moving from an outdated algorithm to Argon2id, increasing work factors, changing library/format versions, or adjusting pepper management. Proactive rehashing does not mean running a job that scans the database and simply "re-hashes" every stored hash string.

**Fundamental constraint:** to produce a standard password hash of a password using a new algorithm, the system **must know the valid plaintext password at the time of hashing**. A stored bcrypt, PBKDF2, or SHA-256 digest cannot be "decrypted" back into the original password and converted to Argon2id. Consequently, proactive rehashing must rely on **moments when the user validly supplies their password again** (login, password change), a **verified password reset**, or a separately evaluated specialized transition workflow.

This lesson belongs to the **Algorithm Migration** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords securely against offline guessing, distinguishing one-way password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning work factors, upgrading hashes, and securing login flows. This lesson focuses on **how to design a proactive rehashing campaign**: assessing existing records, choosing security targets, selecting triggers, executing with fresh salts, preventing race conditions, monitoring progress, and safely handling inactive accounts.

> **Proper rehash:** `newHash = PasswordKDF(plaintextPassword, freshSalt, approvedParameters)`. Given only `oldHash`, you cannot replace it with a standard hash of the same plaintext without an additional user step supplying and proving the password.

## 1. Why Rehash Instead of Keeping Hashes Forever?

A password KDF makes each offline password guess resource-intensive. However, a once-acceptable configuration can grow too weak as hardware and attack capabilities evolve, or when an older algorithm is found unsuitable.

For example, an application may have spanned multiple generations:

~~~text
Generation 1: SHA-256(password)                  # Wrong for human passwords
Generation 2: PBKDF2-HMAC-SHA256, salt, few rounds  # Has KDF, outdated cost
Generation 3: bcrypt, salt, approved cost        # Has 72-byte cap to manage
Generation 4: Argon2id, fresh salt, current m/t/p
~~~

Records spanning multiple generations create **uneven protection**. When a database is copied, attackers can target accounts with fast hashes or low work factors first. Therefore, the application must:

- **Stop generating more weak hashes** by updating hash creation APIs for new credentials.
- **Verify old records** during a controlled transition window.
- **Create replacement hashes** when valid plaintext is available, using fresh CSPRNG salts and current policy.
- **Steadily reduce old record counts**, with a dedicated strategy for long-inactive accounts.
- **Retire old algorithm support paths** once no verifiable records remain and policy permits.

Proactive rehashing is not merely bumping an iteration count. It is a **migration of credential data and authentication behavior**, requiring compatibility, consistency, and safe rollback.

## 2. Distinguishing Proactive Rehashing, Lazy Rehashing, and Password Changes

| Concept | When Does It Occur? | Needs Plaintext? | Does the User's Password Change? |
|---|---|---|---|
| **Lazy / opportunistic rehash** | When a user validly logs in and the hash needs an upgrade | **Yes**: the password just verified | Usually **no**, if encoding policy is preserved |
| **Proactive rehash program** | The system **plans and triggers** upgrade opportunities via login/change/reset, flags records needing action, and tracks progress | **Yes** for creating the replacement hash | Not necessarily, if the old plaintext is verified and still safe |
| **Password change** | An authenticated user sets a new secret | **Yes**: the new password | **Yes**, per policy |
| **Password reset** | A user proves recovery authority and sets a new secret | **Yes**: the new password | **Yes** |
| **Force reset** | The system requires the user to set a new secret before full access | **Yes** upon completing reset | **Yes** |
| **Wrapping/double-hashing old hashes** | Processes existing hash data with another layer | Not necessarily | **No**; not a standard rehash of plaintext |

**Proactive** describes **how the upgrade plan is organized and triggered**, not bypassing the mathematical limit of one-way password hashes. A system can proactively announce new policies, guide users to secure authentication flows, or force resets based on risk; yet it cannot declare all hashes converted to Argon2id overnight without plaintext.

### Illustrative Comparison

~~~text
old = bcrypt(P, salt_old, cost_old)

RIGHT:
  P is entered by user in an authorized flow
  bcrypt.verify(P, old) == true
  new = Argon2id(P, salt_new, m, t, p)

NOT a standard conversion:
  new = Argon2id(bytes(old), salt_new, m, t, p)
~~~

The second expression hashes the **old hash string or bytes**, not the password `P`. It requires a bespoke two-layer verification protocol and introduces unique limitations and attack surfaces. Never silently substitute it for proper migration.

## 3. Security Objectives and Threat Model

A rehashing campaign should start by asking: **what risk is being reduced?**

| Risk | What Rehashing Helps With | What It Does Not Solve on Its Own |
|---|---|---|
| Future hash database leak | **New** records use stronger KDF/cost/salt | **Old** hash copies already stolen before migration |
| Old hash uses fast/unsalted algorithm | After replacement, verification relies on a proper KDF | Possibility that passwords were already cracked from old copies |
| Weak or leaked passwords | Increases guessing cost on new hashes | Does not make an **already-known** secret secret again |
| Password reuse on other services | Current stored hash is harder to crack offline | Adversaries can still try plaintext leaked elsewhere |
| Login with stolen password | Does not directly stop if adversary knows plaintext | Requires MFA, rate limits, anomaly detection, session management |
| Support bypassing MFA/recovery | Does not directly protect support workflows | Requires proper recovery policies and approvals |
| KDF CPU/RAM overload | Not solved merely by increasing cost | Requires rate limits, KDF semaphores, and capacity planning |

If the driver is **old password hashes already having been copied**, rehashing the same plaintext may be insufficient. Adversaries still hold the old copy for offline guessing. If they recover `P` from that copy and the user still uses `P`, no matter how strong the new hash is, it won't stop them from trying `P` online or elsewhere. **When passwords risk exposure, consider forcing an actual secret change**, alongside session management and MFA.

## 4. Inventorying Records Before Designing the Campaign

To act proactively, the system must know **which hash types it holds**. Some legacy records may lack full metadata; never infer configurations solely from digest string length.

### Data to Inventory

- Algorithm: Argon2id, bcrypt, scrypt, PBKDF2-HMAC, or unrecommended legacy forms.
- Version/format: PHC string, Modular Crypt Format, custom schema.
- Parameters: `m/t/p`, cost, `N/r/p`, PRF/iterations/`dkLen`.
- Salt: presence, length, representation, independence across records.
- Encoding/Unicode policy: raw UTF-8, NFC, or legacy rules.
- Pepper policy/version: if present, how keys are managed and legacy verify worked.
- Credential age/version, last authentication, disabled or forced-reset state.
- Cohort risk: privileged accounts, long-inactive accounts, suspected compromised accounts.

**Inventorying does not require reading plaintext passwords**, exporting hash lists to personal laptops, or sending real hashes to vendors. Aggregates by algorithm/cost/risk group usually suffice for planning.

### Example Cohort Grouping

| Group | Status | Appropriate Action |
|---|---|---|
| A | Argon2id matching current policy | Avoid unnecessary rehashing |
| B | Older Argon2id, lower memory/time cost | Rehash when valid plaintext is available, prioritized by risk |
| C | Valid bcrypt/PBKDF2/scrypt needing standard upgrade | Verify legacy via allowlist, then rehash |
| D | Fast unsalted hash or unknown metadata | Assess high risk; consider requiring reset rather than long-term acceptance |
| E | Account inactive for months | Flag as needing upgrade and trigger safe flow at next access |
| F | Hash linked to confirmed plaintext leak or suspected ATO | Prioritize **plaintext rotation**, not just cost bumps |

When inventorying, note that **inactivity duration** differs from **password age**. An account with no logins for a year might still hold active sessions or API tokens; check every access path.

## 5. Selecting the Target Policy and Storage Format

The new policy should describe **how records will be created** and **how old records remain verified**.

| Component | Policy Specification Needed |
|---|---|
| New algorithm | E.g., Argon2id or organization-approved algorithm |
| Salt | Fresh CSPRNG salt per **hash creation**, typically generated by high-level library |
| Work factor | Parameters benchmarked on real infrastructure |
| Format | PHC or versioned self-describing format/schema |
| Encoding | Versioned UTF-8/normalization policy |
| Pepper | Yes/no, key version, and rotation plan if used |
| Legacy verify | Allowlist of old algorithms/costs, end-of-support date |
| Rehash rule | Conditions flagging a record as needing upgrade |
| Concurrency rule | CAS/credential version and conflict behavior |
| Forced reset | When plaintext exposure risk exists or legacy cannot be verified safely |

### There Is No Cross-Algorithm Equivalent Cost

| KDF | Cost Representation | Transition Notes |
|---|---|---|
| **Argon2id** | Memory `m`, time `t`, parallelism `p` | Memory-hard; limit concurrent tasks |
| **bcrypt** | Exponential cost factor | Many implementations process only **first 72 bytes** of password |
| **scrypt** | `N/r/p`, `dkLen` | Memory-hard; CPU/RAM pressure varies by config |
| **PBKDF2-HMAC** | PRF, iterations, `dkLen` | Mostly CPU-bound; lacks equivalent memory hardness |

You cannot say "bcrypt cost 12 equals Argon2id t=3" without concrete measurements and evaluation. New costs must follow approved organizational guidelines/standards, real latency/CPU/RAM benchmarks, and load limits.

### Self-Describing Format

A schematic Argon2id PHC example:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
~~~

This string is an **illustrative placeholder**, not a valid hash. KDF metadata sits inside the string to verify using the exact creation parameters. Fields like `encodingPolicyId` or `pepperKeyVersion` may require metadata fields **outside the PHC string** depending on library and architecture.

## 6. Proactive Rehash Trigger Strategies

Do not rely on a single strategy for all account cohorts. Combine multiple opportunities:

### 6.1. On Successful User Login

This is usually the most convenient opportunity: the plaintext password was sent over TLS, the verifier checked it against the old hash, and the app can generate a new hash.

~~~text
1. Read current credential/version.
2. Verify password using old record's algorithm, salt, and cost.
3. Complete authentication/account/MFA conditions per policy.
4. If upgrade needed: hash verified plaintext under new policy, fresh salt.
5. CAS-update record if version has not changed.
6. Never treat rehash as complete if CAS fails.
~~~

This path is called *rehash on login*; the program becomes **proactive** when backed by coverage policies, tracking un-upgraded accounts, prioritizing risk groups, and addressing accounts that no longer log in.

### 6.2. When the User Proactively Changes Their Password

When a user selects a new plaintext password, **always create the new hash using current policy**. Never continue issuing legacy bcrypt/PBKDF2 merely because the prior record used that algorithm.

This simultaneously migrates the algorithm and, more importantly, **rotates the actual secret**. The change flow should enforce risk-based reauthentication and appropriate MFA.

### 6.3. When the User Completes a Password Reset

Once a reset/recovery token passes TTL, purpose, and single-use verification, hash the new password under current policy with a fresh salt. Re-verify reset eligibility in the final transaction and handle old sessions/tokens per policy.

### 6.4. Campaigns Inviting or Requiring Users to Upgrade

For rarely active accounts, applications can send **notifications via trusted channels** or prompt users on next access:

- Encourage re-login to trigger rehash if the old hash remains safe enough for the transition window.
- Force a password change if grounds exist that plaintext may have leaked or the legacy hash is too weak.
- Use recovery flows rather than picking a new password on the user's behalf.
- Provide proper support paths when MFA/email is lost without creating support bypasses.

A **background DB-scanning job** can **flag records needing rehash, schedule notifications, or set forced resets**. It **cannot generate a valid Argon2id hash of the old password from the digest alone**.

## 7. Designing an Observable Migration Lifecycle

~~~mermaid
flowchart TD
    A["Inventory credential algorithms/costs"] --> B["Finalize new policy and risk groups"]
    B --> C["Stop generating legacy hashes"]
    C --> D["Enable bounded legacy verifiers"]
    D --> E{"Valid plaintext from authorized flow?"}
    E -->|Yes, login/change/reset| F["Verify authority + factors per policy"]
    F --> G{"Record needs rehash?"}
    G -->|No| H["Continue normal authentication"]
    G -->|Yes| I["Create new hash with fresh salt/cost"]
    I --> J["CAS credential_version in DB"]
    J --> K{"Commit succeeded?"}
    K -->|Yes| L["Mark migrated, emit non-sensitive metric"]
    K -->|No| M["Discard temp hash, don't overwrite newer credential"]
    E -->|Not yet| N["Mark pending / contact or require reset by risk"]
    N --> O["Wait for user authentication/recovery completion"]
    O --> E
    L --> P["Track coverage and retire legacy when eligible"]
    M --> P
    H --> P
~~~

The diagram highlights two layers: **proactive orchestration by the system** and **actual hashing occurring only when valid plaintext is available**. No arrow goes directly from "read old hash" to "generate standard hash of plaintext" without user verification.

## 8. Per-Credential State Model

A single `needs_rehash` field can help, but should not be the sole source of truth if it can go stale.

~~~text
account_credential:
  account_id
  encoded_password_hash
  encoding_policy_id
  pepper_key_version            # if any
  credential_version
  password_changed_at
  account_security_epoch

rehash_policy_decision:
  account_id
  observed_credential_version
  target_policy_version
  decision_reason_code
  decision_state                # pending / not_needed / completed / reset_required
  evaluated_at
~~~

This is a **conceptual schema**, not a mandatory table layout. When reading a record, the server must still **validate actual metadata against current policy**, as a `completed` flag from an earlier campaign may be obsolete once policy changes again.

### Important States

| State | Meaning | Considered Migrated? |
|---|---|---|
| `NOT_NEEDED` | Hash already satisfies current policy | Yes, under that policy |
| `PENDING` | Record needs upgrade, no valid plaintext yet | **No** |
| `IN_PROGRESS` | Generating new hash outside transaction | **No** |
| `COMPLETED` | New hash committed with right metadata | Yes |
| `CONFLICT` | CAS failed due to concurrent credential change | Do not count attempt as success |
| `RESET_REQUIRED` | Needs new password or recovery before full access | Does not auto-complete |
| `BLOCKED_FOR_REVIEW` | Anomaly in hash/migration requires review | No |

Never clear `RESET_REQUIRED` simply because an **email was sent**, nor mark `COMPLETED` right after calling `hash()` before the DB commits.

## 9. Legacy Verification Must Continue Under Control

The login path needs to verify legacy records using **stored salt, algorithm, and cost**, while bounding accepted hash types:

~~~text
if hash starts with approved Argon2id format:
    verify with Argon2id library using stored m/t/p and salt
else if approved bcrypt format:
    verify with bcrypt library using stored cost and salt
else if approved PBKDF2 record:
    verify with stored PRF/iterations/salt/dkLen
else if approved scrypt record:
    verify with stored N/r/p/salt/dkLen
else if explicitly supported legacy algorithm:
    verify only within narrowly documented transition policy
else:
    fail closed / require controlled recovery
~~~

**Never let clients specify algorithms/costs on verify.** Server-read record metadata must also pass schema and allowlist validation; malformed strings or huge parameters must not allocate unbounded server RAM.

For fast unsalted legacy hashes, brief verification support may be necessary so users can log in and transition, yet **never create new legacy records**. If hashes risk prior exposure, policy may enforce resets instead of extending reuse of the same plaintext.

### Never Compare Digests Short-Circuiting at the First Differing Byte

When verifying low-level KDFs, use timing-safe comparison APIs such as `hmac.compare_digest` or equivalent primitives after checking format/length. High-level hasher libraries typically provide `verify`; prefer using them.

**Timing-safe digest comparison does not make the entire endpoint constant-time**: legacy/Argon2id branches, existing/nonexistent accounts, differing KDF latencies, and DB queries still require system-level account enumeration and rate-limiting controls.

## 10. Python Example: Detecting Policy Drift and Conditional Rehash

The example uses `argon2-cffi`. It **illustrates a current Argon2id branch and rehashing older Argon2id to a new configuration**; migrating from bcrypt/PBKDF2/scrypt to Argon2id requires adding approved legacy verifiers.

~~~python
from dataclasses import dataclass
from argon2 import PasswordHasher, Type, exceptions

# Illustrative parameters only; benchmark on actual system.
CURRENT = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


@dataclass(frozen=True)
class Credential:
    account_id: str
    encoded_hash: str
    encoding_policy: str
    version: int


def verified_argon2id(stored: Credential, candidate: str) -> bool:
    # Record format, algorithm, and cost must be validated beforehand.
    # Example covers only when old encoding policy matches current.
    try:
        return CURRENT.verify(stored.encoded_hash, candidate)
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False


def try_proactive_rehash_after_auth(
    stored: Credential,
    valid_plaintext: str,
    fully_authenticated: bool,
    credential_repository,
) -> bool:
    if not fully_authenticated:
        return False

    if stored.encoding_policy != "utf8_nfc_v1":
        # Do not silently alter password semantics in this example.
        return False

    if not CURRENT.check_needs_rehash(stored.encoded_hash):
        return False

    # Hash generates fresh salt; DO NOT hold DB transaction during KDF.
    replacement = CURRENT.hash(valid_plaintext)

    # Version check stops older requests from overwriting new passwords.
    return credential_repository.compare_and_swap_password_hash(
        account_id=stored.account_id,
        expected_version=stored.version,
        replacement_hash=replacement,
        encoding_policy="utf8_nfc_v1",
    )
~~~

**Contract of the example:**

- `valid_plaintext` must be plaintext **properly verified** against `stored` in a legitimate auth flow; **never** pass unverified request input straight to rehash.
- `fully_authenticated` represents completed authentication (including MFA when required), not a client-supplied flag.
- The repository is an illustrative interface; compare-and-swap must **atomically increment version**, verify suitable account state, and handle conflicts.
- This function checks only Argon2id policy; determining an old hash's algorithm and acceptance belongs outside the raw verifier.
- Real deployments need **concurrent KDF limits**, rate limits, and infrastructure error policies.

Never use `check_needs_rehash()` as a password verification step. It checks only hash metadata against current hasher parameters; a hash "needing rehash" **does not prove** the user entered the right password.

## 11. Multi-Algorithm Orchestration Pseudocode

Here is a fuller illustrative workflow covering bcrypt/PBKDF2/scrypt/Argon2id:

~~~text
function loginAndMaybeUpgrade(identifier, submittedPassword, context):
    enforceInputLimitsAndRateLimit(identifier, context)
    account, credential = lookupAccountAndCredential(identifier)
    record = credential if account else approvedDummyCredential
    requireAllowedAlgorithmAndBoundedCost(record)

    withBoundedKdfPermit():
        matches = approvedVerifierFor(record.algorithm).verify(
            record,
            encodeByStoredPasswordPolicy(submittedPassword, record)
        )

    if not account or not matches or not accountMayAuthenticate(account):
        return genericLoginFailure()

    partialAuth = startRestrictedAuthenticationState(account)
    if account.requiresMfa:
        requireSuccessfulMfaWithBoundedChallenge(partialAuth)

    # Authentication and account/security epoch state must be valid at grant time.
    requireCurrentAccountPolicyAllowsSession(account)

    if migrationPolicy.requiresNewPlaintextSecret(record):
        # Exposed password risk: don't just rehash the same password.
        markResetRequiredAndUseRestrictedRecoveryFlow(account)
        return restrictedNextStep()

    if migrationPolicy.needsRehash(record):
        withBoundedMigrationKdfPermit():
            replacement = currentHasher.hash(
                encodeByApprovedTargetPolicy(submittedPassword)
            )   # Fresh CSPRNG salt.

        result = credentialStore.compareAndSwap(
            accountId = account.id,
            expectedCredentialVersion = record.version,
            expectedAccountSecurityState = allowedStateForMigration,
            newHash = replacement,
            newPolicyVersion = currentPolicy.version
        )

        if result == CONFLICT:
            # Credential may have changed; never overwrite.
            discardReplacement()
            recheckSecurityStateBeforeIssuingSession()
        else if result == COMMITTED:
            recordMigrationMetricWithoutSecrets()

    return issueSessionOnlyIfAllCurrentChecksPass()
~~~

The pseudocode separates **authentication state** from **rehash state**. When rehash fails on CAS conflict, the old password must not automatically grant a session if credentials or security epochs changed. If migration KDF hits resource errors, policy must explicitly choose **reject / coordinate retry / allow verified session** based on risk—never skip password or MFA checks.

### Key Design Question: Rehash Before or After MFA?

Password verification must precede knowing whether MFA is needed, yet **computing the extra new hash** can wait until full authentication completes. That reduces rehashes triggered by attackers holding a password without MFA, and avoids updating credentials prior to full assurance. Each product picks placement per policy; **never issue a full session before MFA just to finish rehashing**.

## 12. Atomic CAS Updates and Avoiding Stale Writes

Rehashing uses heavy KDFs, so avoid holding transactions or DB locks while computing Argon2id. Procedure:

1. Read credential along with `credential_version`.
2. Verify valid password against old hash.
3. Hash with new policy **outside the transaction** under bounded resource permits.
4. In a short transaction, conditionally update if credential version and security state remain unchanged.
5. On conflict, discard the temporary hash and never overwrite.

SQL example:

~~~sql
UPDATE account_credentials
SET encoded_password_hash = :new_encoded_hash,
    encoding_policy_id = :new_encoding_policy,
    credential_version = credential_version + 1,
    password_hash_policy_version = :new_policy_version
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_hash_policy_version = :observed_policy_version;
~~~

If the update affects **0 rows**, the credential likely changed. Never reissue it with empty predicates or reset versions to "force the write." In multi-table/multi-service setups, verify account state and handle post-commit outboxes/metrics.

### Classic Race Condition

~~~text
T1: Request A logs in with P_old, verifies successfully.
T2: Request B resets password to P_new and commits version=8.
T3: Request A finishes computing Argon2id(P_old, salt_new).
T4: Unconditional update by A -> resurrects old password.
T5: A updates WHERE version=7 -> 0 rows, no overwrite.
~~~

**CAS is not the only safeguard**: subsequently issued sessions and tokens must still check the latest account security epoch/credential version, especially if a reset happens mid-login.

## 13. Do Not Turn Old Hashes Into New Hashes via Double Hashing

A common proposal when aiming to "migrate the whole DB immediately":

~~~text
oldHash = PBKDF2(password, oldSalt, oldIterations)
wrapped = Argon2id(oldHash, newSalt, newParameters)
~~~

**This result is not** `Argon2id(password, newSalt, ...)`. To verify, the server must reproduce `oldHash` first and then apply Argon2id to it; both the legacy KDF and its salt/cost versioning stay embedded in the protocol.

Why not call it a completed migration?

- If **a copy of `oldHash` was stolen earlier**, adversaries still attack **that `oldHash`** offline at the old work factor. Wrapping new data does not erase leaked copies.
- Without clear versioning/verification, backends may accept wrong formats, corrupt accounts, or accidentally open downgrade paths.
- Encoding quirks, 72-byte bcrypt truncation, or legacy prehashes are inherited.
- Auxiliary peppers/keys and salts across layers must be kept distinct.
- An extra layer can raise costs against attackers who steal only the new DB in **certain threat models**, yet does not equal standard plaintext KDF migration and must be evaluated separately.

**Never build custom double-hashing to avoid asking users to log in or reset passwords.** If an organization has special reasons for a temporary wrapper layer, it requires reviewed protocols, complete metadata, sunset criteria, and accurate reporting noting that records still carry legacy dependencies.

## 14. Long-Inactive Accounts: The Bottleneck of Proactive Rehashing

Most login-driven rehash programs show a **flattening coverage curve**: daily users upgrade early, while inactive accounts keep old hashes for a long time.

Options to weigh:

| Measure | When Appropriate | Trade-offs |
|---|---|---|
| Wait for next login to rehash | Old hash remains safe during transition | Zero progress on inactive accounts |
| Notify inviting login/password change | Shorten lifespan of old hashes | Emails may bounce; avoid looking like phishing |
| Force reset on next login | Hash fails acceptable risk level or password may be leaked | Higher support load; requires reliable recovery |
| Restrict inactive account privileges until policy met | High-privilege accounts or risk events | Risk of false lockouts; needs recovery channel |
| Disable/close expired accounts per policy | Accounts without business value | Must handle data, user rights, and applicable laws |
| Bulk rehash from `oldHash` | **Not standard migration** | Still lacks plaintext; never count in rehash-complete KPIs |

### Avoiding "Reset Spam"

Do not fire thousands of reset links indefinitely merely because a scanner saw `needsRehash=true`. Use quotas, cooldowns, deduping, and official channels. An inactive user's email may no longer belong to them; avoid transferring recovery ownership to unverified new emails/phones provided by strangers.

### For Privileged Accounts

Set shorter deadlines for hash upgrades and enforce strong reauthentication, factoring in **recovery when MFA is lost**. Never create support shortcuts disabling MFA via personal info just to meet migration KPIs.

## 15. Migrating from bcrypt: 72-Byte Cap and Legacy Data Notes

Many traditional bcrypt libraries process only **the first 72 input bytes**, not 72 visible characters. Sharing the first 72 bytes with differing tails can produce identical verification outcomes in some implementations.

If a user set a password longer than 72 bytes in an older system, the flow:

~~~text
bcrypt.verify(submittedFullPassword, legacyHash) == true
-> Argon2id.hash(submittedFullPassword)
~~~

can transition to a plaintext password **different from the secret bcrypt actually verified**. This requires assessment: the backend cannot reverse-derive the exact plaintext the user originally intended from a truncated bcrypt hash.

Practical measures depending on workflow:

- Identify exact bcrypt library behavior at hash creation time.
- Distinguish byte length from character count / UTF-16 code units.
- For legacy records with truncation or uncertain encoding risk, ask **users to deliberately set a new password**, verifying identity and communicating clearly.
- Do not silently prehash passwords with SHA-256 to work around 72 bytes without an approved, versioned protocol.
- After moving to Argon2id, allow passphrases consistent with byte/Unicode policies and KDF budgets.

**Never abruptly alter legacy verify policies** in ways that lock out old users. The goal is moving them to a well-defined new secret without perpetuating weak behavior or pretending old passwords had the length users assumed.

## 16. Unicode/Encoding: Rehashing Could Alter the Password Itself

Suppose the old app hashed `UTF8(rawPassword)`, while the new policy wants `UTF8(NFC(rawPassword))`. Visually identical strings can have different bytes:

~~~text
Precomposed "é":       U+00E9          -> C3 A9
"e" + combining acute: U+0065 U+0301   -> 65 CC 81
~~~

When merely raising the work factor, rehashing should normally **preserve the encoding policy** so the accepted password set does not shift unexpectedly.

If changing normalization at the same time:

1. Read `encodingPolicyId` of the old record.
2. Verify the user's password under the **old policy**.
3. Assess which equivalent strings collapse when moving to NFC/NFKC.
4. Decide whether the user must confirm or explicitly set a new password.
5. Hash with fresh salt and approved policy, storing the corresponding version.
6. Plan for legacy records lacking metadata that cannot be reliably verified.

**Never sequentially test raw, trim, lowercase, NFC, and NFKC just to make verification pass.** It widens accepted passwords, runs costly KDFs, leaks timing differences, and obscures which policy a record belongs to.

## 17. Pepper/KMS: Key Migration and Algorithm Migration Are Separate Operations

If the system uses a **pepper** or KMS/HSM HMAC, the rehash program must verify records under the **old key version** and hash under the **new key version** when policy requires.

| Situation | Operational Rule |
|---|---|
| Pepper stored strictly outside DB | Separate access controls; never put peppers inside hash records |
| Old pepper active during migration | Allow only authorized verifiers per record version |
| Pepper compromised | Assess exposed hash scope; may need rotation and risk-based resets |
| KMS/HSM unavailable | **Never omit the pepper** and create unprotected "temporary" records |
| New pepper yet old hash unverifiable | Use recovery/reset flows at appropriate assurance levels |
| Library changes pepper protocol | Assess byte encoding, HMAC/KDF order, and compatibility plan |

**Do not assume every high-level Argon2id API supports all pepper mechanisms**, or that secrets fetched from a secret manager never linger in application memory. If an API returns raw secrets to the process, heap/core dumps may capture them.

Changing KDF algorithms and rotating peppers together adds complexity: diagnosing verify errors across parameters, key versions, and Unicode becomes hard. Separate them into distinct steps if security allows; if forced to run concurrently during an incident, plan explicit testing and observability.

## 18. KDF Capacity and DoS Risk During Proactive Rehashing

During a login migration, **two KDF computations** may occur:

~~~text
1. Verify old hash (bcrypt/PBKDF2/scrypt/Argon2id).
2. New hash (Argon2id, fresh salt, current cost).
~~~

Latency and resources rise during active coverage growth. If a login fails, **never** run migration hashing because no verified plaintext exists, though the old verification itself still incurs cost.

Suppose a new Argon2id hash configures roughly **64 MiB** memory cost per op and allows **6** concurrent ops: configured working memory approximates \(6\times64=384\ \mathrm{MiB}\), **excluding heap, native overhead, HTTP parsers, and OS**. This is purely an illustrative calculation, not a standard sizing config.

### Controls

- Cap concurrent KDF runs, separating **verify** slots and **migration hash** slots if needed.
- Bounded queues; never keep plaintext passwords in durable queues.
- Rate-limit before verification by source/account/policy and service-wide.
- Benchmark p50/p95/p99, CPU, RAM/RSS, queue latency, and login burst resilience.
- Prioritize legitimate login access and degrade safely if migration KDF lacks capacity temporarily.
- Never fall back to direct SHA-256 or lower costs just because canary migration started.
- If DB records are tampered with to declare absurdly huge costs, validators must reject before allocating memory.

### Fail Closed or Continue Login If Only the Rehash Step Fails?

**No single answer fits every case.** If the old password verified, MFA passed, and policy permits login during the transition window, the system can **record pending status and grant the valid session** when failure occurred solely in creating the upgraded hash. If policy dictates upgrading or resetting **before granting full access**, never bypass that condition. In either case, **never** skip password verification/MFA or write weak hashes as a "workaround."

## 19. Phased Rollout and Non-Downgrading Rollback

Algorithm transitions on large systems require **phases**, not updating all credentials at once:

### Phase 0 — Inventory and Verification Readiness

- Aggregate hash/cost groups and risk profiles.
- Identify legacy formats and representative test vectors.
- Ensure all running app versions can **verify the new format** before writing new hashes, especially during rolling deployments.
- Prepare metrics and remediation paths for locked-out accounts.

### Phase 1 — Halt Legacy Hash Issuance

- All registration/change/reset paths use the new policy hasher.
- Verify consistency across web/mobile/API/support paths.
- Enable new hash writes only after the service fleet can verify them.

### Phase 2 — Rolling Rehash

- Enable for a controlled **canary** subset of accounts/instances.
- Bound migration KDF slots and monitor latency/errors.
- Ramp rollout percentage once metrics meet thresholds with no lockout signals.

### Phase 3 — Handle Unmigrated Accounts

- Outreach/assistance for inactive accounts.
- Force reset when risk exceeds thresholds or specific security mandates apply.
- Maintain time-boxed, permissioned, monitored legacy verifiers.

### Phase 4 — Close Compatibility Window

- Confirm no remaining legacy records **require login access**, or approved recovery paths exist.
- Remove legacy write/verify paths per approved plan.
- Retain audit docs without retaining unnecessary secrets or hash copies.

### Understanding Rollbacks Properly

Deployment issues may require **halting new hash creation** or throttling rehash rates. Yet **rollbacks must never overwrite migrated accounts with old hashes** just so an older build can read them, as that lowers protection and could resurrect changed passwords.

If the fleet cannot yet read new Argon2id hashes, you cannot simply "change the cost back in the database." Multi-format verification must ship **before** enabling new-format writes.

## 20. Metrics for Evaluating the Program

| Metric | Meaning | What Must Not Be Inferred |
|---|---|---|
| Total accounts by algorithm/cost | Measures remaining legacy scope | Does not imply all accounts remain active |
| Share of new hashes meeting policy | Measures credential data coverage | Does not prove plaintext was never leaked |
| Share of eligible logging-in users migrated | Quality of login-driven rehash path | Not representative of inactive accounts |
| CAS conflict rate | Tracks change/reset/rehash contention | CAS conflicts are not errors to retry via overwrites |
| Migration latency p50/p95/p99 | Tracks login impact | Do not optimize by lowering work factors |
| KDF CPU/RSS/queue wait | Monitors CPU/RAM capacity | Managed heaps rarely reflect native KDF memory |
| Legacy verify error rate | Spots incompatibilities/corrupt formats | Never log plaintext to investigate |
| Forced reset completion rate | Measures progress when new secrets are required | Sent emails do not equal changed passwords |
| Post-rollout support tickets | Surfaces lockouts/UX issues | Separate migration bugs from abuse attacks |
| Accounts still using banned algorithms | Tracks residual risk | Never "solve" by deleting records while users retain entitlements |

### Conceptual Dashboard Layout

~~~text
CURRENT_POLICY_COVERAGE      86.2%  (illustrative)
LEGACY_LOGIN_ELIGIBLE         8.1%
INACTIVE_REQUIRES_ACTION      5.7%
MIGRATION_CAS_CONFLICT_RATE   0.3%
P95_EXTRA_LOGIN_LATENCY       140 ms
KDF_CONCURRENCY_UTILIZATION   62%
~~~

All numbers are illustrative. Define denominators clearly: are disabled/closed accounts included, how many credentials per user exist, do credentials have password fallbacks or only passkeys? Never treat a pretty ratio as absolute security proof.

**Measure via metadata** rather than shipping plaintext or full password hashes to analytics. Never log raw passwords, reset tokens, peppers, or TOTP secrets.

## 21. Risks Around Account Enumeration, MFA, and Recovery

Proactive rehash paths can accidentally create side channels:

- Legacy-hash accounts take different verification times than new Argon2id accounts.
- Existing accounts run KDFs while nonexistent accounts return errors immediately.
- After matching passwords, extra rehash work slows responses.
- Messages like "you need an upgrade" can leak account existence or risk posture.

Coordinated controls:

1. Neutral login/reset responses regarding account existence.
2. Rate limits by account/source/flow, service-wide quotas, and anomaly monitoring.
3. Avoid unbounded KDF runs or arbitrary `sleep` calls just to "equalize" timing.
4. Never create full sessions solely on password match when MFA is required.
5. Recovery codes, reset tokens, and MFA/email changes carry policies distinct from rehash; never skip them.
6. If users forget old passwords, **never ask support to read plaintext/OTPs via tickets** to help migrate; use secure reset/recovery.

**Rehashing must never silently disable MFA, alter recovery emails, or revoke all sessions** without policy justification. Conversely, if migration occurs during an account takeover incident response, session/token revocation may need to run **independently** of the hash upgrade.

## 22. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Running bulk `Argon2id(oldHash)` and claiming migrated | Hashed old digest, not plaintext | Rehash from valid password or reset |
| Trying to decrypt bcrypt/PBKDF2 to recover passwords | Password hashes are one-way derivations | Impossible; user must supply password |
| Reading old hash and editing parameters in-record | Digest no longer matches parameters | Create fresh hash from valid plaintext |
| Generating fresh salt while verifying old hash | Cannot match stored hash | Verify with stored old salt and cost |
| Reusing old salt when generating new hash | Breaks per-creation independence | Fresh CSPRNG salt |
| Missing algorithm/version fields | Unclear which verifier applies | Self-describing format / versioned schema |
| Letting clients choose algorithm/cost | Downgrade or DoS | Server-side policy and validation |
| Deleting old verifiers before accounts migrate | Locks out valid users | Phased rollout and recovery |
| Deploying new Argon2id writes before all instances verify | Rolling fleet rejects logins | Deploy readers before writers |
| Writing rehash without CAS | Resurrects old password during concurrent change/reset | Credential version and conditional transaction |
| Running Argon2id inside long DB-locking transactions | Increases contention and timeout risk | Compute KDF outside transaction; brief CAS |
| Rehashing right after password match ignoring MFA | Extra load and updates before assurance | Trigger per policy, often after sufficient auth |
| Lowering cost when migration raises load | Newly created hashes are weak | Cap concurrency/capacity |
| Putting plaintext passwords in queues "to rehash later" | Exposes secrets and extends lifetime | Hash within controlled request scope |
| Silently changing Unicode policy when only bumping cost | Alters accepted password set | Separate versions/migration policies |
| Keeping suspected leaked passwords after incidents | Old copies remain crackable | Consider forced reset to change plaintext |
| Counting reset invite emails as migrated accounts | No new hash committed | Measure DB state / committed CAS |
| Rolling back by restoring legacy hashes | Downgrades and risks resurrecting credentials | Halt rollout; never downgrade |
| Dropping pepper on pepper/KMS errors | Writes weaker-protected hashes | Fail closed; approved contingency flow |
| Logging hashes and passwords to debug migration | Exposes sensitive data | Synthetic test vectors, secret-free metrics |

## 23. Practical Scenarios

### Scenario A — Finishing Migration with a Single Script

An app has 200,000 bcrypt records and wants a script to convert all hashes to Argon2id overnight without contacting users.

**Analysis:** Without valid plaintext, a script cannot produce standard `Argon2id(password)`. A job can only classify, mark pending, or apply separately evaluated auxiliary controls; the right strategy is rehashing on login/change/reset and handling inactive accounts under explicit policy.

### Scenario B — Successful Login Concurrent with Password Reset

Request A verifies an old password and prepares to rehash. Request B completes a password reset, incrementing credential version. A writes after B.

**Analysis:** CAS must cause A to update 0 rows, discard its temporary hash, and recheck security state before issuing a session. Never use an unconditional UPDATE, which could resurrect the old password.

### Scenario C — Old Hashes Stolen Before Upgrade

A low-iteration PBKDF2 database was copied previously. The system migrates all active accounts to Argon2id without requiring plaintext changes.

**Analysis:** The old PBKDF2 copy remains with adversaries. If they crack plaintext, they can try it online, especially where MFA is missing or passwords are reused elsewhere. Evaluate forcing secret changes, session revocation, and MFA per risk; rehashing does not erase historical breaches.

### Scenario D — New Libraries and Rolling Deployment

50% of instances understand Argon2id; 50% only know bcrypt. The team enables Argon2id hash creation mid-rollout.

**Analysis:** Users receiving new hashes on updated instances may fail to log in on older instances. Deploy **new-hash read/verify capability across the whole fleet first**, then enable new writes under control.

### Scenario E — Accounts Inactive for Three Years

The campaign reaches 90% of regularly active accounts in two weeks; the remaining 10% haven't submitted passwords and cannot rehash.

**Analysis:** This is inherent to login-driven migration. You can limit privileges upon return, require resets, reach out via trusted channels, or close accounts per policy—never report "100% migrated" based on sent emails.

### Scenario F — bcrypt Longer Than 72 Bytes

An old account set a password containing many emojis exceeding 72 bytes. Legacy bcrypt may have checked only the leading prefix, while Argon2id hashes the full candidate.

**Analysis:** Never assume the legacy verifier checked the user's entire intended string. Inspect library/record behavior and consider requiring a deliberate new password setup rather than silently altering semantics via rehash.

### Scenario G — Raising Argon2id Cost Triggers Overload

The team picks a new memory cost without capping concurrent rehashes; login p99 surges and instances OOM.

**Analysis:** Pause or throttle migration rates and restore safe workload bounds—never revert new hashes to plain SHA-256 or lower work factors to "save" throughput. Benchmarks, semaphores, bounded queues, and capacity planning are mandatory.

### Scenario H — Changing NFC Alongside KDF

The old app hashed raw UTF-8; the new version applies NFKC by default alongside Argon2id. Some users fail to log in.

**Analysis:** KDF migration and encoding changes are independent changes. Verify under the old byte policy, assess character-collapsing impact, and transition versioned policies; never probe multiple variants to guess passwords.

### Scenario I — Pepper Rotation Fails

Old passwords were protected with pepper version A. Mid-migration to Argon2id, KMS disconnects, and the code writes new hashes without a pepper while tagging them with the new policy.

**Analysis:** This is a silent protection downgrade and corrupts metadata. Fail closed or use an approved fallback—never mark records migrated when they fail full policy compliance.

### Scenario J — Rehashing Causes Per-Account Latency Differences

Only accounts with old bcrypt hashes run both bcrypt verify and Argon2id hash, creating noticeable login timing differences compared to already-migrated accounts.

**Analysis:** Correct rehash logic does not guarantee zero metadata leakage. Analyze timing, account enumeration, attempt caps, neutral response channels, and KDF budgets. Never run unbounded dummy KDFs or fixed sleeps and call it a complete fix.

### Scenario K — Progress Report Uses Wrong Denominator

The dashboard shows 100% success because 10,000 `hash()` calls returned outputs, yet 1,000 CAS writes conflicted or failed DB commits.

**Analysis:** Count credentials as migrated only when **new records actually commit** with policy-compliant metadata/cost. Hashes generated in RAM without persistence are not completed migrations.

## 24. Acceptance Test Suite

| Test Case | Expected Outcome |
|---|---|
| Argon2id record meeting policy | No unnecessary rehashing |
| Low-cost Argon2id record, right password | Can create new hash with fresh CSPRNG salt |
| Valid-format legacy bcrypt/PBKDF2/scrypt record | Verifies under old params, upgrades conditionally |
| Record with disallowed algorithm/cost | Fail closed or recovery per policy; no unbounded allocation |
| Wrong password | No rehash, no session created |
| Right password, wrong MFA | No full session; rehash trigger follows policy |
| Right password, right MFA, valid account | Can rehash; full session only after current checks |
| Hashing same password twice | Independent fresh salts; encoded hashes usually differ |
| New hash created and verified | Verifies successfully using salt/cost stored in record |
| No plaintext, only old digest | Cannot claim standard conversion to new algorithm |
| Job scanning inactive records | Marks pending/notify/reset_required only; never infers plaintext |
| Old password suspected exposed | Enforces policy requiring a **new secret** where appropriate |
| Hash leaked prior to rehash | Assesses historical copy risk; does not claim data erased |
| Two login requests rehash concurrently | CAS permits at most one valid update for the read version |
| Rehash conflicts with password change | Never resurrects old password |
| Rehash conflicts with password reset | Never overwrites reset hash |
| CAS updates 0 rows | Discards replacement, does not report migration success |
| DB failure on commit | Not marked completed; password not logged |
| Long-running KDF | Never holds DB transaction locks on credential during KDF |
| New policy rolled out in rolling deploy | All instances verify new hashes before writes begin |
| App version rollback | Never restores legacy hashes or downgrades committed costs |
| Legacy bcrypt password over 72 bytes | Handles truncation risk and clear change guidance |
| Raw UTF-8 and NFC/NFKC Unicode | No silent semantic changes; versioned encoding policy |
| Pepper A to pepper B | Verifies and migrates right key version; fails closed on missing key |
| KMS/HSM error | Never omits pepper or falls back to fast hash |
| Client-submitted hash request choosing cost | Server rejects/ignores; applies approved policy |
| Rate-limiting repeated wrong logins | Prevents unbounded KDF attempts |
| Migration KDF concurrent with normal login | Concurrency/queues bounded; avoids RAM exhaustion |
| Inactive user | Valid return path; not counted as migrated |
| Reset token expires mid-KDF | Rechecked at commit; no unauthorized credential update |
| Session issued after CAS conflict | Rechecks account/security epoch; no mis-issued privilege |
| Migrated percentage dashboard | Counts only committed records matching policy version |
| Logs, traces, debug artifacts | Free of plaintext, raw tokens, peppers, or unnecessary hashes |
| Legacy verifier retired | Disabled only after data and recovery criteria are met |

Tests should combine **unit tests** for parsers/hash policies, **integration tests** for verifiers and CAS, **concurrency tests** with parallel changes/resets, **load tests** for KDF/CPU/RAM, and drills for inactive accounts. Use synthetic accounts/secrets; never use real user passwords to reproduce bugs.

## 25. Proactive Rehashing Implementation Checklist

- [ ] Defined objective: bump cost, swap algorithm, eliminate fast hashes, or respond to an incident.
- [ ] Inventoried records by algorithm, work factor, salt, encoding, pepper, and risk group.
- [ ] Distinguished **rehashing same plaintext** from **forcing plaintext change** when passwords risk exposure.
- [ ] Refrained from trying to decrypt old hashes or treating `Argon2id(oldHash)` as standard migration.
- [ ] All new credential creation flows use current KDF policy and **fresh CSPRNG salts**.
- [ ] Legacy verifiers retained inside an allowlist with parameter/cost caps and support deadlines.
- [ ] New-hash verification capability rolled out fleet-wide before enabling new-hash writes.
- [ ] New policy has version, owner, benchmarked config, and rollback/halt criteria.
- [ ] New hashes capture full algorithm/version/cost/salt/digest and `encodingPolicyId`.
- [ ] Pepper (if any) stored separately, with key versioning and rotation/fail-closed plans.
- [ ] Rehash runs only when plaintext was **just validly verified** or via authorized change/reset.
- [ ] MFA/account-state checks enforced prior to issuing full sessions.
- [ ] Each rehash computes KDF outside DB transactions, followed by brief CAS on `credential_version`.
- [ ] CAS conflicts never retried via unconditional UPDATEs; never overwrite newer passwords.
- [ ] No plaintext passwords placed in background queues, logs, metrics, or crash artifacts.
- [ ] Enforced KDF concurrency limits and bounded queues for login/change/reset/migration.
- [ ] Never lowered work factors or switched to plain SHA-256 due to migration load.
- [ ] Plan in place for inactive accounts: notify, require auth/reset, restrict privileges if needed.
- [ ] Addressed bcrypt 72-byte behavior, legacy encoding/Unicode, and old library quirks.
- [ ] Avoided silently altering Unicode/normalization policy when only bumping hash cost.
- [ ] Evaluated **forced rotation** and risk-based session revocation for exposed old hashes/plaintext.
- [ ] Tested MFA recovery, reset token TTL/single-use, account enumeration, and legacy APIs.
- [ ] Dashboard counts **committed successes**, not sent emails or raw hash function calls.
- [ ] Configured canaries, monitoring for login p95/p99, KDF RAM/CPU, CAS conflicts, and support tickets.
- [ ] Planned legacy verifier removal **after** reaching approved data thresholds and recovery readiness.
- [ ] Tested races with change/reset, rolling deploys, KMS outages, inactive accounts, and rollbacks.

**Conclusion:** **Proactive rehashing** is a **controlled migration program**, not a command to "re-hash the database" from old digests alone. The system must verify valid passwords under the **old record's algorithm, salt, cost, and encoding**; only then can it build a **new password hash with a fresh CSPRNG salt, benchmarked work factor, and policy-compliant metadata**. Scaling this reliably requires **risk-based grouping, login/change/reset strategies, inactive-account handling, reader-first deployments, KDF resource caps, anti-overwrite CAS, and measuring committed outcomes**. And whenever original passwords may have been exposed, **rehashing does not replace changing those passwords**; account security still relies on MFA, properly verified recovery, and session revocation.
