# Rotating related secrets

When a credential incident occurs, replacing a secret can stop an attacker from continuing to use stolen access. However, authentication systems often involve multiple types of secrets in a single flow: peppers used with password hashes, token signing keys, data encryption keys, service account passwords, API keys, and identity provider credentials. Each type has different replacement procedures and blast radii.

An effective rotation must identify which secret was exposed, which services use it, how to introduce the new value into the system, when to revoke the old value, and how to verify after the change. Creating a new secret without invalidating sessions, tokens, or old copies can allow attacker access to persist.

## Learning objectives

After this lesson, you will be able to:

- Distinguish password hashes, salts, peppers, encryption keys, signing keys, and service credentials.
- Identify which secrets need rotation during a credential incident and assess the impact of secret exposure.
- Plan versioned secret replacement, roll out new values, and revoke old values.
- Handle rotations separately for peppers, encryption keys, token signing keys, database credentials, and API keys.
- Invalidate sessions, refresh tokens, and reset tokens at risk of abuse.
- Verify that rotation is complete across all relevant consumers, environments, replicas, and backups.

## Distinguishing authentication data types

Before rotating, determine precisely what was exposed. The word "credential" is often used loosely for many data types, yet their handling differs significantly.

| Component | Role | What to do when exposed? |
|---|---|---|
| User password | Secret users provide to prove identity | Require password change or reset based on scope and impact severity |
| Password hash | One-way verification value stored in the database | Protect copies, assess offline guessing risk; upgrade hash when plaintext is available or when user resets |
| Salt | Unique random value per password hash | Does not need to be kept secret or rotated like a secret; generate a new salt when creating a new hash |
| Pepper | Additional secret used for password hashing | Rotate pepper key; evaluate password resets because old hashes cannot migrate to the new pepper without the original password |
| Session cookie or access token | Proof of an already-issued login session | Revoke sessions/tokens or rotate signing keys depending on token type |
| Refresh token | Secret used to mint new access tokens | Revoke token and related token family; require re-authentication when needed |
| Reset token, recovery code | Secret enabling credential recovery or change | Invalidate potentially exposed tokens/codes and reissue via verified channels |
| Signing key | Signs or verifies token, assertion, or message signatures | Replace key, update verifiers, and address signatures created with the old key |
| Encryption key | Protects decryptable data | Rotate key and re-encrypt data or rewrap data keys depending on architecture |
| Database/service credential | Allows an application to access another system | Provision new credential, migrate consumers, verify, then revoke old credential |
| API key / OAuth client secret | Allows an application to call APIs or obtain tokens | Generate new key/secret, update clients, check traffic, and revoke old value |
| Certificate private key | Authenticates a host or workload | Issue new certificate, deploy trust chain, and revoke old certificate per system capabilities |

A password hash is not a decryptable password. Possessing a hash does not mean the attacker knows the password, but stolen hashes can be used for offline guessing. If an attacker holds both the hash and the pepper, the extra protection of the pepper is lost for that copy of the data.

## Password hashes, salts, and peppers: what can be rotated?

### Password hashes cannot be rotated like a key

Password hashing is a one-way transformation. Given only an old hash, an application cannot compute a new hash by changing the salt, switching algorithms, or applying a new pepper. The application needs the original password to compute a new hash.

There are two legitimate moments to upgrade a password hash:

- When a user logs in successfully: the application verifies the password against the old hash, then computes a new hash under the current algorithm and profile with a fresh random salt.
- When a user resets their password: the application computes a new hash from the new password and a new salt.

Without the original password, an old hash cannot be safely converted into a new hash from stored data alone.

### Salts are not secrets

A salt is a random value unique to each password hash record. Salts are stored alongside hashes to prevent accounts with identical passwords from producing identical outputs and to reduce the effectiveness of precomputed lookup tables.

Salts do not need to be rotated because of exposure. When creating a new password hash, the KDF library generates a new salt or accepts a random salt supplied by the application per the library API. Do not share one salt system-wide and do not use a salt as a substitute for a pepper.

### Peppers are secrets and may require rotation

A pepper is a secret combined with the KDF. Unlike a salt, a pepper must be stored separately from the password hash database, such as in a secret manager, KMS, or HSM. An implementation may apply the pepper prior to the KDF or apply an HMAC after the KDF; the implementation must be consistently designed and tested.

When a pepper is exposed, assess whether the attacker can combine the pepper with a stolen copy of the hashes. With both, they can test offline guesses following the exact verification flow. Rotating the pepper stops the system from continuing to use the old secret, but cannot erase copies of the hashes and pepper the attacker already obtained.

Therefore, pepper rotation usually accompanies scoping password resets. For accounts whose hashes were exposed alongside the pepper, requiring password resets creates a new verifier the attacker does not have. If only the pepper was exposed with no evidence the hash database was accessed, the response team must still audit access permissions and logs to decide the reset scope.

### Designing versioned peppers

To support controlled transitions, hash records can store a pepper version identifier, such as **pepper_v3**. This identifier is merely a label, containing no secret value.

Illustrative metadata example:

~~~json
{
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=1$...",
  "pepper_id": "pepper_v3"
}
~~~

The application reads **pepper_id** to fetch the right secret version from the key store. Never write pepper values to the database, logs, metrics, source code, or committed configuration files.

When a user logs in successfully using an old pepper, the application can rehash with the current pepper and a fresh salt, then update the record. Use conditional updates or record version checks so concurrent logins cannot overwrite a newer result.

Illustrative pseudocode:

~~~text
login(account, password):
    record = load_password_record(account)
    old_pepper = secret_manager.get(record.pepper_id)

    if not verify(password, record.password_hash, old_pepper):
        return generic_authentication_failure

    if record.pepper_id != current_pepper_id
       or needs_rehash(record.password_hash):
        new_hash = hash_password(
            password,
            current_kdf_profile,
            secret_manager.get(current_pepper_id),
            fresh_random_salt
        )
        compare_and_swap_password_record(
            account,
            expected_version = record.version,
            new_hash,
            current_pepper_id
        )

    return continue_authentication
~~~

This is a logical model; how the pepper is passed to the KDF depends on the actual design and library. Never concatenate password, salt, and pepper strings in an ad-hoc format. Use a well-designed construction, a maintained library, and cross-version compatibility tests.

Retain old peppers in the secret manager only during the necessary transition window. If a pepper was compromised, retaining verification capability with the old key must be weighed against the risk of continuing to accept guessable verifiers. For severe incidents, it may be necessary to immediately disable the old profile and force password resets for the affected cohort rather than waiting for gradual migration across logins.

## Scoping rotation during an incident

Do not begin by changing every secret at once before understanding dependency flows. First map the secrets, consumers, and permissions those secrets grant.

An inventory should include these fields:

| Field | Details to record |
|---|---|
| Secret ID | Identifier containing no secret value |
| Type | Pepper, signing key, DB password, API key, encryption key... |
| Owner | Team responsible for approval and operations |
| Consumers | Services, jobs, workers, applications, or environments using it |
| Management location | Secret manager, KMS, HSM, or credential issuer |
| Current version | Key ID or version ID |
| Detection time | Suspected or confirmed exposure timestamp |
| Granted permissions | Database role, API scope, token signing or decryption capability |
| Revocation method | Revoke, disable, delete, denylist, or trust policy change |
| Verification evidence | Logs, metrics, consumer validation tests, and revocation outcomes |

Look for overlooked consumers: scheduled jobs, background workers, mobile apps, staging environments, disaster recovery, CI/CD pipelines, admin tools, legacy deployments, and partner integrations. A secret may have been copied into many places outside the primary service.

### Prioritizing actions

Prioritize based on the attacker's ability to use the secret to maintain or expand access.

| Priority | Scenario | Handling approach |
|---|---|---|
| Urgent | Private signing key, session signing key, or admin credential actively abused | Contain, replace key/credential, and invalidate potentially forged tokens or sessions |
| High | Pepper alongside database hashes, database credentials, or broad-scope API keys exposed | Restrict access, rotate, assess password resets and data access |
| High | Refresh tokens, reset tokens, or recovery codes exposed | Revoke token family or all scoped tokens; re-verify identity |
| By data scope | Encryption keys or backup keys exposed | Assess accessed data, rotate, and re-encrypt/rewrap per design |
| Controlled | Test-environment secret exposed with no path to production | Rotate in the affected environment; verify no bridge to production |

This table helps sequence work; final decisions must rely on evidence, actual permissions, and exploitability. If active unauthorized access is underway, containment may need to happen immediately while the inventory is still being completed.

## Controlled rotation procedure

### 1. Preserve evidence and contain

Record detection time, detection source, affected secret ID or version ID, impacted systems, and actions taken. Preserve audit logs, secret manager access events, authentication logs, and required evidence per incident response procedures.

Never copy suspected exposed secret values into tickets, emails, chat, reports, or terminal history. When referencing them, use the secret ID, key version, an approved fingerprint, or an incident identifier.

If the attacker is still using the credential, containment may include blocking the principal, narrowing permissions, pausing consumers, or invalidating tokens. Weigh operational impact and evidence preservation before deleting or overwriting forensic data.

### 2. Identify owners and all consumers

Find where the secret is provisioned, read, cached, and used. Inspect deployment configs, secret manager audit logs, workload identities, pipelines, and access permissions. Cross-reference the inventory with access logs to uncover undocumented consumers.

If you do not yet know everywhere a secret is used, you cannot confirm rotation is complete. Locate hidden consumers and check standby environments before revoking the old version, unless active risk forces immediate revocation.

### 3. Generate a new secret in the proper management system

Generate the new value via KMS, HSM, secret manager, or credential provider. Use appropriate randomness and length for the secret type. Never pick predictable values or reuse one secret across multiple purposes.

Attach necessary metadata such as owner, purpose, version, creation time, and expiration policy. Restrict read permissions on the new secret under least privilege. Record the version ID so consumers can transition in a controlled manner.

### 4. Deploy the new value to consumers

Update each consumer according to a rollout plan. For multi-instance systems, ensure every instance receives the new version. For applications using connection pools or secret caches, determine how refreshes work and the maximum time for the new value to take effect.

Some secret types support a transition window where both old and new values are accepted. Use this mechanism only with clear compatibility reasons, a time limit, and telemetry identifying which consumers still use the old value. If the old secret is severely compromised, do not prolong overlap merely for deployment convenience.

### 5. Verify flows using the new secret

Confirm consumers read the right version, connect successfully, and execute required operations. Check primary paths as well as background jobs, replicas, failovers, and administrative tasks. Monitor authentication errors, decryption errors, signing/verification errors, database connections, and retry rates.

One successful test from one instance does not prove the entire fleet has transitioned. Maintain reporting by consumer or deployment version to track completion scope.

### 6. Revoke the old secret

Once consumers are confirmed migrated, revoke or disable the old secret at the authoritative source: secret manager, KMS, database, API provider, identity provider, or certificate authority.

If a secret is exposed and at risk of abuse, revocation may need to happen immediately before rollout completes. Accept or manage a brief disruption, deploy the new credential urgently, and verify consumer by consumer. Never leave an old secret active indefinitely simply because one remaining consumer has not been found.

### 7. Invalidate access derived from the old secret

Rotating a secret does not automatically revoke everything created with that secret. Address associated sessions, access tokens, refresh tokens, API tokens, signed URLs, reset links, recovery codes, and temporary credentials.

For example, changing a database password does not erase a copy of data accessed earlier. Changing a JWT signing key does not automatically invalidate all old JWTs if verifiers still accept the old key. Verify actual enforcement mechanisms and revocation policies.

### 8. Monitor post-rotation and close the incident

Watch for attempts to use the old secret, consumer errors, rejected requests, old tokens still being accepted, login errors, and anomalous access signs. Maintain alerts over a period suited to the system's operational cycle.

Only close the rotation workstream once there is evidence the new secret works, the old secret is disabled, and all derived access within incident scope has been addressed.

## How to rotate by secret type

### Peppers used for password hashing

A typical procedure includes:

1. Identify the KDF algorithm, pepper integration method, and hash format in use.
2. Check whether a pepper version ID or equivalent version metadata is stored in records.
3. Create a new pepper in the secret manager or HSM, restricting read access to the authentication service.
4. Update the application to use the new pepper for new hashes while supporting verification of old records during an approved transition window.
5. When users verify successfully with the old pepper, rehash with the current profile, a fresh salt, and the new pepper.
6. Monitor the count of records still using the old pepper, migration pace, and verification errors.
7. When the transition window ends, handle accounts that have not logged in via a reset policy or disabling the old profile.
8. Revoke the old pepper once no valid records require it and response decisions allow.

If the pepper was exposed alongside database hashes, gradual migration on login may be insufficient. Attackers may have copied verifiers and begun offline guessing while the system waits for users to return. Evaluate forcing password resets for affected accounts, notifying via verified channels, and revoking sessions if account takeover risk exists.

Do not change salts on all records and call that pepper rotation. Salts are not secrets, and changing salts without original passwords does not produce an equivalently secure hash.

### Database credentials and service accounts

If an application uses a username/password to access a database, the safest transition usually creates a new principal or credential first:

1. Create a new principal with least-privilege permissions matching actual needs.
2. Store the new password in the secret manager.
3. Deploy the new configuration to each consumer.
4. Refresh connection pools or restart workloads as planned.
5. Verify required queries, access permissions, and authentication logs.
6. Confirm no connections still use the old principal.
7. Disable or revoke the old principal.
8. Check background jobs, migration tools, backup agents, and operational tasks.

If the database supports multiple principals, using a new principal makes transitions cleaner than rotating a password in place while old connections exist. For systems that only support password changes on the same account, know the effective time and how to drain/refresh all connection pools so part of the fleet does not start failing.

### API keys and OAuth client secrets

Create a new key or client secret at the provider, update consumers, and audit scopes. If the provider allows two keys to remain active briefly, use that window for staged rollout and then revoke the old key on schedule.

Check mobile apps, partner integrations, webhooks, scheduled jobs, and staging environments. If an API key had broad permissions, inspect usage logs by key ID for unauthorized access and reduce the new key's scope under least privilege.

For OAuth, distinguish the client secret from access tokens and refresh tokens. Changing a client secret does not necessarily revoke already-issued tokens. If tokens may be exposed, revoke tokens or token families as supported by the identity provider, and address active sessions.

### Token and session signing keys

For JWTs or signed tokens, issuers and verifiers must coordinate key rollover. Use `kid` in the header to select the verification key. Once the new signing key is active, verifiers should accept old keys only for an approved compatibility window.

If a private signing key is compromised, attackers can forge tokens. Assess which tokens are signed by that key, which verifiers trust the corresponding public key, and what permissions those tokens carry. For severe incidents, remove the corresponding public key from trust sets and reject old tokens as soon as possible.

For server-side sessions, revoke sessions per user or system-wide depending on scope. For opaque tokens, use the session/token store or denylist. For rotating refresh tokens, revoke token families to stop an old token from minting new access tokens.

Changing signing keys does not automatically sign everyone out if applications still accept the old key or sessions were converted into independent state. Verify the actual enforcement policy.

### Encryption keys and backup keys

Before rotating, determine whether the key directly encrypts data or only wraps data keys.

- If rotating a **key-encryption key (KEK)** wrapping data-encryption keys (DEKs), DEKs can be rewrapped with the new KEK without decrypting and re-encrypting large data volumes.
- If rotating a **DEK** encrypting data, decrypt with the old key and re-encrypt with the new key via a resumable process.
- If a backup key was exposed, evaluate existing backups, offsite copies, and restore permissions. Rotating the current key does not change old backups if they remain encrypted under the old key.

Retain key IDs or metadata sufficient to identify which key applies to each data record. Test restoring from backups after key changes to confirm recovery remains intact. Do not delete an old key while valid data or backups still require it, unless risk forces accepting decryption loss under an approved decision.

### Reset tokens, recovery codes, and MFA secrets

If reset tokens or recovery links may be exposed, invalidate pending tokens and reissue via verified channels. Tokens should have short lifetimes, single use, and binding to the exact account, purpose, and request state.

If recovery codes or MFA seeds are exposed, revoke affected credentials and require MFA re-enrollment through an identity verification workflow. Never send new secrets over the same suspected compromised channel. Check trusted devices, recovery contacts, and active sessions before considering the reset complete.

## Example: pepper and database hashes exposed together

An operations team discovers a database snapshot containing password hashes was downloaded without authorization. Audit logs show the pepper was read from the secret manager by a workload outside the authentication service. Investigation confirms that within the same window, the attacker likely obtained both hashes and pepper.

The response team identifies involved components:

- Account database storing hashes and pepper versions.
- Authentication service reading peppers from the secret manager.
- Session store holding active login sessions.
- Password reset service issuing reset tokens.
- Applications and workers potentially holding sessions or token caches.

Response decisions are divided into steps:

**Containment:** lock down the workload reading secrets without authorization, preserve audit logs, restrict access to the database and secret manager. Assess whether the attacker can still access systems.

**Pepper rotation:** generate a new pepper version and update the authentication service to use the new version for all new hashes. Do not treat old hashes as re-protected merely because the secret manager now returns the new pepper.

**Password reset:** identify the cohort of accounts whose hashes were in the exposed snapshot. Based on risk severity, require password resets for this cohort through an approved identity verification flow. Upon reset, generate new hashes with fresh salts and the current pepper.

**Session invalidation:** revoke sessions and refresh tokens for affected accounts; consider broader revocation if compromise scope cannot be determined. Invalidate old reset tokens that may have been read.

**Verification:** track reset completion counts, remaining hashes on the old pepper, login errors, anomalous reset activity, and any reads of the old secret. Revoke the old pepper when migration policy and response decisions permit.

In this example, rotating the pepper alone is insufficient: the stolen copy of hashes plus pepper can still be used for offline guessing. Password resets create new verifiers, and session invalidation addresses the risk of hijacked sessions.

## Verifying rotation is complete

A rotation is only complete when both the new secret and the old secret have been verified.

### Checking the new value

- Consumers read the correct new version from the secret manager or KMS.
- Applications start up and execute required authentication, signing, decryption, or connection operations.
- Every instance, worker, cron job, replica, and deployment region is updated.
- Connection pools, caches, and runtimes have refreshed the secret per the designed mechanism.
- Standby and disaster recovery systems have procedures to fetch the correct version.

### Checking the old value

- The old secret is revoked or disabled at the authoritative source.
- Requests using old credentials are rejected.
- No legitimate consumers still depend on the old secret.
- Related tokens, sessions, refresh tokens, or reset tokens are revoked within scope.
- Old keys are no longer accepted for signing or verification outside approved transition windows.
- No copies of the secret remain in pipelines, configuration files, logs, or stores accessible to unauthorized personnel.

### Post-change monitoring

Monitor indicators such as:

- Count of consumers switched to the new version vs. remaining on the old version.
- Authentication success/failure rates by application version.
- Reads of the old secret after rollout time.
- Rejected vs. still-accepted old token attempts.
- Database connection errors, signing/verification errors, decryption errors, and retries.
- Count of accounts completing resets vs. remaining in the pending cohort.

If requests still use the old secret, identify the consumer and origin before closing the incident. Never delete telemetry or audit logs just to make dashboards look clean.

## Common mistakes when rotating secrets

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking changing the pepper changes all old password hashes | Old hashes still depend on the old pepper and cannot convert without the password | Use rehash after valid verification or scoped password resets |
| Rotating salts as though salts were secrets | Creates changes with no matching security benefit and can break verification | Only generate a new salt when creating a new hash |
| Creating a new key without revoking the old key | Attacker continues using the exposed key | Enforce clear overlap deadlines and verify revocation |
| Updating only the primary service | Workers, crons, replicas, or standby environments keep using the old secret | Build an inventory and verify per consumer |
| Changing client secret while keeping exposed refresh tokens | Attackers can continue minting access tokens | Revoke refresh token families and related sessions |
| Changing JWT signing key while accepting old public keys indefinitely | Forged tokens signed with the old private key still verify | Remove trust for old keys and address issued tokens |
| Deleting old encryption keys too early | Old data or backups cannot be decrypted | Re-encrypt/rewrap, test restore, then retire the key |
| Logging secrets for debugging | Creates more secret copies and expands incident scope | Log secret ID, version, and outcome—never values |
| Failing to check caches or connection pools | Some consumers keep using old values or fail auth | Verify TTLs, refreshes, and connection state post-rollout |
| Failing to prepare a rollback | Rotation errors cause prolonged outages | Have a safe rollback plan; if the old secret was compromised, rollback must not re-enable it |

## Rotation plan template

Use the following template to track each secret in an incident ticket. Fields contain only metadata and status, never secret values.

~~~yaml
rotation:
  incident_id: INC-2026-0001
  secret_id: auth/password-pepper
  secret_type: password_pepper
  owner: identity-platform
  old_version: pepper_v3
  new_version: pepper_v4
  consumers:
    - authentication-api
    - background-auth-worker
  reason: confirmed_exposure
  created_at: "2026-11-29T10:00:00Z"
  rollout:
    status: in_progress
    consumers_updated: 1
    consumers_total: 2
  revocation:
    old_version_disabled: false
    revoked_at: null
  verification:
    new_version_readable: true
    old_version_rejected: false
    outstanding_accounts: 0
~~~

This is an illustrative tracking structure. `old_version` and `new_version` are identifiers, not secrets. In practice, add overlap deadlines, test results, approvers, and session/token status depending on credential type.

A strong rotation plan specifies:

- Which incident triggered the rotation and evidence of impact scope.
- Secret ID, owner, consumers, and granted permissions.
- New version, deployment timing, and update order.
- How to handle consumers that cannot update simultaneously.
- Maximum duration the old secret may remain active.
- Revocation conditions and how rejection of the old secret is verified.
- Handling of related sessions, tokens, encrypted data, and password hashes.
- Monitoring owner and completion criteria.

## Response checklist

- [ ] Identify exposed secret type and evidence confidence level.
- [ ] Preserve audit logs and record secret ID/version; never copy secret values.
- [ ] Inventory owners, consumers, environments, and granted permissions.
- [ ] Identify related sessions, access tokens, refresh tokens, reset tokens, or recovery codes.
- [ ] Create new version in secret manager, KMS, or credential issuer.
- [ ] Update consumers and verify every instance, worker, job, and deployment region.
- [ ] Rehash/reset passwords within scope if peppers or password verifiers were affected.
- [ ] Revoke sessions/tokens and derived access from the old secret.
- [ ] Disable/revoke the old secret per deadline and urgency.
- [ ] Verify old secret is rejected and new secret works.
- [ ] Check backups, caches, pipelines, standby environments, and external integrations.
- [ ] Monitor errors, old secret usage, and affected cohort remediation progress.
- [ ] Document approvers, completion evidence, and post-incident lessons learned.

## Self-check

**1. Why can't old password hashes be rotated simply by changing the pepper?**

Because a password hash is the output of a one-way transformation. Computing a new hash with a new pepper requires the original password, typically obtained when the user logs in successfully or resets their password.

**2. How do salts and peppers differ?**

A salt is a random value unique to each hash, stored with the record, and does not need to be secret. A pepper is an additional secret used in hashing and must be stored separately from the database.

**3. When a pepper and database hashes are exposed together, is rotating the pepper enough?**

No. The attacker may already hold copies of the hashes and old pepper for offline guessing. You must scope affected accounts, require password resets where appropriate, and address potentially compromised sessions/tokens.

**4. Why doesn't changing an OAuth client secret automatically revoke refresh tokens?**

A client secret authenticates the client to the identity provider. Refresh tokens are already-issued credentials that can persist under token policies. Tokens or token families must be revoked separately.

**5. When can an old encryption key be revoked?**

After all retained data and related backups have been re-encrypted or rewrapped, decryption/restore tests succeed, and no legitimate consumers still depend on the old key. If the key is severely compromised, revocation decisions must balance risk against potential data loss and be documented.

**6. What evidence proves rotation is complete?**

Consumers use the new version, business operations succeed, the old secret is rejected, related sessions/tokens are handled, and telemetry shows no legitimate consumers still using the old version. Evidence is required per consumer rather than testing only one instance.
