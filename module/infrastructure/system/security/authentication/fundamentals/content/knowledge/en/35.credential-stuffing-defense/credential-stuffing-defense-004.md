# Dictionary attack — Password guessing attacks using dictionaries

> **Chapter:** Credential guessing defense  
> **Topic:** Dictionary attack  
> **Scope:** Lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module, covering identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson analyzes how attackers use password lists and mutation rules to guess credentials, distinguishes online dictionary attacks from offline cracking, and designs multi-layered defenses.

## 1. What is a dictionary attack?

A **dictionary attack** is a technique that tests candidate passwords drawn from lists of words, phrases, common patterns, or known data rather than trying every possible character string. Attackers typically start with common passwords, rule-based mutations, or terms associated with the target person or organization.

For example, a user sets a password based on a favorite sports team name plus the current year. An attacker can try common variants of that phrase. Across many accounts, an attacker can use a dictionary containing common passwords, uppercase/lowercase variations, digits, and appended characters.

Dictionary attacks can occur in two different contexts:

- **Online dictionary attack:** sends login attempts to the live service and receives success/failure responses. The service can apply rate limits, MFA, bot detection, and monitoring.
- **Offline dictionary attack:** the attacker has already obtained password hashes or a verifier database and tests password guesses on their own infrastructure. At that point, login-page rate limits can no longer protect stolen hashes; unique salts and resource-intensive password-hashing functions become the critical defense layer.

Dictionary attacks exploit users choosing passwords with predictable structures. They do not need to search the entire password space if a significant share of users rely on familiar patterns.

### Learning Objectives

After this lesson, learners can:

1. Explain dictionary attacks and how candidate password sets are constructed.
2. Distinguish dictionary attacks from brute force, password spraying, and credential stuffing.
3. Distinguish online attacks from offline cracking after password hash exposure.
4. Design password policies and breached-password blocklists to reduce guessable passwords.
5. Select appropriate password-hashing functions, salts, parameters, and peppers.
6. Apply rate limiting and abuse detection without creating account-lockout DoS.
7. Combine MFA, passkeys, and password managers to reduce password-guessing impact.
8. Build telemetry, incident response, and tests for dictionary attacks.

## 2. How do attackers build a password dictionary?

Wordlists can be compiled from many sources:
- lists of common passwords and default passwords;
- common phrases, quotes, sports team names, place names, or famous figures;
- passwords exposed in previous data breaches;
- words/phrases related to the organization, products, seasons, or events;
- patterns users frequently create, such as word + digits, name + year, or keyboard walks;
- rule-based mutations: substituting letters with digits, appending trailing characters, capitalizing the first character, or reversing order.

As an illustration, a weak password might be built from a memorable phrase plus a year or punctuation mark. Once a pattern is common, simply appending a character at the end does not make it significantly harder to guess.

Requiring users to add one uppercase letter, one digit, and one exclamation mark should not be treated as a sufficiently strong control. If everyone follows the same rule, attackers can apply that exact rule to expand their candidate list.

## 3. How does a dictionary attack differ from other credential guessing methods?

Techniques may share wordlists but differ in target distribution and data sources.

| Technique | How it works | Common indicators |
| --- | --- | --- |
| **Dictionary attack** | Tries candidate passwords from wordlists and mutations | Many candidates with common word/phrase structures. |
| **Brute force** | Tries combinations across a character space | Candidate count grows with length and character set. |
| **Password spraying** | Tries a few common passwords across many accounts | One password/candidate appears across many accounts within the same window. |
| **Credential stuffing** | Uses username/password pairs leaked from other services | Many real credential pairs replayed against the target service. |
| **Offline hash cracking** | Tests candidates locally to find passwords matching hashes | Generates no login requests against the victim system. |

An attack can combine multiple techniques. For example, an attacker may use a list of common passwords for spraying, then use leaked username/password pairs for stuffing. Therefore, telemetry should analyze account, IP/network, device, candidate patterns, and timing together.

## 4. Online dictionary attacks

In an online attack, each candidate is sent to a login endpoint or authentication protocol. The service can observe requests and enforce controls.

Risk depends on:
- how many attempts are allowed;
- latency and password-processing cost;
- the ability to distribute requests across proxies, botnets, or many devices;
- whether the endpoint leaks account existence;
- whether MFA is mandatory and properly implemented;
- whether the service detects password spraying/credential stuffing.

A limit based solely on IP address is usually insufficient. Many users may share a single NAT; attackers can also rotate IPs. Rate limits must be combined across account, network, device/session signals, and system-wide scope.

## 5. Offline dictionary attacks

Offline cracking typically begins when an attacker obtains password hashes from a database backup, application server, source repository, or leaked dump. The attacker can test candidates without interacting with the login service.

Difficulty depends on:
- actual password entropy and predictability;
- hash algorithm;
- unique per-password salt;
- parameters/work factor;
- pepper if used properly and stored separately;
- hardware speed the attacker can mobilize.

If a system stores plain `SHA-256(password)`, an attacker can test candidates very rapidly. Password hashing must be purpose-built to make every guess more expensive in CPU/RAM/time.

**Login-endpoint rate limits do not stop offline cracking** once an attacker has the hashes. Conversely, Argon2id does not stop an attacker from sending thousands of online requests if the endpoint lacks rate limiting. The two contexts require distinct defensive layers.

## 6. Why are patterned passwords easy to guess?

Users typically pick passwords to be memorable. Choices that look complex—such as a familiar word plus a year, special characters, or leetspeak substitutions—can still belong to very common patterns.

Causes:
- reusing one password across multiple services;
- using names, dates, sports teams, or personally related words;
- incrementing trailing numbers when passwords expire;
- following a common composition rule;
- using default passwords or failing to change initial passwords;
- choosing short passwords because long strings are hard to remember;
- not using a password manager or passkeys.

Length and unpredictability matter more than enforcing a formulaic mix of character types. A long, unique passphrase absent from common lists is usually harder to guess than a short string mutated by familiar rules.

## 7. Blocking common and breached passwords

When users create or change passwords, the system should check whether the password appears on lists of common, default, or breached passwords.

A breached-password check must:
- use reliable, up-to-date data sources;
- avoid sending plaintext passwords to third-party services without appropriate protective design;
- consider k-anonymity or privacy-preserving lookup methods when using external services;
- never store user-entered passwords in telemetry;
- clearly inform the user when a password is not accepted and suggest choosing a unique passphrase;
- define handling for false positives and temporary unavailability of the checking service.

Do not rely solely on checking a small hardcoded list of common passwords and assume dictionary attacks are blocked. Dictionary sources evolve over time and vary across languages, regions, and organizations.

### When to check?

- **Enrollment:** check the new password before storing the verifier.
- **Password change:** check the new password and avoid recent reuse per policy.
- **Recovery/reset:** enforce the same policy as enrollment.
- **Existing accounts:** weak passwords can be detected via safe checks after a user successfully authenticates, or via offline checks designed with data protection.

Plaintext passwords of all users cannot be checked by decrypting the database; password hashes are not designed to be reversed.

## 8. Password hashing: slowing offline guessing

Passwords must be stored as verifiers created by an appropriate password-hashing function—never in plaintext and never using a plain fast general-purpose hash.

Common choices:
- **Argon2id:** password hashing with a memory-hard design allowing tuning of memory, iterations, and parallelism.
- **scrypt:** memory-hard password-based key derivation.
- **bcrypt:** widely used password hashing with a cost factor; note input-length limits and implementation details.
- **PBKDF2:** password-based key derivation with an iteration count; may be needed in environments requiring compatibility or specific standards.

Choose based on current security recommendations, maintained libraries, and operational feasibility. Do not invent your own hashing algorithm.

### Salt

Every password verifier requires a unique, random salt. Salts do not need to be kept secret; they ensure the same password does not produce the same verifier across different accounts and make precomputed rainbow tables impractical to reuse.

### Work factor

Parameters must be benchmarked on production hardware:
- too low: attackers can test offline candidates faster;
- too high: legitimate logins consume excessive resources and can enable DoS;
- requires capacity planning, rate limiting, and lifecycle parameter upgrades.

Illustrative format example:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<derived-hash>
~~~

Parameters in the example are not default values suitable for every system. Benchmarks and policy determine actual parameters.

## 9. Pepper and protecting the password verifier database

A **pepper** is an additional secret that can be combined with password hashing to reduce offline cracking feasibility when only the database is exposed. The pepper must be stored separately from the password database, such as in a secret manager or HSM.

Keep in mind:
- a pepper does not replace a salt;
- a pepper does not replace a slow password-hashing function;
- if both the database and pepper are exposed together, the benefit drops sharply;
- rotation must be designed upfront because changing a pepper may require rehashing when users log in or reset passwords;
- never hardcode a pepper in source code or in the same database holding verifiers;
- access to the pepper requires least privilege and auditing.

A pepper can be an added defense layer, but it should not render the system unable to verify passwords when a secret manager is temporarily unavailable without a clear availability plan.

## 10. Password policies against dictionary attacks

A good policy should reduce guessable passwords while helping users create and manage credentials securely.

Recommendations:
- require sufficiently long passwords based on account type and risk;
- support passphrases and password managers;
- block common, default, and breached passwords;
- do not enforce rigid composition rules if they drive predictable patterns;
- do not force arbitrary periodic password rotation; rotate when there is evidence of compromise or policy requirement;
- allow paste and autofill;
- do not silently truncate passwords;
- clearly define Unicode normalization and byte limits;
- encourage unique passwords per service;
- prefer passkeys or phishing-resistant methods when possible.

Do not show overly specific password hints right inside login errors, as attackers can use that feedback to refine their dictionaries. Passphrase guidance should appear at enrollment/reset.

## 11. Rate limiting for online guessing

Rate limiting slows down attackers and protects verifiers from overload. There is no single threshold suited to every account, network, and credential type.

Controls that can be combined:
- per-account throttling;
- per-IP/network throttling;
- global capacity limits;
- progressive delay/cooldown;
- device/session risk signals;
- rate limits for OTP and recovery;
- limits on email/SMS/push sending;
- adaptive challenges or bot detection;
- alerts when one candidate appears across multiple accounts.

Avoid hard-locking an account after only a few wrong attempts. Attackers can intentionally submit wrong passwords to lock out a victim's account. Instead, use cooldowns, progressive delays, step-up, or support escalation depending on risk; always protect availability for legitimate users.

### Do not rely on IP alone

IPs can change due to VPNs, mobile carriers, or proxies; many users can share NAT. Combine multiple dimensions and tune for false positives. Do not treat device fingerprints as definitive identifiers or collect excessive data.

## 12. Detecting dictionary attack behavior

A single failed request is usually insufficient to conclude an attack. Patterns must be observed over time.

Signals can include:
- many password failures on the same account;
- many accounts probed within a short timeframe;
- high proportion of common candidates;
- many requests from one network or ASN;
- the same device/session signal appearing across many accounts;
- distributed IPs sharing similar request cadence or patterns;
- unusual user agents or automation patterns;
- successful login following a sequence of failed attempts;
- successful sign-in from a never-before-seen environment after credential stuffing/guessing.

Signals are not absolute proof. Legitimate users can forget passwords, use VPNs, or sign in from new devices. The risk engine must combine context, false-positive review, and appropriate step-up mechanisms.

## 13. User enumeration and error messages

Dictionary attacks often go hand in hand with account discovery. If an endpoint returns "account does not exist" differently from "wrong password", attackers can validate a username list before guessing passwords.

Defenses:
- generic public messages for nonexistent identifiers and invalid proofs;
- consistent response shapes/statuses where appropriate;
- avoid obvious timing gaps; dummy hash verification can be used for nonexistent accounts;
- rate-limit lookups and logins;
- do not expose disabled/locked status in public errors;
- retain detailed reason codes in internal audits;
- test recovery and password reset endpoints as well.

Identical timing across all branches cannot be guaranteed in distributed systems. The goal is to minimize easily exploitable signals and pair them with throttling and monitoring.

## 14. MFA, passkeys, and reducing dictionary attack impact

If an attacker guesses a password, MFA can stop them from completing login. However, protection depends on the method:

- **Passkey/WebAuthn:** phishing-resistant per RP ID/origin when properly implemented; private keys are never sent to the server.
- **Security key:** provides public-key authentication and can support user verification.
- **TOTP:** adds an authenticator code, though codes can be phished/relayed in real time.
- **SMS OTP:** carries SIM swap and phishing risks; should not be the sole option for high-risk accounts.
- **Push approval:** needs anti-push-fatigue controls, context display, and number matching where appropriate.

MFA does not render password policy unnecessary. Exposed passwords can still be reused on other services, bypass weak recovery, or attack systems without MFA enabled.

### Pre-authentication state

After a password matches, if MFA is still required, the server should create only a restricted pre-authentication state. Do not issue a full session before additional factors complete. Never trust a client-supplied `mfaCompleted=true` flag.

## 15. Password managers and passphrases

Password managers help users generate and store long, random, unique passwords for every service. This reduces reuse and makes dictionary attacks much harder to succeed.

UX design should:
- support autofill and paste;
- avoid breaking password managers with input quirks;
- avoid forcing users to memorize a single complex string;
- avoid automatically truncating or altering passwords;
- provide assured recovery flows;
- guide users to enable MFA/passkeys.

Long passphrases can be easier to remember, but users should still avoid famous quotes or easily guessable personal information. Length does not automatically guarantee unpredictability if the phrase already appears in a dictionary.

## 16. Credential reuse and breached passwords

Dictionary attacks are often more effective when users reuse passwords. Another service suffering a breach can expose credentials that attackers replay on the current system.

Measures:
- encourage unique passwords per service;
- block breached passwords at enrollment/reset;
- do not send plaintext passwords to threat intelligence systems;
- detect suspicious successful logins after failure sequences;
- require resets or step-up when evidence of compromise exists;
- revoke sessions/tokens if an account is taken over;
- notify via verified channels.

Do not force resets across all accounts solely because of a password list of unclear quality. Assess data trustworthiness, evidence of successful use, and risk scope.

## 17. Responding to suspected dictionary attacks

A playbook can include:

1. Identify affected accounts, networks, credential types, and time ranges.
2. Classify whether it is online guessing, spraying, stuffing, or signs of offline hash exposure.
3. Rate-limit or block abusive sources based on risk; avoid unwarranted bulk account lockouts.
4. Require MFA/step-up or passkeys for accounts showing risk signals.
5. Identify suspicious successful logins and post-login actions.
6. Revoke compromised sessions, refresh tokens, and credentials per policy.
7. Mandate password changes if there is evidence credentials were exposed or used without authorization.
8. Inspect password databases, backups, logs, secret managers, and access permissions if offline exposure is suspected.
9. Notify users via verified channels and guide them on protecting their accounts.
10. Tune detection/rate limits after analyzing false positives and root causes.

If a password hash database is exposed, evaluate the algorithm, parameters, salt, and potential pepper compromise. Changing passwords is necessary for at-risk accounts, while also addressing issued sessions/tokens and the source of the leak.

## 18. Logging, metrics, and privacy

What can be logged:
- internal account ID or pseudonymous identifier;
- sign-in timestamp and outcome;
- credential type;
- reason codes such as invalid proof, throttled, challenge required;
- minimal network/device risk signals;
- correlation ID;
- attempt counts per time window;
- MFA/passkey outcomes and session revocation events.

Do not log:
- plaintext passwords;
- password hashes or peppers;
- OTPs/TOTP seeds/recovery codes;
- raw passkey assertions if they contain unnecessary sensitive data;
- session cookies/access tokens/refresh tokens;
- lists of candidate passwords submitted by clients.

Metrics:
- failed/successful sign-in rates;
- throttling and challenge rates;
- number of accounts probed per network/time window;
- password hash verification latency and resource usage;
- breached-password rejection rate;
- MFA completions/failures;
- account enumeration test results;
- false positives and support escalations;
- number of sessions/tokens revoked after an incident.

Protect telemetry with access controls, retention, aggregation, and data minimization. IPs, device fingerprints, and account behaviors can be personal data; use them strictly for defined purposes.

## 19. Policy and defense pseudocode examples

A password sign-in flow may work as follows:

~~~java
SignInResult signIn(String identifierInput, char[] passwordInput,
                    NetworkContext network) {
    rateLimiter.requireAllowed(identifierInput, network);

    Identifier identifier = identifierPolicy.normalize(identifierInput);
    Account account = accountRepository.findForSignIn(identifier).orElse(null);

    PasswordVerifier verifier = account == null
        ? dummyVerifier
        : credentialRepository.activePasswordVerifier(account.id());

    boolean valid = passwordHasher.verify(passwordInput, verifier);

    if (account == null || !valid) {
        riskEngine.recordFailedAttempt(identifier, network);
        throw genericSignInFailure();
    }

    accountPolicy.requireActive(account);

    if (mfaPolicy.requiresAdditionalFactor(account)) {
        return preAuthService.createRestrictedChallenge(account);
    }

    return sessionService.createFreshSession(account);
}
~~~

This is pseudocode. Production requires:
- consistent verification of account and credential state prior to session commit;
- multi-dimensional rate limiting and DoS protection for the hash verifier;
- a dummy verifier with matching parameters to reduce timing gaps;
- clearing/zeroizing password inputs when possible;
- using a vetted password hashing library;
- never logging passwords or verifiers;
- handling concurrency, retries, and account state changes;
- never creating a full session while MFA is still pending.

Conceptual policy examples:

~~~text
IF failed_attempts_per_account exceed adaptive_threshold
  THEN apply progressive delay or step-up

IF many_accounts share repeated candidate pattern
  THEN raise spraying/dictionary risk signal

IF account has breached-password evidence
  THEN require password reset and revoke affected sessions per policy

IF password proof succeeds but MFA is required
  THEN create restricted pre-auth transaction only

IF account/credential is disabled or revoked
  THEN deny sign-in even when submitted proof matches
~~~

## 20. Testing dictionary attack defense

| Test case | Expected result |
| --- | --- |
| Common password at enrollment | Rejected and user asked to choose another password. |
| Password present in breached-password source | Rejected or handled per published policy. |
| Long, random, valid password | Verified properly without truncation. |
| Password manager paste/autofill | Works normally. |
| Many wrong candidates on one account | Progressive throttling/risk controls trigger. |
| One candidate tried across many accounts | Spraying/dictionary pattern detected. |
| Requests distributed across many IPs | Multi-dimensional/global controls still take effect. |
| Nonexistent account | Public response does not leak account existence. |
| Existing account with wrong password | Public response matches unknown account. |
| Hash database exposed in test lab | Parameters/salts make offline guessing costly as targeted. |
| Password verifier uses fast hash | Security review detects and blocks deployment. |
| Pepper unavailable | System handles availability per policy, does not log secret. |
| Password hashing flooded | Rate limit protects CPU/RAM and availability. |
| Attacker tries to lock victim account | No easily abused hard lockout; cooldown/risk policy applies. |
| Correct password, MFA incomplete | Only restricted pre-auth state exists. |
| TOTP replayed | Previously consumed code rejected per policy. |
| Passkey enabled | Dictionary password cannot substitute for passkey proof. |
| Credential compromise confirmed | Resets/revokes sessions/tokens per incident policy. |
| Breached-password source unavailable | Clear availability policy applies, never silently skips required controls. |
| Logging review | Contains no passwords, hashes, peppers, OTPs, or tokens. |

### Evaluating offline hash resistance

In a controlled test environment, compare password-hashing parameters and verification costs on target hardware. Document the algorithm, version, salt, memory/time/parallelism parameters, and benchmarks. Do not use a single speed metric to declare a system "uncrackable"; the goal is to raise guessing costs and reduce the chance an attacker finds passwords within a useful timeframe.

## 21. Case study exercise

An internal portal allows passwords of at least 8 characters and mandates uppercase, lowercase, digits, and special characters. Users often set passwords to the company name plus the current year. The system stores `SHA-256(password)`, has no salt, does not block leaked passwords, and only rate-limits by IP. An attacker obtained a database backup.

**Analysis prompts:**

1. Why do composition rules fail to stop dictionary attacks?
2. How can the attacker exploit the hash database offline?
3. Which properties of password hashing must change?
4. What roles do salt, work factor, and pepper play?
5. Why doesn't IP rate limiting help during offline cracking?
6. How should breached-password checks and password manager UX be designed?
7. When are password resets and session/token revocations needed?
8. How do you measure effectiveness without claiming "uncrackable"?

**Analysis guide:** Candidate lists can contain the company name and year plus familiar variants. Fast unsalted hashes allow rapid candidate testing and cross-account comparison. Use Argon2id or an appropriate scheme, unique salts, benchmarked parameters, and a separate pepper if applicable. Rate limits protect online endpoints, not hash dumps. Block common/leaked passwords at enrollment/reset, support passphrases/password managers, and deploy MFA/passkeys. After backup exposure, assess hash/pepper scope and mandate resets for at-risk accounts, revoke related sessions/tokens, and investigate the leak source.

## 22. Review checklist

- [ ] Dictionary attacks distinguished from brute force, spraying, and credential stuffing.
- [ ] Online guessing and offline hash cracking have separate threat models.
- [ ] Password verifiers use an appropriate password-hashing function, not a plain fast hash.
- [ ] Every password has a unique salt; parameters are benchmarked and upgraded.
- [ ] Pepper (if used) is stored separately with rotation and recovery plans.
- [ ] Common/default/breached passwords are blocked at enrollment and reset.
- [ ] Password policy prioritizes length, uniqueness, and password managers.
- [ ] No trimming, case-folding, or truncating passwords outside published policy.
- [ ] Multi-dimensional rate limits protect verifiers and curb online guessing.
- [ ] Hard lockouts easily abused for account DoS are avoided.
- [ ] Candidate patterns, spraying, and distributed requests are detected.
- [ ] Error responses do not leak account existence or sensitive states.
- [ ] MFA/passkeys are enforced before creating a full authenticated session.
- [ ] OTP/push have appropriate replay, rate-limit, and anti-phishing controls.
- [ ] Incident response handles password resets, session/token revocations, and hash exposure.
- [ ] Telemetry contains no passwords/hashes/peppers/OTPs/tokens and follows data minimization.
- [ ] Tests cover online, offline-lab, timing, concurrency, availability, and false positives.

## 23. Takeaways

**Dictionary attacks exploit predictable passwords by testing candidates from wordlists, common patterns, and mutations.** For online guessing, rate limiting, abuse detection, safe error responses, and MFA/passkeys are needed. For offline cracking after hash exposure, dedicated password-hashing functions like Argon2id, unique salts, sufficiently strong parameters, and separately managed peppers (if used) are needed. Password policies should block common/leaked passwords and support passphrases and password managers rather than only forcing character rules.

During reviews, ask: **Is the attacker probing online or do they already have password hashes? Which patterns could candidates be generated from? Do hashes have unique salts and appropriate work factors? Do rate limits resist distribution? Where are common/leaked passwords blocked? Does MFA complete before session issuance? When compromise is detected, how are old sessions/tokens and related credentials revoked?**
