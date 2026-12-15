# Case Study: Upgrading PBKDF2 for a Legacy System

A customer management system has operated for years storing passwords with PBKDF2. The application still verifies passwords, yet the current profile was configured long ago, some accounts use an older PRF, parameters vary inconsistently across deployment phases, and operational documentation does not clearly describe how to upgrade verifiers. The engineering team needs to improve resistance against offline guessing without locking out users or overloading the login service.

This scenario is common when a legacy system must remain compatible with older platforms, approved cryptographic libraries, or validated cryptographic module requirements. PBKDF2 can be a suitable choice under those constraints, provided operations teams understand its limitations, manage versioned parameters, and plan credential transitions over time.

## 1. Context and Objectives

### 1.1. Hypothetical Context

This case study uses a simulated system with the following characteristics:

- A web application with hundreds of thousands of accounts deployed across multiple servers.
- The database stores password verifiers rather than decryptable passwords.
- Older releases created PBKDF2 verifiers with differing PRFs and iteration counts.
- Some accounts log in frequently; a large cohort has been inactive for a long time.
- The password verification service must meet login SLOs while running in a CPU-constrained environment.
- The organization requires compatibility with approved cryptographic libraries or modules in certain environments.

The numbers, profile names, and figures here illustrate decision-making only. They are not universal security configurations. Implementation teams must apply password policies, cryptographic standards, benchmarks, and resource limits approved for their own environment.

### 1.2. Objectives

The project team agrees on the following objectives:

1. Accurately identify all existing PBKDF2 verifier forms and how each is verified.
2. Establish a current PBKDF2 profile with explicit PRF, iteration count, salt, and output length.
3. Upgrade verifiers upon successful login without knowing or persisting plaintext passwords.
4. Evaluate migrating part or all of the system to Argon2id where platform constraints permit.
5. Protect SLOs, prevent overload when raising KDF cost, and prevent overwriting newer credentials during concurrent requests.
6. Establish policies for inactive accounts, malformed verifiers, and records that can no longer be verified.
7. Collect evidence proving the migration runs accurately, remains traceable, and leaks no secrets.

## 2. How Does PBKDF2 Work?

PBKDF2 is a key derivation function based on a password, salt, PRF, and iteration count. For password storage, its output serves as the password verifier. PBKDF2 is commonly configured with HMAC-SHA-256 or HMAC-SHA-512 as the PRF, depending on policy and library capabilities.

Conceptually:

```text
verifier = PBKDF2(
    password_bytes,
    salt,
    iteration_count,
    prf,
    derived_key_length
)
```

Each iteration increases the computational cost of a password guess. When the verifier database is stolen, an attacker can test candidate passwords offline; a higher iteration count makes each attempt take longer. A unique random salt per credential prevents shared lookup tables and ensures the same password does not yield identical verifiers across different accounts.

PBKDF2 primarily raises CPU cost. It is not designed to be memory-hard like Argon2id or scrypt. Consequently, when an attacker's hardware can execute many computations in parallel, PBKDF2 may be less effective than memory-hard KDFs at driving up guessing costs. This limitation must be factored into architectural decisions.

PBKDF2 is not password encryption. The system neither needs nor should have a decryption function to recover original passwords. At login, the application recomputes PBKDF2 over the submitted password using the stored parameters and salt, then compares the output using an appropriate library's constant-time comparison.

### 2.1. Parameters That Must Be Managed

| Parameter | Meaning | Operational Requirement |
|---|---|---|
| PRF | Pseudorandom function inside PBKDF2, typically HMAC-SHA-256 or HMAC-SHA-512 | Store identifier explicitly; never infer from verifier length |
| Iteration count | Number of work iterations | Select per current standards and benchmarks; bound accepted parser values |
| Salt | Unique random value per credential | Generate via CSPRNG, store alongside verifier, never share |
| Derived key length | Output length | Select per profile and library; specify byte units explicitly |
| Password encoding | How user strings convert to bytes | Stay consistent with history; do not trim or normalize arbitrarily |
| Scheme/version | Format and profile identifier | Used to select the right verifier and upgrade path |

Salt length, iteration count, and derived key length must follow approved standards and policies. Never raise the iteration count merely because a single test server handles the load; measure on production configurations and assess impact on legitimate users.

## 3. Discovering Issues in the Legacy System

The project team begins by inventorying verifier metadata without exporting or attempting to recover passwords. Each record is classified by algorithm, PRF, iteration count, salt length, output length, creating application version, and format validity.

A summary inventory table might look like:

| Hypothetical Verifier Group | Characteristics | Initial Assessment |
|---|---|---|
| Legacy A | PBKDF2-HMAC-SHA-1 with iteration count low by current policy | Needs upgrade upon successful verify or forced reset per risk assessment |
| Legacy B | PBKDF2-HMAC-SHA-256 with legacy iteration count | Can verify under old profile then rehash to current profile |
| Legacy C | PBKDF2-HMAC-SHA-256 with newer parameters | Compare against target profile; rehash only if policy version is behind |
| Legacy D | Missing metadata or invalid format | Look up verified version mapping; if indeterminable, fail safely and route to recovery |
| Legacy E | Truncated verifier or malformed salt/output | Do not attempt verification by guessing parameters; log data error and handle via reset |

Do not inspect the first few characters of a verifier and guess its profile when the format lacks an explicit version. If legacy records omitted PRF or iteration count, the team must locate verified mappings from application releases, historical migrations, or deployment configs. Never infer parameters solely from hash length.

### 3.1. Inventory Questions

- Which libraries and versions has the system used historically?
- Where were the PRF, iteration count, salt length, and output length configured?
- Does each record carry sufficient metadata to verify, or does it depend on application version?
- Did password encoding differ across historical releases?
- Do any accounts use a pepper or supplementary secret? If so, where are key versions managed?
- What is the breakdown of verifiers by profile and login cohort?
- Do backups, replicas, data warehouses, or exports contain legacy verifiers?
- Does the reset workflow have sufficient capacity if a cohort can no longer be verified?

Inventorying should use aggregate queries with least-privilege read access. Reports need not contain salts, verifiers, or direct user identifiers. Cohort codes, record counts, and percentages suffice for planning.

## 4. Selecting the Target PBKDF2 Profile

The team chooses the target profile across four criteria groups: cryptographic requirements, platform compatibility, operability, and verification cost.

### 4.1. PRF

Where policy and libraries permit, PBKDF2-HMAC-SHA-256 or PBKDF2-HMAC-SHA-512 are generally more modern choices than profiles using older PRFs. Changing the PRF yields a different verifier and requires rehashing from the plaintext password after successful verification, or requiring a user reset. You cannot change the PRF by running PBKDF2 over the old verifier.

If the organization is subject to FIPS or specific cryptographic mandates, verify that the algorithm, implementation, and operating mode fall within the approved scope. Merely calling a library whose algorithm name matches does not automatically prove the entire application is running inside a properly configured, validated cryptographic module.

### 4.2. Iteration Count

The iteration count must meet current security baselines and be calibrated via benchmarks on real hardware. The team must measure:

- Verify duration at p50, p95, and p99.
- Throughput under concurrent requests.
- CPU utilization, CPU throttling, and worker wait times.
- Impact on login SLO, timeouts, and error rates.
- Load resilience during peak hours and login floods.

Never benchmark only a single isolated verify call. A profile showing acceptable single-request latency can cause overload when many users log in simultaneously. Configure concurrency limits and admission control aligned with server capacity.

### 4.3. Salt and Output Length

Every newly generated verifier must use a unique random salt from a CSPRNG. Salts do not need to be kept secret, yet they must be stored accurately and never intentionally reused across credentials. Salt and derived key lengths must follow the approved profile; avoid arbitrary variations across components.

### 4.4. Profile Registry

Rather than scattering parameters across multiple config files, the team maintains a versioned registry. Illustrative example:

```yaml
password_profiles:
  legacy_pbkdf2_sha1_v1:
    scheme: pbkdf2
    prf: hmac-sha1
    iterations: <historical-value-from-inventory>
    salt_bytes: <historical-value-from-inventory>
    output_bytes: <historical-value-from-inventory>
    verify_only: true

  current_pbkdf2_sha256_v2:
    scheme: pbkdf2
    prf: hmac-sha256
    iterations: <approved-current-value>
    salt_bytes: <approved-salt-length>
    output_bytes: <approved-output-length>
    verify_only: false
```

Values in angle brackets are intentional placeholders. They must be replaced with inventoried data or approved decisions; never deploy placeholders verbatim to production. The registry must track an owner, change history, approver, and review date.

Legacy profiles are retained for verification only during the transition period. All new account creation or password change paths must use the current profile. The parser must constrain scheme, PRF, iteration count, salt length, and output length to an allowlist so a tampered record cannot force the server into unbounded resource consumption.

## 5. Versioned Verifier Format

Verifiers should carry sufficient metadata for the application to verify without guessing. Reference logical structure:

```json
{
  "scheme": "pbkdf2",
  "scheme_version": 2,
  "prf": "hmac-sha256",
  "iterations": "<approved-current-value>",
  "salt": "<base64-random-salt>",
  "derived_key": "<base64-derived-key>",
  "derived_key_bytes": "<approved-output-length>",
  "password_encoding": "utf-8",
  "policy_version": "password-policy-v2"
}
```

This is an illustrative structure, not a mandatory standard format. In a real system, iteration counts and lengths are bounded integers; Base64 must be strictly validated; and data must reside in columns or formats with a clear schema. Never trust arbitrary JSON strings if the parser does not enforce schema validation.

If compact string storage is needed, use a format defined by the library or organization with explicit algorithm and parameter identifiers. Never build a custom parser by splitting strings on delimiters without validating field count, encoding, bounds, and version.

### 5.1. Parser Bounds

Before executing the KDF, the application must verify:

- Scheme and PRF are in the allowlist.
- Iteration count falls within the supported range for that profile.
- Salt has the correct type and length for the profile.
- Derived key matches the expected length.
- Base64 or encoding is valid and not truncated.
- Metadata version maps to a known profile.
- Password input lies within safe processing and compatibility bounds.

If metadata is invalid, do not run the KDF with arbitrary parameters supplied by the record. Log the error with a standardized code—without logging the verifier or password—and route through the account recovery workflow.

## 6. Verification and Verifier Upgrade Flow

The application must separate two operations: verifying against the stored profile and deciding whether the verifier requires an upgrade. Conceptual logic:

```text
login(username, submitted_password):
    account = lookup_account(username)
    if account is not found:
        perform_bounded_dummy_verification()
        return generic_authentication_failure

    record = parse_verifier_with_strict_limits(account.verifier)
    if record is invalid:
        emit_sanitized_verifier_error()
        return generic_authentication_failure

    password_bytes = encode_using_compatible_policy(submitted_password)
    verified = verify_pbkdf2(
        password_bytes,
        record.salt,
        record.iterations,
        record.prf,
        record.derived_key
    )

    if not verified:
        return generic_authentication_failure

    if record.policy_version is not current_policy_version:
        new_record = hash_with_current_profile(submitted_password)
        compare_and_swap_verifier(account.id, record.version, new_record)

    continue_session_and_mfa_flow()
```

This pseudocode describes the execution sequence. Production implementations must use the approved library's verify API, library constant-time comparison, fail-safe error handling, and keep password bytes in memory for the shortest possible lifetime.

### 6.1. Rehash Only After Successful Verification

Never rehash from a failed login attempt. A user proves knowledge of the password only when the legacy verifier succeeds. At that point, the application can use the submitted password in the request to compute a new verifier under the target profile.

Never persist plaintext passwords in databases, queues, events, caches, or background jobs for deferred migration. You cannot upgrade an old PBKDF2 verifier by feeding the verifier itself as the password input to a new PBKDF2 call; doing so verifies a string different from what the user enters and creates a broken credential layer.

### 6.2. Atomic Updates and Race Conditions

A user might change or reset their password concurrently with a login request performing a rehash. If the older login request writes its new verifier after the reset has committed, the fresh credential could be overwritten. Updates must therefore be conditional on the credential version or prior verifier value.

Illustrative SQL for optimistic locking:

```sql
UPDATE account_credentials
SET verifier = :new_verifier,
    policy_version = :new_policy_version,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :observed_credential_version;
```

If the updated row count is 0, the credential changed after the request read it. Do not retry with an unconditional overwrite. Reload the current state per the appropriate authentication flow, discard the stale rehash, and emit a sanitized conflict metric.

### 6.3. Avoid Uncontrolled Latency Spikes

Rehashing means a single login may execute a verify under the old profile followed by a hash generation under the new profile. The team must measure both steps, cap concurrency, and monitor p95/p99 latency. Roll out by cohort or ramp up the new profile gradually to avoid sudden concurrent load spikes.

## 7. Deciding Between Keeping PBKDF2 or Migrating to Argon2id

The project team does not assume every legacy system must switch algorithms immediately. The decision depends on compliance mandates, platform support, operational readiness, and threat model.

| Condition | Potentially Appropriate Approach | Points to Verify |
|---|---|---|
| System must use a validated cryptographic module or mandated profile | Retain PBKDF2 with an approved PRF and iteration count | Exact module, version, mode, and deployment config |
| Platform supports Argon2id with no prohibitive constraints | Plan a phased migration to Argon2id | RAM/CPU benchmarks, libraries, operations, and compatibility |
| Multiple legacy PBKDF2 profiles exist | Verify using known legacy profiles then rehash to target policy | Historical mappings, parser bounds, and race protection |
| Legacy profile cannot be determined | Use a verified recovery or reset workflow | Never guess parameters or accept verifiers of unknown origin |
| Long-term dormant accounts | Keep in a controlled legacy cohort or require reset based on risk | Lifetime, account value, and security requirements |

Argon2id is generally preferred for new systems when feasible because of its memory-hard properties. PBKDF2 remains a valid choice in environments with specific compatibility or cryptographic mandates. When using PBKDF2, compensate with a strong approved profile, rate limiting, database protection, monitoring, and periodic review schedules.

## 8. Phased Migration Plan

The team chooses gradual migration upon successful login. The process is divided into stages so progress can be measured and halted if problems arise.

### Phase 0 — Preparation

- Complete the inventory of profiles and verifier cohorts.
- Confirm libraries and versions can verify all retained legacy profiles.
- Select the target profile and benchmark in a production-like environment.
- Define parser bounds, timeouts, concurrency limits, and rate limits.
- Design metrics, dashboards, alerts, and migration progress tracking.
- Define forced-reset criteria for unverifiable or unacceptable verifiers.
- Test rollback and cross-version application compatibility.

### Phase 1 — Read Old Profiles, Write Only the New Profile

Deploy application code capable of reading all verified profiles while all new registrations, password changes, and resets create verifiers under the target profile. There is no need to rehash all old accounts in this first stage.

This halts growth of legacy verifiers and validates the new parser on new credential writes. Track verification errors by scheme/profile version without placing account IDs in metric labels.

### Phase 2 — Rehash-on-Login for a Small Cohort

Enable rehashing after successful verification for a limited cohort. Inspect attempts, commits, conflicts, errors, and latency. Confirm concurrent password change/reset requests are not overwritten.

If error rates rise abnormally, halt the rollout. Pausing rehash must not break verification of existing legacy verifiers. Legacy profiles must remain supported throughout the approved transition window.

### Phase 3 — Controlled Expansion

Expand by cohort as metrics stabilize. Evaluate low-frequency login accounts, privileged accounts, and accounts with risk history. Never rely on successful rehash counts alone to declare migration complete when the denominator is unclear.

Define a clear baseline—for instance, the number of valid credentials at migration start. Track separately:

- Total verifiers in the initial cohort.
- Verifiers successfully upgraded.
- Remaining legacy verifiers.
- Credentials reset or disabled.
- Closed or out-of-scope accounts.
- Unclassifiable records or data errors.

### Phase 4 — Handling Inactive Accounts

Rehash-on-login cannot upgrade accounts that never log in. The team must define transition deadlines and policies for dormant accounts. Depending on risk, legacy profiles may remain supported within bounded scope, require a reset upon next login, or trigger forced resets for high-risk cohorts.

Never automatically generate new verifiers from old data without the plaintext password. Resets must verify account control via a registered recovery channel, single-use tokens, reasonable expiration windows, and security notifications.

### Phase 5 — Decommissioning Legacy Profiles

Decommission a legacy profile only when:

- No valid credentials depend on it, or explicit disposition decisions exist for every remaining cohort.
- Evidence exists for the baseline and coverage, including dormant accounts and exceptions.
- All production application versions support the target profile.
- The rollback window and pending investigations are resolved.
- Security and business owners have signed off.

After decommissioning, the parser must reject the legacy profile per policy and emit aggregate metrics to detect leftover records or stale clients. Never purge metadata or audit evidence needed for investigations and compliance.

## 9. Rollback and Version Compatibility

Rolling back a password hashing migration is more complex than reverting a UI flag. If a new release has already written verifiers in a profile that an older binary cannot parse, rolling back the binary can lock users out.

Therefore, deployment ordering should prioritize read capability before write capability:

1. Deploy a version able to read both legacy and target profiles while still writing the legacy profile.
2. Confirm all production nodes run the compatible version.
3. Enable target-profile verifier creation for registration, changes, and resets.
4. Enable rehash-on-login by cohort afterward.
5. Remove legacy-profile read support only after cohorts and rollback windows are closed.

If rollback is required, stop new-profile creation or rehash via prepared feature flags. Retain a binary capable of reading every profile already written. Never lower iteration counts by mutating database metadata, never downgrade new verifiers into legacy profiles, and never overwrite credentials to force compatibility.

## 10. Risks to Control

| Risk | Impact | Control |
|---|---|---|
| Iteration count too low | Cheaper offline guessing | Profile registry, policy baseline, and periodic reviews |
| Iteration count raised too high | Higher login latency and CPU usage, potential DoS | Benchmarks, concurrency limits, queue bounds, and cohort rollout |
| Inconsistent PRF or encoding | Legitimate users fail verification | Explicit version storage, compatibility fixtures, and historical data tests |
| Reused salt | Weakens defense against shared lookup tables | CSPRNG and salt uniqueness tests |
| Unbounded parser parameters | Attackers can force heavy server computation | Scheme allowlist and parameter bounds before running KDF |
| Rehash overwrites fresh reset | Users may be reverted to an old password | Optimistic locking/CAS on credential version |
| Batch rehash requiring plaintext | Creates extra secret stores and leak surface | Rehash-on-login or identity-verified reset |
| Disabling old profile too early | Unintended lockout of dormant accounts | Cohort baseline, dormant policy, and approvals |
| Retaining PBKDF2 when constraints no longer apply | Misses memory-hard benefits of modern KDFs | Periodically evaluate migrating to Argon2id |
| Logs containing passwords or verifiers | Creates new credential leak source | Redaction across apps, proxies, APM, tracing, and support tools |

## 11. Testing Before and During Migration

Testing must use dummy passwords and synthetic verifier fixtures. Never use production credentials or ask employees to supply personal passwords.

| Category | Test Case | Expected Result |
|---|---|---|
| PBKDF2 verify | Correct password across every supported legacy profile | Verifies successfully under the matching profile |
| PBKDF2 verify | Wrong password | Verification fails without disclosing account info |
| PRF | HMAC-SHA-1 and HMAC-SHA-256 from historical fixtures | Selects exact PRF from known metadata |
| Salt | Two credentials with same password but distinct salts | Different verifiers produced |
| Parser | Negative, excessive, or mistyped iteration count | Rejected before executing KDF |
| Parser | Missing salt/output or invalid Base64 | Safely rejected and sanitized event emitted |
| Encoding | Unicode, leading/trailing spaces, and non-ASCII characters | Consistent behavior matching historical policy |
| Migration | Legacy verification succeeds | Creates new verifier under target profile |
| Migration | Verification fails | Does not rehash and writes no new verifier |
| Race | Password reset occurs concurrently with rehash | Stale rehash does not overwrite newer credential |
| Rollout | Old and new binaries co-exist during compatibility phase | Never writes a profile unreadable by peer nodes |
| Dormant | Account does not log in during migration | Handled per dormant/reset policy |
| Load | Many concurrent verifications | Latency, CPU, and queue remain within approved limits |
| Privacy | Scan logs, traces, metrics, and tickets | No passwords, salts, verifiers, or out-of-scope secrets |
| Recovery | Corrupted verifier incapable of verification | Routed to verified reset without guessing profile |

Beyond functional testing, benchmark on the exact runtime, hardware, CPU limits, and container setup of production. Reports must include sample sizes, warm-up, percentiles, concurrency, CPU, memory, and library version. Never approve a profile based on a single average number.

## 12. Monitoring and Progress Reporting

Operations teams must monitor both login health and verifier upgrade progress.

### 12.1. Suggested Metrics

| Metric | Purpose |
|---|---|
| `password_verify_total{profile,outcome}` | Verification count by profile and aggregated outcome |
| `password_verify_duration_seconds{profile}` | PBKDF2 verification duration by profile |
| `password_rehash_total{source,target,outcome}` | Rehash count from old profile to target profile |
| `password_legacy_verifier_count{profile}` | Remaining legacy verifiers in inventory snapshot |
| `password_rehash_conflict_total` | Rehash update failures due to credential version change |
| `password_verify_queue_depth` | Requests waiting for verification workers |
| `password_reset_total{reason}` | Reset count by standardized reason code |

These names are examples. Metric labels must not contain usernames, emails, account IDs, passwords, salts, verifiers, or tokens. Inventory figures should cite snapshot timestamps and fixed cohort definitions to avoid distorted coverage reporting as accounts are created, closed, or deleted during migration.

### 12.2. Migration Reporting

A periodic report should answer:

- Total credentials in the baseline cohort.
- How many verifiers were already on the target profile at start.
- How many legacy verifiers upgraded successfully.
- How many accounts remain legacy with recent login activity.
- How many accounts are dormant, reset, closed, or excluded for approved reasons.
- Verification error rates, rehash conflicts, and parser error rates.
- Impact on latency, throughput, CPU, RAM, and login SLOs.
- Decision to continue, pause, require resets, or adjust rollout pacing.

Never report "100% migrated" without clearly defining the denominator and exceptions. An account excluded from scope requires a reason code and approval record rather than being silently dropped from the denominator.

## 13. Decision Scenarios in the Case Study

The project team uncovers three findings during preparation:

**Finding A: Many active accounts remain on the legacy PBKDF2-HMAC-SHA-1 profile.** The team keeps verification for the old profile for a bounded window while all new creations and password changes use the current profile. Upon successful verification, the application rehashes to the target profile if required by policy version.

**Finding B: Some records lack iteration count metadata.** The team does not guess parameters from output length. They consult verified application-version mappings. Unmappable records are routed to an identity-verified reset flow.

**Finding C: A cohort has not logged in for years.** Rehash-on-login cannot reach this cohort. Business and security owners assess account value, risk, and retention mandates, then decide on legacy expiration, reset-on-next-login, or forced resets for high-risk groups.

After canary deployment, the team detects rising p99 login latency caused by verifying the legacy profile and hashing the new profile within the same request. They slow cohort expansion, inspect worker concurrency and capacity, and resume only when SLOs and resource budgets meet approved criteria. They do not weaken the target profile simply to mask capacity issues.

Once migration stabilizes, the team confirms all nodes read the new profile, reconciles the baseline cohort, and dispositions remaining accounts. Only after sign-off do they decommission the legacy profile. The final report preserves exception counts and reasons rather than stripping difficult records from statistics.

## 14. Evidence to Retain

Migration records can include:

- Aggregated inventory of profiles, PRFs, iteration counts, and cohorts at baseline.
- Target profile decision, policy version, and approver.
- Benchmark and capacity assessment results on production-like infrastructure.
- Deployed library, application, and parser versions.
- Rollout plan, feature flags, canary results, rollback criteria, and change logs.
- Metrics over time for rehashes, legacy backlog, errors, conflicts, and login SLOs.
- Test results for race conditions, encoding, parser bounds, and log redaction.
- Pseudonymized exception list, reason codes, owners, and disposition decisions.
- Legacy profile decommission record and confirmation that production nodes no longer depend on it.

Evidence must capture source, collection timestamp, environment, owner, and policy version ID. Never store passwords, full verifiers, salts, peppers, or reset tokens inside evidence packages. When investigating a specific account is necessary, only authorized personnel may access source systems under audited procedures.

## 15. Operational Checklist

- [ ] Inventoried all historical PBKDF2 profiles and application-version mappings.
- [ ] Approved PRF, iteration count, salt length, and output length for the target profile.
- [ ] Verified compliance requirements and cryptographic modules for the exact environment.
- [ ] New salts generated via CSPRNG and unique per verifier.
- [ ] Password encoding compatible with historical data and tested with fixtures.
- [ ] Parser bounds scheme, PRF, and all parameters before executing KDF.
- [ ] Legacy profiles used for verification only within the approved transition window.
- [ ] Registrations, password changes, and resets always write the target profile.
- [ ] Rehashing occurs only after successful verification with no plaintext stored in background jobs.
- [ ] Verifier updates enforce CAS/optimistic locking to avoid overwriting resets or password changes.
- [ ] Benchmarks cover concurrency, p95/p99, CPU, RAM, queues, and SLOs.
- [ ] Rollout includes canary, stop thresholds, rollback plan, and version compatibility.
- [ ] Clear policies defined for dormant accounts and malformed verifiers.
- [ ] Migration metrics use consistent baselines and denominators without sensitive data.
- [ ] Evidence retained for approvals, deployments, tests, exceptions, and legacy decommissioning.
- [ ] Periodically evaluated migrating to Argon2id where constraints allow.

## 16. Self-Assessment Questions

1. Why does PBKDF2 require a unique salt for each credential?
2. How does the iteration count affect guessing cost and login latency?
3. Why can't a PBKDF2 cost be compared directly to a bcrypt or Argon2id cost?
4. When the PRF changes, why is the plaintext password from a successful login or reset needed to generate a new verifier?
5. Why can't you batch-rehash purely from existing verifiers?
6. If a verifier lacks an iteration count, why shouldn't you guess the value from output length?
7. Under what scenario can rehash-on-login overwrite a password reset, and how does CAS prevent it?
8. Why does PBKDF2 lack the memory-hard properties of Argon2id?
9. When might an organization need to retain PBKDF2 for compatibility or compliance reasons?
10. What evidence is required before decommissioning a legacy profile?

Learners should answer by referencing real system login and migration flows using only authorized information. Whenever a profile or disposition authority cannot be determined, stop safely and escalate instead of guessing.
