# Why User Passwords Are Often Weak: Entropy and Guessability

A password is a secret that users must remember or store. In practice, many people choose passwords following memorable rules: familiar words, proper names, birth dates, sequential digits, service names, or a pattern with added uppercase letters and special characters. These patterns also tend to appear near the top of an attacker's guess list. Therefore, **a password that is long or looks complex is not necessarily hard to guess**.

For a system storing and verifying passwords, password weakness becomes especially dangerous when the database or a backup containing password hashes is stolen. Attackers can guess **offline** on their own hardware. A password hashing algorithm like Argon2id slows down each attempt, but cannot turn an easily guessable secret into a strong one. Understanding **entropy** helps designers separate what belongs to password selection from what belongs to storage and verification.

## 1. What Is Entropy in the Password Problem?

In information theory, entropy describes the uncertainty of a random variable. When stating "how many bits of entropy" a password has, we must know **the password generation process and outcome probabilities**, rather than merely looking at the final character string.

### Uniform Random Generation Case

If a generator chooses a value independently and uniformly from **N** possibilities, the entropy is:

\[
H = \log_2(N)\text{ bits}
\]

If each position is chosen independently and uniformly from an alphabet of **A** characters, with fixed length **L**:

\[
N=A^L,\qquad H=L\log_2(A)
\]

For example, an 8-digit code generated uniformly at random has \(10^8\) possibilities, corresponding to about **26.6 bits**. A 16-character string generated independently from 62 characters consisting of uppercase, lowercase, and digits has about **95.3 bits**.

This is the formula for a **uniform random generation process**. Never apply this formula mechanically to human-chosen passwords. Someone who always follows the pattern `ProperName+Year+!` does not generate all strings with equal probability like a secure random generator.

| Secret Generation Process | Possibilities if Uniformly Chosen | Approximate Theoretical Entropy |
| --- | ---: | ---: |
| 4-digit PIN, random | \(10^4\) | 13.3 bits |
| 6-digit PIN, random | \(10^6\) | 19.9 bits |
| 8-digit PIN, random | \(10^8\) | 26.6 bits |
| 12 lowercase letters, random from 26 letters | \(26^{12}\) | 56.4 bits |
| 16 uppercase/lowercase/digit chars, random from 62 chars | \(62^{16}\) | 95.3 bits |
| 4 words chosen randomly & independently from 7,776-word list | \(7776^4\) | 51.7 bits |
| 5 words chosen randomly & independently from 7,776-word list | \(7776^5\) | 64.6 bits |

The word examples hold only when the list has 7,776 distinct options and **each word is genuinely chosen randomly, independently, and with equal probability**. A famous quote or four self-associated words carry no equivalent guarantee.

### Entropy of a Real-World Distribution

Users do not pick all passwords with equal probability. Let \(p_i\) be the probability that a user selects the \(i\)-th password in the population under consideration; Shannon entropy is:

\[
H(X)=-\sum_i p_i\log_2(p_i)
\]

Another concept is **min-entropy**:

\[
H_\infty(X)=-\log_2\left(\max_i p_i\right)
\]

Min-entropy highlights the possibility of one outcome being chosen overly often. For example, in a hypothetical population, if **10%** of accounts use the same password, just **one guess** on that popular password hits 10% of accounts; the distribution's min-entropy does not exceed \(-\log_2(0.1)\approx3.32\) bits, even though the character set permits billions of strings.

Shannon entropy, min-entropy, and the number of guesses required are not the same quantity. For a specific attack, what matters is the **probability of guessing correctly after a number of attempts** when the adversary orders candidates from most likely to least likely. If \(p_1\ge p_2\ge\cdots\), the probability of hitting within the first \(q\) guesses is \(p_1+p_2+\cdots+p_q\). These distributions are hard to know precisely, so the number of "entropy bits" attributed to a human-chosen password can only be a **model-based estimate**, not a certain measurement from length and character set.

## 2. Why Are User-Chosen Passwords Often Easy to Guess?

### Passwords Cluster Around Common Patterns

When having to memorize, users favor familiarity and repetition. Many choices fall into these groups:

- Obvious key sequences or digits, such as `12345678` or `qwerty`.
- Common words, proper names, nicknames, place names, sports teams, or application names.
- Dates, current year, birth year, phone numbers, or details inferable from public profiles.
- Familiar character-substitution patterns like `a → @`, `o → 0`, followed by `!` at the end.
- An old password appended with incrementing numbers after each forced change.
- The same password used across multiple different services.

As an illustration, `Matkhau2026!` contains uppercase, lowercase, digits, and a special character. Yet it follows the template of familiar word + year + trailing symbol, the type of candidate a guessing program can prioritize. **Simply enforcing all four character groups does not create randomness**.

Reused passwords also alter the threat model: if the password leaked from service A, the adversary can test that exact value against an account on service B without needing to infer the new password's entropy. This is a major reason for each account to have a **unique password**.

### Personal Information Narrows the Search Space

In a targeted attack, an adversary may know names, birth years, nicknames, company names, projects, pet names, or frequently used patterns. They do not need to search all possible keyboard strings; they prioritize combinations with high probability for the targeted user or organization.

A password with many characters built from easily discoverable information can be less secure than a shorter string generated **truly randomly**. Length remains very useful, but must combine with **resistance to rule-based guessing**, not just nominal length.

### Users Frequently Misjudge Unpredictability

A human reading a string and finding it "messy" does not equate to entropy. Machines can automatically check common templates, letter-to-digit substitutions, and breached password collections. A password that looks unusual to its user may still sit very close to the top of an adversary's guess list.

## 3. How Are Weak Passwords Exploited?

Two contexts must be distinguished: **online login attempts** and **offline guessing from leaked hashes**.

| Characteristic | Online Password Attempts | Offline Guessing |
| --- | --- | --- |
| Where does the adversary test candidates? | Sends requests to the login server | Computes on hardware controlled by the adversary |
| Prerequisite | Access to the authentication interface | Hashes and related verification data from a leaked source |
| Rate limiting and account lockout | Can significantly impede attempts if properly designed | Does not directly affect offline hash computation |
| Factors raising cost per attempt | Rate limiting, authentication controls; server-side verification cost | KDF/password hashing, unique salt, cost parameters, adversary resources |
| Risk from password reuse | Trying logins using passwords leaked at other services | Guessed passwords can be tried against other services |
| Additional controls | MFA, anomaly detection, session management | Backup encryption, restricted data read access, separately kept pepper, MFA protecting subsequent login |

```mermaid
flowchart TD
    A[User creates an easily guessable password] --> B[Adversary builds a prioritized candidate list]
    B --> C{Obtained hashes?}
    C -->|No| D[Try against login API]
    D --> E[Rate limiting and online controls]
    C -->|Yes| F[Test candidates offline with hash and salt]
    F --> G[Cost per attempt depends on KDF and parameters]
    E --> H{Guessed correctly?}
    G --> H
    H -->|Yes| I[Risk of account takeover or password reuse]
    H -->|No| J[Adversary picks next candidate]
```

### Why Can a Good Hash Still Be Guessed?

If an attacker obtains the hash string stored in the database, they usually see the algorithm name, salt, and cost parameters. They can pick a candidate password, run the exact verification procedure, and compare. **Hashes have no decryption operation**; password recovery in this case is essentially **guessing until a match occurs**.

Slow password hashing makes every attempt more expensive, yet if the user chose one of the most popular passwords, the adversary may need very few attempts. This explains why a system must address **both password quality and hash storage**.

## 4. Quantitative Example: Possibility Count vs. Guessing Time

Suppose a secret is a **uniformly randomly generated 8-digit PIN**. It has \(10^8=100,000,000\) possibilities. If searching the entire space, the maximum attempts are 100 million; with no extra information and random ordering, the average attempts to hit are roughly half.

| Hypothetical Check Rate | Maximum Time for 100M Candidates | Approximate Average Time |
| --- | ---: | ---: |
| 100 candidates/second | 11.6 days | 5.8 days |
| 100,000 candidates/second | 16 minutes 40 seconds | 8 minutes 20 seconds |

**The rates above are purely mathematical assumptions for comparison**, not measurements for Argon2id, bcrypt, or specific hardware. Actual speed depends on the algorithm, parameters, memory size, device count, parallelism, and attack method. A PIN used in an environment with hardware-enforced or service-enforced retry limits has a different risk model from a PIN whose hash has leaked and can be tested offline.

Furthermore, if a user chooses `12345678`, an adversary can guess it right at the start; you cannot cite 100 million theoretical possibilities to prove that password has 26.6 bits of real entropy.

In another hypothetical example, **20%** of users in a system choose passwords from a list of 100 very common values. An adversary able to test just those 100 values per account has a chance of discovering the passwords for about 20% of accounts, regardless of how many characters the system syntactically accepts. The 20% figure merely illustrates the probability distribution mechanism, not a universal statistic.

## 5. How Do Salt and Password Hashing Help When Entropy Is Low?

Authentication systems should store **dedicated password hashes** rather than plaintext passwords, decryptable passwords, or direct outputs of fast hash functions like SHA-256. Appropriate defenses include:

1. **Unique random salt per record.** If two people use the same password, different salts yield different hashes. Salt prevents reusing precomputed result tables across multiple accounts, but **adds no entropy to the password the user chose**.
2. **Tuned-cost KDF / password hashing.** Argon2id, scrypt, bcrypt, or PBKDF2 are designed so each password check consumes far more resources than a simple SHA-256 operation.
3. **Configuration matched to real infrastructure.** Increasing cost parameters slows adversaries down while also increasing latency, CPU/RAM consumption, and resource exhaustion risk on login servers. Concurrent load must be measured.
4. **Store hash formats with algorithm, salt, and parameters.** When policy changes, the system can verify old hashes and generate new hashes after a successful login.
5. **Defense in depth.** Block overly common or known-compromised passwords; add MFA, login rate limiting, and protection for backups containing hashes.

### Quick Comparison of Options

| Algorithm | Cost Mechanism Related to Offline Attacks | Practical Notes |
| --- | --- | --- |
| **Argon2id** | Tunable time, memory, and parallelism | Usually preferred when ecosystem supports it; measure RAM and verification load |
| **scrypt** | Uses substantial memory alongside compute cost | Suitable alternative with calibrated parameters |
| **bcrypt** | Tunes processing rounds via `cost` | Common 72-byte input limit; understand library behavior for long passwords |
| **PBKDF2** | Repeats many HMAC operations per configured iterations | Broad compatibility; primarily increases computational cost |

**No algorithm can rescue an easily guessable password merely by changing the algorithm name.** A good Argon2id hash makes guessing expensive, yet can still be guessed if the right candidate lies among the first few tries. Conversely, a strong random password is no excuse for using an overly fast hash algorithm or omitting salt.

A pepper can add a layer of secrecy managed outside the database, but only helps if implemented and kept independent properly. A pepper does not fix users choosing common passwords or reusing passwords across services.

## 6. Creating Unpredictable Passwords in Practice

### Option A — Random Passwords via a Password Manager

A convenient approach for many accounts is using a trustworthy password manager to **generate a distinct password for each service**. For accounts where passwords do not need to be memorized mentally, a long string produced by a secure random number generator is clearly better than inventing letter-digit-symbol templates.

For example, generating **20 independent, uniform characters** from a 64-character alphabet gives theoretical entropy:

\[
20\log_2(64)=20\times6=120\text{ bits}
\]

This figure relies on the quality of the random generator and each character being chosen independently. If a user writes 20 characters following a familiar pattern, the calculation no longer applies.

### Option B — Passphrase Consisting of Randomly Chosen Words

When manual entry and easier memorability are needed, use a phrase of **multiple words chosen randomly and independently** from an appropriate list. For example, from a list of 7,776 distinct words, five randomly drawn words yield about 64.6 bits of theoretical entropy.

For the calculation to be meaningful, use a secure random source, know the exact list used, and avoid swapping words by theme, intentionally forming meaningful sentences, picking famous sayings, or re-rolling "hard to remember" results subjectively. Spaces or hyphens aid typing; they do not automatically add bits if the joining procedure is fixed.

### Approaches That Look Strong but Add Little Security

| Password Creation Approach | Why Caution Is Needed |
| --- | --- |
| Capitalize first letter, add year and `!` | Common transformation pattern, likely to appear in guess lists |
| Reverse a proper name or swap a letter for a digit | Inferable from personal info and familiar substitution rules |
| Combine self-chosen words for memorability | Words are not drawn randomly and independently; true entropy is hard to compute |
| Change one character per website | If the rule is guessed, passwords across websites become correlated |
| Reuse a randomly generated password across all accounts | One breach or phishing incident can affect multiple services |

## 7. Python Practice: Generating Random Passwords and Computing Theoretical Entropy

The snippet below uses Python's standard library. `secrets.choice` draws from a random source suitable for secrets, while `math.log2` calculates theoretical bits based on the **known generation process**.

```python
import math
import secrets
import string

# 52 letters + 10 digits + 2 chars -_ = 64 characters.
alphabet = string.ascii_letters + string.digits + "-_"
length = 20

# Each character is chosen independently from alphabet.
password = "".join(secrets.choice(alphabet) for _ in range(length))

theoretical_entropy_bits = length * math.log2(len(alphabet))
print(f"Length: {len(password)} characters")
print(f"Theoretical entropy: {theoretical_entropy_bits:.1f} bits")

# The 'password' variable holds the generated secret. In real integration,
# pass it directly to the password manager or intended destination.
# Never write passwords to logs, telemetry, or source code.
```

The entropy result for this configuration is `120.0 bits`, while the `password` value changes on each run. **Do not use the formula above as a "scorer" for user-typed passwords**: the formula is valid only when characters are guaranteed to be generated independently and uniformly.

Similarly, if using a word list, word drawing must be independent and uniform. A real-world program needs a word source appropriate for the language and must ensure the list has no duplicates or overly difficult-to-type entries.

## 8. Designing a Password Policy Without Backfiring

Systems must help users choose unpredictable secrets while remaining usable long term:

- **Accept long passwords and passphrases.** Length limits should be generous enough for generated passwords and passphrases; clearly define Unicode handling, input byte limits, and resource limits to avoid silent truncation.
- **Allow password pasting and password managers.** Do not block users from using tools that generate and store unique passwords per website.
- **Block common, compromised, or obviously account-related passwords.** Check according to policy and appropriate datasets; consider privacy when using breached-password lookup services.
- **Avoid enforcing formulaic composition templates.** Requiring uppercase, lowercase, digits, and symbols does not ensure entropy and often produces predictable patterns.
- **Do not arbitrarily force periodic password rotation without reason.** Constant forced changes encourage highly predictable variants. Require changes when there are signs or evidence of compromise, per applicable policy.
- **Support MFA, especially for high-risk accounts.** MFA reduces impact when a password is guessed or phished, though it does not replace strong passwords.
- **Throttle failed logins and monitor anomalies.** These address online attacks; backups and hash databases must still be protected against unauthorized access.

Password strength checkers should be treated as **advisory tools**. A checker based on patterns, breached password lists, and dictionaries generally reflects real guessability better than "must have all four character classes," yet cannot accurately measure the entropy of every individual password from a single string.

### When Upgrading Hashes for Existing Accounts

If a system migrates from a fast hash or overly low parameters to properly configured Argon2id, scrypt, bcrypt, or PBKDF2, old records can be **verified using the old format and then rehashed from the password the user just entered**. Rehash only after successful verification; update conditionally to avoid overwriting concurrent password changes.

Upgrading hashes slows down guessing on subsequently leaked records, **without increasing the entropy of the current password**. If a password is weak or known to be compromised, a flow requiring the user to choose a new password is needed. Old backups may still hold pre-upgrade hashes and thus require separate access controls, encryption, and retention policies.

## 9. Scenario Exercises

### Scenario 1 — Long but Patterned

A user sets the password `TenCongTy2026!`. It is long and has uppercase, lowercase, digits, and a symbol. **Can we claim it has high entropy by multiplying character count by \(\log_2(\text{alphabet})\)?**

**Answer:** No. That formula assumes every position is chosen randomly and independently. A company name, year, and patterned trailing symbol are details very likely to be prioritized in guesses. Use a unique password generated by a password manager or a randomly drawn passphrase.

### Scenario 2 — Is Having a Salt Enough?

A system stores `SHA256(salt || password)`, where salt is 16 random bytes unique per account. **If the DB leaks, can the system be considered well protected against offline guessing?**

**Answer:** No. Salt reduces computation reuse across records, but SHA-256 remains very fast. The system needs dedicated password hashing with appropriate cost, along with improved password policies and storage protection.

### Scenario 3 — Truly Random Passphrase

A program independently and uniformly picks **5 words** from a list of 7,776 distinct words. Another user invents a sentence of 5 familiar words. **Do both definitely have the same entropy?**

**Answer:** No. The random generation process has about 64.6 bits of theoretical entropy. A self-invented sentence has a distribution shaped by language, sayings, and habits; you cannot assign the same bit count simply because the word count matches.

### Scenario 4 — Strong Hash and Common Passwords

A backup contains Argon2id hashes with unique salts and well-tuned cost parameters, yet many accounts use common passwords. **Which defenses are working and which are missing?**

**Answer:** Argon2id and salts make each offline guess costly for the adversary and impede computation reuse across accounts. However, common passwords can still be hit in the first few tries; weak/compromised passwords must be blocked, alongside support for randomly generated passwords, MFA, and backup protection.

### Scenario 5 — Retry-Limited PIN

A device accepts only a 6-digit PIN, but enforces retry limits in protected hardware. **Can offline PIN-guessing results be used directly to predict bypassing the device lock?**

**Answer:** No. A uniformly generated 6-digit PIN space has about 19.9 bits, yet actual guessing time and feasibility also depend on how the device enforces limits, verifier extractability, and tamper resistance. You must model the context accurately: leaked hashes testable offline differ from a device permitting only a few entry attempts.

## 10. Connecting Entropy to Secure Login Design

When evaluating a password system, three sets of questions must be answered together. **How are passwords created?** Do users invent them out of habit, reuse them across services, or generate them independently and randomly? **How are hashes stored?** Is there a unique random salt, Argon2id or an appropriate algorithm with benchmarked cost parameters, and a hash upgrade process? **How are the authentication flow and data protected?** Are there online rate limits, MFA, secure session handling, encrypted backups, and hash read access controls?

Character count and character sets provide only **theoretical entropy bounds when the creation process is known**. For human-chosen passwords, familiar patterns and leaked data make practical guessability far removed from simple arithmetic. The sustainable defense is to **encourage unique, randomly generated passwords or truly random passphrases**, store them using dedicated password hashing with appropriate salts and costs, and protect the entire lifecycle path of authentication data.
