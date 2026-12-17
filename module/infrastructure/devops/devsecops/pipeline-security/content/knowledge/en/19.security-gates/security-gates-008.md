# Preventing Stale Verification Data from Being Used for a New Artifact

Within the `DEVSECOPS_PIPELINE_SECURITY` module, security gates determine whether an artifact qualifies for signing, publishing, or deployment. An easily overlooked flaw is reusing test, scan, or approval results from a previous build for a new artifact. Filenames, tags, build numbers, or commits may look identical while the artifact's contents have changed. When that happens, a gate may report `PASS` based on evidence that does not describe the object actually about to be released.

All evidence must bind to the immutable identity of the inspected object—typically the artifact's cryptographic digest—alongside testing context such as source revision, test suite, scanner/database version, environment config, and policy. If the artifact's digest changes, the pipeline must re-evaluate gates that depend on that content. If verification data is stale, lacks provenance, or cannot be proven to belong to the exact artifact, the gate must treat the result as invalid and halt release per policy.

## 1. The Problem: Verification Results Do Not Automatically Follow New Artifacts

Pipelines typically split build, test, scan, approval, and deploy across multiple jobs or workflows. To save time, teams may save reports in an artifact store, cache, or database and retrieve them in later runs. Retaining evidence is essential for audits, yet reusing evidence requires strict conditions.

Scenarios that produce stale evidence:

- A new build produces a different binary, yet the workflow only checks that `test-result.json` from a prior run still exists.
- A container image is rebuilt with a new digest, yet the deploy job uses a scan report attached to the `latest` tag.
- The source commit changes, yet the pipeline fetches reports by branch name instead of commit SHA.
- The test suite is edited to add or drop checks, yet the gate uses results from the old suite revision.
- A scanner is upgraded or its vulnerability database gains new advisories, yet the pipeline reuses a prior scan report.
- Runtime config, feature flags, base images, or deployment manifests change, yet an old approval remains treated as valid.
- An artifact is repackaged, re-signed, or transformed after testing, while the gate fails to verify the output digest.
- Another workflow pulls a report from an unrelated run due to colliding artifact names.
- A cache stores test results under an overly broad key omitting digest or test configuration.

For example, image `payments-api:release` is tested and scanned successfully at digest `sha256:A`. Later, that same tag is updated to digest `sha256:B`. If the deploy job checks only the tag or report name `payments-api-scan.json`, it can use results for `A` to authorize deploying `B`. The gate then fails to prove the new artifact was verified.

Core rule: **verification evidence must unambiguously identify the inspected object; mutable names and labels are insufficient to identify that object.**

## 2. Distinguishing Artifact Identity from Names, Tags, and Build Labels

Artifact names help humans search; digests identify content. Names like `release.zip`, tag `v4.2.0`, branch `main`, or build number `4821` are not always immutable.

| Identifier | Purpose | Limitations |
|---|---|---|
| File name | Display and download files | Can be reused for different content |
| Branch/ref | Points to source location at a moment in time | Branches advance to new commits |
| Tag | Labels a release | Can be moved unless immutable rules exist |
| Build/run ID | Traces an execution run | Does not itself prove which artifact was the final output |
| Commit SHA | Identifies source revision | Same commit can yield different artifacts due to toolchain, flags, or timing |
| Artifact digest | Identifies exact bytes or manifest content | Does not itself describe source, builder, or test conditions |
| Provenance | Links artifact to source, builder, and build invocation | Signatures and claims must be verified; does not prove all gates passed |

Gates must use digests to bind test evidence to artifacts. Simultaneously store commit SHA, run ID, and provenance to answer where the artifact came from. Digests and provenance complement each other: digests identify content, while provenance describes how that content was produced.

For container images, use the manifest/image digest instead of mutable tags. For packages or archives, compute the digest after packaging finishes. For multi-file directories, use an immutable archive or a file-tree manifest with explicit canonicalization rules; never hash directories with unstable file ordering.

## 3. Binding Each Evidence Type to the Right Subject

Not every verification result depends on the same inputs. Some checks depend on source; some depend on artifacts; some depend on deployment environments or vulnerability data at evaluation time.

| Evidence type | Subject to bind | Additional context to retain |
|---|---|---|
| Unit test | Exact artifact or source/build output tested | Test suite revision, runner image, runtime/toolchain, test config |
| Integration/E2E test | Artifact digest deployed to the test environment | Test suite revision, environment/config version, service dependencies, and test data |
| SAST | Source commit/tree digest or source snapshot | Scanner/rule version, exclusions, language/build context |
| SCA/dependency scan | Lockfile/SBOM or artifact/image digest | Scanner version, advisory database timestamp, package identity, and policy |
| Container/image scan | Image digest | Scanner version, database version, OS/vendor metadata, scan options |
| Secret scan | Scanned source tree/commit or artifact | Scanner/rule version, file scope, baseline, and exceptions |
| IaC scan | Deployment configuration digest/revision | Scanner/policy version, module/provider versions, target environment |
| SBOM | Described artifact digest | SBOM format/schema, generator version, scope, and source revision |
| Provenance | Artifact subject digest | Builder identity, source, workflow revision, invocation, and materials |
| Release approval | Artifact digest and target environment | Approver, policy version, timestamp, and release context |
| Deployment verification | Deployed digest and runtime status | Cluster/account, environment, rollout/config version, and timestamp |

If a report only contains `passed: true` without subject digest or source revision, consumers cannot prove it applies to the current artifact. If a tool does not yet support digests natively in its report, the pipeline must generate a wrapper record storing the report's hash and binding that record to the scanned inputs through a protected mechanism.

## 4. When Must Gates Re-Run?

A change does not necessarily invalidate every check type. However, classify the change's impact and determine which evidence depends on the modified target.

| Change | Evidence typically requiring re-evaluation |
|---|---|
| Source commit changes | Build, unit/integration tests, SAST, secret scan, provenance, and artifact scans |
| Dependencies/lockfile change | Build, relevant tests, SCA, SBOM, provenance, and artifact scans |
| Compiler, build tool, or base image changes | Build, tests, SBOM, image scan, and provenance |
| Build flags or build scripts change | Build, tests, SAST/SCA per scope, provenance, and artifact scans |
| Artifact digest changes | All gates checking that exact artifact; never reuse old tests/scans for a new digest |
| Test suite revision changes | Test gates represented by that suite; approvals resting on old tests require re-evaluation |
| Scanner/rules/database change | Corresponding scans if policy requires fresh data or new advisories/rules exist |
| Runtime config/feature flags change | Integration/E2E, config/IaC/security gates, and relevant environment approvals |
| Deployment target/environment changes | Environment-specific approvals, policies, and compatibility/deploy checks |
| Only tag changes while digest remains identical | Content-specific evidence may remain if digest and provenance still match; re-check release context and approvals |

Avoid the naive rule "same commit means results remain valid." The same source commit can yield different artifacts due to unpinned dependencies, different build tools, timestamps, updated base images, or non-reproducible builds. Conversely, if digests are byte-identical, some content checks may be reusable when context and freshness remain valid. This rule must be defined by policy, not inferred from names or commits.

## 5. Defining Freshness for Verification Data

Freshness measures how recent evidence is relative to the time and criteria required by the gate. A report can accurately match an artifact yet be too stale for a current decision.

Examples:

- An SCA report was generated before a critical advisory was disclosed.
- A scanner used a vulnerability database older than policy permits.
- Policy severity thresholds changed after the scan ran.
- Test evidence was produced before a critical test case was modified.
- Approval was granted before the artifact or target environment changed.
- Certificates, signer identities, or trust policies were revoked/updated.

Freshness should be assessed by evidence type. A single global TTL across all reports is unnecessary. Unit tests bound to a digest might not need re-running simply because a day passed, whereas SCA may require re-evaluation when databases update. Production approvals can expire when digest, target environment, or release windows change.

A freshness policy should specify:

- Evidence creation time and gate consumption time.
- Scanner/test tool and rule/configuration versions.
- External data timestamps/versions such as vulnerability databases.
- TTLs or invalidation conditions by evidence type.
- Invalidation events: changes to digest/source/config/policy/identity.
- Re-evaluation workflow when data services are unavailable.

If timestamps or data versions cannot be determined, treat evidence as `unknown` or `stale` whenever policy demands freshness. Never treat a missing timestamp as proof that data is fresh.

## 6. Caching Verification Results Without Breaking Binding

Caching reduces scan or test times, yet cache keys must reflect every input affecting the output. Keys based solely on branch or project name risk returning stale results.

A test cache key may need to include:

- Artifact digest or source tree digest.
- Test suite revision/digest.
- Runner/test image digest.
- Runtime/toolchain version.
- Test configuration and feature flags.
- Dependency lockfile or SBOM digest.
- Test framework and relevant plugin versions.

A vulnerability scan cache key may need:

- Artifact/image digest or SBOM digest.
- Scanner version and scan options.
- Vulnerability database timestamp/version.
- Policy/rule version.
- Platform/OS metadata if it affects results.

Conceptual key structures:

```text
test-result:
  artifact=<artifact-digest>:
  suite=<test-suite-revision>:
  runner=<runner-image-digest>:
  config=<test-config-digest>

sca-result:
  subject=<artifact-or-sbom-digest>:
  scanner=<scanner-version>:
  db=<vulnerability-db-version>:
  policy=<policy-version>
```

These are conceptual illustrations, not syntax for a specific CI platform. Normalize keys, verify cache writers, and retain complete metadata. Never allow untrusted PR jobs to write caches read by trusted release jobs. A cache hit only proves an entry existed for that key; pipelines must still verify metadata and evidence digests.

Never cache secrets, tokens, auth files, or data enabling cross-job privilege escalation. Partition caches by repository and trust level; enforce TTLs and invalidation when policies, tools, or advisory databases change.

## 7. Artifact-Digest-Driven Gate Workflow

A robust control flow identifies the artifact first, generates evidence against that exact artifact, and only then authorizes promotion.

```mermaid
flowchart TD
    A[Build from identified source revision] --> B[Produce artifact and compute digest]
    B --> C[Store artifact by digest]
    C --> D[Verify provenance and subject digest]
    D --> E[Run tests/scans on exact digest]
    E --> F[Produce evidence bound to digest and context]
    F --> G{Evidence complete, fresh, and matching subject?}
    G -->|No| H[Fail gate / re-run checks]
    G -->|Yes| I{Policy and approvals satisfied?}
    I -->|No| H
    I -->|Yes| J[Promote exact verified digest]
    J --> K[Verify digest at registry/deployment]
```

Steps preserving integrity links:

1. Identify source commit, workflow revision, build run, and builder identity.
2. Build artifact and compute digest after all transformations finish.
3. Store artifact immutably or by version/digest; record digest in build records.
4. Verify provenance subject matches the digest.
5. Run tests/scans on the exact artifact or corresponding source snapshot per gate type.
6. Generate evidence containing subject digest, tool/config versions, timestamp, and run ID.
7. Verify freshness, policy version, required gates, and approvals.
8. Promote the exact verified digest; never rebuild or re-resolve mutable tags.
9. Verify digest at the target registry and write deployment records.

If any step transforms the artifact after testing—such as repackaging, stripping binaries, injecting config files, or modifying image layers—the output receives a new digest. Content-dependent gates must re-run on that new output. If a step only changes reference labels while the digest remains unchanged, content-specific evidence may stay valid; release approvals and context still require checking.

## 8. Designing an Auditable Evidence Schema

Evidence should be structured data with authenticated issuers and automated verifiability. Reports lacking subjects or context cannot be reused safely.

Useful fields:

| Field | Purpose |
|---|---|
| `subject.name` | Display name of the artifact |
| `subject.digest` | Immutable digest of the artifact or source snapshot |
| `source.repository` | Source repository |
| `source.commit` | Built/scanned commit SHA |
| `build.run_id` | ID of the build run producing the artifact |
| `builder.identity` | Verified builder/workflow identity |
| `test.suite_revision` | Revision or digest of the test suite |
| `test.runner_image` | Test environment image/digest |
| `scanner.version` | Scanner tool version |
| `scanner.database_version` | Vulnerability data version/timestamp |
| `policy.version` | Policy version used for evaluation |
| `result` | `passed`, `failed`, `error`, `not_run`, or equivalent status |
| `created_at` | Evidence creation timestamp |
| `report.digest` | Hash of the raw report to detect tampering |
| `approval` | Approver, environment, digest, and timestamp if applicable |

Illustrative JSON example:

```json
{
  "subject": {
    "name": "payments-api-image",
    "digest": {
      "sha256": "<ARTIFACT_DIGEST>"
    }
  },
  "source": {
    "repository": "acme/payments-api",
    "commit": "<SOURCE_COMMIT_SHA>"
  },
  "build": {
    "run_id": "build-4821",
    "builder": "trusted-release-builder"
  },
  "test": {
    "suite_revision": "<TEST_SUITE_COMMIT_SHA>",
    "runner_image": "registry.example.com/ci-test@sha256:<RUNNER_IMAGE_DIGEST>",
    "result": "passed"
  },
  "scanner": {
    "version": "<SCANNER_VERSION>",
    "database_version": "<DATABASE_TIMESTAMP_OR_VERSION>"
  },
  "policy": {
    "version": "release-gates-v5",
    "result": "passed"
  },
  "created_at": "<RFC3339_TIMESTAMP>"
}
```

Values in angle brackets are placeholders. This is a conceptual schema, not a standard attestation format. In production, use in-toto/SLSA provenance, DSSE, or platform-supported formats; verify signatures, issuers, and claims. If using custom JSON, enforce schema versions, strict parsers, signatures or protected storage, and rejection of missing fields.

Never trust `result: passed` if callers can self-generate or edit reports. Verify evidence-issuing identity, run ID, digest, data sources, and policy. Store reports where evaluated jobs cannot alter them after submission.

## 9. Separating Source-Level and Artifact-Level Checks

Some gates run before artifacts exist. For instance, SAST analyzes source trees; secret scanning inspects commits; policy scans inspect workflow YAML. These results do not necessarily need an artifact digest, yet must bind to a source snapshot and check configuration.

| Gate | Appropriate subject | Reuse conditions |
|---|---|---|
| SAST | Source commit/tree digest | Identical source snapshot, scanner/rules/exclusions, and matching build context; freshness satisfies policy |
| Secret scan | Source commit/tree digest | Identical tree and baseline; inspect history or added files outside tree if scope changed |
| Workflow config scan | Workflow/config revision | Identical config files and rule version; never reuse for new workflow revisions |
| SCA lockfile | Lockfile digest | Identical lockfile and database/policy freshness; scan artifact if actual packaged contents may differ |
| Unit test | Build output or artifact digest depending on test execution | Identical artifact, test suite, runtime, and config; changing any component requires re-evaluation |
| E2E test | Artifact digest and environment/config identity | Identical artifact and environment conditions; environment drift invalidates evidence |
| Container scan | Image digest | Identical image bytes, scanner options, and database freshness |
| IaC scan | IaC tree/module digest | Identical config, modules/providers, and policy; plan changes require rescanning |

Do not force every source-level report to contain an unbuilt artifact digest. Instead, record the exact subject the tool inspected and link source evidence via build provenance. Once the artifact is built, provenance must prove it came from that source snapshot. Consumers can verify both links.

## 10. Controlling Stale Test Evidence

Old test evidence may remain valid for an old artifact, yet is not automatically valid for a new artifact. To reuse it, prove:

- Artifact digest is identical to the tested object.
- Test suite revision and test configuration align with current policy.
- Runner image/runtime meets requirements without changes undermining representativeness.
- Test data and external service dependencies did not change in ways affecting results.
- Evidence was produced by an accepted workflow/identity.
- Evidence is untampered and report subject matches.
- TTL or freshness for that test type remains valid.
- No policy changes or incidents mandate re-execution.

If the artifact digest is new, never use a pass from an old digest as evidence for new contents. Re-run mandatory tests or issue a fresh attestation after testing the new artifact. If tests are skipped under a defined equivalence policy, that policy must specify which transformations preserve tested semantics, backed by technical proof.

Special cases:

- **Rebuild from the same commit:** digest may differ due to non-reproducible builds or toolchain/dependency shifts; artifact-level tests must re-run.
- **Repackage:** archive or image layers change so digest changes; content-dependent tests/scans must re-run.
- **Retag:** tag changes while digest stays identical; content tests may stay valid, though release approvals and tag policies must be re-checked.
- **Metadata-only change:** if metadata is stored outside artifact bytes and digest is unchanged, content tests may not need re-running; verify metadata does not affect runtime/deploy.
- **New test suite:** old suite results do not prove the new suite passed; the gate requires evidence from the current suite revision.

## 11. Controlling Stale Scan Evidence

Scan reports must be evaluated by scanner type and input data. A container scan may match an image digest yet be stale if the vulnerability database received new advisories. A SAST report may match the right commit yet be insufficient if rulesets updated to catch a new vulnerability class.

Freshness policies should define:

- Minimum scanner version and ruleset.
- Maximum allowed age of database version/timestamp.
- Whether advisory updates are mandatory immediately prior to release.
- Events requiring re-scanning: changes to digest, lockfile, base image, scanner, rules, database, or policy.
- Handling when databases fail to download or scanners error.
- Re-scan cadence for published/deployed artifacts.

Do not record only `scan_time`; record the exact data version used. Two scans on the same day can yield different results if databases/rules differ. If a scanner auto-updates its database, record the resulting version/timestamp post-scan to keep decisions reproducible.

For deployed artifacts, when new advisories appear, re-evaluate stored SBOMs or re-scan stored image digests. New results should create new evidence records bound to the same digest and new database; never overwrite prior reports because decision history must remain intact.

## 12. Approvals Must Also Bind to Artifact and Environment

Approval is evidence of an authorized decision in a specific context. A generic approval for a release name must not automatically apply to a different artifact digest.

Approval records should capture:

- Approved artifact digest.
- Repository/source commit and release ref.
- Target environment: staging, production, or other.
- Approver identity and timestamp.
- Policy version and reviewed evidence.
- Release window/change ticket if applicable.
- Invalidation conditions: changes to digest, config, target, or policy.

If the digest changes after approval, require re-evaluation/re-approval. If only the deployment target changes from staging to production, staging approval does not substitute for production approval. If policy requires two approvers, never collapse into one automated step run by the same job.

Never store approvals as an `APPROVED=true` variable settable by workflows or callers. Use environment protection, change-management systems, or an approval service with identity/auditing. Pipelines must verify approval records from a trusted source before promoting.

## 13. Fail Closed When Evidence Is Missing, Wrong, or Unverifiable

Gates must distinguish verification states:

| State | Meaning | Default decision for mandatory gate |
|---|---|---|
| `passed` | Check completed and satisfies policy | May proceed if subject/context match |
| `failed` | Findings or conditions failed | Stop, unless an approved exception exists |
| `error` | Tool/system failed to complete due to error | Stop or use controlled exception workflow |
| `not_run` | Gate did not run or was skipped | Stop if mandatory gate |
| `stale` | Evidence expired or underlying data is outdated | Re-run or handle per freshness policy |
| `mismatch` | Digest/source/context mismatch | Reject evidence and stop release |
| `unknown` | Insufficient data to conclude | Never treat as pass |

Never use `continue-on-error`, `|| true`, or skip conditions to turn scanner errors into passes. Reports may be archived with `always()` for investigation, yet gate status must remain failed. If policy permits an exception, the exception must specify finding, digest, environment, rationale, approver, compensating controls, and expiration.

## 14. Workflow Example Binding Test Reports to Digests

The GitHub Actions example below illustrates passing artifact digests and test evidence across jobs. Action SHAs are placeholders that must be replaced with full reviewed commit SHAs. Computing digests, storing immutable artifacts, and verifying evidence must be performed by controlled scripts.

```yaml
name: artifact-bound-gates

on:
  push:
    branches: [main]

permissions: {}

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    outputs:
      artifact_digest: ${{ steps.identity.outputs.digest }}
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Build artifact
        run: ./ci/build.sh --output dist/
      - name: Calculate and record digest
        id: identity
        run: ./ci/record-artifact-digest.sh dist/release.tar.gz
      - name: Upload artifact
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: release-${{ steps.identity.outputs.digest }}
          path: dist/release.tar.gz

  test:
    needs: build
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/download-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: release-${{ needs.build.outputs.artifact_digest }}
          path: input/
      - name: Verify subject and run tests
        run: ./ci/test-and-attest.sh input/release.tar.gz "${{ needs.build.outputs.artifact_digest }}"

  release-gate:
    needs: [build, test]
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Verify evidence subject and freshness
        run: ./ci/verify-gate-evidence.sh "${{ needs.build.outputs.artifact_digest }}"
      - name: Record gate decision
        run: ./ci/record-gate-decision.sh "${{ needs.build.outputs.artifact_digest }}"
```

This is a conceptual illustration, not a complete release workflow. The `artifact_digest` output must be derived from the actual post-build file digest; the script must write outputs via supported GitHub Actions mechanisms and ensure values cannot originate from PR inputs. Including the digest in the artifact name aids routing, yet digest verification is still required after download. `test-and-attest.sh` must recompute the digest, compare against the expected value, test the exact file, and emit evidence capturing subject digest, suite revision, runner identity, and timestamp.

The `release-gate` job must fetch test evidence from an authenticated store and verify signature/origin, subject digest, run ID, and freshness. In real workflows, publish jobs must `needs` this gate and re-fetch the exact artifact by digest rather than relying solely on artifact names or green test jobs. Replace SHA placeholders with reviewed, pinned actions.

## 15. Example Evidence-Checking Logic Before Promotion

The pseudocode below illustrates a gate rejecting stale or mismatched-subject evidence:

```text
function evaluate_release(artifact, evidence_set, current_policy):
    actual_digest = hash(artifact.bytes)
    require actual_digest == artifact.expected_digest

    for evidence in evidence_set:
        require verify_evidence_signature(evidence)
        require evidence.subject_digest == actual_digest
        require evidence.source_commit == artifact.source_commit
        require evidence.build_run_id == artifact.build_run_id
        require evidence.created_at is present
        require evidence.tool_and_policy_context is acceptable
        require evidence.status == "passed"
        require evidence.is_fresh(current_policy)

    require all_required_gate_types_are_present(evidence_set)
    require approval_matches(actual_digest, artifact.environment)
    return "PROMOTE_THIS_DIGEST"
```

This is pseudocode, not an existing API or library. `hash`, `verify_evidence_signature`, `is_fresh`, and `approval_matches` must be implemented with managed tools and trust stores. If a gate type does not apply to a product, policy must state so explicitly; never treat missing gates as implicit passes.

When digests match yet source commits or provenance differ, assess the evidence's intended purpose. Content-specific unit tests might apply to identical bytes, whereas source policies, provenance validation, and release authorization must still be verified for the current build run. Never collapse all evidence into "matching digest is enough."

## 16. Storing and Retrieving Evidence History

Evidence must be retained long enough to support audits, incident response, and re-evaluation of deployed artifacts. Never overwrite prior reports when running new scans; create new records with updated timestamps and database/policy versions.

Organize storage by:

- Artifact digest and artifact type.
- Repository, commit SHA, workflow/run ID, and builder identity.
- Evidence type: test, SAST, SCA, image scan, SBOM, provenance, approval.
- Tool/rule/database/policy versions.
- Creation timestamp, status, and expiration timestamp if applicable.
- Signature/attestation bundle or report digest.
- Related environment and deployment records.

Evidence stores require separated write permissions, access audits, and tamper/deletion protection. Test jobs should not have permission to edit reports already accepted by gates. If storing evidence in object storage, enable versioning/retention locks where appropriate and restrict write/delete roles.

Artifact names can serve as search indexes, yet primary keys should use digests or immutable IDs. When querying by branch/tag, resolve to the specific commit/run/digest and verify the record. Never return the latest report by name without checking the subject.

## 17. Incident Response When a Gate Used Stale Evidence

If a pipeline is discovered to have allowed a new artifact based on an old artifact's evidence, halt promotion/deployment if still possible, then scope impact.

Response workflow:

1. Record the gated or deployed artifact digest, run ID, and workflow revision.
2. Identify the reports/evidence used and their actual subject digests.
3. Compare digests, source commits, test suites, scanner/databases, and policy contexts.
4. Identify all artifacts published/deployed based on invalid evidence.
5. Block affected digests from further promotion; mark release records so downstream consumers know.
6. Re-run required gates on the exact artifact or rebuild from verified source.
7. Generate fresh evidence, verify subject and freshness, and re-evaluate approvals.
8. If an artifact reached production, assess rollback/redeployment per risk and incident procedures.
9. Fix cache keys, artifact lookups, evidence schemas, or dependency graphs that caused invalid reuse.
10. Document incident record, owner, root cause, and regression checks.

Never delete old reports to cover up mistakes. Keep history, mark status invalid/superseded, and document why. If credentials or runners may have been abused, revoke credentials, isolate runners, and inspect relevant audit logs.

## 18. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Reusing reports by artifact name | Report may describe different content | Bind reports to digests and verify subjects |
| Using prior commit results for current branch | Source changed yet gates did not re-run | Bind source evidence to commit/tree digest |
| Treating same commit as same artifact | Toolchain, dependencies, or build flags can change digests | Use artifact digests and provenance |
| Using tag `latest` for scanning/deploying | Tag can point to a new image | Use digests throughout scanning, signing, and deployment |
| Cache keys using branch only | Stale results returned for new artifacts | Add digest, suite/tool/config, and database/policy versions |
| Omitting scanner database version | Unknown whether vulnerability data is stale | Record version/timestamp and enforce freshness policy |
| Rebuilding/repackaging post-test without retesting | Released artifact differs from tested artifact | Re-run gates on new digest or prove equivalence per policy |
| Approvals bound to release name | Approval reusable across digests/environments | Bind approvals to digest and environment |
| Gates checking only `passed=true` | Forged, stale, or mismatched reports get accepted | Verify signature, identity, run, subject, and context |
| Treating scanner errors as zero findings | Gate passes without data | Fail closed or require approved time-bound exceptions |
| Overwriting old reports | Loss of history and poor auditability | Store immutable/versioned evidence records |

## 19. Checklist for Preventing Stale Verification Data Reuse

- [ ] Artifacts are identified by digest after the final build/packaging step.
- [ ] Test/scan evidence carries a subject digest or source snapshot matching the check type.
- [ ] Evidence records source commit, build run ID, workflow revision, and builder identity.
- [ ] Test evidence records test suite revision, runner image, and relevant configs.
- [ ] Scan evidence records scanner/rule versions, database timestamp/version, and scan options.
- [ ] SBOMs/provenance/approvals link to the exact digest and authenticated issuers.
- [ ] Cache keys reflect artifact/source digests and all inputs affecting results.
- [ ] Caches are not shared read/write across trust levels and contain no secrets.
- [ ] Policy defines freshness, TTLs, and invalidation events clearly.
- [ ] Digest changes force content-dependent gates to re-run or require policy-accepted equivalence proofs.
- [ ] Identical digests with changed source/provenance/release context are still evaluated per evidence type.
- [ ] Gates distinguish `passed`, `failed`, `error`, `not_run`, `stale`, `mismatch`, and `unknown`.
- [ ] Missing reports, missing timestamps, or unverifiable signers never pass by default.
- [ ] Approvals bind to digest, environment, approver, and policy version.
- [ ] Publish/deploy uses the exact verified digest without re-resolving tags post-approval.
- [ ] Evidence is stored versioned/immutable, audited, and unmodifiable by untrusted jobs.
- [ ] Procedures exist to mark evidence invalid, re-run gates, and assess deployed artifacts.

Security gates can protect artifacts only when their evidence describes the exact current object and conditions. Bind tests, scans, SBOMs, provenance, and approvals to appropriate digests or source snapshots; record tools, policies, databases, and timestamps; key caches on full inputs; and re-run gates when critical content or context changes. When evidence is missing, stale, or mismatched, pipelines must stop and require re-verification. This ensures the artifact signed, published, and deployed is the exact artifact that passed mandatory checks.
