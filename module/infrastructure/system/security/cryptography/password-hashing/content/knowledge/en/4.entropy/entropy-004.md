# Passphrases

A **passphrase** is an authentication secret formed from multiple readable words or components, usually separated by spaces or hyphens. A passphrase can be longer and easier to memorize than a short character string, yet **length does not automatically guarantee unpredictability**: security depends primarily on how the words are chosen, how many possibilities can actually occur, and the attacker's capabilities.

In the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, passphrases relate directly to **password entropy** and resistance against **offline guessing** when a password hash table leaks. This is the *user secret-creation* layer; the server still must store and verify using Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate salt and cost. A passphrase does not replace password hashing, and a strong hashing algorithm cannot turn a highly predictable secret into a high-entropy secret.

## 1. What Is a Passphrase, and How Does It Differ from a Meaningful Sentence?

Compare three secret-creation approaches (all purely examples, **do not use verbatim**):

| Selection Method | Illustrative Example | Assessment |
| --- | --- | --- |
| Short, predictable pattern | `TenToi@2026` | Has uppercase, special character, and digits, but follows a common template easily tested early |
| A familiar sentence | `toi-yeu-ca-phe-moi-sang` | Longer, yet carries linguistic structure and meaning; must not be assumed random |
| Multiple words chosen independently via a secure random source | `[word A] [word B] [word C] [word D] [word E] [word F]` | If drawn uniformly from a sufficiently large list, possibilities and generation-process entropy can be estimated |

A passphrase is **memorable** when it can be read, associated, and re-typed; it is **unpredictable** when attackers cannot accurately prioritize high-probability candidates. These two properties can coexist, but they are not identical. In particular, song lyrics, idioms, quotes, relatives' names, familiar places, birth dates, movie lines, or keyboard patterns—even when long—often enter guess lists easily.

Conversely, multiple common words **drawn randomly and independently** from a known list can create a very large search space. There is no need to keep the word list or selection algorithm secret; the secret to protect is **the specific chosen outcome**.

## 2. How Is Passphrase Entropy Calculated?

**Entropy**, in the context of password creation, represents the amount of uncertainty about a secret before its specific value is known. For a generator choosing *uniformly* among `N` possible outcomes, ideal entropy is:

\[
H = \log_2(N)\ \text{bits}
\]

If a list has `W` distinct words, and each word is chosen **equiprobably and independently**, allowing repetition, then with `k` selections:

\[
N = W^k, \qquad H = k\log_2(W)\ \text{bits}.
\]

For example, a list containing **7,776 words** corresponds to the `6^5` outcomes of five rolls of a six-sided die. If every selection has equal probability, one word contributes about `log₂(7776) ≈ 12.925` bits. Continuing independent selections from the same list:

| Random Word Count | Combinations | Approximate Theoretical Entropy |
| ---: | ---: | ---: |
| 3 words | `7,776³` | 38.8 bits |
| 4 words | `7,776⁴` | 51.7 bits |
| 5 words | `7,776⁵` | 64.6 bits |
| 6 words | `7,776⁶` | 77.5 bits |
| 7 words | `7,776⁷` | 90.5 bits |

For instance, **6 words** reach roughly `6 × 12.925 ≈ 77.5 bits` under the **stated random generation model**. That number describes only the ideal generator; it **does not automatically apply to a human inventing six words**. If a user leans toward words tied to hobbies, themes, grammar, rhyme, or meaningful sentences, choices are no longer equiprobable and independent; the formula `k log₂(W)` will overestimate real entropy.

### Conditions for the Calculation to Be Meaningful

1. **Well-defined list:** exactly `W` distinct choices, never counting duplicate entries as two distinct possibilities unless distribution remains uniform.
2. **Cryptographic-quality randomness:** use a CSPRNG (*cryptographically secure pseudorandom number generator*) or fair dice with a properly designed mapping. Never use non-cryptographic `random`, the system clock, or predictable sequences to choose words.
3. **Independent selections:** knowing earlier words does not alter the chance of guessing the next word. Trying to pick "nicer" words, same-theme words, avoiding repeats, or telling an easy story skews the distribution unless the model is recalculated.
4. **No predictable transformations:** appending `123`, changing a letter to a symbol, or inserting a service name may create an impression of complexity without adding entropy like a genuine random choice.
5. **No leakage through other channels:** entropy formulas offer no help if the passphrase appears verbatim in logs, screenshots, clipboard managers, or messages.

A **fixed separator**, such as a space or `-` between words, typically adds zero bits of entropy: if an attacker knows the joining rule, that character is completely predictable. Likewise, capitalizing the first letter of all words by a fixed rule creates no extra independent choice.

## 3. What Does a Passphrase Defend Against in an Attack Model?

### Online Guessing vs. Offline Guessing

- **Online:** an attacker submits password guesses to a login endpoint. Rate limiting, abuse controls, login monitoring, and MFA can reduce speed or success likelihood. An unpredictable passphrase remains an important defense layer.
- **Offline:** an attacker has a copy of hashes and salts from a database and tests candidates on their own hardware. The login API does not see these guesses; endpoint rate limiting does not directly cap testing speed. Security relies simultaneously on the **secret's guess resistance** and the **verification cost per hash candidate**.

Imagine a passphrase chosen randomly via the 6-word process in the table above. An attacker may know the entire 7,776-word list and even know the word count and hyphen separator; they still must find the exact selected combination. Conversely, if a user chooses a popular poem line or book excerpt, guessing software may try that sentence early, even though it is long and multi-word.

### Entropy and Hashing Cost Are Two Distinct Variables

| Property | Where Does It Change? | How Does It Help When a Hash Table Leaks? |
| --- | --- | --- |
| **Unpredictable passphrase** | User's secret-creation process | Increases the number of candidates an attacker may need to try |
| **Unique random salt** | Server generates when creating hash | Reduces precomputed table efficacy and forces per-salt computation, yet **adds no entropy to the password** |
| **Argon2id/scrypt/bcrypt/PBKDF2 cost** | Server selects algorithm and parameters | Increases time/resources per candidate, balanced against legitimate login load |
| **Separately stored pepper** (if used) | Server secret-management infrastructure | Can add protection when only the hash table leaks, but does not replace salt or unpredictable passwords |
| **MFA or passkey** | Account authentication design | Adds an authentication layer or reduces password reliance; does not increase mathematical passphrase entropy |

A weak password hashed with Argon2id can still be cracked given enough attacker time and resources. A strong passphrase stored with plain SHA-256 or without salt also creates unnecessary risk. Both sides must work together: **an unpredictable secret** and **compliant storage/verification**.

There is no fixed conversion like "77 bits equals how many years to crack a hash." Attack time depends on the algorithm, parameters, CPU/RAM cost per guess, hardware, real password distribution, account count, and the attacker's candidate prioritization strategy. Time estimates are valid only when assumptions are explicitly stated.

## 4. Generating Passphrases with a Secure Random Source

An auditable procedure:

1. Select a **public, trustworthy word list** of known size (e.g., a 7,776-word list designed for dice selection). The list should be clear, easy to recognize, and avoid words hard to type.
2. Randomly pick each word using a CSPRNG or fair dice, using a method ensuring equiprobable words. Repeat `k` times and **do not alter selections by preference**.
3. Join the words using a fixed, consistent rule. Spaces can be used if the service accepts them; when hyphens are needed, remember a fixed hyphen adds no entropy on its own.
4. Verify the passphrase can be typed accurately on target devices and services. Never add predictable rules to "beautify" it.
5. Store in a password manager or memorize securely depending on purpose. Never paste passphrases into chats, tickets, logs, or analytics tools to "check strength."

For generators selecting an entry via a random number, **distribution bias** must be avoided. Some methods that take a random number and apply direct modulo division can favor certain entries if the range is not divisible by `W`. Reputable CSPRNG libraries provide APIs for uniform selection in a finite range that handle this issue.

### Python Example: Selecting Six Words from a Wordlist

Suppose you have a trusted `wordlist.txt` file with **exactly one word per line**, totaling 7,776 distinct words. The program below illustrates passphrase generation; do not generate a short list of a few dozen words yourself and apply the entropy figures from the table above.

```python
import math
import secrets
from pathlib import Path


def generate_passphrase(wordlist_path: Path, count: int = 6) -> tuple[str, float]:
    if count < 1:
        raise ValueError("count must be greater than 0")

    words = wordlist_path.read_text(encoding="utf-8").splitlines()
    if (
        len(words) != 7776
        or len(set(words)) != 7776
        or any(not word or word != word.strip() or len(word.split()) != 1
               for word in words)
    ):
        raise ValueError("Requires a wordlist of exactly 7,776 distinct words, one word per line")

    # secrets.choice uses a random source suitable for secrets.
    selected = [secrets.choice(words) for _ in range(count)]
    phrase = " ".join(selected)
    estimated_entropy = count * math.log2(len(words))
    return phrase, estimated_entropy


# Use in a trusted local program:
# phrase, bits = generate_passphrase(Path("wordlist.txt"), count=6)
# Present phrase in a private UI; DO NOT write phrase to logs or telemetry.
```

The function permits **word repetition**: if every selection is independent with equal probability, having a word appear twice by chance remains a valid outcome. `estimated_entropy` is a figure for the **generation process**, valid only when the list and random source satisfy assumptions. In real applications, obtain wordlists from reputable sources and verify format and integrity; a `wordlist.txt` file must not be generated arbitrarily by a program and then claimed to achieve 77.5 bits.

**Do not print passphrases to recorded or logged terminals, do not send them to telemetry or error reports**, and do not use untrusted web services to generate or test secrets. Even local machines require controls over screen recorders, clipboard history, backups, and access permissions.

### Generating with Dice, Without Random Number Software

A 7,776-entry list can be indexed with five digits from `1` to `6`, corresponding to `6^5` outcomes. Roll five fair six-sided dice (or roll one die five times) and read the five results in order to look up **one word**. Repeat for each word of the passphrase.

For example, the index sequence `1-4-6-2-5` is used to **look up an entry** in the list; it is not a secret word to be used on its own. Do not manually pick a number sequence you like, do not discard repeated words, and do not rearrange the order to form a meaningful sentence. The independence of the rolls is why entropy adds across words.

## 5. Choosing Passphrases for Real-World Scenarios

### Personal Accounts and Password Manager Master Passwords

For most online accounts, a password manager can generate and store **a unique random password per service** that the user does not have to memorize. Passphrases are especially helpful when a secret must be **entered manually on a regular basis**, such as a password manager's master password or logging in on an unsynced device.

For high-value secrets, consider a passphrase of multiple words randomly chosen from a sufficiently large list (for instance five or six words, or more if the threat model demands). This is **guidance based on a random generation model**, not a guarantee that every five- or six-word passphrase is safe. Passwords must be **unique per account**; reusing a strong passphrase across places still creates cascading takeover risk if it leaks from one service.

### Memorizing Without Losing Randomness

After generating a passphrase, practice typing and memorizing it through visual imagery linking the **already selected** words. Do not swap words to fit a preferred story or re-generate everything just because the phrase sounds strange. Associations help remember the **output** of the generation process, while entropy comes from the **random input** of that process.

If users have accessibility needs, choose a word list that is easy to read, pronounce, and suits the language and device. When changing lists, recalculate entropy according to the **actual number of choices** and uniformity; do not keep the 7,776-word list value if the new list is smaller.

### Input Compatibility: Whitespace, Unicode, and Length Limits

Passphrases are usually longer than ordinary passwords. Authentication systems should support sufficiently long inputs, preserve spaces and characters permitted by policy, and clearly document leading/trailing whitespace handling. **Never silently truncate** input before hashing or comparison; doing so can cause two different passphrases to produce the same hashing input.

Unicode must be handled **consistently** between registration and login. Two visually identical strings can have different Unicode code point representations; if an application applies character normalization, the rule must be defined and applied consistently across verification, password changes, and migrations. Never arbitrarily lowercase or strip all diacritics/spaces, as that removes distinctions users expect in their secrets.

Especially with **bcrypt**, many implementations have an input limit around 72 **bytes** (not 72 characters), so long passphrases or multi-byte characters can be affected. Know the behavior of the library version in use: implementations may truncate or return an error. Never silently truncate passphrases to bypass limits; choose APIs and long-password handling policies transparently to ensure consistent verification behavior. Argon2id or scrypt can be more convenient options for new systems with appropriate support.

## 6. How Must Systems Store and Verify Passphrases?

A passphrase is still a **password**. At registration or secret change, the system should generate a unique random salt per hash and store a **parameterized hash**, never storing plaintext passphrases and never encrypting them for later recovery. At login, pass the exact data processed under consistent policy into the password hashing library's `verify` API.

```text
User creates an unpredictable passphrase
      |
      v
Submitted over TLS channel to server
      |
      v
Consistently defined length check / normalization (if any)
      |
      v
Argon2id / scrypt / bcrypt / PBKDF2 + unique salt + cost parameters
      |
      v
Store formatted hash string: algorithm + parameters + salt + digest

Login: receive passphrase -> same processing policy -> verify(stored hash)
       -> success: can rehash if parameter upgrade is needed
```

- **Never log** passphrases in login logs, debug logs, traces, error reports, request dumps, or support tools. A single plaintext leak can nullify the benefits of entropy and hashing algorithms.
- **Measure hashing cost on real infrastructure:** Argon2id/scrypt use memory; bcrypt/PBKDF2 primarily tune compute cost. Never pick parameters that let concurrent requests exhaust CPU/RAM; enforce load controls and rate limits on login endpoints.
- **Upgrade hashes over time:** when algorithm/cost policies change, after a successful verification you can rehash using the passphrase just submitted and update safely. You cannot recover the passphrase from an old hash to convert directly without the user authenticating.
- **Combine other defense layers:** MFA, passkeys when feasible, breached-password checks, anomalous login monitoring, and secure reset flows. These reduce practical risk but must not be counted as extra entropy bits on the passphrase.

## 7. Common Mistakes and How to Evaluate Them

| Claim | Why Is It Problematic? | Correct Way to Think |
| --- | --- | --- |
| "Longer is definitely harder to guess" | A familiar sentence may have high probability in guess lists | Look at **generation method** and candidate distribution, not just character count |
| "Any six words equal 77.5 bits" | The formula holds only for six uniform, independent picks from a 7,776-word list | Do not assign theoretical entropy to human-invented phrases |
| "Adding `!2026` greatly increases entropy" | This is a common suffix easily tested by rules | Prefer genuinely random choices; do not add bits arbitrarily |
| "Having a salt means a stronger password" | Salt does not make a user's secret harder to guess | Salt reduces reuse of precomputed hash tables; entropy comes from the secret |
| "Once hashed with Argon2id, a weak passphrase is fine" | Attackers can still test candidates, especially from common lists | Use both unpredictable passphrases and proper hashing configuration |
| "Reuse one strong passphrase everywhere to remember easily" | Leaking the secret in one place threatens other places | One unique password per account; use a password manager |
| "With MFA, there's no need to keep passwords secret" | MFA can be phished, disabled, or weak in recovery | Maintain a secure passphrase alongside additional factors |

### Self-Check Exercises

**Question 1.** Two people pick six words by inventing a memorable sentence. Another person uses a uniform generator over 7,776 words to pick six words, allowing repeats. Can we assign the same ~77.5 bits of entropy to all three?

**Explanation:** No. Only the third process satisfies the assumptions to use `6 log₂(7776)`. The two self-invented sentences depend on language habits, memory, and biased choices; there is no basis to assign the same figure.

**Question 2.** A system uses Argon2id with unique salts, yet middleware logs the plaintext passphrase on every failed login. Does a long passphrase protect users against someone who can read the logs?

**Explanation:** No, if plaintext has been exposed. Password hashing protects stored verification data, not plaintext copies of passphrases sitting in logs. Secret logging must be eliminated across application and observability layers.

**Question 3.** A team wants to shrink a word list to 1,024 entries for easier pronunciation, still generating six words uniformly and independently. What is the theoretical entropy?

**Explanation:** `log₂(1024) = 10` bits/word, so six words give **60 bits**. Changing the wordlist alters the search space; you cannot keep the ~77.5-bit figure of the 7,776-word list.

**Question 4.** A user has a strong random passphrase, yet the system stores it with plain SHA-256. Is simply increasing the passphrase's word count enough to skip upgrading storage?

**Explanation:** No. Passphrase generation and storage mechanisms address two different parts of risk. Systems must use dedicated password hashing with salt and cost parameters, while protecting login flows and avoiding plaintext leaks.

A passphrase has value when it **is generated via an unpredictable process, entered and stored consistently, and not copied to insecure channels**. When analyzing entropy, always start with the question "How was the secret generated?"; when analyzing password storage, continue with the question "If hashes are stolen, how many resources does each guess cost and are there other ways plaintext passwords could leak?".
