# Credential containment: isolating and stopping credential exposure incidents

## 1. What is credential containment?

**Credential containment** is the set of urgent actions taken to prevent exposed credentials from continuing to be used, limit the attacker's access scope, and protect related accounts and systems while the response team investigates the incident.

Credentials may include passwords, password verifiers, peppers, reset tokens, session cookies, access/refresh tokens, API keys, SSH keys, MFA seeds, or workload credentials. Each type has different exploitation paths and revocation methods. Therefore, "changing passwords" is not sufficient to handle every credential incident.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, clearly distinguish:

- **Plaintext password exposed:** attackers can attempt direct logins and test password reuse on other services.
- **Password verifier exposed:** attackers can perform offline guessing; risk depends on KDF, parameters, password strength, and data scope.
- **Pepper/key exposed:** an additional layer of protection may be weakened; scope depends on architecture and key version.
- **Session/token exposed:** attackers can use granted privileges without knowing the password.
- **API/service credential exposed:** may impact workloads, integrations, or many resources beyond user accounts.

> **Principle:** Identify the credential type and the privileges it grants, stop the attacker from continuing to use it, preserve necessary evidence, revoke/rotate the right secret, and verify the system has returned to a safe state.

## 2. How containment differs from eradication and recovery

Incident response typically has multiple phases. Containment is the step that limits damage while investigating and eliminating the root cause:

| Phase | Goal | Examples |
| --- | --- | --- |
| **Preparation** | Readiness before an incident | Credential inventory, owners, revoke paths, runbooks |
| **Detection / analysis** | Confirm the incident and scope | Classify secret, timeline, affected accounts/workloads |
| **Containment** | Stop ongoing access, reduce blast radius | Revoke tokens, disable credentials, isolate workloads |
| **Eradication** | Remove root cause and persistence | Patch logger, remove backdoors, fix permissions, replace exposed keys |
| **Recovery** | Controlled service restoration | Re-enable accounts, issue new credentials, monitor |
| **Lessons learned** | Prevent recurrence | Regression tests, policies, alerts, ownership |

Do not wait for the entire investigation to finish before containment if the credential can still be used. Conversely, hasty actions without scoping can cause service outages, destroy evidence, or lock out legitimate users by mistake.

## 3. When to trigger the containment process

Trigger signals may come from:

- Passwords, verifiers, tokens, or keys appearing in out-of-scope logs, tickets, repositories, or artifacts.
- Unauthorized access to a database dump or backup containing credentials.
- Detection of credential stuffing, password spraying, or logins from suspicious sessions.
- Users reporting phishing, malware, or compromised devices.
- Secret scanners detecting a potentially active key.
- A vendor, CI, or telemetry provider reporting unauthorized access to sensitive data.
- Exposure of a pepper, KMS key, API key, or service credential.
- An account showing signs of takeover after a password reset or MFA change.

Not every alert confirms a compromise. Explicitly record the confidence level: **suspected**, **confirmed exposure**, or **confirmed misuse**. Even so, credentials with active access must be assessed rapidly whenever credible signs appear.

## 4. Severity classification

Assess severity based on usability, scope, privileges, and exposure duration:

| Factor | Questions |
| --- | --- |
| Secret type | Plaintext, verifier, token, pepper, API key, or MFA seed? |
| Scope | One account, one tenant, many users, or the entire system? |
| Privileges | Regular user, admin, database, cloud control plane, or production workload? |
| Usability | Is the secret still valid? Usable from the Internet or only internal networks? |
| Duration | Exposed for seconds, days, or long-lived copies already exist? |
| Evidence of misuse | Anomalous logins, token usage, privilege escalation, or data access? |
| Reuse | Might the password be reused on other services? Is the key shared across workloads? |
| Containability | Can it be revoked immediately or does rotation require overlap to avoid outage? |

### Classification examples

- **Critical:** production signing/identity key or admin credential exposed with evidence of attacker use.
- **High:** plaintext passwords, active refresh tokens, or database credentials exposed at significant scope.
- **Elevated:** password verifier dump accessed without evidence of cracking yet; still requires assessing offline attack risk and KDF strength.
- **Contained / low residual risk:** synthetic test marker appeared in an isolated test sink, with no real credentials or actual privileges.

These are examples for organizations to design a severity matrix. Use your organization's approved criteria and response SLAs rather than treating these labels as a mandatory standard.

## 5. Establishing incident command and authority scope

A credential incident often involves multiple teams: identity/authentication, database, cloud/platform, SOC, application owners, privacy/legal, support, and communications.

Roles that should be defined beforehand:

- **Incident commander:** decides priorities, severity, scope, and phase transitions.
- **Identity/security lead:** classifies credentials and chooses revoke/reset/rotation actions.
- **Platform/database lead:** locks down access paths, protects data, and handles recovery.
- **Evidence owner:** collects evidence and maintains chain of custody.
- **Service owner:** identifies dependencies and tests functionality after rotation.
- **Communications/privacy/legal:** evaluates notification obligations and messaging content.

Only personnel with appropriate authorization may execute changes in production. Record the actor, approval, timestamp, ticket/incident ID, and outcome; avoid sharing secrets in chat or tickets.

## 6. Containment workflow diagram

~~~mermaid
flowchart TD
    A["Alert / report received"] --> B["Open incident and assign commander"]
    B --> C["Classify credential type and severity"]
    C --> D["Preserve minimum necessary evidence"]
    D --> E["Stop ongoing exposure / isolate source"]
    E --> F["Revoke or rotate affected credentials"]
    F --> G["Invalidate sessions and dependent grants"]
    G --> H["Check account/workload and data access"]
    H --> I["Remove root cause and persistence"]
    I --> J["Issue replacement credentials safely"]
    J --> K["Validate recovery and monitor"]
    K --> L["Close containment / lessons learned"]
~~~

The sequence may change based on risk severity. If an attacker is actively using a live token, revocation may need to happen before collecting full telemetry; preserve feasible evidence without prolonging the exploitation window.

## 7. Initial triage: the first 15 minutes

In the initial phase, focus on answering questions that change containment decisions:

1. Which secret is exposed or potentially exposed?
2. Is the secret real and still valid?
3. Which account, tenant, workload, or environment does it belong to?
4. Who or what components can read the sink?
5. Has the data been accessed, downloaded, exported, or replicated?
6. Are there signs of unauthorized use after the time of exposure?
7. Do other credentials share the same key, password, or secret?
8. Can it be revoked immediately or does rotation require overlap to avoid outage?
9. Who is the owner and who has approval authority?
10. What evidence must be preserved before modifying the system?

You do not need the complete root cause to begin containment. Clearly record assumptions, unknowns, and who is responsible for verifying them.

## 8. Preserving evidence without exposing more secrets

Useful evidence may include:

- Event timestamps and timezones.
- Redacted event/request/trace IDs.
- Sink name, object ID, index, bucket, or artifact reference.
- Access audits: principal, operation, source, and outcome.
- Pseudonymous credential references, credential type, and key version.
- Application/configuration version and deployment timestamp.
- Aggregate count of affected records/accounts.

### Do not copy secrets into incident tickets

- Do not paste passwords, full verifiers, tokens, peppers, or private keys into chat, email, or tickets.
- Do not take screenshots containing secrets and share them with a broad group.
- Do not download dumps to personal machines for a "quick look."
- Do not run queries exporting all credentials when only counts or metadata are needed.
- Do not delete logs or backups before determining evidence preservation requirements.

If inspecting a single record is necessary, use tools with access control, auditing, and redaction. Record references to the evidence location instead of duplicating secret contents.

## 9. Containment when plaintext passwords are exposed

Plaintext passwords are credentials that can be used directly. Once real password exposure is confirmed:

1. Identify affected accounts and the exposure window.
2. Require password resets for affected accounts within the verified scope.
3. Invalidate old passwords once the reset or disable takes effect.
4. Revoke related sessions, refresh tokens, and remember-me credentials per risk policy.
5. Check MFA, recovery channels, trusted devices, and password resets near the exposure time.
6. Assess the likelihood of password reuse on other services; advise users to change passwords elsewhere if appropriate.
7. Send notifications through verified communication channels without including the old password.
8. Monitor for anomalous logins, resets, MFA enrollments, and session issuance.

### If plaintext appears in logs

Containment must address both the **log-generating source** and all copies:

- Disable or fix the instrumentation capturing request bodies.
- Restrict access to log indices and exports.
- Identify replicas, archives, vendors, SIEMs, backups, and tickets containing the data.
- Execute purge/retention actions per incident policy and evidence preservation obligations.
- Reset affected credentials; deleting logs alone does not invalidate old passwords.

Do not assume every password in logs belongs to an active account; verify records, test vs. production environments, and scope before sending mass resets.

## 10. Containment when password verifiers are exposed

A verifier is not a plaintext password, but it allows an attacker to perform **offline guessing** without interacting with the login endpoint. Salts are usually not secret; they prevent precomputation and ensure each verifier has a distinct salt, but they do not prevent guessing weak passwords.

Evaluate the number and types of accounts in the dump, scheme (Argon2id/bcrypt/scrypt/PBKDF2/legacy), cost, salt length, output format, pepper, password policy, download scope, and evidence of cracked passwords or unauthorized logins.

### Containment actions

1. Block further access to the database, export, or log source.
2. Identify affected accounts and verifier records in aggregate form.
3. Inspect KDF scheme/cost and reader policies; do not run resource-heavy benchmarks on the production database during an incident.
4. Prioritize resets/step-up for privileged accounts, weak passwords, or accounts showing signs of cracking.
5. Consider mandatory resets based on evaluated scope and risk; do not assume a verifier leak is always identical to a plaintext leak.
6. Revoke sessions/tokens if there are signs of credential stuffing or account takeover.
7. Increase monitoring for anomalous logins, breached-password signals, and reset abuse.
8. Plan upgrades for legacy KDFs when users validly authenticate or reset.

**An exposed verifier cannot be rehashed into a new verifier without the plaintext password.** KDFs are one-way functions. Do not create a "hash of a hash" as a password replacement; use a verified reset or opportunistically upgrade the verifier after a successful verification.

## 11. When a pepper is exposed

A pepper is an additional secret kept outside the database and combined into password hashing according to the chosen architecture. If both the pepper and verifiers are exposed, the benefit of this extra layer can be lost.

Before rotating, determine the pepper version, how many accounts/services/environments use the key, how it is integrated pre- or post-KDF, whether readers support multiple key versions, whether rewrapping is possible or plaintext passwords are required, and secret manager audits/backups/replicas.

### Rotation is not as simple as changing an environment variable

If the pepper participates in the KDF input, the system needs the old pepper to verify old verifiers. You cannot compute a new verifier from an old verifier alone without the password.

A migration strategy may be:

1. Provision a new key version in KMS/secret manager.
2. Readers support both old and new key versions during a controlled migration window.
3. Writers use the new key for new or reset passwords.
4. When a user logs in validly, verify using the key version recorded in the record, then rehash using the new key with a fresh salt and CAS.
5. Monitor the count of verifiers still relying on the old key.
6. Once no records require the old key, retire the old key upon approval.

If the pepper was compromised and retaining the old key creates ongoing risk, the organization may need mandatory resets for the relevant account cohort to eliminate the dependency faster. **Do not delete the old key before having a plan for dependent verifiers**, otherwise legitimate users will be locked out.

## 12. Containment when reset tokens are exposed

Reset tokens are typically bearer credentials granting the ability to set a new password. Actions:

- Revoke affected tokens/challenges and any tokens from the same potentially exposed batch.
- Check whether tokens were already used, creation/expiry timestamps, and account references.
- Verify whether any password resets occurred after the token exposure.
- If a password was changed without authorization, treat it as an account takeover: reset again via trusted recovery, revoke sessions, and review MFA.
- Do not send new tokens through the same compromised channel.
- Use purpose-bound, short-TTL, one-time-use tokens and store digests rather than raw tokens if the architecture supports it.
- Check whether URL queries, email click tracking, proxy/access logs, or analytics captured the token.

If the token was only exposed in an isolated test fixture with no real privileges, document the test finding rather than disabling production accounts.

## 13. Containment when sessions or access/refresh tokens are exposed

Active tokens can grant access without requiring a password. Actions depend on token type:

| Credential | Containment |
| --- | --- |
| Web session cookie | Revoke session ID / server-side session; require re-authentication |
| Refresh token | Revoke token family / rotation chain; check reuse detection |
| Opaque access token | Introspection/denylist or revoke at the authorization server |
| Self-contained JWT | Check auth version, denylist, key rotation, or TTL; token may remain valid until expiry |
| Remember-me token | Revoke token family and delete trusted-device bindings per policy |
| OAuth grant | Revoke grant/consent and related tokens |

### JWTs do not disappear when refresh tokens are deleted

If a resource server only verifies the signature and `exp`, already-issued JWTs may continue to be accepted until expiration. Containment must understand precisely whether introspection/auth-version lookup exists, whether there is a `jti` denylist, how much access token TTL remains, whether the signing key is shared across services/tenants, and whether rotating the signing key will impact valid tokens system-wide.

Do not claim "everything is revoked" when only refresh tokens have been revoked. Clearly state what has been invalidated and what validity window remains.

## 14. Containment when API keys or service credentials are exposed

API keys can grant broad permissions and be embedded in workloads, pipelines, or partner integrations. Before rotating, identify the owner, scope, audience, environment, dependencies, and usage history.

A safe procedure:

1. Identify the key ID/reference; do not put the key value in tickets.
2. Check usage logs, scope, and accessed resources after the suspected exposure time.
3. Create a new key with least-privilege scope and a clear owner.
4. Update consumers/workloads using a time-boxed overlap strategy if needed.
5. Verify requests using the new key succeed and no consumers still use the old key.
6. Revoke the old key and confirm rejection at every gateway/resource server.
7. Inspect CI variables, container images, configs, backups, and vendor copies.

Do not rotate a workload's key without identifying dependencies if doing so would break production. However, do not extend the overlap indefinitely; set a deadline, owner, and alert for the old key.

## 15. Service identities, workloads, and shared credentials

A secret may be shared across multiple jobs or environments. Rotating a key can break uninventoried workloads.

Containment must:

- Build a consumer inventory from secret manager audits, deployment configs, and service ownership.
- Distinguish production, staging, development, and local tests.
- Prefer workload identity / short-lived credentials where the platform supports them.
- Issue separate credentials per service, scope, and environment.
- Never share one API key across multiple tenants or unrelated services.
- Replace secrets via rolling deployments with health checks.
- Revoke the old credential after verifying all consumers have migrated.
- Alert on any continued use of the old credential during the overlap period.

If not all consumers have been identified yet, isolate high-risk workloads and restrict permissions on the old key while continuing inventory; do not quietly create additional copies of the secret to "keep things running."

## 16. Containment when MFA seeds or recovery codes are exposed

An MFA seed allows generating future OTPs; recovery codes are typically single-use credentials. When exposed:

- Disable affected seeds/factors and require re-enrollment through a trusted verification process.
- Revoke issued recovery codes and generate a new set after verification.
- Review factor changes, recovery usage, password resets, and session issuance around the exposure window.
- Revoke sessions if there are signs an attacker bypassed MFA.
- Notify users through verified channels.
- Never log OTPs, seeds, QR enrollment secrets, or recovery codes.

If only a single short-lived OTP code was exposed, evaluate the time window and usage state; do not automatically apply the exact same handling as a long-term seed.

## 17. Account takeover: per-account containment

When there is evidence an account has been taken over:

1. Block or restrict logins according to incident policy.
2. Revoke all associated sessions and refresh tokens.
3. Reset the password via an independently verified recovery channel.
4. Check for changes to email/phone, MFA factors, passkeys, trusted devices, and OAuth grants.
5. Revoke API keys/PATs or permissions created during the compromise window.
6. Review post-login activity: data reads, exports, permission changes, newly created credentials.
7. Restore recovery factors and send a security notification.
8. Monitor for re-entry attempts, password reset abuse, and session reuse.

Do not simply reset the password and close the ticket. The attacker may have established persistence via OAuth grants, API keys, recovery methods, or trusted devices.

## 18. Limiting blast radius and preventing lateral movement

After identifying an exposed credential, examine the permissions it can grant:

- Tenant/project scope.
- Roles and privilege escalation.
- Database read/write access.
- Cloud IAM and secret manager.
- CI/CD deployment permissions.
- Source repositories / package registries.
- Internal service-to-service access.
- Backups, exports, and data warehouses.

Containment measures may include disabling principals, revoking grants, narrowing scopes, isolating workloads/networks, rotating downstream credentials, and blocking access paths from compromised sources.

**Do not replace only the first credential** if it could read other secrets. Map the trust chain: account → token → service → secret store → database/production.

## 19. Forced password resets and user notifications

When mass resets are needed, prepare:

- A verified list of affected accounts, avoiding full-tenant resets unless necessary.
- Mechanisms to force a password change on next login or invalidate old credentials immediately.
- Verified recovery channels and step-up checks.
- Rate limits so the reset wave does not overload KDF, email, or support.
- Notification content clearly stating the event, required user actions, and official support channels.
- Support workflows for users who no longer control their old email or phone.
- Tracking for reset completion, failed recoveries, and account takeover attempts.

Do not send temporary passwords via email/chat. Do not ask users to reply with passwords or OTPs. Do not disclose account lists in group notifications.

### Avoiding phishing impersonating incident response

Notifications should instruct users to navigate to the official domain themselves or use the installed app. Avoid shortened links, unnecessary attachments, and asking users to enter secrets into unfamiliar forms.

## 20. Protecting systems during credential rotation

Rotation can create heavy load on KDF, KMS, database, notification, and session services.

Monitor accounts pending reset/rotation and completion rate, KDF hash/verify latency and concurrency, email/notification queues, KMS quota/latency, DB write load/lock contention, session revocation throughput/backlog, reset failures, and account support requests.

Batch by tenant or risk tier where appropriate. Implement rate limiting and backpressure. Do not let a reset wave overload the authentication service to the point where users cannot recover their accounts.

## 21. Revocation and rotation must be verified

Do not treat an HTTP 200 API response as proof that all consumers have stopped using the old secret.

Verify that old credentials are rejected at resource servers; refresh token families cannot mint new access tokens; session stores contain no valid sessions; consumers/workloads have switched to the new key; secret manager versions and IAM policies are correct; caches, replicas, queues, and job runners do not retain old credentials; old access JWTs have expired or are blocked per the revocation design; and alerts monitor for post-revocation usage of old credentials.

Record the revocation request timestamp, confirmation timestamp, scope, and any unverified portions. If a component is offline, explicitly document the remaining risk window and the responsible owner.

## 22. Eradication: removing the leak source and persistence

After containment, eliminate the root cause:

- Fix logger/APM middleware capturing request bodies or authorization headers.
- Narrow DB grants, secret manager IAM, and CI permissions.
- Remove secrets from source/configs/artifacts and rotate if ever committed.
- Patch endpoints or dependencies that leaked data.
- Check for persistence: OAuth grants, API keys, SSH keys, new admins, recovery factors, scheduled jobs.
- Handle backups/replicas/exports per retention and evidence policies.
- Update secret scanning, redaction, and regression tests.

If a secret was exposed because an account had overly broad permissions, reduce privileges and separate credentials per workload. If due to a build pipeline, fix the source, artifacts, and deployment process alike.

## 23. Recovery: restoring services safely

Before re-enabling accounts or workloads:

1. Root cause is remediated or has an approved mitigation.
2. New credentials are generated via secure procedures, with least-privilege scope and clear owners.
3. Password verifiers use the current KDF writer policy, fresh salts, and reader-supported formats.
4. Old sessions/tokens are revoked or have a concrete expiry/revocation plan.
5. MFA/recovery factors are verified and validly enrolled.
6. Workload health checks and dependency tests pass.
7. Audits/alerts/telemetry contain no secrets.
8. Heightened monitoring is active post-recovery.

Do not re-enable an account simply because a user enters the right password if the account remains suspended for investigation or legal hold. Recovery requires proper approvers and an audit trail.

## 24. Post-containment monitoring

During the heightened monitoring period, watch for successful logins from new devices/locations/sources, password resets / MFA resets / recovery channel changes, refresh token reuse or post-revocation session activity, continued use of old credentials, anomalous API key/service identity activity, failed logins / password spraying following a reset wave, privilege changes / new OAuth grants / data exports, and KDF errors/latency spikes caused by the rotation wave.

Set monitoring duration based on credential type, TTL, log retention, and threat model. Do not terminate monitoring simply because no alerts appeared for a few minutes.

## 25. Timeline and incident record

The incident record should capture:

| Milestone | Details |
| --- | --- |
| `T_detected` | Time the alert was received |
| `T_confirmed` | Time secret type/scope was confirmed |
| `T_containment_started` | Containment actions initiated |
| `T_revoke_requested` | Revoke/rotate requested |
| `T_revoke_confirmed` | Evidence obtained that old credentials are no longer valid |
| `T_root_cause_fixed` | Leak source/persistence remediated |
| `T_recovery` | Account/service restored |
| `T_monitoring_end` | Heightened monitoring ended per approval |

For each action, record actor, approval, timestamp, system, scope, outcome, errors, and evidence references. Avoid recording secret values in the timeline.

## 26. Example playbook: verifier dump accessed without authorization

**Scenario:** A database export containing password verifiers was downloaded by a principal outside the authorized DBA group. There is no evidence yet that plaintext passwords or peppers were exposed.

### Triage

1. Verify audit logs, principal, timestamp, and downloaded object.
2. Determine how many accounts are in the export and whether any other verifiers, peppers, or tokens are present.
3. Determine whether the export was copied to another bucket, personal machine, vendor, or backup.
4. Check scheme/cost distribution and privileged accounts.
5. Check login anomalies, password spraying, and signs of cracking/reuse.

### Containment

1. Revoke the unauthorized principal's permissions and close the export path.
2. Preserve audit evidence and object references.
3. Restrict read access to identified copies; handle per evidence/retention policy.
4. Prioritize step-up/reset for privileged accounts and accounts with risk signals.
5. Evaluate broader reset scope based on KDF strength, password policy, and access evidence.
6. Revoke sessions/tokens for accounts showing signs of takeover.

### Recovery and prevention

1. Fix IAM/export policies and add approval gates.
2. Audit verifier formats, KDF parameters, and legacy inventory.
3. Upgrade verifiers on valid user login or reset.
4. Add alerts for bulk exports and off-hours/non-owner access.
5. Add regression tests for export permissions and secret scanning.

Do not claim attackers have cracked passwords simply because they downloaded verifiers; nor dismiss a verifier leak as harmless. Document evidence, assumptions, and reset decisions.

## 27. Example playbook: workload API key committed to repository

**Scenario:** A secret scanner detects an apparently real API key in a repository commit.

1. Identify key ID/owner via secret manager; do not paste the key value into tickets.
2. Check whether the key is still valid, its scope, environment, and usage history.
3. Identify commits, forks, mirrors, CI logs, packages/artifacts, and clones that may contain the key.
4. Create a new key with least-privilege scope; update workloads via rolling rotation.
5. Verify traffic has shifted to the new key.
6. Revoke the old key and verify requests are rejected.
7. Handle commit history/artifacts per policy; **do not treat force-push as rotation**.
8. Audit downstream resource access during the potential exposure window.
9. Add secret scanning gates and tests for CI output.

If the key has broad permissions, consider rotating other secrets that key could read, while checking for persistence or data exports.

## 28. Testing containment procedures

Run drills using synthetic credentials in a controlled test/staging environment. Never intentionally expose real passwords or keys.

| Scenario | Outcomes to verify |
| --- | --- |
| Plaintext password in test logs | Canary detects; log source blocked; reset flow works |
| Verifier dump accessed | Export alerts; aggregate record scope; decision/reset audited |
| Pepper key version exposed | Key owner identified; migration/forced reset plan clear |
| Reset token exposed | Token revoked; replay fails |
| Session cookie exposed | Session revocation confirmed |
| JWT access token exposed | Revocation/TTL behavior matches design |
| API key in repository | Rotation, consumer migration, and old-key rejection |
| Shared service credential | Dependency inventory and rolling rotation |
| MFA seed exposed | Factor revocation/re-enrollment |
| KMS outage during rotation | Fail closed, controlled retry, no secret fallback |
| Notification outage | Consistent credential state, outbox retry |
| Mass reset wave | KDF/DB/email capacity not overloaded |
| Attacker creates OAuth grant | Persistence detected and revoked |
| Account disabled while JWT valid | Resource server enforces auth version/TTL policy |

### Drill criteria

- Right people notified and proper approvers engaged.
- Time from detection to containment measured.
- Old credentials rejected with verified evidence.
- No secrets leaked in tickets, chat, logs, or reports.
- Dependent services restored as planned.
- Evidence intact with chain of custody.
- Runbooks have clear owners and actions, not dependent on a single individual.

## 29. Common mistakes

**"Changing the password resolves every credential leak."** False. Tokens, API keys, peppers, MFA seeds, and service credentials have independent lifecycles.

**"An exposed verifier means plaintext passwords were exposed."** No. However, verifiers can be guessed offline, especially with weak passwords or legacy KDFs/costs.

**"Salts must be rotated like secrets."** No. Salts are not secrets; new verifiers are generated with new random salts.

**"Old verifiers can be rehashed without the password."** No. A valid password or verified reset is required.

**"Deleting logs revokes the credential."** False. Passwords/tokens/keys may already have been copied; reset/revoke/rotate and handle copies.

**"Deleting refresh tokens immediately invalidates all JWTs."** False if resource servers do not check revocation and the JWT has not expired.

**"Rotating service keys immediately without consumer inventory."** Can break workloads and complicate rollbacks; an overlap plan with a deadline is needed unless risk forces emergency revocation.

**"Keeping the old key indefinitely to avoid outage."** False. Overlaps must have an owner, deadline, monitoring, and revocation criteria.

**"An exposed pepper only requires changing an environment variable."** False. Old verifiers may still depend on the old key version; migration or reset is required.

**"Force-pushing to remove a secret from Git is enough."** False. Clones, forks, CI logs, artifacts, and caches may still retain old copies; keys must be rotated.

**"Sending a revoke request means the credential is revoked."** Insufficient. You must verify resource servers/consumers reject the old credential.

**"Temporary passwords can be sent via email."** No. Use a reset flow with short-lived tokens and verification.

**"Resetting every account immediately is always safest."** Not necessarily. Scoping and risk-based decisions are needed to avoid outages, support overload, and reset abuse.

**"No alerts means the attacker has not used the credential."** No. Telemetry may be missing, deleted, or fail to cover all consumers.

## 30. Credential containment checklist

- [ ] Activate incident record, severity, incident commander, and owners.
- [ ] Identify secret type: plaintext, verifier, pepper/key, reset/session token, MFA, API/service credential.
- [ ] Explicitly record suspected exposure, confirmed exposure, or confirmed misuse.
- [ ] Determine affected accounts, tenants, workloads, environments, privileges, and time window.
- [ ] Preserve audit/evidence references without copying secrets into tickets/chat.
- [ ] Block the leak source and restrict read access to sinks/exports.
- [ ] For plaintext passwords: reset affected accounts and assess password reuse/sessions.
- [ ] For verifiers: evaluate KDF/cost, scope, offline guessing risk, and risk-based reset.
- [ ] For peppers: inventory key versions, reader/writer compatibility, migration, or forced resets.
- [ ] For reset/session tokens: revoke token families/sessions and verify old tokens are rejected.
- [ ] For JWTs: understand TTL, introspection, denylist, and auth-version enforcement.
- [ ] For API/service keys: inventory consumers, rotate, migrate, revoke old keys, and check scopes.
- [ ] For MFA seeds/recovery codes: revoke factors/codes and re-enroll securely.
- [ ] Inspect OAuth grants, trusted devices, SSH keys, PATs, and persistence.
- [ ] Verify revocation at resource servers/consumers; do not rely solely on API responses.
- [ ] Monitor capacity while reset/rotation waves occur.
- [ ] Recover with new credentials, current KDF policy, fresh salts, and clear owners.
- [ ] Send notifications via verified channels, phishing-resistant and free of secrets.
- [ ] Monitor logins, token reuse, recovery changes, old-key usage, and data access.
- [ ] Handle logs, backups, replicas, queues, artifacts, and vendor copies per evidence/retention policies.
- [ ] Remediate root cause, reduce privileges, add regression tests, and complete lessons learned.

## 31. Self-check questions

1. **What is the purpose of credential containment?** To prevent exposed credentials from continuing to be used and limit the blast radius.
2. **Is a verifier leak the same as a plaintext password leak?** No; verifiers allow offline guessing, whereas plaintext can be used directly.
3. **Why is simply deleting log lines containing passwords insufficient?** Secrets may already have been indexed, exported, replicated, or downloaded; reset/revoke and handle copies.
4. **Do salts need to be rotated like peppers?** Salts do not need to be kept secret; new verifiers use new random salts.
5. **Can exposed verifiers be batch-rehashed without the passwords?** No; upgrade upon valid verification or reset.
6. **What must be determined first when a pepper is exposed?** Key version, account scope, KDF integration method, and reader compatibility.
7. **Why shouldn't an old pepper be deleted immediately?** Existing verifiers may still depend on that key and users would fail verification.
8. **What should be done when reset tokens are exposed?** Revoke tokens/challenges, check whether they were used, and handle account takeover if any occurred.
9. **Does revoking refresh tokens always invalidate JWT access tokens?** No, it depends on TTL and revocation/introspection mechanisms.
10. **What inventory is needed for API key rotation?** Owner, scope, environment, consumers, and dependencies.
11. **Why must key overlap have a deadline?** To prevent old credentials from leaving an indefinite attack window open.
12. **How does an exposed MFA seed differ from an exposed OTP?** A seed can generate OTPs continuously; a single OTP has a short window and usage state.
13. **Where can account takeover leave persistence?** OAuth grants, API keys, recovery factors, trusted devices, or new permissions.
14. **How do you confirm revocation is truly complete?** Test and verify at resource servers/consumers that old credentials are rejected, supported by audits.
15. **Why preserve evidence before deleting logs?** For investigation, scoping, and compliance obligations, while restricting access.
16. **When is a forced password reset required?** When plaintext is exposed, there is evidence of compromise, or risk assessment/policy requires it.
17. **Why shouldn't every account be reset without analysis?** It can cause outages, support overload, and opportunities for reset abuse.
18. **What must be monitored after containment?** Old credential usage, anomalous logins, reset/MFA changes, token reuse, and data access.

**Key takeaway:** Credential containment begins by identifying **the type of secret, the permissions it grants, and the affected scope**. Plaintext passwords require resets; verifiers require assessing offline guessing risk; peppers require key-version migration or reset plans; tokens/API keys require revocation/rotation and verification at consumers. Preserve evidence, block persistence, handle copies, recover under control, and monitor post-incident. **Never treat log deletion, force-pushes, or issuing a revoke command as proof that a credential is no longer valid.**
