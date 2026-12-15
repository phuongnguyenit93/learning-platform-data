# Password generator: generating secure random passwords

## 1. Why do we need a password generator?

In the **Random passwords** chapter, the **"Password generator"** lesson explains how to create an unpredictable password **from a cryptographic randomness source**, rather than asking humans to invent a string that "looks complex."

Users often pick passwords based on familiar words, proper names, dates, keyboard patterns, or an old string with a few characters tacked on. Those patterns can appear in an adversary's guessing dictionaries even when they satisfy uppercase, digit, and symbol requirements. A well-designed password generator produces random characters or words **following an explicit distribution**, from a sufficiently large set, independent of account names or user habits.

This topic belongs to the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module: learning how to store and verify passwords against offline guessing, distinguishing password hashing from general encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, using salts, tuning computational cost, upgrading hashes, and protecting the login flow.

**Critical limitation:** a generator helps **choose a password with adequate entropy**. It **does not replace** a password KDF, salt, MFA, rate limiting, or session protection. A random password can still be compromised via phishing, malware, logs, a breached password manager, or user reuse across services.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish ordinary pseudorandom number generators (PRNGs) from **CSPRNGs**.
2. Compute theoretical entropy for uniformly and independently chosen character strings or passphrases.
3. Explain **modulo bias** and unbiased sampling techniques.
4. Write a password generator with Python `secrets` and JavaScript Web Crypto / Node.js Crypto.
5. Understand why multi-class composition rules can **skew distributions** if implemented carelessly.
6. Design generators compatible with password managers, passphrases, Unicode, and legacy KDF limits.
7. Separate **account passwords**, **temporary passwords**, **reset tokens**, and **session tokens**.
8. Protect the generated password's lifecycle: creation, display, form autofill, TLS transmission, hashing, and storage.
9. Test a generator functionally without mistaking a few statistical checks for a security proof.
10. Design an adoption path using password managers, MFA/passkeys, and proper password hashing.

## 2. Strong random passwords vs. "complex-looking" passwords

Compare the following ways of choosing a password:

| Creation method | Illustrative example — never use as a real password | Assessment |
|---|---|---|
| User invents from name and year | `Minh@2026!` | Predictable pattern, despite meeting all character classes |
| Keyboard pattern with symbol substitution | `Qwerty!2345` | Likely present in common cracking dictionaries |
| Updating old password with a suffix | `OldPattern!02` | If the old password leaks, the new variant is easily guessed |
| Generator using CSPRNG and fixed alphabet | Freshly generated string independent of user details | Entropy can be quantified from the selection algorithm |
| Generator picking independent words from a large wordlist | Multiple random words joined into a passphrase | Easier to type/remember in some contexts; requires uniform word selection |
| Copying one random password across websites | CSPRNG-generated string, but reused | Still vulnerable to credential stuffing if one site is breached |

**Principle:** randomness is not a property of **surface appearance**. A messy-looking password is not necessarily hard to guess if created from a deterministic structure, a weak seed, or a small list.

For example, always forming `CapitalizedName + @ + current year` produces a small search space tied to personal information, no matter how complex the password looks.

### 2.1. What makes a generator trustworthy?

At a minimum, a password generator must have:

- A randomness source that is an **OS CSPRNG or a vetted cryptographic library**.
- Sampling calls **unpredictable** from timestamps, process IDs, user IDs, or known state.
- Character/word distributions matching the design, without unintended skew from `random % alphabet_size`.
- Clearly defined alphabet and length, transparent to users and policies.
- Reasonable input-size limits and generation bounds to prevent hangs or resource exhaustion.
- No sending newly generated passwords to analytics, external networks, or logs.
- Integration with password management and secure storage/autofill channels.

A generator must be **unpredictable to an adversary**. Everyone knowing the algorithm and alphabet does not weaken it if real entropy comes from the CSPRNG and the choice space is large enough.

## 3. CSPRNG: the component that determines unpredictability

### 3.1. Ordinary PRNGs are not secure by default

A PRNG built for simulation or games may produce sequences with reasonable statistical distributions, yet remain easy to predict if its seed or internal state is known. APIs such as:

```python
# INCORRECT PSEUDOCODE FOR PASSWORD GENERATION
import random
import time

random.seed(int(time.time()))
password = "".join(
    random.choice("abcdefghijklmnopqrstuvwxyz0123456789")
    for _ in range(16)
)
```

are unsuitable for authentication secrets. Python's `random` is built primarily for simulation/statistics, **not security**. Seeding with a timestamp makes the risk obvious, yet merely omitting `seed(...)` **does not turn** this module into a CSPRNG.

JavaScript's `Math.random()`, simulation RNGs, and similar time-seeded generators **must not be used** to create passwords, reset tokens, or recovery codes.

### 3.2. APIs to prefer

| Environment | Appropriate API | Notes |
|---|---|---|
| **Python** | `secrets.choice`, `secrets.randbelow`, `secrets.token_urlsafe` | `token_urlsafe` fits URL tokens; `choice` fits picking characters/words |
| **Browser JavaScript** | `crypto.getRandomValues` | Generates random bytes, then maps into an alphabet **without bias** |
| **Node.js** | `node:crypto.randomInt`, `randomBytes` | `randomInt` draws ranged indices, avoiding manual modulo |
| **Java/Kotlin** | `java.security.SecureRandom` | Use proper instance and APIs; never replace with `java.util.Random` |
| **Go** | `crypto/rand` | Distinct from `math/rand`, which is for non-security tasks |
| **.NET** | `RandomNumberGenerator.GetInt32` | Unbiased index selection; never use `System.Random` |

API names can vary by runtime or version, so consult official library documentation during implementation. Never write custom PRNGs, seed mixers, or timestamp hashes in place of a cryptographic entropy source.

### 3.3. Seeds and entropy sources

A CSPRNG is initialized with entropy from the environment's secure mechanisms. Applications **should not** feed timestamps, MAC addresses, usernames, or PIDs as seeds instead of using the OS source.

For special setups such as embedded devices, early boot, virtualization, or specialized containers, verify that the platform's entropy source is ready. Simple statistical tests cannot prove a seed is secret.

**Never regenerate the same password from a predictable seed.** If a product needs users to be able to recover passwords, the safe way is storing them in a protected password manager or providing dedicated recovery—not building a deterministic generator from email and registration date.

## 4. Theoretical entropy and guessing space

### 4.1. Formula for random character passwords

Suppose a generator chooses each character **independently and uniformly** from an alphabet of `A` distinct elements, and the password has a fixed length `L`:

```text
Number of possible strings = A^L

Shannon entropy / min-entropy under the independent uniform model:
H = log2(A^L) = L × log2(A) bits
```

For an alphabet of `a-z`, `A-Z`, `0-9`, we have `A=26+26+10=62`. Examples:

| Length L | Generation space | Approximate theoretical entropy |
|---|---|---:|
| 8 chars | `62^8` | 47.63 bits |
| 12 chars | `62^12` | 71.45 bits |
| 16 chars | `62^16` | 95.27 bits |
| 20 chars | `62^20` | 119.08 bits |
| 24 chars | `62^24` | 142.90 bits |

These figures **assume the algorithm genuinely draws uniformly and independently**. A generator using 62 characters with biased sampling, a 32-bit seed, or drawing from a list of 10,000 templates **does not achieve the entropy in this table**.

**No single bit threshold** guarantees safety across all contexts. Suitable levels depend on online/offline threats, hash KDFs, account sensitivity, re-typing ergonomics, and other defenses.

### 4.2. Why does length usually matter more than character tricks?

Expanding an alphabet from 62 to 94 characters raises entropy per character from about `log2(62)≈5.95` to `log2(94)≈6.55` bits.

Keeping the 62-character alphabet and increasing length **from 12 to 16 characters** adds roughly `4×5.95≈23.8` bits, expanding the space by `62^4`. That is why policies supporting **long generator-created strings** are generally more effective than forcing multiple character patterns into short passwords.

However, check **compatibility limits**: if a backend silently truncates inputs, entropy in the truncated portion **provides no protection** to that verifier.

### 4.3. How to calculate passwords with random length?

When a generator also picks length randomly within a range, you cannot arbitrarily take `average length × log2(A)` and call that guaranteed entropy for every password. An adversary may know or infer the length from UI, error messages, or leaked metadata.

For a **specific password with a known length**, analyze it using that length. In many products, using a **sufficiently strong fixed length** is simpler than trying to use "random length" to increase security.

### 4.4. Difference between entropy and actual guessing cost

`H` describes unpredictability at the **string generation source** under probabilistic assumptions. It does not specify how many milliseconds a server takes to verify, nor how many KDF evaluations an adversary can run on GPUs.

- When a **hash DB leaks**, Argon2id/scrypt/bcrypt/PBKDF2 with adequate cost makes each password guess more resource-intensive.
- During **online guessing**, rate limiting, MFA, and abuse detection restrict attempt counts.
- When a **password is phished or logged**, an adversary gets the literal password; high entropy **cannot save** an exposed copy.

Never naively multiply "entropy bits × KDF milliseconds" to claim an exact cracking timeframe; adversary hardware, tooling, and strategies vary enormously.

## 5. Choosing an alphabet: strong yet compatible

An alphabet should be clearly defined, contain no duplicate characters, and match the service's input/storage pipeline.

| Alphabet | Illustrative size | Pros | Trade-offs |
|---|---:|---|---|
| Lowercase `a-z` | 26 | Easy to type, minimal encoding issues | Needs greater length for the same entropy |
| Uppercase, lowercase, digits `A-Z a-z 0-9` | 62 | Broad compatibility, simple math | Contains visually ambiguous chars `0/O`, `1/l/I` |
| Printable ASCII without spaces | ~94 | More choices per character | Some websites, terminals, or users struggle with symbols |
| Unambiguous alphabet | Depends on list | Well-suited for manual typing | Smaller space; compute entropy from actual size |
| Words from a standardized wordlist | e.g., 7,776 words | Easy to read and remember if drawn uniformly | Needs multiple words, vetted list, and Unicode control |

**Do not assume special symbols automatically make a password stronger.** A random 24-character alphanumeric string can have a far larger guessing space than a human-chosen 10-character password using every character class.

### 5.1. Duplicate characters invalidate the formula

If an alphabet string is `"AABC"`, calling `secrets.choice` across 4 positions picks `A` with probability 2/4 rather than 1/3. When calculating `log2(A)`, `A` must be the **number of genuinely equiprobable choices**, not simply the length of a string containing repeats.

**Rule:** deduplicate characters; document the exact character set; use uniform sampling before applying the entropy formula.

### 5.2. Avoiding Unicode bugs and byte truncation

Generators often use ASCII for better compatibility, yet applications still need to support **Unicode passphrases and passwords** under a consistent policy. Distinguish among:

- Number of Unicode code points.
- Number of user-perceived characters (grapheme clusters).
- Number of **UTF-8 bytes** passed into the password KDF.

These are not identical units. An accented character or emoji can occupy multiple bytes.

With **bcrypt**, many historical implementations process at most **72 bytes** of a password; some libraries silently truncate while others reject. Generators must not create strings exceeding limits assuming all bytes will be verified. If a service uses legacy bcrypt, verify exact policy/library behavior and avoid silent truncation or data loss.

Never automatically `trim()`, lowercase, Unicode-normalize, or drop characters on the verification path if the creation hashing path did not do the same. Preprocessing changes require explicit versioning and migration.

## 6. Modulo bias: a subtle password generator bug

### 6.1. Why is `randomByte % N` not always uniform?

A uniform random byte has `256` values from 0 to 255. If an alphabet has `N=62` characters, computing:

```text
index = randomByte % 62
```

is not uniformly distributed because `256 = 62 × 4 + 8`:

- The first 8 indices receive **5** byte values.
- The remaining 54 indices receive **4** byte values.

That means some characters appear 25% more often by mapping count (5 vs. 4), even if input bytes are perfectly random. This makes actual entropy deviate from the "every character has probability 1/62" assumption.

In many cases a small bias compared to total entropy may not create an immediately exploitable flaw, yet a cryptographic generator should use the **correct algorithm** and avoid preventable bias.

### 6.2. Rejection sampling

With `N=62`, set `limit = floor(256/62)×62 = 248`:

1. Draw a random byte.
2. If the byte is from 248 to 255, **discard and draw again**.
3. If the byte is from 0 to 247, take `byte % 62`.

Now every index 0–61 corresponds to **exactly 4 accepted byte values**, making selection uniform.

```text
CSPRNG byte 0..255
       |
       v
  byte < 248? ---- NO ----> discard byte, draw again
       |
      YES
       |
       v
    byte % 62
       |
       v
  pick char at index
```

Standard library functions like Python's `secrets.choice`, `secrets.randbelow`, or Node.js's `crypto.randomInt` spare every project team from having to write this logic manually.

### 6.3. Do not set a tiny retry cap and fall back to a weak PRNG

Rejection sampling may require retries. Never switch to `Math.random`, direct modulo, or reuse old bytes "for speed" after a few rejections.

For reasonable alphabet sizes and standard algorithms, the rejection rate is low. If the random API fails, the system must **fail closed** for credential generation rather than silently generating a less unpredictable password.

## 7. Python: generator using `secrets.choice`

The example below uses only the Python standard library, a **unique** duplicate-free alphabet, and `secrets.choice`, without `random`.

```python
import math
import secrets
import string

ALPHABET = string.ascii_letters + string.digits
MIN_LENGTH = 16
MAX_LENGTH = 128

def generate_password(length: int = 24) -> str:
    if type(length) is not int:
        raise TypeError("length must be an integer")
    if length < MIN_LENGTH or length > MAX_LENGTH:
        raise ValueError("length is outside approved policy")

    # secrets.choice uses a cryptographic random source.
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

def theoretical_entropy_bits(length: int) -> float:
    return length * math.log2(len(ALPHABET))

password = generate_password(24)
assert len(password) == 24
assert set(password).issubset(set(ALPHABET))
assert theoretical_entropy_bits(24) > 140

# In real products, pass password to a secure password manager/form.
# NEVER print, log, or send password to telemetry.
```

**Why is this code correct within generator scope?**

- Uses no timestamps, user IDs, or simulation PRNGs.
- Each draw selects one character from 62 with equal probability via a secure API.
- Validates data type, length, and resource limits.
- Forces no uppercase/lowercase/digit structure by position.
- Claimed entropy matches the **equiprobable, independent** assumption.

**Why is this code not yet a complete authentication system?**

It does not encrypt password manager storage, integrate UI, check breached-password corpora, run a password KDF, manage sessions, or prevent phishing. Those controls belong in their respective components. The generator creates **new secrets**, rather than verifying or storing them.

### 7.1. Should punctuation be included in the alphabet?

If the target site supports it properly, you can include a tested set of punctuation. For example:

```python
PUNCTUATION = "!@#$%_-"
ALPHABET_WITH_SYMBOLS = (
    string.ascii_letters + string.digits + PUNCTUATION
)
assert len(set(ALPHABET_WITH_SYMBOLS)) == len(ALPHABET_WITH_SYMBOLS)
```

There is no general reason to forbid `'"`, spaces, or `&` in a properly built password backend; however, when a generator provides passwords to copy into older apps, compatibility must be tested. **Never use character blacklists to fix SQL/HTML injection bugs**: backends must use parameterized queries and context-aware escaping.

Choosing an easy-to-type/unambiguous alphabet can be better if users must type manually, provided **length is adjusted accordingly** and entropy is not excessively reduced.

## 8. Python: how to satisfy "at least one character per class" without bias?

Some legacy systems require at least one lowercase letter, one uppercase letter, one digit, and one symbol. While not the optimal security policy for every product, a generator may need compatibility.

**An easy mistake** is always placing a digit at the end, uppercase at the start, and a symbol second. That creates a **fixed positional pattern** and makes the actual space smaller than claimed for the full alphabet.

An illustrative way to comply with such a policy is to **draw the whole string uniformly** from the valid alphabet, and then **accept only** strings having all classes. The distribution across accepted strings is uniform **within the qualifying set**, provided each initial proposal is uniformly drawn.

```python
import secrets
import string

LOWER = string.ascii_lowercase
UPPER = string.ascii_uppercase
DIGITS = string.digits
SYMBOLS = "!@#$%_-"

ALL = LOWER + UPPER + DIGITS + SYMBOLS
assert len(set(ALL)) == len(ALL)

def meets_legacy_composition(password: str) -> bool:
    return (
        any(char in LOWER for char in password)
        and any(char in UPPER for char in password)
        and any(char in DIGITS for char in password)
        and any(char in SYMBOLS for char in password)
    )

def generate_for_legacy(length: int = 24) -> str:
    if type(length) is not int or not (16 <= length <= 128):
        raise ValueError("Invalid length")
    for _ in range(1000):
        candidate = "".join(
            secrets.choice(ALL) for _ in range(length)
        )
        if meets_legacy_composition(candidate):
            return candidate
    raise RuntimeError("Failed to generate policy-compliant password")

result = generate_for_legacy()
assert len(result) == 24
assert meets_legacy_composition(result)
```

This is **rejection sampling over strings**, distinct from character-index rejection sampling in the earlier section. Each candidate string is independent and equiprobable; accepting only qualifying strings introduces no bias among **valid strings**, even though the valid count is less than `len(ALL)^length`.

**Do not publish exact entropy as `L × log2(len(ALL))`** once the accepted set is restricted. If proving entropy for an enforced policy is required, evaluate the count of valid strings or a justified lower bound. With large lengths and sizeable classes, the difference may be small, yet **never assume it is zero**.

The loop has an explicit bound to avoid hanging on bad configurations. If a valid password cannot be produced, the program **raises an error** rather than falling back to a weak random source.

## 9. Browser JavaScript: using Web Crypto and rejection sampling

If passwords are generated **on the user's device**, browser apps can use Web Crypto `crypto.getRandomValues`. Never use `Math.random()`.

This example samples a **62-character ASCII** alphabet using unbiased random bytes:

```javascript
const ALPHABET =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";

// For n in [1, 256], use 1 byte and rejection sampling.
function unbiasedIndex(n) {
  if (!Number.isInteger(n) || n < 1 || n > 256) {
    throw new RangeError("Invalid alphabet size");
  }
  const limit = Math.floor(256 / n) * n;
  const buffer = new Uint8Array(1);

  for (;;) {
    crypto.getRandomValues(buffer);
    const value = buffer[0];
    if (value < limit) {
      return value % n;
    }
  }
}

function generatePassword(length = 24) {
  if (
    !Number.isInteger(length) ||
    length < 16 ||
    length > 128
  ) {
    throw new RangeError("Invalid password length");
  }

  let result = "";
  for (let i = 0; i < length; i++) {
    result += ALPHABET[unbiasedIndex(ALPHABET.length)];
  }
  return result;
}

const generated = generatePassword(24);
if (generated.length !== 24) {
  throw new Error("Unexpected generator output");
}
// Do not console.log(generated) in real applications.
```

**Details to remember:**

- `crypto.getRandomValues` provides cryptographic random bytes in supported browser environments.
- For `n=62`, values from 248 to 255 are discarded; remaining indices are uniformly distributed.
- This example allocates a new buffer per draw for readability; it can be optimized in batches while preserving the exact rejection sampling algorithm.
- Third-party browser scripts running on the same page can read input fields and JS values. A generator secure at the **randomness layer** does not replace XSS, CSP, and supply-chain controls.
- When a browser lacks a suitable crypto API, **do not fall back** to `Math.random()`.
- Do not confuse client-side password generation with a login protocol that never sends passwords: in traditional password-based account creation, the client still sends the new password over TLS to the Auth backend for password hashing.

### 9.1. Node.js: built-in secure index API

When generating passwords in Node.js, use `randomInt` from `node:crypto`, avoiding manual `randomByte % n`:

```javascript
const { randomInt } = require("node:crypto");

const ALPHABET =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";

function generateServerPassword(length = 24) {
  if (
    !Number.isInteger(length) ||
    length < 16 ||
    length > 128
  ) {
    throw new RangeError("Invalid length");
  }

  let value = "";
  for (let i = 0; i < length; i++) {
    value += ALPHABET[randomInt(ALPHABET.length)];
  }
  return value;
}

// Use only in an authorized flow;
// never send output to logs, email, or telemetry.
```

If a backend generates temporary passwords for accounts, it must have a **secure issuance policy**. Node.js having a CSPRNG does not make it safe to email plaintext strings to users or record them in support tickets.

## 10. Passphrase generator: random words instead of random characters

A password manager can create long character strings well-suited to autofill. However, when users must **read, write down, or type manually**, a passphrase made of randomly chosen words can be easier to use.

### 10.1. Entropy with independent word selection

Suppose you have a wordlist of **7,776 distinct words** (indexable by five six-sided dice rolls, since `6^5=7776`). If the generator picks words independently and uniformly:

```text
N = 7776 words
Entropy per word = log2(7776) ≈ 12.925 bits

5 words ≈ 64.62 bits
6 words ≈ 77.55 bits
7 words ≈ 90.47 bits
```

These numbers only hold if:

- The list has all `N` **distinct** entries.
- Each word is chosen uniformly and independently.
- The algorithm is not altered to prefer easier-to-remember, thematically related, or grammatical words.
- The passphrase is not "tweaked" to personal patterns after selection.
- Words are not drawn from a source with only a few thousand outcomes or a weak seed.

**Wordlists do not need to be kept secret.** It is the CSPRNG-chosen word order that creates entropy. Public wordlists also make quality auditing and bias avoidance easier.

### 10.2. Python example with a vetted wordlist

This example **accepts the word list from the caller**, never claiming any tiny sample list is strong enough:

```python
import math
import secrets

def generate_passphrase(
    words: list[str],
    word_count: int = 6,
    separator: str = "-"
) -> tuple[str, float]:
    if not isinstance(words, list) or len(words) < 2048:
        raise ValueError("Wordlist too small for example policy")
    if len(set(words)) != len(words):
        raise ValueError("Wordlist contains duplicate words")
    if any(not isinstance(w, str) or not w for w in words):
        raise ValueError("Wordlist contains invalid entries")
    if type(word_count) is not int or not (5 <= word_count <= 10):
        raise ValueError("Word count not allowed")
    if not isinstance(separator, str):
        raise TypeError("separator must be a string")

    chosen = [secrets.choice(words) for _ in range(word_count)]
    phrase = separator.join(chosen)
    entropy = word_count * math.log2(len(words))
    return phrase, entropy

# Production: pass a public, audited, versioned wordlist.
# Never supply user-chosen words in place of a randomness source.
```

This illustrates the **word-selection API**, without providing a real wordlist because list quality is part of the security model. In production, verify entry count, uniqueness, typing/display compatibility, encoding, and locale policies.

**A fixed separator** like a hyphen adds no entropy by itself. If the separator is also randomly chosen from a set, it may add a bit of choice, but should never be used to compensate for an entropy-poor wordlist.

### 10.3. Human-invented passphrases vs. random passphrases

A famous quote, song lyric, character name, or line of poetry—however long—can still be attacked by dictionaries. Similarly, `ten-meo-cua-toi-o-ha-noi` has personal structure and grammar, making it invalid to assign random-wordlist entropy to it.

**Do not treat word count as proof of sufficient strength** if the user picks the words. The `k × log2(N)` formula applies only when the **actual selection algorithm** matches the uniform assumption.

## 11. Generating passwords for password managers: UX alongside security

A password generator is most useful when users have a way to **keep a unique password per account** without memorizing long character strings.

### 11.1. Recommended flow

```mermaid
flowchart TD
    A["User opens registration / password change"]
    B["Password manager or generator creates password via CSPRNG"]
    C["Display appropriate length / alphabet options"]
    D["Save password into protected vault"]
    E["Autofill / fill password into form"]
    F["Send over TLS to trusted Auth backend"]
    G["Check policy and breached-password screening"]
    H["Hash with Argon2id/scrypt/bcrypt/PBKDF2 + fresh salt"]
    I["Store only encoded hash + metadata"]
    J["Use MFA/passkey and session management on login"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

Depending on the password manager, the order of **saving to the vault** and **completing registration** may differ. Ensure users do not lose their password if signup fails or saving has not finished. In some products, the generator creates and saves directly inside the password manager; websites do not need to invent their own vault.

### 11.2. Clipboard, autofill, and displaying passwords

- Prefer **exact website/origin-bound autofill** over forcing users to copy via the clipboard.
- If a copy button exists, clearly show status; recognize that the clipboard can be read or synced by other apps.
- Clipboard auto-clear timers are only a **mitigation helper**, not a guarantee that copies were erased everywhere.
- Allow users to temporarily reveal a password to check it, while preventing unauthorized screen capture/session replay.
- Never put passwords into URLs, query strings, logs, analytics, crash reports, or HTTP headers.
- Do not block pasting into password forms; doing so hinders password managers and users needing accessibility tools.
- Account for when a password is generated without the user saving it: provide a "Regenerate" button and clear warning before leaving the screen.

**Do not force users to re-read and type a 24-character random string on devices lacking password manager support** if the product offers stronger recovery options, passkeys, or better input methods.

### 11.3. Password managers do not eliminate all risks

A vault unlocked by malware, a compromised device, a lost sync account, or a weak master password remain risks to manage. A strong strategy also includes device locking, strong vault authentication, software updates, and properly designed recovery backups.

Never send vault contents to a third-party website or "password evaluator" unless that service genuinely needs it and has been vetted.

## 12. Server-generated passwords: when should the backend generate them?

Sometimes a server must generate an initial credential or a random password for a legacy system. However, **emailing a temporary password in plaintext should not be considered a good default**.

### 12.1. Provisioning new accounts

Instead of having the server generate a password and email it directly, generally consider:

1. Creating the account in an **inactive** state or without a login-capable password verifier.
2. Sending a **high-entropy, short-TTL, single-use random activation/reset token** to a verified channel.
3. Letting the user pick a password via a generator/password manager or register a passkey.
4. Hashing the password with a fresh salt using an approved KDF before enabling login.
5. Atomically consuming the activation token and applying account/session policies.

If a system must issue an initial password, use a trusted delivery channel, set an expiration, require immediate change as needed, prevent leaks via tickets/emails/logs, and enforce abuse controls. Never store plaintext "so support can look it up."

### 12.2. Are generated passwords suitable for machines?

For **service-to-service authentication**, **mTLS, workload identity, random API keys/tokens, or secret management mechanisms** are often more suitable than a human user password.

If a long-lived machine secret must be generated:

- Use a CSPRNG and sufficient bit length per the threat model.
- Store it in a secret manager/vault with ACLs, auditing, and rotation lifecycles.
- Never place secrets in source code, Docker images, URLs, or pipeline logs.
- Ensure clients and servers handle exact bytes/encoding properly.
- Do not assume machine secrets should be stored with the **same hashing policy** as user passwords if the protocol requires using the secret differently.

**A random string can be a password or a token** depending on how it is used. Cryptographic properties and issuance/revocation workflows must match the **credential's role**, not merely the string's shape.

## 13. How do passwords, reset tokens, and recovery codes differ?

| Secret | Who uses it? | Generation mechanism | Typical storage | Lifecycle |
|---|---|---|---|---|
| **Account password** | User/manager logging in | User-chosen or CSPRNG generator | **Password KDF** such as Argon2id, bcrypt, scrypt, PBKDF2 + salt | Longer-lived, with change/reset/rehash |
| **Reset/activation token** | Holder of designated recovery channel | CSPRNG, high entropy | Digest/HMAC of random token and metadata | Short TTL, single-use, specific scope |
| **Session ID/refresh token** | Authenticated client | CSPRNG or vetted token protocol | Hash/token state, expire/revoke by design | TTL, rotation, revocation |
| **Recovery code** | User when losing an auth factor | CSPRNG, possibly easy-to-type code | Secure verifier matching entropy, used state | Single-use; attempt limits and revocation |
| **API key** | Machine/automated integration | CSPRNG | Hash or secret manager depending on usage/verification | Scoped permissions, expiration, rotation |

**Do not confuse `secrets.token_urlsafe(32)` with a character-based password generator.** It is great for producing a random bearer token to pass in a URL when securely designed, but not always suitable for passwords typed by hand. Conversely, a randomly generated password emailed as "your new password" can be leaked despite flawless randomness.

### 13.1. Why do passwords still need a KDF if they are already random?

When a user's password is created by a strong generator, entropy can be high. Yet an authentication system manages **many accounts**, including human-chosen passwords, legacy credentials, and future policy changes.

Applying an appropriate KDF to password verifiers ensures you:

- Do not have to guess which passwords are strong before deciding storage protection levels.
- Maintain a uniform credential format with salt, cost, version, and verification flow.
- Protect against users picking weak passwords or flaws in a generator.
- Support controlled migration and rehashing.

Never downgrade to `SHA256(password)` or plaintext storage just because one particular password came from a CSPRNG.

### 13.2. Why can reset tokens store a SHA-256 digest?

For a **256-bit random token** created by a CSPRNG, the hash-guessing model differs completely from human-chosen passwords. Storing a SHA-256 fingerprint/digest of a high-entropy token can be suitable for lookup/matching, given TTL, scope, single-use, access control, and rate limiting.

Do not generalize this into "plain SHA-256 is enough to store any password." **Input entropy and credential lifecycle** are two distinct design parameters.

## 14. Placing the password generator properly in the login lifecycle

```mermaid
sequenceDiagram
    participant U as User / Password manager
    participant A as Auth service
    participant P as Password policy
    participant K as Password KDF
    participant DB as Credential DB
    U->>U: Generate new password with CSPRNG
    U->>A: Send new password over TLS
    A->>P: Check length / blocklist / breached
    P-->>A: Policy passed
    A->>K: Hash with fresh salt + current cost
    K-->>A: Encoded password hash
    A->>DB: Save hash and credential version
    U->>A: Login password over TLS
    A->>DB: Fetch stored hash
    DB-->>A: Scheme, salt, cost, digest
    A->>K: Verify candidate with stored salt/cost
    K-->>A: Match / mismatch
    A->>A: Account policy, MFA, session management
    A-->>U: Login outcome
```

### 14.1. When creating a new hash

- Generator creates password inside the user's trust boundary or appropriate backend.
- Policy can check size, blocklists, and breached passwords.
- KDF generates a **unique random salt** for every new password hash.
- Store `scheme/version/cost/salt/digest` or a self-describing string.
- Never store passwords in logs, message queues, or analytics systems.

### 14.2. When verifying a stored password

- **Never call the generator to generate a "test" password or a new salt during verification.**
- Fetch the hash for the identified account and check metadata/scheme/cost.
- Call the library's `verify` API with the stored salt/cost.
- Limit KDF concurrency to resist DoS; enforce account policies, MFA, and session management.
- Never write early-exit comparisons for digests/MACs when comparing at the primitive level.

### 14.3. When changing a password

The password manager generates a **new, independent** password from the old one. The backend verifies change authorization (current password or step-up), validates the new password, computes a KDF hash with a fresh salt, and updates conditionally.

Consider revoking previously issued sessions and refresh tokens, syncing credential version/auth epoch state, and sending a security notification. A password generator **does not automatically revoke old sessions**.

## 15. Preventing breached passwords and reuse

A strong random password reduces the chance of matching exposed strings, yet overall design still requires screening where appropriate.

### 15.1. Breached-password screening

When users create or change passwords:

- Candidate passwords can be checked against an **internal list**.
- If using an external hash-prefix range lookup service, send only the **specified prefix**, check suffixes inside your trust boundary, and review privacy implications.
- **Never send plaintext passwords** or full unsalted fast digests to external APIs.
- Distinguish **FOUND**, **NOT_FOUND**, and **UNKNOWN** (service unavailable).
- Never treat NOT_FOUND as proof that a password has never been exposed.

### 15.2. Unique password per service

Even with very high entropy, **password reuse** remains dangerous. If one service gets phished or leaks plaintext passwords in logs, an adversary can try that exact password on other services.

Password managers enable a **different password per account**. Where supported, phishing-resistant WebAuthn/passkeys reduce reliance on shared secrets.

### 15.3. Do not attempt to check reuse by collecting passwords from other websites

An application has no business asking users to submit passwords from other services to check for reuse. Cross-site screening techniques can introduce severe privacy risks and create a new secret hoard.

Safer approaches are educating on password managers, blocking known-breached passwords, providing passkeys/MFA, and defending logins against credential stuffing.

## 16. Runtime safety: memory, logs, timeouts, and devices

### 16.1. Assigning a variable does not mean a string is gone from RAM

In garbage-collected languages like Python or JavaScript, a password may exist in multiple string copies, heap regions, runtime snapshots, or debugging tools. Setting a variable to `None` or an empty string **does not guarantee all copies are wiped from memory**.

A risk-reducing design:

- Minimize unnecessary copies.
- Avoid passing passwords through message queues, crash reports, or analytics.
- Limit how long secrets stay in memory where possible.
- Never capture production heap dumps containing credentials without strict controls.
- Protect endpoints and devices: malware or malicious extensions can read passwords before hashing.

If zeroization or specialized memory handling is required, choose appropriate APIs/runtimes and understand practical limits. Never claim "password securely wiped" merely because of a variable assignment.

### 16.2. Never transmit passwords over arbitrary channels

- Never put passwords in GET query strings, fragments, redirect URLs, or arbitrary HTTP headers.
- Never send via email/chat/tickets or ask support to read them "for verification."
- Never `console.log(password)`, log POST bodies, or send to telemetry.
- Never send plaintext to a breached-password screening provider.
- Never store unhashed passwords in DBs, `localStorage`, or unprotected temp files.
- Never take images/screenshots of passwords for deployment docs.
- Never allow form password fields to be recorded by session replay or third-party scripts.

HTTPS/TLS protects passwords **in transit to a trusted backend**; it does not ensure the destination endpoint or scripts on the same page keep secrets safe if badly designed.

### 16.3. Should generation calls be rate-limited?

A CSPRNG generator is usually cheap, yet UIs/APIs still need to:

- Bound unusually large lengths to prevent CPU/memory/DOM DoS.
- Prevent unauthenticated callers from triggering unbounded KDF work or email sending via a "generate password" endpoint.
- Rate-limit endpoints with side effects such as registration, reset, and credential issuance.
- Avoid sending each generation event with password contents to analytics.
- Avoid "continuous auto-regeneration" when a user has not yet saved a password.

A good generator **does not need to be intentionally slow**; slowness is the job of the password KDF during storage/verification, not a cryptographic requirement of random selection.

## 17. Testing a password generator properly

### 17.1. Meaningful tests

| Test | Expectation |
|---|---|
| Generate many passwords at valid lengths | Each result matches requested length |
| Too small / too large length inputs | Rejected by policy without hanging |
| Boolean/float/string instead of integer | No dangerous implicit type coercion |
| Alphabet with duplicate characters | Rejected or normalized safely |
| CSPRNG API unavailable | Fails closed, **no fallback to weak PRNG** |
| 62-character alphabet | Indices generated via `secrets.choice`/rejection sampling, no modulo bias |
| Multi-class requirement | Result satisfies criteria without pinning class positions |
| Wordlist with duplicates or too small | Refuses to publish entropy based on wrong size |
| 24-char ASCII password with legacy bcrypt | Verifies byte length and actual verifier compatibility |
| Unicode/passphrases | Consistent create/verify; no silent `trim` or normalization |
| Browser generator | No `Math.random`; no leaks via console/session replay |
| Calls from Auth backend | No passwords in logs/APM/message queues |
| Saving new password | KDF generates fresh salt, stores only encoded hash |
| Changing password | Step-up/session revocation policy enforced, no concurrent credential overwrite |
| API hit with burst requests | Appropriate rate limits and task bounds |

### 17.2. Mocked unit tests must never become production CSPRNGs

In unit tests, you can inject a **mock random source** to verify discarding out-of-range bytes and selecting from the alphabet accurately. This tests the mapping logic.

**However**, deterministic sources used in tests must never become a production configuration or fallback. If tests use fixed seeds to reproduce fixtures, use them solely for non-secret dummy fixtures.

### 17.3. Statistical tests do not prove cryptographic security

Counting character frequencies over a batch of outputs can catch extreme bugs—for example, a character never appearing. However:

- A predictable PRNG can produce very clean character distributions.
- A correct CSPRNG can produce slight frequency skews on small samples purely by chance.
- Simple chi-square tests do not prove internal seed state cannot be inferred.
- Never use statistics to "certify 128-bit security" without evaluating the algorithm, randomness source, and entire implementation.

Combine **algorithm review**, standard cryptographic APIs, boundary testing, and production configuration checks. Tests should focus on what is genuinely observable and provable.

## 18. Case study: a complex-looking but predictable generator

An internal app has a "Generate strong password" button using the following logic:

```javascript
// BAD PSEUDOCODE — NEVER USE TO ISSUE PASSWORDS
function insecurePassword(userId) {
  const prefix = "Welcome!";
  const suffix = new Date().getFullYear().toString();
  return prefix + userId.toString().slice(-3) + suffix;
}
```

The generated string has uppercase, lowercase, an exclamation mark, digits, and may exceed minimum length. The dashboard reports "100% of auto-generated passwords pass complexity policy."

Yet an adversary can know `userId`, the year, and the common template. The actual number of possible strings is tiny and **bears no relation** to the claimed entropy of a large alphabet.

### 18.1. Flaws to identify

1. Does not use a CSPRNG.
2. Key components are predictable data.
3. Passwords across accounts share an identical pattern.
4. Reuse risk when employees recreate accounts each year.
5. Evaluation relies solely on regex rather than guessability.
6. Sending passwords via onboarding email adds distribution-channel leakage risk.
7. If the backend stores raw SHA-256, a DB leak enables rapid offline guessing.
8. If changing passwords does not revoke sessions, already logged-in attackers keep access.

### 18.2. Alternative design

- For **employee accounts**, consider issuing a **short-lived, random, single-use activation link** or enrolling via IdP/passkeys.
- If a new password is truly needed, generate it via `secrets.choice`, `SecureRandom`, or an equivalent secure API with sufficient entropy.
- Let users store unique account passwords in a password manager rather than emailing plaintext.
- Backend stores only password hashes with proper salt/cost, e.g., Argon2id where policy/infrastructure support it.
- Never log passwords or let support read them back.
- Provide MFA/passkeys, secure reset, and session/revocation management.
- Measure via tests and threat modeling, not merely regex compliance rates.

**Lesson:** the **unpredictability of the generation algorithm** matters far more than whether a string looks weird or mixes character types.

## 19. Common mistakes and fixes

| Mistake | Consequence | Appropriate replacement |
|---|---|---|
| Using Python `random` or `Math.random()` | Outputs predictable from seed/state | Platform CSPRNG API |
| Seeding with timestamp/user ID | Shrinks secret space | OS entropy source |
| Using `randomByte % 62` | Introduces modulo bias | `secrets.choice`, `randomInt`, rejection sampling |
| Alphabet has duplicate characters | Non-uniform probabilities | Check uniqueness and recalculate entropy |
| Pinning symbols to fixed positions | Creates predictable positional patterns | Draw uniformly within the valid set |
| Claiming `L×log2(A)` despite biased generator | Exaggerates entropy | Compute from actual generation distribution/space |
| Calling human-chosen memorable passwords "random" | No uniform sampling guarantee | Pick characters/words independently via CSPRNG |
| Using a wordlist that is too small | Low number of possibilities | Sufficiently large, distinct, audited wordlist |
| Reusing passwords across websites | Credential stuffing when one site leaks | One unique password per account |
| Emailing plaintext temporary passwords | Leaks via mailbox/support/logs | One-time activation/reset token when appropriate |
| Storing random passwords with raw SHA-256 | Inconsistent KDF policy, risks for weaker passwords | Dedicated password KDF + salt |
| Increasing entropy without stopping phishing | Passwords can still be stolen verbatim | MFA/passkey, session protection |
| Ignoring bcrypt's 72-byte limit | Can drop part of the password | Verify byte length/legacy behavior, plan migration |
| Blocking paste/autofill | Hinders password managers | Support convenient password input/autofill |
| Printing passwords to `console.log`/traces | Creates new secret copies | Redaction and data minimization |
| Treating a frequency chart as a CSPRNG certificate | Does not prove unpredictability | Review RNG source and standard primitives |
| Hiding password login for passkeys while leaving weak fallback | Weakest path still gets exploited | Enforce server-side auth policy and proper recovery |

## 20. Pre-production password generator checklist

**Generator design:**

- [ ] Uses the platform **CSPRNG**, not simulation PRNGs or timestamp seeds.
- [ ] Alphabet is clearly defined and contains no duplicate characters.
- [ ] Length is adequate for the threat model and supports password managers.
- [ ] Characters/words are chosen uniformly and independently, without modulo bias.
- [ ] If multi-class conditions exist, valid space is analyzed and fixed positions are avoided.
- [ ] Passphrase wordlists are vetted, have enough unique words, and are sampled via CSPRNG.
- [ ] Invalid configs or CSPRNG errors fail closed.
- [ ] Never silently truncates passwords, drops suffixes, or alters Unicode outside policy.

**Lifecycle protection:**

- [ ] Never logs passwords, full hashes, tokens, or candidate passwords in telemetry.
- [ ] Client-generated passwords are saved/autofilled via password managers or protected UI.
- [ ] Submissions to the Auth backend use TLS and appropriate bodies; never sent to third parties.
- [ ] Breached-password screening has a privacy policy, never sending plaintext to external APIs.
- [ ] Backend uses approved Argon2id/bcrypt/scrypt/PBKDF2 with proper salt/cost.
- [ ] New passwords are hashed with fresh salts; verifying old hashes uses stored salt/cost.
- [ ] KDF concurrency, RAM/CPU budget, and backpressure are controlled.
- [ ] Password change/reset uses proper reauthentication/recovery and revokes sessions/tokens by risk.
- [ ] Password managers, autofill, paste, Unicode, and accessibility are tested.
- [ ] If generating temporary credentials, enforce issuance channels, TTL/rotation, and avoid plaintext email by default.

**Verification:**

- [ ] Functional/boundary/compatibility tests use **dummy** passwords.
- [ ] Verified no secrets appear in outbound requests, access logs, APM, session replay, or crash dumps.
- [ ] Alphabet/mapping and rejection sampling verified with unit tests.
- [ ] Clean character frequencies are not treated as proof of CSPRNG security.
- [ ] Verified created accounts can log in, change/reset passwords, and recover lost devices.
- [ ] Incident response plan exists if a generator ever used a weak PRNG or leaked passwords.

## 21. Self-check questions

1. Why can a password containing uppercase, digits, and symbols still be predictable?
2. How does a CSPRNG differ from a simulation PRNG? Why is `Math.random()` unsuitable for creating passwords?
3. With a 62-character alphabet and length 20, approximately how many bits of theoretical entropy exist?
4. What assumptions does the `L×log2(A)` formula rely on?
5. Why does an alphabet with duplicate characters make entropy diverge from string length?
6. With bytes from 0 to 255 and a 62-character alphabet, how does modulo create bias?
7. Which bytes does rejection sampling discard when computing indices for 62 characters?
8. Which Python API should be used to choose random characters? What are the equivalents in Node.js and browsers?
9. Why should a generator not always place digits at the end and symbols at the start of passwords?
10. How can a uniformly sampled 7,776-word list be used to compute the entropy of 6 words?
11. Why cannot a long human-invented passphrase be assigned the same entropy as a randomly chosen passphrase?
12. What is the benefit of a password manager besides storing secrets?
13. Why is a high-entropy password still dangerous if reused across multiple services?
14. Why does a random-string password generator not replace a password KDF and salt?
15. With legacy bcrypt, why check **72 bytes** instead of 72 characters?
16. Why can a reset token be stored as a digest of a random token while user passwords must still use a password KDF?
17. When should a single-use activation link be used instead of emailing a temporary password?
18. Why does `password = None` not guarantee the password has vanished from runtime memory?
19. When testing a generator, why does a character frequency chart not prove outputs are unpredictable?
20. If a generator is strong, yet login lacks MFA/rate limiting and support can read passwords, what risks remain?

**Key takeaway:** **A secure password generator must use a CSPRNG, unbiased sampling, and a sufficiently large choice space**. Entropy does not come from surface complexity or regexes; it comes from generating independent, unpredictable characters/words. Once created, passwords must be managed as secrets: never logged, never sent to third parties, never reused, stored in password managers where appropriate, and **stored server-side solely as verifiers using Argon2id, bcrypt, scrypt, or PBKDF2 with proper salts and work factors**. Complementary defenses such as breached-password screening, MFA/passkeys, rate limiting, and recovery remain essential.
