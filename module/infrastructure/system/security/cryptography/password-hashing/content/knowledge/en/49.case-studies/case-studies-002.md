# Login Using Argon2id

## Objective

This case study simulates how a service platform migrates its login flow from a legacy password storage scheme to Argon2id. Through this scenario, you will see how to select parameters via benchmarking, generate and verify hashes, bound resources, upgrade hashes upon successful login, and monitor the transition.

You need to distinguish three layers of defense: password policies help users choose hard-to-guess secrets; password hashing slows down offline guessing if the database is stolen; login controls such as rate limiting and MFA reduce online abuse. Argon2id addresses the password storage layer and does not replace the other two layers.

## 1. Context: The Legacy Login System

The hypothetical platform in this scenario has 180,000 active accounts and a shared login API serving web, mobile apps, and several partner integrations. The system was built years ago. Passwords are stored using single-round SHA-256 with a shared application-level salt. The service has no hash versioning mechanism, does not measure verification latency separately, and has no hash upgrade process.

The legacy storage approach has three primary issues:

- SHA-256 is a fast hash function well-suited for other purposes, not designed to slow down password guessing.
- A shared salt causes accounts with the same password to produce identical hashes and fails to prevent reusing a single lookup table across all accounts.
- The system lacks explicit metadata to distinguish which records have been upgraded from which still use the legacy format.

The security team proposes migrating to Argon2id. The goal is to generate new hashes under current policy, continue verifying legacy credentials during the transition period, and upgrade each account upon successful login. Accounts that do not log in before the migration deadline will be handled under an approved reset policy.

### System Requirements

| Requirement | Case Study Target |
|---|---|
| Account count | 180,000 |
| Login paths | Web, mobile, and partner APIs |
| Target algorithm | Argon2id |
| Legacy data | Single-round SHA-256 with shared salt |
| Compatibility | Verify legacy hashes during the transition period |
| Resources | Each pod has memory and concurrent verification limits |
| Experience | Avoid forcing all users to change passwords at migration start |
| Monitoring | Track hash ratios by policy, latency, verification errors, and rehash progress |

The account numbers and operational limits here are hypothetical for illustration. In a real deployment, the project team must substitute measured traffic, hardware specifications, and service objectives.

## 2. Target Design and Engineering Decisions

The team selects Argon2id because it combines protections against time-based and memory-access attacks. Argon2id is purpose-built for password hashing with tunable memory cost, time cost, and parallelism. For the new system, the library generates a unique random salt for each password and encodes the result in a self-describing format.

Argon2id is not encryption and has no decryption key to recover the original password. When a user logs in, the application passes the submitted password and stored parameters to the verification function to test the guess. scrypt is another memory-hard option; bcrypt and PBKDF2 primarily scale cost via cost factor or iteration count. The team chose Argon2id because the new policy prioritizes raising memory cost and the selected library satisfies platform compatibility requirements.

The PHC format typically has the following structure:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

In this example:

- `argon2id` is the variant name.
- `v=19` is the algorithm version encoded in the string.
- `m=65536` is the memory cost in KiB, equivalent to 64 MiB.
- `t=3` is the time cost.
- `p=1` is the parallelism.
- The salt and digest segments hold data encoded according to the PHC format.

This configuration illustrates the benchmarking process and is not a universal parameter set for every system. The team does not manually generate salts, concatenate PHC strings, or implement Argon2id themselves. The approved password hashing library handles salt generation, output encoding, and verification.

### Policy Registry

The team maintains an immutable versioned registry:

| Policy ID | Algorithm | Parameters | Status |
|---|---|---|---|
| legacy-sha256-v1 | Single-round SHA-256, shared salt | Per legacy format | Verify-only during transition |
| pwd-argon2id-v1 | Argon2id v=19 | m=65536 KiB, t=3, p=1 | Policy for new hashes in phase one |
| pwd-argon2id-v2 | Argon2id v=19 | Increased parameters after next benchmark | Inactive, pending evaluation and approval |

The policy ID does not replace the information inside the hash string. It helps the application and operational reporting identify an approved configuration. If parameters change, the team creates a new policy ID rather than silently altering the meaning of an old policy.

The registry also defines allowed verification formats, upper parameter bounds, and corresponding library versions. When reading a hash from the database, the application must parse it via the library API, map it against the registry, and validate parameters before running verification. A hash string with anomalous parameters must never force the service to allocate unbounded memory or CPU.

## 3. Benchmarking to Select Parameters

The team runs benchmarks in a staging environment matching production specifications. They measure hash generation and verification separately under expected concurrent load. Hypothetical results:

| Tested Configuration | Verify p95 Latency | Configured Memory per Operation | Notes |
|---|---:|---:|---|
| m=32768 KiB, t=3, p=1 | 105 ms | 32 MiB | Faster, but memory cost below initial target |
| m=65536 KiB, t=3, p=1 | 215 ms | 64 MiB | Meets test latency budget |
| m=131072 KiB, t=3, p=1 | 430 ms | 128 MiB | Exceeds p95 budget under projected load |

These are hypothetical results from one specific test environment. Do not assume a configuration will exhibit the same latencies on different hardware.

The team selects 64 MiB, three passes, and parallelism of one as a starting point. With 12 concurrent verifications on a single pod, memory dedicated to Argon2id is roughly 12 × 64 MiB = 768 MiB, excluding process, request, runtime, and co-located service memory. Therefore, the team caps concurrent operations and monitors actual memory consumption.

### Concurrency Decisions

Argon2id intentionally consumes memory. If the API receives too many simultaneous requests, concurrent operations can exhaust pod memory and impact the entire service. The team implements:

- Bounding concurrent hash/verify operations per pod with a semaphore or worker pool.
- Enforcing input length limits before calling the library.
- Applying rate limits by account, source, and risk signals.
- Using a bounded queue and returning retryable errors when overloaded.
- Monitoring memory, CPU, in-flight operations, and queue wait time.

Never dynamically downgrade memory cost or time cost when load rises. If resource budgets are insufficient, the team must adjust capacity, concurrency, or rollout pacing and re-benchmark.

## 4. Credential Storage Model

The system's credential table stores one record per account:

| Field | Meaning |
|---|---|
| account_id | Account identifier |
| password_hash | Encoded hash string in library format |
| hash_policy | Policy ID used to generate the hash |
| password_changed_at | Timestamp of most recent password change |
| credential_updated_at | Timestamp when the credential record was updated |

With Argon2id, the PHC string already encodes algorithm, version, parameters, salt, and digest. The `hash_policy` field serves governance, reporting, and rollout tracking. When storing both, the application must keep them consistent.

When creating or upgrading a hash, update `password_hash` and `hash_policy` in the same transaction. Never log hash values, salts, or passwords. Read access to the credential table, replicas, backups, and exports must be restricted and audited.

## 5. Registration and New Hash Creation Flow

When a user registers, the server validates the password policy before calling Argon2id. The interface allows password managers, pasting passwords, and passphrases. The backend checks length, blocklists, and input bounds; it does not enforce arbitrary character composition rules unless grounded in policy requirements.

Pseudocode:

~~~python
def register(account_id, password):
    if not password_length_is_allowed(password):
        return validation_error("password_length")

    if password_is_blocklisted(password, account_id):
        return validation_error("password_not_allowed")

    encoded_hash = password_hasher.hash(
        password,
        policy=POLICY_ARGON2ID_V1,
    )

    credential_store.create(
        account_id=account_id,
        password_hash=encoded_hash,
        hash_policy=POLICY_ARGON2ID_V1.id,
    )

    return registration_success()
~~~

The functions in this example are application abstractions, not required API names of any specific library. The library must generate a fresh random salt for each hash operation. The record and policy ID are saved atomically to prevent a new hash from being paired with stale metadata.

If persistence fails, the application must not return a registration success response. Failures must be logged with standardized error codes without recording the request body or password.

## 6. Login Flow During Transition

During migration, the system must verify both legacy and new credentials. General flow:

1. Receive request and apply rate limits.
2. Look up the account using the policy-normalized identifier.
3. Read the stored hash and policy metadata.
4. Parse the format using the approved library.
5. Validate algorithm, policy, and parameter bounds.
6. Verify the password.
7. If valid, check whether rehashing to the current policy is required.
8. Conditionally update the new hash.
9. Issue a session based on account MFA and risk policy.

For legacy records, the system invokes a verifier compatible with the exact legacy format. The verifier must reproduce how the legacy system constructed input, password and salt concatenation order, encoding, and digest representation. The team creates synthetic test vectors from the legacy implementation to confirm behavior. If the format cannot be determined accurately or verified reliably, the account must go through an approved recovery/reset workflow; never guess how the hash was computed. Only after password verification succeeds does the application hold the original password in request memory to create an Argon2id hash. You cannot take an old SHA-256 string and hash it again with Argon2id to produce an equivalent credential.

### Verification and Upgrade Pseudocode

~~~python
def login(account_name, submitted_password):
    account = account_store.find_by_name(account_name)

    if account is None:
        # Optional dummy verification reduces obvious timing differences.
        password_hasher.verify(DUMMY_ARGON2ID_HASH, submitted_password)
        return generic_login_failure()

    stored_hash = account.password_hash
    policy = policy_registry.resolve(account.hash_policy)

    if policy is None or not policy.accepts(stored_hash):
        security_events.record(
            event="auth.password.verify",
            outcome="error",
            reason="unsupported_hash_policy",
        )
        return generic_login_failure()

    if policy.is_legacy:
        verified = legacy_verifier.verify(
            stored_hash,
            submitted_password,
        )
    else:
        parsed = password_hasher.inspect(stored_hash)

        if not safe_hash_parameters(parsed, policy):
            security_events.record(
                event="auth.password.verify",
                outcome="error",
                reason="invalid_hash_parameters",
            )
            return generic_login_failure()

        verified = password_hasher.verify(
            stored_hash,
            submitted_password,
        )

    if not verified:
        record_failed_attempt(account.id)
        return generic_login_failure()

    if policy_registry.needs_upgrade(account.hash_policy):
        replacement = password_hasher.hash(
            submitted_password,
            policy=POLICY_ARGON2ID_V1,
        )

        updated = credential_store.compare_and_swap(
            account_id=account.id,
            expected_hash=stored_hash,
            new_hash=replacement,
            new_policy=POLICY_ARGON2ID_V1.id,
        )

        if not updated:
            latest = credential_store.get_hash(account.id)
            if latest is None or not verify_with_registered_policy(
                latest.hash_policy,
                latest.password_hash,
                submitted_password,
            ):
                return generic_login_failure()

    return complete_mfa_and_create_session(account)
~~~

This pseudocode illustrates logic flow. Parsing, verification, compare-and-swap, event logging, and session creation must be implemented with reviewed and tested APIs. In production code, format errors and storage errors must be classified separately, while responses to unauthenticated callers must avoid leaking internal details.

The conditional update succeeds only if the current hash still matches the verified value. This prevents overwriting a password changed concurrently by another request. If the update fails because the credential changed, reload the record and re-verify under the current policy before issuing a session. Never overwrite blindly.

### Why Include Dummy Verification?

When an account does not exist, the system can respond much faster than when executing Argon2id. An attacker can exploit timing differences to infer whether an account exists. Running a single verify against a precomputed dummy hash under the same policy and safe parameters noticeably reduces that discrepancy. This is a supporting mitigation rather than a guarantee of identical timing; it must execute only after rate limiting, within concurrency caps, and must be benchmarked to avoid introducing an additional denial-of-service vector.

## 7. Rehash on Login and Inactive Account Cohorts

Once a user logs in successfully with an old hash, the system creates a new Argon2id hash. Rehashing occurs only after successful verification. The new hash receives a fresh salt generated automatically by the library. After updating, the record is tagged with the current policy.

Two groups must be tracked:

- Accounts that log in: eligible for automatic upgrade upon successful login.
- Accounts that do not log in: retain the old hash until the user returns or transition policy mandates a reset.

The team must not declare migration complete merely because the rehash success rate is high. Inventory is the measure of remaining stored hash state. For inactive accounts, define the support window for legacy formats, risk level, notification strategy, and recovery workflow. If legacy data is weak or shows signs of compromise, forcing password resets for the affected cohort may be necessary instead of waiting for organic logins.

### Tracking Progress

Assume the starting inventory holds 180,000 credentials in a tracked account cohort:

| Policy | Accounts at Start | Accounts After 30 Days |
|---|---:|---:|
| legacy-sha256-v1 | 180,000 | 121,000 |
| pwd-argon2id-v1 | 0 | 59,000 |
| Total | 180,000 | 180,000 |

These illustrative numbers show 59,000 accounts upgraded, leaving 121,000 legacy records. You must also inspect new registrations, password resets, disabled accounts, and scope changes to interpret the figures accurately. Upgrade percentage does not replace risk assessment for the remaining records.

## 8. Protecting the Online Login Flow

Argon2id slows guessing against a stolen hash copy, yet attackers can still submit password guesses directly to the login API. Therefore, the service combines:

- Rate limits by account, IP or source, device, and risk signals.
- Detection of many accounts targeted from one source and one account targeted from many sources.
- MFA or step-up authentication for risky login behavior.
- Generic error messages to avoid disclosing whether an account exists.
- Concurrency and queue limits for Argon2id computations.
- Bot defenses suited to risk and user experience.

Avoid hard account lockouts based solely on failed attempt counts. Attackers can intentionally lock legitimate users out. Prefer time-window limits, progressive friction, additional verification, and monitoring. Thresholds must be grounded in service baselines.

If the credential database is stolen, Argon2id does not stop an attacker from running guesses offline against that copy. Salts give each record a unique input, while memory and time costs increase the expense of each attempt. Overall resilience still depends on password unpredictability, chosen parameters, protection of any pepper, and access controls over backups and exports.

## 9. Post-Deployment Monitoring

The team creates dashboards covering both verification quality and migration progress. Example metrics:

~~~text
password_verify_total{policy="pwd-argon2id-v1",result="success"} 8200
password_verify_duration_seconds_bucket{policy="pwd-argon2id-v1",le="0.25"} 7900
password_hash_inflight{service="identity-api"} 6
password_rehash_total{from_policy="legacy-sha256-v1",to_policy="pwd-argon2id-v1",result="success"} 410
password_hash_parse_error_total{reason="unsupported_format"} 0
password_hash_inventory{policy="legacy-sha256-v1"} 121000
~~~

These numbers are illustrative. Inventory metrics are gauges from aggregated reports; counters record cumulative events. Labels must have small, bounded value sets such as policy, algorithm, and outcome. Never use email, user ID, IP, salt, digest, or full hash strings as metric labels.

Minimum telemetry to track:

| Metric | Meaning | When to Investigate |
|---|---|---|
| p50/p95/p99 verify | Verification latency | Sudden spikes after rollout or budget breaches |
| CPU and memory | Argon2id resource usage | Memory near limit, OOMs, or CPU saturation |
| Concurrent operations | Active execution load | Exceeds configured concurrency |
| Queue wait and timeouts | Queue pressure | Rising wait times or request timeouts |
| Inventory by policy | Stored hash counts | Legacy counts stop declining or unexpected policies appear |
| Rehash success/failure | Upgrade outcomes | Rising storage errors or CAS conflicts |
| Parse/verify errors | Anomalous data or formats | Unsupported hashes or out-of-allowlist parameters |

Logs should record only essential metadata such as policy, algorithm, outcome, reason, pseudonymous request ID, and processing duration. Never log passwords, encoded hashes, salts, digests, tokens, or request bodies. Dashboards must avoid direct PII and enforce role-based access control.

## 10. Pre- and Post-Rollout Testing

The team tests in staging using synthetic accounts, fixtures, and dummy passwords. The test suite should cover:

| Case | Expected Outcome |
|---|---|
| Registering a new password | Hash generated with Argon2id and current policy |
| Two accounts with the same password | Different hashes due to distinct salts |
| Login with correct password | Verification succeeds |
| Login with wrong password | Verification fails |
| Valid legacy hash | Verifies properly during transition |
| Successful login with legacy hash | Rehashes to Argon2id and updates policy |
| Failed login with legacy hash | Does not rehash |
| Unsupported hash | Rejected safely with sanitized security event |
| Hash parameters out of bounds | Rejected before running resource-intensive computation |
| Concurrent password change requests | Older update does not overwrite newer credential |
| High login load | Concurrency and memory budget stay within limits |
| Logs and telemetry | No passwords or hash data present |

During phased rollout, monitor verification errors, latency, memory pressure, rehash rates, and inventory. If p95 spikes unexpectedly or OOMs occur, reduce concurrency or pause rollout to investigate. Never change policy parameters mid-rollout without creating a new version and re-benchmarking.

## 11. Hypothetical Incident: Unauthorized Credential Database Read

Two weeks post-rollout, the system detects that a service account with read access to the credential table was used from an unusual environment. The team has not confirmed data export yet, but must treat this as an incident requiring investigation.

Response steps:

1. Preserve audit logs from the database, IAM, backups, snapshots, object storage, and secret manager.
2. Identify the principal, timestamps, queries, and scope of records that may have been read.
3. Check whether hashes, metadata, backups, or peppers could have been accessed.
4. Revoke credentials or permissions of the suspected service account and close the access path.
5. Assess accounts under old and new policies based on exposure level.
6. If evidence shows hashes were taken, identify cohorts requiring password resets and session revocation.
7. Monitor anomalous successful logins, MFA activity, recovery detail changes, and post-login actions.
8. Document scope, evidence, decisions, owners, and remediation deadlines.

Rehash-on-login does not erase a hash copy an attacker may have already taken. If a password was cracked from a stolen copy, storing a new hash does not change the user's password. Evaluate password resets, session revocation, and remediation according to impact scope.

## 12. Rollout Plan and Migration Exit Criteria

The team deploys in phases:

| Phase | Work | Gate to Proceed |
|---|---|---|
| 1. Preparation | Choose library, policy, benchmarks, and test vectors | Review and tests pass |
| 2. Dual verify | Application verifies both legacy hashes and Argon2id | Compatibility tests and staging checks pass |
| 3. New hash | Register, change, and reset create Argon2id | Errors and latency within budget |
| 4. Rehash on login | Upgrade legacy credentials on successful verify | Inventory declines and CAS works properly |
| 5. Handle inactive accounts | Notify, reset, or enforce support deadline | Plan and completion evidence in place |
| 6. Remove legacy | Remove legacy verifier and legacy policy | Legacy inventory at 0 or approved exceptions handled |

Before removing the legacy verifier, the team must reconcile inventory and verify all credential stores in scope. Backups may still hold old hashes; they must be protected under retention and storage policies. Never delete or ignore backups just to drive current inventory metrics to zero.

Exit criteria include: all active credentials use an approved policy; no unhandled legacy records remain; the legacy verifier is removed via change record; dashboards and alerts are operational; backups and access permissions are reviewed; and operational documentation is updated.

## 13. Decisions to Explain During Review

When presenting the case study, practitioners should be able to explain:

1. Why is single-round SHA-256 unsuitable for password storage?
2. What threat does Argon2id mitigate if the credential database is exposed?
3. Why does memory cost affect concurrency and load capacity?
4. Why must the salt differ for every hash generation?
5. Why can't legacy hashes be migrated to Argon2id by re-hashing the hash string?
6. Why should rehashing happen only after successful password verification?
7. Why are conditional credential updates needed under concurrent requests?
8. How should inactive accounts be handled?
9. Which metrics indicate the service is overloaded?
10. If hash theft is suspected, why consider password resets and session revocation instead of relying only on rehashing?

A strong answer links decisions to evidence: benchmark results, the policy registry, test reports, inventory, latency metrics, and audit logs. Never merely name Argon2id and declare a system secure.

## 14. Implementation Checklist

- [ ] Maintain an immutable policy registry and approved Argon2id configuration.
- [ ] Library generates unique random salts and verifiable hash formats.
- [ ] Parameters benchmarked on production-like infrastructure.
- [ ] Concurrency, memory budget, and input limits enforced.
- [ ] Hash and policy metadata updated atomically.
- [ ] Legacy verification support has a deadline and assigned owner.
- [ ] Rehashing occurs only after successful verification.
- [ ] Hash updates use conditional operations and handle conflicts.
- [ ] Rate limiting, MFA, and anti-enumeration error messages enforced.
- [ ] Metrics contain no PII or secrets.
- [ ] Plan established for inactive accounts and legacy backups.
- [ ] Incident response procedure ready for suspected credential database theft.

This case study demonstrates that deploying Argon2id is a cross-cutting change spanning libraries, configuration, databases, login flows, monitoring, and incident response. When parameters are benchmarked, salts are unique, hashes are verified with a trusted library, and migration is tracked by inventory, a system can strengthen password protection while maintaining login availability for existing accounts.
