# Evaluating Practical Password Entropy

In password security, **entropy** describes the uncertainty of a secret before an attacker knows it. Yet looking at a string with 16 characters, uppercase, lowercase, digits, and symbols and concluding "the password has 100 bits of entropy" is a common mistake. That conclusion holds only if the string was genuinely **sampled randomly, uniformly, and independently** from a defined choice space. Human-invented passwords carry structure, habits, and ties to personal info; attackers can prioritize common guesses before attempting brute force.

This lesson belongs to the **Entropy** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The goal is knowing how to **evaluate unpredictability under real-world conditions**, especially when password hashes leak and adversaries can guess **offline**. Evaluation must combine the password generation model, probability distribution, adversary guessing order, and cost per guess on systems storing password hashes with Argon2id, bcrypt, scrypt, or PBKDF2. Password hashing is a one-way derivation for **verification**, not encryption aimed at recovering the original password.

## 1. What Does Entropy Measure and What Does It Not?

Let random variable \(X\) represent a password chosen from a candidate set. If there are \(N\) **equiprobable** passwords, theoretical entropy is:

\[
H(X)=\log_2 N\quad\text{bits}.
\]

If a password has \(L\) characters, each chosen independently and uniformly by a CSPRNG from an alphabet of \(A\) characters, then \(N=A^L\), so:

\[
H(X)=L\log_2 A.
\]

The crucial part lies in the condition of **random and uniform selection**. The fact that a password *can be typed using* 94 keyboard characters does not mean a user genuinely chose each character from 94 possibilities with equal probability.

When passwords are not equiprobable, examine the distribution \(p(x)=P(X=x)\). Shannon entropy:

\[
H(X)=-\sum_x p(x)\log_2 p(x)
\]

reflects the average uncertainty of the distribution. **Min-entropy**:

\[
H_\infty(X)=-\log_2\left(\max_x p(x)\right)
\]

emphasizes the probability of the **most frequent password**. Neither metric directly gives the number of attempts needed to find a specific password. To estimate guessing success likelihood, one must examine the **actual distribution and the adversary's guessing strategy**.

Hypothetical example: if 10% of accounts in a set use the same common password, an adversary need only try that password once per account to hit roughly 10% of accounts (absent other defenses). In this distribution, min-entropy does not exceed \(-\log_2(0.1)\approx3.32\) bits, even if many other accounts use very long passwords. You should not interpret 3.32 bits as the entropy of *each individual* password.

### Commonly Confused Quantities

| Quantity | Meaning | What **Cannot** Be Inferred Directly |
|---|---|---|
| String length | Character count or byte count, depending on convention | Does not prove random selection |
| Alphabet size | Number of choices *possible* at each position | Does not prove equal character probabilities |
| Shannon entropy | Average uncertainty of a distribution | Not per-account cracking time |
| Min-entropy | Risk bound from the highest-probability value | Does not describe the full guessing order |
| Guess count / guess rank | Position where an adversary tries the password in a prioritized list | Not an intrinsic, adversary-independent quantity |
| Cost per hash guess | Resources an adversary must spend to verify one guess | Does not make a weak password random |
| Hash output length | Byte count of the stored derived value | Not the password's entropy bit count |

Entropy is assigned to **how the secret was selected**, not a guaranteed score derivable merely by reading an already chosen string.

## 2. Calculating Entropy When the Random Generation Source Is Known

When using a **cryptographically secure pseudorandom number generator (CSPRNG)** with independent, uniform draws, uncertainty bits can be computed from the choice space. This is the case where the calculation stands on its strongest footing.

| Generation Process | Possible Space \(N\) | Approximate Entropy |
|---|---:|---:|
| 6-digit PIN generated uniformly, independently | \(10^6\) | 19.9 bits |
| 10 digits generated uniformly, independently | \(10^{10}\) | 33.2 bits |
| 12 lowercase letters a–z generated uniformly, independently | \(26^{12}\) | 56.4 bits |
| 16 uppercase, lowercase, and digit chars generated uniformly | \(62^{16}\) | 95.3 bits |
| 4 words chosen independently and uniformly from 7,776-word list | \(7776^4\) | 51.7 bits |
| 5 words chosen independently and uniformly from 7,776-word list | \(7776^5\) | 64.6 bits |

Values in the table are **theoretical entropy of the stated generation method**, not estimates for any arbitrary string sharing the same shape. If a user picks four words forming a familiar idiom, you cannot apply the 51.7 bits of random word selection.

### Example Calculation for a Passphrase

A password manager generates a 5-word phrase by drawing independently from a 7,776-entry list, each entry having equal probability:

\[
N=7776^5\approx2.84\times10^{19}.
\]

\[
H=5\log_2(7776)\approx64.6\text{ bits}.
\]

Joining words with a fixed hyphen **adds no entropy**. Randomly choosing a separator from multiple options adds entropy only if the separator selection is genuinely random and that secret matters against the adversary. If the word list is public, entropy remains unchanged under the uniform-draw model; there is no need to hide the list, only to avoid exposing the drawn result.

For results to be trustworthy, check how it was generated:

1. Use the platform's CSPRNG, not the clock, simulation-grade pseudorandom generators, or user-invented rules.
2. Avoid **modulo bias**: mapping random numbers onto a list via uneven remainder division gives some outcomes higher probability. Use an unbiased range-selection API (e.g., rejection sampling).
3. Draw each word/character strictly per the independent model; do not silently discard "hard to read" results or force mandatory templates in a way that alters the distribution without recalculating.
4. If the system forbids duplicate words, enforces multi-class characters, or applies other constraints, calculate over the **post-constraint distribution**; do not keep applying \(A^L\) mechanically.

### When Can It Not Be Calculated Directly?

When input is a human-chosen password, we usually **do not know** the exact distribution \(p(x)\). A complex-looking string could stem from a service name, birth year, keyboard pattern, or common letter-substitution rule. Insufficient data exists to pin down its "true entropy"; one should speak of **guessability under a specific attack model and known data**.

## 3. Evaluating Guessability of User-Chosen Passwords

Real-world adversaries rarely test an entire character table in simple lexicographical order. They prioritize high-probability candidates: common passwords from breaches, language dictionaries, variants adding years/digits/symbols, account names, service brands, and frequent structures.

Illustrative examples (never use these strings as real passwords):

| Example | Correct Observation | Common Misconception |
|---|---|---|
| `1234567890` | Falls into easily predictable ascending count patterns | "10 digits ⇒ 33.2 bits" |
| `Password2026!` | Common word + year + patterned symbol | "Has all four character classes so very strong" |
| `CongTy@2026` | Can be prioritized when attacker knows organization and year | "Proper name is rare so hard to guess" |
| 5 words drawn via CSPRNG from a defined list | Entropy computable from actual number of choices | "Memorable words are definitely weak" |
| Random string created by a password manager | Strong under source model if properly configured | "Unreadable so automatically has infinite entropy" |

If a user composes a "random" phrase themselves, we **cannot assume** the words are independent and uniform. Even a rare word can appear in a breached password corpus or be guessed from public details about the user.

### How to Evaluate in an Application

For newly entered user passwords, combine these checks:

- **Leaked or common password lists:** reject values appearing in known sets, using a lookup mechanism aligned with privacy requirements; never rely solely on character count.
- **Guessability estimators:** tools modeling dictionaries and patterns (e.g., the zxcvbn family of libraries) can estimate guesses needed against patterns they recognize. This is a **model-based estimate**, not guaranteed measured entropy.
- **Account-related data:** detect obvious variants of username, email, service name, or data authorized for processing during registration. Avoid collecting excessive personal data solely to check passwords.
- **Unicode/length rules:** control data size and encoding consistently; never silently truncate strings (especially minding the 72-**byte** limit in many bcrypt implementations).
- **User feedback:** explain how to raise unpredictability, encourage password managers or randomly generated phrases; avoid forcing formulaic symbols.

Estimators built on English data may miss common Vietnamese patterns. Thus, results depend on dictionaries, transformation rules, local context, and patterns adversaries also know. Never use a single library's "strength score" as proof a password cannot be guessed.

## 4. From Entropy to Guessing Probability

What matters in a specific attack model is usually: **if the adversary gets to test \(q\) candidates, what is the probability of guessing correctly?**

### 4.1. Uniformly Random Passwords

If a password is sampled uniformly from \(N\) values, and an adversary tries \(q\) **distinct** values with no extra information, then:

\[
P(\text{guessing correctly within }q\text{ tries})=
\min\left(\frac{q}{N},1\right).
\]

For example, a **uniformly randomly generated 10-digit** password has \(N=10^{10}\). If an adversary gets to test \(q=10^8\) distinct strings, the probability of hitting is:

\[
\frac{10^8}{10^{10}}=0.01=1\%.
\]

The 1% figure applies only to a **uniformly randomly generated 10-digit password** and a budget of one hundred million unique guesses. If the account owner picked a digit sequence from a birth date or repeated pattern, guessing success within the same budget can be much higher.

### 4.2. Skewed-Distribution Passwords

For a non-uniform distribution \(p(x)\), the optimal strategy knowing the distribution is trying passwords in decreasing order of probability. Let \(x_1,x_2,\dots\) be that order:

\[
P(\text{guessing correctly within }q\text{ tries})=
\sum_{i=1}^{q}p(x_i),
\]

for distinct \(x_i\). Therefore, a **guessing success curve by budget** is more informative than attaching a single bit count to each user string.

Suppose in a simulated user set, 20% of passwords belong to the top 100 most popular choices, the next 30% fall within 10,000 additional choices, and the remaining 50% are spread across a wider space. If an adversary tries the first 100 popular values, the hit rate in the model is already 20%. Having many accounts in the tail with very strong passwords does not erase the risk in the top 20%.

### 4.3. Guess Rank Does Not Automatically Equal Entropy

*Guess rank* is the ordinal position where a string appears under a **specific guessing strategy**. A tool might report "roughly \(10^6\) guesses needed," yet an adversary with fresher breach data or knowing the service name could rank that string much earlier. Taking \(\log_2(10^6)\approx19.9\) bits sometimes helps visualize trial scale, yet **does not prove the string has Shannon entropy or min-entropy equal to 19.9 bits**.

## 5. Two Attack Scenarios That Must Be Calculated Separately

### 5.1. Online Password Guessing

The adversary must send authentication requests through the application. Budget \(q\) is constrained by:

- Rate limits per account, source, and risk; automated behavior detection and resource controls.
- Soft locks, delays, or extra verification steps designed to avoid denial-of-service against victims.
- MFA: guessing the password does not automatically grant login access.
- Practical limits such as time, request volume, operational alerts, and credential changes.

A short, low-entropy code can be used in a **protocol with strict retry limits, rapid expiration, and context binding**, such as a one-time verification code; that does not make such a code suitable as an account password if its hash leaks and can be tested offline.

### 5.2. Offline Guessing After Hash Table Leak

Once possessing a hash copy, adversaries typically test candidates on their own infrastructure. They do not send requests through the API; **system rate limits, CAPTCHAs, or account lockouts do not restrict offline trials**.

Cost to check one candidate now depends on the algorithm, parameters, hardware, memory, parallelism, adversary optimization, and target hash count. Dedicated password hashing aims to raise that cost:

| Algorithm | Primary Mechanism | Significance When Evaluating Guess Budget |
|---|---|---|
| **Argon2id** | Tunable CPU/time and memory costs | Must measure both speed and memory limits under parallel execution |
| **scrypt** | Memory-intensive derivation function | Evaluate N/r/p parameters, memory, and real throughput |
| **bcrypt** | Work factor tuning operation count | Mind cost, version, and byte-based input limit |
| **PBKDF2-HMAC** | Iterates PRF/HMAC many times | Choose iteration count and consider adversary hardware acceleration |

You cannot directly infer an adversary's hash-cracking rate from a server's 100 ms latency: they may use different hardware, parallelism, or algorithm-specific optimizations. Meanwhile, memory-intensive algorithms still require concurrency limits so the login server itself does not run out of RAM.

A **unique random salt per hash** prevents reusing results across accounts, forces adversaries to process distinct salts, and ensures the same password normally produces different hashes. Salt **does not increase the password's inherent entropy**, is not secret, and does not stop an adversary from guessing a leaked hash. **Pepper** (if used) is an application-side secret that can add a defense layer against certain database leak scenarios, yet likewise does not change the distribution of user-chosen passwords.

## 6. Combining Guess Budget, Time, and Probability

A report might set an illustrative guessing budget as:

\[
q=r\times T,
\]

where \(r\) is the adversary's guessing rate **per a hypothetical model** (attempts/second), and \(T\) is attack duration (seconds). If an adversary can test \(10^3\) candidates/second for one day, \(q\approx8.64\times10^7\) candidates. This is **not a default speed** for Argon2id, bcrypt, scrypt, or PBKDF2; real reporting must quantify speed on relevant tools and conditions.

For example, with **5 independent, uniform words** from a 7,776-word list, \(N\approx2.84\times10^{19}\). If an adversary has a budget of \(q=10^9\) *distinct* attempts on one password, guessing probability is roughly:

\[
P\approx\frac{10^9}{2.84\times10^{19}}
\approx3.5\times10^{-11}.
\]

Conversely, a human-invented five-word phrase may sit very early in an adversary's priority list. You cannot use the formula above without evidence of random word selection. This figure also examines **a single target password**; when targeting many accounts, the probability of guessing *at least one account* can differ significantly.

An estimate of "exhausting the whole space" or "half the space on average" is valid only when distribution and trial strategy are stated. For human-chosen passwords, adversaries typically succeed faster than uniform brute force once they have common patterns or user-related data.

### Table of Assumptions to Document Before Publishing Results

| Assumption to State Explicitly | Valid Example | What Happens If Missing |
|---|---|---|
| Target scope | Single account vs. multiple accounts | Confusing single-target probability with whole-population risk |
| Password selection method | Uniform CSPRNG, dice-chosen phrase, or human-chosen | Misapplying theoretical entropy |
| Information adversary holds | Hash only; hash and username; or prior breach data | Wrong guessing order |
| Attack channel | Online via API vs. offline with copied hashes | Wrongly crediting rate limiting |
| Hash and configuration | Algorithm, salt, cost parameters, version | Misjudging cost per guess |
| Budget | Attempt count, duration, hardware, and target count | Baseless claims of "how many years to crack" |
| Reported metric | Success probability within budget, guessing curve, uncertainty | Mixing metrics with different meanings |

## 7. Practical Entropy Assessment Workflow in a Product

A good assessment begins with asking **what decision needs support**, such as: "Does password policy block common choices?", "Can users create secure random phrases?", or "Has Argon2id cost reduced offline guessing throughput to an appropriate level?"

### Step 1 — Select the Generation Source Model

Clearly separate password-manager generated passwords, CSPRNG wordlist phrases, and human-chosen passwords. For the first two groups, choice space can be computed if the generation algorithm is verified; for the last group, provide only **guessability estimates** grounded in models and evidence, never asserting absolute entropy for each string.

### Step 2 — Define Attack Conditions

Specify online/offline, adversary knowledge, target account count, hashing algorithm, and current parameters. Configurations must be benchmarked against system hardware and resource budgets, then evaluated under stronger adversary hardware scenarios. Never apply SHA-256 brute-force rates directly to Argon2id, nor treat server-side single-hash time as the adversary's fixed rate.

### Step 3 — Evaluate Predictable Patterns and Check Leaks

At creation/change time, check directly in memory using estimators, breached password lists, and simple rules for account-related patterns. Maintain support for long passwords and password managers; avoid formatting rules driving predictable variants like forcing "uppercase + digit + trailing !".

Never export real passwords to dashboards, logs, analytics tools, events, or uncontrolled services. If statistical research is needed, use only aggregated datasets or synthetic/authorized datasets under security policy; prefer aggregate metrics such as rejection rates for common passwords, bucketed length distributions, or manager-generated adoption rates if validly measured. Aggregate metrics must also avoid overly small buckets that could leak information.

### Step 4 — Build Probability Scenarios

For uniform CSPRNG sources, compute \(N\) and \(q/N\) against the guess budget. For user-chosen passwords, use a *guessing success curve* from an evaluation model validated on suitable data; note bias and model limits. Never report a single "average user entropy" as if it governed every account's safety.

### Step 5 — Put Appropriate Defenses in Place

- **At password creation:** encourage long passwords unique per service, using password managers or randomly chosen phrases.
- **At storage:** use dedicated password hashing with unique salts and benchmarked cost parameters; avoid direct SHA-256, decryptable encryption, or custom derivation functions.
- **At login:** enforce rate limits, bot/risk controls, and MFA where appropriate, without leaking account identity via error responses.
- **In operations:** review cost tuning as hardware evolves; support rehashing on successful login and legacy hash policies.
- **When data leaks occur:** assess algorithms, costs, password commonality, and leaked hash scope; execute incident response, revoking sessions/resetting passwords by risk level. Raising hash parameters *after* an incident does not make previously exfiltrated hash copies harder to guess.

### Step 6 — Record Verifiable Results

An assessment report should state: scope and assumptions, password generation source, formula or guessing model, hash parameters, adversary budget, benchmark figures, uncertainty bounds, and product decisions. If data is insufficient to quantify probabilities, state **"cannot be reliably estimated yet"** and specify immediately actionable controls.

## 8. Worked Case Studies

### Case A — Same Length, Different Generation Method

Two users both have 12-character passwords. The first uses a password manager to generate **12 independent, uniform lowercase letters a–z**. The second invents a familiar word, capitalizes the first letter, and appends the current year.

**Analysis:** Only for the first user do we have grounds to calculate \(12\log_2(26)\approx56.4\) bits. For the second, length 12 does not prove uncertainty bits; word + year patterns can be guessed early. Do not evaluate both on the same \(L\log_2 A\) scale.

### Case B — "Adding Salt Adds Password Entropy?"

Two accounts use the same weak password. The password hashing library generates unique 128-bit salts, storing two distinct hash strings.

**Analysis:** Salt stops an adversary from sharing one precomputed result table across both salts and isolates hash cracking. However, the original password **remains weak under the user's choice distribution**. Never add 128 bits of salt to password entropy to claim "the password has over 128 bits of security." Knowing the salt, an adversary can still test common passwords against each hash.

### Case C — "A 256-Bit Hash Means a 256-Bit Password?"

An application stores a 32-byte derived value, yet the original password is one of the 1,000 most common passwords.

**Analysis:** Even with a 256-bit output, the effective candidate set is only 1,000 values; an adversary can test that list through the corresponding hash function. Using Argon2id or scrypt makes **each check costlier**, without making user selections uniform across the \(2^{256}\) space.

### Case D — Estimating Probability Instead of "How Many Years"

A service recommends a 5-word phrase uniformly generated from a 7,776-word list; the security team chooses a single-target scenario and an offline attack budget of one billion candidates.

**Analysis:** If the generator truly picks independently and uniformly, hitting probability is roughly \(3.5\times10^{-11}\), per the calculation in section 6. The report must state this is an assumption about **generation source and trial count**, not a guaranteed prediction of how many years an attacker would take. If the service lets users choose five words themselves, the calculation no longer applies.

## 9. Mistakes to Catch During Review

| Claim | Issue | Accurate Phrasing |
|---|---|---|
| "16-character password so it has 100 bits of entropy" | Does not prove uniform, independent selection | "If generated uniformly from a 94-character set, theoretical entropy is about 104.9 bits" |
| "Has uppercase, lowercase, digits, symbols so uncrackable" | Structure may be predictable and present in breach data | "Guessability depends on distribution and adversary budget" |
| "Each hash has a 128-bit salt so password gains 128 bits" | Salt is not a user-chosen secret | "Salt isolates hash outputs and prevents computation reuse" |
| "SHA-256 produces 256 bits so it protects all passwords" | Fast hash facilitates offline guessing | "Use dedicated password hashing with cost and salt" |
| "Having CAPTCHA avoids all guessing" | CAPTCHA affects only the online path | "Protect leaked hashes via appropriate computational cost" |
| "Tool rates 4/4 stars so exact entropy is known" | Scorers rely on finite dictionaries, patterns, and assumptions | "Use as an estimation signal alongside breach checks and risk models" |
| "Server takes 100 ms to hash so attacker's GPU also takes 100 ms" | Hardware and parallelism differ | "Benchmark empirically, document assumptions, and evaluate adversary hardware" |

## 10. Assessment Wrap-Up Checklist

- [ ] Clearly recorded whether passwords are **CSPRNG-generated** or **human-chosen**.
- [ ] Only used \(L\log_2 A\) or \(\log_2 N\) when uniform, independent assumptions are justified.
- [ ] Distinguished Shannon entropy, min-entropy, guess rank, and success probability within budget.
- [ ] For user-chosen passwords, accounted for dictionaries, breaches, common patterns, language, and account-related info.
- [ ] Separated online and offline evaluations, never relying on rate limits once hashes are stolen.
- [ ] Documented hashing algorithm, salt, cost parameters, and adversary hardware speed assumptions.
- [ ] Did not add salt entropy or hash output length into password entropy.
- [ ] Enforced policies encouraging long, unique, randomly generated passwords and breached-password checking.
- [ ] Measurements do not store, log, or share plaintext passwords or recovery secrets.
- [ ] Conclusions state applicability scope, uncertainty, and corresponding risk-reduction decisions.

**Conclusion:** Evaluating practical entropy is not counting character classes. For randomly generated passwords, entropy can be computed from a verified generation process. For human-chosen passwords, selection probabilities and adversary guessing order must be examined. In a secure password storage system, **secret unpredictability** and **cost per attempt created by Argon2id, bcrypt, scrypt, or PBKDF2** are two factors working together; neither replaces the other.
