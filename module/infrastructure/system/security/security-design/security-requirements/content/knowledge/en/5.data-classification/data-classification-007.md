# Authentication Data

## 1. Lesson objectives and scope

Authentication data is data used to prove, verify, or maintain confirmation of the identity of a user, service, or device. This group includes passwords, password verification data, authenticator keys, recovery codes, tokens, and session information. Some components are secrets; some may be public yet must be strictly protected for integrity.

In the **Data Classification** chapter of the security requirements module, the goal is to identify which data can grant access privileges, the consequences of exposure or modification, and concrete requirements to control those consequences.

After this lesson, you can:

- Distinguish identifiers, authentication secrets, verification data, and session information.
- Classify by impersonation capability, permission scope, validity duration, and revocability.
- Specify requirements for storage, transmission, authorization, logging, rotation, and recovery.
- Link requirements to risks, architectural components, and test criteria.
- Handle exposure incidents without resurrecting revoked credentials.

Classification tier names and time thresholds in this lesson are **illustrative conventions**, needing confirmation from system owners before application. The lesson does not prescribe a single universal cryptographic configuration for every system.

## 2. Distinguishing types of authentication-related data

### 2.1. An identifier is not authentication evidence

Usernames, user IDs, or application IDs indicate which subject is being referenced. They are generally insufficient to prove the request sender is that subject.

For example:

- A learner ID indicates which account is being accessed.
- A password and an additional factor can be used to authenticate the account.
- A session cookie lets the system correlate subsequent requests with an authenticated session.
- Roles and permission policies determine what that session is permitted to do.

**Authentication** answers which identity has been verified. **Authorization** answers which actions that identity is allowed to perform on which resources. A valid token does not automatically grant all privileges in the system.

Identifiers may still be private or sensitive data in specific contexts. Not being an authentication secret does not make an identifier public data by default.

### 2.2. Categorization table

| Data category | Examples | Properties needing attention |
| --- | --- | --- |
| User-known secrets | Passwords, PINs within an authenticator's scope | Exposure aids impersonation; must consider mechanisms and attempt limits |
| Password verification data | Password-derived digests, salts, and associated parameters | Not the raw password, yet can be used for offline guessing |
| Shared authenticator secrets | Seeds generating time-based one-time codes | Exposure can allow generating valid codes in the future |
| Authenticator private keys | Private keys used to sign login assertions | Must protect against copying or unauthorized use |
| Public verification data | Public keys bound to accounts | Does not need hiding like private keys, yet must prevent unauthorized replacement |
| One-time and recovery codes | Password reset codes, account recovery codes | Typically time-limited or single-use secrets |
| Tokens and session info | Session ID, access token, refresh token | Some types allow the bearer to exercise rights without re-entering passwords |
| Service credentials | API keys, client secrets, workload login keys | Classify by actual granted permissions, not by name |
| Auth management data | Authenticator bindings, revocation state, key versions | Unauthorized edits can create account takeover paths |
| Evidence and events | Login outcome, timestamp, method used | Must suffice for investigation without becoming a secret store |

A key used to encrypt business data is not automatically authentication data. Classify by actual function: signing identity assertions, authenticating services, encrypting data, or serving multiple functions simultaneously.

### 2.3. Differences directly affecting requirements

**Password hashes are not publishable data.** If attackers obtain verification data, they can try guessing passwords without passing through the application's login rate limits. Therefore, verification stores require authorization, copy protection, and access controls like a sensitive asset.

**Salts are not secrets.** Salts must be generated and used properly in password verification mechanisms to reduce reuse of guessing work across records. Keeping a salt secret does not substitute for a suitable password derivation algorithm.

**Public keys do not need hiding like private keys.** However, if an unauthorized party replaces the public key bound to an account with their own key, the system may authenticate the wrong subject. In this case, the integrity of the account-to-key binding is paramount.

**A signed token does not mean an encrypted token.** Payload content of a signed-only token may be readable. Moreover, a token can still be a secret requiring protection if a bearer can use it to execute requests.

**ID tokens, access tokens, and refresh tokens serve different purposes.** Receiving components must verify token type and intended use. Never accept a token for every API merely because signature verification succeeded.

## 3. Classifying by privilege-granting capability and consequences

### 3.1. Do not use a single label for all authentication data

A system might use illustrative tiers such as "confidential" and "strictly restricted." Specific tiers must rest on impact, not solely on field names.

| Classification question | Meaning for requirements |
| --- | --- |
| Who can someone holding the data impersonate? | Identifies affected identities and resources |
| What extra factors or conditions are needed to use it? | Assesses whether the data alone suffices for takeover or is partial evidence |
| How broad are the granted privileges? | Distinguishes reading one resource from administering multiple environments |
| Can it be reused or replayed? | Defines usage limits, lifetime, and anti-replay mechanisms |
| Can it mint additional credentials? | Identifies root secrets or tokens capable of extending access |
| How quickly can it be revoked? | Sets revocation targets and checks across caches, sessions, and dependent services |
| Can altering the data take over an account? | Protects authenticator bindings, recovery channels, and account status |
| If the data is lost, who gets locked out? | Sets availability, recovery, and emergency administration paths |

For example, a read-only API key for a test dataset and a token-signing key for all users have vastly different blast radii. Both are secrets, yet they should not share the same access audience or incident handling procedure.

### 3.2. Evaluating confidentiality, integrity, and availability

- **Confidentiality:** consequences when credentials or verification data are exposed.
- **Integrity:** consequences when key bindings, verification parameters, token issuance policies, or revocation states are altered.
- **Availability:** consequences when users, services, or recovery workflows cannot authenticate in time.

Example:

| Data asset | Confidentiality | Integrity | Availability |
| --- | --- | --- | --- |
| Password verification data | High because it supports offline guessing | High because it can be swapped with an attacker's verification data | Tied to login capability |
| Registered public keys | Not necessarily secret | High because wrong bindings can cause impersonation | Tied to authenticator usability |
| Refresh tokens | High when possession permits exchanging tokens | High for bindings, status, and expiration | Tied to session continuity |
| Revocation lists | May hold operational data requiring restriction | High because deletion or tampering can reopen access | Depends on how services check revocation |
| Token issuer signing keys | Very high blast radius if used to forge tokens | High for usage configuration and key bindings | Can affect the entire login flow |

Levels in the table describe typical scenario impacts and do not replace actual permission and architectural analysis.

### 3.3. Considering derived data and copies

Authentication data can appear outside the primary store:

- Request headers, cookies, and URL parameters.
- Reverse proxy logs, distributed traces, and error reports.
- Screenshots, support tickets, and investigation exports.
- Caches, configuration files, environment variables, and deployment images.
- Snapshots, backups, and recovery environments.
- Authenticator registration QR codes or key-export bundles.

Encoding a secret into a formatted string, such as Base64, does not reduce its sensitivity. Partially masking a string is also insufficient if the remainder is still usable or leaks unnecessary information.

## 4. Profiling authentication data

A record should support both design and operations:

| Field | Content to record |
| --- | --- |
| Data ID | Stable identifier linking risks, requirements, and tests |
| Function | Login, session maintenance, service authentication, account recovery |
| Owner | Party accountable for purpose and impact level |
| Related subjects | Users, applications, workloads, devices, or issuers |
| Data type | Secrets, verification data, public keys, revocation state |
| Granted privileges | Resource scope, actions, environment, and delegation capability |
| Where it appears | Authenticators, browsers, APIs, secret stores, backups, log paths |
| Protection method | One-way hashing/derivation, encryption, key-usage restrictions, authorization |
| Lifetime | Validity duration, expiration conditions, and usage count |
| Revocation | Trigger conditions, enforcement points, and maximum latency |
| Rotation | Actor, distribution method, and transition overlap window if any |
| Recovery and deletion | Recovery sources, data needing invalidation, and disposal timing |
| Evidence | Configurations, events, and test results permitted for storage |

Never record raw secret values in the catalog. Store references and governance metadata instead:

```json
{
  "credentialId": "CRED-SVC-017",
  "owner": "grading-service",
  "kind": "SERVICE_CREDENTIAL",
  "environment": "production",
  "secretReference": "secret-store/grading/upstream",
  "allowedAudience": "submission-api",
  "allowedActions": ["submission.read-assigned"],
  "revocationProcedureId": "PROC-CRED-REVOKE"
}
```

A reference is not the secret value, yet it can still reveal infrastructure structure. The catalog must have appropriate access rights. Fields in this example describe policy and do not enforce policy on their own.

## 5. Lifecycle handling requirements

### 5.1. Creation, issuance, and registration

The system must define who creates credentials, how randomness quality is ensured when needed, how they bind to subjects, and the delivery channel.

Principles to translate into concrete requirements:

- Do not share one secret across multiple services or environments when independent revocation is required.
- Never generate tokens or keys using predictable randomness.
- Never store plaintext passwords just to be able to resend them to users.
- For recovery codes, define lifetime, usage count, and attempt limits.
- Registering, replacing, or adding authenticators must involve sufficiently strong identity checks and appropriate notifications.
- Do not assume an active logged-in session is always sufficient to change all factors or recovery channels.

Account recovery is a high-impact authentication path. If support workflows allow bypassing all controls using easily known information, strong login mechanisms lose their value.

### 5.2. Storage by data function

Do not use one storage method for every type:

- **Passwords:** use a one-way password derivation mechanism compliant with cryptographic policy, with per-record salt and managed parameters. A plain fast hash is not a suitable password-storage mechanism.
- **Reusable secrets:** such as TOTP seeds or client secrets needed by the system must be protected with encryption and proper access permissions if stored recoverably.
- **Private keys:** prioritize controlling key usage capability and key exportability per architectural requirements; do not merely protect the file holding the key.
- **Comparison-only tokens or codes:** may store verification digests instead of raw values if design permits. For codes with small value spaces, still account for offline guessing and attempt limits.
- **Public keys and metadata:** protect integrity of bindings, update sources, and change history.

If an additional server-side secret (pepper) is used in password verification, that secret must have its own owner, storage location, and rotation plan. Never invent custom cryptographic algorithms to replace chosen mechanisms.

### 5.3. Transmission and usage

Secrets must traverse protected channels to verified endpoints. Never place passwords, access tokens, refresh tokens, or recovery codes in URLs because they can spread to browser history, logs, and intermediaries.

For tokens, receiving components must verify conditions appropriate to the token type: authenticity, issuer, audience, expiration, purpose, and permission scope. Passing signature verification is only one part of this process.

For browser sessions, specify cookie policies, client-side script access, cookie transmission, and request forgery protections fitting the application flow. Cookie attributes help reduce risk but do not replace authorization or all attack controls.

### 5.4. Expiration, revocation, and rotation

Three operations carry distinct meanings:

- **Expiration:** credentials are no longer accepted after a defined milestone.
- **Revocation:** invalidation before or outside expiration due to administrative events or incidents.
- **Rotation:** replacement with new values or keys via a controlled procedure.

A self-contained signed token may still be accepted until expiration if services lack a revocation-awareness mechanism. Therefore, revocation requirements must be designed down to every verification point, not just recorded as state on the login server.

An overlap period between old and new keys may be suitable for planned rotations. If the old key was compromised, do not continue accepting it on the routine transition schedule by default.

### 5.5. Backup, recovery, and disposal

Backups containing verification data, seeds, or keys must be classified and access-restricted accordingly. Having backups does not mean all authentication data should be restored verbatim.

Decide:

- Which sessions, tokens, and recovery codes must be invalidated upon recovery?
- Which source determines locked accounts and revoked credentials?
- Can decryption keys be accessed independently of the failed component?
- How to prevent restoring compromised keys or removed authenticator bindings?
- Upon account disposal, which copies persist and when do they expire?

Availability must go hand-in-hand with accuracy of identities and permissions after recovery.

## 6. Example: authentication for a learning platform

### 6.1. Context

A learning platform has:

- Learners logging in with passwords and optionally registering additional factors.
- User sessions maintained by tokens per chosen design.
- A grading service calling APIs to fetch assigned submissions using a service identity.
- Support staff handling account recovery requests.
- An audit system receiving login events and authentication-data changes.

Data groups are assigned IDs:

| ID | Data | What must be protected |
| --- | --- | --- |
| AUTH-D01 | Password verification data | Prevent theft for offline guessing, unauthorized edits, or out-of-scope export |
| AUTH-D02 | MFA seeds and recovery codes | Prevent forged code generation, reuse, and leakage via support |
| AUTH-D03 | Session tokens and refresh tokens | Prevent unauthorized use, replay, and continued access post-revocation |
| AUTH-D04 | Grading service credentials | Restrict permitted APIs, actions, and accessible submissions |
| AUTH-D05 | Token signing keys and verification key bindings | Prevent forged issuance and trust-source tampering |
| AUTH-D06 | Authenticator bindings, account state, and revocations | Prevent account takeover via config tampering or stale data restore |
| AUTH-D07 | Authentication audit events | Sufficient for investigation; must not contain secrets or sensitive verification data |

In this scenario, the organization sets illustrative targets:

- User session revocation takes effect across all APIs within at most **5 minutes** of successful recording at the authoritative source.
- Service credential revocation takes effect within at most **5 minutes** measured the same way.
- Password reset codes have a maximum lifetime of **15 minutes** and succeed **once only**.
- Audit events reach the central store within at most **2 minutes**.
- Authentication service recovers within **60 minutes** in the agreed drill scenario without reopening access using revoked data.

These thresholds are not defaults for every platform. If token lifetimes, synchronization lag, or cache cycles cannot satisfy them, the architecture must change or targets must be reviewed with proper authority.

### 6.2. Component and data flow diagram

```mermaid
flowchart LR
    U[Learner] --> A[Authentication service]
    A --> V[Verification and authenticator store]
    A --> K[Signing key service]
    A --> T[Sessions and revocation state]
    U --> P[Business API]
    P --> J[Token and permission check]
    J --> T
    G[Grading service] --> P
    G --> S[Service credential store or issuer]
    A --> L[Audit store]
    P --> L
    V --> B[Controlled backup]
    T --> B
```

The diagram shows logical responsibilities. APIs are not forced to call the state store directly on every request, provided the chosen verification approach meets the confirmed revocation limit.

The audit path receives only selected events. Passwords, one-time codes, tokens, and key values must not travel down this path.

## 7. Linking data to threat scenarios

| Risk ID | Scenario | Related data | Consequence |
| --- | --- | --- | --- |
| R-AUTH-01 | Verification store or backup read without authorization | AUTH-D01 | Offline password guessing and account takeover |
| R-AUTH-02 | Password reset code leaks into logs or support tickets | AUTH-D02 | Anyone with the code resets another person's password |
| R-AUTH-03 | Stolen token continues being accepted after revocation | AUTH-D03 | Prolonged unauthorized access |
| R-AUTH-04 | Service credentials shared across multiple environments | AUTH-D04 | One leak expands impact into production |
| R-AUTH-05 | Signing key or verification key config tampered with | AUTH-D05 | Forged tokens issued or accepted |
| R-AUTH-06 | Hijacked session used to add an attacker's authenticator | AUTH-D06 | Maintains account takeover even after password change |
| R-AUTH-07 | Old backup resurrects disabled accounts or keys | AUTH-D03, AUTH-D05, AUTH-D06 | Closed access rights are reopened |
| R-AUTH-08 | Support personnel read secrets or bypass verification | AUTH-D02, AUTH-D06 | Account takeover via recovery path |
| R-AUTH-09 | API accepts a validly signed token with wrong audience or purpose | AUTH-D03 | Token used outside granted scope |
| R-AUTH-10 | Unlimited guessing or unmonitored failures | AUTH-D01, AUTH-D02 | Increases guessing success or authentication flow abuse |

Do not assess only primary-store read likelihood. Also examine support channels, admin rights, test environments, recovery endpoints, and error collection flows.

## 8. Specifying verifiable requirements

### 8.1. Requirement template

Requirements may follow this structure:

> For [data and environment], [component] must [behavior or limit] when [condition], achieving [measurable outcome]. Verify via [test] and retain [evidence].

Each requirement should state an ID, applicable data, risks, implementing party, and acceptance owner. Words like "secure," "strong," or "fast" must be replaced with testable conditions.

### 8.2. SEC-AUTH-01 — Protecting password verification data

For AUTH-D01, the system must never store passwords in plaintext or in a reversible encrypted form allowing recovery of the original password. Each record must use an approved password derivation mechanism, unique salt, and policy-versioned parameters.

Only the verification component and approved jobs may access necessary data. Administrative APIs, user export features, and support interfaces must not return verification values.

- Risk: R-AUTH-01.
- Verification: create test accounts sharing the same password; inspect records, salts, mechanism version, parameters, and verification behavior.
- Attempt exporting accounts via routine support and admin roles; outputs must contain no passwords or verification digests.
- Check in-scope backups and support copies as well.
- Evidence: sanitized configuration, permission report, and test results; never attach real verification digests to reports.

Online login attempt rate limits must be specified separately; they do not protect a verification dataset that has already been exfiltrated.

### 8.3. SEC-AUTH-02 — Protecting reusable secrets

For AUTH-D02, AUTH-D04, and private keys in AUTH-D05, secret values must be stored or used via approved mechanisms with encryption or appropriate key protection. Value-read rights, usage rights, and policy-modification rights must be separated as supported by the architecture.

Support staff and routine application admin accounts must not retrieve TOTP seeds, client secrets, or private keys. If a registration UI must present a one-time secret, restrict recipient, display window, and prevent out-of-scope caching or logging.

- Risks: R-AUTH-02, R-AUTH-04, R-AUTH-05, R-AUTH-08.
- Verification: attempt reading or exporting secrets using unauthorized roles; must be rejected.
- Verify valid service identities still execute required functions properly.
- Inspect encryption mechanisms, key-usage rights, and backups containing corresponding data.
- Evidence: access policies, operation logs, and test results containing no secret values.

### 8.4. SEC-AUTH-03 — Time-limited single-use recovery codes

Password reset codes in the illustrative scenario must bind to the exact account and purpose, expire in at most 15 minutes, succeed once only, and be verified via suitably stored digests rather than plaintext if design allows.

Marking as used must prevent two concurrent requests from completing with one code. Code issuance and verification flows must enforce explicit numeric attempt limits in deployment policy; never rely on a short lifetime as the sole defense.

- Risks: R-AUTH-02, R-AUTH-08, R-AUTH-10.
- Verification: test expired, wrong-account, wrong-purpose, reused, and concurrent codes.
- Pass criteria: expired or out-of-scope codes are rejected; at most one request using a valid code succeeds.
- Exceed configured attempt limits to confirm rate limiting and event logging trigger.
- Evidence: test results with synthetic codes, policy configs, and secret-scrubbed events.

Numeric codes with small search spaces can be guessed offline if stored only with a fast hash. Verification storage design must account for this property, not merely "avoiding plaintext."

### 8.5. SEC-AUTH-04 — Validating tokens and permissions properly

Every API receiving AUTH-D03 must validate token type, authenticity, issuer, audience, expiration, and mandatory conditions per the chosen protocol. Afterward, the API must verify permissions for the action and resource.

Never accept a token merely because its payload is readable, well-formed, or validly signed. Tokens issued for another service, used for another purpose, or lacking sufficient scope must be rejected.

- Risk: R-AUTH-09.
- Verification: valid tokens with wrong audience, wrong purpose, expiration, or insufficient scope must fail to execute actions.
- Test tampered tokens or tokens failing that token type's verification checks.
- Positive test: correct identity and scope execute the intended action.
- Evidence: test case matrix, verification configs, and results; never store real tokens in reports.

### 8.6. SEC-AUTH-05 — End-to-end effective revocation

When an in-scope session or service credential is revoked at the authoritative source, all receiving APIs must reject its use within at most 5 minutes.

For fully revoked user sessions, associated refresh tokens must not be usable to issue new valid tokens contrary to the revocation decision. Requirements must cover state caches, multi-device sessions, and independent token verification services.

- Risks: R-AUTH-03, R-AUTH-04.
- Verification: confirm successful access, record revocation timestamp, then continue testing old credentials at every API.
- Attempt exchanging tokens via associated refresh paths after the revocation event.
- Pass criteria: all receiving endpoints stop accepting within the set limit.
- Evidence: revocation timestamp, last rejection time, list of receiving endpoints, and cache configuration.

Specify separately what happens when the state source is unreachable: which actions are blocked, which may continue under what limits, and how alerts fire. Never let a connection failure create an indefinite allow-all exception.

### 8.7. SEC-AUTH-06 — Changing authenticators and recovery paths

Adding, replacing, or removing authenticators, changing recovery channels, and resetting additional factors in AUTH-D06 must re-verify identity per approved policy for that change type.

An active session must not be treated as sufficient proof in all cases. Support channels must have dedicated verification procedures, restricted permissions, and auditing; staff must never ask users for passwords, active recovery codes, or one-time codes to log in on their behalf.

- Risks: R-AUTH-06, R-AUTH-08.
- Verification: use a session lacking re-verification to add an authenticator; operation must be denied.
- Use an out-of-authority support role to reset factors; must be denied.
- Confirm valid changes emit notifications via approved channels and produce audit events.
- Evidence: procedures, permission matrix, and test results containing no real recovery data.

### 8.8. SEC-AUTH-07 — Secret-free auditing

For AUTH-D07, successful or failed logins, session issuance or revocation, authenticator changes, key rotations, and recovery operations must record the subject or appropriate reference ID, timestamp, action type, result, and correlation ID.

Events must reach the central store within at most 2 minutes. Never write passwords, password verification digests, seeds, one-time codes, recovery codes, full tokens, or private keys into application logs, proxies, traces, or error reports.

- Risks: R-AUTH-02 and leakage via observability systems.
- Verification: use synthetic data with distinct markers across success and error flows; inspect every in-scope collection point.
- Trigger errors across layers to verify request payloads are not logged verbatim.
- Measure event delivery latency and test audit modification and deletion permissions.
- Evidence: list of logged fields, zero-leakage check results, and timestamps.

Filtering logs at one point is insufficient if proxies or crash reporters collect secrets elsewhere. User IDs, source addresses, and device traces also require appropriate access scope and retention limits.

### 8.9. SEC-AUTH-08 — Isolating service credentials

AUTH-D04 must have an identifier, owner, environment, audience, and duty-restricted permissions. The grading service may read only assigned submissions via the designated API; those credentials must not administer accounts or access other environments.

Credentials must not be embedded directly in source code, deployment images, or widely distributed config files. Issuance and distribution mechanisms must support revoking individual identities within the designed scope.

- Risk: R-AUTH-04.
- Verification: use the service identity against the right API requesting out-of-scope submissions, calling admin APIs, and calling other environments.
- Pass criteria: out-of-scope actions are rejected; fetching assigned submissions succeeds.
- Inspect deployment artifacts with appropriate data and procedures to confirm no embedded secrets.
- Evidence: permission matrix, provisioning configs, and test results.

### 8.10. SEC-AUTH-09 — Rotation and compromised-key handling

Every secret or key in AUTH-D04 and AUTH-D05 must have a replacement procedure, inventory of consumers, transition-end criteria, and checks confirming old values are no longer accepted.

For planned rotations, overlap windows must be defined and monitored. For compromised data, procedures must prioritize blocking unauthorized use per response targets rather than defaulting to the standard planned-rotation overlap window.

- Risks: R-AUTH-04, R-AUTH-05.
- Verification: rotate keys or secrets in a test environment and confirm valid consumers adopt the new value.
- After transition ends, test the old value at all relevant points; must be rejected.
- Drill a compromised signing-key scenario to check trust-source updates, handling of related tokens, and consistency across APIs.
- Evidence: consumer inventory, rotation timestamps, and test results without attaching keys.

### 8.11. SEC-AUTH-10 — Recovery without reactivating revoked data

The authentication service must recover within at most 60 minutes per the example drill scenario. Time is measured from incident declaration until valid logins and authorization checks meet acceptance criteria.

Before reopening the service, account status, authenticators, keys, and revocations must be reconciled against a protected up-to-date source or an approved safe invalidation plan applied. If an old session cannot be verified as still valid, never assume it is valid merely because it exists in a backup.

- Risk: R-AUTH-07.
- Verification: take a backup, then lock an account, revoke a session, and rotate a key in a test environment; restore from the older backup.
- Pass criteria: the locked account cannot log in, the revoked session cannot call APIs, and the old key is disabled per current decisions.
- Confirm valid users retain controlled authentication or recovery paths.
- Evidence: drill report, timestamps, and state verification results.

RPO targets for registration data must be confirmed separately. Backup RPO is no excuse for losing revocation state or reactivating compromised secrets.

## 9. Traceability from data to evidence

| Data | Primary risks | Requirements | Enforcement points | Primary evidence |
| --- | --- | --- | --- | --- |
| AUTH-D01 | R-AUTH-01 | SEC-AUTH-01 | Verification store, export permissions, backups | Storage mechanism checks and out-of-scope export tests |
| AUTH-D02 | R-AUTH-02, R-AUTH-10 | SEC-AUTH-02, SEC-AUTH-03 | Secret store, registration and recovery flows | Secret-read, expired, reused, and concurrent code tests |
| AUTH-D03 | R-AUTH-03, R-AUTH-09 | SEC-AUTH-04, SEC-AUTH-05 | Token verification, permissions, session state | Token matrix and revocation measurements across all APIs |
| AUTH-D04 | R-AUTH-04 | SEC-AUTH-08, SEC-AUTH-09 | Service identity issuance, APIs, secret distribution | Out-of-scope tests and post-rotation old-value tests |
| AUTH-D05 | R-AUTH-05 | SEC-AUTH-02, SEC-AUTH-09 | Key service and verification configs | Usage permission tests, key rotation, old-key invalidation |
| AUTH-D06 | R-AUTH-06, R-AUTH-08 | SEC-AUTH-06 | Authenticator management, support, recovery | Missing re-verification and over-authority tests |
| AUTH-D01 to AUTH-D06 | R-AUTH-07 | SEC-AUTH-10 | Backups and recovery environment | Drill confirming disabled data does not resurrect |
| AUTH-D07 | Log leakage | SEC-AUTH-07 | Apps, proxies, traces, and audit | Log field inspection and collection latency tests |

A traceability table does not replace real configurations or behavioral testing. It helps uncover data lacking requirements, requirements lacking enforcement points, and tests lacking evidence.

## 10. Designing tests without creating new leaks

### 10.1. Using synthetic data and testing error paths

Never put real people's passwords, tokens, or recovery codes into reports. Test accounts must have appropriate permissions and lifetimes; test data must be invalidated upon completion.

Case groups to cover:

| Group | Typical test cases |
| --- | --- |
| Identity | Correct subject, wrong subject, locked account, expired account |
| Token | Correct type, wrong type, wrong audience, expired, tampered, revoked |
| One-time code | Valid, wrong, expired, reused, concurrent, over attempt limit |
| Authorization | Right resource, out-of-scope, user permissions vs service permissions |
| Data changes | Missing re-verification, wrong role, authenticator swap, recovery channel swap |
| Observability | App errors, proxy errors, timeouts, and error reports leak no secrets |
| Operations | Stale caches, unreachable state source, key rotation, backup restore |

An end-to-end test scenario may be written:

```gherkin
Given a test account has an active session accessing two in-scope APIs
And the revocation timestamp is recorded at the authoritative source
When continuing to use the old session and attempting session refresh beyond 5 minutes
Then both APIs reject the revoked session after the deadline
And the refresh endpoint does not reissue privileges contrary to the revocation decision
And audit logs contain the correlation ID without tokens or secrets
```

Scenarios must measure actual timing at receiving endpoints, not merely check that clicking "Revoke" returns success.

### 10.2. Distinguishing levels of evidence

- **Design:** mechanisms exist meeting requirements and handling dependencies.
- **Configuration:** mechanisms are genuinely enabled with proper scope and parameters.
- **Behavior:** valid access succeeds; invalid access is denied.
- **Operations:** revocation, key rotation, alerting, and recovery meet targets under failure.

Checking algorithm names in config does not prove secrets do not leak into logs. Testing successful login does not prove recovery codes work only once.

## 11. Responding when authentication data exposure is suspected

Response sequence must match data type and privilege-granting capability:

1. **Determine scope:** which data was exposed, to whom, in which environment, and over what timeframe.
2. **Contain access:** block the leak path, restrict related permissions, and preserve evidence.
3. **Revoke or replace:** handle affected sessions, tokens, keys, and service credentials.
4. **Check persistence mechanisms:** review newly added authenticators, recovery channels, refresh tokens, and modified permissions.
5. **Handle copies:** inspect logs, error reports, support files, and backups within managed scope.
6. **Controlled recovery:** confirm valid identities retain access paths and revoked data does not resurrect.
7. **Record outcomes:** store events and decisions without copying secrets into incident records.

Changing a password does not automatically invalidate all sessions and tokens. Rotating a signing key does not automatically stop all APIs from trusting the old key. Deleting a secret from the current source-code version does not remediate historical copies or exfiltrated values. Each outcome requires separate verification.

## 12. Maintaining requirements across the development lifecycle

During design, determine data types, verification points, and revocation methods before choosing implementation details. If revocation targets are shorter than the architecture's propagation capability, resolve that conflict upfront.

During implementation, link every login, recovery, factor-change, token-issuance, and authorization endpoint to corresponding requirements. Proxy, trace, support, and error-reporting integrations also belong inside the authentication-data protection scope.

During deployment and operations, maintain inventories of owners, environments, consumers, and revocation procedures. Review whenever:

- New APIs or services accept the same credentials.
- Permissions are expanded, lifetimes extended, or token refresh flows changed.
- Authenticators or recovery channels are added.
- Secret stores, key services, or backup mechanisms change.
- Logging, error capture, or identity sync mechanisms change.
- An incident reveals a larger blast radius than expected.

When decommissioning an account, service, or environment, handle remaining permissions, secrets, sessions, keys, copies, and consumers. Do not stop merely because the main application was deleted.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating password hashes as non-sensitive data | Allows exporting or logging, aiding offline guessing | Classify and restrict verification data |
| Encrypting passwords so they can be resent | Enables bulk recovery of original passwords | Use one-way verification and reset flows |
| Keeping salt secret while using weak verification | Fails to address password-guessing risk | Choose appropriate derivation mechanisms and parameters |
| Treating public keys as needing no controls | Attackers swap key bindings to impersonate | Protect binding sources and integrity |
| Assuming signed tokens hide their contents | Puts private or secret info into payloads | Limit payload content and distinguish signing from encryption |
| Checking only token signatures | Accepts tokens with wrong audience or purpose | Validate all conditions and permissions |
| Changing passwords while ignoring active sessions | Unauthorized access continues | Specify revocation decisions and test end-to-end |
| Sharing one API key across multiple services | Hard to limit scope and rotate independently | Separate identities and permissions by duty |
| Logging full requests for debugging | Passwords, cookies, and tokens leak into logs | Selectively log fields and inspect all collection layers |
| Restoring old authentication data verbatim | Reactivates revoked accounts or keys | Reconcile current state before reopening service |
| Letting support bypass identity verification | Creates an alternative account takeover path | Limit recovery permissions, procedures, and evidence |

## 14. Self-practice exercise

A system has passwords, email reset codes, authenticator public keys, session tokens, an API key for an import tool, and login logs. Operations wants to copy the production database to a test environment to investigate a bug.

Complete the following steps:

1. Group the data into secrets, verification data, public data needing integrity protection, and operational data.
2. Explain why copies of password verification data still require protection.
3. Identify which data must not be copied verbatim to test environments and specify replacement with synthetic data or invalidation.
4. Write a requirement for time-limited, single-use password reset codes.
5. Write a token revocation requirement covering multiple APIs and caches.
6. Write a requirement protecting changes to public keys bound to accounts.
7. Design a test verifying logs contain no passwords, tokens, or recovery codes.
8. Design a recovery drill where locked accounts and revoked API keys remain unusable.

Self-check:

- Does each requirement include data, subject, condition, outcome, and evidence?
- Did you distinguish knowing an identifier from proving an identity?
- Can any data mint additional credentials or extend access?
- Is the revocation limit measured at the admin source or where requests are actually accepted?
- Were error paths, concurrent requests, and old copies tested?
- Could test reports inadvertently become a secret store?

## 15. Key takeaways

Authentication data must be classified by impersonation potential, granted privileges, lifetime, and blast radius. Secrets, verification data, and public keys have distinct protection needs; integrity of identity bindings is just as critical as confidentiality.

Good requirements cover the entire lifecycle: creation, storage, transmission, usage, revocation, replacement, logging, and recovery. Each requirement must tie to data, threat scenarios, architectural enforcement points, and evidence proving actual behavior meets confirmed conditions.
