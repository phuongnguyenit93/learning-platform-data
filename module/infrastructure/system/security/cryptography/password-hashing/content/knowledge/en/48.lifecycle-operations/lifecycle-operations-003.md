# Library Review

## Objectives

After this lesson, you will be able to evaluate a password hashing library before introducing it into a system, identify the evidence needed for security and maintainability review, verify compatibility with existing hash data, and plan a safe library upgrade. You will also know how to document a decision to accept, conditionally accept, or reject a library.

In the SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING module, the library is a direct part of the security boundary. A good library correctly implements Argon2id, bcrypt, scrypt, or PBKDF2, generates salts, encodes parameters, and verifies passwords consistently. An outdated, unmaintained library, or one with an error-prone API, can undermine the entire policy even if the application chose an appropriate algorithm.

## 1. Why Review a Password Hashing Library?

Applications generally do not implement cryptographic algorithms themselves. They call a library to generate hashes and verify passwords. The library is responsible for algorithm implementation, generating or handling salts, encoding parameters, validating formats, handling errors, and potentially invoking underlying native code.

A library must be reviewed for the following reasons:

- Implementation bugs can prevent the algorithm from behaving according to specification.
- Low-level APIs can lead applications to use static salts, weak parameters, or unsafe comparisons.
- A vulnerable release can affect every service using it.
- An unmaintained library may not receive patches when new bugs are discovered.
- Custom hash formats can create friction when switching languages, changing platforms, or upgrading libraries.
- Native code, transitive dependencies, or typosquatted packages can expand the attack surface.
- Handling of long inputs, Unicode, and parameters encoded in hashes can vary across libraries.

Reviewing a library is not just reading a version number or checking download counts. You must inspect provenance, maintenance history, APIs, configuration, compatibility, test results, and performance on real infrastructure. Review results must be tied to a specific version, a specific environment, and a specific intended use.

## 2. Accurately Identifying the Library and Dependency Scope

Before evaluating, list the components that actually participate in the password path. An application may call a high-level wrapper, which calls a native binding, which in turn uses a system library. If you only record the direct package name in the manifest, you may miss the component executing the algorithm.

The inventory should record:

| Information | What to record |
|---|---|
| Package name | Exact name in the ecosystem registry |
| Version | Currently used version and version under review |
| Publisher | Official organization or maintainer |
| Package source | Registry, repository, or internal artifact repository |
| Language and runtime | For example, Java, Go, Rust, Python, Node.js, or .NET |
| Execution component | Pure managed code, native binding, system library, or wrapper |
| Transitive dependencies | Packages and libraries pulled in |
| Consuming services | Applications, workers, APIs, or jobs calling the library |
| Intended purpose | Hashing, verification, reading old formats, or migration |
| Owner | Team responsible for updates and handling advisories |

Do not assume two packages with similar names belong to the same project. Verify the organization name, official repository, namespace, signatures, or provenance if available. Be cautious with low-adoption packages, names resembling popular libraries, forks of unclear origin, or wrappers that introduce custom formats.

Distinguish between direct libraries and transitive dependencies. For example, an application package may call an Argon2id API while depending on an outdated native library; a vulnerability in the native component can still affect the application. Retain a Software Bill of Materials (SBOM) or equivalent dependency list to know which components are present in the release.

## 3. Library Selection Criteria

A password hashing library must meet technical and operational criteria. No single score replaces risk assessment.

| Criterion | Review question | Acceptance indicator |
|---|---|---|
| Algorithm | Does it support password hashing algorithms permitted by policy? | Supports the exact variant and format required |
| API | Does it provide high-level hash/verify APIs? | Application does not manually manage error-prone cryptographic steps |
| Salt | Are salts generated automatically using a suitable random source? | Fresh salt for every hash generation |
| Parameters | Can parameters be set and read back clearly? | Policy can be configured and verified |
| Format | Does the hash carry enough information to verify? | Can identify algorithm, version, parameters, salt, and digest |
| Verification | Is there a recommended verify API? | No need to compare digests manually |
| Resource bounds | Is there a way to bound untrusted parameters and inputs? | Service cannot be forced to allocate arbitrary resources |
| Maintenance | Are there active maintainers, releases, and a vulnerability process? | Active maintenance and security advisory channel |
| Compatibility | Does it support currently stored formats and an upgrade path? | Test vectors and clear transition path exist |
| Provenance | Can the package and artifact be verified? | Download source and artifacts are traceable |

Argon2id is generally the preferred choice for new systems if the library is maintained and supported by the environment. scrypt is also a memory-hard algorithm. bcrypt and PBKDF2 may be required for compatibility with existing systems or specific compliance requirements. Algorithm selection must follow the organization's security policy and compliance requirements; library review confirms that the actual implementation satisfies that policy.

Do not choose a library simply because it supports many algorithms. A well-maintained library with a clear API supporting only a small set of appropriate algorithms can be easier to govern than a large package with unnecessary features.

## 4. Inspecting APIs and Security Behavior

Prefer high-level APIs equivalent to `hash(password, policy)`, `verify(encoded_hash, password)`, and `needs_rehash(encoded_hash, policy)`. Exact function names depend on the language and library. The API should guide the application through the proper workflow without manually assembling algorithms, salts, parameters, and digests.

**Salt generation.** Confirm the library generates a fresh random salt for every hash. Do not pass a fixed salt or use account ID, timestamp, email, or a shared configuration value as a salt. Salts do not need to be secret, but they must be sufficiently random and unique per record as required by the algorithm.

**Parameter encoding.** Verify that the output format stores or exposes the algorithm, version, parameters, salt, and digest. Self-describing formats allow the application to verify hashes after upgrading libraries or migrating languages. If the library uses a custom format, there must be clear documentation and test vectors.

**Verification.** Use the verify function recommended by the library. Do not extract the digest and compare it yourself using standard string operators. The verify API must handle safe comparison and format errors. Check the documentation or source code to understand how the library handles wrong passwords, corrupted hashes, and unsupported algorithms.

**Input parameters.** A stored hash can contain cost parameters. Do not trust any parameter merely because it appears in a hash string. An attacker might alter a record or send untrusted data into the processing path; extreme parameters can cause the application to allocate excessive memory or CPU. Use the library's parser, allowlist supported formats, and enforce reasonable resource limits before running verification.

**Password input.** Check how the library handles long passwords, byte encoding, and Unicode. Some bcrypt implementations have an input length limit in bytes; some bindings may truncate or reject differently. Understand the exact behavior to prevent two different passwords from being treated as identical due to silent truncation. If the application supports Unicode, normalization and encoding rules must be consistent across all flows.

**Pepper.** If the application uses a pepper, check how the library supports integration and whether the application must perform an extra step itself. Peppers must be managed outside the database with access control, rotation, and recovery plans. Do not treat a library parameter named "secret" as proof that the pepper is managed securely.

## 5. Evaluating Cryptographic Implementation Quality

Prefer libraries with a trustworthy track record, reviewed by relevant communities or experts, with test vectors and documented limitations. If an independent audit exists, read its scope, audited version, date performed, and open findings. An old audit does not automatically prove the current version is bug-free.

Inspect:

- Official test vectors or reference test suites for the algorithm.
- Tests for malformed formats, empty inputs, long passwords, and boundary parameters.
- Compatibility tests across library versions or languages.
- Fuzz testing or parser tests if the library processes hash formats from stored data.
- Whether error handling and messages avoid leaking internal details.
- Whether verification timing comparison is implemented appropriately.
- Whether native code and bindings are updated alongside the main library.

Do not conclude a library is safe simply because its repository has many tests. Check which version the tests run against, whether tests cover the APIs the application calls, whether they run in CI, and whether results are recent. Algorithm tests do not replace application integration tests, where bugs can arise from configuration, metadata storage, or data handling.

If the source code is public, reading it helps understand the execution flow, though it does not replace specialized cryptographic review. Avoid modifying algorithms yourself or adding new cryptographic wrappers without proper review.

## 6. Maintenance, Lifecycle, and Vulnerability Response

A library that is suitable today can become a risk if maintenance stops. Check:

- Does the project have active maintainers and a security contact channel?
- Is there a vulnerability disclosure policy and private reporting instructions?
- Is the version in use still supported?
- Is there a history of security patches and clear release notes?
- Are there compatibility commitments or a deprecation policy?
- Are transitive dependencies still supported?
- Can CVEs or advisories from the publisher and registry be tracked?

High release frequency does not automatically mean high quality, and infrequent releases do not automatically mean abandonment. Look at issue response times, changelog quality, review activity, maintainers, and the support status of the version in use.

Assign an owner to track advisories. When a vulnerability arises, assess impact based on version, configuration, API call paths, and exploitability in the real environment—not just the CVSS score. Document the decision: update immediately, apply temporary mitigations, replace the library, or accept risk for an approved duration.

An unsupported library requires a retirement plan. The plan must account for stored hash formats, compatible verification capability, transition duration, and inactive account cohorts. Do not remove the old library before the application can validly verify or handle remaining legacy records.

## 7. Verifying Provenance and the Software Supply Chain

Cryptographic libraries are sensitive components, so packages must be verified to come from the right source without substitution.

Steps to consider:

1. Identify the project's official repository and package registry.
2. Verify package name, namespace, maintainers, and release history.
3. Use a lockfile to pin versions and resolved dependencies.
4. Verify checksums, signatures, or provenance if supported by the ecosystem.
5. Store an SBOM or dependency list for released artifacts.
6. Scan advisories and vulnerabilities in both direct and transitive dependencies.
7. Check the build, publishing process, and package release permissions.
8. Monitor for unusual changes in dependencies, maintainers, or repositories.

Do not install a package simply because it is the top search result with a name similar to the official library. Avoid downloading binaries from unknown sources, using untraceable build files, or using unevaluated forks. If the library has native components, record the platform, binary version, and build source; behavior can vary across Windows, Linux, macOS, or CPU architectures.

An SBOM tells you which components are in an artifact, but does not by itself prove a package is safe. It must be combined with provenance, support status, scan results, build process checks, and configuration verification.

## 8. Hash Format Compatibility and Existing Data

Before upgrading or replacing a library, understand the hash formats currently stored. A self-describing format typically contains the algorithm name, version, parameters, salt, and digest. Some systems use external metadata or custom formats; in those cases, the exact mapping must be known.

Build a compatibility matrix:

| Existing data | Current library | New library | Questions to answer |
|---|---|---|---|
| Argon2id encoded hash | Verifiable | Verifiable or not? | Are the version and format decoding compatible? |
| bcrypt hash | Verifiable | Verifiable or not? | Are the prefix and input limits supported properly? |
| scrypt hash | Verifiable | Verifiable or not? | Are memory/time parameters read accurately? |
| Custom PBKDF2 metadata | Verifiable | Verifiable or not? | Are PRF, iteration count, salt, and output length complete? |
| Legacy format | Possibly readable only by old library | Is there an adapter or separate verify path? | Is there a retirement plan and deadline control? |

Use synthetic test vectors to verify that the new library can verify old formats. Do not copy production hashes into test repositories or send them to vendors. Create fixtures using dummy passwords, synthetic test salts, and hashes generated by the current library in a test environment.

Hashes cannot be properly upgraded by feeding the old hash string as the password input to a new algorithm. Only when a user verifies successfully does the application have the original password in request memory to generate a hash under the new policy. Therefore, migrations usually combine temporary support for verifying old formats with rehash-on-login. Inactive accounts require a separate plan.

## 9. Benchmarking and Resource Testing

A library may be functionally correct yet unsuitable for the service's infrastructure or load. Benchmarks must be measured on hardware configurations close to production using the exact library version planned for deployment.

Measure at minimum:

- Hash generation and verification times separately.
- p50, p95, and p99 latency under normal and expected concurrent load.
- CPU, memory, and number of requests that can be processed in parallel.
- Behavior when inputs are excessively long or hashes contain out-of-bounds parameters.
- Impact of runtime, native bindings, and CPU architecture.
- Startup or library loading time if it affects autoscaling.

For Argon2id and scrypt, pay special attention to memory per verification and concurrency. For bcrypt and PBKDF2, evaluate CPU cost as cost or iteration count increases. Do not use benchmark results from a developer machine to extrapolate production load. Record machine type, CPU, RAM, OS, runtime, concurrent requests, test duration, and hash configuration.

Set resource and latency thresholds for the service. If a new library increases p99 or exceeds memory budgets, evaluate concurrency limits, worker configuration, infrastructure upgrades, or alternative options. Do not arbitrarily lower security parameters to achieve target latency without updating policy and obtaining risk approval.

## 10. Pre-Approval Review Process

A review process can follow these steps:

1. **Define requirements.** Record algorithm, runtime, platform, hash format, and compatibility requirements.
2. **Verify provenance.** Inspect repository, maintainers, registry, signatures, or provenance.
3. **Evaluate maintenance.** Check supported versions, advisories, changelogs, vulnerability disclosure process, and dependencies.
4. **Evaluate API.** Confirm salt generation, hashing, verification, parameter reading, and error handling.
5. **Evaluate security.** Inspect test vectors, parser tests, resource bounds, and input behavior.
6. **Test compatibility.** Use synthetic fixtures representing all currently supported hash formats.
7. **Benchmark.** Measure performance and resources under expected load.
8. **Integration testing.** Run in a staging environment with production-like configuration.
9. **Record decision.** Accept, accept with conditions, or reject, with rationale and owner.
10. **Post-deployment monitoring.** Track advisories, verification errors, latency, and upgrade plans.

Not all criteria need equal weight. For libraries on the password verification path, provenance, maintainability, verification behavior, resource bounds, and data compatibility are critical criteria. If a mandatory criterion fails, do not offset it with high scores on less important criteria.

## 11. Documenting the Review and Decision

A review record should provide enough detail for others to understand why the library was chosen and what conditions must be maintained.

| Record field | Content |
|---|---|
| Library ID | Exact package name and namespace |
| Version reviewed | Evaluated version |
| Algorithm/purpose | Algorithm and intended usage |
| Source/provenance | Repository, registry, signatures, or provenance |
| Maintenance status | Maintainers, supported versions, checked advisories |
| API review | Hash, verify, salt, format, error handling |
| Compatibility | Verified old formats and unsupported cases |
| Benchmark | Latency, CPU, memory, and concurrency results |
| Dependencies | Direct dependencies, transitive dependencies, and SBOM |
| Findings | Risks, gaps, and remediation measures |
| Decision | Accepted, accepted with conditions, or rejected |
| Owner/review date | Responsible owner and next review date |

Decision example:

~~~text
Library: password-hasher-wrapper
Version reviewed: 4.2.1
Purpose: Argon2id hash and verify
Source: Official package registry linked to the project repository
Compatibility: Existing Argon2id and bcrypt fixtures verified
Security review: No unresolved critical advisory found in the review date
Performance: Meets the approved latency and memory budget in staging
Conditions:
- Keep the current lockfile and SBOM in the release record.
- Review transitive native dependency updates before production rollout.
- Reassess when a security advisory is published or support status changes.
Decision: ACCEPTED WITH CONDITIONS
Owner: Identity Platform
Next review: Next scheduled dependency review
~~~

This is an illustrative template, not a review result for a real package. Do not record "no vulnerabilities" without checking advisory sources, versions, and the check date. Explicitly note evidence limitations and open conditions.

## 12. Upgrading a Library Safely

Upgrading a password hashing library requires coordinating changes across dependencies, code, policy, and credential data.

An upgrade plan should include:

**Establish a baseline.** Record the current library version, algorithm, hash format, policy ID, record counts per version, and consuming services. Identify whether any records can only be verified by the old library.

**Evaluate the new release.** Read release notes, advisories, API changes, native dependency updates, input limits, and format behavior. Do not assume a patch version bump never impacts data.

**Test compatibility.** Run synthetic test vectors for all supported formats. Check correct/incorrect password verification, parse errors, rejected parameters, and behavior with long/Unicode passwords.

**Deploy verification first.** If necessary, release a version capable of verifying both old and new formats before starting to generate new hashes. Retain the old verification path for the approved transition period.

**Enable new hash generation.** After confirming compatibility, switch registration, password change, and password reset to the new policy. Monitor errors and performance during staged rollout.

**Rehash on login.** After password verification succeeds, check if the record needs upgrading. Generate a new hash from the verified password, then update conditionally to avoid overwriting concurrent changes. Do not log passwords or hashes.

**Reconcile inventory.** Track hash counts under old and new policies. Only remove support for old formats after remaining records have been handled per plan, including inactive accounts.

**Close the change.** Archive release records, test results, benchmarks, post-deployment inventory, encountered errors, and approval to retire the old library.

If upgrading to address a critical vulnerability, the transition timeline must be based on risk assessment and impact severity. It may be necessary to disable a processing path, restrict features, or require password resets for affected cohorts. Do not wait for natural rehash completion if the vulnerability puts existing data at high risk.

## 13. Pseudocode Example Using Application Abstraction

Applications should isolate the specific library behind a small abstraction so dependencies can be reviewed and replaced in a controlled manner.

~~~python
class PasswordService:
    def hash_new_password(self, password):
        return approved_hasher.hash(
            password,
            policy=current_policy,
        )

    def verify_password(self, encoded_hash, password):
        parsed = approved_hasher.inspect(encoded_hash)

        if parsed is None or not policy_registry.is_supported(parsed):
            raise UnsupportedPasswordHash()

        enforce_hash_parameter_limits(parsed)
        return approved_hasher.verify(encoded_hash, password)

    def needs_upgrade(self, encoded_hash):
        parsed = approved_hasher.inspect(encoded_hash)
        if parsed is None or not policy_registry.is_supported(parsed):
            raise UnsupportedPasswordHash()

        return approved_hasher.needs_rehash(
            encoded_hash,
            policy=current_policy,
        )
~~~

This is pseudocode. Actual APIs must be verified against library documentation. Principles to preserve:

- Use only approved libraries and versions.
- Current policy is centrally configured and versioned.
- Hashes are parsed using official APIs.
- Formats and parameters must belong to the supported set.
- Parameters are bounded before running resource-intensive verification.
- Passwords never appear in logs or exception messages.
- The library can be swapped after re-running the compatibility test suite.

Do not over-engineer the abstraction or re-implement algorithms inside the wrapper. The goal is to standardize invocation and policy while clarifying the dependency boundary.

## 14. Practical Scenario: Unmaintained Library

A service uses an old hashing library. The repository has had no new releases for a long time, maintainers do not respond to security issues, and a native dependency has reached end-of-life. The service still generates bcrypt hashes and verifies normally.

Evaluate using these questions:

1. Does the current version have any advisories or known bugs affecting the APIs in use?
2. Can package provenance and native dependencies be verified?
3. Are stored hash formats supported by a replacement library?
4. Do synthetic test vectors exist for all current variants and parameters?
5. Can the new library be rolled out in phases, keeping legacy verification while creating new hashes?
6. How will accounts that do not log in during the transition window be handled?
7. Who approves the temporary support window and residual risk?

A sound plan is to select a replacement library with clear provenance and active maintenance, inspect its API and format handling, build compatibility fixtures, benchmark in staging, deploy verification capability first, and then switch hash generation and rehash-on-login. Track inventory until no records require the old library. If an actively exploited vulnerability exists, add emergency mitigations based on impact assessment and do not treat long-term migration as an immediate fix.

## 15. Library Review Checklist

- [ ] Exact package, version, publisher, and artifact source have been identified.
- [ ] Direct dependencies, transitive dependencies, and native components have been checked.
- [ ] The library is actively maintained and the version is supported.
- [ ] An advisory feed and vulnerability response process exist.
- [ ] High-level hash/verify APIs are used as recommended.
- [ ] Salts are randomly generated uniquely per hash.
- [ ] The storage format preserves complete algorithm, version, parameters, salt, and digest.
- [ ] Limits exist for untrusted formats and parameters.
- [ ] Behavior with long passwords, Unicode, and byte limits is understood.
- [ ] Test vectors and compatibility tests exist for existing data.
- [ ] CPU, memory, latency, and concurrency have been benchmarked.
- [ ] Lockfile, SBOM, and appropriate package provenance evidence exist.
- [ ] Review decision, findings, acceptance conditions, and owner are documented.
- [ ] An upgrade, rehash, and inactive-account handling plan exists.
- [ ] Next review date and early review triggers are defined.

Password hashing library review is a continuous activity across the application lifecycle. Any change in version, dependency, runtime, or hashing policy can affect security and the ability to verify legacy data. When decisions rely on provenance, maintenance, APIs, compatibility, benchmarks, and test evidence, organizations can keep reliable libraries and upgrade without disrupting existing accounts.
