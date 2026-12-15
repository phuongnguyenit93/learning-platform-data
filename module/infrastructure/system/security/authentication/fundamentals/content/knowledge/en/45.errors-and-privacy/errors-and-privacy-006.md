# Login privacy

## 1. What is privacy in login?

**Login privacy** is the practice of designing the sign-in flow so that only personal data necessary for authentication and account protection is collected, processed, shared, and retained. The flow must protect credential secrets, limit inference of identity or account state, control telemetry, and handle data transparently throughout the account lifecycle.

Login is often treated as a purely technical transaction: a user supplies an identifier and credential, the system verifies them, and a session is created. In reality, each step handles or generates sensitive data: email addresses, phone numbers, IP addresses, device identifiers, approximate locations, browser fingerprints, login timestamps, MFA methods, failure outcomes, tokens, session IDs, and recovery history. Over-collecting or mishandling this information turns an account-protection feature into a data-leakage source.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, login privacy directly ties into credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity proofing, and account recovery. The objective is ensuring the system accurately verifies principals without collecting superfluous data, revealing account state to unauthorized parties, or retaining authentication data longer than justified.

After this lesson, you will be able to:

- Identify personal data and authentication data generated during a login flow.
- Apply data minimization and purpose limitation.
- Distinguish secrets, personal data, security telemetry, and public identifiers.
- Design error messages that mitigate account enumeration.
- Protect passwords, OTPs, passkey metadata, tokens, and sessions from logs and analytics.
- Define retention, access control, and deletion policies for login data.
- Assess risks introduced by third-party SDKs, analytics, crash reporting, and support tooling.
- Address privacy across MFA, device recognition, risk scoring, and account recovery.
- Design useful audits without recording credentials or superfluous data.
- Test for privacy leakage across responses, URLs, logs, traces, backups, and data exports.

## 2. What types of data does login generate?

A login flow processes several distinct categories of data. Sensitivity varies, so purpose, source, recipients, and retention must be defined for each category.

| Data category | Examples | Privacy risks |
| --- | --- | --- |
| Account identifier | Email, username, phone number, customer ID | Links activity to a person or reveals account ownership |
| Authentication secret | Password, OTP, recovery code, client secret | Enables account takeover if exposed |
| Cryptographic material | Private key, signing key, token secret | Enables impersonation of principals or clients |
| Session/token | Session cookie, access token, refresh token, ID token | Enables replay or session hijacking |
| Device data | Device ID, model, OS version, app instance ID | Enables device tracking or cross-activity linkage |
| Network data | IP, ASN, proxy/VPN signals | Enables inference of location, organization, or behavior |
| Behavioral data | Login frequency, timestamps, input patterns | Enables behavioral profiling |
| Biometric data | Face/fingerprint template or verification outcome | Highly sensitive; difficult to revoke if leaked |
| Security events | Login success/failure, MFA challenge, recovery event | Reveals account state and habits |
| Support/audit data | Tickets, admin actions, correlation IDs | May expose identifying data or security history |

### 2.1. Classifying by sensitivity level

A practical classification:
- **Credential secrets:** passwords, OTPs, recovery codes, private keys, refresh tokens. Never log or share outside designated protective controls.
- **Session bearer material:** session cookies, access tokens, or reusable tokens. Treat identically to credentials.
- **Personal identifiers:** emails, phone numbers, linkable user IDs. Use only where required and limit visibility.
- **Security telemetry:** timestamps, outcomes, risk signals, IP or device metadata. Restrict purpose and retention.
- **Aggregated metrics:** failure counts over time or MFA adoption rates. Can reduce identifiability with proper aggregation and thresholds.
- **Public protocol metadata:** issuer, audience, algorithm, or key ID by design. Though non-secret, they can still reveal system architecture.

Never dismiss items as "purely technical data" to skip privacy review. IP addresses, device identifiers, and login histories can qualify as personal data depending on context and applicable law.

### 2.2. Data inventory and data flows

For each login endpoint, document:
- Input fields.
- Data sources.
- Processing purposes.
- Receiving components.
- Persisted data versus in-memory data.
- Vendors or SDKs receiving the data.
- Retention periods and deletion procedures.
- Roles/teams authorized for access.

Data flow mapping uncovers cases where passwords pass through analytics, emails appear in URLs, tokens land in crash reports, or IPs are stored indefinitely after their purpose ends.

## 3. Data minimization and purpose limitation

**Data minimization** requires collecting only data needed for a specified purpose. **Purpose limitation** requires using data strictly for compatible, disclosed, and authorized purposes.

Examples:
- If email suffices to identify an account, do not require date of birth just to log in.
- To detect credential stuffing, store bounded-retention counters and abuse signals rather than entire request payloads.
- To recognize registered devices, use a device credential reference or key ID instead of unneeded hardware fingerprinting.
- To measure MFA adoption, use aggregated statistics rather than retaining detailed per-prompt logs long term.
- To send sign-in alerts, use only verified contact channels and do not share login history with analytics vendors.

### 3.1. Progressive collection

Do not demand every data point upfront on the login screen. Collect data only when genuinely needed:
- Basic login needs an identifier and credential or authorization response.
- Risk-based authentication may examine certain device/network signals, governed by clear purpose and retention.
- Recovery may require additional proofing; request it only when recovery is invoked.
- MFA enrollment needs authenticator parameters, never stored biometric templates.
- Audits need actor, action, result, and correlation references, never raw credentials.

If a data field has no bearing on authentication, security, support, or defined valid obligations, consider dropping it.

### 3.2. Do not repurpose data beyond its scope

Data collected for fraud defense is not automatically permitted for advertising, behavioral analytics, or unrelated profiling. Before reusing data, evaluate purpose compatibility, transparency notices, processing bases, and user rights.

Never link login telemetry to marketing profiles solely because both systems share a customer ID.

## 4. Identifiers and account enumeration

Login endpoints can expose whether an email or username exists. Attackers submit batches of identifiers and compare responses, timings, or UI behavior to harvest account lists.

Unsafe response examples:
- "This email is not registered."
- "Wrong password for this existing account."
- "Account locked due to too many attempts."
- "This user has MFA enabled on phone ending in 1234."

These messages help attackers confirm account identities, states, and protective factors.

### 4.1. Response normalization

For failed logins, use a consistent external message such as "Unable to sign in with the provided credentials." Keep status and body structures identical for non-existent identifiers and wrong credentials unless an evaluated UX and threat model dictates otherwise.

Do not disclose:
- Whether the account exists.
- Whether the account is active, suspended, or pending.
- How many factors are registered.
- Full recovery emails/phone numbers.
- Exact failure counts or lockout thresholds.
- Which identity providers are linked.

Specific guidance can be shown once the user proves account control or through verified support workflows.

### 4.2. Timing and side channels

Even with identical messages, latency can differ. For instance:
- Non-existent accounts reject immediately.
- Existing accounts run expensive password hash verification.
- Disabled accounts take an early-return branch.
- MFA-enabled accounts trigger extra lookups or network calls.

Exploitable differences can be reduced via fake/dummy password verifiers, comparable execution paths, and rate limits. Strict microsecond parity is unnecessary, but side channels must be evaluated in your threat model.

Never use a dummy verifier significantly weaker than real password hashing; aim to avoid obvious gaps without exposing the endpoint to CPU exhaustion.

### 4.3. Recovery and registration also carry enumeration risks

These endpoints can also disclose account existence:
- Forgot password.
- Resend verification.
- MFA recovery.
- Invite acceptance.
- Account linking.
- Username availability.
- SSO discovery.

Use generic responses, cooldowns, and notifications sent strictly to registered channels. Never send notifications to an attacker-supplied address without a verified relationship to the account.

## 5. Protecting passwords and credential inputs

Passwords are user-supplied secrets that must be protected end-to-end from browser/app to verifier.

Principles:
- Transmit exclusively over TLS.
- Never log passwords in access logs, application logs, traces, or analytics.
- Never place passwords in URLs, query strings, or redirect parameters.
- Never store plaintext or reversibly encrypted passwords for verification.
- Use dedicated password hashing with unique salts and appropriate cost parameters.
- Restrict read access to the password verifier database.
- Prevent passwords from reaching third-party SDKs.
- Exclude passwords from crash reports and support bundles.
- Never persist passwords in client storage for custom autofill outside platform password managers.

### 5.1. Password hashing and privacy

Password verifiers typically contain a salt, a hash derived from the password, and algorithm parameters. Although hashes are not plaintext passwords, they remain high-value security assets because attackers can perform offline guessing if the database leaks.

Use appropriate password hashing algorithms such as Argon2id, scrypt, bcrypt, or PBKDF2 based on environment and standards. Choose sufficiently costly parameters backed by benchmarks and an upgrade plan. Never use unsalted or plain SHA-256 as a password hash.

Salts are not secret, but must be unique/random per algorithm requirements. If using a pepper, store it separately in a secret manager or HSM with rotation and recovery plans.

### 5.2. Never log login request bodies

Middleware that logs full request bodies can inadvertently capture:
- Passwords.
- OTPs.
- Recovery codes.
- New passwords during reset flows.
- Client secrets.
- Assertions or authorization codes.

Mark sensitive fields and redact them in the logging/tracing layer before serialization. Maintaining an allowlist of safe fields to log is far safer than maintaining a denylist of field names that can easily miss new inputs.

### 5.3. Password managers and autofill

Applications should support OS and browser password managers and autofill. Never force users to copy passwords via the clipboard or block pasting. Clipboards can be read by other apps or synced across devices; avoid copying credentials programmatically.

Do not capture autofilled values into analytics or event tracking. Never instrument password fields as ordinary inputs that record keystrokes or typing timings.

## 6. OTPs, MFA, and recovery codes

OTPs, TOTP, push approvals, and recovery codes are all sensitive authentication data.

Never log:
- OTPs sent via SMS or email.
- TOTP codes.
- TOTP seeds or provisioning URIs.
- Push approval secrets or challenge material.
- Recovery codes.
- Backup code sets.
- Enrollment QR codes containing secrets.

Audit logs may record events like "MFA verification succeeded" with factor type and correlation ID, but never the code values.

### 6.1. TOTP enrollment

TOTP secrets must be displayed during enrollment under strict controls. A QR code encodes the secret; anyone capturing it can generate future codes. Keep QR codes out of support screenshots, crash reports, and telemetry.

Post-enrollment:
- Store secrets encrypted with restricted access.
- Never send secrets to analytics.
- Issue one-time recovery codes and display them securely.
- Alert users when factors are added or removed.
- Never let support agents view TOTP seeds.

### 6.2. Push MFA privacy

Push notifications can reveal that a user is signing in, when, and on what device. Lock-screen notification content should stay minimal, avoiding excessive transaction or personal details.

Audits must distinguish approve, deny, timeout, and user-reported prompts. Never treat push delivery as proof of user approval.

### 6.3. Recovery codes

Recovery codes are single-use credentials. Display them only at generation/rotation, store proper verifiers/hashes, consume them atomically, and never resend them via support. If a user loses their code set, require an identity-verified recovery flow per policy.

Avoid copying recovery codes into clipboards or default logs. Guide users to store them in a password manager or secure vault.

## 7. Passkey and biometric privacy

Passkeys/WebAuthn let servers verify signatures from authenticators. Servers typically store credential IDs, public keys, sign counters/metadata as needed, and credential state; servers never need fingerprint or face templates.

On-device biometric matching is handled locally by the OS or authenticator. Apps must never:
- Upload face or fingerprint images to verify passkeys.
- Store biometric templates.
- Log detailed sensor outcomes.
- Use biometric templates as account identifiers.
- Share biometric data with analytics vendors.

### 7.1. Potentially sensitive passkey metadata

Credential IDs, authenticator types, AAGUID/attestation metadata, transports, backup eligibility/state, and registration timestamps can disclose device models or ecosystems. Collect and retain only fields needed for security and compatibility.

If policy does not require attestation, consider omitting it or discarding unnecessary attestation payloads. Attestation can act as a device-tracking vector; evaluate privacy and purpose before enabling it.

### 7.2. User verification is not biometric disclosure

The WebAuthn User Verification (UV) flag indicates that the authenticator verified the user locally using a supported mechanism. It does not expose specific fingerprints, faces, or PINs. Servers do not need to know which local method satisfied UV when policy merely requires UV.

Never infer biometric identity attributes from the UV flag.

## 8. Token and session privacy

Access tokens, refresh tokens, ID tokens, and session cookies are security-sensitive artifacts. Tokens can contain personal claims or metadata about users, clients, tenants, scopes, authentication context, and expiration.

Principles:
- Never log raw tokens or `Authorization` headers.
- Keep tokens out of URL query strings or fragments unless explicitly required by a flow.
- Never send tokens to analytics, crash reporting, or support tools.
- Enforce minimal audiences and scopes.
- Limit personal claims inside tokens.
- Use opaque identifiers instead of emails if APIs do not need emails.
- Set appropriate expiration and refresh policies.
- Protect tokens at rest and in transit.
- Revoke or invalidate sessions upon compromise.

### 8.1. Token claims and data minimization

Do not embed complete user profiles in access tokens merely for microservice convenience. Essential claims typically include subject, issuer, audience, expiry, scope, and profile-specific context. Data such as home address, date of birth, phone number, or HR records should be omitted if resource servers do not need them.

Unencrypted JWTs can be decoded by anyone holding them. Signatures protect integrity, not confidentiality. Keep secrets and unnecessary personal data out of JWTs.

### 8.2. Session identifiers

Session IDs should be unpredictable random values, never readable encodings of user IDs or emails. Servers store session-to-principal mappings on the trusted backend. Because a leaked session enables impersonation, cookies require `Secure`, `HttpOnly`, `SameSite`, and an explicit lifecycle.

Never log full session IDs. For correlation, use a keyed hash or non-bearer reference.

## 9. Device recognition and fingerprinting

Systems may use device recognition to spot anomalous logins or reduce friction. However, fingerprinting enables tracking users across time and services.

Signals may include:
- Device model and OS version.
- App instance ID.
- Browser version and user-agent.
- IP/ASN.
- Cookies or device-bound keys.
- Locale/timezone.
- Sensor or hardware characteristics.

Not every signal needs collection. Browser fingerprints drift, can be spoofed, and are not identity proofs. Never rely on fingerprints as a sole authentication factor.

### 9.1. Prefer device-bound credentials

When recognizing registered devices is required, prefer platform-protected key pairs or credentials over broad hardware fingerprinting. Servers verify proof-of-possession from the registered key without building detailed hardware profiles.

Device keys also carry lifecycles: enrollment, rotation, revocation, and recovery. Public keys are not secret, yet mappings to users/devices still require access control.

### 9.2. IP addresses and approximate location

IPs assist abuse detection, yet neither prove exact physical location nor establish identity. VPNs, NATs, mobile carriers, and corporate proxies skew geolocation. Avoid asserting "Signed in from City X" as guaranteed fact when relying on approximate IP geolocation.

Store full IP addresses only with a valid security purpose and bounded retention. Use prefixes, keyed hashes, or aggregates when full addresses are unneeded. Keep in mind that hashing an IP does not automatically render it non-identifiable.

## 10. Risk scoring and behavioral analytics

Risk engines may analyze:
- Failure counts.
- Identifier probing velocity.
- Device familiarity.
- IP/ASN reputation.
- Login timing and patterns.
- Recent credential changes.
- Recovery events.
- Token/session anomalies.

While these signals strengthen security, they also build behavioral profiles. Policy must specify:
- Exact security purposes.
- Which signals are genuinely required.
- Which data is stored and for how long.
- Who can view risk scores.
- Whether automated decisions significantly affect users.
- How false positives and appeals are handled.
- How data is deleted or minimized once its purpose ends.

Never rely on an opaque risk score alone for high-impact actions without proper controls, explainability, and review mechanisms.

### 10.1. Avoid unbounded fingerprinting

Combining many minor signals can create a uniquely identifying fingerprint. Never collect canvas, font, sensor, or hardware signals just because they are accessible. Every signal requires a defined purpose, necessity check, retention limit, and privacy review.

### 10.2. False positives and fairness

Users traveling, switching devices, using mobile networks, or using assistive technologies may trigger elevated risk scores. Provide fair step-up and recovery paths, and avoid auto-locking accounts solely on a single network or device signal.

Monitor challenge/denial rates across device cohorts, regions, and network conditions to spot disparate impacts while limiting inference of sensitive attributes.

## 11. Error messages and privacy

Error messages are part of the privacy boundary. They can disclose account existence, credential state, MFA enrollment, or recovery contacts.

Safer message examples:
- Login: "Unable to sign in with the provided credentials."
- Password reset: "If the information matches an account, instructions will be sent to the registered channel."
- MFA: "Unable to complete verification. Please try again or use an available recovery method."
- Account recovery: "Request received. We will send guidance via an appropriate channel if verification succeeds."

Messages must remain truthful and never claim an alert was sent when none was dispatched. External wording should not distinguish non-existent accounts from existing rejected accounts.

### 11.1. Support channels

Support agents may need context to assist with sign-in issues, yet should never view passwords, OTPs, private keys, or tokens. Support workflows must:
- Verify the requester through an appropriate channel.
- Never ask users to read OTPs or passwords to agents.
- Never transmit credentials over email or chat.
- Use audited reset/revocation tools.
- Restrict displayed account data by role.
- Log admin actions and reasons.
- Maintain emergency escalation workflows.

Never use easily guessed or publicly searchable security questions as recovery proof.

## 12. Logging and telemetry privacy

Logs are essential for spotting credential stuffing, brute force, token misuse, and account takeover, yet are frequent leak points for credentials and personal data.

### 12.1. What must never be logged

Never log:
- Passwords or password confirmations.
- OTP/TOTP codes and seeds.
- Recovery codes.
- Session cookies.
- `Authorization` headers or raw bearer tokens.
- Raw refresh tokens and ID tokens.
- Client secrets, HMAC secrets, or private keys.
- Full WebAuthn assertions containing unneeded data.
- QR enrollment secrets.
- Raw biometric images or templates.
- Full reset/activation links containing tokens.
- Unredacted sensitive request bodies.

### 12.2. What may be logged under controls

You may log:
- Event type: login success/failure, MFA challenge, recovery requested.
- Timestamp.
- Pseudonymized principal reference.
- Client/service reference.
- Authentication method category.
- Coarse result/reason code.
- Correlation ID.
- Risk decision category.
- Desensitized source network signals.
- Non-bearer token IDs or session references.

Avoid logging extra raw identifiers when correlation IDs or keyed references suffice. If support needs emails, store them in a dedicated, access-controlled system with clear retention rather than duplicating them across every log pipeline.

### 12.3. Redaction at the source

Redact before data leaves the process or before middleware serializes events. Redacting at a downstream dashboard is too late once raw events have flowed to log vendors, queues, or archives.

Use safe field allowlists. Test log outputs with synthetic canary passwords, OTPs, and tokens to verify zero secret leakage.

## 13. Third-party SDKs and data sharing

Login screens often include analytics SDKs, crash reporters, advertising SDKs, session replay tools, or support widgets. These components can observe inputs, URLs, DOM state, network metadata, or screen recordings.

Risks:
- SDKs capture password or OTP fields.
- Session replay records screens displaying emails or phone numbers.
- Crash reports include tokens inside exceptions or memory snapshots.
- Analytics receive URLs containing reset tokens.
- Third-party scripts read CSRF tokens or form values.
- Vendors receive IP/device identifiers beyond necessary purposes.
- SDK updates alter collection behavior post-integration.

Mitigations:
- Disable session replay on login, recovery, and MFA screens unless masking is thoroughly reliable.
- Mask sensitive inputs across both DOM and network capture.
- Disable auto-capture on authentication routes.
- Never attach credentials to event properties.
- Minimize third-party scripts and enforce CSP/SRI where appropriate.
- Review vendors, subprocessors, retention, and data transfers.
- Pin SDK versions and restrict permissions.
- Test using network inspection and synthetic secrets.
- Provide privacy notices and obtain consent per legal requirements and purpose.

Never assume an SDK "only collects analytics" and needs no review. Any code executing in the login origin or process can access data matching its privileges.

## 14. Retention, deletion, and data lifecycle

Login data should carry purpose-bound retention. Never retain all login events forever merely because storage is inexpensive.

A retention matrix should specify:
- Data category.
- Purpose.
- Retention basis.
- Retention period.
- Owner.
- Deletion/anonymization method.
- Backup/archive handling.
- Any legal holds or incident exceptions.

| Data | Possible purpose | Management approach |
| --- | --- | --- |
| Password verifier | Verify password | Retain while credential is active; replace/delete on credential change or account deletion per policy |
| Active session | Maintain session | Expiry, revocation, and cleanup |
| Access/refresh token | API access / token refresh | TTL, revocation, rotation, and lifecycle deletion |
| Login audit event | Security investigation | Retention per risk/legal policy with restricted access |
| IP/device signal | Abuse detection | Shortest retention fulfilling purpose; aggregate when possible |
| Recovery request | Process account recovery | Delete or de-identify after completion and needed window |
| Biometric template | Managed locally by OS | Never store on application backend |
| Support ticket | User support | Retention per support/legal purpose; redact secrets |

### 14.1. Deletion is more than DELETE on one row

Data can persist across:
- Primary databases.
- Read replicas.
- Search indexes.
- Data warehouses.
- Log aggregators.
- Queues and dead-letter queues.
- Backups.
- Crash-reporting vendors.
- Support tickets.
- Analytics exports.

Maintain deletion workflows and retention policies for every store. For immutable backups where per-record deletion is impractical, ensure deleted records are not restored into production systems and that backups expire on schedule.

### 14.2. Pseudonymization and anonymization

Pseudonymization swaps direct identifiers for codes/references; data remains re-linkable while mappings or keys exist. Anonymization requires genuinely minimizing re-identification risk—not merely hashing an email.

For example, unsalted email hashes can be reversed against common email lists. A keyed HMAC with a protected secret key yields a stable correlation reference that is harder to reverse, yet still counts as pseudonymous data as long as the organization can re-link it.

Aggregations require sufficiently large thresholds to prevent singling out individuals in small cohorts. Never publish granular metrics like "one employee failed login" across overly narrow dimensions.

## 15. Access control and separation of duties

Not all operators need access to all login data. Scope permissions by duty:
- Authentication services read required verifiers.
- Security operations view desensitized events.
- Support views minimal account state.
- Data analysts receive only aggregated or pseudonymous datasets.
- Platform admins manage infrastructure without default access to secrets.
- Privacy/legal teams handle data requests under approved workflows.

Separate privileges across:
- Policy administration.
- Secret access.
- Log access.
- Account state changes.
- Data exports.
- Support ticket access.

High-impact admin actions require auditing, justification, and approvals. Never permit support agents to retrieve OTPs or reset MFA without independent verification.

### 15.1. Break-glass access

Emergency access may be required during incidents, but must include:
- A documented reason and expiration window.
- Approval or recording per emergency process.
- Narrow data scope.
- Immutable auditing.
- Post-incident review.
- Immediate revocation once no longer needed.

Never treat break-glass privileges as routine access.

## 16. Privacy in account recovery

Recovery often requests extra data to verify account ownership, making it prone to over-collection or accidental disclosure.

Principles:
- Ask only for information required for the specific proofing step.
- Do not ask for old passwords when safer alternatives exist and policy does not require them.
- Never ask for OTPs over support chat.
- Never disclose full recovery emails or phone numbers.
- Use masked destinations when displaying hints.
- Send alerts to previously verified channels.
- Avoid storing document photos or videos unnecessarily.
- Where identity documents are required, enforce dedicated retention, access, and deletion policies.
- Audit actors and decisions.
- Inform users how recovery works and when proofing data is deleted per policy.

### 16.1. Recovery request enumeration

Responses for non-existent and existing emails must be indistinguishable. Return "If a matching account exists, instructions will be sent to the registered channel" without confirming which email or phone is bound to the account.

### 16.2. Support-assisted recovery

Support must never request secrets from users. Enforce independent proofing workflows, approvals, delays, or notifications scaled to risk. Log actions while keeping document copies and credentials out of tickets when a dedicated proofing system manages them.

## 17. Privacy in SSO and federation

SSO exchanges identity attributes among identity providers (IdPs), relying parties (RPs), and service providers. Limit attribute release strictly to application requirements.

Examples:
- An app needing only a stable subject identifier does not need email.
- A partner needing only org membership does not need a full user profile.
- An API needing roles/scopes does not need date of birth or home address.
- Pairwise pseudonymous identifiers reduce cross-RP user tracking.

### 17.1. Pairwise subjects

An IdP can issue distinct subject identifiers per relying party or sector, preventing services from correlating one user's activity via a shared global identifier.

If an application needs account linking, implement an explicit workflow and never auto-link accounts merely because emails match. Emails can change or be recycled; linking requires proper proof and consent.

### 17.2. Attribute minimization

Request only claims/attributes required for functionality:
- Subject.
- Tenant/organization membership if needed.
- Verified email if notifications must be sent.
- Role/scope if authorization requires them.
- Authentication context if policy requires it.

Never request a full profile from the IdP merely because metadata lists it as supported.

## 18. Privacy in device binding and certificate authentication

Device-bound keys, client certificates, and workload identities authenticate without passwords, yet their metadata can still identify people or devices.

Requirements:
- Store public keys/certificate references rather than private keys.
- Avoid collecting hardware serial numbers unless needed.
- Limit certificate subject/SAN metadata in logs.
- Support rotation and revocation.
- Remove device associations when accounts unlink or retire per policy.
- Never use device identifiers for tracking outside security purposes.
- Control attestation metadata and vendor-specific identifiers.

Certificate serials or public key fingerprints can serve as correlation IDs, though mappings to users/devices still require access controls and retention bounds.

## 19. Error handling and privacy by design

Error responses must balance usability and privacy. Users need to know how to proceed; attackers must not learn account or policy internals.

| Scenario | Safe external message | Internal record |
| --- | --- | --- |
| Non-existent identifier / wrong password | Unable to sign in with the provided credentials | Unknown principal / password mismatch |
| Recovery request | If a matching account exists, instructions will be sent | Account lookup and delivery status |
| MFA failure | Unable to complete verification | Factor failure reason |
| Account on risk hold | Unable to complete sign-in right now | Risk rule and investigation reference |
| Invalid token | Re-authentication required | Signature/issuer/audience/expiry reason |
| Expired session | Session expired; please sign in again | Session expiry event |

Never return stack traces, database keys, user statuses, factor enrollment lists, or risk score details. Internal reason codes must support investigation without reaching clients.

### 19.1. Error timing

If an existing account with a wrong password executes password hashing, non-existent accounts can execute a dummy hash to reduce timing oracles. Enforce rate limits prior to CPU-intensive steps to prevent DoS. Avoid differing response sizes or headers unnecessarily.

### 19.2. Accessibility and privacy

Security challenges must provide accessible alternatives for users with disabilities. Never force camera or biometric usage when suitable alternatives exist. Avoid collecting extra health or assistive-device data merely to complete sign-in unless genuinely needed.

## 20. Threat model for login privacy

| Threat | How it occurs | Controls |
| --- | --- | --- |
| **Credential leakage** | Passwords/OTPs/tokens enter logs or analytics | Source redaction, allowlist logging, synthetic-secret tests |
| **Account enumeration** | Responses or timing expose account existence | Generic responses, dummy verifiers, rate limits |
| **Excessive collection** | Unneeded device/location/behavioral collection | Data inventory, minimization, purpose reviews |
| **Session replay** | Session cookies/access tokens exposed | Secure storage, TLS, expiry, revocation, sender constraint |
| **Biometric privacy breach** | SDK uploads face/fingerprint images or templates | OS-managed biometrics, no-template policy, SDK reviews |
| **Third-party tracking** | Analytics/session replay observes login screens | Disable auto-capture, masking, CSP, vendor reviews |
| **Support misuse** | Agents view secrets or reset factors improperly | Separation of duties, verified workflows, auditing |
| **Long retention** | Login events/IP/device data kept indefinitely | Retention schedules, automated deletion, reviews |
| **Cross-service correlation** | Global identifiers link activity across services | Pairwise subjects, pseudonymization, minimization |
| **Risk profiling** | Device/behavioral signals build broad profiles | Purpose limits, transparency, fairness, bounded retention |
| **Recovery disclosure** | Responses leak email/phone or account status | Masking and generic responses |
| **Backup persistence** | Deleted data persists in archives/warehouses | End-to-end deletion workflows and backup expiration |
| **Insider access** | Insiders inspect unneeded login data | RBAC, auditing, approvals, break-glass controls |
| **Token claim overexposure** | JWTs carry unneeded personal profiles | Claim minimization and audience-scoped tokens |
| **URL leakage** | Reset/activation tokens appear in queries or `Referer` | One-time token handling, no third-party scripts, redaction |

## 21. Example: designing login privacy for a financial app

A financial application authenticates users, supports passkeys/MFA, and detects credential stuffing.

Design:
1. Login collects only the identifier and credential needed for the flow; it does not ask for birth date or address.
2. TLS protects all requests.
3. Passwords are verified via password hashing; request bodies are excluded from logs.
4. Error responses use generic messages to mitigate account enumeration.
5. The risk engine receives keyed account references, source signals, and required event types.
6. IP/device data carries short retention and a documented anti-abuse purpose.
7. MFA events log factor type and outcome, never OTPs or seeds.
8. The passkey server stores credential IDs, public keys, and required metadata; biometric templates stay managed by the OS.
9. Access tokens carry only subject, audience, expiry, scope, and required authentication context.
10. Session cookies are protected and never logged.
11. Analytics auto-capture is disabled across login, MFA, and recovery screens.
12. Support sees only masked contacts and recovery states, never secrets.
13. Login audits follow security/legal retention policies with restricted read access.
14. Account deletion/recovery workflows handle sessions, tokens, device keys, logs, and backups per policy.

~~~mermaid
flowchart TD
    A[Login request] --> B[TLS + input validation]
    B --> C[Authentication service]
    C --> D[Verify credential without logging secret]
    D --> E{Valid?}
    E -- No --> F[Generic response + privacy-safe event]
    E -- Yes --> G[Risk / MFA policy]
    G --> H[Issue minimal token/session]
    H --> I[API access]
    F --> J[Limited-retention security telemetry]
    I --> J
    K[Privacy controls] --> C
    K --> J
    K --> L[Retention / deletion / access review]
~~~

Not every event needs the same retention. Fraud investigation may need detailed data briefly, while operational dashboards can rely on aggregates. Separating datasets limits access scope and risk.

## 22. Testing login privacy

| Test case | Expected result |
| --- | --- |
| Wrong password | Does not appear in logs, traces, or responses |
| Wrong OTP/TOTP | Code value is never logged |
| Recovery code used | Only event/reference logged, never code value |
| Valid token | No raw bearer token in logs |
| Session cookie | Absent from telemetry and error reports |
| Unknown account vs. wrong password | Equivalent external responses |
| Account enumeration timing | Differences do not form an easily exploitable oracle |
| Password reset for unknown email | Does not confirm account existence |
| MFA enrollment | QR/seed absent from analytics and crash reports |
| Passkey enrollment | No biometric templates collected |
| Device fingerprinting | Collects only signals with defined purpose and retention |
| IP retention | TTL and access controls enforced |
| Third-party session replay | Login/recovery inputs masked or capture disabled |
| URL inspection | No reset tokens, OTPs, or secrets in URLs |
| Error page | No stack traces, database IDs, or factor details exposed |
| Support access | Agents cannot view passwords, OTPs, or private keys |
| Admin MFA reset | Requires verification, approval/audit, and notification |
| JWT inspection | Contains no unnecessary personal claims |
| Data export | Exports only data matching permissions and purpose |
| Account deletion | Covers DB, indexes, analytics, logs, and backups |
| Backup restore | Expired-retention data is not restored to production |
| Log access review | Only authorized roles can read logs |
| Synthetic secret test | Canary passwords/tokens absent across pipelines |
| Aggregate metrics | Small cohorts do not single out individuals |
| Third-party SDK update | Does not re-enable auto-capture or capture sensitive inputs |

### 22.1. Privacy tests in CI/CD

Use synthetic canary values such as `TEST_PASSWORD_DO_NOT_LOG` or `TEST_TOKEN_DO_NOT_LOG` in test environments. Exercise login, MFA, recovery, and exception paths, then scan logs, traces, events, crash reports, and network payloads to verify zero canary leakage.

Never use real credentials or real personal data in tests. Generate test data synthetically and purge it per pipeline rules.

## 23. Review checklist

| Question | Sign of a sound design |
| --- | --- |
| Is there a login data inventory? | Each field has a source, purpose, recipient, and retention |
| Is minimization enforced? | Only data needed for auth/security is collected |
| Are identifiers protected? | Masked/pseudonymized where raw values are unneeded |
| Do errors resist enumeration? | Generic responses and timing reviews |
| Are passwords/OTPs kept out of logs? | Source redaction and synthetic canary tests |
| Are tokens/sessions protected? | Absent from URLs/logs, with expiry and revocation |
| Is biometric privacy ensured? | OS-side matching, zero uploaded templates |
| Is device fingerprinting purposeful? | Minimal signals and bounded retention |
| Is risk scoring governed? | Owner, transparency, and false-positive reviews |
| Are third-party SDKs reviewed? | Masking, no auto-capture, and vendor controls |
| Is recovery minimized? | Contacts hidden, support never asks for secrets |
| Is retention clear? | TTL, owner, deletion, and backup policies defined |
| Is access control separated? | Distinct privileges for support, analysts, admins, and security |
| Are audits useful? | Actor, action, result, and correlation without secrets |
| Does SSO minimize attributes? | Pairwise subjects and strictly needed claims |
| Are JWT claims minimal? | No superfluous profile attributes inside tokens |
| Is deletion end-to-end? | Covers DB, indexes, logs, warehouses, vendors, and backups |
| Are privacy regression tests automated? | Covers canary secrets, enumeration, URLs, and SDK capture |

### Self-check scenarios

**Scenario 1:** A login API logs full request bodies for debugging. Is this safe if logs are stored strictly internally?

**Answer:** No. Internal logs can still be accessed, copied, or retained long term. Passwords, OTPs, and tokens must be excluded at the source.

**Scenario 2:** A system hashes emails in logs. Can that data be considered fully anonymous?

**Answer:** No. Emails have low entropy and can be brute-forced; stable hashes still link activity. Consider keyed HMACs, access controls, and retention limits.

**Scenario 3:** Passkeys use Face ID. Does the server need to store facial images?

**Answer:** No. The authenticator/OS handles biometrics locally. The server verifies assertions and stores only public keys and needed credential metadata.

**Scenario 4:** Login responses do not disclose account existence, yet response times differ sharply. Is enumeration fully mitigated?

**Answer:** Not yet. Timing side channels must be evaluated, using dummy verifiers or equivalent execution paths where appropriate.

**Scenario 5:** An analytics SDK does not capture password fields under its current configuration. Does it need re-review after an SDK update?

**Answer:** Yes. Updates can alter auto-capture, network capture, or crash reporting behavior. Maintain version governance and regression tests.

**Scenario 6:** IPs are stored in security logs. Does hashing IPs automatically remove privacy risks?

**Answer:** No. Hashes can stay stable and link activity; evaluate re-identification risk, purpose, and retention.

**Scenario 7:** A user deletes their account. Is deleting the row in the primary database sufficient?

**Answer:** No. Replicas, search indexes, data warehouses, logs, vendors, support tickets, and backups must all follow deletion/retention policies.

**Scenario 8:** A support agent is helping a user recover MFA. Should the agent ask the user to read an OTP over the phone?

**Answer:** No. Use a verified recovery workflow, audited reset tools, and alerts to trusted channels; support never needs the OTP.

## 24. Key takeaways

**Login privacy means safeguarding data generated during identity verification—from credential entry through session expiration or account recovery/deletion.** Systems need clear data inventories, minimization, purpose limitation, response normalization, and retention limits. Passwords, OTPs, recovery codes, private keys, tokens, and session cookies must never appear in logs, URLs, or analytics.

Passkey/biometric templates should remain OS-managed, with servers storing only public keys and needed metadata. Device fingerprints, IPs, and risk telemetry require defined purposes, restricted access, and bounded lifetimes. Third-party SDKs, support tooling, backups, and data warehouses all fall inside the data flow requiring review. Audits should capture actor, action, outcome, and correlation references without storing secrets. Test privacy using synthetic data, canary secrets, and full-pipeline reviews to prevent unintended authentication data leaks.
