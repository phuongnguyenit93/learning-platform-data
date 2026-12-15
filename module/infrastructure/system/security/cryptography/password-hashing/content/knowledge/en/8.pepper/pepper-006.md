# Handling Pepper Compromise

A **pepper** is a server-side secret that can be incorporated into password hashing to improve protection when **only password data in the database** is stolen. Unlike a salt, a pepper must be managed as a **secret key**, separated from the hash table, with appropriate access controls and monitoring. When a pepper is exposed or an attacker can **use** the pepper without authorization, one of the system's defense layers is weakened and an incident response procedure is required.

Within the **Pepper** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, this lesson focuses on the question: **what should be done when a pepper is compromised?** Learners will classify the blast radius, isolate secret access paths, evaluate replacing the pepper, migrate hash records to a new key, determine when passwords must be reset, and protect the login flow during recovery. These steps complement storing and verifying passwords with salts and a password KDF such as **Argon2id, scrypt, bcrypt, or PBKDF2**.

> **Core principle:** a compromised pepper **does not automatically mean all plaintext passwords are exposed**. Severity depends on whether the attacker also holds the **hashes/salts, key-service invocation permissions, application code, or ability to observe passwords at login**. However, **changing the pepper value in configuration does not automatically upgrade old hash records**; recovery must address both the key and the credentials dependent on that key.

## 1. Recap of the Pepper's Role and Protection Boundary

A properly built password storage system never writes plaintext, instead using a **dedicated password KDF**, a randomly generated salt unique to each record, and cost parameters upgradable over time.

| Component | Secret or Public? | Primary Role |
| --- | --- | --- |
| **Original password** | User secret | Value to be verified; never stored in plaintext after hashing |
| **Salt** | Public, unique per record | Makes record hashes independent, reducing the value of precomputed tables |
| **Argon2id, scrypt, bcrypt, PBKDF2** | Public algorithms | Increases CPU and/or RAM cost for every password guess |
| **KDF parameters** | Public, typically stored with hash | Defines cost and enables verifying/upgrading the record accurately |
| **Pepper** | **Server-side secret** | Blocks candidate password checking when an attacker only has a hash dump without **permission to use the pepper** |

Two pepper integration models are commonly discussed:

1. **Pepper before KDF (pre-hashing):** use a designed and verified keyed operation, such as HMAC, to derive an input from the password and pepper; then pass the result into the password KDF with a unique salt. Never arbitrarily concatenate `password + pepper` or use ad-hoc fast hashes.
2. **Pepper after KDF (post-hashing):** compute the KDF with the password and unique salt, then apply an appropriate keyed protection step to the result before storing/verifying. Metadata storage, MAC computation, and protecting the unpeppered KDF result must be explicitly designed.

No single formula is universally safe for every library. The exact scheme must follow security design and library API support; **these differences govern how a pepper can be rotated**. In particular, never store a raw **unpeppered** KDF hash alongside its MAC layer and assume a database dump still resists offline password guessing.

A pepper **does not replace a unique salt** and does not add inherent entropy to a weak password. A strong pepper isolates risk under a **database-only exposure model**; once the pepper itself or permission to use it is compromised, that assumption no longer holds in full.

## 2. "Pepper Compromise" Can Refer to Different Incidents

Before rotating keys, determine **what was exposed and what the attacker could do**. The following cases carry different levels of risk.

| Scenario | Immediate Risk | Primary Response Direction |
| --- | --- | --- |
| **Only the pepper value leaked**, no signs of database/hash access | One secret layer loses effectiveness; hashes could be tested offline if leaked later | Isolate leak source, replace pepper, and migrate records relying on the old pepper; verify scope |
| **Both pepper and database hashes/salts leaked** | Adversary has all material needed to test candidates offline under stored algorithms and parameters | Treat as a severe credential incident; evaluate password resets, session revocation, notifications, and investigation |
| **KMS/HSM access credentials stolen**, though key is non-exportable | Unauthorized HMAC/MAC requests can be made, or the key service abused as an "oracle" if permissions allow | Revoke compromised identity/credentials, restrict API, inspect audit logs, and check for abuse |
| **Application host compromised** | Adversary can see user passwords at login, call KDF/key services, or alter authentication flows | Isolate host and service accounts; investigate potential exposure of plaintext, sessions, tokens, and keys |
| **Exposure scope unclear** | Risk of underestimating scope and continuing to use a controlled secret | Preserve evidence, classify conservatively, isolate, and narrow uncertainty via logs/forensics |

A key inside an HSM may be **non-exportable**, yet if an adversary controls an application authorized to call the HSM, they can still **request cryptographic operations**. Thus, "unable to read the key" and "unable to misuse the key" are two distinct properties.

Conversely, if an environment variable containing a pepper leaked without **evidence of hash or application access exposure**, you cannot immediately conclude all users' passwords are lost. Still inspect logs, everywhere the secret appeared, and whether accompanying data was accessed.

## 3. First Step: Contain the Incident and Preserve Evidence

Order of operations depends on urgency, while protecting both **service continuity** and **accurate forensic investigation**.

### 3.1. Activate Incident Response

Record discovery time, affected systems, pepper type, key version, where the pepper is used, affected account groups, and the incident coordinator. Assign responsibilities across secrets, database, authentication, infrastructure, and communications per organizational procedure.

**Never put actual pepper values** into incident tickets, screenshots, emails, chat, or logs. Reports should reference **key ID/version, service scope, and access traces**; actual key material must only be handled inside authorized secret management channels.

### 3.2. Block Compromised Access Paths

Actions that may be necessary:

- Revoke or disable compromised **credentials/IAM tokens** for workloads, CI/CD, admin accounts, or personnel; restrict KMS/HSM call permissions by service, operation, and environment.
- Remove the pepper from exposed locations such as logs, public configs, build artifacts, and untrusted copies. **Removing a public copy alone is insufficient** because an adversary may already have copied the key.
- Isolate compromised hosts/instances, lock admin sessions, audit deployment pipelines and secret retrieval channels; preserve system snapshots and logs required for investigation per policy.
- Enforce rate limits and anomaly monitoring on login endpoints, password recovery, and any service performing MAC/HMAC operations.

**Do not immediately delete all old pepper versions** before knowing which records verify against which keys: in many schemes, deleting an old key makes unmigrated users' passwords unverifiable. However, if a key is under severe abuse, protecting accounts may require **halting verification with the old key and forcing password resets**. Decide based on risk assessment; uninterrupted access is not a reason to keep a compromised secret active indefinitely.

### 3.3. Collect Targeted Evidence

Inspect secret manager/KMS/HSM access history, database dump/download activity, admin commands, deployment sessions, anomalous login logs, leak sources, and the window during which the pepper may have been exploited. For key services, distinguish **key read/export** calls from **key usage for MAC/HMAC**.

Preserve investigative logs per organizational policy, restrict access, and check log completeness. Absence of logs does not prove absence of exploitation; evaluate monitoring design and data gaps before downgrading risk.

## 4. Scope Accounts, Key Versions, and Accompanying Data

To respond accurately, first build a **dependency map**:

```text
Pepper/key version P-01
   ├── Account registration service
   ├── Login verification service
   ├── Password change/reset service
   └── Password records still referencing P-01

Pepper/key version P-02 (new)
   └── For new records or legitimately re-created records
```

Check these questions:

1. Is there a **single shared pepper**, per-service/tenant peppers, or multiple time-based versions? Do copies share secrets across test, staging, and production?
2. Is the pepper applied **before or after the KDF**, and in what format? Where is the key ID stored? During verification, how does code resolve the key version?
3. Which accounts still use the affected version? Are hash copies present in backups, analytics warehouses, logs, or synced systems?
4. Is there evidence of leaked **salts, hashes, emails/usernames**? Does the database also hold recovery data or session tokens needing remediation?
5. Can KMS/HSM be abused via API call permissions without exporting the key? Were any permissions over-provisioned beyond least privilege?
6. Is there any possibility the adversary captured plaintext passwords during user registration or login?

**Salts, algorithms, and KDF parameters are normally stored alongside hashes** and must not be treated as secrets replacing the pepper. When assessing offline attacks, if an attacker holds both the valid pepper for a record and the corresponding hash record, they can test candidate passwords under the scheme used. Testing cost still depends on the KDF and password unpredictability.

Do not lump all accounts into the same risk bucket if key versions, database scopes, and infrastructure exposure differ. Still, when scope limits cannot be proven, apply conservative mitigations and document assumptions explicitly.

## 5. Why Changing the Pepper Does Not Automatically Fix Old Hashes

The technical reason is that verification relies on the **original password entered by the user**, whereas the database only stores the derived record.

In a pre-KDF pepper model, the conceptual computation can be expressed as:

\[
X_{\mathrm{old}}=\mathrm{HMAC}_{K_{\mathrm{old}}}(P)
\]

\[
H_{\mathrm{old}}=\mathrm{PasswordKDF}(X_{\mathrm{old}},S_{\mathrm{old}},C_{\mathrm{old}})
\]

Where \(P\) is the original password, \(K_{\mathrm{old}}\) is the old pepper, \(S_{\mathrm{old}}\) is the unique salt, and \(C_{\mathrm{old}}\) represents the KDF parameters. To migrate to a new pepper \(K_{\mathrm{new}}\) under a similar design, the system must re-derive from \(P\):

\[
H_{\mathrm{new}}=\mathrm{PasswordKDF}
(\mathrm{HMAC}_{K_{\mathrm{new}}}(P),S_{\mathrm{new}},C_{\mathrm{new}})
\]

Because the system **does not know \(P\)** unless the user logs in or changes their password, it generally **cannot** compute \(H_{\mathrm{new}}\) from \(H_{\mathrm{old}}\) alone. This is an intentional property of password hashing: there is no "hash decryption to recover the original password."

In a post-KDF pepper model, migration feasibility depends on stored data and the validated scheme. Do not assume you can always swap the pepper by recomputing the MAC when only the final protected value exists; storing an unprotected KDF output alongside it to ease key rotation can **defeat the pepper's benefit if the database leaks**. Other architectures like cryptographic key wrapping may have separate procedures, but must be evaluated strictly per design rather than generalized to all password hashes.

Consequently, **a pepper rotation plan must be paired with a plan for existing password records**. Merely updating a config variable and restarting the service can break all verifications or leave millions of records dependent on the compromised pepper.

## 6. Choosing a Recovery Strategy: Gradual Migration or Mandatory Reset?

The choice depends on incident evidence, the KDF/pepper model, old key availability, and security requirements. No single approach fits every incident.

| Strategy | When to Consider | Trade-offs and Conditions |
| --- | --- | --- |
| **Rotate pepper and rehash on valid login** | Risk is contained; limited verification with the old key is permissible | Requires retaining old-key verification during transition, so legacy risk persists until migration completes |
| **Mandatory password reset** | Evidence or reasonable suspicion that both pepper and hashes leaked, plaintext was stolen, or the old key can no longer be trusted | Impacts users and operations; requires secure recovery channels protected against reset hijacking |
| **Temporary suspension of high-risk accounts/flows** | Signs of active exploitation or inability to secure verification during investigation | Disrupts legitimate logins; requires clear messaging and controlled restoration |
| **Segmented hybrid approach** | Key versions, records, or exposure levels differ | Requires tracking exactly which records migrated without overlooking inactive accounts |

### 6.1. Rehashing on Valid Login

If incident policy permits **temporarily retaining** verification with the old pepper, the flow can be designed as:

```text
User submits password over a secure login channel
       |
       v
Fetch account's password record and key_version
       |
       v
Verify using exact stored KDF, salt, parameters, and pepper_version
       |
       +--> Invalid: generic login failure response, apply anti-abuse controls
       |
       +--> Valid:
               check incident status and require MFA if applicable
               generate new hash with active pepper + fresh salt
               write new record conditionally/atomically
               continue session issuance per policy
```

A key point is **recording the pepper version** (or key ID) in metadata so the system knows which key to use per record. The ID does not need to be secret, but clients must never control which key version is chosen to bypass policy checks. KDF parameters and salts must come from validated records.

The pseudocode below illustrates **orchestration**, intentionally omitting HMAC/KDF mechanics because algorithms and key stores depend on architecture:

```python
def verify_and_migrate(user_id, candidate_password):
    record = password_records.load_for_auth(user_id)

    # An incident may require blocking the old key completely.
    if not incident_policy.allows_verification(record.pepper_version):
        return require_secure_password_reset(user_id)

    valid = password_verifier.verify(
        record=record,
        password=candidate_password,
        key_version=record.pepper_version,
    )
    if not valid:
        return generic_login_failure()

    # MFA and anti-abuse steps follow application policy.
    if (record.pepper_version != key_registry.active_version
            or password_verifier.needs_rehash(record)):
        new_record = password_hasher.create(
            password=candidate_password,
            pepper_version=key_registry.active_version,
            fresh_salt=True,
            current_cost_policy=True,
        )
        password_records.replace_if_unchanged(record, new_record)

    return continue_authentication(user_id)
```

Names like `password_verifier`, `password_hasher`, `key_registry`, and `incident_policy` are **abstract interfaces**, not built-in Python libraries. Real systems must handle update race conditions, key store errors, response timing, account enumeration resistance, session lifecycles, and migration rate monitoring. Never log `candidate_password` or sensitive HMAC outputs.

If the old key is confirmed compromised alongside the database, keeping verification open with the old key may sustain an attack path. Do not allow gradual migration by default in that case; evaluate **mandatory resets and blocking legacy verification**.

### 6.2. Mandatory Password Reset

For accounts requiring a reset, the system **must not ask users for their old password over untrusted channels**. The workflow must verify identity per policy and issue single-use, short-lived tokens with attempt limits and abuse controls; prioritize registered strong multi-factor methods for high-risk accounts.

When the user sets a new password:

1. Check password policy, rejecting common or breached strings; support password managers generating long, **unique** passwords.
2. Create a **new** password hash record with the active pepper, a fresh random salt, and tuned KDF parameters.
3. Record the new pepper version, update safely, and avoid logging plaintext in logs or telemetry.
4. Revoke or re-evaluate active sessions, recovery tokens, trusted devices, and refresh sessions per incident policy.
5. Notify via an independent verified channel, and monitor for mass reset spikes or attacks targeting user support.

If a user **reuses the old, potentially exposed password**, changing the pepper does nothing against someone who already knows that plaintext. A **new password** must be created, and other services sharing that password should be checked. When both pepper and database leak, prioritizing password resets and anomalous login handling may be required instead of waiting for users to log in.

### 6.3. Long-Inactive Accounts

Login-driven migration has a drawback: inactive accounts stay tied to the old key. Clear rules are needed:

- After the migration cutoff or per risk assessment, **stop accepting verification with the old pepper**.
- Unmigrated accounts must complete a **secure password reset** before receiving a new session.
- Never prolong retention of a compromised key just to accommodate a few dormant accounts.
- Track migration rates **by key version, service, and tenant**, rather than inferring from account update dates.

## 7. Rotating Peppers in KMS/HSM and Applications

A typical controlled sequence:

1. **Create a new pepper version** via an appropriate key management system, using a secure random source and environment-scoped permissions. Never derive from timestamps, admin passwords, or hardcoded source strings.
2. **Register the new version as the default hash-creation version** across all registration, password change, and rehash flows. Never send key values over chat tools or commit them to source repos.
3. **Restrict usage permissions of the old key** per response policy; if temporary verification remains needed, isolate operations, timeframes, and authorized calling services. If blocking completely is required, route dependent accounts to reset.
4. **Verify compatibility and errors:** multiple apps/workers may cache configuration; rolling out the new version must be synchronized so no node writes new records with a revoked key.
5. **Track migration progress** and verification errors without logging key material or plaintext for debugging. Record record counts by key ID, rehash/reset rates, anomalous access, and login impact.
6. **Disable and retire the affected version** once remaining accounts have migrated or been forced to reset, aligned with retention and incident response procedures. Check backups and systems still depending on the old version.

If the KMS/HSM **prohibits key export**, keep keyed operations **inside the trusted service boundary**. Do not export copies of the secret to applications merely for deployment convenience. IAM design should separate permissions **by operation**: an account permitted to compute HMACs for verification rarely needs read, admin, or delete permissions on the key.

### "Oracle" Risk When Only Key Usage Permission Is Compromised

If an attacker obtains permission to invoke an HMAC/MAC service without reading the pepper, they can still use that API to compute keyed values for **candidate passwords** if arbitrary requests are allowed. Combined with database hashes, this enables password guessing even though the key never left the device.

Therefore, consider:

- Workload identity permissions, anti-spoofing of callers, service and environment scoping.
- Quotas/rate limits on key operations and monitoring for abnormal volume.
- Audit logs recording **who** called **which key**, **when**, and for **what operation**, without logging passwords or sensitive inputs.
- Revocation of old permissions must apply across **all active sessions**, credential caches, background workers, and failover systems.

You cannot rely solely on a key being "stored in an HSM" to conclude there is no risk when the identity calling the HSM is compromised.

## 8. Worst-Case Scenario: Both Pepper and Database Hashes Are Stolen

Once an adversary holds a **hash/salt dump**, algorithms, parameters, and the necessary pepper, they can test candidate passwords **offline**, just as if the system had no effective pepper layer. This **does not mean they instantly read plaintext**: they still must test candidates through the KDF.

Testing cost depends on:

- **User passwords:** common, short, or patterned passwords are found much faster than long random strings or properly generated passphrases.
- **KDF and parameters:** Argon2id/scrypt allow configuring memory cost; bcrypt/PBKDF2 have their own CPU characteristics, input limits, and configuration rules. Parameter values must be measured, maintained, and upgraded over time.
- **Adversary resources:** specialized hardware, parallelism, and prioritized candidate lists.
- **Scope of leaked hashes:** account count, legacy records with weak parameters, backups, or multiple databases sharing one pepper.

**Salts remain helpful** when the pepper leaks: records with unique salts do not share a single KDF result for the same candidate as unsalted or shared-salt records would. However, public salts cannot stop per-record offline guessing.

Response measures generally must be stronger than when only the pepper leaks: evaluate **mandatory password resets**, revoke sessions/tokens according to risk, heighten account-takeover monitoring, advise users to change reused passwords elsewhere, and fulfill incident notification duties per applicable policies/laws.

A new record created with a stronger pepper cannot **recall an old dump** already in an attacker's hands. If plaintext passwords are cracked from that dump and reused elsewhere, risk persists even after the system changes peppers, salts, or KDFs.

## 9. Avoiding Turning Recovery into a New Vulnerability

A pepper incident can trigger simultaneous changes across keys, KDFs, login flows, password resets, and sessions. Recovery must avoid introducing new flaws.

| Response Mistake | Impact | Mitigation |
| --- | --- | --- |
| Only changing the pepper in config without migrating records | Old records fail verification or keep needing the old key | Plan rehash/reset by pepper version |
| Leaving the old key usable indefinitely | Extends exploitation window and reliance on the exposed secret | Set concrete cutoffs/stop conditions; force reset for unmigrated accounts |
| Deleting the old key before knowing which records depend on it | Unintended mass account lockouts | Map key IDs and reset/recovery paths before revocation, unless immediate isolation is required |
| Assuming pepper leak means all passwords leaked in plaintext | Misjudges attack mechanics, unfocussed response | Classify exposed data and permissions accurately; still act conservatively when uncertain |
| Assuming a non-exportable HSM pepper is completely safe | Overlooks unauthorized key usage via API | Audit permissions, logs, and API-as-oracle abuse potential |
| Writing the pepper value into logs for debugging | Creates another secret exposure point | Log only key ID, operation outcome, and incident code |
| Rehashing `old_hash` with the new pepper and treating it as changed | Not equivalent to hashing original password under new policy; breaks verification logic | Rehash from freshly verified plaintext or run a secure reset |
| Using a new pepper while reusing salts or outdated parameters | Misses chance to strengthen hashes and introduces unnecessary linkage | Create new records with fresh salts and current KDF policy |
| Resetting via links without attempt or time limits | Turns recovery into an account takeover vector | Single-use, short-lived tokens with verification and monitoring |
| Failing to invalidate compromised sessions | Attackers can keep using tokens despite password changes | Review and revoke session/refresh tokens per risk level |

### Do Not Confuse "Key Rotation" with "Password Change"

**Rotating a pepper** changes a system-used secret. **Changing a password** changes a user-known secret. The two are not equivalent. If risk is confined to the pepper, creating a new hash with the new pepper upon valid password verification may suffice for some accounts per incident assessment. But if original passwords may have been guessed or stolen, **new passwords** are required alongside managing sessions and other services where those passwords were used.

Do not force users to reuse old passwords if incident policy demands a reset, and avoid misleading messages saying "your password has been changed" when the system only **rehashed the same password** with a different pepper.

## 10. Practical Scenario: Pepper Exposure in a Login System

**Context:** a service uses Argon2id, unique random salts per record, and a pre-KDF pepper stored in KMS. Pepper version `P-11` covers 80% of accounts, while remaining records migrated to `P-12`. A deployment service credential leaks that has permission to invoke HMAC with `P-11`, though KMS policy forbids exporting key material. Operations simultaneously observes anomalous database query activity.

**Questions to answer:**

1. Can we conclude the pepper wasn't misused simply because the key is non-exportable?
2. Which traces should be investigated to distinguish KMS permission exposure from combined database hash/salt exposure?
3. If all `P-11` usage permissions are revoked immediately, what happens to the 80% of accounts?
4. Can the system be declared safe just because new hashes now use `P-12`?
5. When should mandatory password resets and active session remediation be triggered?

**Analysis:**

- HMAC call permission can be abused as an **oracle**; revoke the deployment credential, restrict API access, and inspect KMS audit logs. Non-exportability reduces one risk class without proving zero exploitation.
- Correlate KMS, database, application, CI/CD, and login access logs over the same timeframe. Anomalous database activity elevates concern for combined exposure of hashes and the pepper/pepper-calling permission.
- If `P-11` records require that key to verify, abrupt revocation prevents unmigrated accounts from logging in. **Under high risk, this may still be the right decision**, backed by a prepared secure reset workflow.
- Switching **new hash creation** to `P-12` only protects records actually on `P-12`; the 80% legacy records still need valid rehashing or resets.
- When there is evidence or reasonable likelihood that the adversary holds both hashes and affected pepper usage rights, evaluate mandatory resets, stricter login controls, session revocation, and procedural notifications. If application compromise capable of capturing plaintext is detected, expand scope to accounts that logged in during the exposure window.

**Action plan:** isolate affected credentials and hosts; create/designate a new pepper securely; inventory records by `pepper_version`; distinguish accounts needing immediate reset from those eligible for gradual migration if policy allows; track progress; revoke the old key and verify no unauthorized usage paths remain. Finally, conduct a post-incident review to refine KMS permissions, database access controls, and pepper versioning strategy.

## 11. Verifying Recovery and Long-Term Improvements

Response is only closed when the system both **meets security requirements** and **restores valid verification**:

- **Keys:** the new version creates new records; permissions on old versions are restricted/disabled per plan, and no compromised credentials remain.
- **Data:** each record has consistent algorithm, parameters, salt, and `pepper_version`; records tied to the old pepper are migrated or blocked pending reset.
- **Verification:** valid/invalid logins and MFA behave per policy; key store errors never cause the system to skip the pepper layer or fall back to weak verification.
- **Login controls:** rate limiting, credential-stuffing defenses, anomaly monitoring, and token/session protections have been reviewed.
- **Observability:** metrics track accounts still on old peppers, migration duration, reset counts, auth errors, and abnormal KMS calls without logging secrets.
- **Backups:** understand which hash versions backups contain; restoring backups must never silently reactivate a revoked pepper or legacy verification mechanism.
- **Future policy:** maintain a plan for key versioning, scheduled/incident rotation, least privilege, reset drills, and KMS/DB outage simulations.

In some cases, the system may need to **temporarily deny logins** for affected accounts to protect them. Declare recovery based on verified evidence and criteria, not merely because new configuration was deployed.

## 12. Self-Check Questions

1. Why can a **salt be public**, while a pepper must be protected as a server-side secret? Can the two replace each other?
2. If only the pepper leaks without evidence of database hash exposure, how does the risk differ from when **both the pepper and hashes/salts** are stolen?
3. Why does putting a new pepper in the environment not automatically turn old hashes into hashes using the new pepper?
4. When can **rehashing on valid user login** be considered, and when is a **mandatory password reset** more appropriate?
5. Does storing a non-exportable key in an HSM guarantee that someone with stolen HSM credentials **cannot use the key**?
6. Even after rehashing with a new pepper, if old passwords could be cracked from a previously stolen database, why might password changes and session revocation still be necessary?
7. Which metrics confirm the system no longer has accounts silently depending on the compromised pepper?

**Remember:** handling a compromised pepper requires **classifying the leak scope, isolating key access, assessing risks to hashes and plaintext, rotating the pepper cleanly, migrating or resetting records, protecting sessions, and verifying recovery**. A pepper is an additional protection layer, not a substitute for unique salts, a suitably costed password KDF, unpredictable/unique passwords, or login protections. Once both the pepper and database hashes are compromised, account for offline guessing and lingering consequences from old data copies.
