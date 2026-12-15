# Argon2i and Argon2d

**Chapter:** Argon2  
**Topic:** Argon2i and Argon2d  
**Module Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing risks; distinguishing password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning costs, and upgrading hashes in the login flow.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between **Argon2i** and **Argon2d** in how memory locations are selected (*memory addressing*).
2. Analyze the trade-off between limiting **side-channel leakage** and resisting **time–memory trade-offs**.
3. Describe why **Argon2id combines both mechanisms** and is typically the right choice for application password hashing.
4. Read Argon2 hash structures and interpret the parameters `m`, `t`, `p`, salt, and algorithm version.
5. Experiment with hashing each variant in a learning environment, while implementing verification and controlled migration of legacy hashes to Argon2id.

## 1. Context: Why Does Argon2 Have Multiple Variants?

When storing passwords, a server should neither keep the original password nor encrypt it with a key for later decryption. Instead, the application uses a **password KDF** to generate a one-way verifier, then checks user-submitted passwords using a verification API.

General-purpose hash functions like SHA-256 are designed to compute quickly. If an attacker obtains a database of SHA-256 password hashes, they can test massive numbers of candidates offline. **Argon2** is designed so that each attempt requires substantial work and **significant memory**; this makes bulk guessing on parallel hardware more expensive.

However, how a program uses memory also introduces other risks. If memory access locations depend on a secret, an actor may observe execution timing or cache traces in certain environments. If access locations are predetermined and independent of the secret, trading memory for computation can exhibit different properties. Therefore, the Argon2 algorithm family defines these variants:

| Variant | Memory addressing strategy | Trade-off focus |
| --- | --- | --- |
| **Argon2i** | *Data-independent addressing*: access patterns do not depend on the password/secret data being processed | Limits leakage through memory access patterns; suitable when this class of side channels is a concern |
| **Argon2d** | *Data-dependent addressing*: access patterns are influenced by internally computed data | Increases difficulty against certain time–memory trade-offs; requires caution regarding side channels |
| **Argon2id** | Combines data-independent and data-dependent access phases | Balances both goals; practical default choice for many password storage systems |

The algorithm names must be understood accurately. `Argon2i`, `Argon2d`, and `Argon2id` are **three operating modes of the Argon2 family**, not names of three software vendors or three two-way encryption methods.

## 2. How Does Argon2 Process Passwords and Memory?

Conceptually, Argon2 takes a password and salt along with cost parameters; it then fills and updates a working memory region before producing a derived output.

Notable inputs/configurations:

- **Password**: user-entered secret string; must handle Unicode/bytes consistently and never be logged.
- **Salt**: random value unique to each hash creation; **does not need to be kept secret** and is typically stored right inside the hash string.
- **`m` — memory cost**: specifies the working memory size; in many common APIs the unit is KiB.
- **`t` — time cost**: number of passes over the memory region (*passes*).
- **`p` — parallelism**: number of parallel processing lanes in one derivation.
- **Variant/version**: indicates Argon2i/d/id and the technical version of the algorithm.
- **Hash length**: length of the derived output, distinct from any password input length limit.

An Argon2 invocation uses multiple memory blocks, each fundamentally 1 KiB. The algorithm processes blocks across multiple passes, where **the rule for selecting reference blocks** is what distinguishes Argon2i from Argon2d.

```mermaid
flowchart TD
    A["Password + salt + m/t/p parameters"] --> B["Initialize state and memory region"]
    B --> C{"Memory access mode"}
    C -->|Argon2i| D["Select reference positions independently of secret content"]
    C -->|Argon2d| E["Select reference positions dependent on computed data"]
    C -->|Argon2id| F["Combine both strategies by phase"]
    D --> G["Fill/update blocks across t passes"]
    E --> G
    F --> G
    G --> H["Output password KDF result"]
```

This diagram illustrates the core idea, **not the round-by-round algorithm specification**. For implementation, use only a maintained and tested Argon2 library; do not manually implement block operations, compression functions, or memory indices from this diagram.

## 3. Argon2i: Data-Independent Memory Addressing

### 3.1. What Is Data-Independent Memory Addressing?

With Argon2i, the block addresses accessed are generated by a rule **that does not depend on the secret contents of previously computed blocks**. This makes traces of memory access **locations** reveal less password information compared to data-dependent addressing.

An example to visualize this:

```text
Argon2i — conceptual illustration, not actual addresses:
  Input P1 -> access schedule: [block 3, block 7, block 1, ...]
  Input P2 -> access schedule: [block 3, block 7, block 1, ...]

When relevant parameters and public conditions are identical,
the index generation rule does not take the secret contents of P1/P2 as input.
```

**Note:** this example is intentionally simplified. It does not mean all Argon2i computation proceeds identically across two passwords, nor does it **mean Argon2i is immune to all side channels**. Program timing, OS, hardware, implementation bugs, or operations outside the algorithm still require protection.

### 3.2. When Does This Advantage Matter?

When an attacker can observe cache/memory traces of a process verifying passwords, **data-dependent access patterns** can be an exploitable source of information depending on the environment and attack assumptions. Examples include multi-tenant systems, servers sharing hardware resources, environments where untrusted workloads coexist, or contexts requiring careful side-channel evaluation.

Argon2i reduces that specific leakage surface. This explains why a variant designed to avoid data-dependent addressing remains useful despite having other trade-offs.

### 3.3. Time–Memory Trade-Off Considerations

An attacker does not necessarily have to hold all the memory the algorithm intends; they can attempt to **keep less memory and recompute intermediate values**. This is called a *time–memory trade-off* (TMTO). Depending on the access structure, pass count, and parameters, saving RAM may be feasible at the cost of extra computation.

Analyses of Argon2i have shown the importance of considering TMTO and configuring sufficient passes/cost. **Do not naively conclude that Argon2i is always stronger than Argon2d**, or that `t=1` suits every purpose. Parameters must follow current professional recommendations and deployment hardware.

## 4. Argon2d: Data-Dependent Memory Addressing

### 4.1. What Is Data-Dependent Memory Addressing?

With Argon2d, choosing the next memory block depends on previously computed internal values. Those values are cryptographically tied to the password and processed data. Thus, two different passwords can lead to **different memory access patterns**.

```text
Argon2d — conceptual illustration, not actual addresses:
  Input P1 -> intermediate data A -> [block 2, block 8, block 6, ...]
  Input P2 -> intermediate data B -> [block 5, block 1, block 9, ...]
```

Content-dependent access patterns create extra obstacles for certain strategies that cut memory by recomputing state. This is why Argon2d is considered in contexts where **resisting time–memory trade-offs** is prioritized and the risk of observing memory accesses is tightly controlled.

### 4.2. Side-Channel Risks

The trade-off is that cache traces or access locations can depend on secret data. In environments where an attacker shares hardware or observes execution, leakage risks must be treated cautiously.

Do not mechanically claim that "simply running Argon2d will leak the password." Side channels require **specific observation and exploitation conditions**. Still, for ordinary authentication applications, avoiding this risk class right at variant selection is usually the wiser decision.

### 4.3. Should Argon2d Be Chosen to Store User Passwords?

**Usually not.** For web, mobile, API, or multi-tenant environments, **Argon2id** is the balanced and widely recommended choice for password hashing. Argon2d may be considered in specialized contexts where designers have a clear threat model and ensure side channels are not a concern, but it should not be picked simply because "d" is mistaken for "higher strength."

## 5. How Does Argon2id Combine Both Variants?

Argon2id uses **data-independent addressing** for the **first half of the first pass** over memory, and **data-dependent addressing** for the rest. This combination is designed to limit certain side-channel leaks in the early phase while achieving stronger TMTO-resistance characteristics than relying on a single strategy in many models.

```text
Argon2i:
  [ data-independent ] [ data-independent ] ... across passes

Argon2d:
  [ data-dependent ] [ data-dependent ] ... across passes

Argon2id:
  First pass:  [ data-independent: 1st half ] [ data-dependent: 2nd half ]
  Later passes: [ data-dependent ] [ data-dependent ] ...
```

This is a conceptual illustration based on Argon2id's description; it does not depict the full lane/slice logic or compression functions in the specification. **Argon2id is not "hash with Argon2i then hash with Argon2d,"** nor is it manually concatenating two hash strings at the application layer. It is a variant with a mixing mechanism defined at the algorithm level.

| Question | Argon2i | Argon2d | Argon2id |
| --- | --- | --- | --- |
| Do memory read positions depend on secret data? | No, under Argon2i's addressing mechanism | Yes | Partially, by phase |
| Reduces leakage risk via memory access patterns? | Designed toward that goal | Less suitable when side channels are a concern | Incorporates data-independent addressing to balance |
| Is it memory-hard? | Yes | Yes | Yes |
| Needs a unique salt and m/t/p configuration? | Yes | Yes | Yes |
| Suitable as default for new application password storage? | Only with specific justification/model | Usually no | **Usually yes** |
| Automatically eliminates all brute-force risks? | No | No | No |

State it accurately: **Argon2id mitigates known trade-offs between the two memory addressing approaches, rather than proving a system immune to side channels or brute force**.

## 6. Threat Model: Offline Guessing vs. Side Channels

Two attack categories have different starting points:

### 6.1. Attacker Has a Copy of the Hash and Salt (Offline)

The adversary can test many passwords on their own infrastructure. They do not need to observe the server's verification process. Here, what matters is:

- Are user passwords hard to guess and distinct from passwords on other services?
- Does each record have its own random salt?
- Does the password KDF have suitable `m/t/p` parameters to raise the cost of each attempt?
- Do weak legacy hashes like raw MD5/SHA-256 or low-cost bcrypt still remain in the DB?
- Is a pepper kept separately outside the database, if the architecture uses that mechanism?

Login page rate limiting **cannot stop** an attacker running Argon2 on their own machines once hashes are leaked.

### 6.2. Attacker Observes Execution (Side Channel)

The adversary tries to infer information from timing, cache traces, memory contention, or hardware behavior while the server processes passwords. This is a different threat from merely possessing a DB copy.

For this class of risk, memory access address generation matters:

- Argon2i uses a data-independent addressing schedule.
- Argon2d uses intermediate data to choose addresses and requires additional risk evaluation.
- Argon2id provides a balance designed for broad use cases, including password hashing.

Other aspects remain crucial: secure libraries, workload isolation, no password logging, memory/secret management, TLS, system access controls, and timely patching.

```mermaid
flowchart TD
    A["Evaluating password storage application"] --> B{"Primary risk under review?"}
    B -->|DB leak and offline guessing| C["Unique salt + memory-hard KDF + proper m/t/p"]
    B -->|Memory access pattern observation| D["Select variant with matching side-channel model"]
    C --> E["Argon2id is usually the practical choice"]
    D --> E
    E --> F["Benchmark and limit server resources"]
    F --> G["Rate limits/MFA and hash upgrade plan"]
```

## 7. How Do m, t, and p Affect the Variants?

All three variants share the same core parameter set, yet effectiveness and trade-offs cannot be judged by variant name alone.

| Parameter | Meaning | Common mistake |
| --- | --- | --- |
| `m` | Working memory level for **one KDF execution**; measured in KiB in many libraries | Confusing KiB with bytes or multiplying `m` by `p` even though `m` is total memory |
| `t` | Number of passes over the memory region | Assuming Argon2 `t=3` equals three PBKDF2 rounds or bcrypt cost 3 |
| `p` | Number of lanes/parallelism within a single computation | Confusing with the number of concurrent login requests |
| `salt_len` | Random salt length | Thinking salt is secret or must reuse old salt during rehash |
| `hash_len` | Derived output length | Thinking increasing hash length substitutes for increasing memory/time cost |

Example **illustrative parameters** using `argon2-cffi`:

```text
memory_cost = 65536  # KiB = 64 MiB
time_cost   = 3      # 3 passes
parallelism = 1      # 1 lane
salt_len    = 16     # 16 random bytes for salt
hash_len    = 32     # 32-byte result
```

This is not an optimal level applicable to every system. RFC 9106 provides reference configurations for Argon2id, including memory-rich with fewer passes and memory-constrained cases; real requirements must be checked against the environment and current guidance. If specific deployment mandates like FIPS apply, evaluate which algorithms are permitted in that context.

### 7.1. Understanding Memory Properly Under Concurrency

If one Argon2id run takes roughly **64 MiB**, then **50 concurrent hash/verify operations** can require about **3,200 MiB (3.125 GiB)** for the primary KDF memory regions, excluding overhead, runtime, and other services.

```text
Approximate KDF memory = concurrent executions × memory_cost per execution
                       = 50 × 64 MiB
                       = 3,200 MiB
```

**Increasing `p` does not necessarily multiply `m` by `p`**; `m` represents total memory per Argon2 configuration. However, **multiple independent parallel requests** do multiply memory usage and can trigger RAM exhaustion.

### 7.2. Hardware Optimization Does Not Mean Lowering the Work Factor

A server with a fast CPU can run the KDF quicker. An adversary using GPUs or clusters has a different speedup factor. Parameter selection must combine server benchmarking with the threat model; do not deduce from a latency figure exactly how many hours an attacker would need to crack a password.

## 8. Identifying Variants from Hash Strings

Many Argon2 libraries output PHC-formatted strings containing the variant name, version, parameters, salt, and result:

```text
$argon2i$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
$argon2d$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

These are **structural templates**, not real hashes. Delimiters, salt/hash encoding, and parameters are handled by the library. `v=19` is the Argon2 version corresponding to version `0x13`, not the application version.

The three different prefixes **reflect different algorithm modes**. When verifying a legacy record, you need the exact variant, salt, and parameters used at creation time. You cannot change the prefix from `$argon2d$` to `$argon2id$` and consider the hash upgraded—the derived outputs are different.

**Do not process hashes manually by splitting the string and comparing `SHA256(candidate)` with the trailing segment.** Use the `verify` function of a maintained library, and restrict formats/methods to those the system intentionally supports.

## 9. Python Example: Observing the Difference Between Argon2i and Argon2d

The example uses `argon2-cffi`. The first snippet is **for learning or compatibility testing only**, not guidance to deploy Argon2d as a web application default.

```python
# Install in project environment: python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type

def create_example_hash(password: str, variant: Type) -> str:
    ph = PasswordHasher(
        type=variant,
        memory_cost=65536,  # KiB = 64 MiB; example parameter
        time_cost=3,
        parallelism=1,
        salt_len=16,
        hash_len=32,
    )
    return ph.hash(password)  # Salt is uniquely generated by the library each time.

synthetic_password = "chi-la-mat-khau-gia-lap-trong-test"

for variant in (Type.I, Type.D, Type.ID):
    encoded = create_example_hash(synthetic_password, variant)
    print(encoded.split("$")[1])  # argon2i, argon2d, argon2id
```

When run in an appropriate environment, the three prefix values show the selected mode. **Do not compare two hash strings** to decide which variant is "strongest": because a fresh salt is generated per hash and the algorithms differ, hashes differ by design, not as a measure of security.

### 9.1. Storing New Passwords with Argon2id

For ordinary password hashing applications, choose Argon2id when the library and environment allow:

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,   # KiB = 64 MiB, needs benchmarking
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def hash_password_new(plaintext: str) -> str:
    # Enforce size, normalization, and password policy at the application layer.
    # Never log plaintext.
    return current_hasher.hash(plaintext)

def verify_and_maybe_upgrade(
    candidate: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        # The library reads variant and parameter info from the encoded hash.
        current_hasher.verify(stored_hash, candidate)
    except (InvalidHashError, VerificationError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        return True, current_hasher.hash(candidate)

    return True, None
```

**Compatibility note:** test your actual `argon2-cffi` version against existing `argon2i`/`argon2d` hashes. If the application uses formats other than Argon2 or custom preprocessing/pepper rules, you must have a dispatch layer over approved formats; do not assume one short snippet handles every legacy mechanism.

**Registration, password change, password reset, and post-login rehash** paths should use the same active Argon2id configuration. When upgrading, generate the new hash only from the **successfully verified original password**, using a new salt.

### 9.2. What the Example Does Not Protect Automatically

- Does not include rate limiting, MFA/passkeys, CSRF protection, or session issuance.
- Does not check breached passwords, enforce body size limits, or ensure consistent Unicode handling.
- Does not handle concurrent DB writes. When a new hash is produced, **compare-and-swap** is needed to avoid overwriting a recent password change.
- Does not show how to add a pepper. If a pepper is used, secrets must be managed outside the DB and the old scheme/version verified prior to conversion.
- Does not cap KDF concurrency; production requires memory budgeting and traffic limiting.

## 10. When a System Already Uses Argon2i or Argon2d

A legacy application might have used Argon2i or Argon2d with valid salts and parameters. When transitioning to Argon2id, **you do not need to delete accounts** and should not manually alter prefixes in the DB.

A transition strategy:

1. Inventory supported legacy hash formats, identifying exact variants, versions, parameters, and legacy password-handling rules.
2. During login, verify the password using **the exact stored verifier**.
3. If valid and an upgrade is needed, use the newly verified password to create a **new Argon2id hash** with a new salt and current parameters.
4. Update the DB **conditionally** so it does not overwrite a parallel password change/reset transaction.
5. Track hash distribution by variant and configuration; consider a secure password reset process for long-inactive accounts.
6. Test real legacy hashes using simulated/test fixtures, including library changes and Unicode policies.

```mermaid
flowchart TD
    A["User logs in"] --> B["Read legacy encoded hash"]
    B --> C["Verify using variant/version/params in hash"]
    C --> D{"Password valid?"}
    D -->|No| E["Reject login; enforce guess controls"]
    D -->|Yes| F{"Hash needs upgrade?"}
    F -->|No| G["Continue MFA/session policy"]
    F -->|Yes| H["Rehash verified password with Argon2id + new salt"]
    H --> I["Conditional update; prevent overwrites"]
    I --> G
```

**Security note:** switching from Argon2d to Argon2id does not mean all prior risks vanish. If a hash leak previously occurred, incident response and weak-password evaluation are still necessary; a successful rehash does not revoke copies already exfiltrated.

## 11. Argon2i, Argon2d, and Other Choices in the Module

To place the variants in the broader picture:

| Solution | Password hash protection characteristics | When to consider |
| --- | --- | --- |
| **Argon2id** | Memory-hard, combines data-independent and data-dependent access | Common choice for new applications when supported |
| **Argon2i** | Memory-hard, data does not determine access addresses | When side-channel models and compatibility requirements provide specific justification |
| **Argon2d** | Memory-hard, access addresses depend on data | Only specialized cases where side channels have been evaluated |
| **scrypt** | Memory-hard with its own cost parameters | Alternative when Argon2id cannot be used |
| **bcrypt** | Tunable cost, not memory-hard like Argon2id/scrypt; many libraries cap at 72 bytes | Continued support/migration of existing systems |
| **PBKDF2-HMAC** | Cost via HMAC rounds; not memory-hard | When specific compatibility, platform, or standard requirements apply |
| **Direct SHA-256** | Very fast, not a dedicated password KDF | **Never use alone to store passwords** |

All suitable password KDFs require a **unique salt**, properly selected parameters, a maintained library, and a process to raise costs as hardware evolves. Do not compare `t`, `cost`, `N`, and `iterations` across algorithms by simple arithmetic comparison.

## 12. Resource Control and Login Abuse Prevention

Argon2id can consume significant memory for **each** verification. This makes offline guessing more expensive, yet creates a risk if an attacker sends many syntactically valid login requests.

Items to design:

- **Multi-dimensional rate limiting** by account, traffic source, and risk signals; avoid relying solely on IP or locking accounts indefinitely after a few failures.
- **Limit input size** and HTTP body size before passing data to the KDF. Passwords/passphrases should be allowed sufficient length, without permitting massive payloads.
- **Limit concurrent KDFs** according to the CPU/RAM budget of the entire service, not just the login endpoint. Registration, login, reset, and password change may share resources.
- **Realistic load testing** measuring p50/p95/p99 latency, CPU, peak memory, queue depth, and timeouts; avoid picking `m/t/p` by guesswork.
- **MFA/passkeys** and session management reduce the impact of guessed/leaked passwords, though they do not replace password hashing.
- **Generic error messages** to avoid disclosing account existence; weigh timing differences against resource budgets so requests to non-existent accounts do not become a DoS path.
- **Never log passwords, prehashes, peppers, or tokens**; hashes are also sensitive data requiring access control.

Do not pick Argon2d expecting higher speed or lower memory than Argon2id. Any variant must be benchmarked in the specific environment and defined risk model.

## 13. Common Misconceptions

| Claim | Why it is inaccurate | Proper understanding |
| --- | --- | --- |
| "Argon2d is stronger because access is data-dependent" | Ignores side-channel risks and compares without an attack model | Argon2d has its own security trade-offs; Argon2id is usually better suited for password hashing |
| "Argon2i is always safe because it has no data-dependent access" | Does not eliminate all side channels or app/library vulnerabilities | Only reduces one class of risks tied to access patterns |
| "Argon2id is two nested hash functions" | Misunderstands the hybrid mode specification | Argon2id is a variant defined at the algorithm level |
| "Just pick Argon2id, no salt needed" | Missing salt increases precomputation reuse and exposes duplicate passwords | Generate a unique random salt for every hash |
| "Raising `p` from 1 to 4 quadruples RAM" | `m` is the total memory budget per computation, not directly multiplied by `p` | Read API units accurately and benchmark |
| "Argon2 `t=3` is as strong as bcrypt cost=3" | Different algorithms and scales | Choose parameters independently from documentation and benchmarks |
| "Changing the hash prefix completes migration" | Verification will fail and no hash of the new variant is produced | Verify old hash; rehash from the verified password afterward |
| "Argon2 completely blocks brute force" | Attackers can still guess weak passwords; KDF raises cost, not entropy | Combine strong passphrases, salt, KDF, rate limits, and MFA |
| "Increasing memory_cost endlessly is always safer" | Can cause OOM, login bottlenecks, and DoS | Set resource budgets and benchmark under load |
| "Argon2 hashes can be decrypted to migrate to Argon2id" | Password hashes are one-way verifiers | Migrate when the valid original password is provided or via controlled reset |

## 14. Case-Study Exercises

An enterprise has three services sharing one authentication system. The legacy system stores Argon2i, an experimental service once used Argon2d, and the new deployment plans Argon2id. Records contain encoded hashes with salt and parameters.

**Question 1.** Why shouldn't you simply rename `argon2i` to `argon2id` in the DB?

**Hint:** Because the algorithms use different memory access patterns and the derived outputs are not equivalent. You must verify the password against the old hash and generate a new Argon2id hash from the verified password.

**Question 2.** The new service runs in an environment where multiple workloads share CPU/cache. Should Argon2d be chosen as the default on the assumption that it best resists GPU attacks?

**Hint:** Do not choose based on a single criterion. Data-dependent memory addressing introduces side-channel risks that must be considered in shared environments. Argon2id is a more balanced default choice for password hashing.

**Question 3.** If each Argon2id verify uses 64 MiB and 40 execute concurrently, roughly how much memory is needed just for the primary KDF memory?

**Hint:** `40 × 64 MiB = 2,560 MiB = 2.5 GiB`, excluding OS, runtime, and other services' memory.

**Question 4.** Must two accounts with the same password yield the same hash when using the same Argon2id m/t/p?

**Hint:** No. Each hash creation must use its own random salt, making the stored outputs different.

**Question 5.** When a DB of hashes and salts is stolen, does an API limit of 5 failed logins/minute stop an attacker from testing candidates on their GPUs?

**Hint:** No. That is offline guessing. Memory-hard password KDFs, salts, and password quality are the primary defenses for the DB copy; rate limiting applies to the online login path.

**Question 6.** An application chose Argon2id, but numerous failed login requests are causing RAM exhaustion. Should it immediately switch to SHA-256 to increase throughput?

**Hint:** No. Throttle requests and concurrent KDFs, and re-benchmark parameters and server capacity. Direct SHA-256 creates severe risk if the DB is breached.

## 15. Self-Check Questions

**1. What is the most important difference between Argon2i and Argon2d?**  
Argon2i addresses memory independently of secret data; Argon2d uses accesses dependent on internal data, creating different trade-offs regarding TMTO and side channels.

**2. Does Argon2i guarantee that all application operations run in constant time?**  
No. It reduces secret dependency in the **algorithm's memory access pattern**, but does not guarantee that all operations, libraries, or platforms are free of leaks.

**3. Why is Argon2id usually chosen for storing password hashes?**  
Because it is Argon2's hybrid mode, balancing offline-guessing resistance and reduced side-channel risk, with broad support across modern password hashing libraries.

**4. In Argon2id, which phase uses data-independent addressing?**  
The first half of the first pass over memory; the remainder uses data-dependent addressing.

**5. Can salt and memory_cost replace each other?**  
No. Salt makes derivations independent and reduces precomputation value; memory cost makes each computation use more memory.

**6. Does increasing parallelism from 1 to 4 always use four times as much RAM for one Argon2 execution?**  
No. In Argon2, `m` is the total working memory parameter. You must distinguish parallelism **within one KDF** from multiple **concurrent** verify operations.

**7. How can an Argon2d hash be upgraded to Argon2id without knowing the original password from the DB?**  
You cannot directly convert a hash into the output of another algorithm. You can use the password just entered and successfully verified by the user to create a new hash, or use a securely authenticated password reset flow.

**8. If the KDF is strong enough, why are rate limits or MFA still needed?**  
The KDF increases password-guessing cost, especially offline; rate limits/MFA protect online attack vectors or cases where the valid password has already been exposed.

## Core Takeaways

**Argon2i** and **Argon2d** differ primarily in memory access strategy: Argon2i avoids secret-data dependency in its addressing pattern to reduce one class of side-channel risks, whereas Argon2d uses data-dependent access and offers different trade-offs against memory-saving attacks. **Argon2id** combines both mechanisms and is thus usually the practical default for storing passwords. Regardless of the variant chosen, a system still needs unique salts, m/t/p parameters measured on real hardware, login-flow protection, prevention of password leaks, and a controlled hash upgrade plan.

## References

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — specification of Argon2i/Argon2d/Argon2id, memory addressing, parameters, and hybrid mode.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id selection, salt, pepper, configuration, and hash upgrading.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — principles for managing password verifiers and protecting authentication.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — `PasswordHasher` API, `Type.I`/`Type.D`/`Type.ID` variants, and hash verification.
