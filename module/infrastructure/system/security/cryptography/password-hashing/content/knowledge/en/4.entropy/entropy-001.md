# Password Entropy

## 1. Why Understanding Entropy Matters When Storing and Verifying Passwords

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, we learn how to store and verify passwords securely against **offline guessing**: distinguishing password hashing from general encryption, choosing among Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning computational cost, upgrading hashes, and protecting the login flow.

In that picture, **password entropy** answers a fundamental question: *without knowing the password, how uncertain is an attacker about how many possibilities they must try and which possibilities they should try first?* The answer depends on **how the password is generated or chosen**. A long string with many character types is not necessarily hard to guess if it follows a common pattern; a truly randomly generated string can have high unpredictability even if its structure looks simple.

Hashing and entropy complement each other but address two different aspects:

- **Entropy / unpredictability:** a property of the password selection process; determines the level of uncertainty an attacker must overcome.
- **Dedicated password hashing:** makes each password guess take time and/or memory, thereby increasing the cost when an attacker possesses the hash.

The goal of this lesson is to calculate theoretical entropy in scenarios with clear assumptions, recognize when that calculation **does not apply** to human-chosen passwords, and incorporate the results into password policy design as well as database breach risk assessment.

## 2. What Is Entropy? Three Concepts Not to Equate

### 2.1. Shannon Entropy: Average Uncertainty of a Source

Suppose a password generator can produce values `x` with probability `p(x)`. **Shannon entropy**, measured in **bits**, is:

```text
H(X) = - Σ p(x) × log2(p(x))
```

The sum is computed over values with positive probability. Shannon entropy describes the **average uncertainty of the password distribution**; it does not automatically tell you how many guesses are needed for a specific account's password.

If there are `N` possible passwords and each password is chosen **with equal probability (uniformly)**, we have:

```text
p(x) = 1/N
H(X) = log2(N) bits
```

Each additional bit doubles the number of possibilities in a uniform-probability model. For example, a set of 256 uniformly chosen possibilities has entropy `log2(256) = 8 bits`; a set of 65,536 possibilities has `16 bits`.

### 2.2. Min-Entropy: Likelihood of the Most Guessable Choice

In security analysis, it is sometimes necessary to look at **the highest-probability password**:

```text
H∞(X) = -log2(max p(x))
```

That is **min-entropy**, a conservative measure of uncertainty against the most likely choice. If half the users in a model choose the same password, then `max p(x) = 0.5` and the min-entropy of the source is only `1 bit`, even if there are many other rare passwords.

### 2.3. Guessability Within a Guess Budget

A strategic attacker will **try the most common candidates first**, rather than enumerating all strings in dictionary order. Let `p1 ≥ p2 ≥ ...` be the password probabilities, sorted from most likely to least likely. If an attacker gets to try `q` distinct candidates, the probability of success in this model is:

```text
P(guessing correctly within q attempts) = p1 + p2 + ... + pq
```

Only when the **distribution is uniform over N choices** does the expression simplify to:

```text
P(guessing correctly within q attempts) = min(q/N, 1)
```

This is why you cannot infer a reliable bit count simply by looking at a single password: you need to know or estimate the **password generation distribution**, how the attacker prioritizes candidates, and what data they already know.

### Example: Same Number of Candidates, Very Different Probabilities

| Hypothetical Password | Distribution A: Uniform Choice from 4 Values | Distribution B: Skewed Choice |
| --- | ---: | ---: |
| Password 1 | 25% | 50% |
| Password 2 | 25% | 25% |
| Password 3 | 25% | 15% |
| Password 4 | 25% | 10% |
| **Shannon entropy** | **2 bits** | **Approx. 1.74 bits** |
| **Min-entropy** | **2 bits** | **1 bit** |
| **Trying the best candidate once** | **25% success** | **50% success** |

Both sources have four possible values, but source B is easier to guess because probability is concentrated on a few choices. Simply counting "how many valid strings exist" is not enough to evaluate the strength of user-chosen passwords.

## 3. When Does the Formula `length × log2(alphabet size)` Apply?

Suppose a password consists of `L` characters, each chosen **independently** and **uniformly** from an alphabet of `A` characters. Then:

```text
N = A^L
H = log2(A^L) = L × log2(A) bits
```

This is a useful model for **passwords produced by a secure random generator**. It is **not** a formula for determining the actual entropy of an arbitrary password merely by counting uppercase letters, lowercase letters, digits, and special characters appearing in the string.

### 3.1. Illustrative Calculations

| Secret Generation Method | Uniform Choice Space | Theoretical Entropy |
| --- | --- | ---: |
| 6-digit PIN, each digit random `0–9` | `10^6` | **19.93 bits** |
| 8-digit PIN, each digit random `0–9` | `10^8` | **26.58 bits** |
| 10 random characters from 26 lowercase letters | `26^10` | **47.00 bits** |
| 12 random characters from 62 uppercase, lowercase, and digits | `62^12` | **71.45 bits** |
| 16 random characters from the same 62-character set | `62^16` | **95.27 bits** |
| 4 words chosen independently, uniformly from a 7,776-word list | `7776^4` | **51.70 bits** |
| 5 words chosen independently, uniformly from a 7,776-word list | `7776^5` | **64.62 bits** |
| 6 words chosen independently, uniformly from a 7,776-word list | `7776^6` | **77.55 bits** |

The numbers above only describe the **assumed generation process**. For instance, 12 characters chosen uniformly by a generator from 62 characters give about 71.45 bits; 12 characters invented by a user do not automatically achieve 71.45 bits, even if they appear to have uppercase letters, lowercase letters, and digits.

Similarly, a five-word phrase *composed by a user into a memorable sentence* has no reason to be assigned `5 × log2(7776)` bits. That figure is only appropriate if **each word is genuinely chosen randomly and independently** from a list of exactly 7,776 words, with equal probability for each entry.

### 3.2. Effect of Adding One Character or One Word

With the same random generator and alphabet, each new character adds `log2(A)` theoretical bits. With a 62-character alphabet, one random character adds nearly **5.95 bits**, i.e., expands the choice space by **62 times**. With a 7,776-word list drawn uniformly, each random word adds about **12.92 bits**, i.e., expands the space by **7,776 times**.

This multiplicative effect only exists when the new choices continue to be **unpredictable and independent**. Appending `123`, `!`, a birth year, or a service name may make the string longer, but attackers can often predict that rule.

## 4. Why Are Human-Chosen Passwords Hard to Evaluate Using Theoretical Entropy?

Humans tend to favor names, meaningful words, adjacent keyboard keys, dates, capitalization patterns, and memorable variations. Therefore, password probabilities are **non-uniform**. A small number of strings often appear very frequently in real-world data.

Consider three illustrative examples:

- `P@ssw0rd123!` has uppercase, lowercase, digits, and special characters, but is based on a very common word, substituting `@` for `a` and adding a predictable suffix.
- `TenCongTy2026!` may satisfy composition rules, but organization details and recent years can be included in an attacker's guess list.
- A 16-character string generated uniformly from 62 characters has a theoretical entropy of about **95.27 bits** because of how it was generated, **not because it looks visually messy**.

You should not assign a specific entropy number to the first two strings without a sufficiently reliable probability model. Password checkers based on patterns, dictionaries, and breach data can help **estimate guessability**, but the result remains an estimate dependent on the dataset and assumptions.

### 4.1. Typical Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Having all four character classes means high entropy." | Character composition does not prove the characters were chosen randomly. |
| "A 20-character password is always stronger than a 12-character password." | Length helps when it genuinely expands the search space; repeated parts or predictable patterns add little uncertainty. |
| "Changing `a` to `@` makes a password significantly harder to guess." | Attackers routinely test familiar substitutions. |
| "A long memorable sentence is equivalent to multiple randomly drawn words." | Human-invented sentences carry linguistic structure and associations; the words are not necessarily independent or uniform. |
| "The tool reports 80 bits so the account is definitely safe." | Estimated bits can be wrong if the generation source violates assumptions, or if the password is leaked or reused. |
| "Once a password is hashed, guessability no longer matters." | Attackers can test candidates against leaked hashes; common passwords are usually the first items tested. |

**Design principle:** Encourage users to use **long, unique** passwords generated by a password manager or passphrases created by **truly random** word selection. Check passwords against common/breached sets during registration or password change. Avoid forcing formulaic character substitutions just to meet "all character types."

## 5. How Does Entropy Relate to Guessing Time?

### 5.1. With a Uniform Space

If there are `N` equiprobable passwords and an attacker tests each candidate once, the average number of guesses to find the right password is:

```text
E[number of attempts] = (N + 1) / 2
```

If an attacker can test `r` candidates/second, the average time **in an idealized model** is:

```text
T_average ≈ (N + 1) / (2 × r) seconds
```

For example, with a uniformly chosen six-digit PIN, `N = 1,000,000`. If a system **hypothetically** allows an attacker to try exactly 1,000 distinct values, the chance of guessing correctly is at most `1000 / 1,000,000 = 0.1%` under the uniform distribution model. If PINs are user-chosen and many users pick common codes, the probability of success with the same 1,000 attempts can be much higher.

These formulas do **not** by themselves predict real-world attack speed. Speed varies with the hashing algorithm, KDF parameters, CPU/GPU hardware, number of hashes targeted, parallelism, memory cost, access limits, and what the attacker already knows.

### 5.2. Distinguishing Two Attack Paths

```mermaid
flowchart TD
    A["Attacker wants to guess a password"] --> B{"Has a copy of verification data?"}
    B -- "No" --> C["Online attack via API"]
    C --> D["Rate limiting, MFA, anomaly detection"]
    B -- "Yes" --> E["Offline attack against hashes"]
    E --> F["Sort candidates by probability"]
    F --> G["Test with stored algorithm + salt + cost"]
    G --> H["CPU/RAM cost per attempt and unpredictability determine risk"]
```

**Online attack:** Every guess must go through the authentication API. Rate limiting, per-account/per-source abuse blocking, MFA, and monitoring can cap guessing opportunities or block access even if the password is known. Hash complexity does not replace these controls.

**Offline attack:** The attacker has a copy of the hashes, generates massive candidate lists, and runs verification on their own hardware. Request limits on the login API do **not** prevent offline trial loops; here, password entropy, KDF algorithm, and cost parameters become especially critical.

If a password is exposed in **plaintext** via phishing, malware, logs, or another service where the user reused it, the attacker no longer needs to guess that value. No theoretical entropy calculation can compensate for an already disclosed secret.

### 5.3. How Attackers Narrow the Search Space

Instead of immediately brute-forcing all `62^12` possibilities, attackers typically try passwords from prior breaches, common words, names, familiar capitalization patterns, numeric suffixes, birth dates, or variants carrying target-specific information. When many people are likely to pick those same patterns, the number of candidates required to achieve a significant success rate is far smaller than the theoretical space.

For passwords generated randomly, independently, and without reuse, rules based on human habits offer no significant advantage over random guessing in the generation space. This explains why **random generation** matters more than a "score" based on string appearance.

## 6. Distinguishing Entropy from Salt, Pepper, and Password Hashing Cost

This is the direct connection to **Argon2id, bcrypt, scrypt, and PBKDF2** practice:

| Component | Primary Effect | Does It Increase the Entropy of the Password Itself? |
| --- | --- | --- |
| **Random, independent password generation** | Creates many unpredictable possibilities, reducing hit probability | **Potentially yes**, according to the actual generation distribution |
| **Unique random salt per hash** | Prevents identical hashes for the same password, limits precomputed tables, and forces per-salt computation | **No**; the salt is normally stored openly alongside the hash |
| **Secret pepper, stored separately from DB** | Can add a layer of defense when only the DB leaks and the pepper remains secret | **No** for the password generation source; changes the server-side secret model |
| **Argon2id/bcrypt/scrypt/PBKDF2 cost** | Increases the cost of each candidate an attacker tests | **No**; increases guessing cost, does not create more password choices |
| **Online rate limiting, MFA** | Restricts API attack opportunities or adds authentication requirements | **No**; reduces account takeover risk via a different layer |
| **Data encryption** | Protects data confidentiality with a decryption key | **No**; does not replace password hashing |

### 6.1. Why Salt Cannot Save an Overly Weak Password

Suppose two users both choose `123456`, and the system uses Argon2id with a **unique random salt** per account. The two stored hash values will differ, but if an attacker obtains a DB copy, they can still test the candidate `123456` against each hash. Salt forces computations to be performed per salt and prevents direct reuse of results across hashes; salt does **not** turn `123456` into an unpredictable password.

Do not add salt bits to password entropy bits to conclude that a user has a stronger password. The random bits of a salt serve a different defensive mechanism.

### 6.2. Why Increasing Cost Does Not Mean Increasing Entropy

For a password with `N` uniform possibilities, increasing cost does not make `N` larger. It makes each verification attempt consume more resources. You can visualize risk along two axes:

```text
Probability of being guessed within q attempts: depends on password distribution
Time/resources for q attempts: depends on KDF, cost, and hardware
```

For example, **Argon2id** is a popular choice for new systems because it has time, memory, and parallelism parameters. **scrypt** also targets *memory-hard* properties; **bcrypt** typically tunes CPU cost via its cost parameter; **PBKDF2** mainly increases HMAC iterations for compatibility policies. None of the four algorithms "generates entropy" for a password. They strive to raise the price of guessing when hashes leak, with different protection profiles and resource constraints.

In operations, choose parameters by **benchmarking on real infrastructure** and measuring latency, RAM, CPU, concurrent verification capacity, and denial-of-service abuse risk. Very high cost can slow down servers or exhaust resources; overly low cost makes password guessing cheaper for attackers.

### 6.3. Why Hashing Differs from Encryption

**Encryption** allows decryption with the corresponding key; **password hashing** is a transformation to verify a password without recovering the plaintext password. A login service stores hashes using a KDF and unique salt, rather than storing passwords encrypted with a shared decryption key. When hashes leak, attackers cannot directly decrypt them, yet they can **guess and verify** candidates; the entropy of the password generation source still governs their probability of prioritizing the right candidate.

## 7. Creating High-Entropy Passwords Using a Secure Random Source

### 7.1. Use a CSPRNG, Not Ordinary Random Selection

For the calculated bit count to reflect the actual generation source, you must use a **cryptographically secure pseudorandom number generator (CSPRNG)** that selects each element uniformly and does not leak generator state. Avoid using non-cryptographic pseudorandom generators (such as the default `random` module in many languages) to create passwords.

The following Python example uses the standard `secrets` library:

```python
import math
import secrets
import string

ALPHABET = string.ascii_letters + string.digits  # 62 characters


def generate_password(length: int = 16) -> str:
    if length < 1:
        raise ValueError("length must be positive")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def theoretical_entropy_bits(length: int) -> float:
    if length < 1:
        raise ValueError("length must be positive")
    return length * math.log2(len(ALPHABET))


# Model: independent, uniform choice from 62 characters via CSPRNG.
# theoretical_entropy_bits(16) ~ 95.27 bits.
# Do not write generated password values to logs or analytics.
```

The `secrets.choice` function selects each character using a random source suitable for security purposes. If `secrets.choice` is replaced by "manually picking a random-looking string," the `length × log2(62)` conclusion is no longer guaranteed.

Real-world applications should generate and store a **unique password per service** in a password manager. Never display passwords in logs, telemetry, or use documentation example passwords as real passwords.

### 7.2. Passphrases from a Fixed Word List

Another approach is to draw **multiple words via uniform and independent selection** from a sufficiently large, stably managed word list with no duplicate entries. For example, with a 7,776-word list:

```text
1 word  : log2(7776) ≈ 12.92 bits
4 words : 4 × log2(7776) ≈ 51.70 bits
5 words : 5 × log2(7776) ≈ 64.62 bits
6 words : 6 × log2(7776) ≈ 77.55 bits
```

The calculation holds when every word is genuinely chosen at random; making up a memorable sentence, putting a relative's name in the middle, or appending a year at the end cannot be treated as random word draws. Spaces used to join words are a public convention and do not add entropy if the joining format is always the same.

If a system limits password length, evaluate and raise the limit appropriately so users can choose long passphrases instead of forcing them to truncate words or transform strings into predictable patterns. For passwords passed to **bcrypt**, be sure to check the 72-**byte** input limit in many implementations; silent truncation can leave the trailing portion unverified. Libraries, APIs, and input policies must handle this explicitly.

### 7.3. High Entropy Still Requires Proper Secret Management

Even securely generated passwords can be compromised via phishing, malware, shared devices, or reuse across services. Therefore, combine **unique passwords**, password managers, MFA/passkeys where appropriate, and secure account recovery mechanisms. Unpredictability is only one component of authentication security.

## 8. Applying Entropy in System Design and Operations

### 8.1. When Users Create or Change Passwords

Design flows to **encourage length, uniqueness, and unpredictability**. Support password managers and password pasting, check against common or breached passwords, keep passwords out of logs/URLs, avoid formulaic character-substitution rules, and never silently `trim()` or alter passwords.

If the UI has a strength meter, frame it as a **guessability estimate**. Do not claim "this password has exactly X bits of entropy" if you do not control how the user created the password. Provide actionable guidance like "use a long, unique password" or "use a password manager" rather than merely displaying a score.

### 8.2. When Designing the Password Storage Table

Store only the hash string in a standard library format, which may include the algorithm, version, salt, parameters, and hash digest. Hash passwords using a dedicated KDF like Argon2id; support verifying legacy hashes when migrating from bcrypt, scrypt, or PBKDF2. Never store plaintext passwords, and never use raw SHA-256 directly or decryptable encryption as a password verification mechanism.

Salts must be **randomly generated per hash**; pepper, if used, must be managed separately from the database. Algorithm and cost choices should include an upgrade plan, resource measurement, and concurrency limits on hash/verify operations.

### 8.3. When Assessing a Hash Breach

You cannot conclude "we are safe because hashes cannot be decrypted." Risk depends on the **guessability of actual passwords**, salt quality, algorithm, cost, attackers' ability to leverage other sources, and the time they can devote to guessing.

An assessment workflow can examine:

1. Which data types were accessed: plaintext passwords, hashes, salts, configuration, or also pepper.
2. Stored algorithms and parameters, along with the proportion of legacy or weak-cost hashes.
3. Prevalence of weak passwords under existing policy and whether breached-password checks were used.
4. Affected user scope, privileged accounts, and indicators of reuse or account takeover.
5. Appropriate response: abuse mitigation, session invalidation, forced password resets where necessary, notification, and storage upgrades.

For accounts with legacy hashes, only **rehash** to the new configuration when the user submits a valid password during login or after a secure password reset flow. You cannot convert an old hash into a new hash of the **original password** via a transformation without knowing that password.

## 9. Worked Exercises

### Exercise 1 — Comparing Two Random Generators

**Problem:** Generator A produces 12 independent characters from 62 characters. Generator B picks 5 independent words from a 7,776-word list. Compute the theoretical entropy and determine which option has the larger space.

**Solution:**

```text
H(A) = 12 × log2(62)      ≈ 71.45 bits
H(B) =  5 × log2(7776)    ≈ 64.62 bits
ΔH   = H(A) - H(B)        ≈  6.83 bits
N(A) / N(B)               ≈ 2^6.83 ≈ 113 times
```

Under the stated uniform and independent model, A has a choice space about **113 times** larger. This result does **not** mean every human-chosen 12-character password is stronger than every human-invented 5-word passphrase.

### Exercise 2 — Look at the Distribution, Not Just the Count

**Problem:** A hypothetical generator has four passwords with probabilities `1/2`, `1/4`, `1/8`, `1/8`. If an attacker guesses from most common first, what is the probability of success after two guesses? What is the Shannon entropy?

**Solution:**

```text
P(success after 2 guesses) = 1/2 + 1/4 = 75%
H = -(1/2×log2(1/2) + 1/4×log2(1/4)
      + 1/8×log2(1/8) + 1/8×log2(1/8))
  = 1.75 bits
```

The source's min-entropy is `-log2(1/2) = 1 bit`. With the same four candidates, if chosen uniformly, Shannon entropy would be `2 bits`, and two guesses would have a `50%` success probability instead of `75%`.

### Exercise 3 — Does Salt Increase Password Entropy?

**Problem:** A user picks a six-digit PIN uniformly. The system adds a 128-bit random salt and stores it with Argon2id. Can we claim the password reaches `19.93 + 128 = 147.93 bits` of entropy?

**Solution:** **No.** The PIN's entropy remains about **19.93 bits** per the PIN generation distribution. The 128-bit random salt is public data needed to prevent identical hashes for the same password and to reduce the effectiveness of precomputation/shared work across salts. An attacker can read the salt from the stored hash and test every PIN candidate; salt **does not turn into 128 bits of extra PIN secrecy**.

### Exercise 4 — Does Increasing Hashing Cost Fix Weak Passwords?

**Problem:** An organization stores hashes with a low-cost configuration. They increase Argon2id parameters after benchmarking. What changes?

**Solution:** The time/memory cost of **each guess** increases, making offline guessing more expensive and potentially increasing system load during verification. **The distribution of user-chosen passwords does not change**, so you cannot say "entropy increased by X bits" just by raising cost. The organization still needs to block common passwords, support strong passwords, tune online login limits, and monitor load.

### Exercise 5 — Distinguishing Two Risk Scenarios

**Problem:** One account has a long randomly generated password, but that password leaks via phishing. Another account uses a common password that has not been directly leaked; the service's hash database is stolen. Which scenario requires which measures?

**Solution:** For the plaintext-leaked password, revoke/change the secret, protect sessions, and enforce MFA/passkeys where appropriate; prior random strength does not stop use of an already known secret. For the leaked hashes, evaluate guessability, KDF, salt, cost, and offline guessing feasibility; prioritize addressing weak hashes, common passwords, resets, and upgrades as needed. Never replace threat-model assessment with a single entropy score.

## 10. Self-Check and Completion Criteria

Before moving to another topic, answer the following questions for yourself:

1. How do Shannon entropy, min-entropy, and the probability of guessing correctly within `q` attempts differ?
2. Why does `H = L × log2(A)` hold only under specific assumptions about the generator?
3. Why should a human-chosen password containing all four character classes not be automatically assigned a bit count based on alphabet size?
4. If the same password is hashed with two different salts, what changes and what stays the same?
5. Why does increasing Argon2id cost not increase the password's entropy?
6. Why does rate limiting help against online guessing but fail to protect directly once an attacker has a copy of the hashes?
7. How can you create passwords using a CSPRNG or multiple random words while preserving the uniform, independent assumptions?
8. When assessing a hash leak, besides password length, what facts must be checked?

**Completion criteria:** You can (a) accurately compute theoretical entropy for a generator with a known distribution, (b) explain the limits of entropy estimates for user-chosen passwords, (c) analyze **guessability** separately from **cost per attempt**, and (d) translate that analysis into decisions regarding password managers, salts, Argon2id/bcrypt/scrypt/PBKDF2, login policies, and hash upgrade plans.

### Further Reading

- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): guidance on password selection and handling, blocking common/compromised passwords, authentication mechanisms, and throttling guesses.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): practices for controlling login flows and preventing online password guessing.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): selecting KDFs, salts, peppers, cost factors, and upgrading hashes.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 parameters and mechanisms, foundational when analyzing offline password guessing cost.
