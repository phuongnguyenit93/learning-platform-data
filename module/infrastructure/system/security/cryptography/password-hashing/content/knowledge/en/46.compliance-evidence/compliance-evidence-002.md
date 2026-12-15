# Password Hashing Control

## Objectives

After this lesson, you will be able to describe a control for protecting stored passwords, identify the evidence needed to prove the control is designed and operating effectively, prepare a secure evidence package for audit, and handle exceptions such as legacy hashes, weak parameters, or systems using unsupported formats.

In the SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING module, this control focuses on how passwords are stored and verified against the risk of offline guessing. The evidence must enable an assessor to confirm that the algorithm, salt, parameters, verification flow, and hash upgrade process are under control, while avoiding creating additional copies of passwords or real hashes in audit records.

## 1. What Does the Password Hashing Control Protect?

The password hashing control is the set of policies, technical configurations, operational procedures, and monitoring activities that ensure user passwords are stored as appropriate hashes. When an attacker reads the credential database, they cannot directly decrypt the stored values to recover passwords. They can still attempt offline guesses, so the control must make each guess computationally or memory-expensive and reduce the likelihood of multiple accounts sharing the same hash value.

A sound control should achieve the following objectives:

- Passwords are processed using a dedicated password hashing algorithm with appropriate computational or memory cost.
- Each password is assigned a unique random salt; the salt is stored alongside the hash or in a recoverable format for verification.
- The algorithm, variant, and parameters are defined in an approved, versioned, and auditable policy.
- The verification flow uses a trusted library, secure comparison, and controlled handling of format errors.
- Legacy hashes are identified, tracked, and upgraded according to plan; policy changes are controlled.
- Read access to the credential database, backups, exports, and secret management systems is restricted.
- Logs, reports, and evidence packages do not expose passwords, hashes, salts, peppers, or tokens.
- Periodic evidence demonstrates that the above requirements are operating in the live environment.

Password hashing differs from general encryption. Encryption is designed to recover the original data when the decryption key is available; password hashing is designed to verify a guess by recomputing the corresponding value. Do not store passwords using decryptable encryption instead of password hashing. Likewise, do not use a fast general-purpose hash such as standalone SHA-256 to store passwords, because its high speed enables an attacker to test a vast number of guesses.

## 2. Defining Control Scope

Before assembling compliance documentation, you must clearly define which systems and data the control applies to. Scope typically includes registration and login services, password verification APIs, credential tables, storage repositories, replicas, backups, export pipelines, operational support tools, and deployment environments.

If an application uses an external identity provider, document the boundary of responsibility. The application may not store passwords itself, but it must still demonstrate how it integrates, how authentication is delegated, MFA configuration, token management, and vendor assessments under internal policies. Do not include external systems within the internal control scope if the organization does not operate them; instead, maintain appropriate evidence of responsibility allocation and vendor oversight.

A scoping table should include at least:

| Field | Details to Define |
|---|---|
| System and environment | Service name, production/staging, deployment region, and associated cloud accounts |
| Credential stores | Databases, tables or collections, replicas, backups, and export storage locations |
| Account populations | End users, administrators, service accounts with passwords, and legacy accounts |
| Authentication flows | Registration, login, password change, reset, import, and migration |
| Control owners | Team technically responsible and policy approver |
| Review cadence | Frequency of reviewing configuration, access permissions, inventory, and exceptions |
| External boundaries | IdP, outsourced authentication services, or integrated systems |

Do not inspect only the primary table. An old dump, a replica with overly broad read access, or an export file sitting in a shared bucket can undermine protections enforced at the application layer.

## 3. Defining an Approved Hashing Policy

The policy must fully describe how hashes are generated and verified. The algorithm name alone is not enough to determine the level of protection. For example, two bcrypt records with different cost factors have different verification costs; two Argon2id records with different memory costs or time costs also provide different protection levels and have different resource requirements.

| Policy Component | Requirements to Document |
|---|---|
| Algorithm | Permitted password hashing algorithm, e.g., Argon2id, scrypt, bcrypt, or PBKDF2 |
| Variant and version | Specific variant and format/algorithm version supported by the library |
| Parameters | Memory cost, time cost, parallelism, cost factor, iteration count, PRF, and output length depending on the algorithm |
| Salt | Randomly generated using a cryptographic random source, of sufficient length per library standards, and unique per hash |
| Storage format | Capable of identifying the algorithm, parameters, salt, and digest for future verification |
| Policy ID | Immutable version identifier, e.g., `pwd-v3`, bound to a specific configuration |
| Pepper (if used) | How the secret is stored, accessed, rotated, and recovered outside the database |
| Upgrade procedure | Rehash conditions, handling of inactive accounts, and deprecation timeline for legacy formats |

Argon2id is typically the preferred choice for new systems when supported by the library and runtime environment. scrypt is another memory-hard option. bcrypt and PBKDF2 may appear in existing systems or environments with specific compatibility requirements. Each choice must be evaluated against parameters, library, operating environment, and applicable compliance requirements. Do not treat an algorithm name as the sole proof that the control meets requirements.

Parameters must be benchmarked on hardware representative of production. Measure hash generation and verification latency, p95/p99, CPU utilization, and memory usage under concurrent load. For Argon2id and scrypt, memory per verification directly affects how many requests can be processed concurrently. For bcrypt and PBKDF2, cost or iteration count strongly impacts CPU. Choose a budget that provides adequate protection while still meeting service load capacity; record the benchmark results, machine specifications, and measurement date so assessors can understand the rationale behind the selection.

Do not change the parameters of an already issued policy ID without leaving an audit trail. When configuration changes, create a new policy ID or a new versioned record in the registry. For example, `pwd-v3` must always point to the exact same set of algorithm and parameters throughout its active lifetime. This keeps inventory reports, verification logs, and evidence across audit periods comparable.

## 4. Technical Requirements Under Control

**Hash generation.** Use the API of an approved password hashing library. Let the library generate the salt using a cryptographically secure random number generator; do not use timestamps, usernames, account IDs, or static salts. Every new password or password change must generate a new salt. Do not invent a custom cryptographic format when the library already provides a standard self-describing format.

**Storage.** Store only the hash and information required for verification. The storage format must preserve the algorithm, parameters, and salt. If policy metadata is stored in a separate column for fast queries, update the metadata and the hash within the same transaction and perform consistency checks. Restrict read access to the credential table and its copies; application code should be granted only the permissions it needs.

**Verification.** Use the verification function from the same library or a tested compatible library. Do not write your own plain digest comparison. The library must handle constant-time comparison and hash format parsing. Enforce checks on parse errors, unsupported algorithms, and out-of-bounds parameters so requests cannot force the service into uncontrolled resource consumption.

**Pepper.** A pepper is an optional additional secret stored outside the database, such as in a secret manager or HSM. A pepper does not replace a salt, a proper password hashing algorithm, or database access controls. The policy must describe how the application retrieves the pepper, access permissions, rotation, backup, and response if the pepper is compromised. If no pepper is used, explicitly document that the control relies on per-password salts and high-cost password hashing; do not fabricate a presumed pepper requirement if standards or internal policies do not mandate one.

**Upgrading.** Upon successful verification, the application can check whether the hash needs to be upgraded to the current policy. If needed, generate a new hash from the just-verified password and perform a conditional update to avoid overwriting concurrent password changes. You cannot properly upgrade by rehashing the old hash string because the application does not have the plaintext password. For inactive accounts, maintain a separate plan such as risk-based forced resets or a support cutoff date for legacy versions.

**Operations.** Rate limiting and login load controls help protect the service from online abuse. Monitor latency, verification errors, format errors, hash counts per policy, and rehash rates. These controls complement password hashing; they do not replace proper hash storage.

## 5. Evidence Required for Each Part of the Control

A compliance package can combine design documentation, configurations, test results, operational reports, change history, and access management evidence. Each artifact must substantiate a specific assertion.

| Control Objective | Appropriate Evidence | What the Assessor Needs to Confirm |
|---|---|---|
| Approved policy exists | Password hashing standard, version registry, approval decision | Algorithm, parameters, scope, and owner are defined |
| Deployed config matches policy | Sanitized runtime configuration, release manifest, library version info | Live environment uses the approved policy ID and dependency |
| Salt is generated properly | Library documentation, hash generation tests, aggregate salt reports | Salts are randomly generated and not reused across records |
| Verification is secure | Test reports for valid/invalid passwords, format errors, and verify flow | Valid passwords are accepted, invalid rejected, errors handled safely |
| Parameters meet requirements | Benchmarks with measurement date, machine specs, and load test | Computational cost fits resource budget and security goals |
| Legacy hashes are managed | Inventory by policy, migration plan, rehash reports | Weak versions are identified and reduced according to plan |
| Access is restricted | Access reviews, IAM/DB roles, access audits | Only required identities can read or modify credentials |
| Logs do not leak secrets | Logging schema, redaction configuration, log testing | No passwords, hashes, salts, peppers, tokens, or OTPs appear in logs |
| Changes are controlled | Pull requests, change tickets, approvals, release records | Policy changes are reviewed, approved, and traceable |
| Backups and incidents are managed | Backup access reviews, restore tests, incident records | Credential copies are protected and incidents are handled with evidence |

Evidence should include the date, environment, source system, collector, reviewer, scope, and result. A screenshot without a timestamp or indication of environment is generally insufficient to prove production configuration. A signed policy document proves the control is designed; it does not yet prove that the production application enforces that policy.

## 6. Distinguishing Design Effectiveness from Operating Effectiveness

**Design effectiveness** answers the question: if the control is executed as described, does it mitigate the risk? Evidence typically includes policies, threat models, architecture, algorithm selection, parameter criteria, responsibilities, and exception handling procedures.

**Operating effectiveness** answers the question: during the audit period, did the control actually operate consistently? Evidence typically includes production configurations, sanitized event logs, periodic test results, inventories, access reviews, change records, and samples of actual transactions.

| Auditor Question | Design Evidence | Operating Evidence |
|---|---|---|
| Which algorithms are allowed? | Approved policy and registry | Runtime configuration and inventory by algorithm |
| How are parameters chosen? | Selection criteria and approved benchmarks | Actual hash policy and measured latency/resource results |
| Are salts generated individually? | Design specifying use of library salt generation API | Test reports and aggregate record statistics |
| How are legacy hashes upgraded? | Rehash procedure and remediation timeline | Counts of legacy hashes, rehash counts, and update errors |
| Who can read credentials? | Role matrix and authorization rules | Access reviews, current permission lists, and access audits |
| Do logs protect secrets? | Logging schema and prohibited fields list | Results of log inspections across actual login flows |

Do not use a design document to substitute for operating evidence. Conversely, a few lines of successful logs do not prove the overall design is secure. An audit conclusion should clearly distinguish which evidence supports each part of the control and where evidence gaps remain.

## 7. Collecting an Evidence Package Safely

Follow a consistent collection process:

1. **Finalize requirements and audit period.** Define the control ID, requirement to be evidenced, systems, environments, timeframe, and accepted evidence formats.
2. **Identify authoritative sources.** Select the repositories holding policies, registries, runtime configurations, source code, CI/CD, database audits, SIEM, and access management systems.
3. **Collect with least privilege.** The collector should have access only to necessary sources. Prefer aggregate reports, sanitized configurations, and tests with synthetic accounts.
4. **Redact sensitive data before export.** Do not export credential tables or raw logs if they contain secrets. Inspect metadata, URLs, headers, filenames, and screenshots as well.
5. **Record provenance.** Document the timestamp, environment, query or tool version, collector, and data scope.
6. **Verify integrity.** Store evidence in an access-controlled repository; generate a checksum for each file and use immutable storage or digital signatures if required by procedure.
7. **Conduct independent review.** A reviewer confirms the content is relevant, covers the scope, exposes no secrets, and is reproducible.
8. **Package and retain.** Number the evidence, link it to the control, and apply retention periods and access controls per policy.

An evidence register can be organized as follows:

| Evidence ID | Document Name | Data Period | Source | Collector | Reviewer | Status |
|---|---|---|---|---|---|---|
| `PH-001` | Password hashing policy | Current version | Policy repository | Security owner | Control owner | Approved |
| `PH-002` | Hash policy registry | Snapshot date | Config repository | Platform team | Security reviewer | Reviewed |
| `PH-003` | Production configuration summary | Audit period | Runtime config | SRE | Security reviewer | Reviewed |
| `PH-004` | Credential inventory summary | Snapshot date | Aggregate report | Database owner | Control owner | Reviewed |
| `PH-005` | Password verify test report | Release build | CI test report | QA/Security | Engineering owner | Passed |
| `PH-006` | Hash benchmark | Measurement date | Benchmark environment | Platform team | Security owner | Approved |
| `PH-007` | Database access review | Audit period | IAM/DB audit | Database owner | Data owner | Reviewed |

These identifiers are illustrative examples. Each evidence ID must point to a specific artifact with appropriate access controls; do not write sensitive data directly into the register table.

## 8. Inventory Reporting Without Exporting Real Hashes

An inventory shows how many credentials the system stores per algorithm, policy, and status. This is vital evidence proving the active policy is actually in use and legacy versions are under control.

If metadata is normalized in the database, an aggregate report can be generated:

~~~sql
SELECT
    hash_scheme,
    hash_policy,
    COUNT(*) AS credential_count
FROM user_credentials
WHERE password_hash IS NOT NULL
GROUP BY hash_scheme, hash_policy
ORDER BY hash_scheme, hash_policy;
~~~

If the salt is stored in a separate column, you can check the count of distinct salts and records missing salts using an aggregate query in a controlled environment:

~~~sql
SELECT
    hash_policy,
    COUNT(*) AS credential_count,
    COUNT(salt) AS records_with_salt,
    COUNT(DISTINCT salt) AS distinct_salts
FROM user_credentials
WHERE password_hash IS NOT NULL
GROUP BY hash_policy;
~~~

Export only aggregate results. Do not export salt values, digests, or `password_hash`. If the salt is embedded inside a self-describing hash format, use the library's parser in a restricted-privilege inspection job to compute counts; do not write naive regex parsers or dump hash strings to a file. If policy metadata and hash contents can drift out of sync, verify consistency using application code or a validated parser tool.

When interpreting salt metrics, define the denominator accurately. `COUNT(DISTINCT salt)` equaling the number of records with a salt indicates uniqueness within the examined dataset; it does not by itself prove the salt was generated by a cryptographic random source. Proving the generation source requires design, library, configuration, and test evidence. If accounts can hold multiple credentials or historical records, clearly define the counting unit.

The inventory should classify current hashes, supported legacy hashes, unrecognized formats, records missing metadata, and out-of-scope accounts. Document the snapshot timestamp and filter criteria. Compare across periods to demonstrate legacy hashes are decreasing, while explaining fluctuations caused by new accounts, account deletions, password resets, or scope changes.

## 9. Testing to Prove the Control Works

A test suite can use synthetic accounts in a controlled test environment. You do not need to create or collect real user passwords to prove flow behavior.

| Test Case | Expected Result | Evidence |
|---|---|---|
| Hash two test accounts with the same password | Different hashes due to unique salts | Test assertion or aggregate report |
| Verify correct password | Verification succeeds | Test report |
| Verify incorrect password | Verification fails | Test report |
| Hash with unsupported format | Controlled rejection and error event generated | Test report and sanitized logs |
| Valid legacy hash within support window | Verified via compatibility path | Compatibility test |
| Legacy hash after successful verification | Flagged for rehash under current policy | Test report and rehash metrics |
| Incorrect password against legacy hash | Rehash is not performed | Test report |
| Two concurrent credential update requests | Newer password change is not overwritten | Concurrency test |
| Authentication logs | Contain no passwords, hashes, salts, peppers, tokens, or OTPs | Log inspection report |

Tests should record the code version, library version, configuration, environment, execution timestamp, result, and reviewer. If a test fails, retain the remediation issue or ticket, owner, due date, and retest result. A screenshot showing PASS does not replace a test report traceable to a build or commit.

In addition to functional testing, run benchmarks under representative load. Reports should separate hash generation and verification times, p50/p95/p99, CPU, memory, concurrency, and environment limits. Do not adopt benchmark parameters as production configuration until reviewed and approved.

## 10. Change Management and Exceptions

Any change to algorithm, parameters, library, or hash format requires a change record. The change record should state the reason, risks, affected account scope, benchmark results, compatibility testing, rollout plan, rollback approach, and approver.

Common exceptions include:

- Legacy applications supporting only algorithms or formats weaker than current policy.
- Inactive accounts still holding legacy hashes.
- Imported data with unrecognized formats.
- New parameters exceeding the resource budget of a group of services.
- External vendors not yet providing sufficient technical evidence.

Each exception must have a description, justification, scope, risk assessment, compensating controls, owner, approval date, expiration date, and remediation plan. Do not allow indefinite exceptions or treat logging an exception as having mitigated the risk.

For example, if a legacy service still stores bcrypt with a low cost factor, the report must state the number of affected accounts, owning service, current verification capability, rehash or reset plan, access restriction measures, and target retirement date. Evidence in the subsequent period must show actual progress. Do not state that the system meets the new policy while the inventory still contains unhandled weak records.

## 11. Protecting Evidence Integrity and Chain of Custody

The evidence package itself is data that must be protected. If someone can modify a document after approval without leaving a trace, assessors cannot trust its contents. Apply the following measures:

- Store in a repository with role-based access control, action auditing, and versioning.
- Keep originals read-only or immutable when required by procedure.
- Compute file checksums using an appropriate cryptographic hash function, such as SHA-256, to detect whether a file was altered after collection.
- Record the creator, collector, reviewer, timestamp, and provenance.
- Document what content was redacted and the reason for redaction.
- Keep queries or scripts that generated reports under version control, and verify they do not contain secrets.
- Apply retention periods and destruction procedures per records management, privacy, and legal requirements.

The SHA-256 checksum here is used to verify the integrity of the evidence file; it is not a recommended algorithm for storing passwords. Do not confuse these two purposes. If evidence may contain personal data or confidential security details, restrict viewers and provide only the minimum necessary to auditors.

A minimal manifest might look like this:

~~~json
{
  "evidence_id": "PH-004",
  "control_id": "PASSWORD-HASHING",
  "period": "2026-Q4",
  "system": "identity-api-production",
  "artifact": "credential-inventory-summary.csv",
  "source": "approved-aggregate-report",
  "captured_at": "2026-11-29T10:30:00Z",
  "captured_by": "security-operations",
  "reviewed_by": "control-owner",
  "scope": "active-password-credentials",
  "redaction": "aggregate-only; no password or hash values",
  "integrity_sha256": "<checksum-of-evidence-file>"
}
~~~

These values are illustrative only. A manifest should not contain password hashes or direct user identifiers. The checksum must be computed on the exact artifact after redaction and stored alongside the artifact in a controlled evidence repository.

## 12. Preparing for the Audit Walkthrough

Before submitting records, the control owner should be able to answer the following questions:

1. Which policy applies to each system in scope?
2. Which specific algorithm, variant, and parameters does each policy ID in the registry map to?
3. How is it proven that production configuration matches the approved policy?
4. How are salts generated and stored? What evidence proves the salt generation mechanism?
5. How many legacy or unrecognized records exist, and what is the remediation plan?
6. Who has read access to the credential table, backups, and exports? When were permissions last reviewed?
7. On which version were the latest verification and rehash tests run, and what were the results?
8. What incidents or exceptions occurred during the period? How were they handled and approved?
9. Is the evidence reproducible, traceable to its source, and free of secrets?

If an auditor requests a sample of a real hash record, clarify the purpose and offer alternatives. Usually, you can provide a synthetic format demonstrating the algorithm and parameters, along with test results using mock accounts. Share real credential data only when justified, approved, over a protected channel, and within minimum scope per organizational procedure. Never send hash tables over email or attach them to standard tickets.

## 13. Practical Scenario: Proving the Control After a Policy Upgrade

An organization migrates its login service from `pwd-v2` to `pwd-v3`. The auditor requests evidence for the current quarter demonstrating that new passwords are created under the new policy, legacy hashes are managed, and credential data is protected.

An appropriate evidence package might include:

- The policy and registry for `pwd-v2` and `pwd-v3`, along with change approvals.
- Benchmark results and compatibility tests for the new library, algorithm, and parameters.
- Release manifest and sanitized production configuration proving the service creates hashes using `pwd-v3`.
- Aggregate inventory at period start and period end, categorizing credential counts by policy and format.
- Rehash success/failure reports reconciled against inventory changes.
- Tests for valid/invalid password verification, rehash only after successful verification, and concurrent updates.
- Database access review, backup access review, and permission check logs.
- Log inspection reports showing no passwords, hashes, salts, peppers, or tokens.
- List of open exceptions with owners, compensating controls, and remediation deadlines.

Suppose the period-end inventory still shows 4% of credentials under `pwd-v2`. You cannot conclude the control failed solely from this percentage if the policy permits supporting the legacy format during the transition period. However, the organization must demonstrate that `pwd-v2` is still verified securely during the allowed window, rehash operates upon valid logins, the count is decreasing or there is an inactive-account handling plan, and the support cutoff date has been approved. If there is no plan or owner, that is a control gap that must be recorded.

The audit conclusion should clearly distinguish how the control is designed, what evidence shows it operating, what exceptions remain, what residual risk exists, and who is responsible for remediation. Do not turn an aggregate report into a claim that all accounts have already been upgraded.

## 14. Documentation Completion Checklist

- [ ] Control scope covers the application, database, replicas, backups, and relevant export flows.
- [ ] Approved policy and an immutable policy registry exist.
- [ ] Algorithm, variant, parameters, salt, and storage format are clearly documented.
- [ ] Evidence shows production configuration matches the current policy.
- [ ] Test reports cover hash generation, verification, format errors, and rehash.
- [ ] Benchmarks reflect CPU, memory, latency, and concurrent load.
- [ ] Aggregate inventory and a plan for handling legacy hashes exist.
- [ ] Access reviews cover the credential store, backups, and exports.
- [ ] Logs and evidence packages contain no passwords, hashes, salts, peppers, tokens, or OTPs.
- [ ] Change records, an exception register, approvers, and remediation deadlines exist.
- [ ] Evidence includes provenance, timestamps, collector, reviewer, and checksums.
- [ ] Results can be reproduced without exporting real credential data.

A solid password hashing control record links policy to live configuration, test results, and operational metrics within the same period. Evidence must be sufficient to verify the algorithm, parameters, salt, verification, upgrades, and access permissions, while keeping passwords and real hash data strictly inside protected systems.
