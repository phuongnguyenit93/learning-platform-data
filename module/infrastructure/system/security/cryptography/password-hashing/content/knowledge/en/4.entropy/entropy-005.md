# Entropy from a Generator

In password security, **entropy from a generator** describes how unpredictable a password is when we know the **process that generates it**. If a generator uses a secure random source and selects independently and uniformly from a known set of options, we can quantify the number of possibilities an attacker must consider. However, if the generator follows patterns, uses a weak random source, or transforms its output in predictable ways, the visible character count does not accurately reflect security.

This lesson belongs to the **Entropy** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The goal is to understand how to calculate the entropy of generator-created passwords, use a cryptographically secure pseudorandom number generator (*CSPRNG*), evaluate distribution bias, and connect entropy to the risk of **offline guessing** against password hashes. This forms part of the end-to-end process of storing and verifying passwords securely with salts, Argon2id, scrypt, bcrypt, or PBKDF2.

## 1. Entropy Must Be Tied to the Generation Method, Not Just the Output String

Consider two 20-character passwords:

- Password A is produced by a program picking 20 characters **independently and uniformly** from letters and digits via a CSPRNG.
- Password B is created by taking a familiar name, adding the current year, the `!` character, and repeating the pattern to reach 20 characters.

Both strings may look equally complex, yet A's generator has a huge output space; B follows a rule that lets an attacker prioritize pattern-like candidates. You cannot infer that two passwords have equal entropy from length or character-type count.

**Distinguishing three concepts:**

| Concept | Interpretation | Common Confusion |
| --- | --- | --- |
| **Output space** | The set of all strings the generation method *can* produce | A large set does not guarantee a uniform distribution |
| **Generator entropy** | Uncertainty in the *probability distribution* of outputs produced by the generator | Never just count characters while ignoring the random source and generation rules |
| **Real-world unpredictability** | Effort needed to find the password given the attacker's available information and trial strategy | Also depends on data leaks, random source, hash/KDF, and guessing capability |

A generation method may be sound under ideal conditions yet become weak if the seed secret leaks, the character set narrows, or the same generator state is reused.

## 2. Entropy Formula for a Uniform, Independent Generator

If each selection has exactly `N` equally likely options, and `L` selections are independent of one another, the number of creatable strings is:

\[
S = N^L
\]

Theoretical entropy of the output:

\[
H = \log_2(S) = L\log_2(N)\quad\text{bits}.
\]

**Conditions for direct application:** the option set has a defined size; each selection is uniformly distributed; selections are independent; and no rules or leaked data let an adversary infer extra details about the output. If these conditions fail, the formula can **overestimate** unpredictability.

### Quick Calculation Examples

| Hypothetical Generation Method | Choices per Step | Steps | Theoretical Entropy |
| --- | ---: | ---: | ---: |
| 6-digit code, uniform random choice | 10 | 6 | ≈ 19.9 bits |
| 8-digit code, uniform random choice | 10 | 8 | ≈ 26.6 bits |
| 16 random letters/digits, `a-z A-Z 0-9` set | 62 | 16 | ≈ 95.3 bits |
| 20 random letters/digits, same 62-char set | 62 | 20 | ≈ 119.1 bits |
| 5 random words, each from a 7,776-word list | 7,776 | 5 | ≈ 64.6 bits |
| 6 random words, same 7,776-word list | 7,776 | 6 | ≈ 77.5 bits |

For example, with a 20-character random alphanumeric password:

\[
H = 20\log_2(62)\approx 20\times 5.9542\approx 119.1\ \text{bits}.
\]

This only means that **if there genuinely are** 20 independent, uniform choices from 62 characters, the output set has size `62^20`. It does not mean every 20-character password has 119.1 bits. An alphanumeric string invented by a human is usually not drawn uniformly from the 62-character set.

**How to read bit counts:** adding 1 bit doubles the possibilities in a uniform model; adding about 10 bits multiplies possibilities by roughly `2^10 = 1024`. Bit counts measure the prediction space, **not directly the number of seconds needed to crack a password**.

## 3. When the Generator Is Non-Uniform: Shannon Entropy and Min-Entropy

Real-world generators may produce some outcomes more frequently than others. In that case, using only `log₂(number of possible strings)` is insufficient. For outputs `x` with probability `p(x)`:

\[
H_{\text{Shannon}} = -\sum_x p(x)\log_2 p(x).
\]

Shannon entropy reflects average uncertainty, useful for analyzing distributions. However, in password guessing attacks, an adversary usually **tests the highest-probability outcome first**. Hence, another useful metric is **min-entropy**:

\[
H_{\infty} = -\log_2\left(\max_x p(x)\right).
\]

If a generator emits one outcome with probability `1/4`, min-entropy is at most **2 bits**, even though its output set might contain millions of very rare strings. This is an important warning: a few "nicely random" strings do not compensate for a generator repeatedly emitting predictable passwords.

For a distribution that is **uniform over exactly `S` outcomes**, both Shannon entropy and min-entropy equal `log₂(S)`. For skewed distributions, the two values differ and you should not treat output digit/character counts as proof of entropy.

### Example with Same Space but Different Probabilities

Suppose a generator emits only one of four codes `A`, `B`, `C`, `D`:

- If probabilities are `1/4, 1/4, 1/4, 1/4`, min-entropy is `-\log₂(1/4) = 2` bits.
- If probabilities are `1/2, 1/4, 1/8, 1/8`, min-entropy is `-\log₂(1/2) = 1` bit, even though four outcomes still exist.

An attacker knowing the second distribution will try `A` first. For passwords produced by a generator whose behavior is public, the distribution and information leakage are what decide security—not whether the algorithm is kept secret.

## 4. CSPRNG: The Required Random Source for a Password Generator

A password generator should obtain randomness from a **CSPRNG**, usually via operating system APIs or vetted security libraries. A CSPRNG differs from general-purpose pseudorandom generators used in simulations in that it is designed to resist output prediction even when an attacker knows the algorithm and observes part of the output, within its security model.

**Avoid:**

- Using JavaScript's `Math.random()`, Python's `random`, or current timestamps as seeds to create security passwords.
- Writing custom "scrambling" algorithms using timestamps, user IDs, or hashes of public data and treating the result as cryptographically random.
- Reusing predictable generator states, weak seeds, fixed seeds, or provisioning the same seed to multiple devices without secure design.
- Writing seeds, newly generated passwords, or generator state to logs, URLs, telemetry, or source repositories.

A long, messy-looking output **does not compensate for a weak seed**. For instance, if a system randomly picks a seed from only `2^32` possibilities and deterministically generates a 40-character string from it, an attacker who knows the algorithm can search across **at most `2^32` seed values**. The password does not magically acquire the entropy of 40 independently drawn characters; uncertainty is bounded by the initial seed and whatever information the attacker already knows.

Developers do not need to manually manage OS random generator seeds for each password. On modern platforms, prefer built-in security APIs and keep libraries maintained.

## 5. From Random Bytes to Characters: Beware of Modulo Bias

Even when pulling bytes from a CSPRNG, the step of **mapping bytes to characters** can skew outcome probabilities.

For example, a 62-character set has indices `0..61`. If you take a uniformly random byte `0..255` and compute `byte % 62`, you get:

\[
256 = 4\times 62 + 8.
\]

This causes the first eight indices to have **5 byte values** mapping to them, while the remaining 54 indices have only **4 byte values** mapping to them. Certain characters thus appear about 25% more often than others. In this example the skew may look small over a long password, yet this technique **does not guarantee a uniform distribution** and can be much worse in other configurations.

A standard way to avoid modulo bias is **rejection sampling**: accept only bytes within a range whose size is divisible by the alphabet size; discard and redraw bytes outside that range. With 62 characters, keep only bytes from `0` to `247`, then apply `byte % 62`. Each character then maps to exactly four accepted byte values. Library functions like `secrets.choice()` or `secrets.randbelow()` in Python handle unbiased integer selection in a range; applications do not need to implement this mechanism themselves.

### Example: Generating Random Passwords in Python

```python
import secrets
import string

ALPHABET = string.ascii_letters + string.digits  # 62 characters

def generate_password(length: int = 20) -> str:
    if length < 1:
        raise ValueError("length must be positive")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

# Usage example: create a new string and save it in a password manager.
# Do not print real passwords, write them to logs, or send them to analytics.
```

Each call to `secrets.choice` selects uniformly from the alphabet using a secure random source. With 20 independent selections by default and no extra rules, the formula `20 × log₂(62)` applies to this method. If the target website requires a different character set, adjust **the choice set and generation policy** and recalculate entropy for the actual method.

### Example: Generating a Passphrase from a Word List

```python
import secrets

def generate_passphrase(words: list[str], count: int = 6) -> str:
    if count < 1:
        raise ValueError("count must be positive")
    if len(words) < 2 or len(set(words)) != len(words):
        raise ValueError("use a vetted list of distinct words")

    return "-".join(
        words[secrets.randbelow(len(words))]
        for _ in range(count)
    )

# Pass in a word list verified for provenance,
# count, uniqueness, and word separation when used.
```

If there are `W` distinct words and selections are independent and uniform, theoretical entropy is `count × log₂(W)`. For instance, a 7,776-word list with six selections yields about **77.5 bits**. Chosen words **do not need to be distinct**: drawing an already seen word again is a valid outcome of independent trials. If a rule forbids repeats or weights words differently, the output distribution must be re-analyzed instead of continuing to use the old formula.

This snippet illustrates the word-selection principle; for practical use, the list must be validated, contain no duplicates, have consistent encoding and presentation, and storing or memorizing the passphrase must not leak the secret. Adding a fixed hyphen `-` merely separates words and **does not add entropy by itself**.

## 6. Character Policies and Transformations Can Alter Entropy

In practice, generators often have options like "exclude ambiguous characters," "at least one digit," "one special character," "no two identical characters," or "allow only characters accepted by the target system." These options affect the **valid output set** and sometimes the **probability distribution**.

| Generator Rule | Impact to Analyze |
| --- | --- |
| Shrink alphabet from 62 to 58 characters | If still independent and uniform, entropy per character becomes `log₂(58)` instead of `log₂(62)` |
| Always place a digit at the end | The digit position is known in advance; there are no longer `L` independent draws from the same character set |
| Require at least one digit | The valid string set differs from all `62^L` strings; must compute the algorithm's true outcome count and probabilities |
| Generate password and reject strings failing requirements | If starting from a uniform distribution and checking a fixed condition, the distribution over the accepted set remains uniform; entropy is log₂ of the accepted set size |
| Take generator output and swap characters at fixed positions | Transformations may collapse multiple inputs to the same output and do not automatically increase uncertainty |
| Manually pick a "memorable pattern" after generation | Users can make outputs more predictable and alter the initial probability model |

A key principle is that **a deterministic transformation cannot create entropy out of thin air**. If a 20-character password is generated from a guessable seed and then uppercased, punctuated, or character-swapped using a public formula, an attacker can directly test seeds and reproduce every output.

Conversely, a generation method using genuine additional undisclosed randomness **can** add uncertainty; however, the specific generation method must be evaluated. Never infer bit counts just from the number of checkboxes in a generator UI.

### Why "Must Have All Four Character Classes" Is Not an Entropy Model

For example, a policy requiring "at least one uppercase letter, one lowercase letter, one digit, and one special character" is only an **acceptance condition**. If a generator places those four classes into four fixed positions and uses predictable characters for the rest, the distribution differs sharply from uniformly picking each character from the full alphabet. If a generator picks uniformly from all valid strings, you get a different distribution and can count that set. Both approaches satisfy the policy yet have different entropies.

For security and usability, generally support long passwords, manager-generated passwords, and passphrases. Do not rely solely on formatting rules to judge secret strength; you also need to exclude common or breached passwords and avoid password reuse.

## 7. How Does Generator Entropy Relate to Password Hashing?

When a user registers, the application must not store the original password. The system stores a **password hash with a unique salt and cost parameters** using an appropriate algorithm. These components protect the account together but solve **different** problems:

| Component | Role | What Not to Infer |
| --- | --- | --- |
| Entropy of generator-created password | Makes it hard for adversaries to predict the **correct password** | Does not protect against phishing or plaintext leaks via logs |
| Random salt, unique per record | Reduces efficacy of precomputed tables and computation reuse across accounts | Salt is stored openly; **never add** salt bits to password secret entropy |
| Argon2id/scrypt | Increases compute and memory cost when checking a candidate | Does not turn a weak password into a high-entropy password |
| bcrypt/PBKDF2 | Increases candidate verification cost per each algorithm's mechanism | Lacks the same parallel-guessing resistance of memory-hard KDFs; consider specific limits |
| Separately managed pepper (if present) | Can impede guessing from a raw database dump alone under suitable threat models | Does not replace salt/KDF; if pepper leaks, the benefit may be lost |
| MFA/passkey and login controls | Reduces some account takeover risks via online channels and phishing | Does not make offline testing of stolen hashes impossible |

### Offline Guessing and Cost per Candidate

Suppose a password hash leaks alongside its salt and parameters. An adversary can compute the KDF over candidate passwords and compare digests. For a uniform generator with `S` outcomes, if the adversary **knows nothing else about the output** and guesses without repeats, the average number of candidates to test is roughly:

\[
\mathbb{E}[G] = \frac{S+1}{2}.
\]

If the adversary can test `R` candidates per second in their environment, the ideal average time is approximately `(S+1)/(2R)` seconds. **Do not use this formula to promise real-world crack time**: human-created passwords are usually non-uniform, candidates are prioritized by probability, hardware can change, and attackers may know part of the password or generation source.

KDF cost and password entropy work complementarily:

- A sufficiently strong generator password forces an adversary to search a wide space.
- Argon2id or a properly configured password KDF makes each guess resource-intensive.
- Salt prevents records from sharing a single test computation as easily as unsalted hashes.
- Login rate limiting protects against **online guessing**, but does not block testing against a copy of hashes outside the system.

Therefore, choosing a secure generator and choosing a secure KDF are **two independent decisions that must work together**. Good practice also requires protecting the login flow, keeping passwords out of logs, supporting multi-factor authentication, and having a **hash upgrade** strategy when parameters become outdated.

## 8. Auditing a Generator Before Use

Before recommending a tool or deploying an internal password generator, review the following questions:

1. **What is the random source?** Does it use a platform-provided CSPRNG API, rather than `Math.random`, timestamps, fixed seeds, or homegrown algorithms?
2. **Does the seed have sufficient uncertainty?** Does the output depend on a PIN, small integer, predictable data, or reused secret?
3. **Is character mapping uniform?** Are options selected without bias like `secrets.choice`/`randbelow`, or does direct modulo introduce bias?
4. **Are draws independent?** Are there positional rules, forced templates, duplicate bans, or post-processing that invalidate `L log₂(N)`?
5. **Are outputs or generator state recorded?** Are passwords, seeds, previews, clipboards, logs, browser history, and monitoring systems handled safely?
6. **Does the output suit where it is used?** How does the target service handle length/character sets, Unicode, and whitespace? Are there library limits like **72 bytes in some bcrypt implementations** where silent truncation must be avoided?
7. **Do users store and use passwords safely?** Are password managers, per-account unique secrets, paste/autofill, and genuinely randomly chosen passphrases supported?

### Real-World Scenario: 24-Character Generator with Only a 32-Bit Seed

A development team builds a password generator for "24 characters, including uppercase, lowercase, digits, and special characters." They use a pseudorandom algorithm seeded with a 32-bit integer, then output 24 characters. The product team advertises passwords with "over 140 bits of entropy" by computing `24 × log₂(alphabet size)`.

**Analysis:** that calculation assumed 24 independent and uniform draws. In reality, once the seed is fixed, the entire string is generated **deterministically**; with at most `2^32` possible seeds, the number of distinct outputs cannot exceed `2^32`, so output entropy cannot exceed **32 bits**. If the seed is predictable by time, uncertainty for an adversary is even lower.

**Fix:** use the OS/trusted library CSPRNG to draw randomness for each selection step; remove custom seeding, use uniform mapping; verify formatting and lengths supported by target applications; evaluate entropy from the **actual method**. Even with a fixed generator, the backend still needs to store passwords using a KDF with unique salts and protect the login flow.

## 9. Self-Check Questions

1. Why do 20 random characters from 62 characters have about 119 bits of entropy, whereas a 20-character password invented by a user cannot automatically be credited with 119 bits?
2. A generator uniformly picks six words from a 7,776-word list; what is its theoretical entropy? What conditions would invalidate this result?
3. Two generators both produce 1,000 distinct strings; one generates uniformly, while the other emits one string 50% of the time. Why is output set size insufficient to compare unpredictability?
4. Why can taking `byte % 62` skew the distribution, and how does rejection sampling solve that problem?
5. If a generator has only a 32-bit seed yet creates very long strings, can password entropy exceed 32 bits merely from string length?
6. When a hash database is stolen, how do the roles of password entropy, salt, KDF cost, and login limits differ?

**Key takeaway:** high entropy of generator-created passwords is valid only when the generation model is explicitly established: **a secure random source, sufficient variety of choices, proper distribution, and no exposed rules or seeds**. The formula `L log₂(N)` is a consequence of those assumptions, not a strength measurement obtained by counting characters. In an authentication system, a good generator must pair with salted password hashing, suitable cost parameters, hash upgradability, and login flow protections.
