# Dictionary-Based Guessing: Why Complex-Looking Passwords Are Still Easy to Guess

## 1. Framing the Problem Within Entropy

When evaluating password strength, the most useful question is not only **"How many characters long is the password?"** but also **"How early can an attacker prioritize trying that exact password?"** This is the core of **dictionary-based password guessing**.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the objective is storing and verifying passwords securely against offline guessing risks, distinguishing **password hashing** from ordinary encryption, and understanding how **Argon2id, bcrypt, scrypt, PBKDF2, salts, computational cost, and hash upgrade workflows** alter attack resistance. Analyzing dictionary guessing helps explain why all of these defenses still need to be paired with choosing sufficiently unpredictable passwords.

**Learning outcomes:**

- Identify password dictionaries, patterned variants, and how attackers prioritize candidates.
- Distinguish dictionary guessing from brute-forcing all character strings, password spraying, and credential stuffing.
- Understand how **probability distribution**, **entropy**, **guess rank**, and **attempt budget** relate to one another.
- Explain the impact of salts, slow KDFs, memory-hard KDFs, and login flow controls.
- Propose ways to check weak passwords and generate random passphrases without imposing counterproductive complexity rules.

## 2. What Is Dictionary Guessing?

**Dictionary guessing** is prioritizing a set of **high-probability passwords or password components**, rather than trying every character combination in arbitrary order. "Dictionary" in this context does not necessarily mean only a natural-language dictionary. It can contain common previously leaked passwords, frequently encountered words/contexts, and patterns humans tend to create.

For example, someone sets `TenNguoiDung2026!` to satisfy "uppercase, lowercase, digits, and special characters." Visually, the string has multiple character types; however, if the name and year are predictable from public information, an attacker can spend very few guesses checking this structure. Adding `!`, substituting `@` for `a`, capitalizing the first letter, or appending a year does not automatically provide randomness like independent, equiprobable character selection.

Because users tend to choose passwords out of habit, the probability distribution is **non-uniform**: a small set of candidates can account for a significant share of chosen passwords. Dictionary attacks exploit precisely that non-uniformity.

### Comparing Common Attack Forms

| Form | Attacker's Input | Key Difference |
|---|---|---|
| **Dictionary guessing** | Words, common passwords, patterned templates | Tests candidates **by likelihood of selection**, typically prioritizing common candidates first |
| **Full-space brute force** | Character set and expected length | Exhausts every combination in a range, including strings almost nobody picks |
| **Password spraying** | Many accounts and a few common passwords | **Online attempt-distribution** strategy across many accounts; may use a very small dictionary |
| **Credential stuffing** | Identifier–password pairs **leaked elsewhere** | Re-tests already known passwords on the target service; no guessing from scratch needed |
| **Offline hash cracking** | Hashes, salts, and parameters taken from a compromised system | Guess-testing environment **bypassing the login API**; dictionary guessing is one of the usable strategies |

An incident can span multiple sequential stages: weak hash data from service A is stolen, passwords are recovered via common guesses, and the resulting credential pairs are tested at service B. Though connected, each stage demands different defenses.

## 3. Why Are Dictionary Lists Often Effective?

There are several reasons human-chosen passwords carry predictable structure:

1. **Familiar words and proper names:** first names, nicknames, place names, hobbies, product names, or workplace terminology.
2. **Common concatenation patterns:** word + year, name + number, word + punctuation, title-casing, partial string repetition.
3. **Rule-based character substitutions:** `o` to `0`, `a` to `@`, `s` to `$`; familiar substitutions do not create independent randomness as users assume.
4. **Reuse habits:** an old password modified slightly for a new service or after a forced change.
5. **Policy-driven constraints:** forcing overly frequent password changes or enforcing a template like "at least one digit and one special character" pushes everyone toward predictable suffixes.
6. **Inferable context:** the application, organization, or account name sometimes appears in the user's own password.

Probabilistically, candidates formed from the habits above are **not uniformly randomly distributed**. A strategy prioritizing high-frequency candidates can cover a substantial fraction of weak passwords before touching most of the theoretical space.

**Note:** the patterns in tables and explanations are solely for recognizing risk. You do not need to download or run password cracking tools to learn this model; never test against accounts, hashes, or services outside authorized scope.

## 4. Threat Model: Offline vs. Online

### 4.1. When a Hash Store Leaks

Suppose a credential store has a record of the form:

```text
algorithm = Argon2id
parameters = {memory_cost, time_cost, parallelism}
salt = <random-per-record-salt>
digest = <stored-result>
```

The salt and parameters can be stored beside the digest; they **do not need to be secret**. If an attacker has a copy of this record, they can test a guessed password using the exact parameters and record salt, then compare outputs. **An accurate hash library will still confirm a correct guess**; the difficulty lies in the cost of finding the matching candidate.

```mermaid
flowchart TD
    A["Leaked copy of hash store and salts"]
    B["Candidate set ordered by password selection probability"]
    C["Compute KDF using each record's salt and parameters"]
    D{"Digest matches?"}
    E["Candidate does not match"]
    F["Password recovered; account at risk"]
    G["KDF cost limits feasible attempts"]

    A --> C
    B --> C
    C --> D
    D -- "No" --> E
    D -- "Yes" --> F
    G -. "Each attempt consumes resources" .-> C
```

**Protection boundary:** WAFs, login rate limiting, and CAPTCHAs do not restrict attempts already running on an attacker's machine. Sufficiently strong password hashing and unpredictable user-chosen passwords are required to reduce risk.

### 4.2. When Only the Login Interface Is Available

In **online password guessing**, every attempt must pass through the application's authentication API. The system can set limits per account, per source, and across total traffic; monitor anomalous behavior; require MFA/passkeys; and cap concurrent hash verifications.

If a user picks a password near the top of a dictionary, that password can still be guessed in a few attempts, especially if the system lacks controls. Therefore, **strong hashing and rate limiting** must complement each other; neither control solves the entire risk alone.

### 4.3. Which Assets Are Being Protected?

| Asset | Impact if Password Is Guessed | Related Defenses |
|---|---|---|
| Individual account password | Attacker learns the secret used for authentication | Random passwords, no reuse, breached-password detection |
| Hashes in DB and backups | Can be used to test guesses offline | KDF with unique salt, appropriate cost, access control, secure backups |
| Post-login sessions/tokens | Unauthorized access even if hashes did not leak | MFA/passkeys, session management, and risk verification |
| Authentication API availability | CPU/RAM-heavy hashing can be abused to cause overload | Concurrency caps, anti-abuse prechecks, resource protection |
| Sensitive data and accounts on other services | Reused passwords spread incidents | Password managers, unique passwords, breach response |

## 5. What Does Entropy Say About Guessability?

### 5.1. Entropy of the **Selection Process**, Not Simply Length

If a password generator picks **uniformly** at random from `N` distinct outcomes, theoretical entropy is:

```text
H = log2(N) bits
```

If each character is chosen **independently and equiprobably** from a set of `A` characters, with fixed length `L`:

```text
N = A^L
H = L × log2(A) bits
```

For example, 12 characters genuinely chosen randomly and independently from 62 characters (uppercase, lowercase, digits) have entropy of roughly `12 × log2(62) ≈ 71.5 bits`.

**Do not assign this formula directly to a human-invented 12-character password.** User-chosen passwords are not guaranteed uniform and independent; many long strings appear early in dictionaries.

The "71.5 bits" figure describes the **string generation process** in the example; it does not prove that any complex-looking 12-character password offers 71.5 bits of protection.

### 5.2. Probability Distribution Determines Priority Order

Suppose there is a set of possible passwords `w1, w2, ...`, with user selection probabilities `p(wi)`. A rational priority strategy for an attacker is testing high-probability values first.

For the first `K` candidates sorted in decreasing probability, the probability of hitting within `K` attempts is:

```text
P_success(K) = p(w1) + p(w2) + ... + p(wK)
```

If the distribution is uniform over `N` passwords, the result is `K / N` for `K ≤ N`. With human-created passwords, distributions can be concentrated: a small group of candidates accounts for a far larger fraction than `K/N`.

**Purely hypothetical simulation example** (not empirical survey figures):

| Prioritized Candidates | Hypothetical Share of User Base | Meaning |
|---:|---:|---|
| 10 | 3% | A tiny set already has notable hit probability |
| 100 | 8% | Adding patterned candidates increases success rate |
| 10,000 | 20% | Risk depends on both password distribution and attempt budget |
| Remainder | 80% | Individual password difficulty cannot be inferred from length alone |

These numbers illustrate **the relationship**, and cannot be used to estimate weak account ratios in a real system. Proper evaluation data and security compliance are required when measuring.

### 5.3. Shannon Entropy, Min-Entropy, and Guessability

Several distinct quantities are often loosely called "entropy":

- **Shannon entropy:** `H(X) = −Σ p(x) log2 p(x)` describes the average uncertainty of a source distribution.
- **Min-entropy:** `H∞(X) = −log2(max p(x))` reflects the weight of the single highest-probability value.
- **Guessability / guesswork:** the rank of a password under a guessing strategy and the probability of success within a budget of `K` attempts. This is often a more direct way to assess password guessing risk.

An average entropy figure is **not enough** to conclude "how long it takes to crack." To speak about time, you also need assumptions on checking rate, attack type, record count, resource allocation, hashing algorithm, and target success threshold.

Nor can you know the exact entropy of **an individual password string** merely by inspecting characters. You can only estimate difficulty under a **specific distribution model / guessing strategy**; password strength estimators can also miss user-specific context.

## 6. Dictionaries and Transformation Rules: Spotting Weak Signals

A password can contain plenty of letters, digits, and punctuation while still belonging to an easily guessable template:

| Selection Style | Why It Ranks Low (Easy to Guess)? | Improvement |
|---|---|---|
| A dictionary word | Resides in familiar word sets | Use a password randomly created by a password manager |
| Familiar word + birth/current year | Predictable suffix, easily exposed context | Keep personal or temporal details out of passwords |
| Capitalize first letter + trailing `!` | Very common decorative edits | Do not treat cosmetic edits as independent entropy gains |
| Swap `o` → `0`, `a` → `@` | Few substitution choices and easily inferred | Pick a new password not based on an easily guessable base word |
| Service name + old password | Easily correlated with prior breach data | Use a **unique password** per account |
| Famous sentence, song lyric, or quote | String may be long yet exists verbatim in public sources | Generate phrases with random words instead of picking familiar sentences |

A helpful evaluation question is: **"If I knew the user's name, organization, hobbies, or service, could I predict how they formed their password?"** In product engineering, this question guides compromised-password checks and policy messaging—not testing against other people's accounts.

### Is a Long Passphrase Always Stronger?

**No, if chosen as a pre-existing sentence.** Phrases composed by habit, lifted from songs, or idioms can have highly predictable structure despite being long. Conversely, a phrase of **multiple words chosen randomly and independently** from a sufficiently large list can be both easy to type and achieve good entropy.

For example, using a list of 7,776 distinct words, **each draw equiprobable and independent**:

```text
Each word: log2(7776) ≈ 12.9 bits
4 words:   4 × log2(7776) ≈ 51.7 bits
6 words:   6 × log2(7776) ≈ 77.6 bits
```

These numbers hold only if selection is **truly random**, the list is known yet not narrowed, and all combinations have equal probability. Hyphens between words are a public formatting convention, not a secret entropy source. A user **inventing** six favorite words does not automatically reach 77.6 bits.

## 7. Illustrating Proper Random Password Generation

A program can rely on a cryptographic random generator to create passwords, rather than using system time, usernames, or character-substitution rules.

Python example **illustrating passphrase creation**; the word list must be managed separately, from a trustworthy source, and sufficiently large:

```python
import secrets

def generate_passphrase(wordlist: list[str], count: int = 6) -> str:
    # Example requires a list of 7,776 distinct words.
    if len(wordlist) != 7776 or len(set(wordlist)) != 7776:
        raise ValueError("Wordlist must have 7776 distinct words")

    if count < 1:
        raise ValueError("count must be positive")

    return "-".join(secrets.choice(wordlist) for _ in range(count))

# wordlist is loaded from a trusted application source.
# passphrase = generate_passphrase(wordlist)
```

In this example, `secrets.choice` uses a random source suitable for secrets; each word choice is independent. Never use `random.choice` from a general-purpose random generator to create passwords meant to stay secret.

**Operational points:** the word list must have a clear purpose and provenance; if confusing words exist, input/language ergonomics must be designed. Never output passphrases to the console, logs, telemetry, or tests using real data. Let users rely on password managers to generate random character strings when they do not need to memorize a passphrase.

This is **not** a substitute for password hashing: even randomly generated passwords must be stored with a dedicated KDF and unique salt.

## 8. How Do KDFs and Salts Affect the "Guess Budget"?

An attacker has finite time, power, and hardware budgets. A dedicated KDF makes **each verification** of a guess cost more work.

| Measure | Impact on Dictionary Guessing | What It Cannot Do |
|---|---|---|
| **Unique random salt per record** | Prevents sharing one precomputed digest to check all accounts; reduces precomputed lookup table efficiency | Does not raise password entropy and does not hide the salt itself |
| **Argon2id** | Sets time and memory cost per attempt; preferred option when libraries/infrastructure support it | Cannot save an overly guessable password if an adversary has sufficient budget |
| **scrypt** | Memory-hard KDF, raises resource demand per attempt | Does not replace checking for weak or breached passwords |
| **bcrypt** | Slows attempts via work factor | Has a byte-based input limit in many implementations; not inherently memory-hard like Argon2id/scrypt |
| **PBKDF2** | Increases CPU work via iteration count; useful for compatibility/compliance requirements | Lacks memory-hard properties similar to Argon2id/scrypt |
| **Server-side pepper (optional)** | Adds a secret outside the DB, making things harder if only a DB copy is obtained and designed properly | Does not protect if pepper also leaks; carries key management and rotation cost |

To explain cost impact, consider strictly an **abstract model**: if there are `K` candidates to try and a verification capacity of `R` candidates/second, scanning them takes roughly:

```text
T ≈ K / R
```

This formula does not provide the real-world speed of a KDF: `R` depends on the algorithm, parameters, hardware, threads, memory, and attack architecture. Raising cost reduces the attacker's `R` **and** increases legitimate login latency. Therefore, benchmark on real infrastructure, pick sufficiently strong parameters, and cap concurrent verifications to avoid exhausting RAM/CPU.

**Salts must never be shared** across records. Use a new random salt when creating or updating a hash; the hash format should embed the salt, algorithm, and parameters for later verification and upgrades. Never use plain SHA-256/MD5 or decryptable encryption as a password storage method.

### Example of the Relationship Between Cost and Success Probability

Suppose in a hypothetical model, the top `10,000` candidates carry a combined probability of `20%`. If an attacker only has budget for `100` candidates, they cannot reach the success rate of `10,000` candidates, even with that dictionary. If the KDF is too cheap, the checking budget is far larger; if users pick passwords inside the top 10 candidates, even an expensive KDF cannot substitute for good password selection.

Hence, **password source entropy** and **verification cost per guess** are two complementary yet non-identical variables.

## 9. Reducing the Probability of Choosing Guessable Passwords

### 9.1. Password Policy at Registration and Change

- **Block known-compromised and common passwords**, using updated datasets and appropriate handling sources. Lookups must protect privacy: never log plaintext passwords, and never send full passwords to untrusted third parties.
- **Encourage long passwords and random passphrases**, allow pasting from password managers, and avoid silent truncation. Length is a useful signal but insufficient on its own.
- **Avoid overly rigid formatting rules** that drive predictable suffixes; if a password is strong enough and absent from weak/breached lists, whether it contains `!` does not dictate overall security.
- **Avoid mechanical scheduled password rotation** when there is no breach evidence or specific policy mandate, because users tend to repeat strings with predictable variations.
- **Prevent password reuse when compromise is suspected** and guide users toward unique passwords per service. Never retain plaintext old passwords to check for reuse.

When implementing weak-password checks, choose a design that allows updating lists safely and balances false positives, usability, and guessing resistance. Never claim a password is "completely safe" simply because it is absent from an existing list.

### 9.2. Protecting the Login Flow

- Enforce limits by **account, source, and total resource budget**, not just IP.
- Monitor for testing few passwords across many accounts (password spraying), repeated failures on one account, and prolonged distributed traffic.
- Prioritize **passkeys/WebAuthn** and **phishing-resistant MFA** commensurate with risk; protect account recovery flows as well.
- Return relatively uniform authentication failure messages to reduce account enumeration; never put passwords or hashes in logs.
- Enforce concurrency limits for memory-intensive Argon2id/scrypt verifications; never treat raising KDF cost as the sole bot defense.

### 9.3. If the Hash Store Is Stolen

1. Scope the affected data, algorithm versions, parameters, and how salts/pepper were managed in the incident.
2. Investigate and remediate the root cause of the leak, tighten DB/backup access permissions, and harden operational systems.
3. Assess risk based on hash quality and weak/reused password exposure; handle affected users per incident policy.
4. Require new passwords where necessary, promote unique passwords and MFA/passkeys; consider revoking suspicious sessions/tokens.
5. Upgrade legacy hashes using the password entered by the user during legitimate authentication, or via a password reset flow. **You cannot convert a weak digest into an equivalent new hash without knowing the original password** simply by "hashing it one more time."

Raising KDF cost after an old copy has leaked does not change guessing work against that **old copy**. Upgrading protects new records and reduces damage in any subsequent leak.

## 10. Evaluating a System with a Practical Scenario

Suppose a platform stores passwords with bcrypt, using unique salts and a work factor evaluated at deployment time. Current policy requires at least 10 characters, with uppercase, digits, and punctuation. A group of users pick guessable words combined with a year; the system lacks common-password checking, has no MFA, and a backup containing hashes is leaked.

**Diagnosis:** bcrypt cost slows offline guessing and salts prevent shared precomputed hash tables, yet neither makes patterned passwords random. Character-class policy creates an illusion of complexity without addressing password distribution. The leaked backup must be handled as an incident regardless of salted hashes.

**Remediation design:**

- Introduce a common/breached password checker at registration and password change; support password managers and randomly generated passphrases.
- Re-evaluate bcrypt parameters on real hardware and plan upgrades as needed, considering Argon2id for new records based on environment constraints.
- Add MFA/passkeys, multi-dimensional rate limiting, and suspicious authentication monitoring to reduce risk when passwords have been inferred.
- Protect, restrict access to, and audit backups; execute incident response matching impact severity.
- Upgrade hashes on valid login or password change; pay special attention to protecting authentication flows for sensitive accounts.

### Model-Based Evaluation Instead of Character Counting

Formulate three testable hypotheses:

| Hypothesis | Safe Evaluation Signal | Desired Action |
|---|---|---|
| User-created passwords tend to contain word/context patterns | Rejection rate by the common-password checker in a governed evaluation environment | Adjust password guidance; never collect real passwords for analysis |
| Current KDF was benchmarked, yet parameters are not reviewed over time | Parameter profile, configuration age, latency, and RAM/CPU on current infrastructure | Establish a controlled cost-upgrade policy |
| Online controls do not yet detect distributed guessing | Simulated anomalous trial events in a staging environment; false-positive rate against real traffic | Add multi-dimensional signals and step-up authentication |

Never test strength by running dictionary attacks against real accounts or unauthorized data dumps. Evaluations can use synthetic data, dedicated test suites, and approved statistical criteria.

## 11. Mistakes to Avoid

| Wrong Claim | Correct Understanding |
|---|---|
| "It has uppercase, digits, and `!` so it cannot be dictionary-guessed" | Patterned substitutions/combinations still reside in prioritized sets |
| "12 characters means always having 71.5 bits of entropy" | That formula applies only to 12 **independent random** characters from a 62-char set |
| "Salt makes user passwords more random" | Salt separates hash outputs and blocks precomputed tables; it does not alter input password distribution |
| "Encrypting the hashes further is enough" | DB encryption is an extra layer; password storage still requires a proper password KDF |
| "Argon2id makes common passwords safe" | The KDF increases cost per attempt, not removing the likelihood of passwords being guessed early |
| "A long memorable sentence is definitely strong" | Quotes or self-invented strings can be predictable; strong passphrases require a random selection process |
| "MFA lets us skip protecting stored passwords" | Passwords remain secrets that may be reused elsewhere; hashes must be stored and users protected |
| "Raising cost today fixes last week's DB dump" | The old dump retains old parameters and hashes; incident response for leaked data is still required |

## 12. Self-Check Questions and Checklist

**Self-check:**

1. Why can a 16-character password made of a username, year, and punctuation be easier to predict than a shorter random password?
2. What is the difference between `H = L × log2(A)` and the probability of guessing correctly within `K` attempts?
3. Why should a salt be unique per record even when every record uses Argon2id?
4. What changes between guessing passwords offline from hashes and trying passwords online against a login API?
5. Why does picking six familiar words yourself not equal the entropy of six words randomly drawn from a 7,776-word list?
6. Why must raising password hashing cost be paired with calculating resource budgets at peak login traffic?

**Implementation checklist:**

- [ ] Password policy does not rely solely on length and character-class count.
- [ ] Weak/compromised password checks are privacy-preserving and regularly updated.
- [ ] Unique passwords, password managers, and cryptographically random passphrases are supported.
- [ ] Dedicated password hashing (Argon2id, scrypt, bcrypt, or PBKDF2 as required) is used with evaluated parameters.
- [ ] Every hash creation uses a unique random salt; records store algorithm, cost, salt, and digest for upgrades.
- [ ] Rate limiting, verification concurrency caps, behavioral monitoring, and appropriate MFA/passkeys are enforced.
- [ ] Hash stores/backups are protected, with processes for hash upgrades and credential breach response.

**Key takeaway:** dictionaries do not "break" the cryptographic properties of Argon2id or bcrypt. They exploit the fact that **users pick certain passwords at much higher probabilities than others**. To defend against password guessing, systems must lower the chance of predictable candidates being chosen, raise offline verification cost with properly salted KDFs, and protect the online login flow with defense in depth.
