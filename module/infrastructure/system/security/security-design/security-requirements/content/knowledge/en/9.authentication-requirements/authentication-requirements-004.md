# Passwords and passphrases

## 1. Objective of password requirements

In the **Authentication requirements** chapter, a password should be treated as a secret used to prove control over an account. A good specification must answer: which secrets users are allowed to create, how the system processes and protects those secrets, how many attempts an attacker can make, and what happens when a secret is compromised.

After this lesson, learners can translate goals like "make accounts hard to take over" or "prevent password exposure if the database is lost" into requirements with scope, owners, and test evidence. Scope encompasses creation, verification, storage, modification, and invalidation of passwords; logging and recovery requirements are linked into the same lifecycle.

A **password** is a secret string entered by a user or supplied by a password manager. A **passphrase** is a type of password typically composed of multiple words, making long strings easier to type and remember. The server still receives a string and verifies it according to the published processing contract; no separate storage algorithm is needed simply because the string contains multiple words.

Length alone does not prove unpredictability. A familiar song lyric, company name with a year, or repetitive pattern can be long yet easily fall within an adversary's guessing set. A passphrase is useful when the word-selection method provides sufficient unpredictability and the system supports entering the full string.

Both passwords and passphrases belong to the **something the user knows** factor. Entering an additional security question does not create an independent authentication factor. The system may still require MFA (multi-factor authentication) and phishing-resistant requirements appropriate to risk.

## 2. Start with risks, not regular expressions

Suppose we need to specify a learning portal with student accounts and administrator accounts. Students may use passwords; administrators are required to use MFA and must never skip the MFA step after verifying a correct password.

The following risk IDs are examples defined by the design team for this scenario:

| ID | Threat scenario | Impact to reduce | Related requirement group |
| --- | --- | --- | --- |
| R-PW-01 | Guessing many passwords for one account | Account takeover via sign-in interface | Length, blocklist, attempt limits |
| R-PW-02 | Trying common passwords across many accounts | Mass account takeover despite few failures per account | Multi-account detection, MFA |
| R-PW-03 | Replaying identifier/password pairs leaked from other services | Exploiting secret reuse | Blocklist, unique per-service passwords, MFA |
| R-PW-04 | Stealing the credential table or backups | Offline password guessing | Password-specific derivation function, salt, backup management |
| R-PW-05 | Taking over accounts via a weak forgot-password flow | Bypassing sign-in policy | Recovery evidence, tokens, session revocation |
| R-PW-06 | Sending huge inputs or many concurrent hashes | Exhausting CPU, RAM, or authentication queues | Input limits, concurrency caps, and overload behavior |
| R-PW-07 | Passwords appearing in telemetry or support tools | Secret leakage via operational systems | Controls on logs, traces, analytics, and access rights |

The first three attack styles are commonly called password guessing, password spraying, and credential stuffing, respectively. They require different detection signals; throttling by a single IP address does not cover distributed cases. [OWASP Credential Stuffing Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)

A requirement stating "accounts must have strong passwords" does not tell developers what to do for each risk. It must be broken down into observable conditions, such as:

> SR-PW-01: The authentication service must reject new passwords shorter than 15 Unicode code points after the defined normalization step. The rule applies uniformly at registration, password change, and password reset, including direct API calls.

This requirement addresses only part of the risk. It does not replace storage, anti-automation, or recovery requirements.

## 3. Defining policy and applicability scope

NIST SP 800-63B-4 specifies a minimum of 15 characters when a password is the sole factor; when used only within MFA, a minimum of 8 characters may be permitted. The document recommends supporting a maximum length of at least 64 characters. When citing standards, record the exact version and distinguish mandatory rules from recommendations. [NIST SP 800-63B-4, Password Verifiers section](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

In the learning portal scenario, the team selects the sample policy below. Thresholds such as 128 characters, wait durations, and performance budgets in this lesson are **illustrative system decisions**, not a default requirement set for every product or a claim of full NIST compliance.

| Attribute | Decision for sample scenario | Acceptance condition |
| --- | --- | --- |
| Target | Human accounts with service-managed passwords | Flow inventory identifies where the policy applies |
| New length | 15 to 128 Unicode code points after NFC | 14 rejected; 15 and 128 proceed if other conditions pass; 129 rejected |
| Character types | Support Unicode letters, digits, punctuation, and spaces; no mandatory character-class mixing | Vietnamese passphrases and manager-generated passwords are processed completely |
| Input domain | API accepts only valid Unicode strings; rejects U+0000, CR, and LF in the password field | Explicitly rejected; do not strip characters to turn input into another string |
| Raw input | Password field after JSON decoding is at most 4,096 UTF-8 bytes before NFC | Exceeding limit rejected before KDF work; no string truncation |
| Reuse of known secrets | New passwords must pass server-side blocklist check | API fails to create credential if check result is blocked |
| Rotation timing | Do not force rotation solely after a fixed number of days; handle separately upon evidence of exposure | Test suite includes time-elapsed and credential-marked-exposed scenarios |
| Tool support | Allow pasting and autofill from password managers | Pasting and autofill do not alter the secret value |
| Admin accounts | Still enforce 15-character minimum and mandatory MFA | Correct password missing the next factor does not yield an admin session |

The control-character exceptions in the table represent this example's input contract and need specific compatibility justifications. They must never be expanded to forbid Vietnamese diacritics, spaces, or punctuation simply because existing validators handle them poorly.

The team picked the same 15-character threshold for both students and admins to reduce policy branches. If another design lowers the threshold only for MFA-enabled accounts, requirements must also cover disabling MFA, losing the second factor, and signing in via fallback paths. A short password must not continue being used as the sole factor once the initial protective condition is gone.

NIST also requires checking the entire password, avoiding mandatory character-composition rules, and not forcing periodic rotation without evidence of compromise. [NIST SP 800-63B-4, Password Verifiers section](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

## 4. Specifying input strings: characters, bytes, and Unicode

A requirement saying "maximum 128 characters" remains ambiguous if components count differently. UTF-8 bytes, Unicode code points, and visually perceived characters do not always have a one-to-one mapping. One emoji can consist of multiple code points; accented letters can exist in precomposed form or base character plus combining marks.

In the sample policy, the processing contract for new credentials is:

1. Limit request size at the ingress; after JSON decoding, verify the 4,096-byte limit on the password field and string validity.
2. Reject the exact published prohibited code points.
3. Apply NFC normalization, converting canonically equivalent Unicode representations into composed form.
4. Count code points of the NFC output; verify the 15–128 range when setting a new password.
5. Check the normalized value against the blocklist when setting a new password.
6. Encode the normalized result as UTF-8 and pass all bytes into the password derivation function.

NIST recommends NFC prior to hashing and specifies counting by code points when supporting Unicode. Handling must be pinned across flows rather than relying on each library's defaults. [NIST SP 800-63B-4, Password Verifiers section](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

Three additional rules prevent the contract from altering secrets unexpectedly:

- Do not trim leading/trailing spaces, collapse multiple spaces, or fold case. NFC does not strip diacritics or change letter case.
- Do not truncate values beyond the limit. UI, APIs, data mappers, and verification libraries must all behave consistently.
- Store the processing contract version alongside the credential record. When verifying an old credential, use the exact version that created that record.

A Unicode test example can use two representations of the letter "é": U+00E9 and the pair U+0065 U+0301, embedded within an identical remainder of sufficient length. Under the NFC-enabled contract, both inputs yield the same normalized string. Conversely, a string with a trailing space must differ from one without it.

Do not mechanically apply every new-password policy rule to sign-in for old credentials. For instance, raising the minimum length must not silently lock out all existing passwords. Safe input limits remain necessary, but must accommodate valid existing credentials or include a clear migration plan.

In particular, accepting 128 code points in the UI does not prove the hashing library processes all the data. Many bcrypt implementations have a 72-byte limit; a Unicode password can hit that byte limit sooner than expected. Verify the library in use and plan migrations properly rather than slapping a pre-hash layer on top to mask truncation bugs. [OWASP Password Storage, bcrypt section](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#bcrypt)

## 5. Passphrases and checking for guessable passwords

### 5.1. Evaluating generation method, not just appearance

A passphrase chosen by a user from a familiar phrase does not share the properties of words drawn randomly and independently. Sample phrases already published in documentation are also no longer private choices.

If a generator selects *k* words independently and uniformly from a dictionary of *N* words, the number of possible outcomes is *N* to the power of *k*. The information entropy of that generation process is then:

~~~text
H = log2(N^k) = k × log2(N)
~~~

For instance, with N = 7,776 and k = 5, the result is approximately 64.6 bits, **strictly under the random-generation assumption above**. Do not ascribe that figure to a five-word phrase invented by a user; likewise, do not deduce a fixed cracking time without knowing guessing cost, adversary capability, and secret exposure risk.

Usability requirements should allow both passphrases and random passwords from managers. Do not force all users into a predictable pattern like "three words + current year."

### 5.2. The blocklist is a dependency with a lifecycle

In the example, SR-PW-03 requires the server to reject new passwords matching an entire entry in a set of common, leaked, or service-predictable passwords. Do not ban all passphrases merely because they contain one common word.

The blocklist specification must state:

| Item | Illustrative decision |
| --- | --- |
| Check location | Server-side, at registration, password change, and password reset |
| Matching method | Exact match after NFC normalization; includes test vectors for blocklist format |
| Custom context | Includes vectors for service name and project-identified default patterns |
| Versioning | Each blocklist release has an ID, timestamp, and approved source |
| Availability | Load verified dataset into memory or local store; do not depend on internet calls per sign-in |
| When valid copy unavailable | Temporarily reject setting new passwords with a retryable service error; do not silently skip |
| Update target | Within 24 hours of an approved source publishing data used by the system |
| Privacy | Never send plaintext passwords or identifiers with secrets externally |

The 24-hour threshold is an assumed operational target. If an external lookup protocol is used, specify what data is disclosed and assess privacy; never treat not sending plaintext as a guarantee of zero information disclosure.

Client-side strength meters are merely advisory feedback. The server remains the decision-maker for acceptance. The UI should explain how to choose long, service-unique secrets and support autofill; never block pasting. [OWASP Authentication, Password Managers section](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#password-managers)

Checking a blocklist at creation time does not catch every subsequent password reuse. A separate requirement must handle active credentials if evidence of compromise later emerges; never use a lookup service outage to disable all sign-ins.

## 6. Translating data protection goals into storage requirements

### 6.1. Defining the right data to protect

The server needs to store a value used to **verify** the secret without needing to recover the original password. The verification record remains sensitive data because an adversary can use it for offline guessing.

Use a password-specific hashing/derivation function and a unique salt per record. Plain SHA-256, Base64 encoding, or symmetric encryption to retrieve passwords do not satisfy this verification storage goal. A salt is not a shared secret; a pepper, if used, is an additional secret that must be managed separately from the credential store. [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

An example choice for new systems is Argon2id. Memory, iteration, and parallelism parameters control computational cost; parameter selection must tie to the runtime environment. [RFC 9106, Inputs and Parameter Choice sections](https://datatracker.ietf.org/doc/html/rfc9106)

### 6.2. Verifiable sample storage profile

The configuration below is a **candidate for benchmarking and validation**, not a benchmark result:

~~~yaml
credentialProfile:
  id: pw-profile-v1
  inputContract: nfc-utf8-v1
  algorithm: argon2id
  memoryKiB: 65536
  iterations: 3
  parallelism: 1
  saltBytes: 16
  outputBytes: 32
~~~

SR-PW-04 in the sample scenario includes these obligations:

- New credentials use the approved profile; a 16-byte salt is generated from a cryptographic random source for each creation.
- Records store algorithm, version, parameters, salt, and verification output in a library-supported format; plaintext passwords are never stored.
- Verification calls use an evaluated library API, not custom character-by-character comparison returning early on prefix mismatch.
- Read permissions on the credential store are granted only to components needing verification and approved operational jobs. Backups have corresponding access controls and protection.
- When choosing to use a pepper, records reference only the key version; requirements must state key storage location, usage permissions, handling if lost, and key rotation strategy.

Two accounts using the same password must produce different records due to different salts. This prevents sharing a single computation across records trivially, though it does not turn a guessable password into an unpredictable one.

### 6.3. Linking security with availability

The sample budget requires measuring p95 verification latency of at most 400 ms at 10 requests/second on a 4 vCPU, 8 GiB RAM host running the exact deployment library version. The report must also note actual CPU, RAM, queue depth, and error rate. Without measurements, passing must not be claimed.

With the profile above, 16 concurrent computations consume roughly 1 GiB just for Argon2 memory regions, excluding runtime and buffers. Hence, the sample architecture caps KDF tasks at 8 concurrent per instance and queues at most 32 requests; excess requests return a controlled overload error rather than spawning unbounded tasks. Numbers must be re-validated on the deployment environment.

Never automatically lower hash parameters when load rises. If the candidate fails the budget, the team must adjust capacity, load modeling, or issue a new evidence-backed security decision. Rate limiting must trigger before expensive work.

### 6.4. Upgrading legacy credentials

Versioned records tell the system when to rehash. Upon successful verification using an allowed legacy profile, the service can regenerate the record with the new profile and a fresh salt. It is impossible to properly upgrade derivation functions for all users solely from old hash outputs; users who do not sign in need a migration deadline or reset policy.

Rehashing parameters must not alter input interpretation rules. Migrating from a legacy contract to NFC must be handled as a credential semantics change with a dedicated migration design.

Updates must be conditional on record version or equivalent mechanism. A slow rehash must never overwrite a password the user just changed in another flow.

## 7. Specifying online guessing defenses

SR-PW-05 in the sample scenario specifies:

1. The service counts failures per account within a 15-minute sliding window using state shared across instances.
2. Upon the fifth failure within the window, the account enters a 60-second throttling period. New requests during this period do not execute KDF.
3. Blocked requests must not count as new failed verifications and must not extend the expiration timestamp.
4. Once the throttling period ends, retries are allowed; a new failed verification while the window still holds five or more failures triggers another 60 seconds.
5. Upon complete authentication success, including any required subsequent factors, clear the failure counter for the corresponding flow. Do not clear it merely because the password step succeeded while MFA still failed.
6. If the counter store fails, password sign-in enters a temporarily unavailable state with a generic error; never silently drop limits. Active valid sessions follow separate session policies.

Concurrent requests must be accounted for: granting permission to run a verification must be atomic, capping in-flight attempts for the same account. Incrementing the counter only after KDF returns lets hundreds of requests bypass the gate simultaneously.

The rules above are just one layer of the example. Spraying detection also needs to watch multiple accounts per source or campaign, while stuffing may span many IPs. Device fingerprints or CAPTCHAs are supporting signals, not proof of account ownership, and must not replace mandatory authentication factors.

Per-account throttling also introduces intentional denial-of-service risk. Design must measure legitimate user impact, alert on attacks, and provide a sufficiently trustworthy recovery path. Never turn an "unlock" button into an unconditional counter reset for adversaries.

SR-PW-06 requires failed sign-in messages not to disclose "account exists but password is wrong." Inspect message body, HTTP status, and timing branches. Non-existent accounts must have comparable handling with bounded cost; do not run unbounded dummy hashes to mask existence. [OWASP Authentication, Authentication and Error Messages section](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

Do not write requirements demanding "strictly equal response times" over a network. Instead, standardize business logic behavior and design statistical checks in a controlled environment to spot early-return branches or exploitable distinguishing signals.

## 8. Password changes and recovery share the same security perimeter

A good password creation policy can be nullified if support staff can read passwords or if the reset flow issues an admin session directly from a single email.

OWASP recovery guidance emphasizes random, single-use, time-limited tokens, consistent responses, and avoiding auto-login after reset. These objectives must be concretized according to each system's risks. [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

SR-PW-07 of the sample scenario sets these conditions:

| Action | Preconditions before change | Sample outcome and limits |
| --- | --- | --- |
| Change while password is known | Valid session, re-verify current password; admin accounts complete MFA | New password passes same policy; old record invalidated immediately on commit |
| Request a reset | Accept identifier without publicly confirming account existence | Return identical response; max 3 emails per account per 1-hour sliding window, with source controls |
| Use reset link | 32-byte random token, hash stored server-side, expires after 15 minutes | Token bound to right account and purpose; single-use atomic consumption |
| Complete reset | Valid token and new password meets policy | No auto-login; remaining reset tokens invalidated; user returns to full authentication flow |
| Handle old sessions | Password change or reset committed successfully | Sessions and refresh tokens issued before the change are revoked within at most 60 seconds |
| Admin recovery | Recovery evidence meets administrative policy | Password reset does not remove or bypass MFA; lost MFA requires a separate workflow |

Reset tokens are high-entropy random secrets, not user-chosen passwords. Storing token hashes via an appropriate mechanism does not make plain SHA-256 right for storing user passwords.

Session revocation requirements must account for actual architecture. If access tokens are verified completely independently and live long, deleting refresh tokens does not meet the 60-second mark. Credential version checks, revocation lists, status introspection, or appropriate token lifetimes are needed; this must be tested across every token-consuming service.

Password changes need CSRF protection if cookie-based. Credential updates and token consumption must be consistent: if a transaction fails, do not allow tokens to be reused after a successful change or leave the account in an unrecoverable state.

When there is evidence an account was compromised, response scope also covers active sessions, MFA methods, and altered recovery details. A new password alone does not remove all adversary access paths.

## 9. Linking requirements to architecture and logging

A sample allocation of responsibilities:

~~~mermaid
flowchart LR
    U["User / password manager"] -->|"TLS"| G["Ingress: size, source"]
    G --> A["Authentication service"]
    A --> R["Shared attempt-limit state"]
    A --> V["String contract & KDF library"]
    A --> B["Blocklist for new passwords"]
    V --> D["Credential record store"]
    A --> M["MFA & session management"]
    A --> E["Secret-redacted security events"]
~~~

The diagram shows responsibility boundaries, not a mandate to split into separate microservices. Transport requirements must cover every segment actually carrying secrets, including from TLS termination to the authentication service. Never put passwords in URLs or pass them through business queues.

If using an identity provider, the application must state which requirements are delegated and which configuration or contractual evidence confirms enforcement. The application must not collect an extra local password merely to fill database fields. Fallback accounts still using local passwords must be inventoried separately.

SR-PW-08 requires logging events such as credential creation, change, reset, attempt throttling, dependency failures, and profile upgrades. Each event includes timestamp, event type, outcome, interaction ID, and policy version where needed. Use only internal identifiers or minimized data per operational purpose.

Passwords, verification hashes, peppers, reset tokens, cookies, and access tokens must never appear in logs, traces, analytics, support session recordings, or notification emails. Controls must cover error paths and debug modes. [OWASP Logging, Data to Exclude section](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

Do not "anonymize" passwords in telemetry by fast-hashing and storing them. That still creates data enabling adversaries to guess secrets. Emit outcome events instead of secret values.

Sample operational metrics include failed sign-in rates, accounts targeted per campaign, throttled requests, KDF p95 latency, queue depth, rehash rates, and failed reset rates. Read permissions and data retention need clear purposes; never use emails or password values as metric labels.

## 10. Writing complete, traceable requirements

Each requirement should have a stable ID, scope, required behavior, trigger condition, error handling, source or rationale, owner, and acceptance criteria. Do not cram everything into one long sentence that each team interprets differently.

Specification example for SR-PW-04:

| Field | Sample content |
| --- | --- |
| ID | SR-PW-04 |
| Objective | Increase offline guessing cost if credential store is exposed |
| Risk | R-PW-04 |
| Scope | Local password credentials created or upgraded after profile approval |
| Obligation | Use approved Argon2id profile; unique cryptographic random salt; store version and parameters; never store plaintext |
| Enforcement point | Authentication service, KDF library, credential store, and backup path |
| Dependencies | Random source, library version, server capacity config |
| Owners | Identity team implements; InfoSec approves profile; Ops monitors capacity |
| Failure behavior | Do not create credential if derivation function or RNG fails; never downgrade to a weaker algorithm |
| Evidence | Approved config, performance report, record inspection, failure and concurrent update tests |
| Protection limits | Does not prevent phishing, compromised user devices, or attackers controlling running service |
| Exceptions | Must have risk owner, compensating controls, expiration date, and replacement plan |

Traceability matrix for the example:

| Requirement | Primary risk | Component | Acceptance evidence |
| --- | --- | --- | --- |
| SR-PW-01: length and domain | R-PW-01 | Create/change/reset APIs | 14, 15, 128, 129 code-point vectors across all flows |
| SR-PW-02: string contract | R-PW-04, R-PW-06 | Normalizer, verification library | Unicode, whitespace, and long-tail vectors |
| SR-PW-03: blocklist | R-PW-01, R-PW-03 | Server policy, blocklist data | Versioned dataset, blocked cases, missing-data tests |
| SR-PW-04: storage & upgrade | R-PW-04, R-PW-06 | KDF, credential store, resources | Records, benchmarks, and concurrent rehash tests |
| SR-PW-05: attempt limits | R-PW-01, R-PW-02 | Shared state, coordinator | Multi-instance and concurrent request tests |
| SR-PW-06: sign-in response | R-PW-01 | API and UI | Content, HTTP, and timing-branch comparisons |
| SR-PW-07: change/recovery | R-PW-05 | Tokens, credential store, sessions | Single-use tokens, session revocation, MFA preserved |
| SR-PW-08: telemetry | R-PW-07 | Gateway, app, APM, logs | Sufficient investigation aggregates, zero test secrets |

This table enables bidirectional tracing: from risks to enforcement points, and from a test case back to the protection goal. A requirement citing a standard must still point to system evidence; saying "per NIST/OWASP" does not create acceptance criteria on its own.

## 11. Designing test evidence around observable behavior

The cases below form the **acceptance plan for the sample scenario**, not executed test results.

| Case | Data or operation | Expected result |
| --- | --- | --- |
| AT-PW-01 | Call APIs directly for registration, change, and reset with boundary lengths | Same server policy; cannot bypass by stripping JavaScript |
| AT-PW-02 | Submit two NFC-equivalent Unicode representations | Verified under new contract version; length counted post-NFC |
| AT-PW-03 | Add or remove leading/trailing spaces, change case | Secret differs; no silent trimming or case folding |
| AT-PW-04 | Two valid strings sharing first 72 bytes but differing afterward | Wrong-tail password rejected; no library truncation |
| AT-PW-05 | Send string over 128 code points or raw byte limit | Rejected intact; never truncated to pass; KDF skipped for inputs exceeding safety gate |
| AT-PW-06 | Submit blocklisted password across each creation API | Credential not saved; response lets user choose again without leaking internal data |
| AT-PW-07 | Attempt credential creation without a valid blocklist | Return retryable service error; do not silently skip check |
| AT-PW-08 | Create two accounts with identical passwords, inspect records with test privileges | Different salts and outputs; full version and parameters present; no plaintext |
| AT-PW-09 | Fail attempts across multiple instances, varied sources, and concurrently | Aggregated per-account threshold holds; blocked requests do not extend throttle period |
| AT-PW-10 | Disconnect the counter store | New sign-ins get generic error; no rate-limit bypass branch |
| AT-PW-11 | Send two concurrent reset requests with the same token | Only one commit succeeds; the other does not alter the credential |
| AT-PW-12 | Use expired token or token issued prior to a successful reset | Rejected, creating no session or modifying credentials |
| AT-PW-13 | Use old sessions and refresh tokens across services after password change | Revoked within the sample policy's 60-second limit |
| AT-PW-14 | Reset admin password and skip MFA | Admin rights not granted |
| AT-PW-15 | Let an old rehash finish after a new password change | New record not overwritten; old password remains invalid |
| AT-PW-16 | Run target load with stated KDF profile and hardware specs | Collect p95, RAM, CPU, queue metrics; never alter security parameters for better numbers |
| AT-PW-17 | Trigger verification failures and resets with tagged synthetic secrets | No test secrets or tokens found in logs, traces, analytics, or emails |
| AT-PW-18 | Account holds legacy password below new threshold before migration deadline | Handled per approved migration policy; secret semantics unaltered |

For telemetry leakage cases, use only synthetic data in test environments. Inspecting collection configs and error paths is crucial because a single search showing no secrets does not prove every execution path is safe.

For offline guessing protection cases, do not use "uncracked in one try" as sole evidence. Inspect algorithm, parameters, salt source, access boundaries, and risk assessment records.

## 12. Maintaining requirements across the development lifecycle

During analysis, the team identifies account types, protected data, threat models, and authentication levels. During architecture, the team specifies where secrets are handled, where credentials reside, access permissions, and availability-impacting dependencies.

During implementation, policy configs must be versioned and server-enforced. During acceptance, tie each requirement to evidence rather than testing only the sign-in screen. During operations, monitor attacks, dependency errors, and legitimate-user impact.

The following changes require re-evaluating related requirements:

- Adding mobile apps or APIs with different string-counting logic.
- Switching identity providers or opening fallback sign-in paths.
- Increasing KDF parameters, changing libraries, or altering the Unicode contract.
- Changing access token lifetimes in ways affecting session revocation.
- Detecting credential leaks, new blocklists, or spraying campaigns.
- Load growth pushing authentication queues toward resource limits.

Legacy exceptions must have scope, owner, expiration date, and compensating controls. For instance, accounts not yet migrated off an old library might need a forced reset flow before an approved deadline; never silently apply truncating limits to all new passwords.

A complete requirement set for passwords and passphrases must prove all three aspects: users can create and use unpredictable secrets, the system reduces secret exposure and mass guessing, and control can be restored when incidents occur. The value of specification lies in the linkage among risks, mandatory behaviors, responsible components, and verifiable evidence.
