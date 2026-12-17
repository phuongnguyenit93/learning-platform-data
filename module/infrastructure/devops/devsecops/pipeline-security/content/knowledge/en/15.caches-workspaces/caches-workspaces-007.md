# Never Using a Cache Hit as Proof of Verified Results

In the `DEVSECOPS_PIPELINE_SECURITY` module, caching reduces dependency download, compilation, and intermediate data processing times. A cache hit only indicates the system found data stored under a matching key or restore scope. It does not prove tests ran for the current commit, vulnerabilities were assessed against the latest database, current policy was applied, or the artifact about to be released is the exact content that was inspected.

Risk arises when a pipeline uses caches to skip security gates, restoring an old `passed.json` or scan report and marking the job successful. That report might belong to another source revision, another artifact digest, another scanner version, or an outdated rule set. Even when a cache key includes the commit SHA, scan results can still go stale because vulnerability databases and policies change independently of source.

The principle of this lesson is **caches may accelerate computation, yet verification evidence must be generated or re-verified for the exact target, exact tool, exact policy, and exact time**. When reusing computed results, the pipeline must prove input completeness, output integrity, producer origin, trust scope, and freshness. If it cannot prove these, re-run the check or reject the gate.

## 1. Distinguishing cache hits, computed results, and verification evidence

These three concepts are often conflated in pipelines:

- **Cache hit:** the cache backend locates an entry by key, prefix, or platform lookup rules and restores the data.
- **Computed result:** a file or output created by a prior run, such as an object file, test report, scan JSON, or SBOM.
- **Verification evidence:** a verifiable record showing that a specific check was performed or validly reused for an identified target, by a specific tool and policy, with traceable outcomes.

A cache hit does not automatically prove the other two concepts. Cache services typically do not know which test runner created files in an entry, which image digest a report maps to, or which vulnerability dataset the scanner used. Keys can match while contents are miswritten; contents can be accurate yet stale; reports can be valid yet inapplicable to the current artifact.

| Scenario | Can caching help? | Can a cache hit count as gate pass? |
|---|---|---|
| Re-downloading lockfile-pinned packages | Yes | No; package manager must still verify integrity and install per lockfile |
| Reusing compiler objects by full inputs | Yes | No; cache hit is only a build optimization, required gates still run |
| Restoring test report from prior commit | Can store for reference | No; report must bind to exact source/test config with valid evidence |
| Restoring `scan-passed.json` by branch name | Can occur | No; branch name identifies neither artifact, scanner, nor policy |
| Reusing freshness-checked vulnerability DB | Yes | Only when scanner verifies version/age and still scans current artifact |
| Restoring old SBOM by mutable tag | Can occur | No; SBOM must bind to digest of the artifact under review |
| Reusing signed attestation for same artifact digest | Possible | Possible, if signature, signer, subject, claims, policy, and freshness are all verified |

### Evidence must state explicitly what occurred

A job `success` badge is insufficient without knowing whether the job actually ran the scanner or merely restored an old file. Evidence must specify the check, inspected subject, tool/version, policy/rule set, timestamp, data source, and executing identity. If a result is reused from an earlier computation, explicitly record it as reused, its origin, and why it remains valid.

## 2. Why an accurate cache key is still insufficient

Cache keys typically represent a pre-selected subset of inputs. Omitting an input that affects results allows the key to remain unchanged even when results must be recomputed. When external inputs change, source-based keys can also stay unchanged.

For example, a key containing only the commit SHA fails to reflect:

- Scanner version, plugins, or rule sets.
- Vulnerability databases, threat feeds, or advisory snapshots.
- Policy versions, thresholds, and exception lists.
- Build flags, target platforms, compilers, or runtimes.
- Test harnesses, fixtures, environment variables, and service dependencies.
- Base image digests or resolved packages.
- Identity/permission contexts and trust domains.
- Maximum duration a result is allowed to be reused.

A lockfile hash cannot represent a vulnerability database updated daily. A source hash cannot represent a policy that just changed. A workflow hash cannot represent an artifact replaced post-build. Therefore, each result type needs its own defined input set and freshness conditions.

### Keys locate data; policies determine validity

Keys help find an entry. Policies decide whether that entry may be used for the current purpose. Never let cache lookup rules become security gate acceptance rules.

## 3. Checks that must not be skipped solely on a cache hit

The following checks generally must execute for the current source or artifact:

| Check | Why re-execution or independent verification is required |
|---|---|
| Mandatory unit/integration tests | Source, tests, fixtures, or environments may change; old reports do not prove current commit ran |
| SAST | Rule sets, engines, and source can change; incremental caches must be tool-managed and produce fresh results for current revision |
| Secret scanning | Secrets can be added, moved, encoded, or match new rules; old cached reports miss new changes |
| Dependency/SCA scan | Advisory databases and policies change independently of lockfiles |
| Container/image scan | Must scan exact image digest; image tag or name is insufficient |
| IaC/configuration scan | Modules, providers, policies, and target environments can change |
| License/compliance check | License catalogs, exceptions, and legal rules can be updated |
| SBOM validation | SBOM must describe exact artifact digest and current generator/schema |
| Provenance verification | Must verify attestation, signer, subject digest, and trust policy for current artifact |
| Release approval | Approvals must bind to exact digest and environment, not just version name |

Some tools offer formal incremental analysis or task caching. These can reduce computation if the tool guarantees input tracking and emits fresh results for the current revision. Still, the pipeline must verify execution records, report identity, coverage, and gate status. Never skip a job solely because a report file exists.

## 4. Risks of caching pass/fail status

Files such as `passed`, `scan-ok`, `test-success`, `policy-approved.json`, or similar markers are especially dangerous when used as skip conditions. A file can exist even though the job that created it checked different source, used an older scanner, or ran in a different permission environment.

Anti-pattern example:

```yaml
steps:
  - uses: actions/cache/restore@<FULL_COMMIT_SHA>
    id: old-scan
    with:
      path: .ci-cache/scan-passed.json
      key: scan-${{ github.ref_name }}

  - name: Run scanner only on cache miss
    if: steps.old-scan.outputs.cache-hit != 'true'
    run: ./ci/scan.sh

  - name: Mark gate passed
    run: test -f .ci-cache/scan-passed.json
```

This pattern fails because keying by branch name does not bind the report to source SHA, artifact digest, scanner version, database, policy, or signer. A cache hit can skip the scanner and check only file existence.

Equally dangerous variants:

- Using cache keys named after the `latest` tag or `main` branch.
- Caching test reports and skipping tests whenever the report is present.
- Caching `exit-code=0` or a `gate-passed` marker.
- Comparing only file timestamps without verifying producer origin.
- Using cached reports written by pull requests inside release jobs.
- Letting `continue-on-error` or `always()` pass gates even when scanners failed to run.

Never store security decision state as an arbitrary file and treat that file as authority. To store evidence, use an attestation/report system with schemas, signatures, digests, and verifier policies.

## 5. Binding results to exact source and artifacts

Verification results must bind to immutable subjects. For source, use repository URI and commit SHA; for containers/packages/files, use digests; for configurations, use digests of affecting files/parameters.

A result record should identify:

- Repository/project and source commit SHA.
- Build definition/workflow revision and invocation ID.
- Artifact subject name and digest if inspecting an artifact.
- Exact scanner/test runner and version.
- Rule set/policy version or digest.
- Vulnerability/advisory database version, digest, or snapshot timestamp.
- Resolved inputs/materials, including lockfiles, base images, and dependency digests where relevant.
- Start/end timestamps and execution status.
- Findings, severities, coverage, and technical errors.
- Identity issuing the report/attestation and evidence location.

Never record only branch or version strings. Branches can move; tags can be reassigned; versions can be republished if registries lack immutable locks. If an artifact is repackaged or re-signed so its digest changes, scan/approval results tied to the old digest do not automatically apply to the new digest.

### Result binding example

```text
source = repo:acme/payments-api@<COMMIT_SHA>
artifact = registry.example.internal/payments/api@sha256:<IMAGE_DIGEST>
scanner = image-scanner@<VERSION>
rules = security-policy@sha256:<POLICY_DIGEST>
database = vuln-db@sha256:<DATABASE_DIGEST>
invocation = ci://runs/<RUN_ID>/jobs/image-scan
result = PASS
```

This is an illustrative identification model. Production systems require standardized report/attestation schemas and evidence storage with appropriate access controls, retention, and auditing.

## 6. Freshness of security results

Freshness depends on more than source revision. A result can still match source while no longer being current relative to security data or policy.

Independent sources of change include:

- Vulnerability databases, vendor advisories, and threat intelligence.
- Scanner engines, parsers, plugins, and rule packs.
- Security baselines, severity thresholds, and policy exceptions.
- Banned package/registry lists or license policies.
- Trust roots, signer revocations, and builder allowlists.
- Certificates, issuers, and attestation verification policies.
- Deployment environments and runtime configurations.

Each evidence type needs freshness rules. For instance, an SCA report might require a vulnerability database no older than an organization-defined window; a signed attestation might require checking signer/revocation status at verification time; a test report might require exact matching of source/test configuration with no TTL substituting for revision matching.

### Never apply one generic TTL to all evidence

TTL is a useful constraint, yet insufficient alone. A one-hour-old report is useless if it belongs to a different digest. A several-day-old report might remain valid for a deterministic check if all inputs are immutable and policy permits; conversely, vulnerability scans may require immediate re-runs when critical advisories drop. Freshness must be defined per check type and risk.

## 7. Caching scanner data differs from caching scanner results

Scanner reference data can be cached to reduce download load, yet distinguish clearly:

- **Scanner database/cache:** reference data the scanner queries, such as vulnerability DBs or rule packages.
- **Scan result/report:** the outcome a scanner computed over a specific source/artifact.

Caching a database never justifies skipping the scan. The scanner must still run against the exact target, verify database version/age, and record the database snapshot used. Cached reports must be treated as separate evidence and reused only when all validity conditions are verified.

Safe flow example:

1. Restore vulnerability database cache by scanner/database version.
2. Verify database timestamp, digest, or freshness metadata per scanner.
3. If the database is stale or unverifiable, update or fail closed per policy.
4. Scan the current artifact by immutable digest.
5. Record new report, scanner version, database identity, and artifact digest.
6. Evaluate current policy and issue invocation-bound evidence.

Never use a commit-SHA cache key to decide whether a vulnerability database is fresh. Security datasets change without source commits changing.

## 8. Conditional caching for tests and build tasks

Some build systems support task caches or remote build caches. These can skip task execution when inputs match prior runs. For deterministic output tasks like compilation, this can be a valid optimization if input tracking is complete and caches are protected. For security checks, tests with side effects, or external-service dependencies, greater caution is required.

Before permitting task caching, verify:

- All source, tests, fixtures, configs, environments, and dependencies affecting results are declared as inputs.
- Outputs are well-defined and exclude secrets or out-of-task state.
- The task is deterministic or has proven reuse semantics.
- No network calls, wall-clock time, randomness, external services, or hidden state alter results untracked by the task engine.
- Cache writers and readers belong to proper trust domains.
- The build system verifies entry integrity and task keys.
- Evidence explicitly records whether the task executed or reused outputs.

### Environment-dependent tests

Integration tests depending on databases, service versions, feature flags, test data, or wall-clock time can produce different outcomes even when source is unchanged. Caching such test results easily creates false passes. Re-run tests or construct hermetic test environments with fully identified inputs.

### Incremental static analysis

Incremental SAST can analyze only changed files using a prior state database. Verify the tool correctly handles merge bases, renames/deletes, generated code, and rule updates. When scanners/rule sets change, invalidate incremental state or run full scans per policy. Final reports must cover the entire current source revision, not only diffs when release policy mandates full coverage.

## 9. Caches and test reports in CI

Test reports may be stored as artifacts for investigation, yet old reports should never serve as signs that tests ran in the current run.

A sound pipeline:

- Caches dependency/tool downloads to cut setup time.
- Builds/tests against current source and test configuration.
- Emits fresh reports in a run-specific directory.
- Binds reports to source SHA, test suite/version, environment, and invocation ID.
- Uploads reports as artifacts with appropriate retention and access controls.
- Marks required checks successful only when test steps run or build-system-verified reuse meets policy.

If an organization permits task result reuse, records must distinguish `executed` from `reused`. Never forge current run timestamps onto cached results; never attach new run IDs to old reports without explicit provenance relationships.

## 10. Caches and SAST/secret scanning

SAST and secret scanning can use caches to speed up parsing or incremental analysis. However, changes to source, rules, scanners, baselines, or ignore lists can alter outcomes.

Requirements:

- Final reports must reference current source commit and scanner/rule versions.
- New files, renames, deletes, and generated sources must be handled accurately.
- Changes to `.gitignore`, scanner configs, suppressions, and baselines must trigger review.
- Rule updates must invalidate caches or re-analyze affected scopes.
- Secret scans must examine history/working trees per policy goals; never use old reports to skip new files.
- Suppressions must have owners, reasons, and expirations; never cache `no-findings` markers.
- When incremental state is missing or untrusted, run a full scan.

A SAST report showing `0 findings` only has meaning when proving the scanner evaluated the required scope using the required rule set. A cache hit does not prove coverage.

## 11. Caches and SCA/dependency scanning

SCA depends on both the dependency graph and advisory feeds. A lockfile can remain unchanged while a new vulnerability is published. Caching SCA results by lockfile hash without accounting for database/policy versions therefore creates false assurance.

An SCA evidence record must bind:

- Repository/source SHA and lockfile digest.
- Resolved dependency graph, package versions, and checksums where available.
- Scanner/version and rule/policy version.
- Advisory database identity, digest, or timestamp.
- Platform/target when dependencies vary by OS/arch.
- Scan timestamp, outcome, and applied exceptions.

When advisory databases change, re-run evaluation over the current dependency graph or prove outcomes were recomputed against the fresh database snapshot. Package metadata and database downloads may be cached to save bandwidth, yet the scanner must still evaluate the graph under current policy.

## 12. Caches and container/image scanning

Container images must be identified by digest. Never bind scan results solely to the `latest` tag, image name, or version string.

- Scan the exact digest of the image being promoted/deployed.
- Record scanner version, database version, config, platform, and timestamp.
- If image layers or manifests change, the digest changes and requires rescanning.
- When vulnerability databases or policies exceed freshness thresholds, re-evaluate stored digests.
- If the scanner uses layer caches, confirm the engine still aggregates a complete report for the entire image without missing new/changed layers.
- Never pull `scan-passed` markers from caches to skip image scans.
- Bind reports to subject digests and store as immutable evidence.

When a multi-architecture image has a manifest list and multiple platform-specific manifests, define whether scan policy applies to the manifest index, each child manifest, or both. Avoid scanning one platform and applying the result to another image.

## 13. Caching SBOMs and compliance results

An SBOM lists an artifact's components. An SBOM cached by source SHA may fail to match the final artifact if build outputs, packages, base images, or packaging steps changed.

Requirements:

- SBOMs must be generated or verified for the exact artifact digest.
- Record generator/tool version, format/schema, and discovered materials.
- If the artifact digest changes, generate a new SBOM or prove the SBOM applies accurately.
- If license policies or banned lists change, re-run compliance evaluation on the current SBOM.
- Store SBOMs separately as access-controlled artifacts/evidence; never treat cache entries as release records.
- If reusing an SBOM, verify subject digest, generator identity, material completeness, and policy freshness.

An old SBOM can remain useful for comparison, yet does not automatically prove the current artifact has identical components. A license pass can become invalid when policies or exceptions change.

## 14. Caching provenance and signatures

Signed provenance/attestations can be stored and retrieved as evidence, yet never trusted solely because they sit in a cache. Verifiers must check signatures, issuers, signer identities, builder IDs, subject digests, source revisions, build definitions, materials, and policies.

When re-verifying:

1. Compute or obtain the digest of the artifact under review.
2. Fetch attestations by subject digest from an origin-verified store.
3. Verify signature and trust root; check issuer and certificate identity.
4. Check builder identity and workflow/build definition revision.
5. Check source/materials/parameters against release policy.
6. Check signer revocation, trust policy version, and time requirements if applicable.
7. Store fresh verification results or references to verified attestations.

If an attestation is signed and all claims are immutable, that attestation may be reused for the same digest per policy. Still, deployment decisions must check current policy, signer trust, and revocation status; an old cached record is not a verifier.

## 15. Pipeline architecture: cache dependencies, always produce proper evidence

The diagram illustrates placing caches in a pipeline while keeping verification steps at the proper points:

```mermaid
flowchart TD
    A[Checkout source SHA] --> B[Restore dependency cache]
    B --> C[Verify lockfile/package integrity]
    C --> D[Build artifact]
    D --> E[Compute artifact digest]
    E --> F[Run tests and security scans]
    F --> G[Generate SBOM and provenance]
    G --> H[Verify evidence and current policy]
    H --> I{All gates pass?}
    I -->|No| J[Reject release]
    I -->|Yes| K[Approve and promote same digest]
    K --> L[Verify digest/evidence before deploy]
```

Caches reduce time during dependency downloads or freshness-verified scanner data loads. Gates produce evidence for the current source/artifact. If the pipeline uses incremental task caches, results need execution/reuse metadata and policy acceptance before the job succeeds.

## 16. GitHub Actions example: cache dependencies, never cache scan results

The example restores a package download cache, installs dependencies per lockfile, and always runs tests/scans on the current run's artifact. Action SHAs are placeholders to be replaced with verified full commit SHAs.

```yaml
name: verify-current-build

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<CHECKOUT_COMMIT_SHA>

      - name: Restore npm download cache
        uses: actions/cache/restore@<CACHE_COMMIT_SHA>
        with:
          path: ~/.npm/_cacache
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('package-lock.json') }}

      - name: Install locked dependencies
        run: npm ci

      - name: Run tests for this revision
        run: npm test

      - name: Build current artifact
        run: npm run build

      - name: Scan current artifact
        run: ./ci/scan-current-artifact.sh

      - name: Save dependency download cache
        if: success()
        uses: actions/cache/save@<CACHE_COMMIT_SHA>
        with:
          path: ~/.npm/_cacache
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('package-lock.json') }}
```

The example never caches `test-results`, `scan-passed.json`, or gate state. The scan script must capture artifact digest, scanner version, database freshness, and policy version, and fail whenever unable to verify them. For untrusted pull requests, run on isolated runners without publish/deploy secrets. If a dependency cache holds sensitive data or fails integrity policy, do not use that path.

## 17. Example freshness conditions for reports

If an organization has valid reasons to reuse reports, the verifier must check multiple conditions before allowing reuse. Pseudocode:

```python
def reusable_scan_evidence(evidence, current):
    return all([
        evidence.subject_digest == current.subject_digest,
        evidence.source_commit == current.source_commit,
        evidence.scanner_id == current.scanner_id,
        evidence.scanner_version == current.scanner_version,
        evidence.policy_digest == current.policy_digest,
        evidence.database_digest == current.database_digest,
        evidence.scope_digest == current.scope_digest,
        evidence.result == "PASS",
        evidence.signature_verified,
        evidence.signer_identity in current.allowed_signers,
        evidence.created_at >= current.minimum_evidence_time,
    ])
```

This pseudocode describes conditions; it is not a production implementation. Real systems must parse schemas safely, verify signatures before trusting fields, check time against trusted clocks, handle revocation, and determine `minimum_evidence_time` by check type. Never read a `signature_verified` boolean from inside the evidence file itself; the verifier must compute that result independently.

Even when a report meets reuse conditions, policy may require scheduled re-scans, re-scans after emergency advisories, or re-scans before production deployment. Whenever digest/version/time cannot be determined or signer trust is missing, return `NOT_REUSABLE` and re-run the check.

## 18. Fail-closed rules and error handling

A gate must never flip to pass on a cache miss, scanner error, or unverifiable report.

| Scenario | Safe behavior |
|---|---|
| Cache miss | Run computation/scan normally |
| Cache hit whose key omits critical inputs | Do not reuse results; re-run |
| Report lacks subject digest | Reject reuse |
| Report digest differs from current artifact | Reject and re-scan |
| Scanner/database/policy version unknown | Reject report; update or fail gate |
| Report exceeds policy age limit | Re-run check |
| Invalid signature or untrusted signer | Reject evidence and investigate origin |
| Cache backend unavailable | Run uncached if possible; keep security gates intact |
| Scanner unavailable | Fail gate or route to approved exception workflow; never auto-pass |
| Cached report written by low trust domain | Reject reuse in privileged jobs |
| Findings exceed severity threshold | Reject release per policy |
| Evidence valid yet current policy changed | Re-evaluate under new policy |

Never use `continue-on-error`, `|| true`, `always()`, or cache fallbacks to mask scanner errors. If the organization permits operational exceptions during scanner outages, exceptions must have human approvers, expiration times, artifact scopes, and audit records; never derive exceptions automatically from cache hits.

## 19. Testing reuse and bypass paths

Tests must prove caching cannot defeat gates. Use mock artifacts/commits in a sandbox environment and test both allow and deny cases.

| Scenario | Expected result |
|---|---|
| Dependency cache hit, valid lockfile | Install dependencies per lockfile; tests/scans still run |
| Cached report belongs to old commit | Not reused for current commit |
| Cached report belongs to different image digest | Rejected |
| Same source SHA, scanner rule set changed | Invalidated/re-scanned per policy |
| Same source SHA, newer vulnerability DB | Re-evaluated against new DB |
| Policy threshold changed | Old pass result not reused |
| Attestation matches digest, trusted signer | Re-verifiable under current policy |
| Attestation signer revoked | Rejected |
| Cache written by pull request | Release job does not use as evidence |
| Scanner fails or times out | Gate fails/blocks, does not substitute cached marker |
| Report file states `PASS` without signature | Rejected |
| Artifact altered after scan | Digest mismatch; re-scanned |
| Intentional cache key collision or broad restore prefix | Integrity/source/trust checks block reuse |
| Cache backend unavailable | Uncached yet security gates still execute |

### Coverage testing

- Modify one source file and confirm tests/SAST recognize the new revision.
- Modify test fixtures/configs and confirm task caches do not return wrong outcomes.
- Modify scanner/rule/database versions and confirm freshness logic triggers.
- Modify an image layer and confirm subject digest changes.
- Modify policy exceptions/thresholds and confirm old reports do not auto-pass.
- Inject a `passed` marker into a mock cache and confirm the pipeline ignores it.

## 20. Observation, auditing, and storing evidence

Audits must clearly separate cache hits from execution and verification. Record:

- Cache key, cache scope, hit/miss, writer identity, and reader identity.
- Source repository, commit SHA, workflow revision, and invocation ID.
- Inspected artifact subject digest.
- Test/scanner tool, version, and config/rule/policy digest.
- Database/advisory snapshot and timestamp if applicable.
- Task state: `executed`, `incrementally evaluated`, `reused`, or `skipped`; reason and task key.
- Report/evidence URI, digest, signer identity, and verification outcome.
- Gate decision, policy version, exceptions/approvals, and deployment reference.
- Start/end timestamps, technical errors, and reasons for re-runs.

Never record secrets, tokens, or customer data in reports/audits. Protect logs and evidence from unauthorized modification/deletion. Retain reports in line with artifact lifecycles and investigation needs; cache TTL is not a retention policy for release evidence.

### Distinguishing operational logs from release evidence

Logs tell what happened during a run; structured evidence lets verifiers validate claims. Logs can rotate or have restricted access, whereas release attestations/reports must be stored by digest with explicit retention. Never rely solely on a `Cache restored successfully` line to prove a gate passed.

## 21. Quality metrics

Measure cache effectiveness alongside gate reliability:

- Cache hit rate by data type, without mixing dependency caches with evidence caches.
- Percentage of security gates that actually executed or had verified reuse.
- Percentage of reports bound to exact source SHA and artifact digest.
- Percentage of reports with complete scanner version, policy digest, and database freshness.
- Count of stale reports rejected due to source, digest, signer, or policy mismatch.
- Count of scanners skipped solely due to cache hit; target zero out-of-policy bypass paths.
- Time to detect new advisories and re-evaluate still-deployed artifacts.
- Percentage of deployments with verifier-validated evidence at promotion time.
- Count of scanner-outage exceptions and exception lifespans.

Never optimize cache hit rates by caching pass/fail state or skipping scans. Good caching cuts download time and reusable computation, while good evidence proves gates applied to the exact target.

## 22. Pipeline review checklist

- [ ] Caches contain only permitted dependencies/tools/intermediate data; no arbitrary gate markers.
- [ ] Cache hits never automatically turn tests, scans, SBOMs, provenance, or approvals into passes.
- [ ] Every report/evidence binds to the proper source SHA and/or artifact digest.
- [ ] Scanner/test tool versions, rule/policy digests, and database freshness are recorded.
- [ ] Task caching/incremental analysis has complete input tracking and explicitly logs executed/reused.
- [ ] When source, dependencies, scanners, databases, or policies change, affected results are recomputed or re-verified.
- [ ] Evidence has schemas, digests, signers/identities, and independent verifiers.
- [ ] Reports from low trust domains are not used in publish/deploy jobs.
- [ ] Artifacts are scanned and deployed using the exact same digest.
- [ ] Cache misses/backend outages never bypass gates.
- [ ] Tests exist for stale reports, digest mismatches, wrong signers, policy changes, and scanner failures.
- [ ] Audits distinguish cache hits, executions, reuse, and gate decisions.
- [ ] Release evidence has dedicated retention, independent of cache TTL.

## 23. Self-assessment questions

1. On a cache hit, does the pipeline know exactly which files were restored and who created them?
2. Do any jobs skip tests or scans merely because a report/marker already exists?
3. Which commit SHA or artifact digest are scan results bound to?
4. Are scanner versions, rule sets, and vulnerability databases checked for freshness independently of source keys?
5. If policy changes while source does not, does the pipeline re-evaluate?
6. Do task caches track every input, fixture, environment, and external dependency affecting results?
7. Which identity signed the report, and does the verifier validate the signer rather than trusting a field in the file?
8. When an image is retagged, copied, or rebuilt, are digests and scan evidence reconciled again?
9. During a scanner outage or cache backend error, do gates fail closed?
10. Do audits clearly distinguish executed checks, reused results, and skipped jobs?

A cache hit is an optimization signal, not security evidence. When pipelines consistently bind results to source revisions and artifact digests, verify tool/database/policy freshness, validate signers, and keep security gates intact whenever caches are untrusted, data reuse will never undermine the ability to prove an artifact was properly verified.
