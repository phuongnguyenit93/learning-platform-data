# Personal Information in Passwords: Impact on Entropy and Guessing Resistance

## 1. Why Does This Topic Matter?

A password may look long and contain uppercase letters, lowercase letters, digits, and special characters, yet still be easy to guess if built from **personal information**: names, birth dates, phone numbers, nicknames, relatives' names, pets, schools, workplaces, or meaningful events for the account owner. Such facts can appear in public profiles, social media posts, emails, customer records, or prior breaches.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to store and verify passwords securely against offline guessing, distinguish password hashing from decryptable encryption, choose among Argon2id/bcrypt/scrypt/PBKDF2, use salts, tune cost, and upgrade hashes. Yet a strong KDF only makes **each guess** consume more resources; it does not transform a password guessable within the first few tries into an unpredictable secret.

This lesson belongs to the **Entropy** chapter, focusing on the relationship between personal information, password uncertainty, and threat models when an adversary may know part of the user's context.

After this lesson, you can:

- Identify types of personal information that commonly make passwords predictable early.
- Distinguish theoretical entropy from real-world unpredictability when an adversary already has data about the account owner.
- Analyze risks from public data, password reuse, modification rules, and database leaks.
- Recommend ways to choose unpredictable passwords and how systems can check passwords without collecting unnecessary personal data.

## 2. Entropy Is Not Synonymous with Length or Character-Class Count

In information theory, entropy describes the uncertainty of a random variable. If a password is chosen **independently, randomly, and uniformly** from a set of `N` possibilities, the entropy of choosing the password is:

\[
H = \log_2 N \quad \text{(bits)}
\]

For example, a four-digit code generated uniformly has `10^4` possibilities, corresponding to about `13.3` bits under the model above. If five words are drawn independently and uniformly from a 7,776-word list, the possibility set has `7776^5` elements, corresponding to about `64.6` bits. **These results hold only under the random generation assumption**; a phrase chosen by a human from familiar words does not inherently possess that entropy.

For human-chosen passwords, the distribution is non-uniform: certain words, names, years, and character patterns appear far more frequently than other strings. Adversaries will try high-probability candidates first. Thus, you cannot reliably calculate the entropy of a self-chosen password merely by "length times character-type count" or by counting `@`, `!`, and uppercase letters.

### Conditional Entropy When the Adversary Knows Personal Information

Let `P` be the password and `A` be auxiliary information known to the adversary, such as a name, birth date, or old password from a breach. The idea can be expressed as:

\[
H(P\mid A) \leq H(P)
\]

That is, **knowing additional information does not increase the average conditional entropy** of the password. If the password is built from that information, the candidate set an adversary needs to prioritize can shrink substantially. Still, Shannon entropy does not directly state the optimal number of guesses to find a specific password; when evaluating guessing attacks, you must also examine **trial order, probability of the password falling in early guesses, and the adversary's budget**.

Illustrative examples with hypothetical facts:

| Password Creation Pattern | Why It Looks Strong? | Why Is It Risky? |
| --- | --- | --- |
| `Linh2001!` | Has uppercase, lowercase, digits, and special character. | If `Linh` is the first name and `2001` is the birth year, the components are not random to someone who knows the account owner. |
| `CunNho2026@` | Has many characters and a symbol. | If `CunNho` is a public pet name, the remaining secret is usually just a patterned variant. |
| `CongTyX#2026` | Longer than simple passwords. | Organization name and current year can be easily inferred from work profiles. |
| `Linh2001!!` | Adds another `!` compared to the first example. | Adding punctuation by a familiar pattern does not add uncertainty equivalent to a genuinely randomly chosen character. |
| String generated randomly by a password manager | May be hard to remember or less "meaningful." | Not tied to facts about the account owner; unpredictability relies on the random generator and choice space size. |

The strings in the table are purely **hypothetical examples** and should never be used as real passwords.

## 3. Types of Personal Information Easily Exploited

| Data Category | Examples of Sources an Adversary May Know | Risk When Used in Passwords |
| --- | --- | --- |
| **Identifiers** | First name, last name, nickname, email, username. | Available in login forms or public profiles; easily combined with digits and symbols. |
| **Time milestones** | Birth date, birth year, wedding date, graduation date, founding year. | Few familiar representation formats; if the event date leaks, this factor loses uncertainty. |
| **Relationships** | Names of relatives, partner, children, friends, pets. | May appear in photos, name tags, or posts; acquaintances hold a special advantage. |
| **Places and organizations** | School, company, sports team, hometown. | Inferable from corporate emails, resumes, job profiles, and activity history. |
| **Contact info** | Phone number, address, license plate, or part of an ID number. | May leak via directories, documents, transactions, or previously breached datasets. |
| **Interests and events** | Favorite singer, character, football club, travel trip. | Adversaries can draw from trails the account owner regularly shares. |
| **Old passwords and edit rules** | Swapping service name, updating year, incrementing trailing digits, adding `!`. | A previously leaked password can help infer subsequent passwords. |

The key point is that **user context can become input to a password-guessing model**. Information that is not itself secret (such as a company name) can still reduce unpredictability when used as a primary component of a password.

For Vietnamese users, stripping diacritics, capitalizing the first letter, substituting nicknames, adding lunar/solar years, or using abbreviations remain predictable rules if derived from known information. Transformations like `a` → `@`, `o` → `0`, appending `123`, or appending `!` at the end are common habits and should not be treated as reliable sources of randomness.

## 4. Threat Model: Same Password, Different Adversaries

When evaluating a password, you must identify **what the adversary knows**. Not everyone holds the same information set.

| Adversary | Potentially Available Data | Impact on Evaluation |
| --- | --- | --- |
| Stranger without account knowledge | Common password lists, password-creation trends. | Prioritizes the most common patterns. |
| Someone knowing login identifiers | Username, email, organization name, profile info. | Passwords containing identifiers or organization details become easier to prioritize. |
| Someone who viewed public profiles | Anniversaries, pets, workplace, relationships, and hobbies. | "Personalized" variants may appear early in the guessing order. |
| Acquaintance or attacker with leaked data | More private details, old passwords, habitual phrasing. | Ability to infer modification rules increases; changing just a few characters may not suffice. |
| Attacker who obtained the password hash table | Hashes, salts, algorithms, cost parameters, and possibly emails/names. | Can test offline without sending login requests; accompanying metadata helps prioritize candidates. |

In **online guessing**, the adversary is constrained by endpoints, rate limits, detection capabilities, and MFA. In **offline guessing**, after obtaining hashes, the adversary can test on private hardware without generating failed-login logs on the victim system. A password based on a birth date or pet name remains at risk of early discovery even when the hash is protected by a good algorithm.

```mermaid
flowchart TD
    A["Public info, leaked data, personal knowledge"] --> B["Predict high-probability password templates"]
    C["Hashes and salts leaked from database"] --> D["Check candidates on adversary hardware"]
    B --> D
    D --> E{"Does a candidate match?"}
    E -- "Not yet" --> B
    E -- "Yes" --> F["Password may have been discovered"]
    F --> G["Risk of account takeover or trying at other services"]
```

The diagram illustrates the nature of the risk, not a procedure to practice on real accounts. Salts prevent different hashes from being tested together with a single precomputed result, yet **do not conceal personal information** used to build the password. When a user picks a predictable password, raising the cost per attempt only raises the price of each trial without eliminating early-guess likelihood.

### Example: Two Accounts Both Using Argon2id

Suppose both A and B are stored using Argon2id with unique random salts and properly configured parameters:

- **A** sets a password using their name, birth year, and `!`. Someone with sufficient information about A can immediately think of this pattern type.
- **B** uses a long, unique password generated by a password manager with a cryptographic random generator. The password is unrelated to facts about B.

Argon2id forces the adversary to pay the cost for every candidate in **both** cases. Yet for A, certain candidates are likely to be tested early; for B, knowing their name, birth year, or email does not directly help predict the random string. This is why password choice and password hash storage must be combined, rather than treated as alternatives.

## 5. Evaluating Unpredictability Without Creating a False Sense of Security

A good password evaluator must inspect **predictable patterns**, not merely check for uppercase/digits/special characters. For example, a password combining two common words, a username, and a birth year can pass a simple character filter while remaining easily guessable.

In registration/password-change systems, you can combine:

1. **Block common passwords or ones present in breach data** using properly updated blocklists and privacy-preserving lookup mechanisms if using external services.
2. **Detect obvious overlap with existing account identifiers** (e.g., username or the local part of an email used for login), while avoiding false rejections based on overly short substrings.
3. **Use a pattern-based guessability estimator** as a supporting signal, without treating scores or estimated bits as a guarantee against every adversary model.
4. **Encourage long, unique passwords**, allow pasting from password managers, and provide MFA to limit damage if a password leaks.
5. **Do not collect extra birth dates, relatives' names, phone numbers, or private data** solely to check whether they appear in passwords. Bounded checks can use minimal data the service is already authorized to handle.

Substring checks also have limits: passwords may contain abbreviated, unaccented, nickname-encoded, or mutated personal info that checkers miss. Conversely, a random string might accidentally share a few characters with a username. Hence, do not build enforcement or scoring systems making excessive assumptions about users' private lives.

### Why Not Simply Increase "Complexity" Requirements?

Compare two ways of creating passwords:

- A user thinks of a pet's name, adds a year and a special symbol to satisfy policy.
- A password manager randomly picks a sufficiently long string, unique to the service.

The first may satisfy letter/digit/symbol conditions yet still depends on public info. The second makes knowing who the account owner is **far less helpful in predicting the string**. Sound policies should value unpredictability, length, uniqueness, and entry experience over easily imitated transformation rules.

## 6. Choosing Passwords Independent of Personal Information

### Random Passwords via a Password Manager

For ordinary accounts, a password manager can create and store a **random, long, distinct password for each service**. Users do not need to embed a memorable personal fact into the password.

Python example solely to illustrate generating a random string with the standard library:

```python
import secrets

# Generate 24 bytes from CSPRNG and encode as URL-safe string.
# Uncertainty of the random source is 24 * 8 = 192 bits
# if the CSPRNG operates properly.
generated_password = secrets.token_urlsafe(24)

# Store in a password manager through a secure mechanism.
# Never put generated_password in logs, analytics, or URLs.
```

Unpredictability in the example stems from **24 random bytes**, not from how many symbols or uppercase letters the final string happens to have. Real-world programs must also check target system length limits and handle secrets securely in memory, UI, and transit.

### Passphrases with Randomly Chosen Words

If a user needs to **memorize** a password manager's master password, consider a passphrase of multiple words **chosen randomly and independently** from a sufficiently large list. Picking relatives' names, place names, and a favorite poem line yourself and joining them is not equivalent to random draws from a list.

Illustrative example: uniformly choosing five words from a 7,776-word list creates `7776^5` possibilities, about `64.6` bits under the random selection model. The number changes if word count, list, or selection method changes; it does not apply to self-invented phrases. With passphrases, prioritize length and unpredictable generation; use a vetted generation method and avoid famous sentences, song lyrics, or phrases tied to personal profiles.

### Habits to Avoid

- Using birth dates, relatives' names, company names, or phone numbers as core components.
- Using the same password across services or only changing the suffix by service name/year.
- Using adjacent keyboard runs, repeated patterns, or predictable character substitutions to "meet complexity."
- Relying on answers to security questions based on personal info as a trustworthy authentication layer.
- Pasting or sending passwords to ask others, chatbots, or online tools to score entropy.

If a password based on personal info has been used in multiple places, changing a few characters is usually insufficient. Create a **new, random, unique password** for each service and change passwords known or reasonably suspected to have leaked.

## 7. Connection to Salt, KDFs, and Password Lifecycle

Defense layers solve different problems:

| Control | Primary Risk Reduced | Limitations |
|---|---|---|
| Random, unique passwords | Hard to infer from personal facts; limits reuse when another service leaks. | Requires secure storage and recovery, usually via a password manager. |
| Unique random salt per hash | Prevents identical hashes for the same password and impedes shared precomputed tables. | Does not stop guessing an easily guessable password on a specific account. |
| Argon2id, scrypt, bcrypt, PBKDF2 with suitable parameters | Raises the cost of **each** offline attempt. | Does not guarantee a predictable password won't be found; raising cost also consumes server resources. |
| Pepper kept outside the database | Can add a barrier if hashes leak while pepper stays protected. | Key management and rotation complexity; does not replace KDFs or salts. |
| Rate limits, anomaly detection | Restricts online guessing through login endpoints. | Does not apply directly to offline trials against stolen hashes. |
| MFA and secure sessions | Reduces account takeover solely from a compromised password. | Does not prevent the password itself from being guessed; depends on MFA method and recovery flow. |

For a password hash storage system, an appropriate workflow is:

```mermaid
flowchart TD
    A["Registration / password change"] --> B["Check weak, leaked, and overly predictable patterns"]
    B --> C["Password KDF with unique random salt, calibrated cost"]
    C --> D["Store hash format with algorithm, parameters, salt"]
    D --> E["Login: verify against user-entered password"]
    E --> F{"Verify valid and policy allows?"}
    F -- "No" --> G["Generic error, security logging, attempt throttling"]
    F -- "Yes" --> H["Check if hash upgrade needed"]
    H --> I["Conditionally update hash if needed"]
    I --> J["MFA / risk check before issuing session"]
```

When KDF configuration changes, the system can verify the old hash and **rehash after the user enters the correct password**; you cannot extract the original password directly from an old hash to convert it. If an account's password is suspected compromised, merely raising cost or rotating salt for the same password does not remove the chance an attacker already knows it: a password reset flow and active session review are needed.

To avoid leaking unnecessary personal info, password policies should process only minimal data, use general guidance messages, and **never write passwords or password-check values to logs**. Never send plaintext passwords to external services without an evaluated privacy-preserving design.

## 8. Practical Case Evaluation

**Case 1 — Password meets "all character types."** A hypothetical user named Linh, born in 2001, sets `Linh2001!@#`. A checker that only counts character classes gives a very high score.

**Analysis:** multiple components are inferable from personal info plus a trailing punctuation template. Prioritize random passwords or randomly generated passphrases, and review pattern-based evaluators.

**Case 2 — Company suffers a database leak.** Hashes use Argon2id and unique salts, yet many users set passwords combining the company name and current year.

**Analysis:** the system raised guessing cost via the KDF, yet predictable patterns can still sit early in candidate sets. Respond to the leak according to risk severity, require password resets where needed, monitor anomalous logins, and support MFA. Simply "rehashing the same password" is insufficient when passwords may already have been guessed.

**Case 3 — Excessive personal-info checking.** An application asks users to submit birth date, relatives' names, and pet names solely to reject passwords containing those items.

**Analysis:** this mechanism creates new personal data and increases security/privacy risk. Use weak/breached password lists, appropriate pattern evaluators, and minimal identifier data already held, rather than collecting extra private details.

**Case 4 — Changing only trailing digits each year.** A password leaked from an older service, while the current password only changed the app name and year.

**Analysis:** an adversary can learn the personal rule from the old password. The safe action is setting a new, random password unique to the service; changing passwords wherever reused, checking for session hijack, and enabling MFA if available.

### Design and User-Guidance Checklist

- [ ] Do not equate length/character-type count with real entropy of self-chosen passwords.
- [ ] Explain why names, birth dates, pets, schools, and public data increase predictability.
- [ ] Encourage password managers and long, random, per-account unique passwords.
- [ ] Check for weak or leaked passwords; do not collect new sensitive personal data just to score passwords.
- [ ] Use a dedicated KDF with unique salts and reasonable cost; maintain a hash upgrade plan.
- [ ] Protect online login with rate limits, MFA, monitoring, and session management.
- [ ] Never store, send, analyze, or log plaintext passwords beyond necessary authentication scope.
- [ ] Prepare password-change and session-revocation workflows if credential data leaks.

## 9. Summary

Personal information makes passwords **easy to prioritize in guessing trials** once an adversary knows who owns the account. Theoretical entropy of a randomly selected string differs from the guess resistance of a string created by human habit; substituting characters, adding a year, or adding special punctuation does not automatically supply equivalent uncertainty. Sound defense generates random, long, unique passwords, pairs them with storage via a password KDF with proper salts and parameters, and protects both the login flow and user privacy.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — guidance on password policies, weak password checks, and login security.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, peppers, password KDFs, and hash upgrades.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — selection and protection of authentication secrets.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing](https://www.rfc-editor.org/rfc/rfc9106) — technical basis of Argon2.
