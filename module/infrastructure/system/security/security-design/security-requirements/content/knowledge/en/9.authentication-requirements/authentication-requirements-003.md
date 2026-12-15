# Credential policy

## 1. What must a credential policy address?

In the **Authentication requirements** chapter, a credential policy is the set of requirements governing which types of authentication credentials a system is permitted to use, and how they are issued, protected, used, replaced, and revoked. The policy must answer two questions: what evidence is sufficient to authenticate a subject in a given situation, and how is that evidence protected throughout its lifecycle?

A statement like "users must set a strong password" is not a verifiable specification. The development team does not know what "strong" means, where common passwords are blocked, how passwords are stored, how compromise is handled, or what evidence proves acceptance. A credential policy translates security goals and threat models into concrete conditions for product, architecture, and testing.

Within the scope of this lesson, a credential is understood practically as a secret or evidence bound to a subject for the system to verify during authentication. Examples include passwords, keys used for passkeys, API keys, and private keys for service identities. Related components must be distinguished:

| Component | Role | Examples and impact on requirements |
|---|---|---|
| Identifier | Indicates who the subject claims to be | Email, username, `client_id`; generally not a secret |
| Secret or key material | Enables proving control over an authentication factor | Password, TOTP seed, private key; must have dedicated protection rules |
| Authenticator | Means of generating or holding authentication evidence | TOTP app, security key, device holding a passkey |
| Verifier | Component that checks the evidence | Service checking a password hash or signature |
| Bearer token | Whoever holds a valid token can exercise corresponding rights | Bearer API key, access token; token leakage can lead to unauthorized use |
| Session data | Maintains state after an authentication event | Session cookie; has a related lifecycle but needs its own session policy |

Sign-in passwords, password reset tokens, and API keys should not share a single rule just because they are all character strings. They differ in generation source, guessability, storage location, lifetime, and impact upon exposure.

## 2. Starting from risk and usage scope

Before choosing password lengths or key rotation schedules, subjects, assets, authentication paths, and trust assumptions must be identified. An internal task management application might have at least four groups: regular users, administrators, background services, and external integration tools.

| Threat scenario | Protection goal | Credential requirement direction |
|---|---|---|
| Attacker tries account/password pairs leaked from another system | Limit credential stuffing and account takeover | Block guessable or leaked passwords via blocklist checks; rate-limit attempts; require additional factors based on risk |
| Authentication database is copied | Reduce ability to obtain reusable secrets | Salted password hashes with an appropriate derivation function; protect seeds and keys requiring decryption |
| Phishing page harvests sign-in codes | Mitigate phishing | Require phishing-resistant methods for high-risk groups or operations |
| Employee leaves but API key remains active | Block access via leftover credentials | Bind credentials to owners; revoke on events; perform periodic inventory |
| Attacker compromises email and resets password | Protect the recovery path | Set commensurate recovery assurance; protect changes to authentication factors |
| Secret leaks into logs, source code, or analytics tools | Limit secret sprawl | Do not log secrets; mask data at the source; establish replacement procedures on exposure |

A second factor reduces risk from leaked passwords, but does not eliminate password protection requirements. Two steps entering two secrets of the same type also do not form multi-factor authentication. The policy must state the factor types and expected assurance level rather than merely writing "enable MFA."

### Scope must be explicitly stated

Each policy must state:

- Whether it applies to users, administrators, machines, production, or which test environments.
- Which channels can issue or change credentials: web UI, mobile app, API, admin tools, and federated identity systems.
- Which system is authoritative for managing each credential; which components merely consume authentication results.
- Responsibility boundaries between the application, identity provider, and secrets management system.
- Which emergency paths or exceptions are permitted to exist and their expiration.

If the application uses federated sign-in, password policies are typically enforced at the identity provider. The application still needs requirements for assurance level, identity binding, fallback sign-in paths, and response when the upstream account is disabled. Hiding the password box in the UI does not prove a legacy API has stopped accepting local passwords.

## 3. Structure of a verifiable requirement

A good requirement defines **subject/target, trigger condition, required behavior, measurable threshold, enforcement point, and acceptance evidence**. Add a requirement ID, source risk, and owner for tracking across the development lifecycle.

Insufficiently clear example:

> API keys must be revoked quickly when compromised.

Example suitable for a specification:

> **CR-REV-01:** For an active credential marked as suspected of compromise, the credential management service must reject new authentication attempts using that credential across all production regions within at most 60 seconds of successfully recording the revocation action. Tests must send requests to every region, including regions using authentication caches.

The 60-second figure is an illustrative design decision, not a universal threshold for every system. If the system also issues tokens from that credential, a separate requirement is needed for already-issued tokens and sessions. Revoking a root key does not automatically invalidate all independent tokens.

For each number in the policy, record the rationale and measurement method. "Notify within 5 minutes" must specify whether that is time to enqueue or time until the recipient receives the message. "Lock after 10 failures" must specify counting scope, time window, unlock method, and denial-of-service impact.

## 4. Password policy for users

Human-chosen passwords have a very different distribution from machine-generated random strings. Length is a necessary consideration, yet adding many character-composition rules does not ensure users create unpredictable secrets. Password creation policies, verifier protection, and attempt controls must be combined.

### 4.1. Example input policy

Suppose the system accepts user passwords and selects the following requirements across all create, change, and reset paths:

| ID | Sample requirement | Acceptance method |
|---|---|---|
| CR-PW-01 | Passwords are 15 to 128 Unicode code points after NFC normalization | Test boundary lengths 14, 15, 128, 129; test accented characters and characters outside the BMP |
| CR-PW-02 | Preserve leading, trailing, and internal whitespace; do not fold uppercase to lowercase | Two passwords differing only in whitespace or case must remain distinct after the chosen normalization flow |
| CR-PW-03 | Allow pasting and password managers across interfaces supporting password entry | Verify paste, autofill, and absence of JavaScript actively disabling them |
| CR-PW-04 | Reject values matching the disallowed password list per internally published matching rules | Test data containing common passwords and known leaked passwords must be rejected on all password-setting endpoints |
| CR-PW-05 | Do not force periodic rotation solely due to password age; require changes upon evidence of exposure, account recovery, or defined events | Passwords do not expire solely by age; mandatory change events are verified separately |
| CR-PW-06 | Do not silently truncate; check length server-side before resource-intensive derivation | Values exceeding the limit are explicitly rejected; the entire valid password participates in verification |

This is an illustrative configuration chosen by the design team, not a claim of compliance with a specific standard. If different obligations exist regarding length, rotation schedule, or character sets, clearly document the scope and applicable basis.

Unicode normalization is a choice that must be consistent across registration, sign-in, password change, and recovery. In the example above, the system uses NFC across all these paths. Never switch normalization algorithms for existing passwords without impact analysis and a migration strategy. Blocklist matching rules must also be defined independently; do not turn blocklist checking into an operation that alters the password prior to storage.

Character limits do not replace HTTP request size limits. The system still must reject oversized inputs before decoding, normalizing, or hashing to avoid unnecessary resource consumption.

### 4.2. Disallowed password list

The check list may include common passwords, strings directly related to the service name, and passwords with evidence of exposure. The policy must state the data source, update frequency, version distribution method, and responsible owner.

Never send plaintext passwords to an external service to check whether a password has been leaked. Internal datasets or an evaluated privacy-preserving lookup mechanism can be used. Even sending partial hashes or derived data must be evaluated for privacy and linkability.

If the check source is unavailable, define concrete behavior. For example: use the most recent local dataset up to 24 hours old for new password creation; if expired, temporarily reject password creation or change with a retryable error message. Do not automatically block all valid existing sign-ins solely because the blocklist service fails.

### 4.3. Storing and verifying passwords

A verifier does not need to recover the original password. Thus, the storage requirement must be to store a value derived from the password using a suitable function, with a unique salt per record and algorithm/parameter metadata for upgrades. Reversible encryption should not be used as the storage mechanism for regular sign-in passwords.

An implementation requirement can be written:

> **CR-PW-STORE-01:** The authentication service must store password verifiers using a purpose-built derivation function, such as Argon2id with a configuration approved via performance benchmarking and attack-cost analysis. Each password set must use a unique random salt. Never store plaintext passwords in databases, logs, traces, events, or support replicas.

Do not set a single hash parameter set and treat it as immutable. Implementation records must document the algorithm, version, CPU/memory cost, latency on real hardware, and load capacity under mass sign-in attempts. When changing configurations, verifiers can be upgraded after a valid authentication; all users' passwords cannot be reconstructed from old hashes for bulk re-hashing.

A pepper, if used, is an additional secret kept separate from the verifier database. It does not replace a salt. The design must state where the pepper is stored, access permissions, versioning, and handling if the pepper is compromised or lost. Changing the pepper for password hashes may require users to reauthenticate or reset passwords; do not promise instant rotation of all peppers without the original passwords.

### 4.4. Limiting authentication attempts

Password policy must link to online guessing resistance requirements. Limits are needed per account, request source, and aggregated signals to prevent attackers from bypassing limits via multiple IP addresses or causing mass account lockouts.

An illustrative configuration is: after 5 failures within 10 minutes on an account, progressively delay subsequent attempts up to 30 seconds each; simultaneously apply per-source rate limits and detect password spraying across multiple accounts. Actual values must be tested against expected load and denial-of-service risk. Never use thread-blocking sleep per request as the default way to implement delays.

Public error messages for failed sign-in attempts should avoid disclosing whether the account exists. Internally, causes still need differentiation for investigation, with controlled data access. When handling non-existent accounts, design the response path to avoid obvious disparities in content, status codes, or processing time.

## 5. Requirements by credential type

### 5.1. Passkeys and security keys

For WebAuthn-based passkeys, the server stores the public key and necessary registration data; the authenticator manages the private key. Using this method requires full verification requirements, not merely checking that a signature is valid.

- Challenges must be randomly generated, transaction-bound, time-limited, and single-use.
- The verifier must check the challenge, origin, RP ID, and authenticator data against the configured context.
- If policy requires user verification, the verifier must check the user verification result. Do not equate touching a device with user verification.
- Registering additional authenticators or removing them must require appropriate reauthentication and generate an audit event.
- Ecosystem-synced keys and device-bound keys must be classified according to system assurance needs; do not assume they share the same properties.

Biometrics may be how the device verifies the user locally; the application does not inherently receive or need to store biometric templates. If a product separately collects biometric data, that is a distinct data flow requiring corresponding protection requirements.

### 5.2. OTPs and recovery codes

TOTP seeds must be kept secret because the verifier needs them to check codes. Unlike passwords, storing only a hash of the seed generally does not allow TOTP verification. Requirements should specify seed encryption, decryption key management, and restricting access to components authorized to use the seed.

For TOTP, limit attempt counts, define the accepted time-step window, and prevent reusing an already-verified code within its validity window. Manually entered OTPs can be relayed through phishing sites; do not classify them as phishing-resistant merely because codes change rapidly.

Recovery codes must be randomly generated with sufficient unpredictability for the usage model, displayed only via a protected issuance flow, and stored as appropriate verifiers. Each code is single-use; generating a new batch must invalidate the old batch. Code consumption must be atomic so two concurrent requests cannot both succeed using one code.

### 5.3. API keys and service secrets

Machine credentials have no reason to be memorable. For example, a system can generate an API key secret from 32 random bytes using a cryptographic random generator, corresponding to 256 bits before encoding. Environment prefixes or public key IDs must not be counted toward that randomness.

Minimum requirements should include:

- Each integration has a dedicated identity or credential, with an accountable owner and usage purpose.
- Secrets do not appear in URLs, source code, public configuration files, or logs; applications obtain secrets via appropriate secrets management channels.
- Keys are scoped to the necessary environment, permissions, and resources. Successful authentication does not automatically grant all access rights.
- Record creation timestamp, last used timestamp, expiration if applicable, and revocation status.
- If only checking whether a random secret matches, store a suitable digest or HMAC rather than a readable secret; compare verifier values in a manner avoiding exploitable timing leaks.
- If the system must use a secret to authenticate to a third party, use a decryptable store with narrow access permissions; do not apply a "hash-only" rule to a case where retrieving the secret is required.

Static API keys are typically bearer credentials. A private key used to sign challenges or prove possession has a different model; specify algorithms, proof protocols, key management, and replay protection accordingly.

For services able to use workload identities and automatically issued short-lived credentials, policy should specify lifetime, audience, issuance conditions, and how issuance stops when the workload loses authorization. Short-lived credentials still require audience checks, usage permissions, and leak handling.

## 6. Full credential lifecycle management

A policy checking only at creation time misses many exploitable moments. The states below form an illustrative model; development teams may represent them differently but must preserve state transition conditions.

```mermaid
stateDiagram-v2
    [*] --> Pending: Initiate issuance request
    Pending --> Active: Verify permissions and activate
    Pending --> Expired: Activation expired
    Active --> Replaced: Replacement completed
    Active --> Revoked: Revoked or suspected compromise
    Active --> Expired: Applicable lifetime ended
    Replaced --> [*]
    Revoked --> [*]
    Expired --> [*]
```

An expired state does not mean every credential must share the same expiration schedule. For instance, user passwords in the illustrative policy do not expire solely by age; integration keys may have an expiration lifetime. A revoked credential must never be re-enabled merely to support rollback. A new credential must be issued after verifying permitting conditions.

| Stage | Conditions and behaviors to specify | Testable evidence |
|---|---|---|
| Issuance | Who is authorized to issue, what identity must be proved, which channel delivers it | Unauthorized requests rejected; events record initiator |
| Activation | Activation tokens are time-limited, purpose-bound, and single-use | Expired, wrong-purpose, or already-used tokens fail to activate |
| Usage | Only authenticate active credentials matching environment and context | Test keys fail to authenticate in production |
| Replacement | Reauthentication, verifying new credential, and deciding overlap duration | Keys can rotate without losing the ability to revoke the old key |
| Revocation | Stop accepting within SLA, propagate to caches and deployment regions | Cross-region tests measured from revocation record timestamp |
| Recovery | Re-verification, never disclosing old secrets, applying appropriate assurance level | Callers lacking sufficient evidence cannot set new credentials |
| Retention end | Purge secret material per data and backup policies | Audit records hold no secrets; restore procedures still honor revocations |

### 6.1. Overlapping key rotation

For service integrations, up to two active keys may be permitted during rotation, with an overlap window such as 24 hours. The owner creates a new key, deploys it to callers, verifies traffic using the new key ID, and then revokes the old key. Once the window ends, the old key must be rejected per specified rules.

If the old key is suspected of compromise, do not maintain a normal overlap window purely for operational convenience. Incident response procedures must enable immediate revocation and coordinate service recovery. Policy must distinguish planned rotation from incident-driven replacement.

### 6.2. Revocation in distributed systems

Revocation requirements must identify the enforcement units: root credentials, issued tokens, browser sessions, and further-issuance rights may require different actions. A self-contained access token may continue to be accepted until expiration if verifiers only check signature and expiry.

If the goal is stopping all access within 60 seconds while access tokens live 30 minutes, the architecture must add mechanisms to meet the goal—such as state checks, revocation lists, or suitable invalidation. Disconnection from the state store must be tested; do not assume emitting a revocation event means everywhere has enforced it.

## 7. Recovery and changing authentication factors

Account recovery is an authentication path empowered to set a new credential. If this path only requires answering guessable questions, all strong primary sign-in requirements can be bypassed.

An illustrative set of requirements:

| ID | Requirement |
|---|---|
| CR-REC-01 | Password reset tokens are generated via a cryptographic random generator, bound to account and purpose, expire in 15 minutes, and succeed only once |
| CR-REC-02 | Token use and consumed-status update must be atomic; two concurrent requests succeed at most once |
| CR-REC-03 | Recovery request API returns a public message not disclosing account existence; apply rate limits to both sending and token checking |
| CR-REC-04 | Password reset does not disable MFA; MFA factor recovery has a separate process and evidence |
| CR-REC-05 | Upon successful password change, invalidate existing password reset tokens for the account; apply session policies based on change reason |
| CR-REC-06 | Send credential change notifications to a previously verified channel; events contain neither new secrets nor recovery tokens |
| CR-REC-07 | Changing or adding factors for privileged accounts requires reauthentication with an approved method; an open session alone is insufficient |

The 15-minute expiration is an illustrative value. The specification must state when expiration starts, how resend requests are handled, and the scope of invalidated tokens. For example: a new recovery request may replace an old token, yet must not invalidate the current password just because an arbitrary person requested an email.

If tokens travel in links, do not load third-party resources that might receive the link via referrer; strip tokens from access logs, analytics, and traces. The system also needs to decide how to handle email link scanners: opening a page via GET should not auto-consume the token or change the credential; completion must be tied to a protected confirmation action.

Manual support workflows must clearly document identity evidence, approval roles, audit logs, and when dual control is required. Support staff must never ask users to read out passwords, active OTP codes, or provide TOTP seeds. Emergency accounts must have owners, credential custody procedures, alerts upon usage, and post-use review processes.

## 8. Architectural, data, and logging constraints

Policies must be enforced at an authoritative server component. UI validation provides early feedback but never replaces API enforcement. Enumerate all credential write paths so registration checks thoroughly while admin APIs or data imports do not bypass rules.

A password change flow can be specified at the responsibility level as follows:

```text
User submits password change request
  -> Verify session, reauthentication, and change permissions
  -> Apply size limits, normalization, and policy checks
  -> Derive new verifier with approved salt and configuration
  -> Update verifier and credential version consistently
  -> Apply rules to recovery tokens and issued sessions
  -> Log secret-redacted event and send change notification
```

If the database update succeeds but notification delivery fails, a retry mechanism with clear state is needed; do not let an email delivery error cause the UI to claim the password was not changed when the system already changed it. Consistency goals and response times must translate into requirements for transactions, queues, or appropriate event mechanisms.

### Data permitted for storage and data to exclude from logs

| Data | Illustrative handling |
|---|---|
| Credential ID, type, owner, status, creation and last-used timestamps | Used for inventory; restrict view permissions and retention duration |
| Password verifier, salt, and parameters | Store in authentication store; do not place in application logs |
| Passkey public key and necessary registration data | Store for verification; do not treat as a private key |
| TOTP seed, private keys, or retrievable secrets | Encrypt and control usage rights per key management design |
| Passwords, OTPs, recovery codes, reset tokens, Authorization headers | Exclude from logs, traces, analytics data, and error messages |
| Creation, replacement, anomalous failure, and revocation events | Record subject, object, outcome, timestamp, correlation ID, and categorized reason |

Do not inspect only logs written by the application itself. Reverse proxies, gateways, observability tools, error pages, and support systems can all copy requests. Secret redaction must occur before data enters these systems.

Backups containing authentication data are also within protection scope. If restoring an old backup, credentials revoked after the backup timestamp must not automatically reactivate. Designs may use an independent revocation history or mandatory reconciliation before reopening the service. This scenario must be tested as a recovery requirement rather than only verifying that the database restores cleanly.

## 9. Illustrative policy profile for a product

Suppose a product has enterprise users, administrators, and API integrations. A policy profile might include the following decisions. All table values are design assumptions to illustrate how to specify requirements and must be tuned to the actual threat model.

| Group | Methods and conditions | Lifecycle and response |
|---|---|---|
| Regular users | Password per CR-PW or passkey; changing sensitive info requires reauthentication | No password rotation by age alone; revoke and recover upon evidence of compromise |
| Production administrators | Use approved phishing-resistant methods; all fallback paths commensurately controlled | Revoke access upon role departure; alert when enrolling additional authenticators |
| External integrations | Dedicated key per integration, secret from 32 random bytes, scoped permissions and environment | 90-day key lifetime; warn 14 days ahead; up to 24-hour overlap for planned rotation |
| Internal workloads | Workload identity and automated credentials with at most 15-minute lifetime | Stop issuing when workload loses authorization; handle issued credentials via lifetime and revocation mechanisms |
| Emergency accounts | Credentials kept in controlled vault with checkout workflow and approved authentication method | Alert on every use; rotate credentials and review activity after use |

If integration keys have a 90-day lifetime, documentation must identify the component enforcing expiration and how overdue integrations are handled. Sending reminders while still accepting expired keys fails the expiration requirement.

Exceptions require an ID, owner, rationale, accepted risk, compensating controls, approver, and end date. For example, a legacy integration granted 14 extra days to migrate keys must have bounded scope, extra monitoring, and a mandatory revocation deadline. Do not turn exceptions into permanent flags in the database.

## 10. Linking requirements to risks and test criteria

A list of rules is only useful in development when it is clear who enforces them and how they are proved. The matrix below illustrates tracing from risk to architecture and acceptance.

| Risk | Requirement | Enforcement point | Acceptance evidence |
|---|---|---|---|
| R-01: common passwords used | CR-PW-01, CR-PW-04 | Password management service | Test registration, change, reset, and admin APIs with the same boundary dataset |
| R-02: verifier database leaked | CR-PW-STORE-01 | Authentication store and derivation service | Inspect record structure, unique salts, algorithm config, and access controls |
| R-03: privileged account phishing | Require phishing-resistant method for admins | Identity provider and verifier | Test wrong origin/RP ID rejection; verify recovery and fallback paths |
| R-04: exposed key remains usable | CR-REV-01 | Credential service, gateway, and cache | Measure new requests across all regions after revocation, even with cached old entries |
| R-05: takeover via recovery | CR-REC-01 to CR-REC-07 | Recovery API, factor service, and notifications | Wrong-purpose/expired tokens rejected; concurrent race succeeds at most once |
| R-06: secret leaked via observability | Secret filtering rules | App, gateway, traces, and analytics | Send tagged synthetic secrets in test environment and check all log-capable sinks |
| R-07: restore revives old keys | Revocation reconciliation upon restore | Recovery procedure and state store | Restore pre-revocation backup and verify key remains rejected |

### Sample acceptance scenarios in Given–When–Then

```gherkin
Scenario: Do not truncate passwords
  Given policy limits maximum to 128 Unicode code points after NFC
  When a user submits a 129-code-point password via the password change API
  Then the API rejects due to exceeding the limit
  And the existing verifier is unchanged

Scenario: Recovery code is single-use under contention
  Given a valid, unused recovery code
  When two valid requests submit the same code concurrently
  Then at most one request completes recovery successfully
  And the code cannot be used for a subsequent recovery

Scenario: Revocation takes effect on authentication caches
  Given an active API key used across all regions
  When the revocation action is recorded successfully at time T0
  Then all new requests using the key at or after T0 plus 60 seconds are rejected
  And the audit event logs the key ID without logging the secret

Scenario: Password reset does not remove second factor
  Given an account with MFA and a valid password reset token
  When the user successfully resets the password
  Then signing in with the new password still requires MFA
  And remaining password reset tokens can no longer be used
```

Beyond direct success and failure scenarios, test time boundaries, concurrency races, disconnections, operational permissions, and rarely used API paths. For performance tests, use synthetic secrets and authorized test environments; never record real credentials as evidence.

## 11. Common specification mistakes

| Phrasing or decision | Why it is insufficient | How to clarify |
|---|---|---|
| "Passwords must be complex" | Lacks concrete thresholds and handling rules | Specify length, normalization, blocklist, input limits, and enforcement point |
| "Rotate every secret monthly" | Fails to distinguish user passwords from automated keys; gives no rationale | Select by credential type, risk, automation capability, and compromise events |
| "Hash all secrets" | Some secrets must be retrieved to use or verify | Distinguish one-way verifiers from data requiring decryptable encryption |
| "Having MFA prevents phishing" | OTPs can be harvested and relayed | Specify method, protocol binding, and required assurance level |
| "Key revoked so sessions definitely expired" | Tokens or sessions may be verified independently | Include separate requirements for issued tokens, sessions, and convergence time |
| "Password changed proves user controls account" | Session or recovery email may already be compromised | Reauthenticate and recover per threat model, notifying via trusted channels |
| "Validating on the signup form is enough" | Reset paths, admin APIs, or data imports may bypass it | Centralize rules server-side and inventory all credential write paths |
| "Log full requests for easy debugging" | Secrets spread into logs, traces, and support systems | Log reference IDs and needed events; strip secrets prior to output |

## 12. Specification deliverables

After building a credential policy, the development team should have a documentation set sufficient for design and acceptance:

1. Inventory of subjects, credential types, environments, and authoritative managers.
2. Requirements with IDs, source risks, measurable values, and selection rationale.
3. Lifecycle of issuance, usage, replacement, revocation, and recovery, including related tokens or sessions.
4. Decisions on verifiers, secrets vaults, access permissions, log filtering, and data recovery.
5. Matrix linking requirements to enforcement components, owners, and test criteria.
6. List of time-bounded exceptions and events triggering policy review.

The policy must be reviewed whenever new authentication methods are introduced, identity architecture changes, the threat model shifts, a credential compromise is detected, or applicable obligations change. The objective of specification is to make every credential protection decision observable behavior: what the system accepts, what it rejects, within what timeframe, and what evidence proves it.
