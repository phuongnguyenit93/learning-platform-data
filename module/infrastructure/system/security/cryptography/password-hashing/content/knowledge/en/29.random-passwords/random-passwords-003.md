# Entropy source: choosing a secure randomness source for password generation

When an application or password manager generates a new password for a user, the key question is not just "how long is this string?" but also **"from what source were the character or word choices produced, and can an adversary predict them?"** A 24-character password can still be weak if built from a fixed seed, the system clock, or a random number generator meant for simulation.

In security, an **entropy source** is a source of unpredictable data that a system collects, processes, and uses to initialize or refresh the state of a **cryptographically secure pseudorandom number generator** (CSPRNG). Ordinary applications do not need to gather hardware noise directly: they should call the **operating system's or platform's secure random byte API**, which manages the entropy source and internal state.

This lesson belongs to the **Random passwords** chapter, within the scope of protecting passwords during registration, storage, and verification. We will distinguish entropy from string length, select safe APIs, avoid distribution skew, build random passwords and passphrases, evaluate VM/container specifics, test properly, and connect with **Argon2id, bcrypt, scrypt, and PBKDF2** when storing password verifiers.

## 1. Threat model: what does the adversary know about the generator?

An automatically generated password must hold up against someone who may know the **password generation algorithm**, the character set, and the time the user registered, but **must not know the secret internal state of the CSPRNG**.

Consider four scenarios:

| Generation method | Example | Risk |
| --- | --- | --- |
| Using timestamp as seed | `seed = current_time` then calling a standard PRNG | Seeds around registration time can be brute-forced |
| Using a simulation generator | `random.choice(alphabet)` in Python | Algorithm is not designed to resist prediction |
| Using OS cryptographic randomness | Python `secrets`, OS CSPRNG | Suitable for generating secrets if the OS and runtime operate securely |
| Using CSPRNG but leaking output | Writing generated passwords to logs or URLs | Password can be stolen even though generated properly |

**Kerckhoffs's principle:** never rely on hiding the algorithm or character set. Even when an adversary knows the algorithm, the secret random bytes powering password generation must make predicting the password infeasible.

This is a **security model**, not a guarantee against all attacks: malware, a compromised browser, clipboard snooping, or a compromised password manager can expose the result without predicting the generator.

## 2. Distinguishing entropy source, seed, CSPRNG, and output password

The following terms are often used interchangeably:

| Term | Practical definition | Key point to remember |
| --- | --- | --- |
| **Entropy source** | Phenomena with an unpredictable component collected by the OS/dedicated system | Not every event yields as many bits of entropy as its raw byte size |
| **Entropy estimate** | Estimate of uncertainty in source data based on models and tests | Cannot be inferred simply from "how many bytes were collected" |
| **Seed material** | Data used to initialize a cryptographic generator's state | Must have sufficient uncertainty and be handled securely |
| **CSPRNG/DRBG** | Generator expanding secret state into many unpredictable bytes | Output may be pseudorandom, yet still suitable for secrets when properly designed |
| **Reseed** | Refreshing generator state with system-managed entropy | Helps maintain long-term security by design |
| **Output password** | String produced from random bytes via controlled mapping | Quality also depends on distribution, length, and storage/transit |

```mermaid
flowchart TD
    A[Platform noise sources & randomness mechanisms] --> B[Collect, evaluate, and mix entropy]
    B --> C[OS CSPRNG / DRBG with secret state]
    C --> D[Secure random byte API]
    D --> E[Unbiased character or word sampling]
    E --> F[Random password / passphrase]
    F --> G[Set password in password manager or registration flow]
    G --> H[Password hashing with unique salt, e.g. Argon2id]
    H --> I[(Store verifier, never store plaintext password)]
```

**A CSPRNG does not "create" infinite entropy from a weak seed.** If the entire initial state is guessable, generating millions of chaotic-looking characters does not make the secret secure. Conversely, you do not need one byte of hardware entropy per output byte: a cryptographic generator can safely expand a securely initialized state into large amounts of output within design limits.

### Statistical randomness vs. cryptographic unpredictability

A string with near-uniform character frequencies or passing multiple statistical test suites **does not prove** it came from a CSPRNG. A PRNG with a public seed can also produce a very "pretty" histogram while allowing the entire sequence to be reproduced.

Therefore, choosing **trusted APIs and architectures** matters far more than plotting a histogram and declaring a generator secure.

## 3. Where do operating systems typically get entropy?

Modern operating systems can draw on several platform-evaluated and mixed signals, for example:

- Timing noise and jitter with an unpredictable component, sampled via mechanisms designed for that purpose.
- Device events, counters, interrupts, and timing variations where supported; **never assume** every event contains substantial entropy.
- Hardware or CPU randomness sources when the OS chooses to trust and validate them.
- Entropy maintained, mixed, and refreshed across stages of system operation.

Details vary across Linux, Windows, macOS, embedded systems, and OS versions. A web application **should not collect keystroke timings or network jitter itself and treat that as strong entropy**; doing so risks misestimation and unnecessary user data collection.

### Can any "random-looking" source be used?

No. Examples to avoid as standalone cryptographic sources:

| Source | Why it is insufficient |
| --- | --- |
| Current clock | Timestamp can be observed or narrowed down to a small range |
| PID/process ID | May have a small space, be observable, or repeat |
| Time-based UUIDs | Formatting alone does not guarantee password unpredictability |
| IP address, MAC, or hostname | Primarily identifying metadata, often guessable |
| `Math.random()` | Not designed for generating secrets |
| Python `random.Random` | Built for simulation and statistical workloads, not security |
| "Mixing a few guessable values and hashing with SHA-256" | Hashing cannot manufacture secret entropy missing from the input |
| Reading numbers directly from an unvetted hardware device | May suffer source failure, bias, or driver/OS quirks |

**Hashing a weak seed does not make the seed strong.** If an adversary only has to test one million plausible timestamps, they can hash those one million timestamps; a 256-bit output does not imply 256 bits of actual uncertainty.

## 4. Recommended APIs: let the platform manage entropy

For most products, the deployment rule is to **use the OS or runtime's cryptographic API**, rather than building your own entropy collector or PRNG.

| Environment | Recommended API | Do not substitute with |
| --- | --- | --- |
| Python | `secrets.choice`, `secrets.randbelow`, `secrets.token_bytes` | `random.choice`, `random.randint` with ordinary seeding |
| Browser JavaScript | Web Crypto `crypto.getRandomValues` | `Math.random` |
| Node.js JavaScript | `node:crypto.randomBytes`, `randomInt`, or appropriate Web Crypto API | A custom PRNG using `Date.now()` |
| Java | `java.security.SecureRandom` with appropriate provider | `java.util.Random` |
| .NET | `RandomNumberGenerator` | `System.Random` used alone |
| Go | `crypto/rand` | `math/rand` for password generation |
| Rust | A vetted CSPRNG drawing OS entropy via a suitable crate | Constant seeds or simulation PRNGs in production |

These APIs must be used **at the right version, in the right environment, and never replaced by mock/test hooks in deployment**. For embedded systems, newly booted devices, or applications with special compliance needs, review platform documentation and randomness source self-test mechanisms.

### Linux `getrandom`, Windows, and mobile environments

On modern platforms, runtimes usually invoke the appropriate OS API and handle random state initialization automatically. You do not need to manually read an entropy device file, manually pick hardware randomness, or mix in timestamps as extra seeds. If the secure random API is **not ready or returns an error**, never silently fall back to an insecure source to keep generating passwords.

In password management applications, **failing closed** when the CSPRNG malfunctions is generally safer than producing predictable passwords. Operations teams should detect infrastructure incidents; the UI can display "Unable to generate a secure password right now, please try again," without exposing internal details.

## 5. Entropy formula for uniformly generated passwords

Suppose each character is chosen **independently and with equal probability** from an alphabet of `A` elements, and the password has length `L`. Then the number of possible generated strings is:

\[
N=A^L.
\]

Ideal entropy in bits under uniform guessing is:

\[
H=\log_2(N)=L\log_2(A).
\]

Examples:

| Independent, uniform generation config | Number of choices | Approximate ideal entropy |
| --- | ---: | ---: |
| 12 digits, 10-character set | `10^12` | **39.9 bits** |
| 16 characters, 62 alphanumeric characters | `62^16` | **95.3 bits** |
| 20 characters, 64-character set | `64^20` | **120 bits** |
| 24 characters, 64-character set | `64^24` | **144 bits** |
| 6 words chosen uniformly from 7,776 words | `7776^6` | **77.5 bits** |

These numbers are valid only when **selection is genuinely uniform and independent**, the list has no duplicates skewing the distribution, and there is no weak seed source. This is **not an entropy estimate for human-invented passwords**.

### Very long passwords with a predictable seed

A generator producing 30 characters from a 64-character alphabet has an ideal string space of `64^30`, or 180 bits. However, if it relies on a seed with only 20 bits of uncertainty and all outputs are a deterministic function of that seed, **the number of possible outputs produced by the seed cannot exceed `2^20`** under that model. An adversary can brute-force the seed rather than searching all 30-character strings.

This is the difference between **output length/representation space** and the **entropy of the source producing the output**.

## 6. Shannon entropy, min-entropy, and guessability

When a distribution is non-uniform, `L × log2(A)` no longer fully reflects unpredictability.

**Shannon entropy** describes the average uncertainty of a random variable `X`:

\[
H(X)=-\sum_x p(x)\log_2 p(x).
\]

**Min-entropy** focuses on the probability of the most likely outcome:

\[
H_{\infty}(X)=-\log_2\left(\max_x p(x)\right).
\]

For instance, a generator selects `A` with 50% probability, while 9 other letters split the remaining 50%. The alphabet has 10 characters, yet **the character `A` is overly predictable**. The min-entropy of a single draw is `-\log_2(0.5)=1` bit, rather than `\log_2(10)≈3.32` bits under the uniform assumption.

Do not assume 20 independent characters from a 10-character set always yield 66.4 bits of entropy. If the selection mechanism is skewed, unpredictability drops.

### Uncertainty of human-chosen passwords

Passwords chosen by humans rarely follow a uniform distribution. Language patterns, proper names, dates, reused passwords, and mutations like appending `2026!` make many candidates vastly more probable than the theoretical string count suggests.

For **human-chosen** passwords, knowing length and character set alone is insufficient to compute real entropy. Using a password manager with a CSPRNG to **generate random, unique passwords for each service** typically eliminates much of that predictable structure.

## 7. Avoiding modulo bias when mapping bytes to characters

Even when inputs are uniform bytes from a CSPRNG, **improper mapping** can make output characters unequal in probability.

For example, a byte has 256 possibilities (`0..255`). Selecting a character from a 10-element alphabet via:

```text
index = random_byte % 10
```

means 256 is not divisible by 10. The first six index values receive **26** input byte values each, while the last four receive **25** input byte values each. The skew is small in this example, yet it is a **systematic distribution bug**.

### Rejection sampling

The general approach is to use only byte values within a domain whose size is **divisible by the number of characters**:

\[
B=\left\lfloor \frac{256}{A}\right\rfloor \times A.
\]

If `A=10`, then `B=250`. Accept bytes in `0..249` and reject `250..255`; afterward, `byte % 10` yields a uniform distribution. If `A=64`, 256 is divisible by 64, so every byte can be used without modulo bias.

**Do not implement rejection sampling manually if the library already offers `secrets.randbelow(A)` or `crypto.randomInt(A)`.** Dedicated APIs help avoid mapping errors and input edge cases. When manual implementation is unavoidable, carefully verify the alphabet, rejected bytes, resource bounds, and consistency.

## 8. Python: generating passwords from a CSPRNG using `secrets`

Python's `secrets` provides appropriate primitives for tokens and passwords. The following example generates a password from a **64-character** set, with each character chosen via `secrets.choice`:

```python
import math
import secrets

ALPHABET = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789-_"
)


def generate_password(length: int = 20) -> str:
    if not isinstance(length, int) or isinstance(length, bool):
        raise TypeError("Length must be an integer")
    if not 12 <= length <= 128:
        raise ValueError("Length is outside the supported range")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def ideal_entropy_bits(length: int, alphabet_size: int) -> float:
    if length < 0 or alphabet_size < 2:
        raise ValueError("Invalid entropy parameters")
    return length * math.log2(alphabet_size)


assert len(ALPHABET) == 64
assert ideal_entropy_bits(20, len(ALPHABET)) == 120

password = generate_password(20)
assert len(password) == 20
assert all(char in ALPHABET for char in password)

# Do not print, log, send to analytics, or transmit password externally.
```

Assuming `secrets.choice` draws uniformly and independently from the 64-character alphabet, a 20-character string has **120 bits of ideal entropy**. In real products, confirm that the alphabet is **accepted by the target service**; some systems have unsuitable character or length limits.

**Never use `random.seed()` to create "stable randomness" for passwords.** Password outputs must not be reproducible from a known seed. For unit tests, verify length, alphabet, and logic separately without substituting an insecure PRNG for `secrets` in production builds.

### Selecting characters by class without introducing bias

Some services require uppercase, lowercase, and digits. You can:

1. Generate the entire string with a CSPRNG over the allowed character set.
2. Check character composition requirements.
3. **If unmet, discard the string and regenerate** with a bounded retry count and clear error handling.

This is **rejection sampling over the password space**: if each initial string is chosen uniformly, the distribution over accepted strings is also uniform. However, the number of valid strings may be **less than `A^L`**, so exact entropy of the filtered set must be based on the **count of qualifying strings** rather than mechanically keeping the original formula.

Do not "guarantee a digit" by inserting a fixed character at the last position, or reserving the first position for uppercase. Such shortcuts reduce possible placements and introduce predictable patterns.

## 9. Python: policy-constrained generator that stays random

This example solely illustrates string filtering; forcing character classes is discouraged if it hurts password manager usability or leads to predictable rules.

```python
import secrets

UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"
DIGITS = "0123456789"
SYMBOLS = "-_"
POLICY_ALPHABET = UPPER + LOWER + DIGITS + SYMBOLS


def meets_policy(password: str) -> bool:
    return (
        any(c in UPPER for c in password)
        and any(c in LOWER for c in password)
        and any(c in DIGITS for c in password)
    )


def generate_with_policy(length: int = 20) -> str:
    if not 12 <= length <= 128:
        raise ValueError("Unsupported password length")

    for _ in range(1000):
        candidate = "".join(
            secrets.choice(POLICY_ALPHABET) for _ in range(length)
        )
        if meets_policy(candidate):
            return candidate

    # Never switch to an insecure generator when filtering fails.
    raise RuntimeError("Cannot satisfy password policy")


result = generate_with_policy()
assert meets_policy(result)
assert len(result) == 20
```

This code **does not fix the positions of symbols or digits**. Every compliant string over the base alphabet has equal probability among accepted candidates. However, if a product has complex rules, valid string counts and success probabilities must be analyzed separately; never pick an arbitrary retry threshold or create an unbounded loop.

**Prefer policies that allow long passwords, password manager pasting, and breached-password blocklist checks**, over cumbersome character-composition rules. A properly generated random password must still be **unique per service**.

## 10. JavaScript: Web Crypto instead of `Math.random()`

In browsers supporting Web Crypto, `crypto.getRandomValues` can draw random bytes. The example below uses rejection sampling to avoid modulo bias when the alphabet size does not evenly divide 256:

```javascript
const alphabet =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZ" +
  "abcdefghijklmnopqrstuvwxyz" +
  "0123456789-_";

function generateRandomPassword(length = 20) {
  if (!Number.isInteger(length) || length < 12 || length > 128) {
    throw new RangeError("Unsupported length");
  }
  if (alphabet.length < 2 || alphabet.length > 256) {
    throw new Error("Alphabet must contain 2..256 characters");
  }
  if (new Set(alphabet).size !== alphabet.length) {
    throw new Error("Alphabet contains duplicates");
  }

  const maxExclusive =
    Math.floor(256 / alphabet.length) * alphabet.length;
  let output = "";

  while (output.length < length) {
    const batch = new Uint8Array(64);
    crypto.getRandomValues(batch);
    for (const value of batch) {
      if (value >= maxExclusive) continue;
      output += alphabet[value % alphabet.length];
      if (output.length === length) break;
    }
  }

  return output;
}

const password = generateRandomPassword(20);
if (password.length !== 20) {
  throw new Error("Generation failed");
}
// Never send password to analytics, console, or telemetry.
```

For the 64-character alphabet above, `maxExclusive=256`, so no bytes are rejected; the code remains suitable for other ASCII alphabets within bounds. For Unicode sets containing emoji or multi-code-unit characters, `alphabet[index]` is no longer suitable for independent Unicode character indexing; store an **array of allowed elements** and pick indices via a secure API.

**Regarding trust boundaries:** client-side password generation avoids having the server create and transmit that password, yet JavaScript on the page can still be observed by malware, browser extensions, or third-party scripts. Protect script origins, CSP, dependencies, analytics, and data access. **The backend remains responsible for validating policy and hashing the password when receiving registration over TLS**, never trusting a client's claim that "the password is strong enough."

If the environment lacks a secure cryptographic API, raise an error; **never silently fall back to `Math.random()`**.

## 11. Random passphrases: selecting words from a wordlist

A passphrase can be easier to type and remember than a random character string, provided **words are chosen independently and uniformly from a suitable list**. What matters is not "6 words that sound random," but **how many entries the list has and how each entry is selected**.

Suppose there is a wordlist of **7,776 distinct words**, each chosen uniformly via CSPRNG. Each word provides:

\[
\log_2(7776)\approx 12.92\ \text{bits}.
\]

Six independent words correspond to:

\[
6\log_2(7776)\approx 77.55\ \text{bits}.
\]

This is the **ideal generation-process figure**, inapplicable to six words invented by a user from a meaningful sentence, song lyrics, movie titles, or common phrases. A list with duplicate words, biased selection, or a weak seed reduces real entropy.

### Python: unbiased word selection via `secrets.randbelow`

```python
import secrets
from collections.abc import Sequence


def generate_passphrase(
    words: Sequence[str],
    word_count: int = 6,
) -> str:
    # Example requires an exact 7,776-distinct-word list
    # loaded and verified from an approved source.
    if len(words) != 7776 or len(set(words)) != 7776:
        raise ValueError("Expected 7,776 distinct words")
    if not 4 <= word_count <= 12:
        raise ValueError("Unsupported word count")
    if any(not word or " " in word for word in words):
        raise ValueError("Unexpected wordlist item")

    chosen = [
        words[secrets.randbelow(len(words))]
        for _ in range(word_count)
    ]
    return " ".join(chosen)


# Load a trusted wordlist at the application layer; do not use
# a few sample words to generate production passphrases.
```

Within this lesson, **no real wordlist is provided**; the function merely demonstrates independent selection from a validated list. In production, check uniqueness, provenance, Unicode encoding, and word length. Never grab "the first 6 words seen in an article" as a random wordlist.

**Spaces or hyphens** are display formatting. If a passphrase contains Unicode, application policy must explicitly specify byte conversion (e.g., raw UTF-8 or NFC then UTF-8) and apply it consistently across registration and verification. Never strip accents, trim, or alter spaces after the verifier is stored.

## 12. Are physical dice and hardware devices necessary?

In a threat model where the password-generating computer is not trusted, a user can use **genuinely random physical dice** and a word table with clear selection rules. For instance, a 7,776-entry wordlist maps to five rolls of a six-sided die:

\[
6^5=7776.
\]

The conditions are that the dice are rolled **independently and fairly**, the word table has no duplicates, and outcomes are not skipped or swapped at whim. Biased dice, picking words that "sound better," or someone observing the written rolls all compromise practical security.

**Users are not required to roll dice** to get a good password. A trustworthy password manager using the OS CSPRNG is the common, convenient solution. Physical methods are a specialized option under matching threat models—not proof that default OS CSPRNGs are "unrandom."

## 13. Virtual machines, containers, snapshots, and boot time

Applications often run in the cloud, containers, or rapidly provisioned VMs. Here you must understand that **secret generator state** cannot be arbitrarily cloned.

### Risks to evaluate

- **Early boot:** embedded devices or older operating systems may not yet have fully initialized their randomness source. Use OS APIs with proper blocking/error signaling, rather than falling back to timestamps.
- **VM cloning/snapshots:** copying full CSPRNG state or a custom generator without proper reseeding can cause multiple clones to produce identical or predictable outputs. Follow hypervisor/OS guidance and test snapshot/restore workflows.
- **Containers:** containers typically share the host kernel, yet runtime state, configuration, and fixed application seeds can still cause bugs. Containerization **neither adds fresh entropy automatically** nor renders the OS CSPRNG insecure by default.
- **Fork and multi-process:** building an in-memory PRNG and forking can leave child processes with identical state. Use OS/runtime APIs with proper support instead of storing unmanaged un-reseeded seed/stream state.
- **Hardware RNG attachment:** hardware can fail or be misconfigured; operating systems may mix multiple sources and run health checks depending on the platform.
- **Test environments:** CI may use fixed seeds for tests; never let such initialization enter production images or configurations.

You cannot make blanket claims that "VMs always generate duplicate passwords" or "containers always have good entropy." Assessment must depend on the **specific OS, runtime, version, cloning method, and randomness source**.

### Should you manually reseed the CSPRNG on every request?

Usually **no**. Modern runtimes already manage initialization and state refreshes via the OS. Arbitrarily injecting timestamps or user data into a generator may add no security and can break mechanics. When compliance requires evaluating DRBGs, reseeding, or dedicated HSMs, follow platform documentation and organizational audit procedures.

## 14. Testing randomness sources: what can be tested and what cannot be proven?

Testing a password generator has two levels:

| Verification level | What can be verified | What cannot be proven by this test alone |
| --- | --- | --- |
| **Logic unit tests** | Correct length, alphabet, policy, error handling, rejection sampling | Whether the OS entropy source is strong enough |
| **API integration tests** | Uses `secrets` or Web Crypto properly, no weak fallback | Absence of malware or platform-wide flaws |
| **Distribution tests** | Catches gross bias or character mapping bugs | Unpredictability of the CSPRNG |
| **Environment tests** | Post-clone startup, proper API errors, no fixed seeds | Absolute global uniqueness across all strings |
| **Data-flow review** | No logs, no analytics, no unauthorized plaintext storage | Impossibility of future leaks across all other layers |

**Repeated outputs are a noteworthy anomaly, but do not automatically prove a weak generator.** When sampling from a finite space, collision probability is non-zero. Conversely, seeing zero duplicates across one million samples **does not prove the generator is unpredictable**.

### Do not measure "entropy production" by counting distinct characters

A random string can contain repeated characters. If a program tries to forbid adjacent duplicates so outputs "look more random," it alters the distribution and shrinks the possible space. A password with two identical consecutive letters **is not automatically weak** when both draws are independent and secure.

A character frequency test can catch modulo bias or picking the wrong alphabet, but cannot replace reviewing CSPRNG APIs and the threat model. In particular, never store production-generated passwords in metrics stores just to test randomness.

## 15. Relationship with salt, pepper, and password hashing

Entropy sources appear in several places in an authentication system, but **different secrets have different roles**:

| Data | Generation/source | Secret? | Where it is used |
| --- | --- | --- | --- |
| **Random password** | CSPRNG + uniform character/word choice | **Yes** | User or password manager; fed into KDF on registration |
| **Password salt** | CSPRNG, typically at least 16 random bytes per policy | **Need not stay secret** | Stored beside verifier; prevents hash reuse/precomputation |
| **Pepper** (if used) | Secret key generated/managed properly in secret manager/HSM | **Yes, separate from hash DB** | Additional protection with managed lifecycle and rotation capability |
| **Reset token** | CSPRNG, high entropy, short-lived | **Yes** | Proves authorization for a one-time reset flow |
| **Password verifier** | Argon2id/bcrypt/scrypt/PBKDF2 over password + salt, cost params | Sensitive auth data | Stored in DB; used by `verify` on login |

**A random salt does not turn a weak password into a strong one.** If a user picks `password123`, salts make hash records differ, yet an adversary with a DB dump can still test common candidates. Screen against breached-password blocklists and encourage unique CSPRNG-generated passwords.

**A pepper is not a salt.** Peppers are kept secret elsewhere; if the secret manager is unavailable, never omit the pepper for "temporary" verification. Pepper management requires dedicated authorization, backup, rotation, and incident response procedures.

## 16. Python: combining CSPRNG-generated passwords with Argon2id

The snippet below illustrates generating a password via CSPRNG, hashing with **Argon2id**, and verifying via the library API. It reuses `generate_password` from section 8, requires `argon2-cffi`, and **does not manually construct salts**.

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB, illustrative only
    time_cost=3,
    parallelism=1,
)

# Reuses generate_password() from section 8.
new_password = generate_password(20)
stored_hash = hasher.hash(new_password)

assert stored_hash.startswith("$argon2id$")
assert hasher.verify(stored_hash, new_password)

try:
    hasher.verify(stored_hash, "wrong-password")
except VerifyMismatchError:
    pass
else:
    raise AssertionError("Wrong password unexpectedly verified")

# Application stores only stored_hash in the DB; never write new_password
# to logs, queues, emails, or product analytics.
```

Argon2id generates a salt automatically on `hash` and stores the algorithm/parameters/salt inside the self-describing verifier string. The cost parameters above are **benchmarking examples**, not optimal defaults or universal requirements. In production, benchmark p50/p95/p99 verify latency, RAM usage, and concurrency, and protect the login flow with rate limiting/MFA.

**Do not send generated passwords in plaintext email by default.** When a new user needs a password, prefer letting them set one through a secure activation flow or password manager using a time-limited, single-use random token. When a password manager generates a password client-side, the backend receives it over TLS and stores only the verifier.

## 17. Safely distributing, storing, and using random passwords

Good entropy is a necessary condition, not a sufficient one. A properly generated 120-bit password copied into logs or stored in a public note is just as exposed as a weak password.

### Practices for password managers

- Create a **unique password per service** via CSPRNG.
- Select length and characters compatible with the target system; prefer adequate length over vague character-composition rules.
- Never reuse previously used passwords, even randomly generated ones.
- Protect the vault with strong authentication, MFA where appropriate, and secure recovery mechanisms.
- Avoid leaving passwords in the clipboard too long, screenshots, synced logs, public chats, or emails.
- When sharing access is required, use the password manager's sharing feature or provision separate identities instead of sending passwords over uncontrolled channels.

### Practices for applications accepting passwords

- **Allow password pasting** and integrate smoothly with password managers; do not force users to retype long strings.
- Use TLS, restrict sensitive scripts/analytics on password forms, and shield request payloads from access logs.
- Respect Unicode/UTF-8 with a stable policy; never silently `trim`, `lowercase`, or truncate passwords.
- Check overly common/breached passwords at password-setting time per policy.
- Store verifiers with Argon2id/scrypt/bcrypt/PBKDF2 with unique salts, appropriate cost, and rehash capability.
- Never treat a random password as an excuse to skip MFA, login rate limits, or reset-token protections.

If a generated password is exposed in a breach, **rehashing the same password with a higher cost does not un-leak that secret**. It must be replaced with an independently generated new password, sessions revoked as needed, and appropriate incident response applied.

## 18. Common entropy-source implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `random.choice` or `Math.random()` to generate passwords | Output is not designed to resist cryptographic prediction | Use `secrets`, Web Crypto, or OS CSPRNG |
| Seeding a PRNG with timestamp, PID, or user ID | Adversaries can search the small seed space | Let the OS/runtime manage the entropy source |
| Using a fixed seed to reproduce passwords in production | Multiple runs can regenerate the same strings | Restrict deterministic seeds strictly to isolated simulation tests |
| Hashing a weak timestamp with SHA-256 and calling it 256 bits of entropy | Does not add uncertainty to the original source | Use OS CSPRNG; never infer entropy from hash digest length |
| Choosing `byte % alphabet_size` when 256 is not divisible | Modulo bias | Use `secrets.randbelow`, `randomInt`, or rejection sampling |
| Using an alphabet with duplicate elements | Non-uniform output probabilities | Ensure character sets or wordlists are unique |
| Inserting a digit at a fixed final position | Shrinks possible space and leaks structure | Sample the entire string randomly then filter by policy if needed |
| Measuring entropy by the length of a human-chosen password | Overestimates guessing resistance | Distinguish generator ideal entropy from human-chosen passwords |
| Treating strings with repeated characters as "not random" | Alters output and introduces unnecessary bias | Evaluate generator and distribution; allow repeats |
| Falling back to a regular PRNG after a CSPRNG error | Produces predictable passwords right when the system fails | Fail closed and monitor the incident |
| Sharing seeds across VMs/replicas | May produce identical strings after clone/fork | Use platform APIs and safe reseed procedures |
| Reading raw hardware RNG directly without evaluation | Vulnerable to failing sources or drivers | Let the platform mix/check sources or use vetted hardware |
| Using a fast hash to store generated passwords | Hard to manage risk if DB leaks and a password is weak or leaked | Always use salted password hashing with a work factor |
| Storing generated passwords in logs for statistics | Creates a secret-leakage store | Log only aggregate generator metrics, never values |
| Claiming "100% secure" due to high ideal entropy | Ignores malware, phishing, reuse, reset, and storage | Protect the entire password lifecycle |

## 19. Test matrix

| Test case | Expected result |
| --- | --- |
| Python generator with valid length | Returns exact number of characters from allowed alphabet |
| Negative, too short, too long, or non-integer length | Controlled rejection, no unbounded allocation |
| Using 64-character alphabet | `L=20` corresponds to `120 bits` ideal when chosen uniformly |
| Duplicate characters in alphabet | Generic parser/generator refuses to treat this as uniform |
| Alphabet size not dividing 256 | Rejection sampling avoids modulo bias |
| Policy requiring character classes | No fixed positions; rejection sampling over valid strings |
| Secure random source unavailable | No fallback to `random`/`Math.random()` |
| VM snapshot/restore under approved procedure | No fixed seed config or cloned custom generator state |
| Multiple processes/replicas generating passwords | Each call uses platform-supported entropy API |
| Password manager creating multiple accounts | Never intentionally reuses the same password |
| Passphrase generator using wordlist | Counts distinct words properly, selected via CSPRNG |
| Re-entering Unicode password | Same normalization/UTF-8 policy across hashing and verification |
| Account storage with Argon2id | Fresh salt and properly formatted verifier, no plaintext stored |
| Valid/invalid login | Library verifies accurately; wrong result cannot bypass MFA |
| Password appears in breached list | Rejected per registration/change/reset policy |
| Logs, telemetry, and crash reports | Contain no passwords, tokens, salts/peppers, or full verifiers |
| Test environment with fixed seed | No such code path exists in production |
| Registration and verification load | Work factor and KDF concurrency stay within benchmarked budget |

**Testing note:** you cannot "prove a CSPRNG is secure" from 10,000 samples, frequency charts, or uniqueness checks. Application logic tests must accompany trust in the OS/runtime randomness source, configuration review, and data-flow protection.

## 20. Self-assessment scenarios

### Scenario A — Long password from timestamp

A service computes `SHA256(timestamp + user_id)` and takes the first 24 characters as the password. The dev team says: "24 characters, hundreds of bits of entropy."

**Question:** Is this conclusion valid?

**Suggested answer:** No. SHA-256 adds no new entropy to a predictable seed. An adversary can try timestamps/user IDs within a plausible range. Passwords must be generated from the OS CSPRNG and mapped without bias.

### Scenario B — Using `Math.random()` in the browser

A frontend has a "Generate strong password" button using `Math.random` to pick uppercase, lowercase, and digits.

**Question:** Why must this be fixed even with a large alphabet?

**Suggested answer:** `Math.random` is not designed to generate unpredictable secrets. Use `crypto.getRandomValues` with unbiased mapping; protect JavaScript/analytics as well because passwords can still leak after generation.

### Scenario C — Repeated characters treated as a bug

A generator using `secrets.choice` produces a string with two identical consecutive characters. A tester decides to fix it by re-drawing a different character.

**Question:** Should this be done to increase entropy?

**Suggested answer:** No. If each selection is independent, repeated characters are normal. Forcing no repeats alters the distribution and shrinks or skews the output space; evaluate the selection model, not whether something "looks random."

### Scenario D — Modulo bias

An application picks a random byte and takes `byte % 10` to choose a digit.

**Question:** Is it uniform?

**Suggested answer:** No, because 256 is not divisible by 10. Six digits have more input bytes mapped to them than the other four. Use `secrets.randbelow(10)` or rejection sampling.

### Scenario E — Cloning a VM with a custom seed

A service implements a PRNG from an in-RAM seed. The system snapshots the VM and clones 20 instances without reseeding. Instances generate identical password sequences.

**Question:** Is the bug in the passwords or the source?

**Suggested answer:** The generator source/design copied shared state. Never maintain an application-level PRNG with a static seed; use an appropriate OS CSPRNG and evaluate snapshot/restore lifecycles.

### Scenario F — Human-invented 6-word passphrase

A user picks 6 words from a familiar phrase and calculates entropy using `6 × log2(7776)`.

**Question:** Can that formula be used?

**Suggested answer:** No. The formula holds only for **6 independent, uniform selections** from a 7,776-word list. A meaningful sentence or song lyric has a very different, much more guessable distribution.

### Scenario G — Password manager clipboard leak

A password manager uses a CSPRNG to generate 20 characters from a 64-character set, but the app logs the copied password into analytics.

**Question:** Is the generator broken?

**Suggested answer:** Not necessarily; the flaw is in the **post-generation secret protection lifecycle**. Remove passwords from analytics/logs, protect the client, and rotate exposed passwords.

### Scenario H — Storing SHA-256 because generation is strong

A system generates 120-bit random passwords and decides to store `SHA256(password)` instead of Argon2id for speed.

**Question:** Why should standard password hashing still be used?

**Suggested answer:** The architecture must handle user-chosen passwords, legacy records, potentially reused/leaked passwords, policy changes, and DB dump risks. Use Argon2id/scrypt/bcrypt/PBKDF2 with salt and cost for consistent defense; never rely on assuming every password always has 120 bits of entropy.

## 21. Code review and deployment checklist

1. **Randomness source:** call OS/runtime CSPRNG; never use statistical PRNGs or timestamp seeds.
2. **Source-failure protection:** fail safely; never switch to a weak source automatically.
3. **Explicit entropy assumptions:** apply `L log2(A)` only under uniform, independent draws from a duplicate-free alphabet.
4. **Avoid modulo bias:** use `secrets.choice/randbelow`, `crypto.randomInt`, or proper rejection sampling.
5. **Length and character set:** support target systems, validate bounds, never force fixed-position patterns.
6. **Reasonable policy:** prioritize long, service-unique passwords, password managers, and breached-password blocklists.
7. **Passphrases:** validated wordlist source, distinct entries, each word chosen via CSPRNG.
8. **VM/containers:** verify snapshot/clone/fork behavior, boot-time readiness, and ensure test seeds never reach production.
9. **Do not treat statistical tests as sufficient:** test logic, review APIs, configurations, and data flows.
10. **Never log passwords:** keep outputs out of analytics, telemetry, URLs, crash dumps, or persistent queues.
11. **Store verifiers properly:** Argon2id or appropriate password KDF, unique random salt, and benchmarked work factor.
12. **Separate secret roles:** public salts, peppers in secret managers, reset tokens with dedicated lifecycles.
13. **Consistent Unicode handling:** versioned UTF-8/normalization policy; never arbitrarily truncate or alter secrets.
14. **Online abuse controls:** rate limiting, KDF concurrency bounds, MFA, session protection, and recovery controls.
15. **Post-generation protection:** password managers, TLS, clipboard/sharing controls, no reuse, and rotation procedures for exposed secrets.
16. **Periodic review:** review platform entropy, libraries, breached passwords, hash parameters, and user experience.

**The entropy source is the foundation of a random password, yet it cannot be judged by how chaotic a string looks.** Use a platform-managed CSPRNG, sample characters or words without bias, distinguish ideal entropy from human-chosen passwords, and protect outputs after generation. When passwords are used to register accounts, **still hash them with Argon2id or a dedicated password hashing algorithm with a unique salt and appropriate work factor**, while protecting login, reset, and session flows. Together, these layers form a secure password management lifecycle from generation through verification.
