# Privacy requirement

## 1. What is a privacy requirement?

A **privacy requirement** defines the conditions a system must satisfy when collecting, using, storing, sharing, protecting, and deleting data related to individuals. In authentication, data is not limited to usernames and passwords. Systems also process email addresses, phone numbers, IP addresses, device attributes, approximate location, login history, MFA factors, passkey metadata, federation claims, sessions, recovery events, and fraud-detection signals.

Authentication needs enough information to verify a principal and protect the account, yet collecting too much creates privacy risks, increases the blast radius of database leaks, and enables data use beyond its original purpose. Therefore, privacy requirements must be considered from the initial design of authentication flows, rather than waiting until the UI is finished or a privacy policy is drafted.

For example: an application needs to verify users with a passkey. The Relying Party typically needs the public key credential, credential ID, account binding information, and the user verification result. The application does not need to receive or store the fingerprint or face used to unlock the authenticator. If the application also collects precise location, contacts, and browsing history without a specific authentication purpose, the data scope exceeds what the flow requires.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, Privacy requirements connect credentials, passwords, MFA, passkeys, certificates, federation, tokens, sessions, and account recovery. Designers must both protect authentication secrets and limit personal data to the required purpose, scope, and duration.

## 2. How does privacy differ from security?

Privacy and security are closely related, yet answer different questions:

| Perspective | Question | Example |
| --- | --- | --- |
| **Security** | Are data and systems protected against unauthorized access, modification, or destruction? | Password verifiers are hashed and readable only by the authentication service. |
| **Privacy** | Should this data be collected, for what purpose, shared with whom, and kept how long? | Do not store precise location if only country is needed to detect anomalous logins. |
| **Data governance** | Who owns the data, and who approves purpose, retention, and access rights? | The privacy owner approves telemetry schemas and retention durations. |
| **Compliance** | Which legal, contractual, and policy requirements apply? | Assessing data protection obligations by jurisdiction and service type. |

A system can encrypt data very well yet still violate privacy if it over-collects, retains indefinitely, or uses login data for advertising without appropriate notice. Conversely, deleting all logs to minimize data can eliminate the ability to detect account takeovers and investigate incidents.

Good design balances authentication purpose, safety, auditability, and privacy; each data category must have a clear rationale, owner, access control, and lifecycle.

## 3. Privacy-by-design principles

Common principles when designing authentication systems:

1. **Purpose limitation:** define a specific purpose before collecting or using data.
2. **Data minimization:** collect only the fields necessary for the defined purpose.
3. **Transparency:** explain clearly what data is processed, why, and with whom it is shared.
4. **Accuracy:** account, contact, and factor status data must have ways to be updated and corrected.
5. **Storage limitation:** set retention limits and deletion or anonymization processes once the purpose ends.
6. **Integrity and confidentiality:** restrict access and protect data in transit and at rest.
7. **Accountability:** retain evidence of decisions, access rights, and policy enforcement.
8. **Privacy by default:** collect minimally, share narrowly, and disable unnecessary tracking by default.

Privacy-by-design does not mean discarding all security data. It requires justifying why a field is necessary, choosing the minimum precision meeting the purpose, and setting usage limits.

## 4. Inventorying data in the authentication lifecycle

Before designing schemas or integrating providers, build a data inventory:

| Data group | Examples | Sensitivity and notes |
| --- | --- | --- |
| Account identifiers | Username, email, phone, internal subject ID | Can identify individuals; restrict display and lookup. |
| Credential secrets | Password, TOTP seed, recovery code, API secret | Authentication secrets; never log, never store in plaintext. |
| Password verifier | Argon2id/bcrypt verifier and salt | Still sensitive because it enables offline guessing if leaked. |
| Passkey/WebAuthn | Credential ID, public key, RP/account mapping, authenticator metadata | Do not store biometric templates; metadata can still identify devices or users. |
| Certificate identity | Subject/SAN, serial, issuer, public key reference | Can link to individuals, devices, or organizations. |
| MFA state | Factor type, enrollment time, last-used time, challenge status | Can reveal habits and account protection posture. |
| Federation claims | Issuer, subject, email, name, groups, roles, tenant | Accept only needed claims; avoid copying the entire directory profile. |
| Token/session | Token reference, session ID, expiry, assurance, client | Can grant access; protect like credentials. |
| Security telemetry | IP, device signals, user agent, login time, risk result | Can build behavioral and location profiles. |
| Recovery data | Recovery email/phone, recovery code status, proofing evidence | Highly sensitive; recovery can alter account control. |
| Audit record | Actor, action, target, outcome, timestamp | Can contain personal data and sensitive operational details. |

The inventory should document collection source, purpose, storage systems, recipients, access controls, retention, deletion mechanisms, and owner. A single field may appear across multiple systems; track copies in caches, queues, logs, backups, and data warehouses.

## 5. Defining purpose and processing basis

Every data processing activity must attach to a concrete purpose, for example:

- Creating and maintaining accounts.
- Verifying credentials during login.
- Sending MFA challenges or security notifications.
- Preventing brute force, credential stuffing, and account takeover.
- Issuing tokens or maintaining sessions.
- Linking identities via federation.
- Recovering accounts and verifying factor changes.
- Investigating incidents and meeting audit requirements.

Do not use vague phrases like "improving the service" to justify every type of telemetry. If login history is to be used for product analytics, advertising, or profiling beyond security purposes, separately evaluate purpose, legal basis, notices, and appropriate user choices.

Consent is not always the right basis for processing authentication data. Certain activities may rely on contract, legal obligation, or legitimate interest depending on context and applicable law. Do not assume a single login checkbox legitimizes all tracking activities.

Specific requirements vary by jurisdiction, data type, controller/processor role, and service. Involve privacy/legal owners in reviews when determining legal bases, notices, cross-border data transfers, or data subject rights.

## 6. Data minimization in accounts and credentials

Account schemas should store only fields needed for identification, authentication, communication, and defined business logic. Do not collect date of birth, home address, gender, or identity documents if the authentication flow does not need them.

Practices:

- Use a random internal subject ID instead of email as the long-term internal join key.
- Keep email/phone in controlled data zones and mask partially when displayed if appropriate.
- Never use username/email as a secret; they are often guessable or public.
- Separate credential verifiers from profiles and business data.
- Do not copy all attributes from an IdP if only subject and a few claims are needed.
- Never store raw passwords; store verifiers using an appropriate password hashing scheme.
- Never store TOTP seeds or recovery codes in plaintext.
- Delete temporary enrollment data once completed or expired.

Data minimization also applies to requests. If an API needs only subject ID and assurance level, do not send the entire profile, group list, and login history.

## 7. Protecting passwords and secret authentication data

Passwords are user-supplied data and must be handled as secrets:

- Accept only over properly configured TLS channels.
- Never log passwords into logs, traces, analytics, crash reports, or support tickets.
- Never forward passwords to services that do not need to verify credentials.
- Store password verifiers using a dedicated password hashing algorithm with unique salts and benchmarked cost parameters.
- Restrict read access to verifiers and separate them from profile data.
- Never return verifiers or password-check internals via APIs.
- Clear passwords from memory/request context as early as runtime capabilities allow.

Password verifiers are not harmless data. When a database leaks, attackers can test passwords offline. Therefore, enforce access controls, appropriate storage encryption, backup protections, export controls, and compromise response procedures.

Never use passwords as identifiers, analytics keys, or cross-service matching data. Never send passwords in emails or notifications.

## 8. Privacy in MFA and recovery factors

MFA adds data about devices, phone numbers, authenticators, and login behavior. Every factor needs a purpose and limits:

| Factor | Data that may arise | Privacy requirements |
| --- | --- | --- |
| TOTP | Secret seed, enrollment time, last-used time | Never log seeds/OTPs; display seed only during controlled enrollment. |
| SMS OTP | Phone number, provider, delivery status | Store only needed numbers; limit recipients and metadata retention. |
| Email OTP | Email, delivery status | Do not use auth emails for marketing without separate purpose/basis. |
| Push MFA | Device token, push status, approval/deny time | Do not collect contacts/location unnecessarily; explain device data. |
| Recovery code | Verifier, used/revoked status | Store verifiers securely; never store displayed plaintext codes. |
| Security key | Credential ID, public key, authenticator metadata | Store only metadata needed for verification and credential management. |

Users should know which factors are registered and have ways to view, replace, or revoke them via secure verification procedures. Security notifications should avoid leaking excessive details in email subjects/previews or on shared devices.

## 9. Passkeys, WebAuthn, and biometric privacy

With WebAuthn/passkeys, the relying party typically stores credential ID, public key, user handle, and verification metadata. The relying party does not receive the authenticator's private key.

When an authenticator uses a fingerprint or face to unlock a passkey, biometric matching typically happens locally on the authenticator/device. The relying party receives the assertion and user presence/user verification flags per protocol, not face images or fingerprint templates from a standard ceremony.

Requirements:

- Do not request or collect biometric templates unless the application has a dedicated function requiring that data.
- Do not interpret the user verification flag as a specific biometric identity; it only indicates the authenticator satisfied user verification according to its mechanism.
- Store minimal credential metadata and restrict access.
- Explain if the system collects authenticator type, backup eligibility/state, or device model information.
- Maintain procedures to delete credentials when users remove passkeys or close accounts.
- Do not use attestation to fingerprint users/devices beyond disclosed purposes.

Passkeys synced across devices may involve ecosystem provider metadata. Understand who manages syncing, what data is shared, and whether the organization requires device-bound authenticators.

## 10. Certificates and workload identity

Certificates may contain personal names, emails, organizations, hostnames, URIs, or device details. When using certificate-based authentication:

- Include in certificates only subject/SAN fields necessary for verification.
- Avoid placing unnecessary personal details into public or easily queryable certificates.
- Control where private keys are stored and who can export them.
- Define clear expiry, rotation, revocation, and ownership.
- Never log private keys or secret challenge data.
- For workload identities, prefer service/namespace/workload identifiers over embedding operator personal data in certificates.

Certificate transparency, public CA logs, or directories can make certain metadata public. Review certificate contents prior to issuance.

## 11. Federation and claim minimization

Federation allows a system to rely on another IdP to authenticate users, yet can transfer more profile data than necessary.

For example, an internal application only needs to know the user is an active employee and belongs to a given tenant. It may not need date of birth, personal phone number, address, contacts, or full group memberships.

Practices:

- Select minimal claims per relying party.
- Use pairwise/pseudonymous subjects where appropriate to limit cross-client activity linking.
- Do not use email as a stable identifier when the issuer provides an appropriate stable subject.
- Review purpose and access rights of each client/recipient.
- Do not issue broad group/role claims when a resource only needs a specific scope.
- Set appropriate token lifetimes and avoid embedding sensitive profile data into JWTs.
- Maintain account unlinking and mapping deletion procedures when federation relationships end.

Claims inside a JWT are typically readable by anyone holding the token if the token is signed without encryption. Never place passwords, sensitive ID numbers, health data, or unnecessary private details inside access tokens.

## 12. Tokens and sessions are sensitive data

Access tokens, refresh tokens, ID Tokens, and session cookies can grant access or reveal identity. Requirements:

- Never put tokens in URLs or query strings.
- Never record tokens/cookies in logs, analytics, crash reports, or tickets.
- Never send tokens to unnecessary recipients.
- Restrict audience, scope, and lifetime.
- Use secure storage appropriate for the client type.
- Rotate and revoke sessions/tokens per account lifecycle.
- Avoid personal claims beyond the resource's purpose.
- Restrict read access to token references and session metadata.

Opaque tokens can reduce direct claim exposure to clients, yet authorization servers/resource servers still process linked data on the backend. Tokenization does not automatically anonymize data.

## 13. IP, device, location, and behavioral telemetry

Security telemetry can help detect credential stuffing, impossible travel, or unfamiliar devices. However, IP addresses, user agents, device fingerprints, and approximate locations can constitute personal data or create behavioral profiles.

Before collecting, determine:

- Which signals are genuinely required for risk decisions?
- Can country or network category be used instead of exact coordinates?
- Is the device identifier long-lived and able to link activity across services?
- Can pseudonymous or rotating identifiers be used?
- Is the data used for security, analytics, or advertising?
- Who has access and how long is it retained?
- How are users informed and what choices do they have?

Do not collect precise location, contacts, sensors, or browsing history merely because an SDK supports it. Do not treat fingerprints as certain identifiers; signals can be inaccurate, change, or be spoofed.

## 14. Privacy in error messages and account enumeration

Error messages can reveal account existence, enrolled factors, lock status, or recovery channels. Requirements:

- Return generic responses to unauthenticated callers.
- Never expose full email/phone; mask appropriately if display is required.
- Avoid response timing, status codes, or redirects that create account enumeration oracles.
- Do not show remaining recovery code counts or factor details to unauthenticated users.
- Never put sensitive account identifiers in URLs.
- Record detailed reasons in internal audits with restricted access.

Generic messages do not replace timing controls, rate limits, and abuse monitoring. Privacy reviews must assess all observable responses, not just message text.

## 15. Logging, monitoring, and auditing with data minimization

Auditing must be sufficient to detect and investigate incidents without containing authentication secrets:

| May need to be recorded | Must not be recorded |
| --- | --- |
| Event ID, timestamp, outcome, service, and request reference | Passwords or plaintext passwords |
| Pseudonymous principal/account reference | TOTP seeds or OTPs |
| Authentication method and assurance result | Plaintext recovery codes |
| Issuer, client, audience, and token ID reference | Access/refresh token values |
| Session reference, creation/revocation, and expiry | Session cookies or raw session secrets |
| Device/risk category per policy | Unnecessary biometric templates |
| Actor, action, target resource, and approval reference | Private keys, client secrets, or API keys |

Avoid logging raw request bodies of login, recovery, or token endpoints. Redaction must happen before data enters log pipelines, as multiple collectors and copies can retain raw payloads.

If searching by account is needed, use pseudonymous identifiers or a separately managed HMAC key. Do not use unkeyed hashes of low-entropy emails/phones if an attacker could dictionary-attack them to recover identities.

## 16. Retention and deletion

Each data category requires retention suited to its purpose:

- Detailed login telemetry may only be needed briefly, then aggregated or deleted.
- Privileged auditing may require longer retention under audit or investigative obligations.
- MFA challenges and OTPs must expire rapidly; unneeded metadata must be cleaned up.
- Recovery tokens/codes must be invalidated after use or expiration.
- Sessions and refresh tokens must be revoked when accounts close or upon appropriate security events.
- Federation mappings must be deleted or unlinked when relationships end per policy.
- Backups and archives must have expiration schedules and appropriate deletion handling.

Do not set a single retention period across all tables merely for operational convenience. Durations must have purpose, owner, start trigger, and end-of-life handling.

Account deletion does not necessarily mean immediately deleting every audit record or data required under legal obligations. Distinguish active account data, backup data, retained audits, and anonymized data; retain only justified portions and restrict access.

## 17. Access control and separation of duties for identity data

Not every operations staff member needs to read every field in the identity store:

- Support may need account status and factor type, never verifiers or seeds.
- Security analysts may need events and pseudonymous principals, not full profiles.
- Identity operators may manage enrollment, never read passwords.
- Database administrators hold infrastructure permissions, yet should not have default application access to decrypt every secret.
- Privacy/legal owners need data-processing reports, not access to active tokens/sessions.

Enforce least privilege, role separation, approvals for emergency access, and data access auditing. Accessing production data for debugging requires a ticket, time limit, purpose, and redaction mechanisms.

## 18. Data sharing and third-party processors

Authentication may rely on IdPs, SMS gateways, email providers, fraud/risk vendors, analytics SDKs, customer support tools, and cloud platforms. Every data recipient represents a trust boundary.

Reviews must determine:

- What data is sent to the provider and why?
- Can pseudonymous identifiers or more minimal data be sent?
- Does the provider use data for its own purposes?
- Where is data stored, how long is it retained, and who are the subprocessors?
- Are encryption, access controls, incident notification, and deletion mechanisms present?
- Are data processing agreements and appropriate cross-border transfer mechanisms in place?
- Upon service termination, how are related data and credentials deleted/revoked?

Never send passwords, OTPs, refresh tokens, or session cookies to analytics/fraud vendors. If an SMS/email provider needs a destination to deliver codes, send only what is required for delivery and prevent sensitive contents from entering provider logs.

## 19. Privacy in account linking and recovery

Account linking can connect multiple identity providers or login methods to the same person. If linked incorrectly, two people's data may be merged or an attacker may take over an account.

Requirements:

- Link only after verifying both the existing account and the new identity at appropriate assurance.
- Never auto-link solely because emails match, unless explicit, approved issuer/verified-email verification rules exist.
- Notify when login methods are added or removed.
- Audit actor, identity provider, subject mapping, and timestamp.
- Allow viewing and unlinking via secure procedures.
- Delete mappings when linking purpose ends, except portions justified for retention.

Recovery may require extra data such as identity documents or proof of channel ownership. Collect only when required by the recovery method, restrict who can view it, mask/redact unneeded parts, and delete per defined retention.

Never ask users to send passwords, OTPs, or recovery codes to support staff. Support workflows must guide verification without exposing secrets.

## 20. Data subject rights and transparency

Users must be appropriately informed about:

- Types of account and authentication data collected.
- Purposes of authentication, security, fraud prevention, and auditing.
- Recipients or categories of providers that may process data.
- Retention periods or criteria determining retention.
- How to view, correct, update, export, or request deletion of data where applicable.
- How to manage passkeys, MFA factors, recovery methods, and sessions.
- Privacy contact channels.

Specific rights and exceptions depend on applicable law. Systems should have workflows to recognize requests, verify requesters, route to owners, and track handling deadlines. Never send account data to a requester based solely on an unverified email.

Privacy notices must be clear and presented at appropriate times. Do not bury critical processing purposes in lengthy terms or bundle one blanket consent for unrelated purposes.

## 21. Privacy impact assessment and threat modeling

When authentication processes sensitive data, operates at large scale, or involves profiling/biometrics/identity proofing, conduct a privacy impact assessment per organizational policy and applicable law. Depending on the case, a DPIA or equivalent review may be needed.

Questions:

1. Which data can directly or indirectly identify a person?
2. Is the purpose specific and necessary?
3. Can any fields be removed, coarsened in precision, or replaced with references?
4. Can data be linked across multiple services/tenants?
5. Who can access it and how is access monitored?
6. What is the impact if data is leaked, altered, or misused?
7. Can data be pseudonymized, encrypted, aggregated, or processed locally?
8. Are retention, deletion, and backup handling achievable?
9. Have vendors/subprocessors and cross-border flows been evaluated?
10. Are users informed and able to exercise appropriate rights?

Privacy threat modeling should consider external attackers, insiders, vendors, log analysts, support operators, and secondary use beyond stated purposes.

## 22. Example: privacy design for passkey login

A web service wants to support passkeys for users:

1. During registration, the server requires an authenticated user and generates a random WebAuthn challenge.
2. The browser/authenticator executes the ceremony; biometrics, if used, are processed locally by the authenticator per device mechanism.
3. The server validates challenge, origin, RP ID, ceremony type, and attestation per policy.
4. The server stores credential ID, public key, user handle, and metadata needed for verification.
5. The server does not receive or store private keys, fingerprints, or face images from the ceremony.
6. At login, the server generates a fresh challenge, validates the assertion, and updates minimal metadata such as last-used timestamp if a clear purpose exists.
7. Auditing records only principal reference, credential reference, outcome, and timestamp; never assertion secrets or unnecessary raw payloads.
8. Users can view, add, or remove passkeys after re-authentication; operations are audited.
9. When an account closes, credential mappings and metadata are deleted per retention policy; required audits follow separate retention rules.

**Data stored:** credential ID, public key, account reference, status, and necessary metadata.

**Data not stored:** authenticator private keys, biometric templates, and post-processing raw assertions unless there is an approved purpose.

## 23. Example inventory and retention schema

An abbreviated inventory table:

| Data element | Purpose | Access | Retention trigger |
| --- | --- | --- | --- |
| Internal subject ID | Linking principal across services | Identity service, scoped APIs | Account lifecycle |
| Password verifier | Verifying passwords | Restricted authentication service | Deleted/replaced on credential reset or account closure per policy |
| Passkey public key | Verifying assertions | WebAuthn verifier | When credential is removed or account closes |
| MFA destination | Sending registered challenges | Restricted MFA service | When factor is replaced or account closes |
| Login event reference | Abuse detection and investigation | Role-based security operations | Telemetry retention |
| Session record | Maintaining sessions | Session service | Upon revocation or expiration |
| Recovery proofing artifact | Verifying recovery requests | Approved team | After recovery/audit retention window |

Specific durations must be determined by the organization based on purpose and applicable obligations; this table does not prescribe a uniform day count across all systems.

## 24. Common implementation mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Collecting excessive profile fields from IdP | Expands personal data and breach impact. | Claim minimization per relying party. |
| Storing biometric templates when passkeys do not need them | Creates unnecessary ultra-sensitive data store. | Process biometrics locally on authenticators when protocol supports. |
| Logging passwords, OTPs, or tokens | Log pipeline becomes a credential leak point. | Pre-ingestion redaction and logging tests. |
| Using email as system-wide primary key | Easy activity correlation and hard email changes. | Internal subject ID and controlled mapping. |
| Keeping IP/device fingerprints indefinitely | Builds behavioral profiles beyond purpose. | Minimize, pseudonymize, limit retention and access. |
| Using login history for marketing without review | Purpose creep beyond initial notice. | Separate purpose/basis assessment and notice. |
| Retaining recovery evidence forever | Increases identity document and PII leak risk. | Purpose-based retention, delete/redact after window. |
| Letting support read secrets or seeds | Insiders or support tools can take over accounts. | Least privilege and status-only display. |
| JWTs containing excessive personal claims | Token holders can read data and tokens are hard to revoke. | Minimal claims, narrow audience, and appropriate TTL. |
| Deleting accounts yet leaving uncontrolled copies | Data persists in caches, queues, backups, or warehouses. | Cross-system deletion workflows and copy checks. |
| Sharing MFA data with unneeded vendors | Expands recipients and transfer risk. | Data flow review and payload minimization. |
| Treating consent as basis for everything | Legal basis may be invalid or non-voluntary. | Privacy/legal review by purpose and applicable law. |

## 25. Privacy requirement checklist for authentication

Before taking an authentication flow to production, verify:

1. Is data inventoried from registration through recovery and deletion?
2. Does every field have a clear purpose, owner, source, recipient, and retention?
3. Is only the minimum data needed for authentication and risk decisions collected?
4. Is the internal subject ID separated from email/phone and profile data?
5. Are passwords, verifiers, TOTP seeds, recovery codes, tokens, and session secrets protected appropriately?
6. Do passkey flows avoid collecting biometric templates and private keys?
7. Are MFA, certificate, and device metadata limited to stated purposes?
8. Does federation release only claims needed for each client/resource?
9. Do tokens avoid unnecessary PII and have appropriate audience/scope/TTL?
10. Are IP, location, fingerprint, and behavioral telemetry evaluated for purpose, precision, and retention?
11. Do error responses, timing, and recovery flows avoid account/factor enumeration?
12. Do logs/traces/analytics perform pre-ingestion redaction and contain no credentials?
13. Are access controls, separation of duties, and identity data access audits clear?
14. Have vendors/subprocessors, data sharing, and transfers been assessed?
15. Do retention/deletion cover caches, queues, backups, exports, and warehouses?
16. Do account linking and recovery verify the rightful principal and limit evidence?
17. Are privacy notices and user rights fulfillment processes appropriate?
18. Is a privacy impact assessment conducted when scale/data types/risk require?
19. Are breach-handling and notification procedures aligned with applicable obligations?
20. Are schema, log redaction, deletion, access control, and claim minimization tested?

**Conclusion:** Privacy requirements in authentication span all data created and used to verify, maintain, and recover identities. Define purpose before collecting, minimize claims and telemetry, protect credentials/tokens as secrets, process biometrics locally where possible, restrict access, and enforce retention across all systems. A design is truly secure only when it both prevents unauthorized access and avoids collecting, sharing, or retaining personal data beyond authentication needs and valid obligations.
