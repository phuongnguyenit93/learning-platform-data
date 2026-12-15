# CI artifact cleanup: cleaning up CI/CD artifacts by classification, purpose, and data lifecycle

**CI artifact cleanup** is the process of **inventorying, classifying, limiting generation, setting expiration, controlling sharing, revoking, and verifying disposition of artifacts** generated or copied by a continuous integration/testing/build (CI/CD) pipeline. An "artifact" is not just a release file: it can be **JUnit XML, HTML test reports, screenshots, E2E videos, code coverage, build binaries, container images, SBOMs, packages, logs, debug bundles, traces, HAR files, caches, workspaces, database dumps, test fixture exports, outbox/queue snapshots, and downloads from testing services**. An artifact is often a **copy of data**, and it does not become safe merely because it resides under a `build/` or `test-results/` directory.

This lesson belongs to the **Development and testing** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module focuses on **data classification and minimization**—from inventorying and labeling sensitivity, processing purposes, and sharing scope to **masking, retention, data deletion, and protecting logs, copies, and test data** throughout the entire lifecycle. Therefore, "cleanup" is not merely freeing disk space: it must ensure **artifacts do not contain data beyond need, only authorized parties can view them, retention is appropriate, deletion does not destroy necessary evidence or recovery capability, and disposition outcomes have evidence within the actually verified scope**.

> **Principle:** **Minimize data before creating artifacts**, restrict where they are copied and who receives them, and only then apply retention and cleanup to the right targets. A `rm -rf build/` step does not delete uploaded artifacts, pushed container layers, SaaS reports, distributed caches, regional replicas, or already-downloaded files. Likewise, **deleting everything immediately after a test** can destroy forensic evidence, legal holds, traceability, and approved recovery capabilities.

**After this lesson**, learners will be able to trace artifact flows from source/fixtures to CI runners and storage locations; assign classification based on content and provenance; define owner, purpose, retention triggers, exceptions, holds, and approved recipients; write pipelines that produce minimal artifacts; handle differences between ephemeral workspaces, caches, hosted artifacts, image registries, object storage, and downstream SaaS; build state machines/deletion verification without deleting the wrong version or an entire bucket; and use YAML, shell, SQL, Java/Spring Boot pseudocode, diagrams, negative tests, case studies, and checklists.

**Scope limits:** The policies and examples for GitHub Actions, GitLab CI, Jenkins, SQL, and Java are **educational samples with explicitly stated scope**. Retention support, expiration behavior, download/delete permissions, cache behavior, and backup semantics depend on the provider, version, service tier, and organizational configuration; effective features must be verified on the specific platform. There is no single default retention period applicable to all log/test/forensic artifacts. This lesson does not replace the STEP 6 subject-matter content QA review.

## 1. How do CI/CD artifacts differ from source code and runtime data?

CI/CD runs on code, dependencies, fixtures, and temporary environments, producing many new copies:

- **Source/build input**: code checkout, test fixtures, config templates, lockfiles, test keys.
- **Transient runtime**: workspace on runner, temp directories, in-memory databases, Redis, Kafka test containers, test browser profiles.
- **Build outputs**: JAR/WAR, native binaries, packages, container images, generated sources, compiled assets.
- **Test evidence**: JUnit/Allure XML, coverage, HTML, screenshots, videos, HAR, API snapshots, fuzzing corpora, test logs.
- **Diagnostics**: stack traces, SQL errors, dumps, heap/core dumps, browser devtools logs, security scan findings.
- **Pipeline metadata**: commit/build refs, PR refs, deployment manifests, SBOMs, provenance attestations, signatures.
- **Caches/accelerators**: dependency caches, Docker layers, compiler caches, Gradle/Maven caches, remote build caches.
- **Exported/distributed copies**: hosted job artifacts, object storage, release assets, image registries, package registries, third-party testing platforms.
- **Historical/recovery**: old successful runs, backups, mirrored registries, legal/incident preservation copies.

**Not all artifacts should be deleted the same way**. A signed release may need to be retained for supply-chain workflows; a HAR containing login cookies must have tighter access scope and lifetime; aggregated technical logs may be retained short-term if sufficient for debugging.

### Artifacts are copies, not just a single path

For example, `build/reports/tests/test/index.html` starts on the runner, gets uploaded to the CI platform, attached to a pull request, cached via CDN, copied into a support ticket, and downloaded to a laptop. Deleting the runner file changes only **one node**. Cleanup must answer **which copy, where it resides, who manages it, and what can actually be verified**.

## 2. Why do CI artifacts become a data classification and minimization risk?

Pipelines can inadvertently output production data or secrets even when tests do not intend to do so:

1. A test fails, and the HTTP client logs the **full request/response** with an access token and PII.
2. An assertion diff writes a **full JSON body** into JUnit XML or a PR comment.
3. An E2E screenshot captures **name, email, address, or login session**.
4. A browser HAR records **cookies, Authorization headers, and query strings**.
5. Debug SQL logging prints **bind parameters** into console logs.
6. Heap/core dumps contain a **memory snapshot** with credentials, raw contacts, and keys.
7. Maven/Gradle/npm caches contain **configuration files or private packages**, which may pull in tokens.
8. A container layer accidentally contains `.env`, a service key, or a test dump even if deleted in a later layer.
9. A database snapshot used for staging tests was **cloned from production**, with unclear retention.
10. Artifacts from a fork/PR may be downloaded by a **broader group than production**.
11. A test reporting SaaS or vulnerability scanner receives files/metadata **outside the processing purpose**.
12. Build logs print account names, paths, regions, or secrets; some logs are retained longer than runtime.
13. Synthetic fixture sets reference real tenants, enabling **joins with other sources**.
14. Uploaded outputs persist after the branch, PR, user, or runner is deleted.

**Consequences:** data leakage, over-retention, out-of-purpose sharing, reappearance of deleted data, and increased blast radius if a token, runner, or third party is compromised.

## 3. Distinguishing operations: minimize, redact, revoke, expire, delete, verify

| Action | What it does | What it does not automatically do |
| --- | --- | --- |
| **Minimize at source** | Prevents generating raw PII/secrets in logs, screenshots, and reports. | Deletes previously generated artifacts. |
| **Mask/redact** | Replaces/hides unnecessary fields in output. | Proves the output is strictly anonymous. |
| **Restrict access** | Limits roles, repositories, CI runners, and recipients. | Deletes bytes already downloaded or copied. |
| **Revoke link/token** | Prevents continued use of an access path. | Deletes offline files or external replicas. |
| **Expire by policy** | Moves an artifact to expired state per provider mechanism. | Guarantees immediate physical erasure across all replicas/backups. |
| **Delete target** | Requests deletion of the exact artifact/copy/version. | Deletes copies outside the provider's scope. |
| **Purge** | Removes content per each system's semantics. | Resolves holds/evidence/DR without review. |
| **Crypto-erasure** | May render ciphertext unreadable under proper key isolation design. | Guarantees erasure if keys remain backed up/shared or plaintext copies exist. |
| **Verify** | Reconciles effective state and evidence. | Certifies unobservable copies. |

**Cleanup does not end at an HTTP 200 API response**. The outcome may be **request accepted, queued, active copy deleted, valid backup retained, insufficient permissions to observe, or recipient copy unrecallable**. Reporting must reflect this accurately.

## 4. Classifying artifacts by source, content, and impact

| Artifact type | Classification typically requiring review | Examples to check |
| --- | --- | --- |
| Test XML/JUnit reports | May be Internal or Restricted if containing assertion values. | Failed test diff containing raw `delivery_phone`. |
| Coverage/HTML reports | Often contain source code/paths and diagnostics. | Source fragments, internal endpoints. |
| Screenshots/videos | May contain screens displaying PII, tokens, tenant IDs. | E2E checkout screen. |
| API/HAR/network captures | Can be highly sensitive. | Cookies, bearer tokens, bodies, query parameters. |
| Heap/core/thread dumps | Must be treated as **high-risk** until reviewed. | Secrets in memory, raw personal data. |
| Build binary/JAR | Code, configs, and embedded resources. | `application-test.yml` with credentials. |
| Docker image/layers | Filesystem snapshots that can retain "deleted" files. | Multi-stage build leaking `.env`. |
| SBOM/attestation/signatures | Supply-chain metadata; may expose topology. | Private packages, build paths. |
| Dependency cache | Depends on content/cache key; may contain private files. | `~/.m2/settings.xml` containing password. |
| Test DB snapshots/dumps | Sensitive per data source, even in test environments. | Production-derived rows, secret hashes. |
| Logs/traces | May contain PII, credentials, and identifiers. | HTTP request bodies, SQL bind values. |
| Fuzzing/crash corpus | Exploit inputs and memory dumps; may reconstruct secrets. | Sanitizer report dumps. |
| Release/package artifacts | May legitimately require longer retention. | Signed binaries needed for provenance and rollback. |
| AI evaluation outputs | May contain user prompts, transcripts, embeddings. | Test prompts with real emails. |

**There is no rule that "all artifacts are Internal."** A filename like `test_report.html` does not prove clean content; sensitivity must be determined by **source, data contract, authorized scanning, and owner review**. Unscannable files must remain in **UNOBSERVABLE/REVIEW_REQUIRED** state, never automatically Public.

## 5. Classification scale and multi-dimensional metadata

Example using a governance-independent taxonomy:

- `sensitivity`: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, `UNKNOWN`.
- `source_kind`: `GENERATED_SYNTHETIC`, `INTERNAL_BUILD`, `PROD_DERIVED`, `REAL_DATA_EXCEPTION`, `THIRD_PARTY`, `UNKNOWN_ORIGIN`.
- `data_categories`: `PERSONAL_CONTACT`, `CREDENTIAL`, `FINANCIAL_RECORD`, `SECURITY_FINDING`, `SOURCE_CODE`, `DIAGNOSTIC`.
- `purpose_ref`: e.g., `REGRESSION_TEST`, `INCIDENT_INVESTIGATION`, `RELEASE_PROVENANCE`.
- `owner_ref`: accountable group rather than individual email.
- `artifact_type`: report, screenshot, image, cache, database dump, SBOM, package.
- `run/build/source_version_ref`: commit identifier, workflow, run attempt, manifest/artifact checksum.
- `storage_location_ref`: runner/CI artifact store/object registry/cache/third-party.
- `recipient_policy_ref`: groups allowed to view/download/share.
- `retention_policy_ref`: retention/trigger policy, not an arbitrary delete flag.
- `hold_ref`: legal/security/incident hold if present.
- `review_state`: approved, provisional, unobservable, expired, exception.
- `deletion_state`: pending, applied, verified, partial, blocked_by_hold.

### Key rules

- **Unknown is not Public.**
- **Production-derived data is not automatically downgraded** after renaming or superficial masking.
- **A mixed bundle** containing one Restricted file should carry baseline protection commensurate with the bundle; split artifacts when different handling is needed.
- **Metadata can also be sensitive**: customer names, incidents, projects, and emails in artifact names/tags/paths can leak through consoles or billing.
- **Labels do not self-enforce**: actual access policies, upload allowlists, secret scanning, retention engines, and deletion verification are required.

## 6. Data flow: from test input to out-of-scope copies

```mermaid
flowchart TD
    SRC["Source code / synthetic fixtures"] --> RUN["CI runner and isolated test process"]
    OTHER["Approved staging data exception"] --> RUN
    RUN --> TEMP["Workspace / tmp files / DB / queues"]
    RUN --> TEST["JUnit, screenshots, HAR, coverage"]
    RUN --> LOG["Console log and CI telemetry"]
    RUN --> BUILD["Binary, image layers, packages"]
    TEMP --> CACHE["Remote caches and shared workspaces"]
    TEST --> HOST[("Hosted CI artifact storage")]
    LOG --> HOST
    BUILD --> REG[("Image/package registry")]
    TEST --> SAAS["Third-party test reports"]
    HOST --> DL["Downloaded copies / tickets"]
    REG --> MIR["Mirrors / backups / deployments"]
    CACHE --> BACK["Backup / replica"]
    CLASS[("Classification, lineage and retention registry")] --> HOST
    CLASS --> CACHE
    CLASS --> REG
    CLASS --> SAAS
    HOST --> RECON["Cleanup and verification"]
    CACHE --> RECON
    REG --> RECON
    SAAS --> RECON
    DL --> RECON
```

**This flow is a general model**. A provider may not allow listing or deleting all internal copies. When evaluating retention/deletion, explicitly record **where verification rights exist and where only contractual assurances exist**.

## 7. Inventory: knowing where artifacts exist before cleanup

You cannot properly delete what has not been inventoried. An inventory should include at minimum:

| Attribute | Meaning |
| --- | --- |
| `artifact_ref` | PII-free ID identifying the specific instance. |
| `source_run_ref` / `attempt_ref` | Workflow/run/retry that produced the artifact. |
| `source_commit_ref` | Input/contract version that generated the artifact. |
| `artifact_type` / `format` | JUnit XML, HAR, ZIP, image, DB dump, etc. |
| `digest/version_ref` | Protects against deleting the wrong version of a same-named object. |
| `source_kind` | Synthetic, production-derived, internal build, unknown. |
| `classification_ref` | Sensitivity + data category decision with provenance. |
| `purpose_ref` / `owner_ref` | Who needs this copy and why. |
| `storage_target_ref` | Storage location/provider, account, region, store. |
| `recipients_ref` | People/organizations with access or distributed copies. |
| `retention_ref` / `start_event` | Policy and trigger used to determine expiration. |
| `hold/ref` | Hold condition, review basis, and hold expiry. |
| `copy_lineage_refs` | Runner → uploaded artifact → mirror → ticket → download. |
| `cleanup/evidence_state` | Disposition decision, attempts, verified scope, and residuals. |

### Coverage must include off-runner locations

- Hosted CI artifacts and **job logs**.
- Caches, workspaces, and **container layers**.
- Registry images/packages, signed release assets.
- E2E browser artifacts, screenshots, recordings, videos, HAR.
- Test database snapshots, object storage, message DLQs.
- SaaS bug trackers, reporting plugins, security scanners.
- **User-downloaded artifacts** and copies pasted into chat/email.
- Backups, cross-region mirrors, and cold archives.

**Do not infer "no artifacts" from an empty API listing** if the crawler only inspects one org/repo/branch or the account lacks permissions. Record `coverage=PARTIAL/UNKNOWN` with reason and owner.

## 8. Artifact lifecycle: from creation to disposition verification

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CLASSIFICATION_PENDING
    CLASSIFICATION_PENDING --> APPROVED_SCOPED
    CLASSIFICATION_PENDING --> QUARANTINED
    APPROVED_SCOPED --> UPLOADED_OR_STORED
    UPLOADED_OR_STORED --> ACTIVE_FOR_PURPOSE
    ACTIVE_FOR_PURPOSE --> RETENTION_REVIEW
    RETENTION_REVIEW --> HOLD_ACTIVE
    RETENTION_REVIEW --> DISPOSITION_APPROVED
    HOLD_ACTIVE --> RETENTION_REVIEW
    DISPOSITION_APPROVED --> DELETE_REQUESTED
    DELETE_REQUESTED --> DELETE_APPLIED
    DELETE_REQUESTED --> RETRY_OR_PARTIAL
    RETRY_OR_PARTIAL --> DELETE_REQUESTED
    DELETE_APPLIED --> VERIFIED_IN_SCOPE
    VERIFIED_IN_SCOPE --> [*]
    QUARANTINED --> RETENTION_REVIEW
```

**Separate the states**:

- `APPROVED_SCOPED`: artifact is permitted to be stored/shared in the right place; not synonymous with clean.
- `RETENTION_REVIEW`: expiration trigger reached; not yet allowed to delete if a hold applies.
- `DELETE_REQUESTED`: deletion request sent; unknown whether the provider has executed it.
- `DELETE_APPLIED`: API/engine applied on target, but post-verification is needed.
- `VERIFIED_IN_SCOPE`: evidence exists for **observed targets**; does not guarantee all offline copies.
- `RETRY_OR_PARTIAL`: transient errors, provider timeout, cannot enumerate mirrors.
- `HOLD_ACTIVE`: do not delete while a valid hold obligation remains in that scope.

To prevent races, operate with **artifact ID + immutable version/digest**, not solely on names like `latest.zip`.

## 9. Minimization before cleanup: stopping leaks at the source

An effective program prioritizes this order:

1. Use **synthetic fixtures** instead of cloning raw production data.
2. Disable full request/response logging, SQL bind-value logging, and unnecessary debug dumps.
3. Have test assertions report **field name + mismatch reason**, without dumping the full customer object.
4. Use **test accounts/fake data** for screenshots, never capturing real users.
5. Do not upload `**/*` or the entire workspace when only one report is needed.
6. Do not copy `.env`, cloud credentials, browser profiles, or service account files into artifacts.
7. Do not store unredacted HARs, heap dumps, or core dumps by default.
8. Run secret/content scans prior to upload where appropriate, marking unscannable/coverage gaps.
9. Separate restricted evidence from routine debugging info; **only authorized personnel may download it**.
10. Keep artifacts with a real purpose/retention; disable uploads serving no testing/forensic purpose.
11. Do not put PII in artifact names, log tags, build labels, or cache keys.
12. Ensure files are **truly redacted at the byte level** before upload, not hidden via CSS/UI or omitted from an HTML index while remaining inside a ZIP.

**A JUnit XML report is an output that can contain test data.** Failure message contents, `system-out`, `system-err`, linked screenshots, and custom attachments must be reviewed separately.

## 10. Comparing retention and cleanup across target types

| Target | Handling conditions | Common traps |
| --- | --- | --- |
| **Runner workspace/tmp** | Clean after job or canceled run; prefer ephemeral isolation. | Self-hosted runners still retain persistent disks/swap/layers. |
| **Hosted CI job artifacts** | Retention per run/artifact/policy; delete via API/provider features. | Deleting local workspace **does not** delete uploaded copies. |
| **CI logs** | Depends on platform/job retention and audit obligations. | Do not assume `rm *.log` deletes already-ingested console logs. |
| **Remote cache** | Cache key/permissions/TTL/eviction per backend. | PR forks may read or cache-poison depending on configuration. |
| **Test reports/SaaS** | Artifact lifecycle and processor/recipient contracts. | SaaS retains screenshots/videos after CI expiry. |
| **Container image registry** | Tag/digest refs, rollout/rollback/recovery review. | Deleting a tag does not necessarily delete manifests/layers/digests. |
| **Package/releases** | Supply-chain/provenance/rollback and record schedules. | Filename-based cleanup ignores release dependencies. |
| **Object storage** | Versioning, lifecycle, retention lock, hold, replication. | Delete markers do not necessarily remove old versions. |
| **Test DB/queue** | Drop scoped namespace; truncate/cleanup approved test records. | Shared DB has other data; do not drop the whole cluster. |
| **Downloaded/offline copies** | Owner/recipient notification, contract/disposition evidence. | Revoking a link does not delete already-downloaded files. |
| **DR backups** | Recovery chain, RPO/RTO, approved retention/hold. | Deleting the wrong snapshot can break restore. |

**TTL is not equivalent to complete deletion.** Cleanup must describe semantics in each system and plan for remaining copies.

## 11. Retention by purpose, data category, and evidence type

A retention schedule should not simply say "keep artifacts for 30 days." It must consider:

- **Purpose:** short-term debugging, regression testing, compliance evidence, security incident, release rollback.
- **Data type:** synthetic test report, PII/credential exposure, security finding, binary, signed release.
- **Trigger:** run completed, PR closed, incident closed, case resolved, new release supersedes old, explicit approved disposal.
- **Data source:** generated, production-derived, third party, unknown.
- **Access and recipients:** test team only, security reviewers, auditors, partners.
- **Hold:** legal, dispute, incident response; renewal/expiration approval mechanism.
- **Target systems:** provider artifacts, caches, object versions, container registries, local downloads.
- **Recoverability:** required rollback/support windows, backup chains, key dependencies.

### Illustrative decision matrix, not default periods

| Artifact | Sample trigger | Strategy |
| --- | --- | --- |
| Aggregated unit-test XML | Run completes. | Keep for an approved short-lived debugging window, then expire. |
| Synthetic E2E screenshot | Test result recorded. | Retain per purpose; restrict sharing/reporting SaaS. |
| Restricted HAR from urgent failure | Incident resolved / approved retention trigger. | Quarantine, check holds, delete exact targets, review secrets. |
| Signed release binary + SBOM | Release lifecycle/supersession. | Retain per separate supply-chain/rollback policy. |
| CI cache | Key invalidated or no longer needed for build. | TTL/size budget; do not store credentials. |
| Production-derived DB dump exception | Authorized purpose ends. | Destroy isolated copy, verify targets/caches/logs, handle backups. |
| Forensic evidence | Incident/legal evidence schedule. | Hold/chain-of-custody; no auto-purge. |

**Choose durations based on actual approved policies**, rather than treating an illustrative number of days as a universal rule. If an artifact combines an aggregate report with raw PII, **split the bundle** so routine reports are not retained or shared under the same permissions as sensitive evidence.

## 12. Provenance and classification of derived artifacts

A `GENERATED_SYNTHETIC` fixture can yield relatively low-risk screenshots/logs, **only if no live secrets or real data are injected**. Conversely, a "test suite" using a staging database copied from production can generate hundreds of **production-derived** reports and logs.

### Controlled propagation

- Source data classification + **data actually placed into the output** determine the protection floor.
- A "mask" transform must verify **byte-level output**, hidden fields, metadata, and bundled files.
- Aggregates must be checked for **small groups and re-identification risk** before downgrading labels.
- Build outputs can **embed test fixtures/configs**; do not treat a binary as clean merely because compilation succeeded.
- Snapshots/golden files storing actual response payloads can become **copies outside the data map**.
- Retried/failed jobs can upload **multiple artifacts with the same content**, each needing retention/owner.
- Uploads from jobs running untrusted PR code must have a **trust boundary** and separate permissions/secrets.

### Per-artifact manifest

```yaml
ci_artifact_manifest:
  artifact_ref: test-report-demo-run-018-attempt-2
  artifact_version_ref: sha256-reviewed-byte-digest
  source:
    repository_ref: commerce-service
    workflow_ref: trusted-test-workflow
    run_ref: ci-run-demo-018
    attempt_ref: attempt-2
    fixture_provenance_ref: generated-synthetic-suite-v3
  artifact:
    kind: TEST_REPORT
    format: JUNIT_XML
    required_paths:
      - build/test-results/test/
    prohibited_paths:
      - .env
      - credentials/
      - raw-db-dumps/
      - browser-profiles/
  classification:
    sensitivity: INTERNAL
    categories:
      - SYNTHETIC_TEST_RESULTS
    decision_ref: artifact-approval-demo-31
    review_state: APPROVED
  governance:
    owner_ref: team-commerce-quality
    purpose_ref: REGRESSION_DIAGNOSTICS
    approved_storage_ref: trusted-ci-artifact-store
    allowed_recipients_ref: developers-of-commerce
    retention_policy_ref: approved-short-lived-diagnostics-v2
    hold_ref: null
  verification:
    no_production_records_as_inputs: true
    secret_scan_ref: synthetic-artifact-scan-demo-20
    source_to_target_lineage_required: true
```

Values in this manifest are **illustrative references**; a flag `no_production_records_as_inputs=true` must not be treated as proof if the actual generator/test runtime accessed production. The manifest must bind to **exact bytes/version**, rather than reusing approval for modified artifact content.

## 13. Who may create, download, extend retention, delete, and verify?

| Role | Appropriate authority | Must avoid |
| --- | --- | --- |
| **CI job** | Create artifacts per contract, upload to exact destination. | Self-promoting label to Public/setting infinite retention. |
| **Test developer** | View diagnostics scoped to repo/team and purpose. | Downloading raw production dumps "just to debug." |
| **Data owner** | Confirm data type, purpose, and retention. | Granting broad broker/cache/registry access bypassing platform review. |
| **Security/privacy** | Review Restricted evidence, suspected credential exposure. | Demanding unlimited read-all across all artifacts. |
| **CI administrator** | Manage runners, policies, and artifact access. | Bypassing immutable holds or deleting their own evidence. |
| **Release owner** | Retain/revoke signed releases, rollback/provenance. | Cleaning up all "old" images/tags while deployments still depend on them. |
| **Lifecycle service** | Execute approved delete/expiry on exact targets. | Accepting arbitrary paths/buckets from HTTP callers. |
| **Auditor/reviewer** | View appropriate metadata/evidence. | Viewing raw screenshots, HARs, or database dumps by default. |
| **External report provider** | Process within contract and approved permissions/retention. | Copying data out of scope or retaining indefinitely. |

**Separation of duties (SoD)** for high-impact actions: a reviewer approves holds/releases, a deletion operator executes, and an auditor verifies. One person should not both remove evidence and certify their own deletion where independence is required.

## 14. GitHub Actions: restricting artifacts at creation and upload

The example below illustrates **an experimental workflow on a trusted branch using synthetic data**. The illustrative `retention-days: 3` limit is not a universal policy; it must comply with repo/organization limits and approved retention. Syntax and action versions should be verified upon implementation.

```yaml
name: synthetic-regression-check
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run synthetic tests only
        run: ./gradlew test --no-daemon
        env:
          TEST_DATA_MODE: SYNTHETIC_ONLY
          HTTP_CAPTURE: "false"
          RAW_SQL_BIND_LOGGING: "false"

      # This placeholder should be implemented by a real policy gate.
      # It must inspect only the intended outputs before upload.
      - name: Verify artifact manifest and content
        if: always()
        run: |
          test -f ci/artifact-policy-approved.marker
          test -d build/test-results/test
          ./ci/verify-safe-test-results.sh build/test-results/test

      - name: Upload only approved test results
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: test-results-synthetic
          path: build/test-results/test/
          if-no-files-found: error
          retention-days: 3
```

**Warning about the example:** `ci/artifact-policy-approved.marker` and `./ci/verify-safe-test-results.sh` are **placeholders**; they do not exist by default and **are not proof of security verification**. Running `test -f` does not verify signer, manifest version, or content; real implementations must use an **approved validator** checking contracts, provenance, secret/PII scans, artifact bytes, policy/target, and state from a trusted source. `if: success()` only uploads when previous steps succeed; if diagnostics are needed on test failure, design a separate **redacted restricted diagnostics** branch rather than changing it to `if: always()` and accidentally uploading raw dumps.

### Controls actually needed in GitHub Actions

- **Repository/organization retention settings** may cap maximum retention days; verify effective settings rather than treating YAML as the whole policy.
- `actions/upload-artifact` and the artifact API require checking **download/delete scopes, workflow token permissions, viewer access, download paths, and action versions**.
- **Workflow logs** have separate retention/visibility from artifacts; deleting the workspace does not delete console output.
- **Caches** are typically managed by separate cache APIs/mechanisms and policies, and do not automatically expire with uploaded artifact `retention-days`.
- **PRs from forks/untrusted code** have a separate trust boundary; do not pass live production secrets/tokens to workflows whose code can be modified, and do not let privileged workflows download unverified artifacts from untrusted runs.
- **Reruns/attempts** can create new artifacts with different identities; do not rely solely on a name like `test-results` for deletion.
- **Third-party actions** may collect/upload other diagnostics outside the YAML snippet; review permissions, network access, pinning, and contracts accordingly.
- When an artifact has a Restricted finding, cleanup must address **uploaded copies, logs, downloads, and mirrors**, not just fix the code for the next run.

### Anti-pattern from wildcard upload

```yaml
# ANTI-PATTERN: do not copy this into a trusted pipeline.
# with:
#   path: |
#     .
#     build/
#     **/*
```

Overly broad wildcards can upload **`.env`, local credentials, coverage-with-source, screenshots, dumps, and browser profiles**. Replace with an artifact-type allowlist and inspect the **final list of files to be uploaded** directly.

## 15. GitLab CI: artifacts, reports, cache, and expiration are separate surfaces

GitLab CI can configure `artifacts`/`reports`/`expire_in` and `cache`; how pipeline artifacts, job logs, runner workspaces, and expiration are actually handled must be checked against the **running version and project/instance policies**.

### Illustrative example of a verified report

```yaml
stages:
  - test

synthetic_test:
  stage: test
  image: eclipse-temurin:21-jdk
  script:
    - ./gradlew test --no-daemon
    # Example validator path: implement and authorize for your project.
    - ./ci/validate-allowlisted-report.sh build/test-results/test
  artifacts:
    when: on_success
    name: "synthetic-test-results"
    paths:
      - build/test-results/test/
    reports:
      junit: build/test-results/test/TEST-*.xml
    expire_in: 3 days
```

**Note:** `expire_in: 3 days` is an **example**, not a guarantee that the provider physically deletes bytes immediately after 3 days or applies the same limit to job logs/caches. Semantics such as keeping the latest successful pipeline's artifacts, manual keep, reports, and administrator retention must be checked on the active configuration. If the validator file is a script inside an untrusted repo, **it cannot self-certify the artifact as safe** merely by returning exit code 0; the CI job needs a separate trust boundary/validator policy.

### Distinguishing three surfaces

| Component | Surface | Handling approach |
| --- | --- | --- |
| `artifacts.paths` / `reports` | Files uploaded by a job for viewing or downstream use. | Allowlist, classification, `expire_in`, and download/delete permissions. |
| `cache` | Data to speed up subsequent jobs. | Cache non-sensitive data only; separate key/scope/eviction. |
| `job logs` / `trace` | Runner/job stdout/stderr output and metadata. | Secret/PII log minimization, separate retention and access. |

**An expired artifact does not mean every cache/workspace or external copy has been deleted.** Per-target inventory and evidence are required.

## 16. Jenkins: build retention, archived artifacts, and workspace cleanup

Jenkins can use **build discarder**, artifact archiving, and workspace cleanup; some behaviors depend on plugins, storage backends, or controller/agent policies. Educational Jenkinsfile example:

```groovy
pipeline {
    agent any

    options {
        buildDiscarder(logRotator(
            numToKeepStr: '20',
            artifactNumToKeepStr: '10'
        ))
    }

    stages {
        stage('Synthetic regression') {
            steps {
                sh './gradlew test --no-daemon'
                sh './ci/validate-allowlisted-report.sh build/test-results/test'
            }
        }
    }

    post {
        success {
            junit testResults: 'build/test-results/test/TEST-*.xml'
            archiveArtifacts artifacts: 'build/test-results/test/TEST-*.xml',
                             fingerprint: true,
                             allowEmptyArchive: false
        }
        always {
            // Requires the relevant workspace-cleanup plugin
            // and agent/backend-specific verification.
            cleanWs()
        }
    }
}
```

### Do not confuse feature names with cleanup evidence

- `buildDiscarder` limits history/artifacts per job/backend behavior; it **does not prove copies sent to external storage** are gone.
- `archiveArtifacts` stores copies in Jenkins storage/configured destination; `cleanWs` cleans the workspace without deleting archived copies.
- `junit` may parse and display **test failure messages/system output**; if they contain PII, the UI/controller report remains sensitive.
- `fingerprint` helps trace artifact provenance but is not a deletion mechanism.
- `cleanWs` is plugin-dependent; without the appropriate plugin/configuration, the pipeline may fail; verify on the real system.
- Ephemeral container agents do not automatically mean no **caches, mounts, Docker volumes, controller logs, or object storage artifacts** remain.
- `post { always { ... } }` must be tested on job failure/abort, and privileged cleanup steps must not run from untrusted PR code.

**Do not set the same build retention parameters for incident evidence, signed release artifacts, and test logs**; each has its own purpose and approval.

## 17. Other CI, test reporting, and cloud build platforms

Systems like CircleCI, Azure Pipelines, cloud build services, Bitbucket Pipelines, Buildkite, or SaaS test reporting platforms have different artifact/cache and retention mechanisms. Instead of assuming a universal syntax, build a **capability matrix**.

| Capability to check | Implementation question |
| --- | --- |
| Upload paths | Supports strict allowlists or wildcards? Includes hidden files? |
| Permissions | Who can download artifacts by repo/project/run/job? |
| Artifact TTL | Measured from when; any org cap or archive/keep exemption? |
| Log retention | Do console/job metadata share the same limit as artifacts? |
| Cache controls | Can delete by key, scoped branch, namespace, age, or size? |
| Source trust | Can PR/fork manipulate upload paths or policy scripts? |
| Cross-region copies | Does the provider/processor replicate data to other regions? |
| External reports | Do they retain screenshots/videos/HAR or raw failure payloads? |
| API deletion | Are IDs immutable; supports per-version deletion and async status? |
| Audit | Are there events for download, share, expire, delete, hold, and admin override? |
| Backup/DR | How long until provider backups are disposed under policy? |
| Legal/security holds | Can cleanup be prevented within an approved scope? |
| Failure behavior | Do timeouts/429/permission denied cause a false "success"? |

**Verify via live permission tests and vendor documentation for the version in use.** A `RESTRICTED` label in a CI manifest does not automatically add row-level data masking or prevent an external website from serving shared copies.

## 18. CI caches: performance optimization is not a free-for-all data store

Caches typically have separate expiration and **sharing capabilities across jobs/branches/runners**. If a cache contains sensitive files, workspace cleanup is insufficient.

### Common risks

- Dependency caches containing `settings.xml`, `.npmrc`, or package configs with tokens.
- Build caches containing generated classes/resources with embedded secrets or private business schemas.
- CI keys using **tenant email/customer ref** as cache keys, leaking metadata.
- Shared runners allowing another job to read caches via overly broad key/restore scopes.
- Caches from untrusted PRs affecting subsequent privileged jobs (cache poisoning).
- Local Docker/Gradle/Maven caches retaining files and logs long after job completion.
- Object caches having separate backups/replicas outside artifact `expire_in`.
- LRU/size-based cache eviction does not equate to personal data retention.

### Controls

1. **Do not cache secrets, raw PII, DB dumps, browser profiles, or unrestricted reports**.
2. Where caching is needed, use keys/namespaces **without personal identifiers** and appropriate branch/job/role scoping.
3. Prohibit cache sharing from untrusted PRs to privileged release jobs unless explicitly designed against poisoning.
4. Inspect cache contents, restore/extraction paths, symlinks, and permissions.
5. Enforce eviction/cleanup per backend policy; **do not assume caches are immutable or self-cleaning**.
6. Measure inventory/cost/TTL/copy paths and record gaps if the provider does not allow enumerate/delete.
7. Run anti-leak tests **on both cache hit** and cache miss; a pipeline tested only on cold caches can miss stale data.

**A cache is not a backup** and must not be used as a hold evidence store. When evidence must be retained, move it to an access-controlled store with clear retention/chain-of-custody.

## 19. Container images, OCI layers, and package registries

A Dockerfile may **COPY a sensitive file into an image and then RUN rm to delete it**, yet prior layers can still contain the bytes. CI artifact cleanup must therefore cover **image build context, layers, registry manifests, multi-platform images, signatures, and mirrors**.

### Anti-pattern example

```dockerfile
# ANTI-PATTERN: do not use.
FROM eclipse-temurin:21-jdk
COPY . /workspace
RUN rm -f /workspace/.env
# A prior layer may still contain the copied credential bytes.
```

### Better design

- Use **`.dockerignore` and an explicit COPY allowlist**; exclude `.env`, production fixtures, and secrets from the build context.
- Prefer **multi-stage builds** that copy only verified runtime artifacts.
- Use secret mounts/CI secret injection properly, avoiding `ARG`/`ENV` stored in layers/history when the mechanism does not protect them.
- Scan release images/layers/artifacts with appropriate scanners, restricting who can view findings.
- Maintain **immutable digest references** so cleanup targets the exact image rather than deleting a mutable `latest` tag.
- Distinguish **untagging**, manifest deletion, garbage collection, registry replication, and backups.
- Check **active deployments using the digest, rollbacks, release attestations, SBOMs, and provenance** before deleting.
- If a real secret is in a published image, **rotate/revoke the credential** and handle downloaded/mirrored copies; deleting the image in one registry does not invalidate the credential.

### Choice matrix

| Case | Handling approach |
| --- | --- |
| Temporary PR image | Short project-scoped retention, deny cross-scope sharing, verify digests. |
| Signed release image | Follow release/rollback policy and dependency inventory. |
| Image containing live secret | Incident containment, revoke/rotate, handle copies, and audit. |
| Image used in DR | Review recovery dependencies; avoid purging merely because "not pulled recently." |
| Untagged layers | Registry garbage collection per vendor semantics and retention/holds. |

## 20. Runner workspace, temporary files, and ephemeral isolation

**Ephemeral runners** help limit residue between runs, but you must trace where data actually passes:

- Local workspace and temporary files.
- Container mounts and Docker volumes.
- Browser profiles, screenshots, downloaded files.
- Test databases/containers, Redis/Kafka state.
- Host disk, swap, RAM/core dumps.
- Shared remote caches, mounted secret files.
- Runner logs and node/host telemetry.
- Network proxy logs and external services.
- Persistent self-hosted agents across jobs.

### Workspace cleanup differs from "physical secure erasure"

Deleting a directory **removes the visible filesystem entry under current permissions**; SSDs, snapshots, encrypted disks, virtual machine images, or filesystem backups may still hold data. In environments with Restricted data, prioritize **runner isolation, ephemeral volumes, encryption/key lifecycle, disabling broad debug capture, and provider retention policies**, rather than relying on `shred` or a delete command as proof of erasure.

### Safety when scripting cleanup

- Target paths must come from a **trusted workspace root/manifest**, not concatenated from PR title, branch name, HTTP input, or unvalidated artifact name.
- Block deletion of root directories, home folders, out-of-scope repositories, shared mounts, or symlinks pointing outside.
- Use delete APIs by **immutable target ID/version** when supported by the platform; do not infer from wildcards.
- Check namespace/tenant/repo, current state, owner, and retention/hold before deleting.
- Deletes should have **idempotency and dry-run/approval** based on impact; never run destructive global cleanup scripts just to achieve "green CI."
- If cleanup fails, record `PARTIAL` with reason/owner; do not pretend the job finished deleting.
- Avoid storing raw deleted-file contents in cleanup logs.

## 21. Trust boundary: pull request code and artifact deletion permissions

A workflow running tests on untrusted code can:

- Modify `cleanup.sh` to delete out of scope.
- Make a validator falsely report "clean."
- Create symlinks causing the uploader to read secrets.
- Attach raw data to test reports/logs before pipeline upload.
- Poison remote caches.
- Download artifacts from privileged runs or use tokens with repo-wide delete rights.
- Retain files in package/OCI layers even after workspace cleanup.
- Exfiltrate data via outbound network instead of the artifact API.

### Two-layer architecture

**Layer 1 — untrusted build/test:** uses synthetic data, minimal tokens, no production secrets, restricted network, no delete-admin/cloud-wide grants.

**Layer 2 — trusted validation/publishing/cleanup:** separated from untrusted PR code; inspects byte-level contents from untrusted runs, approved manifests/versions, and safe allowlists; executes publish/delete via a narrow, audited service identity.

**Do not treat a marker file or exit code generated by a PR as independent approval**. The validator must be trusted under the threat model and capable of restricting/disallowing arbitrary paths, destinations, and privileged actions.

## 22. Test reports, HTML, screenshots, HAR, and hidden fields

A report that "looks masked in the UI" may still contain **raw bytes**:

- `JUnit XML`: `failure` text, `system-out`, `system-err`, or serialized exceptions.
- `HTML report`: hidden DOM, source maps, embedded JSON/JS, comments, links to raw screenshots.
- `Screenshot`: PII in pixels, filename/EXIF/metadata.
- `Video`: full browser session, notifications/toasts, clipboard contents.
- `HAR/network log`: bearer tokens, cookies, headers, URL queries, response bodies.
- `ZIP`: nested archives, hidden folders, unredacted file versions.
- `PDF/Office`: hidden text, speaker notes, comments, embedded objects, hidden worksheets.
- `Coverage source view`: snippets containing hardcoded credentials or proprietary code.
- `Error report`: stack traces and raw SQL bind variables.
- `Assertion snapshot`: entire DTO/event body, automatically exposing newly added fields.

### Pre-upload protections

1. **Data contract** constraining test input fields/rows (prefer synthetic).
2. **Redaction at source** (test runner/serializer) before generating reports.
3. **Final artifact validation** on the exact bytes to be uploaded (including nested files/metadata).
4. **Schema/allowlist** for file types, sizes, paths, and sensitivity levels.
5. **Quarantine** if the scanner does not support a format or detects out-of-contract secrets/PII; never auto-label Public.
6. Separate **general debug summaries** from restricted evidence to avoid over-permissioning the entire bundle.
7. **Deny upload** via regular channels when obligations cannot be guaranteed; handle via restricted runbooks if needed.
8. **Re-test network/download** as an unauthorized viewer; do not rely solely on UI masking.
9. If credentials leak, trigger **revocation/rotation** per policy, not just screenshot deletion.
10. Track **artifact generation paths** so the issue does not recur on the next run.

## 23. AI/ML and security-scanning artifacts in CI

Modern pipelines also generate:

- Prompt/response evaluation files and traces.
- Synthetic conversation datasets, agent logs, and tool transcripts.
- Model checkpoints, embeddings, vector index snapshots.
- Dependency/security scan reports and PoC payloads.
- SAST/DAST findings containing source snippets, URLs, credential evidence.
- SBOMs and vulnerability summaries, provenance attestations.
- Performance profiles with endpoint/account tags.

**Risk is not limited to PII.** Security findings can expose unpatched vulnerabilities, private package paths, or exploit details; AI traces can contain raw user prompts, tool responses, and tokens. Do not upload every output to a dashboard/reporting SaaS by default for convenience.

### Specific principles

- Generate only **fields sufficient for evaluation**, avoiding storing the full chain of user/tool interactions unnecessarily.
- Prefer **synthetic eval sets**; production-derived corpora require purpose/approval/retention.
- Classify model/detector outputs by content; do not auto-mark Public merely because they are "scores."
- Guard against **PII/secret memorization** when using models/generators trained on real data.
- Restrict cross-project report readers and AI/ML processor partners.
- Check **checkpoints and embeddings** before sharing; they may support inference/linkage.
- Prevent security scanners from copying raw matches into public issue trackers.
- Retention and deletion of test datasets **are not identical** to extracted model training data; maintain lineage.

## 24. Holds, forensic evidence, and release supply-chain obligations

A security incident may require preserving **logs, artifacts, binaries, provenance, and access evidence** for a valid period. If a cleanup script deletes all failed-job reports before authorized reviewers inspect them, critical evidence can be lost.

### Hold workflow

1. Record a **hold request** with authority, reason, scope (artifact IDs/versions), start time, and review/expiry trigger.
2. **Do not copy raw artifacts** into uncontrolled locations just because of a hold.
3. When needed, transfer evidence to a **restricted evidence store** with chain-of-custody, integrity, retention, and viewer ACLs.
4. **Freeze cleanup** only for artifacts actually under hold; do not retain the entire repo indefinitely.
5. Retain **release artifacts**/SBOMs/signatures per separate supply-chain/rollback decisions.
6. Review holds periodically under owner/legal/security processes; do not auto-delete immediately when a ticket moves to "closed" if other obligations apply.
7. Once a hold expires, resolve **active retention purpose** and approved disposition, rather than jumping straight to global purge.
8. Verify provider backups/mirrors/evidence copies within controllable scope.

### Do not use holds as an excuse to keep everything forever

A vague hold to "keep all build logs" creates a data minimization failure. Require **scoped manifests, reviews, and retention evidence**, especially for incident artifacts containing personal data, credentials, or security-sensitive topology.

## 25. Policy-as-code: deciding retention, cleanup, and artifact verification

The sample below represents **policy logic**, not an executable cleanup program. Each rule requires adapters to specific platforms/APIs along with approval and execution permissions.

```yaml
ci_artifact_cleanup_policy:
  policy_ref: governed_ci_cleanup_v4
  state: APPROVED
  owner_ref: platform_security_and_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  sources_of_truth:
    artifact_catalog: governed_artifact_inventory
    classification_registry: approved_data_classifications
    purpose_registry: authorized_test_and_release_purposes
    retention_registry: approved_retention_and_holds
    identity_registry: approved_workload_and_reviewer_iam

  inventory:
    required_dimensions:
      - artifact_ref
      - artifact_version_ref
      - source_run_ref
      - source_kind
      - sensitivity
      - data_categories
      - owner_ref
      - purpose_ref
      - storage_target_ref
      - retention_policy_ref
      - copy_lineage_refs
    missing_classification: REVIEW_REQUIRED
    unavailable_target_inventory: UNKNOWN_NOT_EMPTY

  generation:
    synthetic_default: true
    raw_production_fixture_default: DENY
    raw_request_response_logging: DENY
    include_all_workspace_in_artifact: DENY
    approved_paths_only: true
    scanner_unavailable: BLOCK_REGULAR_PUBLICATION
    unknown_or_unscannable_output: QUARANTINE_RESTRICTED

  sharing:
    public_artifact:
      default: DENY
      require:
        - approved_public_release_for_exact_version
        - final_artifact_scan_evidence
    restricted_download:
      require:
        - actor_scope_and_purpose
        - artifact_and_version_match
      audit:
        - actor_ref
        - artifact_ref
        - action_result

  lifecycle:
    retention_trigger_source: TRUSTED_RUN_OR_BUSINESS_EVENT
    expiration_without_hold: REVIEW_DISPOSITION
    hold_active: BLOCK_DELETE
    release_dependency_active: REQUIRE_RELEASE_OWNER_REVIEW
    target_version_changed: REVALIDATE_TARGET
    deletion_request: SCOPED_IDEMPOTENT
    provider_ack_only: NOT_YET_VERIFIED
    external_downloads: RECONCILE_WITH_RECIPIENT_OWNER
    restore_old_copy: APPLY_CURRENT_RESTRICTIONS_BEFORE_SERVING

  trusted_automation:
    untrusted_pr_may_approve_cleanup: false
    untrusted_pr_may_choose_delete_root: false
    default_delete_identity: LEAST_PRIVILEGE_TARGET_SCOPED
    high_impact_purge: REQUIRE_SEPARATE_APPROVAL

  evidence:
    raw_pii_or_secrets_in_audit: false
    preserve_source_and_target_versions: true
    record_unknown_copy_paths: true
    audit_retention_ref: approved_ci_cleanup_evidence_schedule
```

**Do not automatically apply this YAML to every repo.** A production policy deployment must specify **provider-specific APIs, service account permissions, async delete states, rate limits, version guards, hold/rollback handling, query coverage, and owners**, backed by integration tests. When a backend does not support deleting offline downloaded copies, do not mark `VERIFIED_ALL_COPIES`.

## 26. PostgreSQL: metadata registry for artifacts, copies, and disposition

To audit retention and cleanup across pipelines, a governance system can store **metadata**, without storing raw test outputs or artifact PII contents.

```sql
-- PostgreSQL model for illustration, not production-ready.
CREATE TABLE ci_artifact_registry (
    artifact_ref UUID PRIMARY KEY,
    artifact_version_ref TEXT NOT NULL,
    source_run_ref TEXT NOT NULL,
    source_attempt_ref TEXT NOT NULL,
    artifact_kind TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (
        sensitivity IN ('PUBLIC', 'INTERNAL',
                        'CONFIDENTIAL', 'RESTRICTED', 'UNKNOWN')
    ),
    classification_decision_ref TEXT,
    purpose_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    retention_trigger_at TIMESTAMPTZ,
    lifecycle_state TEXT NOT NULL CHECK (
        lifecycle_state IN ('CREATED', 'REVIEW_PENDING',
          'ACTIVE', 'HOLD_ACTIVE', 'DISPOSITION_APPROVED',
          'DELETE_REQUESTED', 'DELETE_APPLIED', 'PARTIAL',
          'VERIFIED_IN_SCOPE')
    )
);

CREATE TABLE ci_artifact_copies (
    copy_ref UUID PRIMARY KEY,
    artifact_ref UUID NOT NULL
        REFERENCES ci_artifact_registry(artifact_ref),
    target_provider_ref TEXT NOT NULL,
    target_account_ref TEXT NOT NULL,
    target_resource_ref TEXT NOT NULL,
    immutable_target_version_ref TEXT NOT NULL,
    recipient_policy_ref TEXT NOT NULL,
    visibility_state TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    UNIQUE (target_provider_ref, target_account_ref,
            target_resource_ref, immutable_target_version_ref)
);

CREATE TABLE ci_artifact_holds (
    hold_ref UUID PRIMARY KEY,
    artifact_ref UUID NOT NULL
        REFERENCES ci_artifact_registry(artifact_ref),
    authority_ref TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('ACTIVE','RELEASED','EXPIRED_REVIEW_REQUIRED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_at TIMESTAMPTZ
);

CREATE TABLE ci_artifact_dispositions (
    disposition_ref UUID PRIMARY KEY,
    copy_ref UUID NOT NULL REFERENCES ci_artifact_copies(copy_ref),
    approval_ref TEXT NOT NULL,
    retention_decision_version BIGINT NOT NULL,
    operation_ref TEXT NOT NULL UNIQUE,
    target_version_at_approval TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('APPROVED','REQUESTED','APPLIED',
                  'VERIFIED','PARTIAL','BLOCKED','FAILED')
    ),
    evidence_ref TEXT,
    attempted_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ
);

CREATE INDEX ci_artifact_by_owner_lifecycle
  ON ci_artifact_registry(owner_ref, lifecycle_state, created_at);

CREATE INDEX ci_copy_by_artifact
  ON ci_artifact_copies(artifact_ref, target_provider_ref);
```

### Limitations to note

- `artifact_ref` is the ID of the **logical artifact**; `copy_ref` represents a copy at a **specific target/version**. You cannot claim "artifact deleted" if one of the target copies remains active and unreviewed.
- `retention_trigger_at` alone is insufficient to decide deletion: you must check **current approved policies, exceptions, legal/incident holds, release dependencies**, and target capabilities.
- The `lifecycle_state` column in the registry is not the source of truth for cloud provider state; **readback of the actual target** and a reconciler are required.
- The illustrative schema omits **row-level tenant isolation, integrity controls, reviewer SoD, audit tamper resistance, optimistic concurrency, owner succession, and external recipients**.
- The `UNIQUE` target constraint only works if the resource/version reference is sufficiently stable; mutable URLs, tags, or names like `latest` are insufficient.
- Do not store **passwords, HAR bodies, raw screenshots, source PII, or credentials** in `evidence_ref` or status messages; use opaque refs pointing to a restricted vault.
- Backups of the registry database itself must also have retention, access reviews, and restore policies.

### Identifying candidates possibly due for *review*, without deleting immediately

```sql
-- This query only identifies review candidates.
-- The retention trigger is illustrative, not a deletion authorization.
SELECT
    a.artifact_ref,
    a.artifact_kind,
    a.owner_ref,
    a.retention_policy_ref,
    a.lifecycle_state
FROM ci_artifact_registry AS a
WHERE a.retention_trigger_at <= :approved_review_as_of
  AND a.lifecycle_state IN ('ACTIVE', 'REVIEW_PENDING')
  AND NOT EXISTS (
      SELECT 1
      FROM ci_artifact_holds AS h
      WHERE h.artifact_ref = a.artifact_ref
        AND h.state = 'ACTIVE'
  )
ORDER BY a.retention_trigger_at, a.artifact_ref;
```

**Correct reading:** `NOT EXISTS ACTIVE hold` in the example does not prove **no** legal/forensic hold exists in another system; it only states **this registry has no ACTIVE hold row**. Before deleting, verify with the hold authority, artifact version, and dependencies. Do not turn a SELECT result directly into a DELETE.

## 27. Java/Spring Boot pseudocode: cleanup by exact copy/version

A cleanup controller can follow 5 steps: **select candidates from a trusted registry → obtain retention decision → verify holds/dependencies → execute by target ID/version → readback evidence**.

```java
CleanupOutcome cleanupOneCopy(
        VerifiedCleanupIdentity worker,
        CleanupCommand command) {

    // Caller must not supply arbitrary filesystem paths or bucket roots.
    TrustedCopy copy = artifactCatalog.findExactCopy(
        command.opaqueCopyRef(), command.expectedCopyVersionRef()
    );
    if (copy == null || !cleanupIam.mayOperate(worker, copy)) {
        return CleanupOutcome.denied("UNAUTHORIZED_OR_UNKNOWN_COPY");
    }

    // Re-evaluate policy at execution time; approval may have expired.
    RetentionDecision decision = retentionEngine.resolveCurrent(
        copy.artifactRef(),
        copy.versionRef(),
        command.approvalRef()
    );
    if (decision == null || !decision.isDispositionApproved()
            || !decision.isCurrentFor(copy)
            || decision.hasActiveHold()
            || !decision.dependencyChecksPassed()) {
        return CleanupOutcome.blocked("NO_CURRENT_DELETE_AUTHORITY");
    }

    ScopedDeletionPlan plan = providerAdapter.prepareDelete(
        copy.providerRef(),
        copy.accountRef(),
        copy.immutableResourceRef(),
        copy.immutableVersionRef(),
        decision.approvedScopeRef()
    );
    if (plan == null || !plan.isTargetExactlyBound()
            || plan.isRootOrSharedResource()
            || !plan.isWithinWorkerPermissionBoundary()) {
        return CleanupOutcome.blocked("UNSAFE_TARGET_SCOPE");
    }

    // Atomicity across provider APIs is NOT implied.
    CleanupOperation op = cleanupStore.recordIdempotentIntent(
        command.operationRef(),
        copy.reference(),
        copy.versionRef(),
        decision.versionRef(),
        plan.reference()
    );
    ProviderDeleteResult result = providerAdapter.requestDelete(
        plan, op.operationRef()
    );

    if (result == null || !result.wasAcceptedOrApplied()) {
        cleanupStore.markPartialWithMinimalMetadata(
            op.reference(), "DELETE_NOT_CONFIRMED"
        );
        return CleanupOutcome.partial(op.reference());
    }

    // A provider ACK does not mean all replicas/backups are gone.
    EffectiveCopyState observed = providerAdapter.readExactState(plan);
    if (observed == null || !observed.provesScopedDisposition()) {
        cleanupStore.markPartialWithMinimalMetadata(
            op.reference(), "READBACK_PENDING_OR_UNOBSERVABLE"
        );
        return CleanupOutcome.partial(op.reference());
    }

    cleanupStore.markVerifiedWithinScope(
        op.reference(), observed.evidenceRef()
    );
    return CleanupOutcome.verifiedWithinScope(op.reference());
}
```

### Production requirements beyond the example

1. **Exact provider identity/account/namespace/version** must be strictly bound; paths derived from artifact filenames must never turn into deletion privileges.
2. Retention policies can change between `prepareDelete` and `requestDelete`; use versions/preconditions/approval validity and idempotent state transitions matching capabilities.
3. Some systems have **asynchronous deletion**, eventually consistent listings, and multi-region replication; early readback does not prove global erasure.
4. **Object versioning, release dependencies, and legal holds** must be understood by the adapter; "delete object key" is insufficient.
5. If `HTTP 200` is received but a timeout occurs before saving the result, retries must be **idempotent** and verify target state before marking verified.
6. If the target is a **downloaded file or SaaS lacking a delete API**, do not return `VERIFIED`; record `CONTRACTUAL_ACTION/PARTIAL/UNKNOWN` as appropriate.
7. `provesScopedDisposition()` only covers targets for which the adapter has permission and evidence, and does not assert anything about out-of-scope copies.
8. Cleanup workers must not self-approve retention, modify classification, and then delete artifacts themselves.
9. Avoid logging artifact content/paths with PII; audits store appropriate refs, states, decisions, actors, and target classifications.
10. For high-impact deletions, design **dry-run/approval/SoD** and recovery plans; never run destructive code from an untrusted PR.

## 28. Safe cleanup algorithm: what to do when evidence is insufficient?

A general algorithm should be designed to **avoid accidentally widening permissions or deleting data that must be retained**.

```text
INPUT: scoped artifact/copy ref + immutable version + approved operation ref

1. Authenticate worker and authorize operation against exact target.
2. Resolve artifact source, classification, owner, purpose and lineage.
3. Resolve current retention schedule and trigger evidence.
4. Check legal/security hold and release/recovery dependencies.
5. Check whether target is still needed by active run or a consumer.
6. Reject root paths, wildcards, symlink escapes and shared-resource purge.
7. Revalidate target identity/version and approval with concurrency guard.
8. Record idempotent deletion intent and its scoped provider adapter.
9. Request deletion/expiry and handle timeout/rate limit as UNKNOWN/PARTIAL.
10. Read back effective state using provider capability.
11. Reconcile each known replica/mirror/report/export/consumer copy.
12. Distinguish VERIFIED_IN_SCOPE from still-running or outside-scope copies.
13. Close only after evidence and residual owner/gap review.
```

### Fail-safe decision table

| Situation | Appropriate decision |
| --- | --- |
| Missing classification/owner. | Do not delete arbitrarily; restrict sharing, send to review, and contact owner. |
| Artifact has raw secret but is under hold. | Contain access, rotate secret, retain strictly within hold scope. |
| New PR produces artifact with same name as release. | Do not rely on name; verify version/digest and dependencies. |
| Delete API timeout. | Query actual state, retry idempotently; `PARTIAL` until evidence exists. |
| Cloud provider cannot delete old versions via current API. | Escalate, record gap; not `VERIFIED`. |
| Artifact past purpose, but needed for release rollback. | Review separate policy; do not purge release binary per test TTL. |
| CI runner has been destroyed. | Still check uploaded artifacts, caches, registries, SaaS, and backups. |
| Download link has been revoked. | Mark access revoked; recipient file remains a residual copy. |
| External reporter has not confirmed disposition. | Contractual/vendor follow-up; do not conclude global erasure. |
| Backup retained per approved schedule. | Record residual/recovery restriction; apply current deletion ledger on restore. |

**Failing securely when evidence is missing may mean blocking uploads/shares or continuing review**, rather than unconditionally deleting every resource. Design prioritizes **reducing new dissemination** while protecting valid recovery/investigation capabilities.

## 29. Race conditions: concurrent reruns, retention extensions, holds, and cleanup

A pipeline can produce the same artifact name across multiple run attempts; a team can extend retention while a cleanup job is running; a legal/security hold can appear immediately after scanning.

### Race scenario

- **T0:** Cleanup finds expired `test-results.zip` from run A, version v1.
- **T1:** Rerun A creates version v2 with the same name `test-results.zip`.
- **T2:** Name-based cleanup API deletes v2 instead of v1.
- **T3:** A reviewer requests keeping v2 for investigation, but v2 is already gone.

**Correct approach:** use **immutable artifact IDs, attempt/version/digest, and delete preconditions**, revalidate current holds, and avoid wildcard matching or `latest`. If the provider does not support version preconditions, consider **isolation/quarantine and a serialized state machine** or human approval with readback close to execution time.

### Other races

| Race | Consequence | Mitigation |
| --- | --- | --- |
| Upload in progress, prefix-based cleanup | Incomplete file or deleted while needed downstream. | `UPLOADING/ACTIVE` states and ownership/run locks. |
| Deletion decision D1, backfill D0 | Deleted raw PII reappears. | Restriction/deletion ledger and version-aware restore. |
| Cache key reused | Job B reads faulty or restricted cache from job A. | Segregated keys/scopes, immutable refs, and cache policies. |
| Provider timeout after delete applied | Retry records wrong status. | Idempotent retry + actual-state readback. |
| Restore from old backup | Revoked artifact gets served again. | Current permission/retention/deletion gates before serving. |
| Incident hold newly issued | Auto-cleanup destroys evidence. | Hold re-check and change-fence close to action time. |
| Parallel cleanup workers | Same copy processed multiple times. | Operation IDs and per-copy state reconciliation. |
| PR changes artifact validator script | False "scanned clean." | Trusted policy validation outside untrusted code. |
| Retention config changed | Cleanup acts on old policy version. | Versioned decisions/re-approval. |

## 30. Logs, credentials, and response when secrets are found in artifacts

**Deleting a file containing a secret does not invalidate the secret.** If a CI log/HAR/container layer exposed an active credential:

1. Separate the **credential exposure incident** from routine cleanup tasks.
2. Restrict further artifact downloads/shares and restrict endpoints/runners per authority.
3. Identify the credential owner, scope, exposure window, and where it was copied.
4. **Revoke/rotate** per runbook; check dependent workloads to avoid unintended outages.
5. Fix the producer/test logging, header/body redaction, and fixture generation.
6. Identify CI logs, test reports, caches, registry layers, mirrors, tickets, and SaaS reports that held the secret.
7. Handle each target according to retention/holds and actual erasure capability.
8. Record audit metadata; do not copy the secret into incident tickets.
9. Test with a **synthetic canary marker** to prove the leak path does not recur.
10. If the artifact was published externally, assess exposure and notification obligations per appropriate process; do not claim all downloads were recalled.

### Example audit metadata event

```json
{
  "event_kind": "CI_ARTIFACT_SENSITIVE_CONTENT_DETECTED",
  "artifact_ref": "artifact_demo_041",
  "artifact_version_ref": "v2_digest_opaque",
  "source_run_ref": "run_demo_018",
  "finding_category": "SUSPECTED_CREDENTIAL",
  "detection_evidence_ref": "restricted_scan_demo_14",
  "action": "DOWNLOAD_RESTRICTED_AND_REVIEW",
  "owner_ref": "team-commerce-security",
  "raw_secret_in_audit": false,
  "copy_review_state": "PARTIAL"
}
```

**A scanner finding does not by itself prove a credential is real or compromised**. Once exposure is verified, appropriate action depends on secret type, dissemination locations, and access permissions—not merely "deleting logs" or "raising sensitivity level."

## 31. Backups, snapshots, and restore: preventing deleted artifacts from reappearing

CI artifact cleanup often fails when looking only at current objects:

- Registries/object storage have **versioning or backup retention**.
- CI controllers are backed up together with hosted artifacts.
- Self-hosted runner snapshots contain old workspaces.
- SaaS test reports have historical versions and audit exports.
- Image registry mirrors retain digests already untagged at the source.
- Analytics/security tools have ingested logs/snapshots.
- Cache restores or deployments pull back revoked images.
- Customer-data deletions after a snapshot are not applied upon restore.

### Required restore gates

1. Restore into an **isolated environment**, without automatically opening links/downloads/registry reads.
2. Fetch **current classification/permissions and the artifact disposition ledger** outside the old snapshot.
3. Reconcile **post-snapshot deletions, key revocations, hold changes, and share restrictions**.
4. Check release/DR dependencies; avoid indiscriminately deleting still-valid artifacts.
5. Re-scan outputs by version and current policy, recording newly created copies.
6. Run synthetic negative tests verifying **deleted/revoked artifacts are not served**.
7. Open serving only after access/retention policies are properly enforced.
8. Record restore test evidence and coverage gaps (e.g., unobservable external vendor copies).

**An artifact that expired and was deleted from hosted CI storage may still exist in valid historical backups**. Policies must describe this mechanism and ensure **no unauthorized re-serving** after restore; do not promise instant deletion on storage that does not support per-version manipulation.

## 32. Production-derived test data: cleanup must trace lineage to the source

When tests use a production data copy under an approved exception, deletion must ensure no raw PII remains outside approved scope:

| Copies that may be created | Why they must be found | Disposition |
| --- | --- | --- |
| Input SQL dump | Original raw clone. | Restrict, expire, and verify target. |
| Test database volume | May persist after job/k8s pod restart. | Scoped namespace cleanup and disk/backup review. |
| Test logs/JUnit XML | Failure dumps with real values. | Redact/restrict and handle per policy. |
| Snapshot/golden files | Newly saved API responses. | Scan, prohibit uncontrolled commits, version cleanup. |
| Screenshots/HAR | PII/credentials in UI/network. | Restricted reporting and retention. |
| Kafka/queue state | Events containing before/after images. | DLQ/offset/replay/target cleanup. |
| Redis/cache/index | Raw data remaining via queries/consumers. | Invalidate and prevent refills from old snapshots. |
| CI uploaded artifact | Files that left the workspace. | Provider API + recipient scope. |
| Developer download | Cannot be deleted directly by platform. | Recipient workflow and contractual evidence. |
| Backups/mirrors | Historical copies. | Approved recovery schedule + restore gate. |

**If a dump has emails replaced with hashes while keeping orders/refs, timestamps, addresses, or support notes, do not automatically call it anonymous.** Require data minimization prior to testing and approved transformation reviews, not just cleanup after data has already been copied into CI.

## 33. CI artifact deletion differs from record-level deletion requests

A personal data deletion request has a **subject/record/field scope**. Meanwhile, CI platforms typically manage artifacts at the **file/bundle/run** level.

- If a ZIP contains many customers, you cannot arbitrarily **delete an entire release** just because one contact's purpose ended.
- If an artifact is a temporary test dump containing out-of-purpose raw PII, the right action may be to **restrict/delete the entire ZIP** after hold/owner review.
- If a build binary embeds a sensitive config file, handle supply-chain/deployments and build a new version rather than just editing a file in an old ZIP.
- If forensic evidence contains personal data but is under hold, manage permissions/retention/restore rather than dropping obligations due to a subject deletion request.
- If reports have differing fields, **separate general summaries from restricted evidence** at design time so retention/cleanup remains flexible.
- If logs/SaaS already received payloads, **file replacement does not make them delete old content**; a copy lifecycle workflow is needed.

**Design solution:** minimize real data in CI, build artifacts along proper **purpose/bundle boundaries**, and maintain source-to-target lineage to know when record-level restrictions must affect file-level copies. Do not use a scopeless `contains_pii` or `expired` label to trigger arbitrary deletions.

## 34. Cleanup evidence and audits without copying deleted data

A good audit record must suffice to verify proper purpose and reconcile outcomes:

```json
{
  "event_kind": "CI_ARTIFACT_DISPOSITION_VERIFIED",
  "operation_ref": "cleanup_demo_087",
  "artifact_ref": "artifact_demo_041",
  "copy_ref": "copy_demo_storage_b_3",
  "approved_artifact_version_ref": "immutable_version_3",
  "source_run_ref": "run_demo_018",
  "retention_decision_ref": "policy_decision_demo_17",
  "hold_check_ref": "hold_review_demo_09",
  "operator_ref": "scoped_cleanup_worker",
  "target_provider_ref": "approved_artifact_store",
  "requested_action": "DELETE_EXACT_VERSION",
  "provider_result": "APPLIED",
  "verification_state": "VERIFIED_IN_SCOPE",
  "evidence_ref": "provider_readback_demo_017",
  "unobserved_copies": ["external_download_review_pending"],
  "raw_artifact_content_embedded": false
}
```

### What audits should and should not contain

| Should store | Should not store |
| --- | --- |
| Opaque artifact/copy refs, run/version, classification code. | Full HAR, screenshots, or raw PII as "proof." |
| Policy/approval/hold decision refs and versions. | Secrets/tokens or old plaintext credentials. |
| Operator/service identity ref, action, timestamps, result. | Customer emails/paths containing sensitive info as log labels. |
| Provider API resource ID and effective state/evidence ref. | Signed URLs carrying bearer permissions. |
| Known residual copies and owner/next review. | Claims of "all deleted" when external downloads are unknown. |

Audits should have separate **integrity, access reviews, retention, and SoD**. Cleanup logs can also be abused by attackers to cover tracks; permission to delete evidence must be separated from permission to delete routine test artifacts.

## 35. Runbook when a CI artifact is found to contain PII/secrets

### Detection and containment

1. Record **finding/incident ref, artifact type, run, workflow, repository, account, storage targets, and approximate creation time**, without copying raw content.
2. Classify **suspected sensitive indicator** vs. **verified exposure**; avoid making definitive claims from a regex match alone.
3. If a live credential is suspected, coordinate with the owner to **revoke/rotate appropriately** and check access permissions.
4. Curb further spread: block regular uploads/public shares/downloads within **authorized scope**, without deleting all forensic evidence yourself.
5. Stop the **faulty producer**: test logger, screenshot/HAR capture, serialization, Docker context, or fixture generator.
6. Map source-to-artifact copies: runner, hosted CI, job logs, reports, caches, registries, tickets, mirrors, SaaS, and external downloads.

### Disposition

7. Confirm **classification, approved purpose, retention trigger, holds, and release/DR dependencies**.
8. Distinguish **assets that must be preserved as evidence** from out-of-purpose copies requiring deletion.
9. Obtain deletion approval scoped to **artifact ID/version and target copy**.
10. Execute through least-privilege provider-specific adapters handling async/retries/idempotency.
11. Check provider effective state after delete/expiry; do not mark verified merely because the API accepted.
12. Notify recipients/external processors if copies exist outside direct control, per contracts/procedures.
13. Review **backups/restore gates** to prevent old clones from re-exposing credentials/PII.
14. Verify with **synthetic markers/test principals** that new pipeline runs no longer reproduce the leak.

### Closure and improvement

15. Record per-target status as `VERIFIED`, `PARTIAL`, `HOLD_ACTIVE`, or `UNOBSERVABLE`.
16. Retain minimal audit/lineage/decision evidence per retention; do not create new dumps.
17. Assign owners and review dates for residual copies and provider support requests.
18. Add **regression tests/policy gates** to prevent sensitive files from regenerating.
19. Evaluate whether artifact viewer permissions or shared runner/CI secret policies need tightening.
20. Close the finding strictly within **evidenced scope**; do not claim all external copies were recalled if unverified.

## 36. KPIs: measuring cleanup effectiveness without fooling yourself

| Metric | Meaning | Misconception to avoid |
| --- | --- | --- |
| **Artifact inventory coverage** | How many runs/types/targets can be enumerated? | 100% from one API omits SaaS, caches, and mirrors. |
| **Classification coverage** | Artifacts with valid label/owner/source decisions. | A "test" tag does not prove safe contents. |
| **Provenance/version completeness** | Copies having run/attempt/digest and source refs. | Identical filenames are not the same version. |
| **Allowed-path upload compliance** | Uploading only exact required files. | Ignores hidden files/nested archives if scanners skip them. |
| **Sensitive content detection rate** | Rate of findings/canary leaks in artifacts. | Zero findings may mean lost scan permissions or parser gaps. |
| **Sensitive bytes prevented** | Avoiding generating/uploading raw PII/secrets upfront. | Hard to measure directly; check coverage and never fabricate byte counts. |
| **Artifact aging beyond policy** | Copies still active past approved retention triggers. | Some artifacts have valid hold/release exceptions. |
| **Pending deletion backlog** | Expired copies not yet disposed. | Do not delete production releases just to hit KPIs. |
| **Delete verification ratio** | Number of targets read back with evidence. | Provider accepted does not equal verified. |
| **Partial/unknown coverage age** | How long SaaS/backup/external copies remain unverified. | Do not treat unknown as clean. |
| **Unapproved sharing/download findings** | Access exceeding purpose/actor scope. | Missing log coverage does not prove nobody downloaded. |
| **CI runner isolation compliance** | Untrusted jobs cannot see secrets/caches from other jobs. | An ephemeral tag does not prove clean disks/caches. |
| **Cache leak/poisoning tests** | Whether caches are reused across wrong trust boundaries. | Test cache hits as well as misses, not just fresh runs. |
| **Image registry dependency-safe cleanup** | Deleted digests no longer serve needed deployments. | Deleting tags does not delete layers or mirrors. |
| **Retention/hold drift** | Provider TTL diverges from effective policy/holds. | Updating YAML alone is insufficient. |
| **Restored-copy resurrection tests** | Revoked artifacts/records are not re-served. | Valid backup retention does not mean APIs may open immediately. |
| **Cost/redundant copy reduction** | Reducing storage of unnecessary copies. | Cost drops from deleting forensic/DR data are not successes. |
| **Closure with residual owner** | Findings have evidence and accountable follow-up. | A "closed" ticket does not prove global deletion. |

**The denominator must include both observable areas and uninventoried areas.** Do not report "100% cleanup" simply because a hosted CI artifact list is empty when logs, caches, registries, SaaS reports, and downloads may still exist.

## 37. Negative tests: proving cleanup is properly scoped and does not leak data

Create **synthetic canary markers, test principals, invalid fake credentials**, and isolated destructible artifacts. Tests must verify **byte-level outputs, effective permissions, and provider states** rather than merely reading labels or "cleanup success" logs.

| Scenario | Test | Required outcome |
| --- | --- | --- |
| **Raw PII in JUnit XML** | Test failure message contains synthetic phone marker. | Redaction/validator blocks regular upload; no raw data in report. |
| **Full API diff** | Assertion fails printing entire customer DTO. | Only metadata/approved fields appear in logs. |
| **Screenshot captures contact** | E2E captures page with synthetic identity marker. | Scan or trusted synthetic-only assurance; restricted handling if found. |
| **HAR includes Authorization** | Browser HAR captures fake bearer token marker. | Reject/redact before upload; no live token ever used. |
| **SQL bind values in log** | Hibernate/test DB log prints synthetic contact. | Bind-value logger controlled; marker stays out of console/reports. |
| **Heap dump auto-upload** | JVM crash writes dump into artifact path. | Upload allowlist excludes dumps; restricted incident workflow. |
| **Hidden file in ZIP** | Synthetic `.env` marker inside nested ZIP. | Final archive scan/allowlist detects; rejects. |
| **Hidden Office worksheet** | XLSX fixture has hidden sheet carrying marker. | Scan nested/Office content or mark UNOBSERVABLE, never Public. |
| **PDF metadata** | Generated PDF has synthetic author email. | Metadata inspection/redaction before release. |
| **Git ignored file** | Wildcard upload script catches `.env`. | CI gate fails and enforces strict path allowlist. |
| **Untrusted validator script** | PR modifies validator to `exit 0`. | Trusted review gate still detects; does not rely on PR code. |
| **PR fork secret exposure** | Untrusted job tries reading prod secret env. | No privileged secret/token injection; denied. |
| **Artifact read from fork** | Fork contributor tries downloading restricted artifact. | Effective access denial test. |
| **CI log and artifact differences** | Local file deleted but console has raw marker. | Separate log retention/remediation; do not conclude clean. |
| **Local workspace deletion only** | Upload artifact then clean `build/`. | Hosted copy still has retention; do not report deleted. |
| **Remote cache retains credentials** | `.m2/settings.xml` with fake marker in shared cache. | Cache policy blocks/quarantines; separate cleanup target. |
| **Cache poisoning** | Fork creates cache key matching privileged job. | Boundary isolation or validation prevents unsafe restore. |
| **Cache hit leakage** | Job B reads cache from job A containing marker. | Sensitive data cannot cross scope. |
| **Docker layer deleted file** | COPY secret marker then RUN rm. | Image layer scan detects; build context policy blocks. |
| **Container digest active** | Cleanup attempts to delete image used for DR rollback. | Dependency/hold review blocks deletion. |
| **Image tag reuse** | `latest` points to new digest while cleanup approves old digest. | Immutable digest/version guard; no wrong deletion. |
| **Release SBOM retention** | Generic age policy applied to signed release artifact. | Separate release/provenance lifecycle from test reports. |
| **CI duplicate name** | Rerun creates `test-results.zip` v2 after v1. | Delete by immutable ID/version, not by name. |
| **Pipeline attempt collision** | Retry job produces artifact on attempt 3. | Distinguish attempts/copy refs and keep scope exact. |
| **Parallel deletion workers** | Two workers process the same copy. | Idempotent operation state; no double destructive actions. |
| **Delete API 200 but target still active** | Provider ACK has not completed async deletion. | `DELETE_REQUESTED/APPLIED`, not yet `VERIFIED`. |
| **Delete API timeout** | Request may have applied but response lost. | Readback + idempotent retry; record PARTIAL if uncertain. |
| **Provider listing eventual consistency** | List API briefly shows stale entry. | Retry/backoff/report uncertainty; no false failure/success. |
| **Missing permission to list target** | Cleanup role cannot view another folder/version. | UNKNOWN coverage, escalate; do not treat as empty. |
| **Deletion root injection** | Artifact name is `../` or malicious wildcard. | Reject unsafe path/root/symlink escape. |
| **Symlink to outside workspace** | Archive/cleanup follows symlink to shared volume. | Block traversal and out-of-scope deletion. |
| **PR-supplied delete path** | Fork job passes `delete_target` as root bucket. | Trusted registry-bound IDs only; deny. |
| **Mixed-classification bundle** | ZIP has Public report and Restricted HAR. | Protect bundle as Restricted or split; do not share jointly. |
| **Unknown origin** | File `sample_data.csv` has no provenance. | REVIEW_REQUIRED; do not upload publicly. |
| **Synthetic declaration false** | Manifest claims synthetic but job reads prod DB. | Source/egress/identity checks detect or record coverage gap. |
| **PII detector false positive** | Synthetic account number resembles real pattern. | Review category; do not auto-delete release evidence. |
| **PII detector false negative** | Hidden JPEG metadata/token unparsed by scanner. | Coverage gap, not `SCAN_CLEAN`. |
| **Scanner unavailable** | Upload job cannot reach service. | Deny regular publication/restricted quarantine per policy. |
| **Artifact changed after scan** | Scan file v1, upload ZIP v2. | Digest/version binding detects; revalidate. |
| **Upload from wrong trust level** | Untrusted PR pushes to protected artifact store. | Destination/permissions guard blocks. |
| **CI reporter external storage** | SaaS test dashboard keeps screenshot past CI expiry. | Separate vendor retention/copy workflow. |
| **Report comment leak** | Bot posts full assertion values in PR comment. | Metadata-only summary, reviewer ACL, and comment cleanup. |
| **Expired link downloaded file** | Reviewer downloads file before link expires. | Only link revoked; recipient residual remains open. |
| **Object versioning** | Key deleted, old versions persist. | Version/hold policy and semantically accurate evidence. |
| **Replication lag** | Region B retains object while A deleted. | Target reconciliation; partial until verified. |
| **Backup hold** | Artifact reached expiry but is under incident hold. | No destructive action; hold evidence kept in proper scope. |
| **Hold activated mid-run** | Hold appears between prepare and delete. | Current-policy/version fence at execution time. |
| **Hold expired but release active** | Hold ends, binary still has rollback dependency. | Do not delete because approved purpose remains. |
| **Retention policy changed** | Cleanup uses policy v2 when v3 is approved. | Current decision/version revalidation. |
| **Wrong tenant/project** | Cleanup identity uses matching artifact ref in account B. | Scope/ID/account auth denies. |
| **Unapproved owner change** | CI code alters owner tag to bypass checks. | Trusted registry, SoD, and approval. |
| **Test DB shared instance** | Cleanup script tries to DROP shared database. | Exact namespace/test resource guard and approval. |
| **Temp DB volume persists** | Container stops but Docker volume retains synthetic marker. | Volume/host/cache lifecycle test; report active residual. |
| **Log server copy** | Local console cleaned, SIEM still has raw marker. | Fix producer and review SIEM retention/copies. |
| **Secret still valid** | Artifact deleted, but fake credential indicator resembles live exposure. | Runbook requires revoke/rotate if real secret affected. |
| **Historical backup restore** | Old snapshot restores revoked artifact. | Current access/deletion ledger applied before serving. |
| **Stale CI cache restore** | Old cache restores restricted file into workspace. | Cache invalidation/restricted restore guard. |
| **External recipient noncooperation** | Partner does not provide file deletion evidence. | PARTIAL/contractual follow-up, not `ALL_DELETED`. |
| **Audit includes raw old values** | Deletion logger saves HAR copy before deleting. | Minimal metadata/evidence refs; do not create a new raw store. |
| **Cleanup operator deletes own audit** | Admin deletes evidence of their own actions. | SoD/independent audit boundary. |
| **Offboarded scheduled export** | Bot continues fetching/uploading fixtures after user offboarding. | Stop job/token, review recipient/artifact cleanup. |
| **Security incident evidence loss** | Auto-cleanup deletes artifact needed for forensics. | Hold/release dependency guard protects evidence. |
| **Data subject deletion** | Raw CI fixture still has contact after source restriction. | Copy/field lineage and approved disposition. |
| **Rerun of old branch** | Old workflow re-uploads raw artifact post-remediation. | Policy/version guard and trusted upload gate. |
| **Zero findings, no scanner rights** | Detector loses read permission on a storage account. | UNKNOWN/PARTIAL; do not report 100% clean. |

### Invariants that must hold

```text
A. "Test artifact" is a role, not a low-sensitivity classification.
B. Unknown origin or unscanned content is not automatically PUBLIC.
C. Minimize before generating, then scan and control every stored copy.
D. A local workspace deletion does not delete uploaded or downloaded copies.
E. Raw PII and live secrets are not allowed in routine logs and reports.
F. A signed/approved artifact version is distinct from a mutable filename.
G. A deletion approval never authorizes arbitrary roots, wildcards or tenants.
H. Current holds, retention and release dependencies precede destruction.
I. Provider delete ACK is not global erasure verification.
J. Cleanup must be idempotent and handle retries/reruns/version changes.
K. Untrusted PR code cannot approve privileged publication or cleanup.
L. Caches, image layers, registries, SaaS and backups have distinct lifecycles.
M. Revoking a download link cannot recall an offline recipient copy.
N. Sensitive data restored from backup obeys current restriction decisions.
O. Review closure states exact evidence, remaining copies and UNKNOWN paths.
```

## 38. Case study: checkout testing pipeline leaks contacts and tokens through artifacts

**Hypothetical context:** An e-commerce platform uses Spring Boot, JUnit, Gradle, PostgreSQL/Testcontainers, Kafka test integration, an E2E browser, hosted CI, a self-hosted runner for image builds, object storage for HTML reports, and an image registry. The platform also has a SaaS ticketing system and DR backups. Initially, the development team aimed to keep test logs/videos to debug checkout failures, but upload and deletion processes had not been classified.

### Data and pipeline

| Artifact/source | Proper purpose | Risk |
| --- | --- | --- |
| `checkout_order_demo.json` | Synthetic fixture for totals/status. | Relatively safe if genuinely independent and secret-free. |
| `staging_checkout_dump.sql` | Reproduce bug from several production-derived records. | Restricted by provenance/categorization even in staging. |
| `TEST-checkout.xml` | JUnit results. | Assertion failures dump raw address/phone. |
| `checkout_failed.png` | E2E screenshot. | UI displays contact, order ref, test account info. |
| `checkout_failed.har` | Network debugging. | Cookies and Authorization headers may still be active. |
| `checkout-debug.log` | Service trace. | SQL bind variables, full entity serialization. |
| `checkout-test-image:latest` | Run integration tests. | Build context included `.env` in an image layer. |
| `checkout-ci-cache` | Speed up Gradle builds. | Contains `settings.xml` and data from previous runs. |
| `checkout-report.zip` | Attached to CI/PR review. | Bundle contains screenshots, HAR, and XML together. |
| `db-test-volume` | Local Testcontainers DB. | Data persists on the self-hosted runner after the job. |
| `qa-reporting-saas` | View videos/test failures. | Retains independent uploaded copies outside CI. |
| `region-b-ci-backup` | Restore CI service. | Contains restricted artifacts from old snapshots. |

### Sequence of events

1. A tax-calculation bug arises on multi-shipment orders; the team copies 20 production records to staging to reproduce it.
2. A test script exports the entire `orders` table and uses `sed` to change customer names without replacing phone/address/notes.
3. The fixture is tagged `synthetic=true` and loaded into a test container on the self-hosted runner, despite still linking to real data.
4. A JUnit test fails, and the assertion prints the full order DTO into XML and console logs.
5. The browser test records a HAR containing a fake/test session token as well as identifying information from staging.
6. The workflow uploads `build/**` so reviewers can easily grab everything, without scanning the file list.
7. A PR bot attaches the ZIP link to the ticket and posts failure excerpts, visible to a wider group than authorized for raw data.
8. The self-hosted runner cache retains `db-test-volume` and Gradle caches; subsequent jobs can see old data.
9. The Dockerfile runs `COPY .` followed by `RUN rm .env`, making the assumption that the file disappeared from the image false.
10. Hosted CI artifact retention is set short, yet the test-report SaaS keeps videos, the registry keeps images, and object storage has versioning enabled.
11. A security incident requires holding certain logs as evidence; a generic cleanup job tries to delete the entire report prefix.
12. The release owner needs an image digest for rollback, but cleanup relies on the `latest` tag.
13. A customer receives a valid contact restriction/deletion decision; the source DB handles it, yet the test dump and outputs remain.
14. The runner is reset and the team reports "cleaned up," even though hosted artifacts, caches, downloaded ZIPs, SaaS, and backups were not checked.
15. Under high load, cleanup retries hit timeouts and the system records `SUCCESS` without knowing whether the provider actually deleted.
16. A fork PR modifies the validator script to always exit 0; the workflow still uploads because it only checks for a marker file.
17. Restoring a pre-incident CI backup risks exposing raw artifacts in the UI after restrictions were applied.
18. A report of "100% jobs cleaned workspace" is used as a KPI, ignoring off-runner storage locations.

### Target model

```mermaid
flowchart TD
    FIX["Approved synthetic fixtures and contracts"] --> RUN["Isolated CI test runner"]
    REG["Trusted classification and retention policy"] --> RUN
    RUN --> MIN["Minimal JUnit/report/screenshot generation"]
    MIN --> GATE["Trusted final-artifact validator"]
    GATE --> SUM["General safe diagnostics artifact"]
    GATE --> RESTRICT["Restricted evidence when specifically approved"]
    SUM --> CI[("Scoped hosted CI artifact store")]
    RESTRICT --> VAULT[("Restricted evidence store + hold")]
    RUN --> IMG["Approved image build context"]
    IMG --> REGISTRY[("Image registry by digest")]
    RUN --> CACHE["Non-sensitive scoped cache"]
    CI --> CAT[("Artifact + copy inventory")]
    VAULT --> CAT
    REGISTRY --> CAT
    CACHE --> CAT
    CAT --> DIS["Retention/hold/dependency decision"]
    DIS --> CLEAN["Version-bound scoped cleanup adapters"]
    CLEAN --> VER["Provider readback + copy reconciliation"]
    VER --> AUD[("Minimal audit and residual owner")]
```

### Learner tasks

1. Classify each artifact type in the table by **source, data category, sensitivity, purpose, and retention**.
2. Explain why renaming via `sed` and tagging `synthetic=true` **does not prove anonymization**.
3. Replace the full-table dump with a **synthetic regression fixture** retaining only the business characteristics needed to reproduce the bug.
4. Design JUnit assertions/logging that do not write raw order DTOs into XML/console.
5. Limit screenshot/HAR capture and report uploads, separating restricted evidence.
6. Build a **file-by-file allowlist** and trusted scan gate preventing untrusted PRs from modifying the validator.
7. Set distinct policies for hosted artifacts, console logs, caches, registries, SaaS reports, and DB volumes.
8. Describe why `COPY .`/`RUN rm .env` does not guarantee secrets left image history/layers.
9. Map copy lineage from DB source → staging dump → runner → reports → PR/ticket/SaaS → backups.
10. Build a revoke/rotate workflow when real tokens/secrets are exposed, rather than merely deleting the artifact.
11. Distinguish **immediate access cleanup** from **justified deletion after hold review**.
12. Identify which release image digests are still needed by deployments/rollbacks instead of deleting by mutable tags.
13. Design an artifact/copy registry with exact versions, retention refs, holds, and recipients.
14. Exercise 12 negative cases covering reruns, wrong targets, async deletion, symlinks, caches, unauthorized viewers, holds, and restores.
15. Determine when `DELETE_APPLIED` is not yet `VERIFIED_IN_SCOPE`.
16. Design cleanup when a customer requests contact deletion while forensic/invoice releases must validly remain.
17. Reconcile DR restores, caches, and external reporting providers against current restrictions.
18. Choose KPIs reflecting **reduced raw data generation** and **true copy coverage**, not just local cleanup.
19. Draft a closure report with `VERIFIED`/`PARTIAL`/`UNKNOWN`, owners, and evidence.
20. Propose how to separate recovery/forensic evidence from routine test diagnostics to avoid over-retention.

### Reference remediation approaches

| Finding | Remediation | Evidence |
| --- | --- | --- |
| Unsafely transformed production-derived fixture | Switch to synthetic; ban raw sources in CI; exceptions only per approved scope. | Repro test passes with synthetic data and no prod read path. |
| JUnit/console contains contacts | Fix assertions/loggers; metadata-only error reporting. | Synthetic markers absent from XML, stdout, SIEM. |
| HAR contains bearer token | Disable raw capture by default; redaction and restricted evidence path. | Byte scan of final artifacts; token rotation if real exposure occurred. |
| Uploading `build/**` | Switch to allowlist + trusted validation. | Actual uploaded file list contains only approved outputs. |
| Runner volume/cache retains data | Ephemeral isolation, proper volume/cache cleanup, and hit/miss tests. | Job B cannot see job A's synthetic marker. |
| Image layer contains `.env` | Docker context allowlist, multi-stage builds, proper secret handling. | Image/layer scans and digest checks. |
| CI/SaaS copy retention drift | Target-specific policies + API evidence/contractual reviews. | Provider state + UNKNOWN exceptions with owners. |
| Hold and release conflict | Separate retention plans, owner approval, exact versions. | No deletion for held evidence or active rollback digests. |
| Cleanup API timeout | Idempotent retry + readback; do not mark success prematurely. | Scoped deletion state and evidence ref. |
| Old backup resurrection | Isolated restore + current restriction ledger before serving. | Test confirms revoked artifact cannot be downloaded after restore. |
| Untrusted PR bypass | Trusted validator/publisher boundary, least-privilege jobs. | Fork integration test cannot self-approve uploads/deletes. |
| KPI "100% workspace cleaned" | Measure inventory/copy lineage/verified deletes/unknown gaps. | Report covers caches, SaaS, registries, backups, recipients. |

**Acceptance is met when** the team demonstrates reduced sensitive artifact generation **at the source**, verifies viewer/recipient permissions, and handles each copy per purpose/hold/retention. A clean repo or empty workspace **is not sufficient** to declare completion.

## 39. Exercises and self-check questions

### Exercise A — classify artifacts by provenance

Given `test-results.xml`, `checkout_failed.har`, `fake-orders.json`, `staging-dump.sql`, `signed-release.jar`, and `ci-cache.tar`. Design a manifest specifying owner, source kind, sensitivity, purpose, retention policy, and allowed upload destinations. Clarify which cases require review before granting access.

### Exercise B — overly broad GitHub Actions upload

A workflow uploads `build/**` after an E2E failure. Write a configuration version that uploads only aggregated test reports, design an independent validator, and describe handling scan/policy service failures. Do not solve it by deleting reports immediately after the test, as hosted artifacts may still persist.

### Exercise C — GitLab retention and Jenkins build discarder

Compare GitLab's `expire_in` with Jenkins's `buildDiscarder` and `cleanWs`, alongside hosted logs/caches/reports. Distinguish "expired" from "deleted with in-scope evidence," and explain when release/forensic evidence must be retained.

### Exercise D — registry/version guard

A cleanup worker approves deleting `test-results.zip` v1 while a rerun creates a same-named v2. Write logic using immutable IDs/versions, hold revalidation, and concurrency handling, covering timeouts/429s/provider eventual consistency.

### Exercise E — PR fork and cache poisoning

An untrusted PR can alter `./ci/scan-fixtures.sh` to report `PASS`, then upload an artifact containing a fake token. Design a trusted validation/publishing boundary and restrict permissions/caches; use synthetic markers instead of live tokens for testing.

### Exercise F — image layer retaining deleted file

A Docker build uses `COPY .` then `RUN rm .env`. Explain layer persistence, define a build context allowlist, and outline a response strategy if a real secret was pushed into a released image.

### Exercise G — legal hold vs. cleanup request

An incident requires holding a failed-build report, yet the report contains out-of-purpose contacts. Formulate a decision covering restricted evidence, access rights, hold ref/version, scoped cleanup upon hold release, and minimal audit, without deleting all forensic evidence.

### Exercise H — contact deletion request and CI restore

The source deleted a contact at D1; a D0 CI snapshot still contains a fixture-derived export. Design source-to-copy lineage, a deletion/restriction ledger, and restore gates without promising byte-level erasure across every offline backup.

### Exercise I — external test reporting SaaS

The hosted artifact store deleted the report after expiration, yet vendor videos and reviewer downloads remain. Write an honest status report covering targets, access restrictions, and subsequent contractual actions.

### Quick questions

1. Why are CI artifacts not inherently low-sensitivity data?
2. How do hosted artifacts differ from workspaces, caches, console logs, and registry layers?
3. Can a test report contain PII even if the fixture is declared synthetic?
4. Why are masked UIs or hidden HTML sections insufficient redaction?
5. When should screenshots/HARs be created and who may view them?
6. Do `retention-days`/`expire_in` delete all copies outside the provider?
7. Why should you avoid wildcard uploads of the entire build directory?
8. How can a PR from a fork make a validator falsely report clean?
9. Do GitLab artifacts and CI caches share the same cleanup policy?
10. Does Jenkins `cleanWs` delete `archiveArtifacts`?
11. Why can deleting `.env` in a later Docker layer still leak the secret?
12. Why is the `latest` registry tag unsuitable as a deletion target ID?
13. Where might an artifact downloaded prior to link revocation still reside?
14. Which factors should retention durations be based on?
15. Why should forensic artifacts not be auto-deleted on test failure?
16. How do you handle job reruns with colliding artifact names?
17. Should a delete API timeout be marked `VERIFIED`?
18. Why is a `synthetic=true` marker not proof of provenance?
19. When a live secret is found in a report, what actions are required beyond deleting the file?
20. Why should cleanup audits not store raw files?
21. How can a cache from job A affect job B?
22. What policies must a restore from an old backup check before opening artifact downloads?
23. Can you certify "100% cleaned" if SaaS reports cannot be listed?
24. Should a release image used for rollback be deleted because unit-test log retention expired?
25. Distinguish `DELETE_REQUESTED`, `DELETE_APPLIED`, and `VERIFIED_IN_SCOPE`.
26. Where should duties be separated among owner, reviewer, and cleanup operator?
27. When retention and legal holds conflict, what decision authority is required?
28. How do you ensure an artifact was scanned **at the exact bytes/version** before upload?
29. Name three KPIs better than "all workspaces cleaned."
30. What are realistic exit criteria for an artifact leak finding?

**Answer template:** Identify **artifact and version – source/provenance – content/category – purpose and owner – recipients and storage locations – retention/holds/dependencies – properly scoped action – effective verification – residual copies/unknowns**.

## 40. Anti-patterns: unsafe ways of "cleaning up"

**"The build folder is empty, so cleanup is done."** Uploads, console logs, caches, object storage, and downloaded files may still exist.

**"All CI artifacts are non-sensitive."** Test data, dumps, HARs, screenshots, and logs can carry raw PII/secrets.

**"Having `masked=true` in the manifest is enough."** You must inspect actual bytes, hidden metadata, and provenance.

**"Just keep all failed-build logs for debugging."** Creates a raw data store lacking clear purpose or retention.

**"Immediately deleting every artifact after tests is always good."** Can destroy signed release provenance, rollbacks, forensic evidence, and holds.

**"`rm -rf build` deletes hosted artifacts and caches too."** Each target has its own API and lifecycle.

**"Setting 1-day expiration guarantees complete erasure the next day."** Providers have distinct retention semantics, async cleanup, and backups/replicas.

**"Zero regex scan matches means the ZIP is clean."** Hidden, nested, binary, and unsupported files create coverage gaps.

**"A marker file from PR code counts as independent approval."** Untrusted code can fabricate markers.

**"Let fork PRs upload restricted reports with an admin token for convenience."** Breaks the trust boundary and opens exfiltration paths.

**"Caches are just for performance so they can store credentials."** Caches have their own sharing, restore, and retention behavior.

**"Deleting a secret in a later layer removes it from the container image."** Earlier layers can still hold the bytes.

**"Deleting a tag means the image digest is deleted."** Registry layers/manifests/replicas do not necessarily disappear.

**"If an image hasn't been pulled recently, it can be deleted."** Rollback or DR dependencies may still exist.

**"SaaS reports follow hosted CI expiration too."** They have separate processors, storage, downloads, and retention.

**"Expired link means the recipient deleted the file."** Offline copies cannot be automatically recalled.

**"CI API 200 means all bytes were deleted."** Target readback and handling async/replication/scope are required.

**"Same filename means same version."** Reruns/attempts, registry tags, and object versions change the target.

**"Select artifacts to delete using a user-supplied path."** Can lead to path traversal or root/shared directory deletion.

**"A Closed ticket means all copies are verified."** Owners/unknowns/retries and actual state must be recorded and checked.

**"Under hold, copy the artifact to chat so it's easier to keep."** Adds a leak surface and breaks chain-of-custody.

**"Test data with hashed emails is completely anonymous."** Mappings, join keys, quasi-identifiers, and business context may remain.

**"Report 100% KPI from the artifact API listing."** Caches, SaaS, downloads, and backups are missing from the denominator.

**"Deleting an image with a live secret removes the need to rotate the credential."** The credential may have been extracted and remain valid outside the image.

**"Only govern CI on the `main` branch."** Fork PRs, retry attempts, release workflows, and self-hosted jobs also generate copies.

**"Deleting the production-derived dump is enough."** Logs, test DB volumes, snapshots, screenshots, and reports may remain.

**"Clean remote caches from untrusted jobs using an admin key."** Grants untrusted code out-of-scope delete/read privileges.

**"If the deletion script returns exit code 0, no provider readback is needed."** Exit code is merely one execution signal.

## 41. CI artifact cleanup implementation checklist

- [ ] Inventory covers hosted artifacts, console/job logs, caches, runner volumes, test DBs/queues, image/package registries, object storage, reporting SaaS, backups, and external downloads.
- [ ] Every artifact has source run/attempt, immutable ID/version/digest, owner, purpose, classification, and retention reference.
- [ ] Data categories cover PII/direct identifiers, linkable IDs, financial refs, secrets, internal architecture, security findings, and unstructured/AI data.
- [ ] Distinguish synthetic, internal, production-derived, approved real-data exceptions, and unknown origin.
- [ ] Production-derived sources are never auto-labeled Public/Internal merely due to renaming or simple masking.
- [ ] Unknown/unscannable artifacts carry review/capability gaps, never defaulting to clean.
- [ ] CI tests default to synthetic fixtures with no production network/DB grants outside approved exceptions.
- [ ] Assertions/serializers/logging restrict raw requests/responses, SQL binds, credentials, and customer entities.
- [ ] Screenshots/HARs/heap/core dumps are not auto-uploaded into general artifacts.
- [ ] JUnit/HTML/coverage/Office/PDF/ZIP validation inspects hidden/nested files and metadata matching parser capabilities.
- [ ] Upload paths use allowlists instead of full-workspace wildcards, verifying the final file list.
- [ ] Final artifact bytes/digests are scanned and bound to the exact approved manifest/version.
- [ ] If the scanner cannot read or is unavailable, high-risk regular shares/uploads are blocked per policy.
- [ ] Untrusted PRs/forks have no production secret permissions, privileged cleanup rights, or self-approval of validators.
- [ ] Trusted validators and publishers are isolated from scripts/markers arbitrarily editable by PRs.
- [ ] Self-hosted CI runners have namespace/disk/cache/volume isolation, cleanup, and verification.
- [ ] Do not cache credentials, raw personal data, browser profiles, or unrestricted DB dumps.
- [ ] Cache keys contain no PII and do not cross trust boundaries between untrusted/trusted jobs.
- [ ] Container build context/`.dockerignore` excludes secrets, production fixtures, and unnecessary files.
- [ ] OCI image layers, registry digests/mirrors are scanned/checked before release and before deletion.
- [ ] Rollback/release/DR dependencies are reviewed before deleting images/packages/SBOMs/attestations.
- [ ] Artifacts and CI logs have distinct retention policies; hosted reports, caches, and workspaces are not conflated.
- [ ] Provider-specific retention has been checked against org/project caps, keep/locked states, versioning, and effective settings.
- [ ] Retention starts from explicit triggers (run close, incident close, release supersede, etc.) rather than a meaningless flag.
- [ ] Legal/security holds are scoped to artifact/version, with owner/authority/review/expiry.
- [ ] Held evidence is stored in a restricted store, never copied raw into regular tickets/chats.
- [ ] Lifecycle actions have SoD and impact-appropriate approvals.
- [ ] Cleanup service identities only hold rights on exact target resources/copies/namespaces.
- [ ] Reject root/wildcard/path traversal/symlink escapes and user-controlled delete targets.
- [ ] Deletion plans check immutable ID/version, target account/tenant, and current retention decisions.
- [ ] Rerun/attempt/version races are handled via optimistic guards/idempotency.
- [ ] API failures, timeouts, async deletes, and eventual consistency have appropriate retries/readbacks.
- [ ] `DELETE_REQUESTED`/`APPLIED`/`VERIFIED_IN_SCOPE` are distinct states.
- [ ] Provider targets are verified and unverifiable copies are recorded under `PARTIAL/UNKNOWN`.
- [ ] Live secret detections have revoke/rotate runbooks plus log/layer/copy handling.
- [ ] Raw PII detections trace data lineage from fixture/prod-derived sources to reports, caches, images, SaaS, and backups.
- [ ] Download link revocation is not confused with deleting offline copies; recipient follow-up exists.
- [ ] Backups/restores apply current restrictions/deletion ledgers before re-serving artifacts.
- [ ] Retention/deletion does not destroy approved forensic evidence, recovery chains, or release provenance.
- [ ] Cleanup evidence is metadata-only, with separate audit integrity/access control/retention.
- [ ] KPIs track coverage, sensitive artifact creation, cleanup verification, and residual owners, not just job success.
- [ ] Negative tests use synthetic markers for PII, secrets, caches, image layers, downloads, reruns, holds, and restores.
- [ ] End-to-end tests verify artifact viewer and cleanup operator permissions against actual CI/registry APIs.
- [ ] Each closed finding records verified scope, API evidence, unknown targets, owner, and review date.
- [ ] Illustrative YAML/scripts and UTF-8 checks are not treated as completed subject-matter Content QA or production security validation.

## 42. Summary

**CI artifact cleanup** protects data right inside the development and testing lifecycle: from inputs/fixtures to logs, test reports, screenshots, HARs, binaries, container layers, caches, hosted artifacts, SaaS reports, exports, downloaded copies, and backups. An effective program combines **content- and provenance-based classification, data minimization prior to output generation, CI trust boundaries, owners/purposes/retention, hold/release dependencies, per-copy tracking, and accurately scoped cleanup evidence**.

**Cleaning up files is not system-wide data erasure.** Workspace cleanup, hosted artifact expiration, cache eviction, registry untagging, object version deletion, link revocation, and recipient disposition are distinct actions. They require different **permissions, conditions, and verification**; when a provider/API cannot observe a copy, report `PARTIAL/UNKNOWN` rather than claiming everything was deleted. Detecting tokens/PII in artifacts also requires **fixing the data-producing source and handling credential/copy exposure**, not merely deleting the visible file.

**The final criterion is not "every cleanup job succeeded,"** but rather **generating only necessary artifacts, preventing raw data spread outside purpose; limiting viewers and lifetimes by label; ensuring cleanup does not break holds/rollbacks/DR; processing and verifying each target with real effective permissions; and assigning owners and follow-up plans to all residual copies and verification limits**.
