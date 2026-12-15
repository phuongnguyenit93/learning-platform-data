# Credential Runbook

## Objectives and Scope

The credential runbook provides standardized operational procedures for creating, verifying, changing, recovering, upgrading, and revoking credentials. In the password hashing module, the focus is on user passwords and the data needed to verify passwords securely throughout the account lifecycle.

Runbooks help development, operations, and security teams execute common tasks in a consistent order, know what to inspect before making changes, recognize successful execution, and respond when exposure indicators arise. Every operation must have an accountable owner, defined blast radius, audit trail, and error-handling plan.

Scope includes:

- Creating accounts and storing new password hashes.
- Verifying passwords during login flows.
- Changing passwords while a user is logged in.
- Resetting passwords via verified recovery channels.
- Upgrading legacy hashes on user login or when policies change.
- Managing peppers if used by the system.
- Responding to suspected leaks of hash databases or related secrets.
- Recovering services post-incident, disabling accounts, and ending credential lifecycles.

This runbook does not replace the organization's identity management, access approval, incident response, or general key management procedures. When operations intersect those processes, coordinate with the corresponding owners and follow active policies.

## Classifying Authentication Data

Before operating, distinguish data types to apply the proper protections:

| Data | Handling |
|---|---|
| User password | Exists in memory only as long as needed to verify or hash; never logged or stored in plaintext |
| Password hash and salt | Stored in an access-controlled credential store; hashes need a self-describing format indicating algorithm and parameters |
| Pepper | If used, stored separately from the database in a secrets manager, KMS, or HSM; restrict access and maintain a recovery plan |
| Reset tokens or verification codes | Temporary credentials; randomly generated, purpose- and time-bounded, storing only digests where appropriate |
| Session cookies and refresh tokens | Protected like bearer credentials; support revocation, expiration, and never log values |
| Service or database connection credentials | Managed in a separate secrets store with least privilege and rotated per secrets management procedures |

A password hash is not a decryptable password. When changing or resetting a password, the system accepts a new password from the user and computes a new hash. No legitimate operational task ever decrypts an old hash to retrieve a password.

Salt is a unique random value per password, stored with the hash for verification. Salt does not need to be secret. Pepper is an optional extra secret; if used, it must be stored separately from the hash store and never embedded directly in source code or public config files.

## Mandatory Operational Principles

1. Use a maintained password hashing library and an approved configuration. Prefer Argon2id where supported by the platform; choosing bcrypt, scrypt, or PBKDF2 requires compatibility justification and tested configurations.
2. Generate a fresh salt via a CSPRNG for every password. Let the library manage salts and hash formats when its API supports it.
3. Store complete algorithm, version, and required parameters inside the hash string or metadata securely bound to the record.
4. Select computational cost based on benchmarks in a production-like environment, balancing offline guessing resistance against login latency and throughput capacity.
5. Use the library's verification API. Never manually compare hash strings, write custom algorithms, or use fast hashes like SHA-256 directly to store passwords.
6. Never log passwords, hashes, reset tokens, session tokens, peppers, or secret keys in logs, tickets, traces, or support reports.
7. Credential data updates must have concurrency control. Never let two login or reset requests overwrite a newer update.
8. Restrict access to hash databases and backups. A stolen hash dump can be guessed offline without passing through the application's login rate limits.
9. Monitor both security and availability: login success rates, verification latency, library errors, remaining legacy hash counts, and abuse signals.
10. Every change to algorithms, parameters, libraries, or peppers requires an approver, rollout plan, success criteria, and evaluated rollback plan.

## Credential Lifecycle Diagram

~~~mermaid
flowchart TD
    A[Create account or set password] --> B[Generate salt and compute password hash]
    B --> C[Store hash with metadata]
    C --> D[User logs in]
    D --> E[Verify via library]
    E -->|Invalid| F[Reject and log security event]
    E -->|Valid| G{Hash still meets policy?}
    G -->|Yes| H[Issue session per policy]
    G -->|No| I[Generate new hash from verified password]
    I --> J[Conditional update]
    J --> H
    H --> K[Change, reset, or revoke as needed]
    K --> B
~~~

States in the diagram represent logical stages. A system may span multiple services or data stores, but accountability for verification, logging, and revocation must be clearly assigned.

## Pre-Operation Preparation

Before any credential change, the operator must determine:

- Affected environment and services: development, testing, staging, or production.
- Target account or account cohort; avoid broad queries when handling a single user.
- Operation purpose: creation, password change, reset, hash upgrade, incident handling, or deactivation.
- Execution permissions and required approvals; bulk operations or those affecting privileged accounts require stricter controls.
- Current application version, password hashing library, algorithm, and parameters.
- Backup state, recovery capability, and outcome monitoring method.
- Communication channels with the service owner and incident response team if anomalies arise.

Never ask users to send passwords via chat, email, or tickets for troubleshooting. When testing is needed, use test accounts and synthetic passwords managed securely.

## Runbook 1: Account Creation or Initial Password Setup

**When to use:** A user registers an account, is provisioned a new account, or completes initial password setup.

**Procedure:**

1. Confirm the account creation flow is authenticated and normalize identifiers per system rules.
2. Validate the new password against current policy, including minimum/maximum length and checks against common or breached passwords if supported.
3. Call the library's hash generation API using the approved configuration. The library must generate a fresh salt for this record.
4. Save the password hash and required metadata to the account record. Do not store plaintext passwords or emit them in analytics events.
5. Ensure account creation and hash storage are atomic/consistent; if storage fails, never leave an account able to log in without a valid credential.
6. Log the credential creation or setup event with an appropriate internal account ID and timestamp, without sensitive contents.
7. Return a clear response to the user and require contact-channel verification if registration policy demands it.

**Completion verification:** User can log in with the newly set password; wrong passwords are rejected; the record holds only an approved-format hash; logs contain no passwords.

**On failure:** Never fall back to storing a plaintext password. Leave the account inactive or prompt the user to retry through a safe flow. Log a non-sensitive operational error code and escalate to the owning team if library or storage errors persist.

## Runbook 2: Verifying Passwords at Login

**When to use:** A user submits login credentials to access the system.

**Procedure:**

1. Normalize identifiers and apply rate limiting by account, IP address, device, or risk signals. Do not rely on a single limiting dimension.
2. Look up the account record and login eligibility status. Responses for non-existent identifiers, wrong passwords, or disallowed accounts must avoid leaking details to outsiders.
3. For existing accounts, retrieve the stored hash string and invoke the library's verify API with the user-submitted password.
4. For non-existent accounts, perform a dummy computation of comparable cost to reduce response timing differences, depending on architecture and resource budget.
5. If verification fails, reject the login, increment counters or abuse-detection signals, and return a generic message. Never log passwords or hashes.
6. If verification succeeds, check that the account remains active and evaluate extra auth requirements such as MFA.
7. Check whether the hash needs upgrading via the library's API. If so, execute Runbook 5 after verification succeeds.
8. Issue sessions or refresh tokens only after all login conditions are satisfied.

**Completion verification:** Correct passwords verify; wrong passwords do not create sessions; login limits and MFA remain enforced; logs contain only events and necessary metadata.

**If latency spikes abnormally:** Check CPU, memory, data store latency, concurrent verification count, and recent parameter changes. Apply load shedding at the login tier to protect the service. Never arbitrarily lower hash cost in production without risk assessment and approval.

## Runbook 3: Changing Password While Logged In

**When to use:** A user wants to change their password from account settings.

**Procedure:**

1. Require a valid login session and re-authenticate per risk level, such as requiring the current password or recent MFA.
2. Check CSRF protections, request origin, and rate limits for credential change operations.
3. Verify the current password against the stored password hash using the library's API.
4. Validate the new password against policy and check against common or breached password lists.
5. Compute a new hash using the current configuration and a fresh salt.
6. Perform a conditional update based on the version or hash value already read to avoid overwriting concurrent changes.
7. Revoke other sessions and refresh tokens per policy. If keeping the current session, require explicit rationale and defined behavior.
8. Send a security notification to the verified contact channel and log the password change event.

**Completion verification:** The new password works for login; the old password is no longer accepted; old sessions are handled per policy; notifications are sent without secrets.

**If concurrent update fails:** Re-read account state and ask the user to retry if necessary. Never automatically overwrite a hash just updated by another request.

## Runbook 4: Password Reset via Recovery Channel

**When to use:** A user forgets their password or needs a reset after a security decision.

**Procedure:**

1. Accept requests through the official interface. Return identical responses for existing and non-existent accounts to curb account enumeration.
2. Apply rate limits by identifier, IP, device, and global traffic; never lock an account simply because many reset requests arrive.
3. Send links only to verified recovery channels. Generate random tokens via CSPRNG bound to the exact account, purpose, and expiration.
4. Store only the token digest in the database. The raw token is sent only to the user over the recovery channel and never logged.
5. When receiving a completion request, verify the token matches the purpose, is unexpired, unused, and unrevoked.
6. Validate the new password and compute a hash using the current configuration and a fresh salt.
7. Within a transaction, conditionally consume the token, update the hash, and revoke other reset tokens. Only one concurrent request may succeed.
8. Revoke sessions and refresh tokens per policy, preserve enrolled MFA, and send a password-change notification.

**Completion verification:** Tokens are single-use; expired or used tokens are rejected; the new password works; old sessions are revoked per policy.

**If the user lost recovery channels:** Escalate to the organization's dedicated identity verification process. Never bypass verification based on phone requests, easily found personal info, or caller urgency.

## Runbook 5: Upgrading Hashes on Login

**When to use:** The current hash still verifies, but its algorithm, library version, or parameters fall below current policy.

**Procedure:**

1. Begin only after the library successfully verifies the old hash.
2. Use the library's API to check if the hash needs rehashing. Do not parse hash strings with custom logic.
3. If needed, generate a new hash from the freshly verified password using the current algorithm, parameters, and a fresh salt.
4. Conditionally update the record: replace only if the stored hash still equals the verified hash. This stops a stale login request from overwriting a newly changed or reset password.
5. If the update fails because the record changed, do not overwrite. The login session may proceed per verification outcome and session policy, while ensuring the newer credential is untouched.
6. Increment aggregate counters for upgraded hashes and record errors by category without logging hashes.

**Completion verification:** The new record verifies the same password; the new hash uses current configuration; the user's password was not altered.

**If the old hash is no longer supported by the library:** Do not write a custom decoder or verifier. Route the case into a controlled recovery plan, potentially requiring a password reset after verifying account control.

## Runbook 6: Changing Password Hashing Algorithms or Parameters

**When to use:** Upgrading from bcrypt, scrypt, or PBKDF2 to a new config; raising cost; updating library versions; or tuning configs for infrastructure capacity.

**Before changing:**

- Define the target policy, algorithm, and approved parameters.
- Benchmark on production-like hardware and load, including p50/p95/p99 latency, memory, CPU, and concurrency.
- Check library limits, hash format, legacy data compatibility, and behavior with long passwords.
- Define post-login upgrade logic, inactive account handling, and projected remaining legacy records.
- Ensure all running application versions can read hash formats produced by the new version during rollout.
- Prepare dashboards, alerts, deployment windows, and designate who can halt rollout.

**Deployment:**

1. Release a library capable of verifying old formats and creating the new format.
2. Enable new hash creation incrementally by environment or small traffic slice.
3. Monitor latency, verification errors, hashing errors, CPU, memory, and login success rates.
4. Expand gradually while metrics remain within approved thresholds.
5. Enable legacy hash upgrades on successful login and monitor remaining counts.
6. Handle inactive accounts by approved deadlines and policy; never assume all old hashes will disappear on their own.
7. Once exit criteria are met, remove old hash creation paths and update operational docs.

**Rollout stop conditions:** Abnormal spikes in verification errors, latency breaching service thresholds, resource exhaustion, format compatibility bugs, or newly discovered library security flaws. Upon halting, retain verification support for existing formats. Never delete metadata or bulk-overwrite hashes to roll back.

Rolling back application versions must not break verification of newly created hashes. Test backward compatibility before rollout and prepare a remediation plan if old versions cannot read the new format.

## Runbook 7: Managing Peppers

**When to use:** The system adds a pepper as an extra defense layer beyond salts.

A pepper is a secret with a wider blast radius than a salt. If a pepper leaks alongside a hash dump, its added benefit can be lost. Therefore:

1. Store peppers in an appropriate secrets manager, KMS, or HSM; never place them in the same database as password hashes.
2. Grant pepper read access only to required services and workload identities. Prefer machine identity mechanisms over distributing secret files.
3. Audit secret access and permission changes; never log secret values.
4. Maintain a service recovery plan if the secrets manager becomes unavailable. Never build a fallback that skips the pepper without proper assessment and approval.
5. When rotating peppers, determine exactly how the pepper participates in hashing. If hashes cannot be recomputed without the original password, support multiple pepper versions during a transition window and upgrade hashes on user login, or require resets for un-upgraded accounts.
6. After confirming old records have been transitioned or handled, revoke the old pepper version per plan and archive evidence.

**When pepper exposure is suspected:** Trigger incident assessment, restrict secret access, inspect usage trails, assess exposure alongside leaked hash data, and plan rehashing or resets. Never assume changing the pepper value in the secrets store automatically updates existing hashes.

## Runbook 8: Suspected Password Hash or Credential Exposure

**Triggers:** Unauthorized access to database or backups; hashes appearing in logs, tickets, or code repos; compromised service account with credential read access; leaked pepper or related keys; indicators of mass guessing or account takeover.

**Initial handling:**

1. Open a security incident and notify incident response, service owner, security, and accountable stakeholders per procedure.
2. Preserve logs, access metadata, timestamps, access sources, and change trails. Never copy hashes or secrets into regular discussion tickets.
3. Restrict or revoke unauthorized access; isolate compromised components as required and directed by incident response.
4. Determine exposed data types: password hashes only, peppers as well, reset tokens, session tokens, identifiers, or other data.
5. Assess account count, privilege levels, hash algorithms and parameters, backup accessibility, and the attacker's access window.
6. Revoke potentially compromised sessions and refresh tokens. Revoke active reset tokens if exposure is possible.
7. Decide on mandatory resets, prioritizing privileged accounts or accounts showing takeover signs. Plans must account for offline guessing capabilities.
8. If peppers or key-management secrets were exposed, execute controlled rotation and re-evaluate hashes relying on those secrets.
9. Monitor anomalous logins, reset requests, verification failures, and takeover indicators post-incident.
10. Record decisions, approvers, timestamps, and remediation evidence per incident response procedures.

**Note:** Changing a password or pepper does not erase stolen hashes. Exposed hashes can still be guessed offline. Rate limiting at the login screen does not stop guessing against a stolen data copy. Assess risk based on algorithm, parameters, password quality, pepper exposure, and account criticality.

## Runbook 9: Restoring from Backup

**When to use:** Restoring the authentication database after data corruption, infrastructure outages, or recovery drills.

**Procedure:**

1. Verify backup source, creation timestamp, integrity, and operator permissions.
2. Restore into a controlled environment with restricted read access, never placing credential data into shared dev environments.
3. Confirm current application and library versions can verify hash formats inside the backup.
4. Reconcile the backup timestamp against subsequent credential changes, reset events, session revocations, and security incidents.
5. If an old backup could resurrect revoked reset tokens or stale passwords, invalidate related tokens and sessions before opening the service.
6. If a data breach occurred, do not restore affected backups to production until assessment and response actions are complete.
7. Test login using approved test accounts, verify valid/invalid hashes, and audit data permissions.
8. Record actual RPO/RTO, data discrepancies, and corrective steps.

**Completion verification:** Service verifies credentials properly; required tokens and sessions are invalidated; data store permissions are correct; no secrets were leaked into logs or improper environments.

## Runbook 10: Disabling and Ending Account Lifecycles

**When to use:** Employee offboarding, compromised accounts, unneeded accounts, or policy-mandated deletion requests.

**Procedure:**

1. Verify the request and authorization; for privileged accounts, coordinate with system owners.
2. Disable login or transition account state per policy.
3. Revoke sessions, refresh tokens, reset tokens, and related credentials.
4. Revoke system, group, API, and other resource permissions per identity management procedures.
5. Check data retention obligations. Delete or anonymize authentication records when permitted and once retention needs expire.
6. For shared accounts or service credentials, identify dependent users and systems before revoking to avoid unexpected outages.
7. Record requester, approver, deactivation timestamp, and verification results.

Do not assume deleting a password hash suffices to end an account lifecycle. Other sessions and credentials that continue granting access must also be revoked.

## Operational Monitoring and Alerting

Metrics should be aggregated by service and environment without sensitive data:

| Metric | Purpose |
|---|---|
| Password hash verification latency p50/p95/p99 | Spot overly costly configs or performance degradation |
| Verification and login failure rates over time | Spot implementation bugs, password guessing attacks, or anomalies |
| Hash counts by algorithm/version/parameters | Track upgrade progress and spot remaining legacy configs |
| Hashes upgraded after login | Measure migration progress over time |
| Hash creation and verification error rates | Spot library, configuration, or data bugs |
| Reset requests, expired token rates, and rate-limited requests | Detect abuse and evaluate recovery UX |
| Reset success rate and completion time | Identify friction points for users |
| Access events on hash stores, backups, and peppers | Detect unauthorized access or permission changes |

Set thresholds based on system baselines and service targets. Alerts must specify service, environment, time window, impact severity, and remediation guidance; avoid putting hashes or tokens in alert payloads.

## Operational Evidence to Retain

Every major credential change needs an audit trail sufficient to reconstruct decisions:

- Request or incident ID, service, and environment.
- Operator, approver, and timestamp.
- Scope of affected accounts or cohorts, preferring aggregate counts.
- Library version, algorithm, and before/after parameters.
- Benchmark results, verification tests, and compatibility tests for algorithm changes.
- Rollout results, remaining legacy format hashes, and resolved errors.
- Evidence of revoked sessions, reset tokens, or access permissions where required.
- Results of log, backup, and permission audits confirming no credential leaks.

Never store plaintext passwords, real hashes, raw tokens, peppers, or secret keys in evidence records. If credential data inspection is required, use access-controlled investigation channels following incident response procedures.

## Credential Change Checklist Template

~~~text
Request: _______________________________
Service / environment: _________________
Operation type: create / change / reset / rehash / rotate / revoke
Account scope: _________________________
Operator: ______________________________
Approver: ______________________________

Pre-operation
[ ] Request and authorization verified
[ ] Scope and impact identified
[ ] Algorithm, parameters, and library version checked
[ ] Backups, monitoring, and recovery plan verified
[ ] Handling for sessions, reset tokens, and MFA defined

Post-operation
[ ] Valid/invalid outcomes verified with appropriate test accounts
[ ] Hash confirmed to use approved configuration
[ ] Tokens and sessions confirmed handled per policy
[ ] Logs verified free of secrets
[ ] Errors, latency, and login rates monitored
[ ] Evidence saved and request status updated

Outcome: success / failed / needs monitoring
Non-sensitive notes: _________________________________
~~~

## When to Stop and Escalate

Halt operations and escalate to the owner or response team when:

- Hashes, passwords, tokens, or peppers are discovered in logs, tickets, or code repos.
- Existing data's algorithm or hash format cannot be identified.
- Signs of unauthorized access to databases or backups appear.
- Verification error rates spike suddenly after a change.
- Sessions or reset tokens cannot be revoked per policy.
- Peppers or the secrets manager are unavailable without an approved fallback.
- Reset or password change requests lack trustworthy identity verification.
- Change scope exceeds approved boundaries or impacts privileged accounts unexpectedly.

Never unilaterally lower hashing standards, disable MFA, skip reset verification, or export credentials as a quick fix without proper assessment and approval.

## Runbook Completion Criteria

A credential operation is complete only when the system is in a consistent state, users or services can operate within granted permissions, old credentials requiring revocation are invalidated, and operational evidence is securely archived. If open errors or monitored risks remain, document the owner, remediation deadline, and closure criteria; never mark complete merely because an update command ran without error.
