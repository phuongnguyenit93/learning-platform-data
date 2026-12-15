# Password KDF Parameter Management: Standardization, Change, and Safe Operations

## 1. Why Manage the Parameter Lifecycle?

Password KDFs are designed to make each password verification intentionally resource-intensive. Parameters determine the CPU, RAM, and time cost of that process. When parameters are too low, stolen verifiers are easier to guess offline. When parameters are too high, logins can become slow, workers can run out of RAM, or the endpoint can become a denial-of-service target.

Parameters must therefore be managed throughout their lifecycle: defining profiles, assessing security and capacity, approving, deploying, monitoring, upgrading, maintaining compatibility, and retiring old profiles. Incrementing a number in configuration without considering these steps can disrupt logins or produce unverifiable verifiers.

The lesson **"Parameter Management"** belongs to the **Lifecycle Operations** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on how to store and verify passwords securely against **offline guessing** threats, while distinguishing password hashing from general-purpose encryption. This content focuses on governing KDF profiles in a live operating system.

> **Principle:** Every verifier must self-describe enough algorithm and parameter details to be verifiable; every accepted parameter must fall within an approved policy; the profile used to create new verifiers must be explicitly versioned and safely deployable.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish algorithms, parameters, profiles, and policy versions.
2. Identify parameters with different semantics across Argon2id, bcrypt, scrypt, and PBKDF2.
3. Design profiles with security floors, performance budgets, and parser bounds.
4. Manage immutable profiles, versioning, and compatibility.
5. Establish processes for evaluating, approving, and rolling out changes.
6. Upgrade verifiers via rehash-on-login and handle race conditions.
7. Maintain time-bounded legacy verification and safely retire old profiles.
8. Design rollbacks that do not create weaker new verifiers.
9. Monitor config drift, capacity, latency, and migration progress.
10. Collect operational evidence and handle parameter-related incidents.

## 2. Terminology: Algorithm, Parameter, and Profile

The concepts below need consistent definitions across security, development, SRE, and audit teams.

| Concept | Meaning | Example |
| --- | --- | --- |
| KDF | Key/password derivation function | Argon2id, bcrypt, scrypt, PBKDF2 |
| Parameter | Value controlling KDF behavior/cost | memory, iterations, cost, parallelism |
| Verifier format | How algorithm, parameters, salt, and result are stored | PHC string or modular crypt format |
| Profile | Approved configuration set for creating verifiers | password-standard-v5 |
| Profile version | Immutable version of a profile | standard-v5.1 |
| Security floor | Minimum level permitted for acceptance during verification | Time-bounded legacy profile |
| Current profile | Profile used to create new verifiers at the present time | standard-v5.1 |
| Legacy profile | Old profile still permitted for verification during transition | bcrypt-legacy-v2 |
| Parameter bounds | Valid min/max so the parser does not accept arbitrary cost | memory/time range |
| Crypto agility | Ability to change KDF/profile without losing ability to verify old credentials | verify legacy, rehash after MATCH |

Do not conflate a profile with an algorithm. Two verifiers both using Argon2id can still differ in version, memory cost, time cost, parallelism, output length, or salt. Conversely, a system may simultaneously verify multiple KDFs during migration while creating new verifiers only under one current profile.

### 2.1. Distinguishing creation parameters from verification parameters

- **Write policy:** defines the single profile or set of profiles allowed to create new verifiers.
- **Verify policy:** defines the legacy profiles/formats allowed to be read during the transition window.
- **Parser policy:** bounds structure, length, and parameter values before executing the KDF.
- **Migration policy:** defines when verifiers are upgraded and when legacy profiles are retired.

A system may temporarily have multiple verify profiles, but clients must never be allowed to choose the profile during registration or password reset.

## 3. Parameter Management Lifecycle

Parameter management is a process with inputs, approvals, releases, and exit criteria.

```mermaid
flowchart TD
    A["Define policy and threat model"] --> B["Select candidate KDF/profile"]
    B --> C["Benchmark and capacity assessment"]
    C --> D["Security review and approval"]
    D --> E["Freeze profile version"]
    E --> F["Canary / staged rollout"]
    F --> G["Monitor latency, errors, and load"]
    G --> H{"Criteria met?"}
    H -- "Yes" --> I["Set as current profile"]
    H -- "No" --> J["Halt rollout / rollback application"]
    I --> K["Rehash legacy after successful login"]
    K --> L["Track cohorts and exceptions"]
    L --> M["Retire legacy profile"]
    M --> N["Periodic review / create next version"]
    N --> A
```

Each change requires a record with an owner and reviewer. Never silently modify an active profile at runtime, as it will be difficult to determine which configuration created which verifier.

## 4. Constraints That Must Be Balanced

A password KDF profile must simultaneously satisfy the following groups of goals:

| Area | Question |
| --- | --- |
| Offline guessing resistance | Is the cost per candidate high enough under current policy? |
| Capacity | How many concurrent verifications can run without exhausting RAM/CPU? |
| Login SLO | Are p95/p99 verify latencies within budget? |
| Availability | Are KDF queues, timeouts, and backpressure under control? |
| Compatibility | Can old verifiers continue to be verified during the transition period? |
| Abuse resistance | Do parser and request admission block malicious costs? |
| Maintainability | Can profiles be inventoried, tested, and changed in a controlled manner? |
| Recovery | Can the application be rolled back while still verifying newly created verifiers? |

Do not optimize solely for average latency. A profile must be evaluated across p95/p99, concurrency, peak memory, queueing, error rate, and impact on services sharing resources.

## 5. Parameters by Algorithm

Parameters have different meanings and units. Do not directly compare cost numbers across KDFs.

### 5.1. Argon2id

Common fields:

- **Variant:** select Argon2id per password storage policy.
- **Version:** algorithm version supported by the library and recorded in the verifier.
- **Memory cost (m):** amount of memory used, usually expressed in KiB in common formats.
- **Time cost (t):** number of passes/iterations over the memory region.
- **Parallelism (p):** number of configured lanes/parallelism.
- **Output length:** length of the derived output.
- **Salt:** unique random value per verifier.

Increasing memory or time typically increases verification cost; parallelism affects CPU usage and concurrent resource consumption. Actual impact depends on the library, hardware, and concurrency. Never infer latency from a single parameter alone.

The verifier must preserve the version and required parameters so the library can re-verify later. The parser must validate the profile and bounds before allocating memory.

### 5.2. bcrypt

Common fields:

- **Cost:** exponent controlling the number of computation rounds; cost grows exponentially as cost increases.
- **Prefix/version:** identifies the format/implementation variant.
- **Salt:** encoded within the modular crypt string.
- **Output:** result in bcrypt format.

bcrypt has a traditional input limit of roughly 72 bytes. Some libraries reject long inputs, while others may truncate or have distinct semantics. When managing profiles, explicitly document the behavior of the implementation in use. Do not change normalization, encoding, or truncation during migration without a compatibility plan.

### 5.3. scrypt

Common fields:

- **N:** cost parameter controlling work size; usually required to be a power of two greater than one per specification/implementation.
- **r:** block size parameter.
- **p:** parallelization parameter.
- **maxmem:** memory limit the implementation is allowed to use.
- **Output length** and salt.

The baseline memory estimate is typically proportional to `128 × N × r` bytes, excluding overhead, additional buffers, and implementation costs. Use this estimate to screen candidate profiles, then measure on the actual runtime. The parser must check for overflow, maxmem limits, and N/r/p combinations before running the KDF.

### 5.4. PBKDF2

Common fields:

- **PRF:** pseudorandom function, usually HMAC with a policy-approved hash.
- **Iterations:** iteration count.
- **Salt:** unique random salt.
- **Derived key length:** length of the derived output.

Iteration count affects workload linearly in standard implementations. You must specify the PRF and output length; recording only "PBKDF2" is insufficient to re-verify.

### 5.5. Parameter Checklist Table

| KDF | Parameters to record | Common configuration risks |
| --- | --- | --- |
| Argon2id | version, m, t, p, output length, salt | Unexpectedly high RAM, unsuitable p, parser allocating before validation |
| bcrypt | prefix/version, cost, input semantics | Low cost, cost bump causing high latency, unintended password truncation |
| scrypt | N, r, p, maxmem, output length, salt | Memory explosion, integer overflow, mismatched maxmem |
| PBKDF2 | PRF, iterations, output length, salt | Low iterations, unapproved PRF, format missing metadata |

Specific values must be taken from approved security standards and benchmarks for the system. This lesson does not prescribe a single universal number for all environments.

## 6. Salt, Pepper, and Data Outside the Cost Profile

Salt and pepper serve different roles:

- Salt is a random, public, independent value per verifier; it is typically stored alongside the verifier.
- Pepper is an optional additional secret depending on the architecture; it must be managed separately from the verifier database.

Salt does not replace the work factor. Pepper does not replace salt or the KDF. Never make salt or pepper a client-controllable parameter.

If pepper is versioned, verifier metadata or credential records should store only a **key reference/version**, not key material. Rotation requires a separate policy: verify with allowed key versions, rehash after MATCH when possible, and revoke old keys according to migration conditions. If an old key is lost or compromised, reset/rotation decisions must follow the incident plan.

## 7. Designing a Standard Profile

A profile must be a named configuration with version, owner, status, and applicability scope. Avoid configurations scattered in source code, uninventoried environment variables, or differing defaults across services.

### 7.1. Reference profile structure

```yaml
profile:
  id: password-standard
  version: "5.1"
  status: approved
  owner: identity-security
  approved_by: security-architecture
  effective_from: "2026-01-01"
  review_date: "2026-07-01"
  algorithm: argon2id
  library:
    name: approved-library
    version: pinned-version
  parameters:
    memory_cost_kib: "<approved-value>"
    time_cost: "<approved-value>"
    parallelism: "<approved-value>"
    output_length: "<approved-value>"
  salt:
    source: library-csprng
    unique_per_verifier: true
  bounds:
    max_verifier_length: "<approved-bound>"
    min_memory_cost_kib: "<approved-floor>"
    max_memory_cost_kib: "<approved-ceiling>"
    max_time_cost: "<approved-ceiling>"
    max_parallelism: "<approved-ceiling>"
  runtime:
    max_concurrent_verifications: "<capacity-derived-limit>"
    queue_limit: "<capacity-derived-limit>"
    timeout_ms: "<approved-budget>"
  migration:
    verify_legacy_profiles: ["bcrypt-legacy-v2", "pbkdf2-legacy-v1"]
    rehash_after_success: true
    legacy_retirement_target: "<approved-date>"
```

This is an illustrative schema with placeholders. Before deployment, replace placeholders with measured, approved values stored in the profile registry. Do not copy this example into production configuration while skipping benchmarking and review.

### 7.2. Mandatory fields in the registry

- Immutable profile ID and version;
- KDF, variant/version, and parameters;
- Pinned library/package version;
- Salt/input encoding semantics;
- Bounds for the parser;
- Capacity assumptions and timeout;
- Current/legacy status;
- Owner, approver, and effective date;
- Evidence links to benchmarks, tests, and change records;
- Next review date and retirement conditions.

### 7.3. Do not mutate released versions

If profile v5.1 has been deployed, do not modify parameters inside v5.1. Create v5.2 with a new change record. This allows tracing which phase created a verifier, comparing cohorts, and reconstructing decisions.

## 8. Security Floor, Target, and Legacy Allowance

A policy may define three tiers:

1. **Target profile:** recommended configuration for creating new verifiers.
2. **Minimum accepted profile:** lowest level temporarily accepted when verifying legacy records, with risk approval.
3. **Rejected profile:** format/algorithm/cost no longer permitted for verification.

Do not turn the minimum accepted tier into the default for new verifiers. Legacy allowances must have an owner, cohort, compensating controls, and an expiry/review date.

### 8.1. Profile states

| State | Creates new verifiers? | Verifies? | Conditions |
| --- | --- | --- | --- |
| Draft | No | No | Under design/evaluation |
| Candidate | Test only | Test only | Benchmarks and review incomplete |
| Approved/current | Yes | Yes | Approved and deployed |
| Legacy/verify-only | No | Limited | Has migration plan and expiry |
| Deprecated | No | By exception only | Must retire by deadline |
| Rejected/blocked | No | No | Unacceptable risk |

State must be enforced on both the verifier creation code path and the verification code path.

## 9. Bounded Parsing and Protection Against Malicious Parameters

Verifiers typically contain parameters. If a record is tampered with or a format originates from an untrusted source, the parser could receive an enormous cost and exhaust the auth service's resources.

### 9.1. Safe processing order

1. Limit verifier string length before parsing;
2. Parse structure using a supported library/format parser;
3. Allowlist algorithm, variant, and version;
4. Check parameter ranges and combinations;
5. Verify memory/CPU bounds can be computed safely;
6. Select pepper/key version from an allowlist if applicable;
7. Only then allocate resources and run the KDF;
8. Classify parse errors separately from password mismatches.

### 9.2. Do not trust parameters just because they are in the database

The database can be altered by application bugs, bad migrations, insiders, or attackers. The parser must treat the verifier as input requiring validation. Never run the KDF first and only afterward discover that the cost exceeded bounds.

### 9.3. Overflow and combination checks

For scrypt, memory calculations can overflow if parameters are multiplied without checks. For Argon2id, validate memory/time/parallelism and implementation allocation limits. For bcrypt, cap maximum cost before verification. For PBKDF2, cap iterations and output length.

Bounds must come from approved profiles and capacity analysis. A parser should not automatically lower the cost of an out-of-bounds verifier just to "try logging in"; it must fail closed, log an event, and route it to remediation/legacy review.

### 9.4. Validator pseudocode example

```python
def validate_verifier(parsed, policy):
    if parsed.algorithm not in policy.allowed_algorithms:
        raise UnsupportedVerifier()

    profile = policy.profile_for(parsed.algorithm, parsed.version)
    if profile is None:
        raise UnsupportedVerifier()

    if not profile.accepts_parameters(parsed.parameters):
        raise VerifierParametersOutOfBounds()

    if not profile.accepts_salt_length(len(parsed.salt)):
        raise InvalidVerifier()

    if not profile.accepts_output_length(parsed.output_length):
        raise InvalidVerifier()

    return profile
```

The pseudocode only illustrates validation order. In implementation, use the approved library's parser and API; do not write custom cryptographic format parsers without clear justification and specialist review.

## 10. Process for Selecting or Upgrading Parameters

Profile changes should start from security goals and operational data.

### 10.1. Identify the driver

Examples:

- Policy requires raising the security floor;
- Library/algorithm has an advisory or deprecation;
- Hardware changes make the current profile too light;
- Login latency or KDF memory affects SLOs;
- Legacy verifiers need to be retired;
- Pepper/key rotation requires a new version;
- Parser bounds need fixing after a security review.

### 10.2. Collect baseline

Record the current profile, verifier distribution, traffic, verify p50/p95/p99, CPU/RAM, concurrency, queue, timeouts, and error rates. Take a timestamped snapshot for before/after comparison.

### 10.3. Evaluate candidates

Run benchmarks on hardware, runtime, and concurrency close to production. Compare profiles permitted by security; never lower the security floor just to achieve appealing latency. Measure hashing, verification, full login, peak memory, and overload behavior.

### 10.4. Define acceptance criteria

Criteria should include:

- KDF/parameters comply with policy;
- Parser bounds are tested;
- Login SLOs are still met under target load;
- Memory budget suffices for concurrency;
- Errors/timeouts do not increase beyond threshold;
- Legacy verifiers remain verifiable;
- Rehash does not overwrite recent password resets;
- Application rollback has been tested;
- Monitoring and alerts are in place.

### 10.5. Record the decision

Store benchmark reports, threat assessment, capacity model, approval, profile version, rollout plan, and test evidence. If a candidate is rejected, record the reason to avoid repeating the evaluation.

## 11. Change Request and Approval

A KDF change can affect all users. The change request must provide enough detail for security reviewers and service owners to evaluate.

### 11.1. Change request contents

| Field | Content |
| --- | --- |
| Change ID | Ticket/change identifier |
| Current profile | Currently deployed ID/version |
| Proposed profile | New ID/version |
| Reason | Threat, policy, library, or capacity |
| Scope | Service, region, tenant, account cohort |
| Security impact | Offline guessing resistance, compatibility, downgrade |
| Performance impact | p95/p99, CPU, RAM, queue, throughput |
| Data impact | Verifier format, pepper version, database migration |
| Rollout | Canary, percentage, gates, and duration |
| Rollback | App version, verify compatibility, and stop conditions |
| Test evidence | Unit, integration, load, migration, fault injection |
| Approvers | Security, service owner, SRE/change authority |
| Expiry/review | Review date or end of legacy allowance |

### 11.2. Separation of duties

The proposer should not self-approve high-risk changes. Depending on scale, security architecture approves the security floor, the service owner approves behavior, SRE approves capacity, and the change authority approves deployment timing.

### 11.3. Emergency change

If an emergency change is required due to a vulnerability or compromise, document the reason, scope, approvers per the emergency process, and post-implementation review. An emergency is not a reason to skip compatibility testing or skip recording the profile version.

## 12. Phased Rollout of a New Profile

Do not shift all traffic at once without understanding the impact. A typical rollout:

1. **Offline validation:** test profile, parser bounds, compatibility, and capacity.
2. **Pre-production:** run synthetic accounts and load/fault tests.
3. **Canary:** deploy to a limited group of instances or cohort.
4. **Observe:** monitor latency, memory, errors, queue, and login success.
5. **Expand:** increase scope according to approved gates.
6. **Make current:** designate the new profile for enrollment/reset/rehash.
7. **Migrate:** rehash legacy records upon password MATCH.
8. **Retire:** stop verifying old profiles once criteria are met.

### 12.1. Prevent instances from creating verifiers under unintended profiles

During a rolling deployment, old and new instances may serve requests concurrently. Ensure:

- Each instance has an explicitly recorded profile version;
- Only authorized instances create verifiers with the new profile;
- All instances can verify all existing profiles;
- Rollout gates verify image/config versions;
- Differing environment variables cannot create uninventoried profiles.

### 12.2. Feature flags and kill switches

Feature flags can control rollout by cohort, but should not let operators enter arbitrary costs. Flags must only point to an approved profile ID. A kill switch stops creating new verifiers under the candidate profile; it does not arbitrarily lower the security floor.

## 13. Runtime Configuration and Config Drift

The profile in the repository is not guaranteed to be the profile running in production. Compare desired state against deployed state.

### 13.1. Authoritative configuration source

Clearly define the authoritative source:

- Profile registry/versioned config;
- Build artifact or signed deployment manifest;
- Runtime environment/secret reference;
- Approved feature flag;
- Database verifier metadata.

Do not allow multiple sources to override each other without clear precedence.

### 13.2. Drift to detect

- Service running an old profile version;
- One region using different parameters;
- One pod picking up a different default due to a missing environment variable;
- Image containing an incorrect KDF library version;
- Parser bounds out of sync with approved profiles;
- Feature flag enabled outside the rollout plan;
- Profile modified at runtime;
- Verify-only profile accidentally used to create new verifiers.

### 13.3. Drift detection

Periodically compare each instance's profile ID/version, library version, and deployment digest against the registry. Alert when:

- A profile does not exist in the registry;
- An instance runs a revoked profile;
- Write profile differs from current approved;
- Parameter hash/config digest mismatches;
- An instance fails to report its profile version.

Do not include secrets or full verifiers in drift reports. Record profile ID, config digest, and instance identity.

## 14. Verify Flow and Profile Selection

During verification, the application reads the stored verifier and identifies the corresponding profile. Clients must not send algorithms/costs to control the server.

### 14.1. Verification flow

1. Receive password over a protected channel;
2. Look up the credential record or execute a dummy path per anti-enumeration design;
3. Parse the verifier with bounds checking;
4. Identify algorithm/version/parameters from the verifier;
5. Check that the profile is in the verify allowlist;
6. Retrieve pepper version per policy if applicable;
7. Execute verification;
8. If MISMATCH, reject and do not rehash;
9. If MATCH and the profile needs upgrading, generate a new verifier using the current profile;
10. Perform conditional update to avoid overwriting concurrent credential changes.

### 14.2. Outcome classification

Separate the cases:

- MATCH;
- MISMATCH;
- INVALID_VERIFIER;
- UNSUPPORTED_PROFILE;
- PARAMETER_OUT_OF_BOUNDS;
- PEPPER_UNAVAILABLE;
- KDF_RUNTIME_ERROR.

Do not convert parse, KMS, or runtime errors into MISMATCH. Public responses may stay neutral, but internal telemetry must distinguish them for proper handling.

## 15. Rehash-on-Login and State Transitions

When a new policy has higher cost or a new algorithm, the system does not need the plaintext passwords of all accounts. After the user provides their password and the old verifier returns MATCH, the application can generate a new verifier under the current profile.

### 15.1. State transitions

```mermaid
stateDiagram-v2
    [*] --> Current
    [*] --> Legacy
    Legacy --> Verifying: login attempt
    Current --> Verifying: login attempt
    Verifying --> RehashPending: MATCH and upgrade required
    Verifying --> Authenticated: MATCH and current
    Verifying --> Rejected: MISMATCH
    Verifying --> Error: parser/KMS/KDF error
    RehashPending --> Authenticated: conditional write succeeds
    RehashPending --> Conflict: credential changed concurrently
    RehashPending --> Authenticated: write deferred under policy
    Conflict --> Verifying: reload latest verifier
    Authenticated --> [*]
    Rejected --> [*]
    Error --> [*]
```

This is a simplified state model. Session/token issuance and verifier updates must adhere to the application's transaction/consistency model.

### 15.2. Rehash conditions

Rehashing only occurs when:

- Password verification returned MATCH;
- Verifier was parsed and accepted;
- Current profile is approved;
- Pepper/key dependency is available;
- Account credential was not changed during verification;
- Capacity budget for rehash is assured.

Do not rehash after a mismatch. Do not run rehash on a password candidate when the verifier is malformed or KMS is unavailable.

### 15.3. Pseudocode example

```python
def authenticate(account, candidate, policy):
    stored = credential_store.load(account.id)
    parsed = parse_and_validate(stored.verifier, policy)

    if not verify(parsed, candidate):
        record_outcome("mismatch")
        return reject_login()

    if not policy.needs_upgrade(parsed.profile_id):
        record_outcome("match_current")
        return issue_session(account, credential_version=stored.version)

    replacement = hash_with_profile(
        candidate,
        policy.current_profile,
        pepper_version=policy.current_pepper_version,
    )

    updated = credential_store.compare_and_swap(
        account_id=account.id,
        expected_credential_version=stored.version,
        new_verifier=replacement,
    )

    if updated:
        record_outcome("rehash_committed")
        return issue_session(account, credential_version=stored.version + 1)

    record_outcome("rehash_conflict")
    latest = credential_store.load(account.id)
    latest_parsed = parse_and_validate(latest.verifier, policy)
    if not verify(latest_parsed, candidate):
        return reject_login()

    # The candidate still matches the current credential; do not overwrite it.
    return issue_session(account, credential_version=latest.version)
```

The pseudocode assumes dependency errors are classified separately and the candidate is never logged. Production code must handle CAS conflicts by reloading credential state and applying the appropriate authentication policy.

Sessions issued after verification should be bound to the current credential version/session epoch or equivalent mechanism. If a password reset occurs right after re-verification, session validation must detect the version change and apply revocation policy; this closes the race between verification and session issuance.

## 16. Handling Race Conditions During Credential Changes

A common scenario:

1. Login reads verifier version 10;
2. User resets password, writing verifier version 11;
3. The older login finishes verification and creates a new verifier from the old password;
4. If written unconditionally, the newly reset verifier could be overwritten.

Solution:

- Use credential version/updated_at or row version;
- Update using compare-and-swap;
- Write the new verifier only if the version is still the verified version;
- On conflict, reload state and do not overwrite;
- Bind sessions to credential version/session epoch so concurrent resets can invalidate old sessions.

Do not use low-resolution timestamps as a CAS token if two updates can occur in the same tick. A monotonically increasing integer version or database row version is usually clearer.

## 17. Managing Legacy Verifiers and Retirement

Legacy profiles must be treated as part of an owned inventory, not an indefinite state.

### 17.1. Cohort segmentation

- Current profile;
- Legacy but still within security floor;
- Legacy requiring an exception;
- Unsupported/rejected;
- Malformed/corrupt;
- Unknown/unclassified.

Do not count unknown or missing verifiers as migrated. Reports require a clear denominator and snapshot time.

### 17.2. Retirement criteria

Before retiring an old profile, verify:

- No valid verifiers remain in the cohort, or an approved reset plan exists;
- Migration metrics have been reconciled with the credential inventory;
- A decision has been made for dormant accounts;
- New app versions no longer create the old profile;
- Restore/backup policies will not reintroduce old verifiers without a plan;
- Support/runbooks know how to handle remaining records;
- Security owner approves retirement.

### 17.3. Dormant accounts

Accounts that do not log in will not automatically rehash. Options include maintaining legacy verification for a controlled period, requiring a reset when the account returns, or retiring the account per policy. Do not assume all dormant accounts can be reset immediately; consider service accounts, legal holds, recovery channels, and business impact.

### 17.4. Legacy deadline

Set a review/retirement date and triggers for advisories, policy updates, or incidents. If a deadline is missed, create a new exception with a risk owner and compensating controls; never silently extend it.

## 18. Rollback Without Creating Downgrades

Application rollback and security profile rollback are two different things.

If a new app version has a bug, you can roll back the binary, but the old binary must still be able to read verifiers created by the new profile. Therefore, before rollout, test compatibility in both required directions.

### 18.1. Principles

- Stop creating verifiers with the candidate profile if rollout has issues;
- Keep verification support for new profiles already written to the database;
- Do not replace new verifiers with weaker verifiers;
- Do not lower the security floor just to restore latency;
- Roll back apps only to versions capable of parsing/verifying current and legacy formats;
- If compatibility is lacking, prefer a forward fix or keep the service in a controlled mode rather than silently downgrading.

### 18.2. Rollback checklist

- Does the old binary support the new verifier format?
- Are compatible libraries and version pins available?
- Are the required profile registry and key versions present?
- Have candidate writes stopped?
- How are in-flight rehashes handled?
- Can logins continue without writing weaker verifiers?
- Do metrics/alerts confirm system recovery?

If the old app cannot verify the new profile, design the rollout as reader-first: release a version capable of reading both old and new formats first, then enable writers to create the new format.

## 19. Capacity and Concurrency

KDF cost multiplies by the number of concurrent verifications. With memory-hard KDFs, RAM is often the critical bottleneck; increasing concurrency can push peak memory past capacity even when individual requests perform fine.

### 19.1. Capacity model

Initial estimate:

```text
peak_kdf_memory
  ~= memory_per_verify * max_concurrent_verifications
     + process_overhead
     + queue_and_runtime_overhead
```

This is a preliminary model. Use measured implementation memory under realistic concurrency conditions rather than relying solely on KDF parameters. Leave headroom for database clients, TLS, application heap, OS, and traffic bursts.

### 19.2. Controls

- Limit the number of concurrent KDF executions;
- Bound queue depth and wait time;
- Rate limit/apply admission control before the KDF;
- Isolate the KDF worker pool from general request threads;
- Apply backpressure when capacity is exhausted;
- Monitor RSS/peak memory/OOM;
- Test bursts, sustained load, and recovery;
- Plan capacity for peak traffic and rehash rollouts.

### 19.3. Do not automatically lower cost under overload

Lowering cost while an attacker generates load can create a downgrade and weaken new verifiers. Under overload, prioritize admission control, rate limits, queue bounds, capacity scaling, and incident response. KDF cost changes must only happen through security approval and a new profile version.

## 20. Telemetry for the Parameter Lifecycle

Telemetry must show which profiles are being created, which are being verified, and how migration is progressing.

### 20.1. Suggested metrics

| Metric | Meaning |
| --- | --- |
| password_verifier_created_total | New verifiers by profile |
| password_verify_total | Verify results by profile/outcome |
| password_rehash_attempt_total | Rehashes initiated |
| password_rehash_commit_total | Rehashes successfully committed |
| password_rehash_conflict_total | CAS conflicts |
| password_rehash_failure_total | Rehash errors/deferred |
| password_profile_distribution | Verifier counts by profile/cohort via inventory snapshot |
| password_kdf_duration_seconds | Verify/rehash latency |
| password_kdf_in_flight | Currently executing KDFs |
| password_kdf_queue_depth | Current queue depth |
| password_verifier_parse_error_total | Parse/bounds/unsupported errors |
| password_profile_drift_total | Instances deviating from desired profile |

### 20.2. Safe labels

Use bounded labels such as service, environment, region, algorithm_family, bounded profile_id, operation, and outcome. Never use username, email, raw account ID, raw IP, password, verifier, or request ID as metric labels.

Principal-level investigations should use an event store/SIEM with pseudonymous references and access controls. Do not put unique identifiers into Prometheus labels.

### 20.3. Dashboards

Dashboards should display:

- Current profile by service/region;
- Verifier counts by current/legacy/unknown cohort;
- Rehash attempts, commits, conflicts, and failures;
- Login verify latency p50/p95/p99;
- KDF concurrency, queue, CPU/RAM, and OOMs;
- Parser/out-of-bounds errors;
- Config drift and deployment versions;
- Legacy backlog by snapshot and deadline.

### 20.4. Do not infer migration progress from login counts

The rehash-on-login rate over traffic is not the percentage of all verifiers migrated. You need a denominator from an inventory snapshot, distinguishing active/dormant, missing, corrupt, and excluded records. Record snapshot timestamp and replica completeness.

## 21. Alerts and Rollout Stop Conditions

Alerts should map to actions and owners.

| Alert | Signal | Action |
| --- | --- | --- |
| KDF latency regression | p95/p99 exceeds SLO after deploy | Stop expanding rollout, check profile and capacity |
| KDF memory pressure | RSS/queue/OOM increasing | Admission control, capacity incident |
| Unexpected profile creation | New verifiers have non-current profile | Block writer, investigate config drift |
| Parser out-of-bounds | Verifiers have out-of-policy cost | Fail closed, investigate record/source |
| Rehash conflict spike | CAS conflicts increasing | Check reset/change concurrency |
| Legacy backlog stalled | Cohort not shrinking as planned | Analyze dormant/failure cohorts and deadline |
| KMS/pepper error | Key provider unavailable | Dependency incident, do not fall back |
| Unsupported verifier | App does not recognize format | Stop migration writer and fix compatibility |
| Config drift | Instance differs from approved profile | Isolate instance or reconcile deployment |

Stop conditions must be defined before rollout, such as sustained SLO breaches, OOMs, unexpected verifier profiles, or rising verification errors. Do not wait until the entire cohort is affected before halting.

## 22. Evidence for Parameter Decisions and Changes

Each profile version requires enough evidence to explain why it was chosen, who approved it, and where it is running.

### 22.1. Evidence register for profiles

| Evidence | Content |
| --- | --- |
| Threat assessment | Offline guessing resistance target and risks |
| Approved profile | KDF, parameters, bounds, library/version |
| Benchmark report | Latency, throughput, memory, concurrency, hardware |
| Capacity assessment | Peak traffic, worker limits, headroom |
| Security approval | Owner, reviewer, rationale, date |
| Compatibility tests | Legacy/current verifier tests |
| Rollout record | Canary scope, gates, timeline |
| Runtime inventory | Profile ID/config digest by deployment |
| Migration report | Cohorts, denominator, commits/conflicts/backlog |
| Retirement record | Legacy criteria, exceptions, and approval |
| Incident/rollback record | Trigger, action, outcome if applicable |

### 22.2. Evidence freshness

Attach timestamp, commit/build ID, image digest, profile version, environment, and owner. Benchmarks from old hardware do not automatically prove a profile fits current infrastructure. A runtime snapshot does not prove configuration stayed unchanged after the snapshot time.

### 22.3. Do not store secrets in evidence

Do not put passwords, production verifiers, full salt inventories, peppers/key material, or tokens into reports. Use synthetic verifiers, redacted configs, digests, and necessary metadata.

## 23. Automated Tests for the Parameter Lifecycle

### 23.1. Profile schema validation

Verify:

- Unique profile ID/version;
- Algorithm/variant in allowlist;
- Complete parameter set;
- Values within approved bounds;
- Library version pinned;
- Exactly one current profile selected per scope;
- Legacy profiles have expiry/owner;
- No secret material in config.

### 23.2. Verifier parser tests

- Valid verifiers for each profile are accepted;
- Unknown algorithms are rejected;
- Unsupported versions are rejected;
- Oversized verifiers are rejected before the KDF;
- Costs that are too low/high or invalid combinations are rejected;
- Integer overflow and memory bounds are tested;
- Parse errors are not mapped to password mismatch.

### 23.3. Migration tests

- Password MATCH generates a verifier under the current profile;
- Password MISMATCH does not rehash;
- Rehash failures do not write partial verifiers;
- CAS conflicts do not overwrite concurrent password resets/changes;
- Legacy profiles only verify and do not create new records;
- Correct pepper version is used;
- KMS outage fails closed;
- Current verifiers are not downgraded.

### 23.4. Deployment tests

- All instances report the same profile version;
- Image digest and library version match the approved release;
- Rollback binary still reads the new format;
- Feature flags only point to approved profile IDs;
- Config drift alerts trigger properly;
- Canary gates can halt rollout.

## 24. Parameter Change Runbook

### Pre-deployment

1. Confirm Change ID, owner, and approvers;
2. Review threat assessment and profile version;
3. Check benchmark/capacity reports;
4. Verify parser bounds and library pins;
5. Confirm legacy/current compatibility;
6. Run unit, integration, load, and fault tests;
7. Confirm dashboards, alerts, and stop conditions;
8. Confirm rollback/forward-fix plan.

### During deployment

1. Deploy reader-compatible build first;
2. Enable candidate writer for canary by profile ID;
3. Monitor login success, latency, memory, queue, and parser errors;
4. Verify new verifiers actually carry the expected profile version;
5. Expand only when gates pass;
6. Halt rollout if a stop condition triggers.

### Post-deployment

1. Reconcile runtime inventory against registry;
2. Confirm current profile is used for enrollment/reset;
3. Monitor rehash commits/conflicts/failures;
4. Reconcile migration metrics with database cohort snapshots;
5. Update evidence register and change record;
6. Review legacy backlog against deadlines;
7. Schedule retirement and next review.

## 25. Parameter-Related Incidents

### 25.1. Cost configured too low

Actions:

- Identify the cohort of verifiers created during the affected window;
- Stop creating verifiers with the wrong profile;
- Assess offline guessing exposure;
- Release a new profile via the change/emergency process;
- Rehash-on-login after MATCH;
- Consider resets based on threat assessment;
- Retain evidence and track migration.

### 25.2. Cost too high causing outage

Actions:

- Stop expanding rollout;
- Limit concurrency/queue and traffic per policy;
- Restore approved binary/config if compatibility permits;
- Retain verification support for newly created verifiers;
- Create an adjusted profile version after security/capacity review;
- Do not silently write weaker verifiers.

### 25.3. Malicious verifier parameters

Actions:

- Fail closed on out-of-bounds records;
- Rate-limit requests before the KDF;
- Identify record/source and blast radius;
- Check database integrity and migrations;
- Do not try running anomalous KDF costs to "verify just to be sure";
- Create a finding, regression test, and update alerts.

### 25.4. Lost or compromised pepper version

Assess key access logs, verifier cohort, and ability to use old keys. If a key is compromised, coordinate with incident response to rotate/re-hash or reset credentials based on risk. If a key is lost, verifiers depending on that key may be unverifiable; a recovery or reset plan is required. Do not fall back to omitting pepper.

## 26. Anti-Patterns to Avoid

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Editing parameters directly at runtime | Cannot reconstruct verifier profile | Versioned profiles and change approval |
| Single cost applied across all KDFs | Invalid algorithm comparison | Per-KDF policies |
| Using demo benchmarks as security floor | Unsubstantiated configuration | Security standard + production-like benchmarks |
| Client sending cost | Attacker controls resources | Server-side approved profiles |
| Trusting parameters from DB | KDF DoS | Bounded parser and allowlists |
| Automatically lowering cost on overload | Security downgrade | Admission control/capacity |
| Rehashing before MATCH | Writing verifier from wrong password | Rehash-on-login after successful verification |
| Overwriting verifier without CAS | Password reset overwritten | Credential version/CAS |
| Retiring legacy immediately after deploy | Old accounts lose login ability | Reader-first, cohorts, and retirement gates |
| App rollback without checking new format | Login outage | Pre-rollout compatibility testing |
| Not tracking profiles per instance | Config drift | Runtime inventory and alerts |
| Legacy allowance with no expiry | Indefinite technical debt | Owner, deadline, and exception reviews |
| Using raw user ID as metric label | Cardinality/privacy risk | Aggregate metrics and restricted event store |
| Logging verifiers for debugging | Creates offline guessing source | Synthetic fixtures and redaction |

## 27. Sample Operational Scenarios

| Scenario | Observation | Decision |
| --- | --- | --- |
| Raising Argon2id memory | p95 and RSS rise, SLO still met | Continue canary, preserve headroom, monitor concurrency |
| Many bcrypt legacy records remain | Cohort shrinks slowly due to dormant users | Keep verify-only with expiry; evaluate reset/retire |
| scrypt record requests excessive maxmem | Parser detects out-of-bounds | Reject before KDF, investigate record |
| PBKDF2 PRF not in allowlist | Unsupported verifiers increase | Do not fall back; inventory record creation source |
| Two regions create different profiles | Config drift alert | Stop wrong-profile writer and reconcile |
| Reset races with rehash | CAS conflicts increase | Reload credential state, do not overwrite |
| KMS outage | Pepper retrieval errors rise | Fail closed and handle dependency |
| App rollback cannot read new profile | Compatibility test fails | Use reader-compatible release or forward fix |
| Migration backlog stalls | Low logins in legacy cohort | Analyze dormant/service accounts and deadline |
| Low cost discovered | Security review finding | Stop writer, scope cohort, and upgrade per plan |

## 28. Case Exercises with Solutions

### Exercise 1 — Raising cost in production

**Prompt:** An engineer edits the cost in an environment variable to immediately increase security. What is missing?

**Solution:** Put the change into a new profile version, evaluate capacity/compatibility, obtain approval, test parser/rollout/rollback, and record the runtime profile ID. Never silently change values.

### Exercise 2 — Comparing cost between bcrypt and Argon2id

**Prompt:** Is bcrypt cost 12 greater than Argon2id time cost 3 and therefore more secure?

**Solution:** They cannot be directly compared. Parameters have different semantics. Evaluate each KDF against security policy, benchmarks, and threat model.

### Exercise 3 — Verifier with anomalous memory cost

**Prompt:** An Argon2id record declares a memory cost above the allowed limit. Should we run verification first and report afterward?

**Solution:** No. Reject before KDF allocation, classify as parameter-out-of-bounds, and investigate the record's source.

### Exercise 4 — Rehash overwriting reset

**Prompt:** A login starts before a password reset, then writes a verifier from the old password. How to prevent this?

**Solution:** Use credential version/CAS. Update only if the version has not changed; on conflict, reload and do not overwrite.

### Exercise 5 — Rollback unable to read new verifiers

**Prompt:** The old binary does not support the new format. Is an immediate rollback safe?

**Solution:** No. A reader-compatible build is needed before enabling the new writer; if already released, stop the writer and forward-fix or use a binary capable of reading both formats.

### Exercise 6 — Legacy accounts not logging in

**Prompt:** Dormant accounts still hold legacy bcrypt hashes. Can they be counted as migrated?

**Solution:** No. Separate the dormant cohort, record the denominator, expiry, and reset/retire decisions per policy.

### Exercise 7 — Overload after raising memory

**Prompt:** The KDF queue spikes after raising memory cost. Should memory be lowered unilaterally?

**Solution:** No. Bound concurrency, queues, and admission; assess capacity, then propose a new profile via security review if necessary.

### Exercise 8 — Profile drift

**Prompt:** A pod creates verifiers with a profile ID that does not exist in the registry. How to handle?

**Solution:** Block the writer or isolate the pod per runbook, identify config/image digest, audit the created verifier cohort, and reconcile the registry.

### Exercise 9 — Pepper key rotation

**Prompt:** An old key version is about to be revoked, but verifiers still depend on it. Next steps?

**Solution:** Inventory the cohort, define a rehash-on-login or reset plan, track migration, and revoke only when approved criteria are met.

### Exercise 10 — Migration metric shows 100%

**Prompt:** A dashboard shows 100% rehashed, yet the database snapshot still has many unknown records. Trust the dashboard?

**Solution:** No. Reconcile the denominator, replica completeness, unknown/missing/corrupt states, and snapshot timestamp; fix metric semantics.

### Exercise 11 — Library upgrade changes input semantics

**Prompt:** A new library changes how passwords longer than bcrypt's limit are handled. What should be done?

**Solution:** Check release notes, test vectors, and verifier compatibility; never silently alter truncation/normalization. Build an explicit migration or reset plan.

### Exercise 12 — Parser errors counted as wrong passwords

**Prompt:** Dashboard mismatch counts rise after a migration starts creating a new format. Possible cause?

**Solution:** The parser might not recognize the format. Separate invalid verifier/unsupported profile from mismatch, and check reader compatibility and deployment.

### Exercise 13 — Feature flag accepting arbitrary costs

**Prompt:** Operators can enter memory/time numbers directly on a dashboard. What is the risk?

**Solution:** Replace with selecting an approved profile ID. Any new profile requires review, versioning, and bounds.

### Exercise 14 — Weak verifiers created during a time window

**Prompt:** A release is discovered to have created low-cost verifiers. What must be determined?

**Solution:** Scope by build/time/profile, stop the writer, inventory the cohort, assess risk, rehash after MATCH, and reset per threat assessment. Retain evidence and run a post-incident review.

### Exercise 15 — Missing rollback plan

**Prompt:** A change request lists only deployment steps and no rollback. Can it be approved?

**Solution:** Insufficient. Add reader compatibility, stop conditions, binary/config rollback, verifier format behavior, and forward-fix options.

## 29. Parameter Management Checklist

- [ ] Owner and policy exist for password KDF parameters.
- [ ] Immutable current profile ID/version exists.
- [ ] Security floor and approved legacy verify-only list exist.
- [ ] Each KDF has its own parameter schema and semantics.
- [ ] Library/runtime versions are pinned and inventoried.
- [ ] Salts are independently randomly generated; pepper is managed separately if applicable.
- [ ] Parser bounds verifier length, algorithm, version, cost, and parameter combinations.
- [ ] Overflow/memory bound tests exist.
- [ ] Benchmark/capacity evidence exists for candidate profiles.
- [ ] p95/p99, concurrency, peak RAM, queue, and overload analysis exist.
- [ ] Change requests document security, compatibility, performance, rollout, and rollback.
- [ ] Security/service/SRE approvals align with risk.
- [ ] Reader-compatible build is deployed before the new writer.
- [ ] Canary and stop conditions are defined.
- [ ] New verifiers are only created under the current approved profile.
- [ ] Legacy records are only verified per allowlist with an expiry.
- [ ] Rehash only happens after password MATCH.
- [ ] Rehash writes use CAS/credential version.
- [ ] Concurrent password resets/changes are not overwritten.
- [ ] Rollback does not create weaker verifiers or lose ability to read new formats.
- [ ] Runtime config drift is detected.
- [ ] Metrics do not use raw account ID/IP/request ID as labels.
- [ ] Migration dashboards include denominator, snapshot time, and unknown cohorts.
- [ ] Dormant accounts and exceptions have decisions/owners/deadlines.
- [ ] Runbooks exist for bad cost, overload, parser attacks, and pepper incidents.
- [ ] Evidence register keeps profile, benchmark, approval, deployment, migration, and retirement records.
- [ ] Profiles are reviewed periodically and when threats/libraries/hardware change.

## 30. Completion Criteria

You can explain each parameter of the KDF in use, identify current and legacy profiles, demonstrate that the parser only accepts approved configurations, and deploy changes through a process with approvals, tests, canary, and rollback. You can also upgrade verifiers after successful password verification, prevent overwriting concurrent password resets, track migration with clear denominators, and retire old profiles against time-bounded criteria. Every decision has an owner, version, and evidence for re-verification.

### References

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 algorithm and parameters.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt parameters and requirements.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2 and password-based cryptography.
- [PHC string format reference](https://github.com/P-H-C/phc-string-format): self-describing password hash format (implementation and ecosystem reference).
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): KDF selection, salt, pepper, work factors, and migration.
- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html): verifier guidelines and authenticator management.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): key/secret management and rotation.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/): metrics and monitoring for profile operations.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): metrics, logs, and traces.
