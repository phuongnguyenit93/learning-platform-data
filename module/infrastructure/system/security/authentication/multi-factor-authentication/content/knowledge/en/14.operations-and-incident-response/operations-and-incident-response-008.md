# Managing Secrets, Keys, and Access Privileges of the MFA Service

A Multi-Factor Authentication (MFA) service protects accounts by requiring multiple independent factors, yet the MFA service itself must be protected by disciplined secret, key, and access management. If a TOTP seed encryption key is exposed, an SMS provider's API credential is hijacked, administrative privileges are over-provisioned, or a challenge-signing key is illicitly replaced, an attacker can weaken or break the authentication mechanism the organization relies upon.

MFA secret management is more than dropping a password into a secret vault. The service involves many asset classes with distinct lifecycles and trust boundaries: data encryption keys, signing keys, integration credentials, per-user TOTP shared secrets, recovery codes, WebAuthn configurations, TLS keys, backup keys, and operational access privileges. Each class must be classified, restricted to authorized people and workloads, monitored in use, rotated or revoked properly, and backed by recovery plans when the KMS/HSM or secret store suffers an outage.

The lesson **"Managing Secrets, Keys, and Access Privileges of the MFA Service"** belongs to the **Operations and Incident Response** chapter of the **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION** module. It presents principles for protecting MFA assets in a general manner, unbound to any programming language or specific deployment platform. It progresses from inventory and classification, storage design, authorization, lifecycle, rotation, auditing, and backup/restore to handling compromise and operational drills.

> **Principle:** Secrets may only be accessed by identities and workloads with a specific need, within minimal scope and duration; usage must be auditable; and when compromise is suspected, containment, rotation/revocation, and user-impact verification workflows must execute.

Examples, roles, and configurations in this lesson are training models. Apply the cryptographic, identity governance, privacy, retention, change management, and incident response policies approved by your organization. Never copy real secrets into tickets, logs, chats, source control, or operational runbooks.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish server-side secrets from authenticator secrets and public credentials.
2. Inventory MFA keys, credentials, seeds, recovery material, and service identities.
3. Classify assets by sensitivity, blast radius, and availability requirements.
4. Design secret storage using an appropriate secret manager, KMS, or HSM.
5. Apply least privilege, separation of duties, and just-in-time access.
6. Manage creation, distribution, usage, rotation, revocation, and destruction lifecycles.
7. Protect TOTP seeds, recovery codes, WebAuthn credential metadata, and provider credentials.
8. Design audit trails and detect anomalous access patterns.
9. Prepare backups, key recovery, and continuity when secret infrastructure fails.
10. Respond when a secret, key, or privileged account is suspected compromised.
11. Distinguish rotation, revocation, re-enrollment, and recovery.
12. Validate control effectiveness using drills, evidence, and operational metrics.

## 2. Scope of Assets to Protect

### 2.1. Not Every "Key" Is the Same Type

In an MFA system, you may encounter:
- **Service secret:** a secret a workload uses to authenticate to another service.
- **Cryptographic key:** a key used to encrypt, decrypt, sign, or verify.
- **Authenticator secret:** a secret bound to a user's authentication factor, such as a TOTP seed.
- **Recovery material:** backup codes or methods allowing a user to restore access.
- **Public credential:** public data used to verify signatures, such as a WebAuthn public key.
- **Privileged identity:** a human or workload identity authorized to administer the MFA system.

Accurately distinguishing asset types enables choosing the right controls. Do not use the same rotation workflow for TOTP seeds, API tokens, and WebAuthn public keys.

### 2.2. Reference Asset Inventory

| Asset | Purpose | Risk If Exposed or Modified | Primary Controls |
|---|---|---|---|
| TOTP seed encryption key | Decrypt stored seeds | Could expose seeds en masse | KMS/HSM, envelope encryption, scoped access |
| User TOTP seed | Generate shared OTPs between authenticator and verifier | Can forge OTPs for that account | Encryption, restricted display, reset/re-enroll on compromise |
| Challenge / signing key | Sign challenges or server-side tokens | Forge assertions/tokens if architecture relies on this key | HSM/KMS, key versioning, rotation, verification policy |
| Recovery code verifier material | Verify recovery codes | Can weaken account recovery | Appropriate hash/KDF, per-code salt, separately protected pepper if used |
| SMS / email provider credential | Send OTPs or notifications | Messaging abuse, channel hijacking, or cost inflation | Secret manager, quotas, rotation, provider audit |
| Push notification credential | Send authentication prompts | Spoof/abuse pushes or disrupt service | Scoped credential, app binding, monitoring |
| Webhook signing secret | Authenticate callbacks | Forge integration events | Signature verification, timestamp/replay protection |
| TLS private key | Protect connections | Endpoint spoofing or traffic decryption depending on scenario | Certificate lifecycle, protected key storage |
| Database / backup encryption key | Protect stored data and backups | Expose MFA data if key is seized | Key separation, access control, tested recovery |
| Admin / service identity | Operate, deploy, and call APIs | Alter policies or read data without authorization | Least privilege, MFA for admins, JIT, auditing |

### 2.3. WebAuthn and Passkeys: Key Boundaries

In WebAuthn, the authenticator generates and holds the credential's private key. The verification service typically stores the public key, credential ID, and needed metadata; the private key is not sent to the server during normal authentication.

Therefore:
- Protect public keys and credential metadata against unauthorized modification or deletion.
- Protect challenge generation, origin/RP ID configuration, and server-side signing keys if used by the architecture.
- Do not design server-side WebAuthn private-key backup workflows as if they were TOTP seeds.
- When users lose an authenticator, recovery relies on another authenticator, recovery policy, or approved identity verification workflows.

Some passkey ecosystems sync credentials across devices under a provider's model. That is a distinct trust boundary; the MFA service must understand the assurance and recovery semantics of accepted methods.

### 2.4. Data Classification and Blast Radius

For each asset, document:
- Owner and business purpose.
- Classification.
- Storage locations and copies.
- Authorized workloads/personnel.
- Impact if exposed, modified, deleted, or unavailable.
- Target rotation/revocation timelines.
- Dependencies on KMS/HSM, identity providers, and networks.
- Recovery method and test evidence.

A key capable of decrypting seeds across an entire tenant has a larger blast radius than a credential scoped to a single integration. Classification must reflect blast radius, not merely secret category names.

## 3. Threat Model for MFA Secrets and Keys

### 3.1. Scenarios to Consider

- Secret accidentally committed to a source repository.
- API token appearing in logs, crash reports, or support tickets.
- Privileged account phished or session hijacked.
- Workload compromised and reading runtime secrets.
- Attacker altering key aliases or mappings to redirect to an attacker-controlled key.
- Backup holding encrypted seeds while the backup key is stored alongside it and exposed.
- Over-privileged staff accessing data outside their duties.
- Secret store or KMS outage breaking MFA verification.
- Botched rotation locking out all users from authentication.
- Provider credential abused to send OTPs en masse.
- Recovery workflow exploited to bypass MFA.
- Audit logs deleted or altered following unauthorized access.

### 3.2. Security Properties to Ensure

- **Confidentiality:** secrets cannot be read by unauthorized people or workloads.
- **Integrity:** keys, policies, credential metadata, and mappings cannot be altered without authorization.
- **Availability:** the system can access required keys under normal and recovery conditions.
- **Authenticity:** workloads, users, and key issuers are verifiable.
- **Accountability:** access and changes leave an audit trail.
- **Recoverability:** recovery follows tested procedures without introducing weaker bypasses.

### 3.3. Failure Mode Analysis

Ask:
- If the secret manager loses connectivity, does MFA login fail closed or use a cache?
- How long does a secret cache persist and how is it protected?
- If a KMS key is accidentally disabled, who can restore it?
- If a key is suspected compromised, can traffic switch cleanly to a new key?
- If an admin account is hijacked, can the attacker export seeds or alter factor policies?
- If a provider is compromised, can you restrict tenants, quotas, and routes?
- If the audit pipeline fails, are sensitive actions blocked or allowed to proceed?

There is no single answer for every organization. Fail-open/fail-closed decisions must be evaluated against risk and recovery design, with approval and testing.

## 4. Protecting TOTP Seeds and Authentication Data

### 4.1. TOTP Seeds Are Sensitive Shared Secrets

TOTP relies on a shared secret provisioned to both authenticator and verifier. Anyone holding the seed along with matching algorithm/parameters can generate valid codes for that account in the corresponding time window.

Consequently:
- Generate a unique seed per credential/user enrollment.
- Never store seeds in plaintext in databases.
- Encrypt seeds using an approved mechanism, typically envelope encryption.
- Restrict decrypt operations strictly to verifier services that need them.
- Never log seeds, QR provisioning URIs, or OTPs.
- Never allow support staff to view a seed after enrollment.
- Never send seeds via email, chat, or unsecured channels.
- When a seed is exposed, treat it as a credential compromise and require reset/re-enrollment per policy.

### 4.2. Secure Provisioning

During enrollment:
1. Verify the user is in a valid authenticated session and enrollment flow.
2. Generate the seed using a platform-approved cryptographic random generator.
3. Display the QR/provisioning URI over TLS inside the authenticated session.
4. Limit the time window and number of accesses to enrollment material.
5. Require the user to verify with an initial OTP before activating.
6. Store only the protected seed.
7. Terminate the provisioning session and disallow re-displaying the seed.
8. Log an audit event for the enrollment result without logging the secret.

If enrollment is abandoned, pending seeds must expire and be cleaned up. Never allow an unverified seed to become an active factor.

### 4.3. Envelope Encryption

A common pattern:
- A Data Encryption Key (DEK) encrypts the TOTP seed.
- A Key Encryption Key (KEK) or KMS/HSM key protects the DEK.
- The database stores ciphertext and the encrypted DEK/reference.
- Workloads hold decrypt privileges according to policy and scope.

Principles:
- Separate key material from ciphertext.
- Never hardcode keys in source or config.
- Never place plaintext DEKs in logs or broadly accessible memory dumps.
- Restrict decrypt privileges rather than relying solely on database read permissions.
- Audit key usage and alert on anomalous decrypt volume.
- Account for cache lifetimes, memory protection, and process isolation.

### 4.4. TOTP Seed Recovery

Normally, seeds should not be re-displayed to support or recovered by resending the old seed. When a user loses an authenticator:
- Verify identity per recovery policy.
- Revoke the old factor if no longer under control.
- Issue a new seed and require re-enrollment.
- Audit and notify when required by policy.
- Review existing sessions/tokens and revoke if compromise is indicated.

### 4.5. Do Not Confuse OTPs with Seeds

An OTP is a short-lived code generated by an authenticator; a seed is the longer-lived secret used to generate OTPs. Do not store OTPs in logs or analytics except in controlled testing with safely handled data. Never treat a submitted OTP as a substitute for protecting the seed.

## 5. Recovery Codes and Backup Factors

### 5.1. Recovery Codes Are Credentials

Recovery codes typically carry high entropy and are single-use or strictly limited. Anyone holding a code can bypass part of the factor-recovery workflow, so protect them like sensitive credentials.

### 5.2. Storage and Verification

- Display codes once upon generation per policy.
- Never store plaintext so support can read them back.
- Store verifiers using password hashing/KDF appropriate to entropy and threat model, with a unique salt.
- If using a pepper, protect the pepper separately in a secret manager/HSM.
- Never log codes or results that could disclose codes.
- Rate-limit and alert on recovery code attempts.
- Mark codes used atomically to prevent replay.
- Support revoking and issuing a fresh code set after recovery.

### 5.3. Issuing a New Recovery Set

- Verify the user per policy.
- Revoke the previous code set.
- Generate new codes with appropriate entropy.
- Display only over an authenticated channel.
- Record issuance and revocation events.
- Notify the user via a registered channel if anomalies appear.

Never use weak security questions or easily researched public details as an alternative verification method.

## 6. Managing Provider Integration Credentials

### 6.1. Categorizing Integration Credentials

An MFA service may integrate with:
- SMS/voice providers for OTP delivery.
- Email providers for notifications.
- Push notification gateways.
- Identity providers or directories.
- Fraud/risk engines.
- Audit/SIEM platforms.
- Customer support or ticketing systems.

Each integration should have a dedicated credential, minimal scope, and a clear owner.

### 6.2. Credential Issuance Principles

- Separate credentials by environment, tenant, or integration when feasible.
- Grant only required API scopes.
- Never use a full-privilege admin account solely to send OTPs.
- Enforce quotas, rates, and destination restrictions per policy.
- Store in a secret manager.
- Use workload identities or short-lived credentials where the platform supports them.
- Assign expiry/rotation owners and alert prior to expiration.
- Revoke credentials immediately when an integration is retired or suspected compromised.

### 6.3. Webhook Signing Secrets

When providers send callbacks:
- Verify signatures against the raw payload per provider documentation.
- Check timestamps and replay windows.
- Support key versioning during rotation.
- Do not rely on IP allowlists as the sole control.
- Never process callbacks before verifying authenticity.
- Log verification outcomes and request IDs, never the secret.

### 6.4. Detecting Provider Credential Abuse

Monitor:
- Sudden spikes in OTP send volume.
- Sending to unusual destination distributions.
- Cost or quota consumption spikes.
- Rising requests unlinked to valid logins or enrollments.
- Provider API calls from unfamiliar workloads or regions.
- Credential use outside expected hours or scopes.

Maintain rate limits, kill switches, and escalation paths to provider and security owners. Test kill switches to avoid accidentally blocking all legitimate users.

## 7. Secret Storage and Key Management

### 7.1. Secret Manager, KMS, and HSM

Each component serves a distinct role:
- **Secret manager:** manages secrets, versions, access policies, and distribution to workloads.
- **KMS:** manages key lifecycles and performs cryptographic operations per policy.
- **HSM:** protects key material within a hardware security boundary and executes supported operations.

Choose architecture based on assurance, threat model, scale, availability, and compliance requirements. Do not assume every secret belongs in an HSM; nor assume a secret manager automatically shields every key from privileged administrators.

### 7.2. Separation of Duties

Example separation:
- Key custodian manages key policies and lifecycles.
- MFA service owner owns the application.
- Platform operator runs the runtime environment.
- Security approver authorizes sensitive privileges.
- Auditor inspects logs and evidence.
- Incident Commander coordinates incidents.

No single person should be able to create keys, grant themselves access, read plaintext secrets, and delete audit logs without compensating controls.

### 7.3. Least Privilege for Workloads

Each workload may only:
- Read the specific secrets it needs.
- Decrypt the specific data types required.
- Use the key for its intended purpose.
- Call designated provider endpoints/APIs.
- Access its assigned environment/tenant.
- Operate within policy-permitted timeframes and conditions.

Avoid wildcard permissions, shared admin identities, and credentials shared across dev/test/prod.

### 7.4. Just-in-Time and Break-Glass

For sensitive administrative privileges:
- Grant on request with justification.
- Require risk-appropriate approval.
- Enforce short durations and automatic expiry.
- Log actor, ticket/incident, scope, and actions.
- Alert whenever break-glass is activated.
- Review post-use and revoke excess privileges.
- Maintain fallback when the primary identity provider fails, preserving verification and auditing.

Break-glass is not a shared account with a password pasted into a runbook. Emergency access must be designed, approved, and drilled separately.

### 7.5. Environment Separation

- Dev/test use separate keys and sandbox providers.
- Production secrets must never be copied into test.
- Never use production TOTP seeds for debugging.
- Do not grant local developer environments default decrypt access to production data.
- Data export pipelines must strip or protect authentication secrets.
- CI/CD receives only credentials required for deployment tasks.

### 7.6. Avoiding Secrets in Runtime Artifacts

Check common leak points:
- Source control and commit history.
- CI/CD variables and build logs.
- Container images and deployment manifests.
- Environment dumps and crash dumps.
- Application logs, traces, and analytics.
- Support tickets, screenshots, and chat.
- Backups, exports, and local caches.
- Monitoring labels or error messages.

Use secret scanning and policy enforcement, yet still maintain an exposure response workflow; deleting a secret from a current file does not invalidate the exposed credential.

## 8. Key and Secret Lifecycle

### 8.1. States

~~~mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Generated
    Generated --> Active
    Active --> RotationPending
    RotationPending --> DualUse
    DualUse --> ActiveNew
    ActiveNew --> RetiredOld
    Active --> Revoked
    RotationPending --> Revoked
    RetiredOld --> Destroyed
    Revoked --> Destroyed
~~~

Systems may name states differently, but must clearly distinguish active, pending, retired, revoked, and destroyed.

### 8.2. Generate

- Use an approved cryptographic random source.
- Select algorithms/key sizes per current organizational cryptographic standards.
- Record purpose, owner, environment, and key ID.
- Never invent custom cryptographic algorithms.
- Record the human/automation creator and required approvals.

### 8.3. Distribute

- Distribute via approved secret manager/KMS integrations.
- Authenticate workloads prior to issuance.
- Never send secrets over email, chat, or attachments.
- Prevent secrets from appearing in command-line history.
- Enforce expiry and auditing.

### 8.4. Use

- Restrict operations by purpose.
- Monitor usage patterns and errors.
- Never expose secrets in responses.
- Never log plaintext or cryptographic material.
- Enforce timeouts and fail-safe behavior when dependencies are unavailable.

### 8.5. Rotate

Rotation can be:
- **Scheduled rotation:** per policy/crypto lifecycle.
- **Event-driven rotation:** on suspected compromise, staff departure, or provider requirement.
- **Routine credential renewal:** replacing soon-to-expire credentials.
- **Re-enrollment:** replacing a user's authenticator secret.

Not every secret class rotates via the same workflow.

### 8.6. Revoke and Destroy

- Revocation blocks key/credential use through system controls.
- Destruction eliminates key material per policy and may be irreversible.
- Before destruction, check dependencies, backups, and legal retention.
- Record approvals and evidence.
- Confirm no workloads still depend on the old key.
- Never destroy a key protecting backups needed for recovery without a rewrap/migration plan.

### 8.7. Non-Disruptive Rotation

A common pattern:
1. Create a new key version.
2. Configure verifiers/consumers to accept both new and old keys during transition.
3. Switch writers/signers to the new key.
4. Verify new data or tokens validate properly.
5. Re-encrypt/rewrap existing data as appropriate.
6. Verify zero legitimate traffic remains on the old key.
7. Revoke the old key per approval.
8. Monitor post-rotation error rates.

Dual-key windows must be brief, purposeful, and time-bound. Do not retain old keys indefinitely just to avoid mapping dependencies.

### 8.8. TOTP Seed Rotation Differs from Encryption Key Rotation

- Rotating a database encryption key can use envelope rewrapping to protect ciphertext without changing each user's seed.
- If a TOTP seed itself is exposed, rewrapping does not resolve the compromise; revoke/reset the factor and enroll a new seed.
- Do not reset all TOTP seeds merely because an unrelated API credential leaked without evidence of cross-impact.
- Identify the exact compromised asset before choosing actions.

## 9. Privilege Management and Privileged Operations

### 9.1. Role-Based Access

Roles may include:
- MFA service operator.
- Security administrator.
- Key custodian.
- Enrollment/recovery support.
- Auditor.
- Incident responder.
- Service workload identity.

Each role needs a permission matrix and approval owner. Avoid an all-powerful "MFA admin" role when duties can be separated.

### 9.2. Sensitive Operations Requiring Dedicated Controls

Examples:
- Exporting or decrypting TOTP seeds.
- Disabling/re-enabling user factors.
- Resetting factors or triggering recovery.
- Modifying authenticator policies.
- Adding/switching key versions.
- Changing provider credentials.
- Disabling rate limits or fraud controls.
- Modifying WebAuthn RP ID/origin.
- Altering privileged roles or break-glass policies.

These operations require strong admin authentication, explicit authorization, auditing, and risk-based approval.

### 9.3. Access Reviews

On a regular cadence:
- Review users/roles permitted to read secrets.
- Review workload identities and permissions.
- Review decrypt/key-use permissions.
- Check for orphaned accounts lacking owners.
- Revoke unused access.
- Audit emergency/break-glass accounts.
- Reconcile actual permissions against roles and tickets/approvals.

### 9.4. Separation of Duties

For high-blast-radius actions, consider:
- Requester distinct from approver.
- Operator distinct from auditor.
- Key custodian distinct from application owner.
- Dual confirmation for sensitive export/decrypt operations.
- Change reviewer independent from implementer.

Separation depth should match risk; avoid multi-layer approval bottlenecks that block urgent responses.

### 9.5. Access Recertification on Personnel Changes

When staff change teams, depart, or switch duties:
- Revoke outdated privileges promptly.
- Rotate shared credentials if policy requires.
- Invalidate active sessions/tokens.
- Audit ownership of automations and secrets.
- Hand off duties and approvals.
- Record evidence in the identity governance system.

## 10. Auditing, Monitoring, and Anomaly Detection

### 10.1. Events to Audit

- Secret/key created, read, decrypted, used, rotated, revoked, or deleted.
- Permissions granted, changed, or removed.
- Privileged logins and break-glass activations.
- TOTP seed enrollments/resets/revocations.
- Recovery codes issued/used/revoked.
- Provider credentials changed.
- WebAuthn credentials added/removed.
- Policy/rate-limit/configuration updates.
- Backup/restore and key recovery operations.

### 10.2. Useful Audit Fields

- Timestamp and timezone.
- Actor identity / workload identity.
- Action and target resource / key ID.
- Environment / tenant / scope.
- Approval / ticket / incident reference.
- Appropriate source context.
- Outcome / success / failure.
- Correlation ID.
- Policy decision.
- Reason code.

Never record plaintext secrets, TOTP seeds, recovery codes, OTPs, or private keys in audit logs.

### 10.3. Alerts Worth Watching

- Unusual spikes in decrypt volume.
- Workload accessing secrets outside its scope.
- Secrets read from unfamiliar networks, regions, or identities.
- Repeated factor recoveries/resets for the same user or cohort.
- Sudden spikes in provider credential send volume.
- Key policy or alias modified outside change windows.
- Break-glass access lacking a ticket or approval.
- Audit pipeline interruption or log integrity failure.
- Mass user logouts or verification failures following rotation.

### 10.4. Correlating Events

Combine:
- Secret manager/KMS audit logs.
- MFA authentication events.
- Admin activity.
- Provider usage/billing.
- Identity provider events.
- Change/deployment records.
- Support reports.
- Network/security telemetry.

A single event may be benign; an anomalous chain reveals compromise or misuse. Preserve correlation IDs to reconstruct timelines.

### 10.5. Protecting Audit Logs

- Ship logs to a centralized system with independent access control.
- Restrict deletion/modification rights.
- Enforce retention and integrity controls.
- Alert if log ingestion stalls.
- Maintain fallback recording if the SIEM/audit platform is unavailable.
- Review log read permissions because logs can carry sensitive metadata.

## 11. Backup, Restore, and Continuity

### 11.1. Backups Must Protect Both Ciphertext and Key Recovery

An encrypted database backup without a key-recovery path is unusable. Conversely, storing key material inside the same failure domain as the backup increases risk.

Design must address:
- Backing up encrypted data.
- Key backup/escrow per policy.
- Separation of duties for key recovery.
- Copies across appropriate failure domains.
- Inventory mapping ciphertext, key versions, and metadata.
- Retention and destruction policies.
- Regular restore tests.

### 11.2. RTO/RPO and MFA Availability

Evaluate:
- RTO of the authentication service.
- RPO of factor enrollment/recovery metadata.
- Availability of KMS/HSM.
- Secret manager regional failover.
- Provider outages and fallback channels.
- Admin access when the primary identity provider fails.

Never auto-fail-open when KMS/HSM fails. Any assurance-reducing fallback requires threat analysis, approval, scope, and expiration.

### 11.3. Restore Tests

A drill can verify:
1. Restoring metadata and ciphertext from backup.
2. Restoring key access via the approved procedure.
3. Verifying key versions and integrity.
4. Testing authentication with test accounts.
5. Verifying recovery code and factor states.
6. Verifying audit trails and access controls.
7. Confirming production user secrets are not used outside test scope.
8. Recording actual RTO/RPO and gaps.

### 11.4. KMS/HSM Unavailable

- Identify which operations depend on the key.
- Separate login verification, enrollment, recovery, and admin operations.
- Execute the tested failover/continuity design.
- Never manually export keys for a "temporary fix."
- Notify the Incident Commander and security/key owners.
- Document user impact and safe support procedures.
- Post-recovery, audit key usage and integrity.

## 12. Responding to Suspected Secret or Key Compromise

### 12.1. Triggers

Open a security incident or escalate per policy when:
- A secret appears in an unauthorized repository, log, or ticket.
- Anomalous decrypt/read activity occurs.
- A privileged identity is compromised.
- A provider reports credential misuse.
- A key policy/alias is altered without authorization.
- TOTP seeds or recovery material may have been exported.
- Evidence shows MFA bypass or fraudulent factor enrollment.

### 12.2. Response Steps

1. **Declare and coordinate:** assign an Incident Commander/security lead; define incident scope.
2. **Preserve evidence:** retain audits, access logs, provider events, change history, and timelines.
3. **Contain:** lock suspected sessions/identities/permissions; restrict workloads or provider routes per policy.
4. **Assess exposure:** determine secret type, key version, tenants/users, timeframe, and affected operations.
5. **Rotate/revoke:** replace or revoke the exact impacted assets; avoid blind rotations causing outages.
6. **Protect users:** reset/re-enroll factors or recovery material when justified by evidence.
7. **Verify:** confirm old credentials are rejected, new paths work, and no side effects occur.
8. **Communicate:** notify stakeholders/users per policy and obligations.
9. **Recover:** restore service and least-privilege access.
10. **Learn:** post-incident review, corrective actions, and follow-up drills.

### 12.3. Determining Blast Radius

Establish:
- Which secret/key was exposed?
- Which key version and purpose?
- What data did that key protect?
- How many users/tenants/credentials?
- Did any decrypt/export operations occur?
- What was the exposure window?
- Is there evidence of unauthorized use?
- Are backups or replicas involved?
- Which admin/workload identities had access?

Do not assume every user is compromised if only one provider token leaked. Nor should you narrow scope without reliable audit evidence.

### 12.4. Asset-Specific Response Matrix

| Suspected Exposed Asset | Primary Action | Verification Required |
|---|---|---|
| Provider API token | Revoke/rotate token, restrict send routes/quotas | Old token rejected, anomalous usage stopped |
| TOTP seed encryption key | Contain decrypt access, assess whether seed data could have been read; rotate/rewrap per plan | Key exposure, decrypt history, whether seed re-enrollment is needed |
| Single user's TOTP seed | Revoke factor, verify identity, enroll new seed | Old seed rejected; session risk addressed |
| Recovery code | Revoke code set, reissue after identity verification | Old codes rejected and non-replayable |
| Webhook signing secret | Support key versioning/rotation, reject old key on cutover | New callbacks verify; check for forged/replayed events |
| Admin / service identity | Disable/revoke sessions, rotate credentials, review privileges | Persistence, role changes, secret access, and audits |
| TLS private key | Replace certificate/key per incident procedure | Valid endpoint chain, old key revoked/unused |
| Database encryption key | Execute controlled key recovery/rewrap plan | Backups, replicas, and ciphertext remain properly accessible |

### 12.5. When Must Users Re-Enroll?

Require re-enrollment only when the asset class and evidence show user factor secrets or authenticators were affected. For example:
- TOTP seed exposed: reset/re-enroll that factor.
- SMS provider API token exposed: handle the token/provider; do not reflexively reset every user's TOTP.
- WebAuthn public key deleted or altered: remediate credential registration/integrity per user; private keys remain on authenticators.
- Recovery codes exposed: revoke and reissue recovery material.

If compromise could lead to session theft or account takeover, consider revoking sessions/refresh tokens and requiring re-authentication per policy.

## 13. Practical Scenario: Provider Credential Exposure

### 13.1. Context

Monitoring detects an 8x spike in SMS provider usage over 10 minutes. The secret manager shows the provider credential was just accessed by a workload identity outside the MFA production service. Support receives reports of unsolicited SMS OTPs.

### 13.2. Response Objectives

- Stop further unauthorized SMS sending.
- Identify the involved credential and workload.
- Preserve evidence.
- Keep other safe MFA methods operating.
- Avoid exposing or resetting unrelated factors.
- Confirm the provider and users suffer no residual impact.

### 13.3. Role Assignments

| Workstream | Owner Role | Duties |
|---|---|---|
| Incident Command | IC | Severity, priorities, decisions, and communication |
| Secret / KMS | Key custodian | Access audits, revoke/rotate, and key policies |
| MFA platform | Service owner | Disable credential path, verify service |
| Provider | Integration owner | Confirm usage, revoke token, preserve provider logs |
| Security | Security lead | Scoping, identity compromise, threat hunting |
| Support | Support lead | User reports, safe guidance, and escalation |
| Communications | Authorized comms | Stakeholder/customer updates |

### 13.4. Illustrative Timeline

- 10:02 — Alert detects anomalous SMS usage.
- 10:05 — Security confirms an unfamiliar workload identity read the provider secret.
- 10:08 — Incident declared; IC and workstreams assigned.
- 10:12 — Provider token revoked via emergency approval; SMS route restricted.
- 10:18 — New token issued via secret manager, accessible only to the properly scoped workload.
- 10:25 — Usage returns to baseline; audits reconciled.
- 10:40 — Support confirms no new unsolicited SMS reports; monitoring continues per policy.

Timestamps are illustrative. In practice, never issue a new token to an unverified workload or before resolving the root cause of the identity compromise.

### 13.5. Exit Criteria

- Old credential revoked and confirmed by provider.
- Unauthorized workload identity contained.
- Secret access policy fixed.
- No anomalous usage over the monitoring window.
- Audit evidence preserved.
- User/support communication completed per policy.
- Follow-up actions have owners and effectiveness tests.

## 14. Operational Runbook: Managing and Responding to MFA Secrets

~~~text
RUNBOOK — MFA secret, key and access operations

A. INVENTORY
   - List service keys, TOTP seed protection keys, provider credentials,
     webhook secrets, recovery material and privileged identities.
   - Record owner, purpose, scope, version, expiry and dependencies.
   - Separate user authenticator data from server-side service secrets.

B. PROTECT
   - Store secrets in approved secret manager/KMS/HSM.
   - Encrypt TOTP seeds and restrict decrypt operations.
   - Keep WebAuthn private keys on authenticators; protect server public-key
     records and credential metadata.
   - Never put plaintext secret in logs, source control or tickets.

C. AUTHORIZE
   - Grant least privilege to named people and workload identities.
   - Require approval/JIT for sensitive operations.
   - Separate requester, approver, operator and auditor where risk requires.
   - Review access and remove stale privileges.

D. OPERATE
   - Monitor key use, secret reads, decrypt volume and provider usage.
   - Audit enrollment, reset, recovery, rotation and revocation.
   - Review expiry and rotation schedule.
   - Validate integration quota and fallback behavior.

E. RESPOND TO SUSPECTED COMPROMISE
   - Declare/escalate and preserve evidence.
   - Identify asset, version, scope, owner and blast radius.
   - Contain suspicious identity/workload and limit access.
   - Revoke/rotate the affected credential or key.
   - Re-enroll only affected user factors when justified.
   - Verify old material is rejected and new path works.

F. RECOVER
   - Restore key access only through approved recovery procedure.
   - Validate backup integrity and key mapping.
   - Test with designated test accounts.
   - Verify audit and user impact.

G. CLOSE
   - Confirm containment, rotation/revocation and verification.
   - Record residual risk and user communication.
   - Assign corrective actions and run a follow-up drill.
~~~

Never use this runbook to arbitrarily export keys, bypass MFA, or grant admin privileges outside policy. Production changes require proper authority, scope, rollback, and audit.

## 15. Metrics for Secret and Access Management

| Metric | Meaning |
|---|---|
| Secret inventory coverage | Percentage of secrets/keys with owner, purpose, scope, and expiry |
| Privileged access review completion | Percentage of sensitive privileges recertified on time |
| Stale credential count | Expired or ownerless credentials |
| Rotation compliance | Percentage of rotations completed per policy |
| Revocation latency | Time from revocation decision until credential is no longer accepted |
| Unauthorized access attempts | Access attempts denied by policy, analyzed by risk |
| Secret exposure incidents | Incidents where secrets appeared in unauthorized locations |
| Key usage anomaly rate | Frequency of key operations deviating from baseline |
| Break-glass review completion | Percentage of emergency accesses reviewed after use |
| Restore test success | Percentage of key/secret recovery drills meeting criteria |
| MFA factor reset anomalies | Unusual resets/re-enrollments by user/cohort |
| Provider abuse indicators | Anomalous send volume, quota, and destinations |

Never optimize a single metric in isolation. For instance, 100% rotation compliance does not prove keys are protected if decrypt privileges are overly broad; low revocation latency helps little if one replica still accepts the old key.

## 16. Operational Drills and Testing

### 16.1. Recommended Drills

- Secret leaked in a repository or log.
- Provider API credential abused.
- TOTP encryption key suspected compromised.
- KMS/HSM unavailable.
- Rotation with a dual-key window.
- Admin account compromised.
- Recovery codes exposed.
- Backup restore requiring key recovery.
- Break-glass during primary IdP outage.
- Webhook signing secret rotation.

### 16.2. Testing Criteria

- Right owners/authorities engaged.
- Asset and blast radius accurately scoped.
- Evidence preserved.
- Safe containment without unintended outages.
- Old keys/credentials verified rejected.
- Audits complete and free of leaked secrets.
- User impact communicated accurately.
- Corrective actions tracked to completion.

### 16.3. Do Not Drill with Real Production Secrets Without Approval

Use test tenants, sandbox providers, or synthetic credentials. If policy requires a production exercise, obtain approval, scope, rollback, notifications, and a controller. Never intentionally expose a real key just to test a process.

## 17. Common Mistakes

| Mistake | Consequence | Proper Practice |
|---|---|---|
| Storing plaintext TOTP seeds | Single DB read exposes factors | Encrypt with protected key, restrict decrypt |
| Allowing support to view seeds | Expands who can hijack factors | Reset/re-enroll after identity verification |
| Treating WebAuthn private keys as server secrets | Wrong boundary and backup design | Private keys stay on authenticators; server protects public keys/metadata |
| Sharing provider tokens across environments | Large blast radius | Separate credentials, separate scopes |
| Wildcard decrypt permissions | Compromised workload reads too much data | Scoped identity/key policies |
| Secrets in CI logs | Hard to revoke and spreads across artifacts | Masking, secret managers, incident rotation |
| Rotation without an overlap plan | MFA outage or token validation failures | Versioned keys and tested cutovers |
| Keeping old keys indefinitely | Extends exposure window | Expiry and audited revocation |
| Backups lacking key recovery | Restored data cannot be decrypted | Test data + key recovery end-to-end |
| Shared break-glass accounts | No attribution, hard to audit | Named/JIT access, approvals, and expiry |
| Resetting all MFA when a provider token leaks | Unnecessary user disruption | Scope response to the compromised asset |
| Removing secret from repo and calling it done | Old credential remains valid | Revoke/rotate and inspect usage |
| Disabling MFA for quick recovery | Broad assurance downgrade | Scoped, approved, time-bound safe fallback |
| Measuring only rotation compliance | Misses broad access and misuse | Combine access reviews, audits, anomalies, and drills |

## 18. Review Checklist

### 18.1. Inventory and Classification

- [ ] All keys/secrets have owners, purposes, environments, and scopes.
- [ ] TOTP seeds, recovery codes, WebAuthn public keys, and service credentials are distinguished.
- [ ] Blast radius and dependencies are documented.
- [ ] No real secrets exist in source code, logs, tickets, or documentation.

### 18.2. Storage and Access

- [ ] Secrets are stored in approved systems.
- [ ] TOTP seeds are encrypted and decrypt access is restricted.
- [ ] Workload identities follow least privilege.
- [ ] Privileged actions require appropriate approval/JIT.
- [ ] Separation of duties applies to high-risk operations.
- [ ] Break-glass has auditing, expiry, and post-use review.
- [ ] Dev/test/prod secrets are separated.

### 18.3. Lifecycle and Recovery

- [ ] Key versions, expiries, and rotation owners are defined.
- [ ] Rotations have migration/cutover plans.
- [ ] Revocation and destruction require approval and evidence.
- [ ] TOTP seed compromise triggers properly scoped reset/re-enrollment.
- [ ] Recovery codes are single-use and revocable.
- [ ] Backups include key recovery and restore tests.
- [ ] KMS/HSM outages have rehearsed continuity plans.

### 18.4. Detection and Response

- [ ] Secret/key usage is audited.
- [ ] Decrypt volume and provider usage have anomaly monitoring.
- [ ] Asset-specific compromise playbooks exist.
- [ ] Procedures preserve evidence and determine blast radius.
- [ ] Old credentials are verified rejected.
- [ ] User/stakeholder communication follows policy.
- [ ] Post-incident actions have owners and effectiveness tests.

## 19. Applied Exercises with Solutions

### Exercise A — TOTP Seed Appears in Logs

Debug logs recorded a user's provisioning URI.

**Question:** How should you handle this?

**Guidance:** Restrict access and preserve evidence; locate log replicas/retention; treat as seed exposure, revoke the factor, and require re-enrollment per policy; eliminate the logging path and re-verify.

### Exercise B — SMS Provider API Token Exposed

A token appeared in CI logs.

**Question:** Is deleting the log sufficient?

**Guidance:** No. Revoke/rotate the token, inspect provider usage, restrict the new credential, fix CI secret handling, and inspect copies/log exports.

### Exercise C — Request to Export WebAuthn Private Keys

A team asks to back up passkey private keys from the server.

**Question:** Does this match the boundary?

**Guidance:** Not in standard WebAuthn. Private keys remain inside authenticators; servers store public keys and credential metadata. Design recovery via alternative authenticators or identity recovery policies.

### Exercise D — KMS Key Disabled

MFA verification fails after a key-administration action.

**Question:** What is the first action?

**Guidance:** Declare/escalate per impact, verify key state and approvals, follow the approved recovery procedure, and never manually export keys or bypass the KMS.

### Exercise E — Decrypt Volume Spikes

A workload performs decrypt operations at 20x baseline.

**Question:** What do you inspect?

**Guidance:** Identity, source, key ID, tenant, request correlation, deployments/changes, data access, and workload integrity. Contain per policy once credible evidence confirms risk.

### Exercise F — Rotation Causes Old Tokens to Fail

Provider webhooks send events signed by the old key during cutover.

**Question:** How should rotation be designed?

**Guidance:** Use key versioning and a short dual-verify window; switch writers to the new key, monitor key usage, and expire/revoke the old key after confirming provider cutover.

### Exercise G — Recovery Codes Exposed

A user reports a screenshot of recovery codes was sent to the wrong recipient.

**Question:** Must the TOTP seed also change?

**Guidance:** Revoke the recovery code set and reissue after identity verification. Only reset the TOTP seed if evidence shows the seed was also affected.

### Exercise H — Caller Demands MFA Reset over the Phone

Support receives a call claiming to be a senior executive demanding an urgent factor reset.

**Question:** What controls are required?

**Guidance:** Independent identity verification, policy-compliant approval, callback to a registered contact, auditing, and dual control for high-risk accounts. Never trust caller ID or self-asserted titles.

### Exercise I — Encrypted Backup Cannot Be Restored

A backup contains ciphertext, but the key reference was deleted.

**Question:** What is the lesson?

**Guidance:** Backup/restore tests must cover data, key versions, metadata mappings, and approved key recovery. Check retention and dependencies before destroying keys.

### Exercise J — Admin Leaves the Organization

An admin with key-management rights departs, yet their account remains enabled.

**Question:** What must be done?

**Guidance:** Revoke identity/sessions/privileges immediately per process, review recent actions, transfer ownership, and rotate any shared credentials.

### Exercise K — Secret Manager Outage

The MFA service cannot fetch provider credentials.

**Question:** Should fallback credentials be hardcoded?

**Guidance:** No. Use the approved failover/recovery design, scoped caches if permitted by the threat model, or safe functional degradation. Document user impact and never create bypasses.

### Exercise L — TOTP Encryption Key Suspected Exposed

No unauthorized decryption evidence exists yet.

**Question:** Should every user be reset immediately?

**Guidance:** Determine exposure, key purpose, access logs, and blast radius. Contain/rotate the encryption key per plan; re-enroll user TOTPs only if seeds may have been exposed, rather than resetting solely on unassessed ciphertext-key suspicion.

### Exercise M — Workload Holds Tenant-Wide Decrypt Rights

A service only needs to decrypt seeds for tenant A, yet policy grants access to all tenants.

**Question:** How do you improve this?

**Guidance:** Scope permissions by tenant/resource, separate keys or enforce context binding where architecture supports it, audit access, and run negative authorization tests.

### Exercise N — Break-Glass Lacking Audit Trail

During an incident, operators used a shared admin account without attributing who did what.

**Question:** What post-incident improvement is needed?

**Guidance:** Named emergency identities, requests/approvals, expiry, independent auditing, and post-use reviews. Include fallback logging when the audit service is down.

### Exercise O — Bulk OTP Sending

Provider usage spikes from a legitimate workload that may be suffering abuse.

**Question:** How do you distinguish a bug from compromise?

**Guidance:** Correlate login/enrollment events, destinations, tenants, rates, deployments, and identities. Enforce safe quota/route caps, preserve evidence, and coordinate with the provider.

### Exercise P — Scheduled Rotation Never Verified

The dashboard reports rotation success, yet the application still uses the old key.

**Question:** Which metric is missing?

**Guidance:** Key usage by version, residual old-key traffic, verification success, and revocation latency. Rotation job success does not prove consumer cutover.

### Exercise Q — Admin Changes RP ID

A WebAuthn RP ID change invalidates existing credentials.

**Question:** How should this be coordinated?

**Guidance:** Treat as a high-impact authentication configuration change; review domain/origin compatibility, canary, rollback, user impact, support readiness, and recovery. Never alter RP ID arbitrarily.

### Exercise R — Incident Closed Once New Token Works

The new token sends SMS, yet the old token and anomalous usage were never verified.

**Question:** Are exit criteria met?

**Guidance:** No. Confirm the old token is revoked, the rogue workload is contained, usage returns to baseline, audits are preserved, and follow-up actions have owners.

## 20. Practical Conclusion

Because an MFA service protects user accounts, its own secrets, keys, and administrative privileges must be treated as high-value assets. Start with an inventory and threat model, clearly distinguish server-side keys from authenticator secrets and public credentials, and design storage, authorization, lifecycles, auditing, and recovery for each class.

TOTP seeds must be guarded as shared secrets; recovery codes are recovery credentials; WebAuthn private keys normally reside on authenticators while servers protect public keys and metadata. Provider tokens, webhook secrets, encryption keys, and privileged identities differ in purpose, scope, and rotation workflows. Apply secret managers/KMS/HSM, least privilege, separation of duties, and just-in-time access aligned with risk; test both backups and key recovery.

When compromise is suspected, preserve evidence, identify the exact asset and blast radius, contain identities/workloads, revoke or rotate systematically, protect users, and verify old credentials are rejected. Never reflexively reset all factors or disable MFA; actions must match evidence and remain under control.

**A trustworthy MFA system does not merely verify users' factors accurately; it also protects the secrets, keys, and operational privileges underlying that verification.**
