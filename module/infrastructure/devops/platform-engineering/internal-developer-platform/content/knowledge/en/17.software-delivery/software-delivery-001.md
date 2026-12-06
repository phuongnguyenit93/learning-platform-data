# Providing a Reusable Build, Test, and Artifact Release Process

A developer creates a new service from an **Internal Developer Platform (IDP)** template, pushes code to the repository, and expects a clear outcome: the code is **built**, **tested**, **packaged**, and **released as an artifact** that can be reused for deployment to staging or production. If every team has to design its own pipeline, choose runners, manage registry credentials, define tests, and configure artifact signing, the IDP is not yet truly providing a *golden path* for software delivery.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the platform is designed as an **internal product** that enables developers to self-create services, provision resources, and deploy through standard paths. The **Software Delivery** chapter asks: how do we provide a **reusable build–test–release service** with a clear contract between developers and the platform, allowing multiple stacks to participate while maintaining quality, security, traceability, and operability?

This lesson builds a reference architecture along with key decisions: immutable artifacts, **build once – promote the same artifact**, layered testing, versioned pipeline templates, least-privilege CI permissions, provenance/SBOM/signing, release policies, self-service APIs/portals, operational responsibilities, effectiveness measurement, and incident handling. The schemas, endpoints, and pipelines below are **illustrative examples**, not official APIs or configurations of any specific CI/CD system.

> **A pipeline's outcome is more than a green checkmark.** A trustworthy delivery journey must answer: *which artifact was created from which source; what checks were run; who and which system built it; is the artifact immutable; where is it allowed to be used; and how can that exact artifact be redeployed?*

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **build**, **test**, **package**, **publish**, **release**, **promotion**, and **deployment**.
2. Design a **reusable delivery product** instead of copying pipeline YAML across repositories.
3. Define input/output contracts for build requests, test results, artifact records, and release operations.
4. Design **immutable, digest-identified** artifacts with metadata tracing source commit, builder, and pipeline version.
5. Select test tiers appropriate to service types while maintaining fast feedback loops for developers.
6. Embed supply chain controls into the golden path: isolated builds, least privilege, provenance, SBOMs, security scans, and verification.
7. Separate **building once** from **deploying across multiple environments**; understand when an environment configuration breaks reusability.
8. Define failure modes, retry/idempotency, approvals, and rollback at each stage.
9. Evaluate developer experience via time to usable artifact, success rate, flaky tests, caching, and failure diagnosability.
10. Design a practical journey for the <code>booking-api</code> service from commit to an artifact approved for deployment.

## 2. Common Problem: Every Team Builds Its Own Pipeline

Suppose an organization has three teams:

- <code>team-rentals</code> develops <code>booking-api</code>, an HTTP service.
- <code>team-messaging</code> develops <code>notification-worker</code>, a background consumer.
- <code>team-analytics</code> develops <code>reporting-job</code>, a batch workload.

All three teams need builds, tests, an artifact registry, and deployments. But if each team assembles its own:

| What each team does independently | Potential consequences |
| --- | --- |
| Writing pipeline YAML from scratch | Same logic is duplicated and diverges |
| Copying registry passwords into CI secrets | Credentials are hard to rotate, permission scope is overly broad |
| Using mutable image tags like <code>latest</code> | Cannot determine with certainty which build was deployed |
| Rebuilding from source for production | Production artifact differs from staging despite the same commit |
| Optionally skipping tests when "in a hurry" | Risk of escaping bugs and missing audit trails |
| Copying artifacts from laptops to the registry | No verifiable provenance |
| Constructing artifact versions from branch names | Easy to collide or impossible to trace |
| Running uncontrolled dependency installs | Unstable builds and supply chain risks |
| Not storing test reports | Hard to tell if failure is caused by source code or infrastructure |
| Not recording pipeline/template versions | Hard to explain why two services produce different results |

An IDP can improve this by providing **versioned delivery workflows with standardized inputs and verifiable evidence outputs**. Developers own the source code, tests, and application requirement declarations; the platform owns the builders, runners, secrets/access, artifact registry, policy gates, observability, and support routes.

This does **not** mean every repository must be identical. The golden path should have a shared contract and certified **build profiles** for multiple languages or workload types.

## 3. Distinguishing Concepts Across the Delivery Chain

| Concept | Purpose | Result |
| --- | --- | --- |
| **Source revision** | A deterministic state of source code | Commit ID, tree/repository reference |
| **Build** | Transform source and inputs into output | Binary, package, image layers, or testable bundle |
| **Test** | Verify properties within a declared scope | Test report, pass/fail, evidence |
| **Package** | Wrap output into a distributable unit | OCI image, package archive, binary artifact |
| **Publish** | Push artifact to a controlled registry/store | Artifact coordinate/digest and metadata |
| **Release** | Declare a policy-compliant artifact eligible for use within a defined scope | Release record, approval/eligibility |
| **Promotion** | Approve the **same artifact** for another environment/class | Authorization and promotion status |
| **Deployment** | Apply the artifact to a runtime in an environment | Deployment revision, rollout status |
| **Rollback** | Revert the runtime to a known and permitted artifact/config | A new audited deployment/promotion action |

A published image **is not automatically a production release**. A production-eligible release **is not automatically deployed**. A deployment having an artifact **does not prove the service is healthy**.

### 3.1. What Is an Artifact?

An artifact is an **identifiable and distributable output**, for example:

- An OCI container image for an HTTP service, worker, or job.
- A Java/Go/.NET binary, Python/Node package, or shared library.
- A Helm chart, deployment bundle, or rendered manifest if covered by the contract.
- Firmware/binary/toolchain output in specialized platforms.
- An SBOM and provenance statement that can be **linked to the primary artifact** without replacing it.

A service may produce multiple artifacts, such as a container image and a migration package. The IDP must know their relationships and release rules per type.

### 3.2. What Does "Reusable Artifact" Mean?

There are three layers of reusability:

1. **Process reuse:** multiple teams invoke the same versioned delivery workflow/template.
2. **Build artifact reuse:** a single immutable build result is used across multiple environments/releases.
3. **Evidence reuse:** test reports, provenance, SBOMs, signatures, and policy assessments are bound to the exact artifact, not an ambiguous tag.

Do not equate "copying pipeline YAML" with product reuse; if copying requires per-repo manual edits, the platform still pays the cost of divergence.

## 4. Reference Architecture for a Delivery Product

~~~mermaid
flowchart TD
    DEV["Developer / Pull Request / CLI"] --> SOURCE["Source repo + commit"]
    SOURCE --> REQUEST["Delivery API / CI trigger"]
    REQUEST --> POLICY["Identity + Authz + Profile + Policy"]
    POLICY --> ORCH["Delivery Orchestrator"]
    ORCH --> RUN["Isolated build runners"]
    RUN --> TEST["Test reports + quality checks"]
    RUN --> PACKAGE["Package / OCI image"]
    PACKAGE --> CHECK["Scan + SBOM + Provenance + Signing"]
    TEST --> GATE["Publish/Release policy gates"]
    CHECK --> GATE
    GATE --> REG["Immutable Artifact Registry"]
    REG --> CAT["Artifact catalog + evidence"]
    CAT --> PROMO["Promotion / Release API"]
    PROMO --> DEPLOY["Deployment controller"]
    DEPLOY --> ENV["staging / production"]
    ENV --> STATUS["Observed runtime / rollout"]
    STATUS --> CAT
~~~

The flow does not mandate a single tool. Runners may use one CI system, the registry may be an OCI registry, and the deployment controller may be another system. The IDP is responsible for **stitching them into a unified journey**.

### 4.1. Three Layers of Responsibility

**Developer-facing:** select the service/component, source revision, build profile, test targets, artifact type, and release target within granted permissions.

**Platform control plane:** verify identity, enforce policy, resolve template/version, create operations, schedule runners, collect evidence, decide publish/eligibility, and expose status.

**Execution plane:** CI runners, build tools, test infrastructure, registry, scanners, signing identity, deploy engine.

Any change from runner A to runner B must preserve the artifact and evidence contract without forcing every repository to rewrite its workflow.

### 4.2. Logical Entities to Model

~~~mermaid
erDiagram
    SERVICE ||--o{ COMPONENT : contains
    COMPONENT ||--o{ BUILD_REQUEST : requests
    BUILD_PROFILE ||--o{ BUILD_REQUEST : configures
    BUILD_REQUEST ||--o{ BUILD_RUN : starts
    BUILD_RUN ||--o{ TEST_RESULT : produces
    BUILD_RUN ||--o{ ARTIFACT : publishes
    ARTIFACT ||--o{ RELEASE_RECORD : eligible_in
    ARTIFACT ||--o{ ATTESTATION : evidenced_by
    RELEASE_RECORD ||--o{ DEPLOYMENT : used_by
    ENVIRONMENT ||--o{ DEPLOYMENT : hosts
~~~

One artifact can be used by multiple deployments. Every deployment should record the **actual artifact digest**, not just a tag name. Every test result should point to the **build run and source revision** it verified.

## 5. Input Contract: BuildRequest

A self-service build request should only ask for what developers genuinely control. For example:

~~~yaml
# Illustrative schema idp.example/v1
apiVersion: idp.example/v1
kind: BuildRequest
metadata:
  name: booking-api-build
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  buildProfileRef: build-profile:go-http-v3
  artifact:
    type: oci-image
    logicalName: booking-api
  tests:
    profile: pull-request-verified
  publish:
    target: internal-registry
~~~

This is an illustrative contract. The commit value is a SHA-like placeholder; in practice, the server must verify the commit exists, belongs to the repository, and is authorized for use. Do not allow users to submit arbitrary runner host paths or registry accounts as a way to bypass policy.

### 5.1. Input Fields and Ownership Table

| Attribute | Who chooses? | Rules |
| --- | --- | --- |
| <code>componentRef</code> | Developer/CI within permitted scope | Resolved from catalog, ownership verified |
| <code>repositoryRef</code> | From component metadata or authorized caller | Disallow building unauthorized repositories |
| <code>source.commit</code> | Caller/CI | Immutable, verified, not just a branch name |
| <code>buildProfileRef</code> | Chosen from platform-supported profiles | Versioned with clear capabilities |
| <code>artifact.type</code> | Per component/contract | OCI image, binary, package |
| <code>tests.profile</code> | Per path/quality policy | Disallow arbitrarily weakening required gates |
| <code>publish.target</code> | Per authorization/policy | Approved registry |
| Builder image, runner pool | Platform | Do not expose admin privileges in the request |
| Registry credential, signing key | Platform | Do not accept plaintext secrets |
| Artifact digest, test status | Controller/build system | Read-only observed fields |

A client may propose **additional tests**, but must not be allowed to drop mandatory policy gates on production branches/commits without an approved exception.

### 5.2. BuildRequest Does Not Mean an Artifact Can Be Published

A request may be accepted, yet the source might fail to build, tests might fail, or policy might deny publishing. **Accepted**, **Built**, **Tested**, **Published**, and **ReleaseEligible** are distinct milestones.

### 5.3. Idempotency and Concurrency

If the API times out after receiving a request, the client can retry with the **idempotency key** and the same payload to retrieve the existing operation. Reusing the same key with a different commit or build profile must return a conflict error. Relying on the commit alone is also insufficient: the same source commit with a different build profile/toolchain can yield a different artifact.

## 6. Build Profile: Where the Platform Standardizes the Path

A **build profile** is a productized bundle of configuration, toolchain, quality gates, and limits for a workload type, such as <code>go-http-v3</code>, <code>node-service-v2</code>, or <code>java-service-v4</code>.

~~~yaml
# Hypothetical profile definition
apiVersion: idp.example/v1
kind: BuildProfile
metadata:
  id: build-profile-go-http-v3
  name: go-http-v3
spec:
  sourceKinds:
    - git-commit
  build:
    builderImageRef: builder-image:go-toolchain-pinned
    entrypointRef: workflow:go-container-build-v3
    networkProfile: restricted
    runnerClass: standard-isolated
  tests:
    required:
      - format-and-static-check
      - unit-tests
      - dependency-vulnerability-check
    conditional:
      - integration-tests
      - contract-tests
  artifact:
    type: oci-image
    registryRef: registry:internal
    immutability: digest-required
  supplyChain:
    provenanceRequired: true
    sbomRequired: true
    signatureRequired: true
  owner:
    teamRef: team:org-rental/team-platform-delivery
~~~

This illustrative profile does not mean every organization has every control in place immediately. When introducing this bundle, the platform must verify that each step is actually implemented; do not advertise <code>signatureRequired: true</code> before signing and verification systems exist.

### 6.1. Choosing a Profile Instead of 30 Pipeline Variables

If a developer only needs a Go HTTP service, the profile can decide the runner, toolchain policy, cache strategy, standard tests, build cache, registry, and publishing permissions. Developers can customize necessary inputs such as package entrypoint or test command within bounded limits.

**Versioned build profiles** allow the platform to evolve implementations safely without breaking every repository. Critical services can pin versions within a support window or subscribe to published compatibility channels.

### 6.2. Workload Categories

| Workload | Differences to support |
| --- | --- |
| HTTP service | Container image, health/readiness contract, API tests |
| Worker/consumer | Container image, message handling tests, idempotency/contract |
| Scheduled job | Batch image, job exit code, data dependency mocks |
| Shared library | Package registry, public API compatibility, package signing |
| CLI/binary | Multiple OS/architectures, checksums, installation provenance |
| Frontend bundle | Build outputs, cache headers, runtime config, integrity |
| Infrastructure module | Lint, policy/unit tests, module release/registry |
| Database migration bundle | Migration plan, compatibility tests, deploy-order constraints |

Do not force everything into a single shell script. Standardize the **orchestration contract** and create tailored profiles where differences genuinely need management.

## 7. A Standard Pipeline from Source to Artifact

~~~mermaid
flowchart TD
    SOURCE["Verified source commit"] --> FETCH["Trusted checkout + dependency resolution"]
    FETCH --> CHECK["Lint / format / static analysis"]
    CHECK --> UNIT["Unit tests"]
    UNIT --> INTEG["Integration / contract tests"]
    INTEG --> BUILD["Compile / Package"]
    BUILD --> SCAN["SCA / vulnerability / license checks"]
    SCAN --> SBOM["Generate SBOM + provenance"]
    SBOM --> SIGN["Sign / attest artifact"]
    SIGN --> GATE{"Policy gates passed?"}
    GATE -->|"No"| FAIL["Failed / Blocked + reason"]
    GATE -->|"Yes"| PUB["Publish immutable artifact"]
    PUB --> RECORD["Artifact catalog + digest + evidence"]
    RECORD --> PROMO["Release / promotion (separate)"]
~~~

Actual execution order can optimize for speed—for instance, unit tests and static checks running in parallel, some integration tests running against the built artifact, or scanning/SBOM generation occurring before or after packaging. The core requirements are:

- Test evidence must bind to the exact source/artifact.
- An artifact must not be published as "verified" when required checks have not passed.
- Security requirements cannot be bypassed through pipeline branching.
- Outcomes are aggregated by an explainable policy gate.

### 7.1. Separating Fast Feedback from Full Verification

A pull request should provide fast feedback so developers know whether code has errors. Deeper tests can run at other stages by policy:

| Touchpoint | Recommended checks | Rationale |
| --- | --- | --- |
| Local/pre-commit (optional) | Format, basic lint, fast unit tests | Fix before pushing code |
| PR validation | Compile, unit tests, static analysis, dependency changes | Early feedback before merge |
| Protected-branch build | Full required suite, integration, policy scan | Produce release-eligible artifact |
| Release/promotion gate | Verify provenance/signatures, policy, environment, approval | Decide whether artifact may be used |
| Post-deployment | Smoke tests, health checks, SLO/canary | Confirm runtime, does not replace build tests |

These checkpoints are **recommendations**, not a mandate that every organization run all five tiers. High-assurance systems may require broader checks before publishing an artifact; experimental branches may optimize latency without dropping guardrails.

### 7.2. A Pipeline Is a Dependency Graph, Not an Arbitrary List

If tests use a built image, the tested image digest must be recorded. If two independent workflows rebuild the same commit, their outputs will not necessarily share identical bytes. Decide **which artifact is tested** and **which artifact is signed**, and ensure that exact artifact is what gets published/promoted.

## 8. The Immutable Artifact Problem

A good artifact needs clear **identity** and **integrity**.

### 8.1. Tags, Versions, and Digests

| Component | Meaning | Suitable as deployment identity? |
| --- | --- | --- |
| Artifact/repository name | Logical artifact group | Not sufficient |
| Tag <code>main</code> or <code>latest</code> | Movable alias | No |
| Release tag <code>v1.4.0</code> | Product version label; can be overwritten if unlocked | Not sufficient unless registry enforces immutability |
| OCI digest <code>sha256:…</code> | Content identifier of the image manifest | Suitable as deploy input after verification |
| Artifact record ID | Internal identifier linking metadata/evidence | Used for catalog, must map to digest |
| Source commit | Source code identifier | Insufficient if build inputs differ |

A digest like <code>sha256</code> proves the **content-addressed object** in the registry matches the referenced bytes, but a digest alone **does not say who built it, whether it is safe, or whether it passed tests**. It must be paired with provenance, attestations, policies, and builder identity verification.

### 8.2. Immutability Principles

1. Publish artifacts with a fixed digest.
2. Disallow mutating the bytes of an approved artifact record.
3. Tags may serve as convenient aliases, but deployments store/resolve the digest at evaluation time.
4. SBOMs/provenance/signatures must **bind to the exact digest**.
5. Registry policies must prevent overwrites or at least protect release tags within the committed scope.
6. Retention and garbage collection must account for active deployments, rollback candidates, and related evidence.

### 8.3. Example ArtifactRecord

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: artifact-booking-api-01
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  kind: oci-image
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  build:
    runRef: build-run:org-rental/build-381
    profileRef: build-profile:go-http-v3
  artifact:
    registryRef: registry:internal
    repository: services/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    mediaType: application/vnd.oci.image.manifest.v1+json
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    sbomRef: sbom:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
status:
  phase: Published
  verifiedAt: "2026-12-01T08:30:00Z"
~~~

The digest, mediaType, and metadata values are **example data**. A real system must verify the object in the registry, validate refs via authoritative identities, and prohibit clients from modifying <code>verifiedAt</code>/<code>phase</code>.

### 8.4. Do Not Overlook Multi-Architecture Images

An OCI image may be a single manifest for one architecture or an **image index** pointing to multiple manifests for multiple platforms. When building multi-arch images, determine **which digest is the released artifact**, verify all supported platforms, and link evidence at the proper level. Do not use a single architecture's digest to unconditionally represent an entire multi-arch index.

## 9. Build Once, Deploy Many: Operational Principle

An anti-pattern looks like this:

~~~text
Commit abc
  → build staging image
  → run staging tests
  → rebuild production image from main branch
  → deploy production image

Risk: branch, dependencies, toolchain, timestamp, base image,
and build configuration may change between the two builds.
~~~

The desired journey:

~~~mermaid
flowchart LR
    SOURCE["Source commit"] --> BUILD["Trusted build + tests"]
    BUILD --> ART["Immutable artifact digest D"]
    ART --> STAGE["Deploy staging: digest D"]
    STAGE --> CHECK["Environment-specific tests"]
    CHECK --> PROMO["Promotion gate"]
    PROMO --> PROD["Deploy production: digest D"]
~~~

From staging to production, **the artifact bytes remain unchanged**. What changes are **runtime configuration**, service bindings, secret refs, policies, approvals, and environment deployment intent.

### 9.1. Which Configurations Belong at Runtime?

- Endpoints or logical refs for databases/queues.
- Feature flags and controlled environment options.
- Resource limits/replica bounds per class.
- Workload identity and secret references.
- External domains/route policies per environment.

Do not bake plaintext production secrets into images; do not rebuild just because a database URL differs. If a frontend requires build-time configuration, design explicitly: use safe runtime config, or acknowledge distinct artifact variants and clearly declare that **they are no longer the exact same artifact across environments**.

### 9.2. Do Not Confuse Release with Deploy

The same digest can be:

- Published to the registry at build time.
- Released as eligible for staging.
- Promoted as eligible for production after testing/approval.
- Deployed to production at a chosen time.

A release record can exist without a deployment; a deployment may have succeeded while the runtime later becomes Degraded. The catalog must track these states separately.

## 10. Test Contract: Not Just "Pass/Fail"

Testing must produce **readable, traceable, and explainable evidence**. For each test suite, store:

- Suite ID and test profile version.
- Associated BuildRun and source commit/artifact digest.
- Test type, pass/fail/skip counts, and duration.
- Runner/environment and assumed dependencies.
- Test result location, secret-redacted logs, and timestamp.
- Failure conditions, retries/quarantine if applicable.
- Policy determining whether results satisfy release requirements.

### 10.1. Common Test Types

| Type | Helps detect | Limitations |
| --- | --- | --- |
| **Unit tests** | Local logic and code branches | Does not prove system integration |
| **Static analysis/lint** | Structural flaws, style, certain bug patterns | Does not replace runtime tests |
| **Type checking** | Compile-time type/contract errors | Does not catch all business logic bugs |
| **Integration tests** | DB, queue, API, dependency interactions | Can be slow and environment-dependent |
| **Contract tests** | Producer–consumer/API agreements | Does not replace all end-to-end flows |
| **Security tests** | Vulnerabilities/unsafe practices within tool scope | Does not prove total system security |
| **Performance/load tests** | Latency/throughput under simulated load | Results depend on workload and environment |
| **End-to-end tests** | Cross-component business flows | Time-consuming and prone to flakiness |
| **Artifact verification** | Digest, signature, provenance/SBOM association | Does not prove application business correctness |

A platform should publish a **per-profile test contract**: which suites are mandatory, conditional execution rules, timeouts, and who may approve exceptions.

### 10.2. Example Test Report

~~~json
{
  "testReportId": "test-booking-381",
  "buildRunId": "build-381",
  "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
  "profile": "go-http-v3",
  "suites": [
    { "name": "unit", "status": "Passed", "passed": 216, "failed": 0 },
    { "name": "integration", "status": "Passed", "passed": 32, "failed": 0 },
    { "name": "contract", "status": "Passed", "passed": 18, "failed": 0 }
  ],
  "overall": "Passed",
  "reportRef": "test-report:org-rental/booking-api-381"
}
~~~

These figures are illustrative. A test result that passed on commit A must not be used to vouch for an artifact from commit B. If a test runs against a separate image, the exact digest of the tested image must be recorded.

### 10.3. Test Flakiness Is a Delivery Product Defect

Tests that intermittently pass and fail without code changes erode trust and drive developers to seek workarounds. You should:

- Classify flaky tests using run history and evidence.
- Separate application bugs from runner/dependency failures.
- Bound retries and explicitly record retry counts.
- Quarantine with an owner, reason, and expiration date—never silently drop an entire gate.
- Measure flaky rate per suite/profile and put remediation on the roadmap.

A successful retry after an initial failure does not erase the instability signal; policy must decide how to evaluate that result.

## 11. Toolchains, Dependencies, and Build Reproducibility

**Build reproducibility** is the ability to recreate equivalent outputs under controlled conditions. It is a strong goal, but it does not happen automatically just because a commit is pinned.

### 11.1. Inputs to Control

| Input | Risk if left unconstrained | Mitigation |
| --- | --- | --- |
| Source commit | Branch moves during build | Resolve immutable commit |
| Toolchain/compiler | Version drift changes output | Pin toolchain/profile version |
| Base image | Mutable tag points to new bytes | Resolve/pin digest by policy |
| Dependencies | Version ranges auto-update, unstable mirrors | Lockfiles and integrity verification |
| Build scripts | Arbitrary downloads from the internet | Trusted builder/network policy |
| Timestamps/locale | Build bytes differ | Normalize when reproducibility is required |
| Build cache | Cache poisoning or stale dependencies | Scope and verify keys/integrity |
| Secrets | Leak into artifacts/logs | Inject ephemerally, never bake into image |
| External services | Outcomes vary by time/network | Mock/pin snapshots or document dependency |
| Architecture | Byte outputs differ per platform | Matrix builds and per-target evidence |

A build with **lockfiles and pinned toolchains** is more stable, though not guaranteed byte-identical. If the organization requires reproducible builds, it must run **independent reproduction tests** and define appropriate comparison rules.

### 11.2. Caches Must Be Both Fast and Secure

Build caches improve speed, but if untrusted PRs can write to a cache shared with protected branches, poisoning risks arise. You should:

- Partition caches by trust boundary/tenant/profile.
- Derive cache keys from lockfiles/toolchain/architecture as appropriate.
- Restrict cache writes from untrusted jobs.
- Verify artifact/dependency integrity.
- Account for TTL and storage costs.
- Provide a **clean build** path when investigating issues.

A high cache hit rate with an untrustworthy build is **not** a platform success.

### 11.3. Ephemeral Runners and Isolation

Runners must be treated as execution environments for repository code that may be untrusted. For PRs from untrusted sources, never grant protected environment secrets, signing identities, or production publish rights. Design runner isolation, network egress, filesystem cleanup, and registry permissions according to trust level.

## 12. Supply Chain Security Built Into the Golden Path

An artifact may build successfully yet lack provenance evidence or contain risky dependencies. The platform should integrate software supply chain controls **into the default flow**, rather than expecting every developer to wire tools manually.

### 12.1. Control Layers

1. **Source integrity:** verified repository/ref, protected branch/review policies enforced as required.
2. **Builder identity:** knowing which system ran the build and with what privileges.
3. **Dependency integrity:** lockfiles, checksums, approved package sources.
4. **Isolation:** protecting secrets, signing keys, runners, and caches.
5. **Scanning:** code/dependency/container/configuration checks per risk policy.
6. **SBOM:** inventory of software components and versions recorded within tool scope.
7. **Provenance:** metadata on source, build profile, builder, inputs, and subject digest.
8. **Signing/attestation:** attaching verifiable attestations to artifacts/evidence.
9. **Release admission:** verifying identity and policy prior to promotion/deployment.
10. **Revocation/response:** handling compromised keys, builders, or dependencies.

### 12.2. An SBOM Is Not a "Safety Certificate"

A **Software Bill of Materials (SBOM)** identifies what components were packaged into an artifact, supporting vulnerability, license, and incident analysis. An SBOM may be incomplete for certain runtime or build-generated components. It **does not by itself prove** code has no vulnerabilities.

Record the tool/version, artifact digest, timestamp, and SBOM scope, and verify the SBOM is actually bound to the released artifact.

### 12.3. Provenance and Attestation

An illustrative attestation:

~~~json
{
  "subject": {
    "name": "services/booking-api",
    "digest": {
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  },
  "predicate": {
    "sourceRepository": "repository:org-rental/booking-api",
    "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
    "buildProfile": "go-http-v3",
    "builderIdentity": "ci-builder:trusted-build-pool",
    "buildRunId": "build-381"
  }
}
~~~

This is a **conceptual illustration**, not a complete standard attestation document. In implementation, use a chosen standard format/signing policy and verify subject digest, builder issuer/identity, integrity, trust root, expiration, and context.

### 12.4. Signatures Only Matter When Verified

Signing an artifact without verifying it at promotion/deployment provides insufficient protection. The promotion gate should verify:

- The artifact digest matches the digest referenced by the signature/attestation.
- The builder identity is on the trusted list.
- Source repository/branch and build profile satisfy policy.
- Required evidence exists and is valid.
- No active revocation or policy conflict blocks the release.

**Never trust a signature merely because one is attached.** The trust policy and verifier decide whether an attestation source is accepted.

## 13. Quality and Security Gates: Transparent, Not Extreme

A gate may block an artifact due to failed tests, a critical dependency flaw, or missing provenance. However, scan results can also produce false positives; a **governed exception mechanism** is needed rather than letting users edit results directly.

### 13.1. Policy Model

| Condition | Illustrative response |
| --- | --- |
| Required compile/unit tests fail | Build run Failed, not release-eligible |
| Required integration/contract tests fail | Block release per profile |
| Required SBOM generation fails | Block or WaitingForEvidence per policy |
| Provenance/identity verifier fails | Disallow promotion to protected environments |
| Vulnerabilities exceed approved threshold | Block, generate remediation guidance |
| Scanner temporarily unavailable | Do not fake Passed; hold Unknown or bounded retry |
| Disallowed license | Block release and require dependency swap/exception |
| Flaky suite validly quarantined | Record exception, expiry, and visibility |
| Artifact has signature for different digest | Block due to integrity mismatch |

There is no universal severity threshold right for every team. Define clear risk policies by environment, service criticality, exploitability, reachability (when supported by data), and remediation deadlines. **False positives** need evaluation; **real risks** must not be ignored merely because a developer faces a deadline.

### 13.2. A Useful Error Envelope

~~~json
{
  "error": {
    "code": "RELEASE_POLICY_BLOCKED",
    "category": "policy",
    "message": "Artifact is not yet eligible for production release.",
    "retryable": false,
    "violations": [
      {
        "check": "PROVENANCE_VERIFIED",
        "status": "Failed",
        "reason": "UNTRUSTED_BUILDER_IDENTITY"
      }
    ],
    "artifactRef": "artifact:org-rental/artifact-booking-api-01",
    "nextActions": [
      {
        "action": "REBUILD_WITH_APPROVED_PROFILE",
        "label": "Rebuild using an approved profile"
      }
    ],
    "requestId": "req-release-391"
  }
}
~~~

Responses must not leak private signing materials or sensitive internal details. Developers need to know **why**, **who is responsible**, and **how to fix it**.

### 13.3. Bounded Exceptions

A security exception must specify:

- Applicable artifact/package or scope.
- Justification and impact assessment.
- Risk owner and approver.
- Expiration date and revocation conditions.
- Mitigations and remediation plan.
- Audit/reassessment upon new builds or new environments.

Do not allow clients to send <code>securityGatePassed=true</code> to bypass policy; that is an observed decision owned by the authoritative system.

## 14. Release and Promotion Are a Separate Contract

**Publish** states that an artifact has been stored with identity and evidence. **Release/promotion** decides whether the artifact is authorized for a specific scope.

### 14.1. Release Eligibility by Environment

An artifact may be eligible for staging but not yet for production because it still requires staging-like testing, change approval, or additional supply chain checks.

~~~yaml
apiVersion: idp.example/v1
kind: ReleaseRequest
metadata:
  name: booking-api-release-candidate
spec:
  componentRef: component:org-rental/booking-api
  artifactRef: artifact:org-rental/artifact-booking-api-01
  targetEnvironmentClass: production
  evidence:
    requireArtifactSignature: true
    requireTestProfile: release-verified
  change:
    reason: "Release booking API"
    approvalPolicyRef: approval-policy:production-standard
~~~

**Never accept user-provided Booleans** like <code>testsPassed=true</code> as evidence. The promotion service must query test/provenance data from authoritative sources and verify the digest and active policy.

### 14.2. An Illustrative Release Record

~~~yaml
apiVersion: idp.example/v1
kind: ReleaseRecord
metadata:
  id: release-booking-api-2026-12-01
spec:
  componentRef: component:org-rental/booking-api
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  targetEnvironmentClass: production
  approvedEvidenceRefs:
    - test-report:org-rental/booking-api-381
    - provenance:org-rental/booking-api-381
    - signature:org-rental/booking-api-381
  policyVersion: release-policy-v3
status:
  phase: Eligible
  verifiedAt: "2026-12-01T09:00:00Z"
~~~

An Eligible release record does not mean deployment has started, completed, or that the runtime is healthy. The deployment API still requires separate authorization, rollout strategy, and observed status.

### 14.3. Digest-Based Promotion

A valid progression:

~~~text
artifact digest D (built and tested)
   ↓ staging promotion & deploy D
smoke/integration tests on staging
   ↓ production release gate approves D
production deployment uses digest D
   ↓ observed revision and health confirm
~~~

If the registry spans multiple regions or requires mirroring, ensure copies preserve **content and corresponding digests**, and that provenance/signatures remain verifiable. Never treat "copying an image under the same tag" as proof that two artifacts are identical.

## 15. Pipeline Templates as a Versioned Product

For genuine reuse, the platform can provide **reusable workflows**, pipeline libraries, or a shared orchestration API. Project templates simply wire into that capability.

### 15.1. Illustrative Pipeline Contract

~~~yaml
# Vendor-neutral CI pseudocode; not a directly runnable workflow
pipeline:
  name: standard-service-delivery
  profileRef: build-profile:go-http-v3
  triggers:
    - pull-request
    - protected-branch
  inputs:
    componentRef: component:org-rental/booking-api
    sourceCommit: resolved-by-trusted-ci
  stages:
    - validate-source-and-policy
    - compile-and-unit-tests
    - integration-and-contract-tests
    - package-artifact
    - security-and-dependency-checks
    - generate-sbom-and-provenance
    - sign-and-verify
    - publish-immutable-artifact
  outputs:
    - artifactRecordRef
    - buildRunRef
    - testReportRefs
    - evidenceRefs
~~~

The platform can map this configuration to the underlying CI engine. When multiple engines exist, the output contract must remain consistent; do not force the portal to understand every vendor's YAML.

### 15.2. Templates Are Not Immutable Pipeline Copies

When scaffolding a repository, inject metadata and a version-pinned reusable workflow invocation. Do not copy 400 lines of internal pipeline logic into every repo and expect teams to patch them manually whenever policies change.

However, when a new workflow version changes behavior, you need to:

- Publish a changelog and compatibility level.
- Maintain a support window for older versions.
- Run contract/integration tests against a representative set of services.
- Provide notification channels for owners.
- Offer a controlled upgrade path or version pinning.
- Have a mechanism to yank risky versions.

### 15.3. Do Not Pin CI Control Dependencies to Arbitrary Mutable Tags

For CI components authorized to publish or sign artifacts, verify sources and pin versions/digests or use managed updates. A reference like <code>main</code> can change at any time; it provides no reproducibility and increases supply chain risk.

## 16. Managing CI Secrets, Identities, and Trust Boundaries

CI often holds sensitive privileges: reading source, fetching private dependencies, publishing to registries, signing artifacts, and sometimes deploying. A reusable pipeline must **separate permissions by stage**.

| Stage | Minimum required permissions |
| --- | --- |
| Untrusted PR validation | Read public or permitted source/dependencies; no production secrets |
| Build from protected source | Read source and approved dependency sources |
| Test | Scoped test environment access and synthetic data |
| Publish | Write access to the specific artifact repository/scope |
| Sign | Authenticated workload identity, no exposed signing keys |
| Promotion | Verify artifact/policy, not default deploy permission |
| Deployment | Deploy to a specific environment, not cluster/infra-wide admin |

When using short-lived credentials or workload federation, validate issuer/audience/scope and token lifetime. Where unavailable, enforce rotation/least privilege and keep secrets out of logs/artifacts.

### 16.1. Separating Trusted and Untrusted Sources

Code from fork PRs or unapproved sources must not receive permissions to sign production releases or publish to primary registries. Prevent untrusted code from abusing pipelines, caches, artifact uploads, or reusable workflows to exfiltrate protected-branch credentials.

### 16.2. Build Infrastructure Can Be a Shared Platform Resource

Runner pools, build caches, and registries are shared across teams. They require quotas, rate limits, isolation, cost allocation, and support routes. One team's infinite build loop must not starve all other teams. This is the **multi-tenancy** challenge of the delivery product itself.

## 17. Self-Service API and Asynchronous Status

Builds and publishes rarely finish within a single HTTP request. The API needs operation IDs and clear states.

### 17.1. Receiving a Build Request

~~~http
POST /api/v1/build-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: booking-api-commit-2e7b-profile-v3
Authorization: Bearer <access-token>

{
  "componentRef": "component:org-rental/booking-api",
  "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
  "buildProfileRef": "build-profile:go-http-v3"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-build-381

{
  "operationId": "op-build-381",
  "buildRunId": "build-381",
  "phase": "Queued",
  "links": {
    "operation": "/api/v1/operations/op-build-381",
    "build": "/api/v1/build-runs/build-381"
  }
}
~~~

**202 Accepted** does not mean the artifact is Published. CI may not even have assigned a runner yet.

### 17.2. Lifecycle of a Build Run

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Preparing
    Preparing --> Building
    Building --> Testing
    Testing --> Packaging
    Packaging --> Verifying
    Verifying --> Publishing
    Publishing --> Succeeded
    Queued --> Cancelled
    Preparing --> Failed
    Building --> Failed
    Testing --> Failed
    Packaging --> Failed
    Verifying --> Blocked
    Publishing --> Failed
    Succeeded --> [*]
    Failed --> [*]
    Blocked --> [*]
    Cancelled --> [*]
~~~

This is a reference state machine. Stages may run in parallel or include a <code>WaitingForApproval</code> state; define explicitly when a build run is **terminal** and when a new operation is created for retries.

### 17.3. Build Run Response

~~~json
{
  "buildRunId": "build-381",
  "componentRef": "component:org-rental/booking-api",
  "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
  "profileRef": "build-profile:go-http-v3",
  "phase": "Succeeded",
  "finishedAt": "2026-12-01T08:30:00Z",
  "artifactRefs": [
    "artifact:org-rental/artifact-booking-api-01"
  ],
  "testReportRefs": [
    "test-report:org-rental/booking-api-381"
  ],
  "evidenceRefs": [
    "provenance:org-rental/booking-api-381",
    "sbom:org-rental/booking-api-381"
  ],
  "error": null
}
~~~

Never allow clients to mutate <code>phase</code>, <code>artifactDigest</code>, or <code>verifiedAt</code>; those come from the authoritative controller/runner/registry.

### 17.4. One Source Can Have Multiple Build Runs

Two build runs of the same commit may differ in toolchain, build args, or dependencies. Each build has its own ID and evidence. Do not use source commit as the **sole key** for an artifact; nor mix test reports from build A with artifact B without a declared equivalence verification mechanism.

## 18. Classifying Errors for Developer Self-Service

| Illustrative error code | Common cause | Retry? | Responsible party |
| --- | --- | --- | --- |
| <code>INVALID_BUILD_PROFILE</code> | Unsupported profile or wrong kind | Not before fixing | Developer/platform product |
| <code>SOURCE_REF_UNAUTHORIZED</code> | Caller lacks access to repo/commit | Not before fixing permissions | Repo/service owner |
| <code>DEPENDENCY_RESOLUTION_FAILED</code> | Dependency failed to download or invalid lockfile | Depends on cause | Developer or network/registry operator |
| <code>COMPILATION_FAILED</code> | Code fails to compile | Not before fixing code | Developer |
| <code>TESTS_FAILED</code> | Required suite failed | Not before fixing, unless verified flaky | Developer |
| <code>RUNNER_CAPACITY_UNAVAILABLE</code> | Pool out of resources | Conditionally | Platform |
| <code>RUNNER_ISOLATION_VIOLATION</code> | Job fails trust policy | No | Platform/security |
| <code>REGISTRY_RATE_LIMITED</code> | Registry throttling | Yes with backoff | Platform |
| <code>ARTIFACT_PUBLISH_UNKNOWN</code> | Timeout after publish, outcome unclear | Only after reconciliation | Platform |
| <code>SBOM_GENERATION_FAILED</code> | Evidence generation failed | Depends on tool/input | Platform/developer |
| <code>UNTRUSTED_BUILDER_IDENTITY</code> | Provenance verification failed | Not until valid build exists | Platform/security |
| <code>RELEASE_POLICY_BLOCKED</code> | Artifact ineligible for release | Not before remediation | Per violation |
| <code>ARTIFACT_DIGEST_MISMATCH</code> | Bytes/artifact identity mismatch | No; investigate | Platform/security |
| <code>OPERATION_CONFLICT</code> | Same retry key with different payload | Not before fixing request | Caller |

### 18.1. What Should an Error Response Contain?

- Machine-readable <code>code</code>; human-friendly <code>message</code>.
- <code>stage</code>, <code>buildRunId</code>, <code>requestId</code>.
- <code>retryable</code> flag and safe retry guidance.
- <code>diagnosticRef</code>/test report/secret-redacted logs.
- <code>nextActions</code> such as fixing code, checking dependencies, requesting quota, or opening a ticket.
- Ownership/support route, avoiding forcing developers to guess which team owns the issue.

A build error is not always a developer mistake. Exhausted runners, unreachable registries, or misconfigured signing services are platform operational responsibilities.

### 18.2. Publish Timeout: Do Not Create Duplicate Records

If the registry received the artifact but the API lost connection, blind retries can create extra tags or inconsistent records. Use the operation ID, artifact digest, and a registry lookup to **reconcile before republishing**. If the outcome remains indeterminate, return <code>Unknown</code>/<code>Blocked</code> with a reason rather than faking success.

## 19. Safe Promotion and Deployment Policies

A service now has image digest D and complete evidence. The platform can:

1. **Validate:** artifact/certificates/evidence match the digest.
2. **Authorize:** verify caller/team is permitted to promote to the target environment.
3. **Check policy:** class, vulnerabilities, signing identity, change window, quota.
4. **Record:** create a promotion/release operation with ID, source, and decision.
5. **Deploy:** send digest D and runtime config to the deployment controller.
6. **Observe:** inspect revision, rollout, health, traffic/canary.
7. **Audit:** record who deployed, which artifact, which policy version, and the outcome.

If production requires approval, approval is **one condition**; it does not replace verification. Conversely, a signed artifact does not automatically grant every caller permission to deploy to production.

### 19.1. Rollback Is Deploying a Known Artifact

Rollback can use a previously stored digest D-old that still passes current security/policy checks, alongside compatibility and data migration checks. **Do not automatically roll back database schemas** merely because an older image is redeployed.

### 19.2. Distinguishing Build, Promotion, and Runtime Failures

| Issue | Where it belongs | Next step |
| --- | --- | --- |
| Compile failure | Build run | Fix code/compile config |
| Unit tests fail | Test stage | Fix logic/tests |
| Invalid signature | Artifact verification/promotion | Investigate build source/evidence |
| Missing approval | Promotion operation | Wait for authorized approver |
| Image pull failure | Deployment/runtime | Check registry access/digest |
| Unhealthy rollout | Deployment health | Canary/rollback/incident |
| Latency spike after deploy | Runtime observability | Investigate app/infra; do not alter build history |

A build that Succeeded must not be flipped to Failed simply because a later deployment failed. The catalog links all objects so the full journey can be investigated.

## 20. Operating the Delivery Product

An IDP is not finished when a template runs once. The platform must **operate the product** across many teams and years.

### 20.1. Division of Responsibilities

| Party | Responsibilities |
| --- | --- |
| **Developer / component owner** | Source, tests, dependency choices within permitted bounds, business logic correctness |
| **Build profile owner** | Profile contract, toolchain, quality gates, changelog, support |
| **Runner/platform operator** | Runner isolation, autoscaling, capacity, caches, network, and incidents |
| **Artifact registry operator** | Availability, immutability, retention, replication, and access |
| **Security/policy owner** | Supply-chain trust, scan gates, exceptions, approvals |
| **Release manager/authorized owner** | Release decisions within organizational scope |
| **Deployment platform owner** | Runtime apply, rollout status, gating, and rollback capability |

An on-call routing table should distinguish "code fails to compile" (developer) from "builder image lacks registry permissions" (platform). The platform can provide **support diagnostics** instead of dumping raw CI logs.

### 20.2. Quotas and Shared Runner Costs

- Concurrent jobs and priority by tenant/team.
- CPU/memory/time limits for build runners.
- Cache storage quotas and retention.
- Artifact size limits and registry bandwidth/storage.
- Build minutes/usage attribution, if measured by the organization.
- Retry limits to avoid costly loops.
- Fair scheduling so high-volume teams do not starve the pool.

Quotas should reflect workload/profile; a heavy multi-arch build can be routed to a dedicated runner class. Publish limits and quota request paths rather than letting pipelines hang indefinitely in queues.

### 20.3. Retention and Garbage Collection

Older artifacts may still be needed by active deployments, rollbacks, incident forensics, or audits. Before GC, verify:

1. Do any active deployments, releases, or rollback candidates still reference the digest?
2. Does the artifact belong to a release class with mandatory retention?
3. How long must SBOMs/provenance/signatures be retained?
4. Is there an active legal hold/compliance rule or ongoing incident investigation?
5. Upon deletion, is there a tombstone/audit record and reason?
6. Do replicas/mirrors still retain consistent artifacts and policies?

Never delete an artifact merely because a branch tag is gone; the digest may still be serving production.

## 21. Observing and Measuring Developer Experience

A build–test–release product should be measured across the **journey from commit/request to usable artifact**, not just "how many pipelines are green."

| Metric | Reference definition | What it reflects |
| --- | --- | --- |
| **Time to first feedback** | PR opened to first actionable check result | Code iteration experience |
| **Queue wait time** | Request Accepted to runner start | Capacity and fairness |
| **Build duration** | Build start to completion | Toolchain/cache/profile efficiency |
| **Time to verified artifact** | Request to published, verified artifact | Real delivery speed |
| **First-attempt success rate** | % of builds succeeding on first run, by error category | Process quality |
| **Flaky test rate** | % of tests showing unstable results without input changes | Test reliability |
| **Cache hit rate** | % of eligible steps hitting cache | Performance efficiency, paired with integrity |
| **Artifact provenance coverage** | % of artifacts with valid digest-bound provenance | Traceability |
| **SBOM/signature coverage** | % of required artifacts with valid evidence | Supply-chain baseline enforcement |
| **Promotion lead time** | Artifact eligible to approved | Release friction |
| **Policy rejection clarity** | % of denials with error code, field, and next action | Self-resolution capability |
| **Support escalations** | Tickets per 100 build or release operations | Platform support burden |
| **Recovery time** | Time to resolve runner/registry failures | Operational quality |
| **Developer satisfaction** | Feedback collected after build/release | Real value to users |

Never optimize cache hit rate or success rate in isolation; they can be gamed by skipping tests or allowing untrusted caches. Pair metrics with **evidence quality, false-green incidents, and security guardrails**.

### 21.1. Segmenting Data

Segment by build profile, source language, component type, environment class, runner pool, tenant, and failure category. A fast frontend pipeline cannot be directly compared to an integration-heavy monorepo build without context.

### 21.2. Collecting User Feedback

When a pipeline fails, ask developers whether they understood the reason, could fix it themselves, whether logs had sufficient context, and whether wait times were acceptable. Technical metrics alone may miss how often developers have to ping a CI specialist.

## 22. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Every repo copies full pipeline YAML | Standards drift and upgrades break | Reusable workflows/build profiles |
| Tag <code>latest</code> as deployment identity | Actual artifact unknown | Pin digests + artifact records |
| Rebuilding for production | Production artifact differs from staging | Build once, promote digest |
| Build and test outputs lack shared identity | Test evidence invalid for release | Bind test subject/source/digest |
| CI holds long-lived registry admin credentials | Hard to isolate and audit | Short-lived scoped identities |
| Untrusted PRs allowed to publish/sign | Supply-chain compromise | Trust boundaries and runner isolation |
| Treating SBOM as meaning "secure" | Misses vulnerabilities/verification | SBOM + policy + scans + remediation |
| Signing artifacts without verifying | Signatures do not protect deployments | Enforce verification at release/admission |
| Checking SHA digest alone | Origin/trustworthiness unknown | Provenance/attestation/trust policy |
| Skipping unavailable scanners as Passed | False green | Unknown/Blocked or audited exception |
| Indefinitely quarantining flaky tests | Critical checks silently lost | Owner/expiry/metrics and remediation |
| Single shared runner pool without quotas | Noisy neighbors, long queues | Isolation, fair scheduling, quotas |
| Cache shared between untrusted and trusted | Cache poisoning risk | Scoped/verified cache policy |
| Retaining artifacts for only a few days | Cannot roll back or investigate | Reference/policy-driven retention |
| Unversioned build profiles | Toolchain changes break outputs unexpectedly | Changelogs, pins, compatibility tests |
| Treating 202 Accepted as Published | Clients deploy nonexistent artifacts | Operation/status/conditions |
| Treating build Succeeded as production Ready | Misses rollout/runtime failures | Separate status per layer |
| Rolling back images without DB migration checks | Data incompatibility | Dependency-aware rollback plans |
| Measuring only green pipelines | Ignores queue waits and friction | Time to verified artifact, diagnostics |

## 23. Practice Exercise: Building the Golden Path for booking-api

**Context:** <code>booking-api</code> is an HTTP service using PostgreSQL, scaffolded from an IDP template. Team rentals wants a standard workflow: commit → build → unit/integration tests → package OCI image → scan → SBOM/provenance → publish → promote staging → promote production. The platform serves multiple teams with an internal registry and shared build runners.

### 23.1. Exercise A — Contract Design

1. Define a <code>BuildProfile</code> for HTTP services, including version, toolchain, test suites, artifact type, signing/provenance policies, and owner.
2. Write a <code>BuildRequest</code> referencing the component, a specific source commit, and the profile.
3. Separate developer-selectable fields from platform-managed fields such as runner pool, registry credentials, signing keys, and digests.
4. Write an <code>ArtifactRecord</code> linking source commit, profile, build run, test reports, SBOM, and digest.
5. Define conditions distinguishing <code>BuildSucceeded</code>, <code>ArtifactPublished</code>, and <code>ReleaseEligible</code> as **separate** conclusions.

### 23.2. Exercise B — Test and Supply Chain Design

1. Select mandatory tests for PRs versus protected-branch builds; explain why some tests run in separate environments.
2. Specify how the build controls source, base image, lockfile, toolchain, and build cache.
3. Propose how to separate permissions between untrusted PRs and trusted release jobs.
4. Describe what the signing/provenance verifier must check before an artifact is promoted.
5. Write a policy response when an image has a valid digest but was built by an unapproved builder identity.
6. Design a mechanism to handle flaky integration tests with an owner, expiration, and audit trail.

### 23.3. Exercise C — Release and Operations

1. Diagram the journey of the **same digest** moving through staging and production.
2. Identify which runtime configs/secrets attach at deployment time instead of being baked into the image.
3. Propose a rollback strategy when production degrades, accounting for database migrations.
4. Design an API operation state flow when the registry times out after publishing.
5. Establish a retention policy for artifacts currently running in production.
6. Choose 5 metrics to evaluate speed, self-recovery, and trustworthiness.

### 23.4. Reference Solution

**Profile:** <code>go-http-v3</code> pins the toolchain to platform standards, runs lint, unit, integration/contract tests, and policy-driven dependency scans; outputs an OCI image to the internal registry, requiring provenance/SBOM/signature once infrastructure supports them.

**Build request:** references the repository and full commit ID, not merely <code>main</code>. Callers have component permissions but do not own signing identities or registry admin credentials.

**Artifact:** has a stable artifact record ID, immutable digest, buildRunRef, test reports, and evidence refs; status is confirmed by the controller. Release tags are aliases only, never replacing digests.

**Promotion:** both staging and production deploy **digest D**. Promotion verifies signature/provenance, policy, and approvals. Deployment tracks rollout/health separately; a Succeeded build does not equal production Ready.

**Errors:** on registry timeout, look up the artifact by digest/operation ID before retrying. If builder identity is invalid, block release and guide the developer to rebuild using a trusted profile.

**Measurement:** time to first feedback, time to verified artifact, flaky test rate, policy rejection clarity, and support escalations segmented by profile/team.

## 24. Self-Check Questions

**Question 1.** Are build, publish, and release synonymous?  
**Answer:** No. Build creates output, publish stores the artifact, and release confirms eligibility for use under policy.

**Question 2.** Is an image tag like <code>v1.2.0</code> inherently immutable?  
**Answer:** No. Registry policy must enforce it; content digests are the proper immutable reference.

**Question 3.** Given the same source commit, do two builds always yield the exact same digest?  
**Answer:** Not guaranteed. Toolchains, dependencies, base images, timestamps, and other inputs can alter output bytes.

**Question 4.** Is an artifact with an SBOM guaranteed to be secure?  
**Answer:** No. An SBOM inventories components; it does not replace scanning, review, mitigation, or code checks.

**Question 5.** Does a signed artifact still need verification during promotion?  
**Answer:** Yes. Identity, digest binding, and trust policy must all be verified.

**Question 6.** Why shouldn't untrusted PRs access production registry credentials?  
**Answer:** PR code may be untrusted and could exfiltrate credentials or forge artifacts.

**Question 7.** Why is build once–deploy many better than rebuilding for production?  
**Answer:** It prevents output drift across environments and ensures the exact verified artifact is deployed.

**Question 8.** Do environment-specific runtime configs force an image rebuild?  
**Answer:** No, if designed for runtime configuration. If configs must be embedded at build time, explicit artifact variants must be declared.

**Question 9.** Is a passing test on source A valid evidence for an artifact built from source B?  
**Answer:** No. Evidence must bind to the exact source/artifact per contract.

**Question 10.** A pipeline returns HTTP 202. Can deployment start immediately?  
**Answer:** Not yet. You must confirm the artifact is published, verified, and release-eligible.

**Question 11.** If a runtime fails after deployment, should the Succeeded build run be changed to Failed?  
**Answer:** No. Builds are historical; runtime health and deployment status are tracked separately.

**Question 12.** When a scanner is unavailable, can it be auto-marked Passed to preserve velocity?  
**Answer:** No. Return Unknown/Blocked/retry or require an approved, audited exception.

**Question 13.** Why must caches be partitioned along trust boundaries?  
**Answer:** To prevent untrusted jobs from writing contents that poison protected builds.

**Question 14.** Can a production-running artifact be deleted simply because its tag was removed?  
**Answer:** It shouldn't be. Retention must rely on active deployment references and policy.

**Question 15.** Who is responsible if code fails to compile, versus if the runner pool lacks capacity?  
**Answer:** Developers fix code errors; platform operators manage runners/capacity, collaborating when root cause is unclear.

## 25. Reusable Delivery Product Implementation Checklist

- [ ] Supported workload/artifact types and delivery product owners are defined.
- [ ] Build profiles are versioned, with documented behavior and support routes.
- [ ] Build requests validate component/repository/commit and caller authorization.
- [ ] Toolchains/base images/dependencies have pinning and integrity policies.
- [ ] Runners partition trust levels, secrets, and permissions appropriately.
- [ ] Required test suites are clear per profile/branch/environment.
- [ ] Test evidence binds to exact source/build run/artifact subjects.
- [ ] Artifact records carry immutable digests, owners, and traceable metadata.
- [ ] Registries enforce permission, immutability, and retention policies.
- [ ] SBOM, provenance, signing, and verification operate per published policy.
- [ ] Policy gates cannot be bypassed via client-submitted Booleans.
- [ ] Idempotency, operation statuses, error codes, and diagnostic links are implemented.
- [ ] Staging/production promotions use the same digest when required by contract.
- [ ] Deployment status, rollout, and runtime health are separated from build status.
- [ ] Approval, exception, incident, and rollback/forward-fix playbooks exist.
- [ ] Metrics track latency, flakiness, queues, security evidence, and developer satisfaction.
- [ ] Failure paths are tested: provider timeouts, registry outages, scanner failures, untrusted PRs, invalid signatures, and artifact GC.

## 26. Key Takeaways

Providing a **reusable build, test, and artifact release process** goes beyond creating a sample pipeline. It means building a **platform capability with a stable contract**: developers request builds from verified source revisions; the system selects valid build profiles/runners, runs required checks, produces and verifies immutable artifacts, stores evidence, and authorizes releases/promotions within proper boundaries.

The **build once, promote/deploy the same digest** principle narrows differences between staging and production. **Provenance, SBOMs, signatures, and policy verification** protect the supply chain when enforced properly; **test reports, idempotency, diagnostics, and observed status** help developers trust outcomes and self-resolve failures. These controls require isolation, quotas, retention, ownership, versioning, and support because runners and registries are high-impact shared resources.

When the **service catalog** connects source, build, artifact, release, and deployment; **templates** merely invoke reusable workflows; **self-service APIs** expose clear status and errors; and the platform team measures time to usable artifacts, the IDP evolves from "every team runs its own pipeline" into a **trusted internal software delivery product**. That is the foundation enabling development teams to ship changes cleanly and faster without compromising security or verifiability.
