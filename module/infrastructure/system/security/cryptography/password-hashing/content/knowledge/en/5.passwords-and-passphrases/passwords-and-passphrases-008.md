# Avoiding counterproductive rules

## 1. The problem: password policies can reduce security

In the **Passwords and passphrases** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, we need to know how to create, store, and verify passwords securely against offline guessing; distinguish password hashing from encryption; select Argon2id, bcrypt, scrypt, or PBKDF2; use salts, tune costs, upgrade hashes, and protect the login flow. Yet even when the storage layer is implemented properly, **poorly designed password-creation policies can still drive users toward predictable or reused secrets**.

A counterproductive policy typically has two traits: it adds friction for users while **failing to meaningfully raise the attacker's cost**. For instance, forcing password changes every 30 days leads many people to increment a month suffix; requiring uppercase, lowercase, digits, and special characters leads to patterns like `Matkhau2026!`; banning password paste makes password managers harder to use.

This lesson targets three capabilities:

1. Identify rules that push users toward guessable passwords, hurt usability, or introduce flaws during verification.
2. Replace superficial rules with controls effective against **online guessing**, **offline cracking**, and **breached passwords**.
3. Define and test a password/passphrase policy that operates cleanly alongside secure password hashing.

**Core principle:** Evaluate every rule by its real impact on **guessability, reuse rates, password-manager compatibility, login behavior, and operational cost**. Passing a regular expression does not prove a password is hard to guess.

## 2. Understand the threat model before writing rules

| Scenario | What the attacker can do | Directly useful controls |
| --- | --- | --- |
| **Online** password guessing via API | Submits many attempts to the login system | Multi-signal throttling, anomaly detection, MFA/passkeys, generic responses |
| **Offline** password guessing with hash DB | Tests candidates on own hardware; bypasses API | Unpredictable passwords, random salts, dedicated KDF with proper cost, pepper if well managed |
| **Credential stuffing** | Uses username/password pairs leaked from other services | Unique passwords per service, breached-password checks, MFA/passkeys, abuse detection |
| **Phishing** or malware | Directly captures passwords or login sessions | Phishing-resistant authentication where feasible, session management, user education, device controls |
| **Denial of service** targeting login | Floods requests to exhaust KDF CPU/RAM, or deliberately locks out other users | Verification load caps, queues/worker pools, soft lockout policies, reasonable recovery |

A strong password hash **does not** compensate for phished or reused passwords. Similarly, CAPTCHAs or rate limiting **do not** stop offline guessing once an attacker holds a copy of the hashes.

This distinction helps avoid rules created solely to look strict. Every rule must answer: **which attack branch does it reduce the success probability of, and what cost does it impose on users?**

## 3. Rules that commonly backfire

### 3.1. Requiring all character classes

**Common rule:** "Passwords must include at least one uppercase letter, one lowercase letter, one digit, and one special character."

**Why can it backfire?** Users typically comply using a predictable template: capitalizing the first letter, substituting a couple of letters with digits, and appending the current year and `!`. Cracking tools prioritize these exact mangling rules. Meanwhile, a long randomly generated passphrase made solely of words and spaces may be rejected despite a sound generation method.

**Alternative:**

- Prioritize **adequate length**, **unique** passwords, and **rejecting common, breached, or account-context-predictable choices**.
- Allow diverse characters without forcing users to include every class.
- Encourage password managers to generate random passwords or randomly chosen word-list passphrases.
- If displaying strength feedback, use guessability estimators that account for common patterns rather than scoring purely by character-class count.

For example, `MatKhau2026!` passes many regexes yet follows a predictable template. Conversely, a long string of characters drawn **uniformly by a CSPRNG** can be hard to guess even without `!`. You cannot infer entropy of a self-chosen password from its surface appearance alone.

### 3.2. Forcing periodic rotation without risk signals

**Common rule:** "Every account must change its password every 30, 60, or 90 days."

**Why can it backfire?** Faced with frequent forced rotations, users tend to pick a base password and increment trailing numbers, write passwords down insecurely, or reuse secrets across systems. Passwords like `...01!`, `...02!`, `...03!` do not produce independent unpredictable secrets once the pattern is clear.

**Alternative:** Require password changes **when there is evidence or suspicion of compromise**, account takeover, recovery requests, or genuine risk-policy triggers. Support secure recovery, proper session revocation, and MFA. Environments with specific regulatory or contractual mandates must still comply, while documenting rationale and mitigations.

Do not confuse **upgrading Argon2id cost** with **forcing users to change passwords**. Hashes can be upgraded when users log in successfully (verify old hash, then rehash the submitted password); raising cost does not inherently require users to pick a new password.

### 3.3. Banning password pasting or blocking password managers

**Common rule:** Disabling paste in password fields, blocking autofill, or requiring manual typing.

**Why can it backfire?** It discourages users from adopting long, random, unique strings generated by password managers. Users fall back to memorable passwords reused across services. It also degrades accessibility for users who rely on assistive tools.

**Alternative:** Allow paste, autofill, password managers, and accessibility tools. Use appropriate autocomplete attributes in the UI, such as `current-password` for login and `new-password` for creation/change. Provide an intentional show/hide toggle so users can verify input on trusted devices. Protect passwords with TLS and never record contents in logs or analytics.

### 3.4. Overly low length limits or silent truncation

**Common rule:** "Maximum 12 or 16 characters," or the UI accepts long strings while the server uses only the prefix.

**Why can it backfire?** Low ceilings prevent long passphrases and manager-generated passwords. **Silent truncation** can cause two distinct strings to verify as the same password, creating dangerous surprises on password change or login.

**Alternative:** Accept sufficiently long passwords, at least **64 characters** as widely recommended by security guidance, while setting a higher or suitable technical ceiling to prevent oversized payloads from causing overload. If the hard limit is exceeded, reject explicitly **before hashing** rather than truncating. Clearly distinguish **Unicode characters** from **UTF-8 bytes**.

Take special note when maintaining **bcrypt**: many historical implementations process only the **first 72 bytes** of a password. Do not feed long passwords into bcrypt and assume the full string is verified. Inspect library behavior, establish a transparent compatibility policy, and plan migration of legacy hashes to Argon2id or a suitable alternative upon successful login. Some libraries reject overly long passwords rather than silently truncating; never assume identical behavior across versions.

### 3.5. Banning spaces, Unicode, or auto-mutating passwords

**Common rule:** "Passwords may contain only ASCII letters and digits"; auto-calling `trim()`, lowercasing, or stripping diacritics before hashing.

**Why can it backfire?** Banning spaces hampers passphrases; excluding Unicode creates unnecessary barriers for multilingual users. Silently calling `trim()` makes `"bi mat"` and `"bi mat "` identical, violating user expectations when entering an exact secret.

**Alternative:**

- Allow spaces and Unicode characters when the pipeline handles them consistently.
- Never automatically change letter case, strip diacritics, remove spaces, or truncate passwords.
- If applying **Unicode normalization** per policy/standard (such as NFC), run it **consistently across registration, login, and password change**, test behavior thoroughly, and avoid arbitrary changes that break legacy hashes.
- Define counting rules clearly by characters/code points or bytes, and communicate limits transparently.

For live services with existing users, changing input normalization can prevent old passwords from verifying. Compatibility testing and a migration plan are needed, not a one-line string tweak.

### 3.6. Permanent hard lockouts after a few wrong attempts

**Common rule:** "Three failed attempts lock the account indefinitely."

**Why can it backfire?** Attackers can deliberately submit wrong passwords for many users to lock them out. Attempt limits are necessary, yet **hard lockouts without recovery mechanisms** turn a password-guessing threat into a denial-of-service vector.

**Alternative:** Apply rate limiting/throttling by account alongside other signals, increase backoff delays or risk-based challenges, detect distributed abuse, and provide a secure recovery flow. Avoid relying solely on IP address or one global threshold for all cases. Responses must also avoid revealing whether an account exists.

### 3.7. Banning all dictionary words, or enforcing "completely different passwords" with superficial tricks

**Common rule:** Blocking any password containing a dictionary word; rejecting a new password if any substring overlaps the old password; requiring at least three changed characters per rotation.

**Why can it backfire?** Many strong passphrases are built by **randomly drawing words from a list**. Blocking individual words accidentally rejects these passphrases. Conversely, "change three characters" rules are easily bypassed by tweaking a suffix without meaningfully raising unpredictability.

**Alternative:** Check the **entire password** against common/breached lists or guessability from account metadata. Some evaluators can assess structural patterns and contextual details. Avoid filters that ban any meaningful word inside a passphrase. If password history is required, define its genuine anti-reuse purpose and implement it through secure verification without storing plaintext.

### 3.8. Error messages and side channels leaking account information

**Common rule:** Failed login returns "email does not exist" on one branch and "wrong password" on another; password reset returns visibly distinct states when a user does not exist.

**Why can it backfire?** Even with a solid password policy, attackers can **enumerate valid accounts** and focus guessing attacks on them. Generic error messages must also be paired with timing-difference controls and attempt throttling.

**Alternative:** Keep external UI messages minimal and non-disclosing. For password verification, use a KDF library with safe verification APIs; consider verifying against a precomputed dummy hash on the non-existent-account branch to reduce timing discrepancies. Log security events internally without recording passwords or full hashes.

## 4. Comparison table: legacy rules vs. better policies

| Problematic policy | Common consequence | Better approach |
| --- | --- | --- |
| Require uppercase, lowercase, digits, symbols | Predictable mangling patterns; excludes useful passphrases | Adequate length, common/breached blocklist, random generation, manager support |
| Force rotation every 30–90 days | Incrementing suffixes, reuse, insecure written notes | Rotate on suspected or confirmed compromise with proper recovery |
| Maximum 12 characters | Blocks long passwords and passphrases | Support large lengths, reasonable resource limits, explicit errors |
| Silent password truncation | Multiple strings verify identically | Process in full or reject explicitly before hashing |
| Ban paste and autofill | Users pick memorable/reused passwords | Allow password managers, paste, and autofill |
| Ban spaces and Unicode | Restricts passphrases and causes localization bugs | Accept diverse inputs with consistent normalization rules |
| Permanent lockout after few failures | Exploitable for mass account lockouts | Risk-based throttling, soft blocks, and secure recovery |
| Rate "strong" by having all four character classes | Misjudges guessability | Evaluate against common passwords, patterns, and generation source |
| Use raw SHA-256 or encryption to store passwords | Fast cracking or decryption-key exposure risk | Dedicated KDF, unique salts, benchmarked cost |

A modern policy can remove many superficial hurdles while **being stricter on real security**, because it increases unpredictability, reduces reuse, and applies targeted controls per attack vector.

## 5. Sample policy proposal for a new service

This is a **design template to adapt to applicable standards and system context**, not an immutable set of numbers for every organization.

### 5.1. Input and user experience

1. Require minimum length by authentication model: for example, use **15 characters** as a design baseline for password-only login, with an appropriate policy when passwords are one factor in MFA. Consult the current NIST SP 800-63B edition and organizational requirements before finalizing.
2. Accept **at least 64 characters**; set a technical ceiling compatible with libraries and resources to block oversized inputs. Never silently truncate.
3. Allow spaces, Unicode, and printable characters where supported by the pipeline; define consistent encoding/normalization rules. Never auto-`trim()` or lowercase.
4. Do not require combining character classes or tricks like appending `!` and digits.
5. Allow paste, autofill, password managers, accessibility tools, and a controlled show/hide toggle.
6. Check the **full password** against common/breached lists and predictable account- or service-specific values. Handle checks so passwords never leak to logs, analytics, or external lookup providers.
7. Do not force periodic rotation purely due to elapsed time; require changes upon suspected exposure or clear risk triggers.

### 5.2. Server-side processing

- On registration and password change: validate policy on the **server**, generate a **unique random salt**, run a reputable KDF (typically evaluating Argon2id for new systems), and store the full hash string plus metadata; never store plaintext.
- On login: verify with the algorithm and parameters matching the stored hash, return a generic error on mismatch, throttle online attempts, manage sessions, and enforce MFA where appropriate.
- When changing algorithm/cost: **rehash after successful verification** or after password reset, updating conditionally to avoid overwriting concurrent changes. Maintain legacy hash verification during transition.
- Under heavy load: benchmark the KDF, monitor verification p95/p99 latency, active concurrent tasks, CPU/RAM, and enforce concurrency caps to mitigate DoS.
- When logging: store only necessary event codes/metrics; never log passwords, full hashes, reset tokens, or peppers.

### 5.3. Sample UI copy

**Restrictive message:**

> Password must contain one uppercase letter, one lowercase letter, one digit, and one special character; maximum 12 characters; pasting is disabled.

**More actionable message:**

> Use a long, unique password for this account. You can use a password manager or a randomly generated passphrase. We allow pasting passwords and do not require every character type. Passwords that are too common or have appeared in data breaches will not be accepted.

When rejecting a password, explain **the security reason at an appropriate level**, such as "This password is too common; please choose another password or use a password manager," avoiding echoing the password in messages or logs.

## 6. Example integrating policy validation and password hashing

### 6.1. Processing flow

```mermaid
flowchart TD
    A["User creates or changes password"] --> B["Server-side input validation"]
    B --> C{"Valid length, size, and format?"}
    C -- "No" --> D["Report clear requirement; never echo password"]
    C -- "Yes" --> E["Check common/breached list and context"]
    E --> F{"Predictable or breached?"}
    F -- "Yes" --> G["Reject and suggest choosing another password"]
    F -- "No" --> H["Hash with KDF and unique random salt"]
    H --> I["Store standard hash string; never store plaintext"]
```

Next, the login flow must verify password hashes with the corresponding library, enforce attempt limits, and issue sessions only when all authentication conditions pass.

### 6.2. Pseudocode illustrating safe rules

The pseudocode below outlines **policy steps**, not a production endpoint. Breached-password checking requires a component with current data and dedicated protections; `breachChecker` represents that component rather than a built-in function.

```text
function validateNewPassword(password, accountContext):
    require password is a string

    # Reference thresholds; adjust per auth model and applicable standards.
    minimumCharacters = 15
    acceptedMaxCharacters = 128
    acceptedMaxUtf8Bytes = 1024

    # Preserve user-entered string; apply only one consistent
    # Unicode normalization policy if designed into the system.
    canonical = applyDocumentedUnicodePolicy(password)

    if countUnicodeCodePoints(canonical) < minimumCharacters:
        return reject("Password needs to be longer")

    if countUnicodeCodePoints(canonical) > acceptedMaxCharacters:
        return reject("Password exceeds character limit")

    if utf8ByteLength(canonical) > acceptedMaxUtf8Bytes:
        return reject("Password exceeds processing limit")

    # Check whole password; do not ban every individual word in passphrases.
    if breachChecker.isKnownCompromised(canonical):
        return reject("Password has appeared in leaked data")

    if contextAwareGuessChecker.isTooPredictable(canonical, accountContext):
        return reject("Password is too easy to guess from account information")

    return accept(canonical)
```

**Points of caution:** `applyDocumentedUnicodePolicy` must be identical during password creation and verification. Software must never auto-shorten or drop input data. `contextAwareGuessChecker` must not become an overly aggressive rule blocking passphrases with ordinary words; test against both random passwords and randomly chosen passphrases.

If implemented in a language where UTF-16 code units, Unicode code points, and UTF-8 bytes differ, both UI and server must agree on measurement. Bound request size early so KDF workers never receive abnormal payloads. During migration from legacy systems, preserve verification of old passwords under the exact rules active when those hashes were created, then upgrade safely.

### 6.3. A real-world scenario

A product team wants to fix three legacy rules: **12-character maximum**, **mandatory special character**, and **60-day rotation**. They also use bcrypt for legacy accounts.

A responsible transition plan:

1. Audit current input handling, especially potential 72-**byte** truncation and Unicode consistency.
2. Design the new policy accepting long passwords, spaces, and paste/autofill; replace the special-character mandate with common/breached-password checks.
3. Test on a sample set of accounts, including existing bcrypt hashes; ensure old passwords still verify while new passwords use the current KDF config.
4. Upon successful verification of a legacy password, rehash under the new policy and save safely; never guess or convert old bcrypt hashes without the plaintext password.
5. Remove the 60-day rotation mandate if no policy/risk justification remains; continue forcing changes on evidence of breach or incident.
6. Monitor registration/password-change completion rates, common-password rejection rates, verification latency, KDF load, login failures, and abuse signals.

A successful policy change must yield **safer behavior**, reduce weak/reused passwords, and preserve verification reliability—not merely lower the rate of user error messages.

## 7. Testing to catch counterproductive rules

| Case | Expected outcome |
| --- | --- |
| Long randomly generated passphrase containing only words and spaces | Not rejected solely for lacking digits or special characters |
| Random manager-generated password longer than 64 characters | Accepted within published technical limits; never truncated |
| Common password containing all four character classes | Rejected if on blocklist or judged predictable |
| Password with leading/trailing spaces | Handled strictly per published policy; never silently `trim()`med |
| Non-ASCII Unicode characters | Handled consistently across registration, verification, and password change |
| Password paste and autofill | Works on registration, login, and password-change UIs |
| Input exceeding technical limit | Clear error returned; no truncation, no memory exhaustion |
| Two strings differing only after byte 72 tested on legacy bcrypt | Library-specific behavior identified; safe migration path exists |
| Multiple failed login attempts | Throttling and abuse controls engage; legitimate users have a recovery path |
| Non-existent account vs. wrong password | Responses do not unnecessarily disclose account existence |
| Legacy hash, valid login | Verifies under legacy algorithm; rehashed and conditionally updated when appropriate |
| Legacy hash, invalid login | No session issued, no rehash performed |
| Suspected password compromise | Password change, session revocation, and monitoring procedures exist |
| Logs/telemetry after validation failure | Contain no plaintext passwords, full hashes, tokens, or peppers |

Do not write tests that merely confirm a new regex accepts arbitrary strings. Test **the entire path from UI through API to hash/verify**, because rules can be enforced inconsistently across frontend, backend, KDF library, and storage.

## 8. Operations: measuring the outcome of policy changes

When revising password rules, measure these aggregate metrics **without collecting password contents**:

- Registration, password change, and password reset completion rates.
- Rejection rates for being too short, exceeding limits, appearing in breach sets, or being predictable.
- Retry counts during password creation, especially among password-manager and passphrase users.
- Anomalous failed-login rates, throttling triggers, and credential-stuffing signals.
- p95/p99 hash verification latency, CPU/RAM usage, and KDF task queue depth.
- Share of accounts still on legacy hashes and rate of successful post-login upgrades.

**Do not** treat a drop in registration errors as sole proof of improved security. For instance, removing all common-password checks lowers error rates while leaving accounts exposed to credential stuffing. Evaluate **usability, weak/breached password rates, login abuse, and system performance** together.

When changing length or normalization rules, catalog compatibility cases with legacy hashes, test in staging-like environments, and monitor login issues. If rolling out a new policy alongside higher KDF cost, cap concurrent verifications to avoid bottlenecks or DoS exposure.

## 9. Case-study exercises and suggested solutions

### Exercise 1 — Which policy to choose?

**Scenario:** Two policies are proposed:

- A: Passwords 8–12 characters, must contain all four character classes, rotate every 30 days.
- B: Allow long passwords/passphrases, block common and breached passwords, support password managers, rotate on risk triggers, store with a dedicated KDF.

**Suggested solution:** B offers far stronger mechanisms targeting unpredictability, avoiding reuse, and secure storage. A encourages predictable variants and blocks long passphrases. Still, B must clearly specify minimum length, resource limits, blocklist checks, rate limiting, sessions, and KDF benchmarks.

### Exercise 2 — Is a string "passing the regex" strong enough?

**Scenario:** `CongTy2026!` satisfies uppercase/lowercase/digit/special-character rules.

**Suggested solution:** Strength cannot be concluded from regex compliance. Its structure is easy to deduce if an attacker knows the company name and year. Evaluation must consider account data, common patterns, and breached lists. If blocked, suggest using a password manager or randomly chosen passphrase rather than changing `!` to `@` or adding another digit.

### Exercise 3 — Side effects of `trim()`

**Scenario:** A user creates `"cau noi toi nay "` with a trailing space. Frontend preserves it, registration backend calls `trim()`, and login backend does not `trim()`.

**Suggested solution:** The two flows are inconsistent: registration hashes one string while login tries to verify another. Unify input policy across paths, avoid silent mutations, and test spaces/Unicode. If legacy hashes were already affected by inconsistent handling, plan a controlled migration to prevent lockouts.

### Exercise 4 — Brute-force defense without self-inflicted DoS

**Scenario:** After three wrong logins, the system permanently locks the account. An attacker holds a list of valid emails.

**Suggested solution:** An attacker can deliberately lock out accounts en masse. Keep guessing controls, adding risk-based throttling, distributed abuse detection, origin controls, KDF load caps, and recovery paths. Error messages must not confirm valid account lists.

### Exercise 5 — Upgrading bcrypt and raising length

**Scenario:** A system wants to accept passphrases over 72 bytes while holding many legacy bcrypt hashes.

**Suggested solution:** Never assume the current bcrypt version verifies entire long strings. Test/audit library behavior, choose a new KDF supporting the target length, store algorithm identifiers, verify legacy hashes, and rehash from the user-entered password or account recovery. Never silently truncate new passwords to fit legacy bcrypt.

## 10. Policy review checklist and completion criteria

Before release, policy owners should verify:

- [ ] Every rule has a concrete security objective explained by the threat model.
- [ ] Character classes are not mandated just to satisfy a regex; long passwords and passphrases are supported.
- [ ] Common, breached, and context-predictable passwords are checked without arbitrarily banning all meaningful words.
- [ ] Paste, autofill, password managers, and accessibility tools are supported.
- [ ] Minimum length, maximum length, byte limits, and Unicode rules are explicitly defined; no silent truncation or mutation.
- [ ] Periodic password rotation is not forced without risk justification or compliance obligation.
- [ ] Online attempt limits, anti-enumeration, and appropriate session/MFA controls are in place.
- [ ] Passwords are stored using a dedicated KDF, unique salts, benchmarked cost, never plaintext or logged.
- [ ] A plan exists to verify and upgrade legacy hashes when changing algorithms or parameters.
- [ ] Tested end-to-end across frontend, API, verification library, and legacy data, plus incident procedures.

**Completion criteria:** You can explain **why** a rule backfires, propose lower-friction yet more secure alternatives, prove effectiveness via tests, and connect password policies to offline cracking resistance, Argon2id/bcrypt/scrypt/PBKDF2, salts, costs, rehashing, and login flow protections.

### Further reading

- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): guidance on passwords, length, character sets, blocklists, input support, and authentication handling. Verify the edition applicable to your organization before turning it into mandatory rules.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): online guessing defenses, password policy, and authentication management.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing with Argon2id, bcrypt, scrypt, PBKDF2, salts, peppers, and hash upgrades.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): designing secure password recovery and reset flows.
