# Migration from SHA-256

A system can store passwords with SHA-256 for years without any obvious incident surfacing: logins remain fast, the database continues working, and users notice no difference. The problem appears when the database is copied or accessed without authorization. SHA-256 is a fast cryptographic hash function designed for efficient computation. An attacker can test a massive number of password guesses against a stolen copy of the hashes without sending requests to the login service.

This case study describes a hypothetical service that discovers it is using raw SHA-256 to store passwords and needs to migrate to an intentionally resource-intensive password KDF. The focus is on how to verify legacy records, upgrade verifiers when the original password is available, handle inactive accounts, track progress, and keep the login flow secure throughout the transition.

The figures, service names, and timelines in this document are illustrative only. A real project must measure on its own infrastructure, inventory exact hash formats, and follow the organization's change management process.

## Learning Objectives

After completing this case study, you will be able to:

- Explain why plain SHA-256 is unsuitable for password storage.
- Determine the format and verification behavior of legacy hashes prior to migration.
- Design an application that reads both old and new hashes while generating new hashes only under the approved profile.
- Upgrade a hash after successful verification without knowing or persisting the user's plaintext password.
- Handle accounts that do not log in, malformed records, and migration incidents.
- Track verifier counts by profile, latency, errors, and conversion rates.
- Build a plan for rollout, rollback, testing, and user communication.

## Hypothetical System Context

An online platform has 240,000 accounts. During a security review, the engineering team discovers that the legacy application computes SHA-256 directly over the UTF-8 bytes of the password and stores the result as a 64-character hexadecimal digest. There is no per-account salt and no pepper. Every account is processed with the exact same function.

The legacy flow can be illustrated as follows:

~~~text
password
   |
   v
UTF-8 encoding
   |
   v
SHA-256(password_bytes)
   |
   v
64-character hexadecimal digest
   |
   v
account.password_digest
~~~

Because there is no salt, two accounts using the same password produce the exact same digest. An attacker can identify password reuse and leverage precomputed lookup tables. Even with a salt added, SHA-256 remains far too fast for storing password verifiers: an attacker can test guesses at extremely high rates.

The current application does not store algorithm metadata in each record. The legacy codebase assumes SHA-256 as the default algorithm. This introduces an additional requirement for the migration: the new application must explicitly distinguish legacy records from modern records, rather than guessing the algorithm from password content or an unannotated data string.

### Initial Baseline

The hypothetical inventory report records:

| Account Group | Count | Status |
|---|---:|---|
| Accounts active within the last 90 days | 165,000 | Likely to be upgraded on login |
| Accounts inactive for 90 days | 60,000 | Requires a separate handling plan |
| Closed or disabled accounts | 15,000 | Login disallowed; handled under retention policy |
| **Total** | **240,000** | |

These numbers are illustrative. In practice, you must inspect service accounts, administrator accounts, SSO-linked accounts, duplicate accounts, deleted accounts, and data across all shards. Never pull counts from a single table or a single region and treat them as the entire system.

### Identified Risks

The team identified four main issues:

1. SHA-256 computes quickly, significantly lowering the cost of offline guessing if the database is exposed.
2. There is no per-account salt, so identical passwords produce identical digests.
3. The record format does not explicitly indicate the algorithm or profile version.
4. Some accounts have not logged in for a long time; the system cannot retrieve their original passwords to generate new hashes immediately.

The fourth point is a fundamental constraint: a password hash is a one-way transformation. Given only a SHA-256 digest, the application cannot derive the original password to compute an Argon2id hash for that same password. It must wait for the user to enter a valid password on their next login or require them to reset their password.

## Architectural Decisions

### Selecting a Password KDF for New Hashes

The team selects Argon2id as the default profile for new password hashes because it is a KDF designed specifically for password storage with tunable memory and time costs. Specific parameters are selected after benchmarking on production hardware and within production container limits.

If the platform does not support Argon2id in a particular environment, the team can evaluate bcrypt, scrypt, or PBKDF2 according to compatibility requirements and current policy. Do not translate cost factors across algorithms as if they share the same scale. Each choice requires its own profile, benchmark, and approval.

The new profile must specify at least:

- Algorithm and version.
- Memory cost, time cost, and parallelism for Argon2id.
- A unique random salt per verifier.
- Output length and storage format.
- Library version and verification parser behavior.
- Maximum parameter bounds accepted when reading a verifier.
- Pepper ID if the system uses a pepper; the pepper value must reside outside the database.

Do not pick parameters from an arbitrary example on the internet. Benchmarks must account for verification duration, concurrency levels, peak memory, CPU usage, and the login latency budget.

### Identifiable Verifier Format

The new application stores Argon2id in a self-describing format such as a PHC string. The string contains the algorithm identifier, version, parameters, salt, and KDF output.

Illustrative example:

~~~text
$argon2id$v=19$m=<memory>,t=<time>,p=<parallelism>$<salt>$<hash>
~~~

For legacy SHA-256 records, the application attaches an explicit profile identifier such as **legacy_sha256_v1**. If metadata columns can be added without breaking legacy components, the new schema can look like:

~~~text
account_id
password_verifier
password_scheme
password_updated_at
record_version
~~~

Example:

| password_scheme | password_verifier | Meaning |
|---|---|---|
| legacy_sha256_v1 | legacy hex digest | Verified using exact legacy rules |
| argon2id_v1 | PHC string | Verified using the current Argon2id profile |

Do not infer the scheme from password length or user-supplied input. If the system cannot add columns immediately, a versioned envelope or linked metadata table can be used, provided ambiguity is eliminated and all applications read the same format.

### Read and Write Policy

The team agrees on the following principles:

- The new application can read and verify legacy SHA-256 records during the transition period.
- All new registrations, password changes, and password resets generate Argon2id.
- Upon a successful legacy login, the application generates Argon2id from the password the user just supplied.
- The application must not create any new SHA-256 verifiers.
- Records with an unknown scheme or that cannot be verified are routed to the support/reset flow rather than arbitrarily trying algorithms one by one.
- The legacy profile is retained only within the approved timeframe and scope.

## Phased Migration Plan

The process consists of six phases:

1. **Phase 1 — Inventory and legacy behavior verification:** Collect schemas, source code, deployed versions, and synthetic data samples. Determine exact byte encoding, whitespace handling, Unicode normalization, salt (if any), and digest comparison rules.
2. **Phase 2 — Prepare a dual-read, new-write application:** Deploy code capable of verifying both legacy SHA-256 and Argon2id. All password creation or change flows write only the new profile.
3. **Phase 3 — Controlled rollout:** Deploy canary instances and verify login rates, p95/p99 latency, CPU, memory, queue depth, and parser errors. Expand once metrics remain within approved thresholds.
4. **Phase 4 — Rehash after successful login:** When a user enters the correct legacy password, verify against legacy SHA-256 and then generate an Argon2id verifier with a fresh salt. Update the record conditionally.
5. **Phase 5 — Handle the inactive cohort:** Send notifications and enforce a migration deadline. For high-risk or overdue accounts, require a password reset through an identity-verified flow.
6. **Phase 6 — Decommission legacy verification:** Only after remaining legacy records have been addressed or disabled per policy, remove the SHA-256 branch from the login path and retain completion evidence.

## Phase 1: Inventory and Exact Reproduction of Legacy SHA-256

Before modifying code, the team must confirm how the legacy application actually computes digests. Function names in source code are not enough; behavior must be verified using synthetic test vectors and test data.

Questions to answer:

- Is the password encoded as UTF-8, UTF-16, or another encoding?
- Is leading or trailing whitespace trimmed?
- Is Unicode normalization applied?
- Is the digest computed over the password, salt plus password, or another structure?
- Is the salt per-account, shared, or absent?
- Is the digest stored as lowercase hex, uppercase hex, or Base64?
- Is there any preprocessing, truncation, or case conversion?
- Does digest comparison use an appropriate constant-time function?
- Have multiple application versions produced different formats?

If the legacy application computes SHA-256 directly on UTF-8 bytes, the legacy verifier is described as:

~~~text
legacy_verify(password, stored_digest):
    candidate = SHA256(UTF8(password))
    return constant_time_equal(candidate, decode_hex(stored_digest))
~~~

This pseudocode is illustrative only. The implementation must use a maintained cryptographic library and reproduce the legacy behavior faithfully. Do not roll your own SHA-256 or digest decoder in production when standard libraries provide suitable APIs.

If legacy data uses a salt, the exact confirmed salt and concatenation order must be used. Do not inject a new salt into legacy verification, or the result will not match. A fresh salt is generated only when creating a new verifier.

### Handling Multiple Legacy Formats

A long-lived system may contain multiple record styles. For example:

| Legacy Scheme | Verification Method | Plan |
|---|---|---|
| Raw SHA-256, hex digest | Reproduce exact legacy encoding and hashing | Rehash upon successful login |
| SHA-256 with per-record salt | Read salt and parameters from legacy metadata | Rehash upon successful login |
| SHA-256 with shared salt | Use exact legacy configuration during transition | Prioritize migration; assess elevated risk |
| Digest missing salt or metadata | Cannot verify reliably | Require reset after identity verification |
| Unrecognized format | Do not guess the algorithm | Quarantine record and route to support |

Do not use digest string length as the sole criterion for selecting an algorithm. A malformed or tampered record could send the parser down an unintended branch.

## Phase 2: Implementing Dual-Read, New-Write

The new application must support verifying both old and new verifiers within the same release. However, new writes must use only the current profile.

Account creation flow:

~~~text
register(identifier, password):
    verifier = argon2id_hash(password, current_profile, random_salt)
    save_account(identifier, verifier, scheme="argon2id_v1")
~~~

Password change and password reset flows must also invoke the same function to create new verifiers. Do not leave an old endpoint writing SHA-256 after the login endpoint has been upgraded.

When reading a verifier, the application inspects the scheme and invokes the corresponding function:

~~~text
verify_by_scheme(password, account):
    if account.scheme == "legacy_sha256_v1":
        return legacy_sha256_verify(password, account.verifier)

    if account.scheme == "argon2id_v1":
        return argon2id_verify(password, account.verifier)

    return unsupported_verifier
~~~

This is an example of the logic and needs error handling, parameter bounds, rate limiting, and telemetry added. For PHC strings, the parser must verify the algorithm against an allowlist and bound memory, time, and parallelism before executing the KDF. Never trust arbitrary parameters from the database, as a tampered record could demand excessive resources.

### Preventing New SHA-256 Verifier Creation

During rollout, inspect all write paths:

- New registrations.
- Password changes from the account settings page.
- Password resets via email or support workflows.
- Admin password resets if the product provides this feature.
- Account imports or synchronization from external systems.
- Internal APIs and background jobs authorized to update credentials.

If even one path continues writing SHA-256, the legacy count can grow again even though login supports Argon2id. Metrics must distinguish new hash creation from legacy verification.

## Phase 3: Rollout and Canary Testing

Before enabling for all users, deploy to a small subset of instances or a canary cohort. Verify:

- Application and library versions match the approved release.
- New hashes are created with the approved profile.
- Legacy records still verify correctly against confirmed test vectors.
- Incorrect passwords do not create a session.
- Records with an unknown scheme are rejected safely.
- CPU, memory, p95/p99 latency, and queue depth remain within budget.
- Registration, reset, and password change endpoints no longer write SHA-256.
- Logs and metrics do not contain passwords, full hashes, salts, or peppers.

Pay special attention to concurrency limits. Argon2id can consume substantial memory per verification. If concurrent requests spike abruptly, the service can exhaust RAM before CPU reaches maximum capacity. Set worker and queue limits based on benchmarks rather than allowing unbounded concurrency.

### Controlling Response Timing

Another risk is account enumeration. Legacy records run a very fast SHA-256 check, whereas nonexistent accounts may run a dummy Argon2id operation. If those two paths exhibit noticeably different response times, an attacker can distinguish existing accounts from nonexistent ones.

The design must account for these cases:

- Nonexistent account.
- Legacy account with wrong password.
- Legacy account with right password, followed by rehash.
- Argon2id account with wrong password.
- Argon2id account with right password.

A dummy verifier using the current profile can be used to reduce timing differences across failure branches. For legacy records, after SHA-256 verification fails, an additional dummy Argon2id verification can be executed to bring the cost closer to a successful legacy login that creates a new hash. This reduces timing signals, though it does not guarantee identical timing. It must be benchmarked and tested on real infrastructure.

Every dummy KDF execution generates load. Rate limiting must execute before the KDF step, and concurrent verifications must be bounded.

## Phase 4: Rehash After Successful Login

This is the primary migration mechanism for active accounts. The user submits a password; the application verifies it using the exact legacy algorithm. Only after verification succeeds does the application hold the original password in memory to generate a new hash.

Logic flow:

~~~text
login(account, submitted_password):
    if account.scheme == "legacy_sha256_v1":
        if not legacy_sha256_verify(submitted_password, account.verifier):
            run_dummy_current_kdf_if_required()
            return generic_login_failure

        new_verifier = argon2id_hash(
            submitted_password,
            current_profile,
            fresh_random_salt
        )

        updated = compare_and_swap(
            account_id = account.id,
            expected_scheme = "legacy_sha256_v1",
            expected_verifier = account.verifier,
            new_scheme = "argon2id_v1",
            new_verifier = new_verifier
        )

        if not updated:
            reload_and_resolve_concurrent_update(account.id)

        return continue_authentication_according_to_policy

    if account.scheme == "argon2id_v1":
        if not argon2id_verify(submitted_password, account.verifier):
            return generic_login_failure

        return continue_authentication
~~~

This pseudocode must be augmented with exception handling and session state handling appropriate to the real architecture. The critical rule is to rehash only after the legacy verifier succeeds. Never create a new hash from an incorrect password or from the stored SHA-256 digest.

### Why Is Compare-and-Swap Needed?

Two concurrent login requests may occur for the same account. Both requests read the legacy SHA-256 record, verify successfully, and compute two different Argon2id verifiers due to random salts.

If both write unconditionally, the later request can overwrite the earlier request's result. Compare-and-swap (CAS) updates the record only if it still holds the same legacy scheme and verifier that were read.

If CAS fails, the application must reload the record. If the record has already moved to Argon2id, do not overwrite it with a new verifier derived from stale state. Proceed according to database versioning and transaction semantics.

### What If Rehashing Fails After Successful Verification?

Memory errors, timeouts, secret manager errors, or database write failures can occur. The application must distinguish:

- **Password verification failed:** do not issue a session.
- **Verification succeeded but rehash failed:** depending on policy, the current login session may be allowed to proceed after successful verification while keeping the old verifier intact and recording a migration failure.
- **Unable to verify due to system error:** do not treat this as a wrong password and do not bypass verification.

Do not delete the old verifier before the new verifier is generated and persisted successfully. The upgrade must be atomic or have an equivalent recovery mechanism.

### Do Not Store Passwords for Background Processing

Do not place user passwords into queues, event buses, logs, temporary databases, or background jobs for deferred migration. Passwords should remain in memory only as long as needed to verify and generate the new verifier, within the constraints of the runtime and libraries. Do not write plaintext to crash dumps or telemetry.

## Phase 5: Handling Inactive Accounts

Rehash-on-login cannot complete automatically for accounts that never log in. The team must segment accounts based on activity, risk, and account status.

| Cohort | Handling Approach |
|---|---|
| Frequently active accounts | Rehash upon next successful login |
| High-privilege accounts | Prioritize identity re-verification, password reset, or MFA enforcement per policy |
| Accounts with signs of password exposure | Force reset, revoke related sessions/tokens, and handle under incident response |
| Long-term inactive accounts | Send notifications, set a deadline, and require reset upon return |
| Closed or disabled accounts | Disallow login; retain or purge data per retention policy |
| SSO accounts without local passwords | Confirm absence of local verifiers or handle via identity provider mechanisms |

SHA-256 hashes of inactive accounts cannot be converted into Argon2id hashes equivalent to the original passwords. Without the password, the standard approach is to require the user to reset their password via an identity-verified flow. If database exfiltration is suspected, do not wait for organic migration: evaluate immediate forced resets for the affected cohort, revoke sessions, and notify users per the incident response process.

Some systems may consider wrapping legacy digests with a KDF as a special transitional measure. This still retains the legacy digest as a secret-equivalent input and carries its own risks if the old digest was exposed elsewhere. It is not equivalent to creating a fresh password hash from the original password, does not remediate a previously stolen SHA-256 copy, and should not be treated as the default. Consider it only with cryptographic analysis, threat modeling, formal approval, and a plan to force user password resets afterward.

### User Notification

Notifications should explain the purpose and required action:

> We are upgrading how we protect your password. The next time you log in, our system will automatically update how your password is stored after verifying it. Some accounts will require a password reset to complete this change.

Never send passwords, hashes, or sensitive technical details via email. If a reset is required, the link must be time-limited, single-use, and must not disclose account status to unauthenticated callers.

## Phase 6: Monitoring Migration Progress and Quality

The team creates dashboards tracking verifier counts by scheme/profile, rehash counts, success rates, and service load.

Metrics can include:

| Metric | Meaning |
|---|---|
| password_verifiers_total{scheme,profile} | Number of verifiers by scheme/profile |
| password_legacy_verify_total{result} | Number of legacy SHA-256 verifications by outcome |
| password_rehash_total{from,to,result} | Number of verifier upgrades |
| password_verify_duration_seconds | Verification latency by profile |
| password_kdf_inflight | Number of currently executing KDF operations |
| auth_rate_limited_total | Number of rate-limited requests |
| auth_login_errors_total{class} | Login errors by bounded error class |

Do not use username, email, account ID, or individual IP addresses as unbounded-cardinality metric labels. Do not log passwords, full hashes, salts, peppers, or tokens.

Dashboards should show:

- Total verifiers in scope.
- Count and percentage of Argon2id verifiers.
- Remaining legacy SHA-256 count.
- Count of closed/disabled accounts.
- Count of unrecognized records.
- Daily/weekly conversion rate.
- Rehash failure rate and aggregated causes.
- Login p95/p99 latency, CPU, RAM, and queue depth.

### Illustrative 30-Day Report

Assume the following aggregated results:

| Post-Rollout Group | Count | Status |
|---|---:|---|
| Rehashed after successful login | 138,000 | Argon2id |
| Forced reset with new hash generated | 18,000 | Argon2id |
| Remaining SHA-256 accounts, not yet due for action | 9,000 | Legacy pending |
| Inactive accounts awaiting reset upon return | 60,000 | Legacy restricted |
| Closed/disabled accounts | 15,000 | Login disallowed |
| **Total** | **240,000** | |

These numbers are illustrative. Actual reports must state the snapshot timestamp, shard scope, definition of an active account, count of parsed records, and how duplicate or unrecognized accounts were handled.

The Argon2id percentage should not be treated as the sole metric. If 100% of existing accounts were converted while one endpoint still writes new SHA-256 hashes, the migration is not complete. Monitor all write paths, legacy verification counts, and removal of the legacy branch.

## Testing Before and During Migration

### Legacy Compatibility Testing

Create synthetic test vectors from confirmed legacy behavior:

- Standard ASCII passwords.
- Passwords with Vietnamese diacritics.
- Passwords containing composed and decomposed Unicode.
- Passwords with leading/trailing whitespace.
- Empty strings, if the legacy system ever allowed them.
- Malformed digests, truncated strings, or invalid encodings.

Verify that the new verifier accurately validates legacy valid cases and rejects invalid input. Never use real user passwords to build fixtures.

### New Profile Testing

- Generate hashes with a unique random salt per account.
- Two accounts using the same password must produce different verifiers due to distinct salts.
- Verification succeeds for the correct password and fails for an incorrect password.
- PHC strings parse to the expected algorithm and parameters.
- Out-of-bounds parameters are rejected before allocating large resources.
- Rehash on login writes the new profile and does not persist plaintext.
- Password changes and resets always write the new profile.

### Concurrency and Failure Testing

- Two simultaneous login requests do not overwrite an already-upgraded verifier.
- CAS failure is handled by reloading the record.
- Database write failure does not delete the old verifier.
- KDF timeout is not treated as either a wrong password or a successful login.
- Secret manager failure does not bypass pepper verification when the profile requires a pepper.
- Retries do not create multiple sessions or unintended duplicate resets.
- Unrecognized records are routed to the support/reset flow.

### Security and Load Testing

- Logins for nonexistent accounts and legacy accounts with wrong passwords produce equivalent public responses.
- Measure timing across repeated trials to identify consistent differences.
- Rate limiting is enforced before the KDF executes.
- Concurrent KDF operations never exceed configured limits.
- Inspect peak memory and behavior when the queue is full.
- Logs, traces, and metrics contain no passwords, full hashes, salts, peppers, or tokens.
- Legacy endpoints can no longer write SHA-256 after rollout.

## Rollback and Version Compatibility

Password hash migration has a distinct constraint: once an account is upgraded to Argon2id, an older application version that only understands SHA-256 cannot verify the new verifier.

Therefore, rollback cannot simply mean reverting to a SHA-256-only binary. The release plan must ensure every version permitted during the rollback window understands the new scheme. A stable dual-read/new-write release can be retained as the rollback target.

If rehashing itself must be rolled back, a migration feature flag can pause writing new hashes while preserving verification support for both schemes. Never downgrade Argon2id verifiers back to SHA-256; doing so would require the original password and weaken protection.

Prerequisites to prepare:

- Dual-read release tested prior to enabling rehash.
- New schema compatible with every version permitted to run.
- Feature flag to toggle rehash independently from verification logic.
- Tested database backup and restore procedures.
- Do not delete scheme metadata or old verifiers until new writes are confirmed successful.
- If a new release causes issues, revert to a compatible dual-read version and investigate; never revert to an older build unable to read Argon2id.

## Simulated Rollout Incident

Three days after enabling migration for 10% of traffic, dashboards show a sharp spike in p95 login latency and several instances nearing memory limits.

The operations team investigates and observes:

- Login success rate has not changed significantly.
- Concurrent Argon2id operations exceed benchmarked levels.
- Queue depth is rising because KDF workers were not bounded tightly enough.
- Requests for nonexistent accounts also execute dummy verification, increasing total KDF executions.
- No evidence of any endpoint creating new SHA-256 hashes.

The team pauses canary expansion, preserves verification support for both schemes, lowers concurrency limits, and enforces request throttling prior to KDF execution. After re-benchmarking on containers with production quotas, the team adjusts worker counts and queue bounds. They re-test account enumeration and confirm that failure branches continue returning equivalent public responses.

Another incident could occur if a legacy password reset endpoint continued writing SHA-256. In that scenario, the legacy count would begin rising again. Dashboards must detect any newly created legacy verifiers, and releases must remediate all write paths before resuming rollout.

## Migration Completion Criteria

A project should not be closed solely because the Argon2id percentage looks high. Verifiable criteria are required:

1. All account creation, password change, and password reset endpoints write the current profile.
2. No old deployments or jobs remain capable of writing SHA-256.
3. Remaining legacy verifiers are zero, or consist solely of an approved exception cohort with an assigned owner and remediation deadline.
4. Inactive accounts have been reset, disabled, or handled per policy.
5. The parser rejects schemes outside the allowlist and enforces parameter bounds.
6. Rehash and verification are tested for correctness, concurrency, and failure modes.
7. Login p95/p99 latency, CPU, RAM, and queue depth are within SLOs.
8. No passwords, full hashes, salts, peppers, or tokens appear in logs or telemetry.
9. Incompatible older releases have been removed from the rollback window.
10. A final inventory report, change approval, and deployment evidence are archived.

Once no SHA-256 verifiers remain to verify, the team can remove the legacy branch in a separate release. Before deleting the code, verify backup restores, DR environments, and auxiliary applications so that no fallback system still depends on SHA-256.

## Lessons Learned from the Case Study

- SHA-256 is a fast cryptographic hash, not a password KDF. Adding a salt defeats shared lookup tables but does not make SHA-256 slow enough for password storage.
- A one-way hash cannot be converted to an Argon2id hash of the same password without the original password.
- Rehash-on-login is the natural migration path for active accounts.
- Inactive accounts require clear deadlines and reset policies.
- Applications must read explicit schemes and write only the current profile.
- CAS, transactions, and proper error handling prevent verifier loss under concurrent requests.
- A new KDF increases resource cost; benchmarking, rate limiting, and concurrency limits are integral to the migration.
- Rollback must preserve the ability to read new verifiers; never revert to a SHA-256-only binary.
- If there is evidence hashes were stolen, routine migration does not replace incident response and forced password resets.

## Implementation Checklist

- [ ] Confirm the exact legacy SHA-256 algorithm, encoding, and format.
- [ ] Inventory accounts, shards, service accounts, SSO, and all password write paths.
- [ ] Select the new KDF profile based on benchmarks and approvals.
- [ ] Design explicit scheme/version metadata for each verifier.
- [ ] Implement dual-read and new-write; stop creating new SHA-256 hashes.
- [ ] Verify parser bounds and parameter limits before executing KDFs.
- [ ] Test rehash-on-login and CAS under concurrent logins.
- [ ] Verify that write failures do not destroy the old verifier.
- [ ] Enforce request, concurrency, and queue limits prior to KDF execution.
- [ ] Test account enumeration across response body, status, timing, and side effects.
- [ ] Establish dormant, high-risk, and disabled cohorts along with a reset plan.
- [ ] Monitor profile distribution, rehash failures, p95/p99 latency, CPU, and RAM.
- [ ] Verify all register/change/reset endpoints and background jobs write only the new profile.
- [ ] Confirm rollback uses a version that still reads Argon2id.
- [ ] Remove legacy verifier support only after meeting completion criteria with evidence.

## Self-Check

**1. Why is raw SHA-256 unsuitable for storing passwords?**

SHA-256 is very fast and lacks the memory and time costs designed to slow down password guessing. When a database is exposed, an attacker can test massive numbers of guesses offline. A per-record salt prevents shared lookup tables but does not replace a password KDF.

**2. Why can't you take an old SHA-256 digest and compute Argon2id for the same password?**

A digest is a one-way output; the original password cannot be derived from it. To generate an Argon2id verifier corresponding to the original password, the application needs the plaintext password provided by the user during a successful login or password reset.

**3. When should a legacy account be rehashed?**

Immediately after the application successfully verifies the password under the exact legacy rules. At that moment, the application holds the password in memory to compute an Argon2id verifier with a new salt and conditionally update the record.

**4. If rehashing fails after the password was verified correctly, should the old hash be deleted?**

No. Keep the old verifier if the new update does not succeed, log the failure, and proceed according to approved policy. Never let a migration error destroy existing verification capability.

**5. Why can't a rollback revert to an application that only understands SHA-256?**

Accounts already migrated to Argon2id no longer have SHA-256 verifiers. The older application would be unable to verify them. The rollback version must continue supporting both the legacy scheme and the new scheme.

**6. How are accounts that have not logged in for months migrated?**

They cannot be automatically rehashed from the old digest into a new hash matching the original password. Notify users, establish a deadline, and require a password reset when they return; high-risk accounts may require an earlier reset.

**7. If the SHA-256 database was copied before migration, does rehash-on-login protect that stolen copy?**

No. The stolen copy still contains SHA-256 digests and remains vulnerable to offline cracking. You must assess the incident, identify affected cohorts, force password resets where appropriate, and revoke potentially compromised sessions and tokens.
