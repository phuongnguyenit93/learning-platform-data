# KDF Parameter Evidence

A password hashing compliance package must prove which algorithms and parameters the system uses to generate, store, and verify passwords. Having only a policy document or a configuration screenshot is not enough: configuration may differ from the running version, and account data may contain multiple generations of hashes created under different profiles.

KDF parameter evidence is a verifiable set of artifacts linking approved security requirements with source code, deployment configuration, actual hash records, test results, and operational activities. The record must show assessors which algorithms are allowed, which parameters are active, how many accounts still use legacy profiles, and how the organization proves the transition is functioning correctly.

## Learning Objectives

After this lesson, you will be able to:

- Identify the parameters that must be recorded for Argon2id, bcrypt, scrypt, and PBKDF2.
- Distinguish between approved profiles, deployment configurations, and actual parameters stored in individual password hashes.
- Collect evidence from policy, source code, libraries, configurations, data, and telemetry.
- Reconcile existing profiles against organizational security requirements.
- Prove that hash generation, verification, rehashing, and migration operate properly.
- Prepare a documentation package with appropriate provenance, timestamps, scope, integrity, and access controls.

## What Questions Must the Evidence Answer?

When evaluating password hashing, reviewers typically need answers to several fundamental questions:

1. Which KDF algorithms has the organization approved, and based on what criteria?
2. Does each algorithm have a defined, versioned, and owned parameter profile?
3. Is the production service running the approved code version, library, and configuration?
4. What algorithms and parameters do the password hashes currently stored in the database actually use?
5. How many accounts use the current profile, legacy profiles, disallowed algorithms, or unreadable records?
6. Does the login flow verify using the record's parameters while enforcing bounds to prevent an anomalous record from exhausting resources?
7. When a new profile is introduced, does the application upgrade hashes upon successful login or password reset?
8. Who approved the change, when was it deployed, and how were post-deployment results verified?

A strong record links these answers to concrete evidence. For example, policy states that the current profile is Argon2id with an approved set of parameters; deployment evidence confirms the service runs that code version and configuration; data statistics show record proportions per profile; tests prove the application creates and verifies hashes correctly; migration reports show legacy accounts are being processed.

## Distinguishing Policy Profiles from Actual Parameters

Three distinct layers must be inspected separately.

| Layer | Content | Question to Answer |
|---|---|---|
| Policy / standard profile | Algorithm, version, target parameters, bounds, and effective date | What does the organization require? |
| Deployment configuration | Config values, feature flags, non-sensitive environment variables, application and library versions | How is production configured? |
| Password hash record | Algorithm and parameters recorded inside each account's verifier | What is the system actually storing? |

These three layers can differ during a migration period. For example, a new profile has been approved and deployed for new hashes, yet some accounts that have not logged in still retain legacy bcrypt or PBKDF2 records. This can be a controlled transition state if there is justification, bounds, protective measures, and a remediation deadline. Without an inventory and plan, the exact same state may indicate the system is unintentionally maintaining outdated configurations.

Do not rely on a single configuration value to conclude that all accounts share the same parameters. Many libraries store the algorithm and parameters inside the hash string itself; during verification, the application reads those values to execute the corresponding KDF. Therefore, evidence must combine configuration data with statistics on stored verifiers.

## Parameters to Document by Algorithm

A KDF profile needs sufficient information to reproduce verification behavior and evaluate cost. Beyond the work factor, record the algorithm version, salt, output length, storage format, library, and parser limits.

### Argon2id

Argon2id is commonly preferred for new password hashing because it combines resistance against GPU-based attacks with memory-hard properties. Important parameters include:

| Parameter | Meaning | Evidence Required |
|---|---|---|
| Algorithm | Argon2 variant, typically Argon2id | Confirmation of the exact approved variant |
| Version | Algorithm version, typically represented in the PHC string | Generated version and versions permitted for verification |
| m | Memory usage, typically represented in KiB in PHC | Profile value, memory bounds, and benchmark results |
| t | Number of passes or time cost | Profile value and impact on latency |
| p | Parallelism or number of lanes | Profile value, thread count, and resource impact |
| Salt | Unique random value per record | Length and salt generation source |
| Output length | KDF output length | Deployed and stored value |
| Encoding | Verifier representation, typically a PHC string | Parser, serializer, and compatibility |

Illustrative PHC string example:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

In this example, the algorithm is Argon2id, version is 19, memory is 65536 KiB, time cost is 3, and parallelism is 1. This is solely a format example, not a mandatory configuration for all systems. Actual profiles must be benchmarked on production hardware and resource limits, then approved under current policy.

Evidence should demonstrate that the application not only generates these parameters properly, but also parses and verifies stored records accurately. Parser tests are needed for strings with missing fields, out-of-bounds parameters, unsupported versions, and corrupted data.

### bcrypt

bcrypt encodes the algorithm information, cost, salt, and checksum inside the verifier string. Elements to record include:

- Format variant/version, e.g., prefixes 2a, 2b, or the variant supported by the library.
- Cost factor, represented as an exponent in the bcrypt string.
- Randomly generated salt per hash.
- Output length and stored string encoding.
- Handling rules for long passwords; many bcrypt implementations enforce a 72-byte input limit.

Illustrative bcrypt string structure:

~~~text
$2b$12$<22-character-salt><checksum>
~~~

In this example, 2b is the variant identifier and 12 is the cost factor. Do not infer cost by eyeballing string length or reading only the library's default config. Parse verifiers using the library or a controlled tool and aggregate record counts by cost.

When auditing bcrypt systems, inspect input encoding, Unicode handling, and the library's 72-byte limit. Two Unicode strings with similar character counts can have different byte lengths. If the application performs password preprocessing, evidence must show that behavior is consistent across registration, login, and reset.

### scrypt

scrypt is a memory-hard KDF with three primary parameters:

| Parameter | Meaning | Evidence Required |
|---|---|---|
| N | ROMix algorithm cost, typically a power of two | Value of N or log2(N), along with bounds checks |
| r | Block size parameter | Value and memory impact |
| p | Parallelization parameter | Value and resource impact |
| Salt | Record-specific salt | Length, generation source, and storage method |
| dkLen | Output length | Value required by the application |
| maxmem | Memory cap in certain APIs/libraries | Deployed limit and behavior when threshold is exceeded |

scrypt's memory cost depends primarily on N and r; do not assess it based solely on p or total rounds. Evidence must document the full parameter set, library memory limits, and load test results at realistic concurrency.

Some storage formats use PHC strings, while some libraries use proprietary formats. Do not assume all scrypt strings share the same structure. Records must specify the exact serializer/parser and library version used.

### PBKDF2

PBKDF2 is typically configured with a pseudorandom function (PRF), iteration count, salt, and output length:

- PRF, e.g., HMAC-SHA-256 or HMAC-SHA-512.
- Iteration count.
- Salt length and salt generation method.
- Derived key length (dkLen).
- Encoding and metadata to identify the algorithm and profile version.
- Library, runtime version, and input handling.

Illustrative metadata example:

~~~json
{
  "algorithm": "PBKDF2",
  "prf": "HMAC-SHA-256",
  "iterations": 600000,
  "salt_length_bytes": 16,
  "dk_length_bytes": 32,
  "profile_id": "pbkdf2-sha256-v2"
}
~~~

The numbers in this example only illustrate how metadata is recorded. They do not substitute for an approved and benchmarked profile. PBKDF2 does not have a universal storage string used identically across all libraries; therefore, explicitly store algorithm identifiers and parameters instead of relying on undocumented defaults.

### Common Information Across All KDFs

Beyond algorithm-specific parameters, evidence should capture:

- Profile ID and policy version.
- Hash creation timestamp and profile change date if applicable.
- Application and KDF library versions.
- Salt generation method and randomness source.
- Password input normalization/encoding rules.
- Output length, storage format, and parser.
- Pepper ID if the architecture uses a pepper; record only the identifier, never the secret value.
- Minimum/maximum parameter bounds accepted by the application during verification.
- Profile status: current, legacy, deprecated, or blocked.

## Evidence Sources and Evidentiary Value

Not all documents prove the same thing. Explicitly state the source and limitations of each artifact.

| Source | Evidence Provided | Limitations to Note |
|---|---|---|
| Password hashing policy | Approved algorithms and profiles, owner, effective date | Does not prove production has adopted it |
| Source code and pull requests | Generation, verification, parsing, parameter bounds, and rehashing logic | Un-deployed branches do not prove running code |
| Dependency lockfile / SBOM | KDF library version and related dependencies | Does not prove runtime configuration or actual behavior |
| Deployment manifest / config snapshot | Image version, non-sensitive config vars, feature flags, and rollout | May not reflect running values if config was modified outside pipeline |
| Runtime metadata | App version, profile ID, library version, and instance status | Must verify trusted telemetry source and instance scope |
| Password hash statistics | Actual algorithm and parameter distribution across verifiers | Sensitive data; requires controlled extraction and aggregation |
| Unit / integration tests | Hash generation, verification, parser, parameter bounds, rehash, and compatibility | Passing tests do not prove all production accounts have migrated |
| Benchmarks / load tests | Basis for work factor choice and concurrency limits | Results apply only to the described environment and methodology |
| Logs / metrics | Verify activity, errors, profiles, and migration progress | Must not contain passwords, peppers, tokens, or unbounded cardinality labels |
| Change records / approvals | Who approved, when, why, and rollout outcome | Must link to actual commits, artifacts, and deployments |

A documentation package can use multiple sources to substantiate the same requirement. For instance, policy defines the target profile; code shows the hashing function accepts that profile; runtime shows the code version is active; verifier statistics show new records are created under the right profile; benchmarks explain why those parameters satisfy both security and throughput capacity.

## Collecting Evidence from Running Systems

### 1. Define Inspection Scope

Specify the system, environment, region, service cluster, database, account types, and timeframe. Distinguish production from staging, test, and demo data. Identify secondary authentication systems such as admin portals, mobile backends, service accounts, or legacy applications.

Statistics from a single shard cannot represent an entire database if data is distributed. Document which shards/partitions were inspected, how many records were scanned, the snapshot timestamp, and any inaccessible data sources.

### 2. Verify Deployed Version

Collect the deployment ID, image digest, commit SHA, KDF library version, and deployment timestamp. If configuration is fetched from a secret manager or feature flag service, record the ID/version and safely shareable metadata.

Do not attach pepper values, passwords, API keys, or secret manager payloads to evidence. If you need to prove a secret is configured, use the secret ID, version ID, access permissions, and audit events; do not export secret contents.

### 3. Extract Verifier Statistics

Run read-only queries or execute an audit tool against a controlled snapshot. The tool must parse the hash format using a tested library or parser, then output only aggregate statistics.

A statistics schema might include:

| Field | Example | Purpose |
|---|---|---|
| algorithm | argon2id | Group by algorithm |
| profile_id | argon2id-prod-v3 | Link to policy |
| algorithm_version | 19 | Identify version |
| memory_kib | 65536 | Memory parameter |
| time_cost | 3 | Time parameter |
| parallelism | 1 | Parallelism level |
| salt_length_bytes | 16 | Verify salt |
| output_length_bytes | 32 | Verify output |
| record_count | 125000 | Number of verifiers in group |
| observed_at | timestamp | Extraction timestamp |

Example fields must adapt to the algorithm. For bcrypt, substitute variant and cost; for scrypt, use N, r, p, and dkLen; for PBKDF2, use PRF, iterations, salt length, and dkLen.

There is no need to export usernames, emails, password hashes, or salts into the report table. If a specific record must be investigated, use an access-controlled internal tool and share only pseudonymized references.

### 4. Classify Results

After parsing, categorize records into:

- Current and approved profile.
- Legacy profile still permitted for verification during migration.
- Deprecated algorithm or parameters.
- Parameters exceeding policy bounds or unrecognized by parser.
- Records missing metadata or invalid.
- Unreadable records due to unsupported format/version.

Do not automatically modify or delete invalid records during evidence collection. Preserve the data source per preservation procedures, record the counts, and investigate using controlled tools. An unusual record may indicate corrupted data, a legacy app, or signs of database tampering.

### 5. Reconcile Against Policy

Compare record counts per profile against the list of approved profiles. Ask:

- Are any new hashes being created using an unapproved profile?
- Are new records using a cost below the minimum threshold?
- Are any records using parameters exceeding resource limits?
- Is the proportion of legacy records decreasing as planned?
- Are any accounts unable to verify because the library or parser no longer supports them?
- Are there differences across regions, application versions, or shards?

A statistical result is only meaningful with a clear denominator. For example, a report stating 98% current profile must specify how many records make up the remaining 2%, which cohort they belong to, and how they are being handled.

## Ensuring Safe Parsers and Verifiers

Password hashes stored in the database are regularly read back by the application during login. If the parser blindly trusts any parameter in the record, altered or corrupted data could demand massive CPU/memory and cause a denial of service.

Evidence must show:

- Only allowlisted algorithms and versions are accepted.
- Parsed parameters have valid data types, units, and bounds.
- Upper bounds exist on memory cost, time cost, parallelism, iterations, N/r/p, and output length.
- Malformed records, missing fields, or unsupported algorithms are handled safely.
- Parse errors do not cause the system to bypass verification or allow login.
- The system logs error types using stable codes without logging the full hash or secrets.
- Legacy profiles are verified only within approved scope and timeframes.

Do not use upper bounds to silently downgrade a hash's parameters. If a record has parameters exceeding limits, the application must reject it or route it to an appropriate handling flow, log the event, and require a reset/recovery per policy. Altering verification parameters without the plaintext password changes the derived output and causes authentication failures.

Distinguish parser bounds from the profile for generating new hashes. The parser may need to support several legacy profiles during a transition phase, which does not mean the application continues generating new hashes under those profiles.

## Evidence for the Hash Lifecycle

A password hashing system must demonstrate all four operations: hash generation, verification, upgrading, and error handling.

### Generating New Hashes

Evidence should confirm:

- Registration, password change, and password reset all invoke the same approved hash generation profile.
- A new salt is generated using an appropriate random source for every verifier.
- Algorithm and parameters are stored in a recognizable format or equivalent metadata.
- Pepper, if used, is retrieved from a secret store and not stored alongside the hash.
- Source code contains no fallback branches generating hashes with weak algorithms when configuration is missing.

### Verifying Hashes

Check that the application selects the proper verifier based on record format, handles input consistently, and performs safe comparison. A legacy record allowed to verify during migration must be identified by a verified profile ID or metadata.

Tests must include correct, incorrect, empty, Unicode, boundary-length passwords, and invalid format cases. For bcrypt, test the byte-limit behavior of the library in use. Do not place real passwords into test fixtures or reports.

### Rehashing and Migration

When a user verifies successfully against a legacy profile, the application can invoke a needs-rehash-like mechanism to decide on upgrading. Evidence should show:

- Rehash trigger conditions are defined and tested.
- Rehash uses the current profile and a new salt.
- Record updates include concurrency control when multiple logins occur simultaneously.
- If rehashing fails, the application neither turns a failed verification into success nor loses the working verifier.
- Metrics track rehash success/failure counts by profile, not by account.
- Inactive accounts have a separate migration policy, such as forced reset at deadline or when risk levels dictate.

It is impossible to know the password of an account that never logs in from the existing hash alone. Therefore, login-triggered migration may never finish without a cutoff deadline and a process for the remaining cohort.

### Error Handling and Non-Existent Accounts

The login flow may use a dummy hash to reduce timing differences between existing and non-existing accounts. If so, evidence must show the dummy hash uses a controlled profile, is factored into resource budgets, and cannot become a rate-limit bypass path.

Do not log passwords, full hashes, salts, peppers, session cookies, reset tokens, or access tokens. Metrics should use bounded-cardinality labels such as algorithm, profile_id, operation, and result. Do not put individual account IDs, emails, or IPs into unbounded-cardinality labels.

## Benchmarks Justifying Parameters

Policy should explain why the chosen profile fits the environment. Benchmark evidence must clearly state:

- CPU, RAM, architecture, core count, and container limits.
- Operating system, runtime, library version, and compiler/build if relevant.
- Algorithm, version, and parameter set measured.
- Warm-up duration, iteration count, sample size, and p50/p95/p99 calculation method.
- Concurrency level, throughput, queue depth, and error rate.
- CPU utilization, peak/RSS memory, and impact on co-located services.
- Login latency budget and resource limits used as criteria.
- Results on production-like workloads and variance control methods.

Do not directly compare cost numbers across Argon2id, bcrypt, scrypt, and PBKDF2 as if they share the same scale. For example, bcrypt cost 12 is not equivalent to 12 PBKDF2 iterations or an Argon2id time cost value. Benchmark each algorithm under its actual configuration and approved security criteria.

When the production environment changes hardware, CPU quotas, RAM limits, or runtime, old benchmark results may no longer be representative. Records should note the benchmark date, environment conditions, and triggers requiring profile re-evaluation.

## Evidence for Changes and Approvals

Every change to algorithm, parameters, library, or parser requires a change record linking:

1. Reason for change and risks being mitigated.
2. Old and new profiles, including full parameters.
3. Supporting benchmarks or capacity analysis.
4. Proposer, security reviewer, and approver.
5. Commit SHA, build artifact/image digest, and dependency version.
6. Rollout, canary, rollback, and migration plans.
7. Pre-deployment test results.
8. Post-deployment observation results and rollout completion timestamp.
9. Count of records remaining on legacy profiles and remediation plan.
10. Approved exceptions, owner, and expiration date.

If a legacy profile is retained, the exception must state the reason, account scope, mitigating controls, deadline, and owner. Avoid exceptions without an end date or tracking metrics.

## Protecting Evidence and Provenance Chain

Password hashing evidence can contain sensitive data even without plaintext passwords. Hashes can be guessed offline; account lists and verifier counts can disclose system scale. Therefore, records must be managed as sensitive security data.

An evidence artifact should include metadata:

| Field | Description |
|---|---|
| Evidence ID | Unique identifier |
| Control/requirement | Requirement or control being substantiated |
| Source system | System generating the evidence |
| Environment/scope | Production, region, service, shard, or cohort |
| Collected at | Collection timestamp with timezone |
| Collector | Person or service account executing collection |
| Tool/version | Tool and version used for extraction |
| Query/script revision | Commit or checksum of the retrieval tool |
| Record count | Number of records or aggregate rows |
| Redaction | Fields stripped or pseudonymized |
| Integrity digest | Hash of the artifact after packaging |
| Storage location | Access-controlled storage location |
| Retention | Retention period and destruction conditions |

Generating a checksum for the finalized artifact helps detect post-collection alteration. Hashing the evidence file does not prove the source data is accurate; you must also include source information, timestamps, collection methods, and access permissions. If the system requires digital signatures or immutable storage, use organizationally approved mechanisms.

Do not include secrets, passwords, production hashes, salts, or tokens in the manifest. When retaining a sample verifier for parser testing, prefer purpose-built synthetic data. If production samples must be retained for investigation, store them in a restricted, encrypted area with access auditing and a clear expiration; routine reports should contain only statistics.

## Example of a Complete Evidence Package

Suppose a service has 120,000 accounts. Policy has approved Argon2id for new hashes, yet data still retains some bcrypt and PBKDF2 records from a legacy system.

An aggregate report might present:

| Verifier Group | Record Count | Status | Action |
|---|---:|---|---|
| Argon2id current profile | 108,000 | Current | Continue monitoring |
| Argon2id previous profile | 4,000 | Legacy allowed | Rehash upon login |
| Legacy bcrypt profile | 5,000 | Deprecated | Time-bound migration |
| Legacy PBKDF2 profile | 2,500 | Deprecated | Time-bound migration |
| Unparseable / unknown profile | 500 | Investigation | Quarantine and verify source |

The numbers above are mock data illustrating report structure. A real report must confirm total records, locked/deleted accounts, service accounts, duplicate records, and scanned shard scope.

The corresponding evidence package might include:

- Approved password hashing policy with version and effective date.
- Pull request and commit implementing the current Argon2id profile.
- SBOM or dependency lockfile confirming library version.
- Deployment records for production instances.
- Aggregate verifier report by algorithm and profile.
- Test results for hash generation, verification, parser, rehash, and error handling.
- Benchmark report on production-equivalent hardware.
- Dashboards/metrics for verification, rehashing, errors, and legacy profile counts.
- Change records and approvals for remaining exceptions.
- Manifest recording provenance, scope, timestamp, checksum, and evidence storage location.

The report should clearly explain how the 500 unparseable records are being handled. Do not drop them from the denominator and claim 100% of remaining records comply without documenting the excluded portion.

## Sample Evidence Manifest

The following example illustrates how to describe a statistical artifact. Values are synthetic and contain no real password hashes.

~~~yaml
evidence:
  id: AUTH-KDF-2026-Q4-001
  requirement: password-hash-parameters
  collected_at: "2026-11-29T10:30:00Z"
  collector: security-audit-job
  source:
    service: authentication-api
    environment: production
    scope:
      regions:
        - ap-southeast-1
      shards_scanned: 4
      records_scanned: 120000
  implementation:
    release: auth-api-2026.11.4
    commit: "7f3a2c1"
    kdf_library: "approved-library"
    library_version: "4.2.1"
  result:
    argon2id_current: 108000
    argon2id_legacy: 4000
    bcrypt_deprecated: 5000
    pbkdf2_deprecated: 2500
    unparsed: 500
  artifacts:
    - name: verifier-profile-summary.csv
      sha256: "synthetic-digest-for-example"
      contains_secrets: false
  approval:
    owner: identity-security
    review_status: approved
~~~

An actual manifest must use checksums computed from real artifacts, real releases/commits, verified scope, and real accountable owners. Do not copy illustrative values as production evidence.

## Checklist Before Handing Off to Auditors

- [ ] Approved policy exists stating algorithm, profile, parameters, and effective date.
- [ ] Owner and version exist for each KDF profile.
- [ ] Commit, build artifact, and dependency version of the running implementation are available.
- [ ] Deployment evidence exists for all in-scope environments.
- [ ] Actual verifier statistics exist by algorithm and parameter.
- [ ] Clear denominator, shard scope, and snapshot timestamp are documented.
- [ ] Classification covers current, legacy, deprecated, unparsed, and blocked.
- [ ] Tests cover hash generation, verification, parser, parameter bounds, and rehash.
- [ ] Benchmark evidence and work-factor selection rationale exist.
- [ ] Telemetry covers verification, rehash, errors, and migration progress.
- [ ] No passwords, peppers, tokens, or secrets appear in routine artifacts.
- [ ] Production hashes and account data are protected per access policy.
- [ ] Artifacts include provenance, timestamp, tool, checksum, and retention.
- [ ] Exceptions have an owner, scope, mitigating controls, and expiration date.
- [ ] Reports state evidence limitations and unverified areas.

## Self-Check

**1. Why is a policy approving Argon2id insufficient to prove production uses Argon2id?**

A policy only proves the requirement was established. You still need evidence of the running code and library, deployment configuration, and actual verifier statistics to confirm enforcement.

**2. Which parameters must be included in Argon2id evidence?**

At minimum: variant, version, memory cost, time cost, parallelism, salt length, output length, and storage format. Include the profile ID, library version, and parser bounds to understand how the application handles records.

**3. Can all production password hashes be included in an auditor report?**

Usually this is unnecessary. Hashes can be used for offline guessing. Provide aggregate statistics, synthetic samples, and sanitized metadata; production samples should only be retained in a restricted investigation area when genuinely required.

**4. Why is it necessary to track statistics on legacy hashes as well?**

Because a new profile can only apply to new hashes or once the application receives the plaintext password. Without knowing legacy counts and cohorts, the organization cannot prove migration is progressing or quantify residual risk.

**5. How should a hash string with an extremely large memory cost parameter be handled?**

The parser must check the allowlist and upper bounds before executing the KDF. Out-of-bounds records must be logged, investigated, and handled per policy; do not silently lower parameters or bypass verification.

**6. What does an evidence file checksum prove?**

A checksum detects whether the artifact was altered after the digest was calculated. It does not by itself prove data provenance, query correctness, or collection completeness; it must be paired with source, scope, timestamp, tool, and access permission details.
