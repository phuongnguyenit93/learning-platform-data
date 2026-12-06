# Finalizing Acceptance Criteria for Quality, Security, and Operational Readiness

A GitLab CI/CD pipeline is ready for release only when evidence proves that the artifact meets quality standards, complies with security policies, and can be deployed, observed, and recovered during an incident. A green pipeline is a helpful signal, yet insufficient on its own if tests miss critical flows, scanners emit no reports, artifacts lack provenance, or operations teams lack a rollback path.

This lab synthesizes components across the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module: `.gitlab-ci.yml`, jobs/stages/rules, runners, artifacts/caches, variables/secrets, testing, packaging, release gates, protected environments, deployment, and observability. The goal is to build measurable acceptance criteria bound to concrete jobs and retain evidence for every release.

## 1. Practice Context

Suppose a team develops an HTTP service featuring an API, a queue worker, and PostgreSQL. Every change flows through a merge request; after merging to the default branch, the team cuts a release tag and deploys to production via GitLab CI/CD.

The pipeline must prove the following:

1. Pipeline configuration is valid and spawns the intended jobs for MRs, branches, and protected tags.
2. Source code passes lint, unit tests, integration tests, and quality checks.
3. Dependencies, containers, and source code pass security scans; no secrets are exposed.
4. Artifacts carry version/digest, SBOM, and provenance sufficient for traceability.
5. Only artifacts that pass the release gate are published and deployed.
6. Production deploys enforce restricted permissions, approvals, and serialized concurrency.
7. Post-deploy health checks, smoke tests, and operational metrics meet thresholds.
8. Whenever a criterion fails, the pipeline halts at the right boundary and provides evidence to remediate or roll back.

End-to-end flow:

```mermaid
flowchart TD
    A["Merge request"] --> B["Untrusted isolated runner: lint, tests, scans, build"]
    B --> C["MR acceptance gate"]
    C -->|"PASS"| D["Review and merge"]
    C -->|"BLOCK"| E["Report evidence and remediate"]
    D --> F["Protected branch/tag pipeline"]
    F --> G["Protected validation runner: tests, scans, build"]
    G --> H["Release acceptance gate"]
    H -->|"BLOCK"| I["Stop and remediate"]
    H -->|"PASS on tag"| J["Publish and sign artifact"]
    J --> K["Protected production deployment"]
    K --> L["Post-deploy smoke and SLO checks"]
    L -->|"Healthy"| M["Record release and monitor SLO"]
    L -->|"Unhealthy"| N["Rollback / traffic shift / incident response"]
```

## 2. Defining Acceptance Criteria Before Writing YAML

Acceptance criteria must specify observable outcomes, measurement methods, and actions upon failure. Avoid vague statements like "good tests," "secure enough," or "successful deploy."

Each criterion should specify:

- **Objective**: condition that must hold.
- **Measurement**: report, metric, command, or verification status.
- **Threshold**: pre-agreed pass/fail value.
- **Scope**: MR, protected branch, staging, or production.
- **Evidence**: retrievable artifact, report, log, or link.
- **Owner**: team or role accountable for resolving failures.
- **Action on fail**: block pipeline, warn, or require an approved exception.

Initial criteria matrix example:

| Category | Acceptance Criterion | Evidence | Action on Fail |
|---|---|---|---|
| Configuration | CI Lint passes; no required jobs skipped unexpectedly. | Merged YAML, pipeline graph, CI Lint result. | Block pipeline. |
| Quality | Mandatory lint and tests pass; coverage meets agreed threshold. | JUnit, coverage report, lint log. | Block merge/release per policy. |
| Reliability | Integration tests and core business smoke tests pass. | Test report, health check. | Block promotion. |
| Security | No exposed secrets; no findings above threshold; compliant dependencies/licenses. | Secret scan, vulnerability/license reports. | Block release or require valid waiver. |
| Supply chain | SBOM, digest, provenance, and signatures verify cleanly. | SBOM, metadata, attestation/signature verification. | Block publish/deploy. |
| Artifact | Artifact is immutable, downloadable, and matches commit/digest. | Checksum, image digest, artifact metadata. | Block promotion. |
| Deployment | Only protected refs and authorized users can deploy to production. | Protected environment, deployment record. | Deny deploy. |
| Operations | Readiness, smoke tests, error rate, and latency meet post-deploy thresholds. | Health endpoint, metrics, logs, traces. | Halt rollout or roll back. |
| Recovery | Runbook, rollback target, and on-call responder in place. | Runbook, release history, rollback drill. | Deny production acceptance. |

Numeric thresholds must be agreed upon by product, QA, security, and operations based on risk tolerance. Sample figures in this lesson are not mandatory standards for every service.

## 3. Setting Measurable Quality Thresholds

Software quality should be evaluated across multiple check types. High coverage does not compensate for weak assertions; passing lint does not prove business logic works; passing unit tests does not prove database or queue integrations function.

### Minimum Check Suite

| Check | Objective | Suggested Acceptance Criterion |
|---|---|---|
| YAML/CI Lint | Valid GitLab configuration. | Zero structural errors or unresolved includes. |
| Formatting/lint | Consistent code style. | Zero blocker-level lint errors. |
| Unit tests | Verify component logic. | All mandatory tests pass. |
| Integration tests | Verify API, database, queue, and dependencies. | Core flows pass in an isolated test environment. |
| Contract/API tests | Preserve compatibility between services and consumers. | Contracts verified against supported versions. |
| Static analysis | Detect bugs and unsafe patterns. | Zero issues exceeding policy thresholds. |
| Coverage | Assess test coverage depth. | E.g., >= 80% overall coverage and >= 85% on new code, if aligned with baseline. |
| Performance tests | Catch regressions. | E.g., p95 increases by <= 10% over baseline under matching workload. |

Coverage is only a signal. If coverage rises because tests execute code paths without asserting outcomes, quality has not improved. Prioritize tests covering critical business flows, past regressions, and integration boundaries.

### Flaky Tests and Retries

Intermittent test failures must not be masked by unlimited retries. Track flake rates, separate environmental failures from product bugs, and set explicit retry bounds. When a retry passes a job, reports must preserve the initial failed attempt so the team sees true stability.

For instance, an internal operational threshold might keep flaky rates under 1% over a 30-day window; tests exceeding the threshold receive an owner and remediation ticket. Base thresholds on actual repository history.

## 4. Setting Security and Supply Chain Criteria

Release gates should inspect source code, dependencies, artifacts, and deployment configurations.

| Domain | Acceptance Question | Evidence to Retain |
|---|---|---|
| Secret detection | Were any tokens, private keys, or credentials committed or packaged? | Secret scan report and rotation status if detected. |
| SAST | Are there source security flaws exceeding policy thresholds? | SAST report, rule/severity, and finding IDs. |
| Dependency scan | Are there outdated packages or severe vulnerabilities? | Dependency report, package/version/CVE. |
| Container scan | Does the final image contain findings above threshold? | Image digest and container scan report. |
| License compliance | Are dependency licenses compatible with distribution? | License report and compliance determination. |
| SBOM | Is there a bill of materials matching the exact artifact digest? | CycloneDX/SPDX SBOM and subject digest. |
| Provenance | Can source, builder, pipeline, and build process be traced? | Build metadata/attestation. |
| Signature | Is the artifact signed and does the signature verify? | Signature, certificate/identity, and verification report. |
| IaC/configuration | Do deployment manifests violate any guardrails? | IaC scan/policy report. |

Example production policy:

- Zero active secrets in source, images, or artifacts.
- Zero unresolved Critical or known-exploited vulnerabilities.
- High vulnerabilities remediated within SLA or covered by a waiver bound to exact finding, artifact, environment, owner, approver, and expiration.
- SBOM generated for the exact artifact digest.
- Provenance and signatures verified against the organization's trust root.
- Prohibited licenses block release.
- Scanner errors, missing reports, or inconclusive policy engines must fail closed.

Never use `allow_failure: true` on mandatory security gates. A waiver does not erase a finding; it records a scoped, time-bound risk acceptance decision. For malware, exposed credentials, or non-waivable legal constraints, policies may forbid waivers outright.

## 5. Setting Artifact and Reproducibility Criteria

Artifacts must be uniquely identified across build, scan, publish, and deploy. Use immutable versions or digests instead of mutable tags.

Example minimal metadata:

```json
{
  "project": "platform/orders-api",
  "commit_sha": "abc123...",
  "pipeline_id": "81234",
  "job_id": "90127",
  "artifact": "registry.example.com/platform/orders-api",
  "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "sbom": "reports/sbom.cdx.json",
  "built_at": "2026-12-01T10:00:00Z"
}
```

This illustrates structure rather than real values. The release gate must verify that the digest referenced across scan reports, SBOM, provenance, publish metadata, and deploy manifests is identical. If a rebuild produces a new digest, re-evaluate the new artifact completely.

Artifact criteria should cover:

- Built from an explicit commit; never build from workspaces containing unverified untracked files.
- Dependencies pinned via lockfiles/versions and fetched from trusted sources.
- Artifact carries a checksum or image digest.
- SBOM/provenance bound to the artifact subject.
- Artifact stored in a registry with proper access controls and retention.
- Deploy uses the exact gate-approved artifact without silently rebuilding inside the deploy job.
- Traceable to commit, pipeline, job, and release operator.

## 6. Operational Readiness and Recovery Criteria

A release can pass every test and still be unready for production if observability or recovery mechanisms are missing. Post-deployment behavior must also meet acceptance criteria.

| Topic | Acceptance Criterion | Verification Method |
|---|---|---|
| Health/readiness | Application receives traffic only when ready. | Readiness endpoint/probe and smoke tests. |
| Liveness | Failing processes are detected and restarted cleanly. | Probe behavior, restart counts, and logs. |
| Observability | Logs, metrics, and traces cover core flows adequately. | Check dashboards, correlation IDs, and sample traces. |
| SLOs | Availability, latency, and error rate targets are defined. | Dashboards and alert rules. |
| Alerting | User-impacting incidents trigger alerts routed properly. | Test alerts, on-call routing, and runbook links. |
| Capacity | Headroom exists for CPU, memory, connection pools, and queues. | Load tests and runtime metrics. |
| Database | Migrations remain compatible with old/new versions during rollout. | Migration rehearsal and rollback/forward-fix plan. |
| Backup/restore | Critical data has backups and verified restore procedures. | Most recent restore test evidence. |
| Rollback | Prior release and tested recovery steps are ready. | Staging rollback drill or canary abort test. |
| Ownership | Designated owner and on-call coverage post-deploy. | Service catalog, runbook, and rotation schedule. |

Illustrative post-deploy thresholds: error rate stays within 1 percentage point of baseline over 10 minutes; p95 latency grows by at most 10%; zero crash loops or continuously rising queue lag. For services with different SLOs, apply service-specific thresholds and specify measurement windows.

## 7. Building an Acceptance Matrix Mapped to Pipeline Jobs

Every criterion must map to a concrete job or check producing verifiable outputs.

| Stage | Job | Check | Output / Evidence | Gate |
|---|---|---|---|---|
| validate | `ci_lint` | YAML, includes, workflow, and rules. | CI Lint result / merged YAML. | Mandatory. |
| test | `unit_tests` | Application logic. | JUnit, coverage. | Mandatory. |
| test | `integration_tests` | Database, queue, API. | JUnit, integration logs. | Mandatory. |
| test | `performance_tests` | p95/p99, throughput, and resource usage under defined load. | MR smoke report; full load-test report and baseline comparison. | MR smoke; full test on protected branch/tag per policy. |
| package | `build_artifact` | Package/image build and metadata. | Artifact, digest, build metadata. | Mandatory. |
| security | `security_scan` | SAST, dependency, secret, license, container, and SBOM. | Scanner reports and SBOM. | Mandatory. |
| verify | `release_gate` | Aggregates all policies and evidence. | Decision report PASS/BLOCK/WAIVED. | Mandatory. |
| publish | `publish_release` | Publishes/signs gate-approved artifact. | Registry digest, signature. | Protected tag. |
| deploy | `deploy_production` | Deploys exact digest. | Deployment record. | Protected environment / manual approval. |
| post_deploy | `post_deploy_verify` | Health, smoke, and runtime checks. | Smoke report, metrics snapshot. | Mandatory post-deploy. |

If a check runs only on release pipelines, never claim MRs undergo that same check. Explicitly state scope: MR gate, protected branch gate, or production release gate.

## 8. Comprehensive `.gitlab-ci.yml` Example

The example below illustrates how acceptance steps wire together. `ci/*.sh` scripts belong to the repository and must be implemented to output reports matching an agreed schema. Runner tags and protected environments must also be configured in GitLab.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

stages:
  - validate
  - test
  - package
  - security
  - verify
  - publish
  - deploy
  - post_deploy

default:
  interruptible: true
  retry:
    max: 1
    when:
      - runner_system_failure

.ci_lint_template:
  stage: validate
  image: registry.example.com/ci/ci-tools:1.4
  script:
    - mkdir -p reports/ci-lint
    - ./ci/validate-merged-config.sh
  artifacts:
    when: always
    paths: [reports/ci-lint/]
    expire_in: 14 days

ci_lint_mr:
  extends: .ci_lint_template
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

ci_lint_release:
  extends: .ci_lint_template
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

.unit_tests_template:
  stage: test
  image: registry.example.com/ci/node-test:22
  script:
    - mkdir -p reports/unit
    - ./ci/run-unit-tests.sh
  coverage: '/Lines\s*:\s*(\d+(?:\.\d+)?)%/'
  artifacts:
    when: always
    reports:
      junit: reports/unit/junit.xml
      coverage_report:
        coverage_format: cobertura
        path: reports/unit/coverage.xml
    paths: [reports/unit/]
    expire_in: 14 days

unit_tests_mr:
  extends: .unit_tests_template
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

unit_tests_release:
  extends: .unit_tests_template
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

.integration_tests_template:
  stage: test
  image: registry.example.com/ci/integration-test:3.2
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_USER: test
    POSTGRES_PASSWORD: test
    POSTGRES_DB: app_test
    TEST_DATABASE_URL: "postgres://test:test@db:5432/app_test"
  script:
    - mkdir -p reports/integration
    - ./ci/run-integration-tests.sh
  artifacts:
    when: always
    reports:
      junit: reports/integration/junit.xml
    paths: [reports/integration/]
    expire_in: 14 days

integration_tests_mr:
  extends: .integration_tests_template
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

integration_tests_release:
  extends: .integration_tests_template
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

performance_tests_mr:
  stage: test
  image: registry.example.com/ci/performance-tools:1.8
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - mkdir -p reports/performance
    - ./ci/run-performance-smoke.sh --profile ci-smoke
  artifacts:
    when: always
    paths: [reports/performance/]
    expire_in: 14 days

performance_tests_release:
  stage: test
  image: registry.example.com/ci/performance-tools:1.8
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - mkdir -p reports/performance
    - ./ci/run-performance-tests.sh --baseline config/performance-baseline.json
  artifacts:
    when: always
    paths: [reports/performance/]
    expire_in: 30 days

.security_scan_template:
  stage: security
  image: registry.example.com/ci/security-tools:2.1
  script:
    - mkdir -p reports/security
    - ./ci/scan-source.sh
    - ./ci/scan-dependencies.sh
    - ./ci/scan-secrets.sh
    - ./ci/check-licenses.sh
    - ./ci/generate-sbom.sh dist/image.tar reports/sbom.cdx.json
    - ./ci/scan-container.sh dist/image.tar
  artifacts:
    when: always
    paths:
      - reports/security/
      - reports/sbom.cdx.json
    expire_in: 30 days

security_scan_mr:
  extends: .security_scan_template
  tags: [untrusted-ephemeral]
  needs:
    - job: build_artifact_mr
      artifacts: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

security_scan_release:
  extends: .security_scan_template
  tags: [protected-validation]
  needs:
    - job: build_artifact_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

.build_artifact_template:
  stage: package
  image: registry.example.com/ci/build-tools:5.0
  script:
    - mkdir -p reports dist
    - ./ci/build-package.sh
    - ./ci/build-container-archive.sh dist/image.tar
    - ./ci/write-build-metadata.sh dist/ > reports/build-metadata.json
    - ./ci/checksum-artifact.sh dist/
  artifacts:
    paths:
      - dist/
      - reports/build-metadata.json
      - reports/checksums.txt
    expire_in: 30 days

build_artifact_mr:
  extends: .build_artifact_template
  tags: [untrusted-ephemeral]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

build_artifact_release:
  extends: .build_artifact_template
  tags: [protected-validation]
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

.acceptance_gate_template:
  stage: verify
  image: registry.example.com/ci/policy-tools:1.2
  allow_failure: false
  script:
    - mkdir -p reports
    - >-
      ./ci/evaluate-acceptance.sh
      --lint reports/ci-lint/
      --unit reports/unit/
      --integration reports/integration/
      --performance reports/performance/
      --security reports/security/
      --sbom reports/sbom.cdx.json
      --build-metadata reports/build-metadata.json
      --artifact dist/
      --decision reports/release-decision.json
  artifacts:
    when: always
    paths: [reports/release-decision.json]
    expire_in: 1 year

mr_acceptance_gate:
  extends: .acceptance_gate_template
  tags: [untrusted-ephemeral]
  needs:
    - job: ci_lint_mr
      artifacts: true
    - job: unit_tests_mr
      artifacts: true
    - job: integration_tests_mr
      artifacts: true
    - job: performance_tests_mr
      artifacts: true
    - job: security_scan_mr
      artifacts: true
    - job: build_artifact_mr
      artifacts: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

release_gate:
  extends: .acceptance_gate_template
  tags: [protected-validation]
  needs:
    - job: ci_lint_release
      artifacts: true
    - job: unit_tests_release
      artifacts: true
    - job: integration_tests_release
      artifacts: true
    - job: performance_tests_release
      artifacts: true
    - job: security_scan_release
      artifacts: true
    - job: build_artifact_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

publish_release:
  stage: publish
  image: registry.example.com/ci/release-publisher:1.0
  tags: [protected-release]
  interruptible: false
  retry: 0
  needs:
    - job: release_gate
      artifacts: true
    - job: security_scan_release
      artifacts: true
    - job: build_artifact_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - mkdir -p reports
    - ./ci/verify-release-decision.sh reports/release-decision.json
    - ./ci/publish-and-sign.sh dist/ reports/build-metadata.json reports/sbom.cdx.json
  artifacts:
    paths: [reports/publish-metadata.json]
    expire_in: 1 year

deploy_production:
  stage: deploy
  image: registry.example.com/ci/production-deployer:1.0
  tags: [protected-production]
  interruptible: false
  retry: 0
  resource_group: production
  environment:
    name: production
  needs:
    - job: publish_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - mkdir -p reports/production-deploy
    - ./ci/deploy-by-digest.sh reports/publish-metadata.json
    - ./ci/wait-for-rollout.sh production
  artifacts:
    when: always
    paths: [reports/production-deploy/]
    expire_in: 1 year

post_deploy_verify:
  stage: post_deploy
  image: registry.example.com/ci/production-verifier:1.0
  tags: [protected-production]
  interruptible: false
  environment:
    name: production
  needs:
    - job: deploy_production
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - mkdir -p reports/post-deploy
    - ./ci/post-deploy-smoke.sh production
    - ./ci/check-production-slo-window.sh production 10m
  artifacts:
    when: always
    paths: [reports/post-deploy/]
    expire_in: 1 year
```

### Reading the Sample Pipeline

- `workflow:rules` creates only MR pipelines, push pipelines on the protected default branch, and protected tag pipelines. The project must protect the default branch; if using schedules, APIs, triggers, or downstream pipelines, add explicit rules intentionally.
- MR jobs run on `untrusted-ephemeral` without production credentials. If building containers here, use rootless/isolated builders and never mount Docker sockets or host paths. Checks on protected branches/tags re-run on `protected-validation`; those runners must be marked protected, isolated, and free of deploy secrets.
- MR artifacts serve solely for MR evaluation. `publish_release` pulls artifacts only from the protected pipeline's `build_artifact_release`, never from fork MR artifacts.
- `mr_acceptance_gate` signals MR status on untrusted runners; protected pipelines re-run lint, tests, performance, scans, and builds on protected validation runners before release.
- `release_gate` runs on protected validation runners and depends on mandatory reports. The evaluator script must fail closed if reports are missing, malformed, artifact digests mismatch, or scanners failed to finish.
- `publish_release` and `deploy_production` run only on protected tags; corresponding runners must be marked protected and scoped strictly to the right project/refs.
- `publish_release` also pulls the SBOM from `security_scan_release`, verifies the decision report before publishing/signing, and attaches SBOM/provenance per registry conventions. `deploy_production` uses published metadata to deploy the exact digest.
- `resource_group: production` serializes production jobs within the project; target systems still need external locking if deployments originate outside GitLab.
- `interruptible: false` shields publish/deploy jobs from auto-cancellation on new commits; this does not replace protected refs, approvals, or version guards.
- `retry: 0` on publish/deploy avoids automatically repeating side-effecting steps if a runner disconnects mid-flight; inspect registry and production state before retrying manually.
- `post_deploy_verify` runs only after a successful deploy and archives separate smoke/SLO evidence.

This skeleton organizes acceptance criteria. Scripts must be written and tested against your scanners/tools' actual report schemas. The `coverage` regex must match real test runner output. `performance_tests_release` must run in a dedicated load-test environment with controlled data and traffic; never inject load tests directly into production without an approved plan. For GitLab built-in security scanning, you can substitute the corresponding templates/analyzers and declare report types per your GitLab version. Hidden jobs prefixed with a dot serve only as templates for `extends` and do not spawn jobs directly. Always validate merged YAML with CI Lint on your target GitLab version before rollout.

## 9. Designing a Fail-Closed Release Gate

`release_gate` is the central decision point. It must do more than check upstream exit statuses; it must inspect report contents and artifacts.

Pseudocode:

```text
require CI Lint report exists and is valid
require unit and integration test reports exist
require required tests have zero failures
require coverage >= configured threshold

require security reports exist and are parseable
require no unapproved secret finding
require vulnerability findings satisfy severity/risk policy
require license policy passes

require SBOM exists and subject digest matches artifact
require build metadata identifies commit, pipeline and builder
require artifact checksum/digest is valid

if any required evidence is missing or invalid:
    decision = BLOCK
else if a finding has a valid scoped waiver:
    decision = WAIVED
else if any mandatory criterion fails:
    decision = BLOCK
else:
    decision = PASS

write decision report with findings, evidence and policy version
exit 0 only for PASS or explicitly permitted WAIVED
```

Never treat a missing report as zero findings. Never read decisions from variables user-supplied at pipeline trigger time such as `SKIP_SECURITY=true`. Waivers must originate from a protected policy source with independent owners/approvers, explicit artifact/environment scopes, and unexpired timestamps.

## 10. Defining Quality Thresholds by Environment

MRs, staging, and production may apply different test intensities without weakening core release guarantees.

| Criterion | Merge Request | Protected Branch | Production Release |
|---|---|---|---|
| CI Lint/config | Mandatory | Mandatory | Mandatory |
| Unit tests | Mandatory | Mandatory | Results for same commit/artifact retained |
| Integration tests | Mandatory for core flows | Mandatory | Never rebuild gate-approved artifact |
| Coverage | New-code threshold | Overall + new-code thresholds | Use gate-accepted results |
| Security scan | Source/dependency/secret scans | Full policy scan | Scan matching artifact digest under active policy |
| SBOM/provenance | Optional early check | Mandatory for release candidates | Mandatory and bound to deployed digest |
| Publish | Never publish to release channel | May store internal candidate | Protected tag post-gate only |
| Deploy | Preview/test environment if needed | Staging | Protected environment, manual approval |
| Operational checks | Test service dependencies | Smoke/performance rehearsal | Post-deploy smoke, SLO/alerts, and rollback readiness |

If container scans cannot run on MRs because no image is built there, state explicitly that container scanning runs on the protected pipeline post-merge. Never mark an MR as having "passed all security gates" while a mandatory scanner was skipped.

## 11. Deployment and Post-Deploy Acceptance

After deploying, verify the application operates properly with live traffic and target environment dependencies.

Post-deploy checklist:

- Deployment/rollout completes within timeout.
- New pods/instances achieve readiness with no abnormal restarts.
- Health endpoints return expected statuses.
- Smoke tests exercise critical business paths, not merely HTTP 200 at root.
- Error rates, p95/p99 latency, saturation, and queue lag remain within thresholds.
- No critical alerts or migration errors appear.
- Release metadata records exact commit, image digest, pipeline ID, and environment.
- On-call/owner actively monitors the post-deploy observation window.

For example, a policy monitoring the first 10 minutes post-deploy might require:

- HTTP 5xx stays within the allowed delta from baseline.
- p95 latency stays within SLO or regression budget.
- Queue lag does not grow continuously across sampling intervals.
- Zero crash loops, OOM kills, or excessive restarts.
- Smoke tests pass for login/order/payment (or equivalent core business flows).

Avoid hardcoding identical numbers across every system. An internal API, a payment service, and a batch worker exhibit different operational profiles; service owners must define suitable SLIs/SLOs.

## 12. Rollback and Recovery Criteria

Rollbacks must be defined before release. An accepted release knows:

- Which digest/version represents the previous release.
- Who is authorized to trigger rollback.
- How traffic shifts or workloads revert.
- Expected rollback duration and success verification criteria.
- Whether database migrations are backward-compatible.
- How emitted messages or side effects are handled.
- Who receives alerts and coordinates incidents.

| Strategy | Rollback Condition | Action |
|---|---|---|
| Rolling | Rollout stalls or error/latency breaches threshold. | Revert Deployment to prior revision/image and verify readiness. |
| Blue-green | Green errors after traffic cutover. | Route service back to healthy blue environment. |
| Canary | Canary metrics exceed thresholds at any traffic step. | Abort canary, return weight to stable, and verify routing. |
| Package/service release | New artifact fails while prior release remains compatible. | Redeploy prior digest, verify config/schema, and run smoke tests. |

Database migrations should follow expand-contract when multiple versions run concurrently. Never assume application rollback automatically rolls back data. For destructive migrations or irreversible side effects, maintain dedicated forward-fix/restore plans.

## 13. Auditing the Security of the Pipeline Itself

Because pipelines execute code and access registries/deployments, CI configurations themselves require acceptance review:

- Fork MRs execute on untrusted runners without production secrets.
- Protected runners accept jobs only from policy-compliant refs.
- Protected variables and protected environments use minimal scopes.
- Release runners never share writable workspaces or caches with untrusted runners.
- Never mount Docker sockets or run privileged jobs on untrusted runners.
- CI templates/includes are pinned to reviewed versions or commit SHAs.
- Tokens hold least-privilege permissions and short lifetimes; prefer short-lived identities wherever possible.
- Never print environment variables, tokens, or private keys to logs or artifacts.
- Deploy jobs define `resource_group`, protected refs, and approvals.
- Pipelines disallow callers from setting variables to bypass gates.

Runner tags merely select runners; they are not security boundaries. Protections must be configured in GitLab runner, project, environment, and execution infrastructure settings.

## 14. Acceptance Evidence and Retention

Every release pipeline should assemble an evidence bundle bound to the same commit and artifact digest:

| Evidence | Minimum Contents | Suggested Storage |
|---|---|---|
| Pipeline configuration | CI Lint result, merged YAML version/ref. | Job artifact or CI configuration repository. |
| Test evidence | JUnit, coverage, integration test results. | GitLab job artifacts/reports. |
| Security evidence | SAST, dependency, secret, license, container scans. | Security report/artifact store. |
| SBOM | Component/version/license/dependency graph. | Artifact store/registry attestation. |
| Provenance | Source SHA, builder, workflow, parameters, timestamp. | Attestation/provenance store. |
| Artifact metadata | Version, digest, checksum, registry path. | Registry/release metadata. |
| Approval | Approver, timestamp, environment. | GitLab deployment/approval record. |
| Deployment | Commit, digest, cluster/environment, rollout status. | Deployment record/log. |
| Operational verification | Smoke report, metrics snapshot, alert status. | Job artifact/observability platform. |
| Rollback readiness | Previous digest, runbook, and rehearsal result. | Release record/runbook repository. |

Set retention according to audit and traceability needs. Ephemeral MR artifacts may expire quickly; production SBOMs, signatures, provenance, and release decisions may require longer storage in dedicated systems. Never store secrets in any evidence artifact.

## 15. Hands-On Exercise

Proceed in order in a test project with dedicated runners and a staging environment.

### Part A — Define Requirements

1. Select a service with at least one API, one data dependency, and one core business flow.
2. Capture baselines for pipeline duration, coverage, failure rate, queue wait, and runtime metrics.
3. Align with QA, security, and operations on an acceptance matrix for MRs, protected branches, and production tags.
4. Finalize pass/fail thresholds, owners, and exception handling.

### Part B — Structure the Pipeline

1. Create stages: validate, test, package, security, verify, publish, deploy, and post-deploy.
2. Use `workflow:rules` to permit MRs, the default branch, and protected tags.
3. Separate untrusted runners for lint/test/scan from protected runners for publish/deploy.
4. Save JUnit, coverage, security reports, SBOM, build metadata, and checksums.
5. Use `needs` so the release gate receives all required evidence.
6. Implement fail-closed gating and output a decision report.

### Part C — Verify the Release Gate

Test at least these scenarios:

| Scenario | Expected Outcome |
|---|---|
| CI Lint fails | Gate blocks. |
| Unit test fails | Gate blocks and retains JUnit report. |
| Security report missing | Gate blocks; never treated as zero findings. |
| Secret finding present | Gate blocks; revoke/rotate the credential. |
| High/Critical finding exceeds policy | Gate blocks unless covered by a valid policy waiver. |
| SBOM digest differs from artifact digest | Gate blocks. |
| Signature/provenance verification fails | Gate blocks. |
| Artifact checksum mismatch | Gate blocks. |
| Protected tag and all gates pass | Publish job permitted to run. |
| Pipeline from fork MR | No production secrets or protected runners exposed. |

### Part D — Operational Verification

1. Deploy the exact digest to staging.
2. Run smoke tests covering core flows.
3. Measure error rate, latency, saturation, and queue lag.
4. Rehearse one rollback to the previous release.
5. Verify alerts reach the right on-call team and runbooks are actionable.
6. Record time to detect, time to recover, and issues encountered.

### Part E — Final Acceptance

Assemble a release evidence package containing pipeline URL, commit SHA, artifact digest, test reports, security reports, SBOM, provenance, signature verification, decision report, approvals, and post-deploy report. A reviewer should be able to navigate from the release record to the exact job logs and deployed artifact.

## 16. Acceptance Sign-Off Template

| Field | Value to Fill |
|---|---|
| Service/project | Service name and GitLab project path. |
| Release/version | Tag, version, and artifact digest. |
| Source | Commit SHA and branch/tag. |
| Pipeline | Pipeline ID/URL and pipeline source. |
| Quality | Test summary, coverage, lint result, and performance result. |
| Security | Scanner versions, finding summary, waiver IDs if any. |
| Supply chain | SBOM format, provenance, signature verification. |
| Deployment | Environment, approver, timestamp, and rollout status. |
| Operations | Smoke result, SLI/SLO snapshot, alert status. |
| Recovery | Previous digest, rollback method, and rehearsal outcome. |
| Decision | ACCEPT / REJECT / ACCEPT WITH APPROVED WAIVER. |
| Owners | Developer, QA, security, release manager, and on-call. |

An `ACCEPT WITH APPROVED WAIVER` decision is valid only when the waiver's scope and expiration are enforced in the release gate. Never use manual sign-off sheets to bypass the policy engine.

## 17. Common Acceptance Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Pipeline green yet reports missing | Scan/test job failed to create file or wrong artifact path. | Gate checks report existence and schema; fail closed. |
| Coverage met yet business bugs escape | Tests omit assertions or lack integration scenarios. | Add user-flow tests and regression cases. |
| Scanner passes yet deployed image differs from scanned image | Rebuilt or pulled mutable tag after scanning. | Pin digests and verify subject digests end-to-end. |
| Secret scan reports finding yet release proceeds | Gate checked only exit code or scanner had `allow_failure`. | Parse findings and block per policy; prohibit arbitrary bypasses. |
| Production deploy triggered from MR | Misconfigured workflow/rules or protected environment. | Restrict protected tags/refs, protected runners, and environments. |
| Deploy passes yet users see errors | Missing post-deploy smoke/metrics gate or unrepresentative tests. | Check SLIs/SLOs, business flows, and alerts. |
| Rollback breaks DB compatibility | Destructive migration or non-expand-contract pattern. | Design backward-compatible migrations and forward-fix plans. |
| Cannot trace release artifact | Missing digests, metadata, or retention. | Archive release evidence package and link pipeline/job/artifact. |
| Waivers persist indefinitely | Gate does not enforce expiry/revocation. | Require UTC expiry and validate on every release. |

## 18. Pre-Production Acceptance Checklist

- Pipeline configuration verified by CI Lint and pipeline graph matches intended sources.
- Mandatory lint, unit, integration, and contract tests pass.
- Coverage and performance thresholds measured and within agreed bounds.
- Scanner reports complete, valid, and tied to the exact commit/artifact.
- Zero exposed secrets; security findings remediated or covered by valid waivers.
- License policy passes.
- SBOM, provenance, signatures, and digests verified.
- Artifacts pinned by immutable digest/version without rebuilding during deploy.
- Release gate fails closed on missing evidence or policy engine errors.
- Publish/deploy runs only from protected refs with protected runners and environments.
- Deployment approvals, resource locking, and audit records complete.
- Readiness, smoke tests, error rate, latency, and queue metrics meet thresholds.
- Dashboards, alerts, runbooks, and on-call ownership ready.
- Database migration compatibility and backup/restore reviewed.
- Rollback target and recovery procedure tested.
- Evidence package traces cleanly to commit, pipeline, job, and artifact digest.

## 19. Key Takeaways

CI/CD acceptance must combine quality, security, supply chain, and operational readiness. Every criterion requires a measurement, threshold, scope, evidence, owner, and failure action. GitLab pipelines should produce reports for lint, tests, scans, and builds, followed by a fail-closed release gate verifying report contents and artifact digests prior to publishing. Production accepts only immutable, gate-approved artifacts from protected refs and protected environments. Post-deploy smoke tests and metrics confirm service health; runbooks, on-call ownership, and tested rollbacks equip operations teams to recover from failures. When every decision ties back to the same commit, pipeline, job, and digest, releases can be evaluated and audited on evidence rather than a green pipeline badge alone.

## References

- [GitLab CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/)
- [GitLab CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
- [GitLab security scanning](https://docs.gitlab.com/user/application_security/)
- [GitLab protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [GitLab CI/CD variables](https://docs.gitlab.com/ci/variables/)
