# Length and Search Space

Are longer passwords usually harder to guess than shorter ones? **Yes, when characters are chosen randomly and independently from the same character set.** However, a long string invented by a human can still be easy to guess if it is a familiar phrase, proper name, keyboard pattern, or an old password simply appended with the current year. Therefore, to evaluate a password's resistance to guessing, we need to understand **length**, **search space**, and **how the password is generated**.

This lesson belongs to the **Entropy** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module aims at storing and verifying passwords securely against offline guessing attacks, distinguishing password hashing from decryptable encryption, evaluating Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning cost, upgrading hashes, and protecting login flows. The knowledge in this lesson helps answer a key question: *How many possibilities does a password offer to test, and how does password hashing alter the cost of guessing?*

## 1. Length, Character Set, and Search Space

**Length** (`L`) is the number of character positions in a password. The **character set** (*alphabet*) is the set of characters allowed at each position, of size `A`. The **search space** is the total number of candidate strings that can be produced under those rules.

If each position is chosen **independently, randomly, and uniformly** from the same set of `A` characters, and the password always has exact length `L`, then:

```text
N = A^L

N : number of distinct passwords that can be generated
A : number of characters selectable at each position
L : number of character positions
```

For example, a six-digit PIN allowing leading zeros with each digit chosen randomly has `10^6 = 1,000,000` possibilities. An eight-character lowercase `a–z` password, if characters are chosen randomly, has `26^8 = 208,827,064,576` possibilities.

The formula `A^L` does **not** automatically apply to human-invented passwords. It counts the number of strings *that could be created*, not proof that users chose uniformly across all those strings. If users consistently pick from a small set of familiar patterns, the attacker's effective candidate set can be vastly smaller.

When length is allowed to vary from `L_min` to `L_max`, with the same alphabet and assuming no additional rules, the total number of strings is:

```text
N = A^L_min + A^(L_min + 1) + ... + A^L_max
```

For example, numeric-only PINs from 4 to 6 digits allowing leading zeros: `10^4 + 10^5 + 10^6 = 1,110,000` strings. This is **counting possibilities**, not yet an entropy assessment of users' PIN selection habits.

## 2. Converting Search Space to Entropy Bits

For a random variable with `N` **equiprobable** outcomes, entropy equals `log2(N)` bits. With the independent, random, and uniform character generation above:

```text
H = log2(N) = L × log2(A)   (bits)

Adding 1 character:
  Number of possibilities increases A times.
  Entropy increases by log2(A) bits.
```

Entropy bits measure **the unpredictability of the secret generation process**, not the physical bit count in a UTF-8 string, not the hash size, and not a "strength score" you can deduce accurately merely by looking at an arbitrary password.

| Secret Generation Method | Search Space `N` | Theoretical Entropy `H` |
| --- | ---: | ---: |
| 6-digit PIN, uniform and independent choice | `10^6 = 1,000,000` | ≈ **19.9 bits** |
| 8 lowercase letters `a–z`, uniform choice | `26^8 ≈ 2.09 × 10^11` | ≈ **37.6 bits** |
| 12 characters from 62 letters/digits, uniform choice | `62^12 ≈ 3.23 × 10^21` | ≈ **71.5 bits** |
| 5 words chosen independently from a 7,776-word list | `7,776^5 ≈ 2.84 × 10^19` | ≈ **64.6 bits** |
| 20 characters chosen independently from 64 symbols | `64^20 = 2^120` | **120 bits** |

The numbers in the table are **bounds of the stated random generation model**. They are not estimates for user-chosen passwords like `NguyenVanA2026!` or a self-composed Vietnamese sentence. Nor does the table imply that the same guessing speed can be achieved across all hashing algorithms.

### What Happens When Length Increases?

Assume the same 62-character set consisting of lowercase letters, uppercase letters, and digits:

- Going from 11 to 12 characters increases the number of strings by **62 times**.
- Each additional random character adds about **5.95 bits**.
- Going from 12 to 16 characters increases possibilities by `62^4` times, or about **14.8 million times**.

Under the randomness assumption, increasing length grows the search space **exponentially**, not linearly. This is why length has a strong impact. However, if adding characters merely means appending `1234` or `!2026` out of common habit, those four extra characters cannot be treated as chosen independently and uniformly.

## 3. Search Space Is Not Equivalent to Real-World Guessing Resistance

Attackers usually do **not** try every string in alphabetical order. When guessing human-chosen passwords, they can prioritize frequent candidates, linguistic variants, keyboard patterns, strings appearing in prior breaches, and rules users commonly apply.

Compare:

| Password or Creation Method | Observation |
| --- | --- |
| A 16-character string generated by a cryptographic random number generator from a known alphabet | Entropy can be calculated under the uniform, independent choice model |
| A long string containing a username and birth year | Predictable structured parts; `A^L` must not be used to claim corresponding entropy |
| A 5-word phrase **drawn randomly and independently** from a 7,776-word list | Model has `7,776^5` possibilities; if uniform, about 64.6 bits |
| A meaningful sentence invented by the user | May be very long but follows linguistic rules; `W^k` cannot be applied directly if words were not drawn randomly |
| A unique password reused across multiple services | Even if hard to guess, it may leak on one service and be used to log into another without guessing |

Statistically, entropy depends on the **probability distribution** of the password generation source. For non-uniform outcomes, the Shannon entropy formula is:

```text
H(X) = - Σ p(x) × log2(p(x))

p(x) : probability that the source generates password x
```

When guessing the most likely passwords first, one must also examine individual candidate probabilities and the **probability of success within a guess budget**, rather than just a single average entropy number. Another concept is *min-entropy* `H∞ = −log2(max p(x))`, reflecting the highest-probability outcome. Neither Shannon entropy nor min-entropy should be interpreted as an exact measurement derivable from a single human-chosen password string.

**Practical takeaway:** To assign entropy via `A^L` or `W^k`, you must know that the **generation process** selected uniformly and independently. "Strength meters" based solely on length and character-class count can overestimate structured passwords.

## 4. Number of Attempts and Guessing Probability

Suppose a password is chosen uniformly from `N` possibilities, and an attacker tests `q` **distinct** candidates. Without additional information about the user's selection:

```text
P(guessing correctly after q attempts) = min(q / N, 1)

Maximum attempts to cover all possibilities: N
Average attempts to find the right one (if exhaustively searching as needed): (N + 1) / 2
```

With a uniformly chosen six-digit PIN, if 1,000 **distinct** PINs can be tested, the probability of hitting the right one is `1,000 / 1,000,000 = 0.1%`. Covering everything requires one million candidates, though real systems must restrict attempts through the login interface to prevent that from happening.

For **non-uniformly chosen** passwords, the formula `q/N` may fail to reflect reality. Attackers guessing popular passwords first can achieve a much higher success rate after the same number of attempts. If they possess prior breach data or know an organization's password rules, candidate ordering can also outperform random trials.

### Attempt Rate Is a Separate Variable from Entropy

Search space indicates **how many candidates can exist**. Attempt rate indicates **how many candidates can be checked per second** in a specific environment. Purely for illustration and assuming a steady rate `r` attempts/second:

```text
Time to exhaust N candidates ≈ N / r (seconds)
Average time if password is uniformly chosen ≈ (N + 1) / (2r)
```

Hypothetical example: one million candidates at `r = 1,000` checks/second takes about **1,000 seconds** to exhaust, and an average of about **500 seconds** to find a uniformly chosen value. This is merely arithmetic; **1,000 checks/second is not a default speed for Argon2id, bcrypt, scrypt, PBKDF2, or any specific hardware**.

When examining a real system, you cannot state cracking time from password length alone. You must know the password storage algorithm, cost parameters, hardware, number of targets, budget, and the attacker's guessing strategy.

## 5. Online vs. Offline: Same Entropy, Different Attack Cost

```mermaid
flowchart TD
    A[Attacker wants to guess a password] --> B{Obtained stored verifier?}
    B -->|No| C[Try via login API]
    C --> D[Rate limiting, MFA, anomaly detection]
    B -->|Yes| E[Test candidates offline on private hardware]
    E --> F[Hash using stored salt, algorithm, and cost]
    F --> G{Result matches verifier?}
    G -->|No| E
    G -->|Yes| H[Correct candidate guessed]
```

- **Online attack:** Candidates are sent to the application. The server can enforce rate limits, monitor anomalous behavior, and require multi-factor authentication. These measures restrict or reduce the value of password guessing on the login path.
- **Offline attack:** Once the hash, salt, and parameters are copied, the attacker can test candidates independently. API rate limiting cannot control computations on their hardware.

If a database stores plaintext passwords, no guessing is needed. If it stores only a fast hash like `SHA-256(password)`, each attempt can be cheap, especially without salt. With dedicated password hashing such as **Argon2id, bcrypt, scrypt, or PBKDF2** at appropriate parameters, checking each candidate consumes additional resources.

This is a **two-factor independent yet complementary** relationship:

1. **Password entropy** determines how hard the secret is to predict due to how it was chosen.
2. **Verification cost per candidate** determines the resources an attacker must spend once they obtain the verifier.

A predictable password can still be found within the first few candidates even if the hashing algorithm is slow. Conversely, a random password with a huge search space still needs proper password hashing because you cannot assume stored data will never be copied.

## 6. Do Salt, Pepper, and Work Factor Increase Entropy?

These three concepts are frequently conflated with password strength:

| Mechanism | What Does It Change? | Does It Make the User's Password More Random? |
| --- | --- | --- |
| **Unique, random salt** per hash | Prevents accounts from sharing precomputed/guessed results; normally stored openly with the verifier | **No** |
| **Work factor** or memory/time parameters | Increases resources required to compute and verify each candidate | **No** |
| **Secret pepper** stored separately (optional) | Adds a barrier if only the DB leaks without server-side secrets; requires proper key management | **No** increase to the original password's entropy |
| **Cryptographic random password generator** | Selects passwords from a known distribution, allowing control over theoretical entropy | **Can create an unpredictable secret source**, if chosen uniformly and independently |

For instance, two accounts both choose `123456`. With two different random salts, the hash records ordinarily differ; this reduces the effectiveness of shared lookup tables. However, `123456` remains one of the candidates an attacker can test early. **Never add salt bits to the entropy of a user-chosen password.**

Regarding password hashing choices:

- **Argon2id** allows tuning time, memory, and parallelism costs; generally the preferred choice for new systems when infrastructure supports it.
- **scrypt** also uses memory and compute parameters to raise guessing cost.
- **bcrypt** provides a cost factor, though one must mind the typical **72-byte** input limit and how libraries handle long passwords.
- **PBKDF2** uses multiple iterations and can be chosen when specific compatibility or compliance requirements apply.

You cannot compare strictly by algorithm name or a fixed "attempts per second" number. Benchmarks must tie to **parameters**, **hardware**, **library version**, **legitimate traffic**, and the application's resource budget. Choosing too high a work factor can also exhaust the login service's CPU or memory when many requests arrive concurrently.

## 7. Random Passphrases: Calculating Entropy by Word Count

A search space does not have to be built from individual characters. If you use a list of `W` **distinct** words and draw `k` words independently at random (allowing repetition), you have:

```text
N = W^k
H = k × log2(W) bits
```

For example, when a list contains exactly **7,776 words** and each selection is performed uniformly using a cryptographic random source:

| Randomly Drawn Words | Search Space | Entropy |
| ---: | ---: | ---: |
| 4 words | `7,776^4` | ≈ **51.7 bits** |
| 5 words | `7,776^5` | ≈ **64.6 bits** |
| 6 words | `7,776^6` | ≈ **77.5 bits** |

A passphrase can be easier to remember and type than a random character string of similar visible length, yet the bit calculation above **holds only when words are genuinely drawn at random**. If a user writes a meaningful sentence or uses song lyrics, quotes, or a sequence of relatives' names, the words are neither independent nor uniformly distributed.

When implementing, define how phrases and separators are represented so validators handle them consistently. Allow long passwords, support pasting from password managers, and check the **UTF-8 encoded byte** limit of the library in use. Never silently truncate long passwords without user awareness; with bcrypt, input byte limits must be handled explicitly.

## 8. Hands-On Password Generation and Entropy Calculation

The following Python example is for **illustrating random selection**, not a server-side password storage or verification function. The standard `secrets` library uses a random source suitable for secrets:

```python
import math
import secrets

# 26 lowercase + 26 uppercase + 10 digits + 2 symbols = 64 distinct symbols.
alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
length = 20

assert len(alphabet) == len(set(alphabet)) == 64

password = "".join(secrets.choice(alphabet) for _ in range(length))
search_space = len(alphabet) ** length
entropy_bits = length * math.log2(len(alphabet))

print("Possibilities:", search_space)
print("Model entropy:", entropy_bits, "bits")
# In real apps, display the password only over a secure channel when needed.
# Never write passwords to logs or analytics systems.
```

Here **20 characters × 6 bits/character = 120 bits**, because the set has `64 = 2^6` symbols and each position is drawn randomly and independently. That does not mean any 20-character string looking like the output above has 120 bits of entropy: the conclusion relies on **how the program generated the string**, not merely its appearance.

In real products, prioritize generating and storing passwords with a reputable **password manager**. The example above lacks lifecycle management, autofill, storage, sync, or breach monitoring; do not turn this snippet directly into a password management service without evaluating those requirements.

### Comparison Problem: 12-Character Password vs. 5-Word Phrase

A password generator offers two options:

- **Option A:** 12 characters chosen uniformly at random from 62 symbols. `H = 12 × log2(62) ≈ 71.5 bits`.
- **Option B:** 5 words drawn uniformly at random from a 7,776-word list. `H = 5 × log2(7,776) ≈ 64.6 bits`.

If the random generation assumptions truly hold, A has a search space about `62^12 / 7,776^5`, or **113 times** larger than B. Still, how users type, remember, use password managers, and application constraints affect the practical choice. A **self-invented** 12-character string cannot claim 71.5 bits, and a **self-chosen** 5-word sentence cannot claim 64.6 bits.

## 9. Applying This to Registration and Login Design

A good password policy must address both guessability and secure storage simultaneously:

1. **Prioritize length and usability.** Allow sufficiently long passphrases, handle Unicode consistently if supported, allow pasting, and support password managers. Avoid overly short maximum lengths or silent truncation.
2. **Block easily guessable passwords.** Check against common passwords, previously breached passwords, and values too similar to account identifiers where appropriate; do not merely require uppercase letters, digits, and symbols if doing so drives predictable patterns.
3. **Do not force periodic password rotation without a security reason.** Mechanical rotation encourages appending numbers or years; prefer changing passwords when there is evidence of compromise or specific authentication risk.
4. **Store password verifiers with a dedicated algorithm.** Use Argon2id, scrypt, bcrypt, or PBKDF2 with a unique random salt and a cost configuration benchmarked on real infrastructure; store metadata to verify and upgrade hashes.
5. **Protect the login path.** Use TLS, limit online attempts, detect anomalies, support MFA, and provide secure password reset flows. Never store plaintext passwords in logs, backups, or support tools.
6. **Prepare for upgrades.** When hardware or algorithm recommendations change, verify the password against the old hash and rehash under the new configuration when appropriate; handle long-dormant accounts with a designed reset workflow.

```mermaid
flowchart LR
    A[Password generation process] --> B[Probability distribution]
    B --> C[Guessability / guess budget]
    D[Hash algorithm + salt + cost] --> E[Cost per offline guess]
    C --> F[Risk of finding the password]
    E --> F
    G[Rate limiting and MFA] --> H[Reduce online guessing and login abuse]
```

Note: if a password is reused and leaked on another system, an attacker may **already know the password** without exploiting entropy or cracking hashes on the current system. Unique passwords per service and MFA are crucial layers alongside randomness and password hashing.

## 10. Common Mistakes When Interpreting Entropy

**"Adding four characters always increases unpredictability by millions of times."** True only when those four extra characters are chosen independently and uniformly from a known alphabet. Four characters appended in a familiar pattern may add very little surprise.

**"It has uppercase, lowercase, digits, and symbols, so entropy must be very high."** Character classes only help define the possible space in a specific generation model. Human-invented passwords typically have skewed distributions and predictable structure.

**"Argon2id hashing gives a six-digit PIN 128 bits of entropy."** Hashing produces a long output string, but it adds no randomness to the input. The PIN still has at most one million possibilities under uniform selection; Argon2id makes each guess cost more.

**"A 128-bit random salt adds 128 bits to the password."** Salt is per-record data stored with the verifier and is usually not secret. It impedes sharing guessing results, not making a user's PIN or password harder to predict.

**"Long passwords are always safer than short phrases."** You must examine how each option is generated. A long patterned string can be weaker than an independently random phrase; conversely, a familiar meaningful sentence can be weaker than a random character string.

**"A fixed guessing rate can calculate crack time for every system."** Speed depends on the algorithm, work factor, hardware, memory, and target count. Using a number without explicit assumptions can lead to wrong conclusions about risk.

## 11. Key Takeaways

- **Search space `N = A^L`** applies to fixed-length strings formed from `A` characters at each position. If selection is uniform and independent, **entropy `H = L × log2(A)` bits**.
- **Length greatly expands possibilities when randomness is present.** For human-chosen passwords, patterns, distributions, and prioritized guessing must be considered first.
- **Passphrases drawn randomly from a `W`-word list have `W^k` possibilities** if `k` words are drawn independently and uniformly; self-invented sentences have no such guarantee.
- **Entropy and hash cost address two different sides of offline attacks.** Salt, work factor, and pepper do not raise the entropy of the underlying password.
- **Secure design combines unpredictable passwords, proper password hashing, online throttling, MFA, credential data protection, and a hash upgrade mechanism.**

### References

- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): guidance on passwords, verifier protection, login attempt throttling, and credential lifecycle.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): password policies, weak-password checking, login flow protection, and MFA.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): role of salt, algorithm selection, work factors, and upgrading password hashes.
