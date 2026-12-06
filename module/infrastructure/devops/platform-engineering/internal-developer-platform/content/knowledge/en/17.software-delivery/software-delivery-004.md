# Linking Commits, Test Results, Artifacts, and Deployment Configuration

A <code>booking-api</code> developer asks: **"Which commit built what is running in production right now, what tests did it pass, which image packaged it, and what configuration is it actually using?"** If answering requires opening a source repository, CI system, artifact registry, GitOps repository, CD dashboard, and cluster to manually match timestamps, the Internal Developer Platform (IDP) only offers scattered links—not a **traceable software delivery journey**.

A trustworthy answer requires an **evidence-backed chain of relationships**:

~~~text
Source revision
    → Build run + test evidence
    → Immutable artifact
    → Release/promotion decision
    → Deployment intent + configuration revision
    → Observed runtime revision and health
~~~

This chain ensures verified artifacts are released, speeds up incident debugging, evaluates config changes, enables controlled rollbacks, and proves guardrails were enforced. It also handles a vital real-world case: **the same artifact digest in staging and production can behave differently due to configuration, permissions, dependencies, or runtime**. Therefore, both *code* and *configuration* must be linked—not merely commits and image tags.

This lesson belongs to the **Software Delivery** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, where an Internal Developer Platform is designed as **an internal product** enabling developers to self-create services, provision resources, and deploy along golden paths—integrating service catalogs, templates, self-service APIs, guardrails, platform operations, and developer experience metrics.

The <code>idp.example/v1</code> entities, endpoints, and policies below are **design examples**, not official APIs of Git, OCI, Kubernetes, GitOps, or any specific CI/CD tool.

> **Principle:** A claim like "production is running tested code" is trustworthy only when unambiguous links exist from **specific source**, **test subject**, **artifact bytes**, **selected configuration**, and **deployment decision** through to **actual observed state**. Matching label names or timestamps alone is not evidence.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish source revisions, build runs, test results, artifacts, releases, deployment intents, and observed deployments.
2. Design a **lineage graph** connecting commits, test evidence, digests, configuration revisions, and runtime observations via stable IDs.
3. Distinguish **source commit** from **complete build inputs**; explain why two builds of the same commit may yield different artifacts.
4. Bind test results to the **exact subject**: commit, build run, image digest, or environment.
5. Apply **build once, promote/deploy the same artifact** and explain exceptions that must be documented explicitly.
6. Track deployment configuration as versioned intent/effective/observed records without leaking plaintext secrets.
7. Design release manifests/attestations and APIs answering "what is running, and where did it come from?"
8. Enforce policies, trust, provenance, approvals, drift detection, and reconciliation across CI, registries, GitOps, and runtimes.
9. Handle missing evidence, delayed events, stale observations, rollbacks, and hotfixes.
10. Propose contract tests, debug queries, audits, and metrics for **traceability coverage** and developer experience.

## 2. Scenario: Two Deployments That Look Identical

Suppose component <code>booking-api</code> belongs to service <code>booking</code>, owned by <code>team-rentals</code>. A commit fixing order confirmation is merged to the protected branch.

- CI builds from commit C and runs unit and contract tests.
- CI publishes an OCI image with digest D to the internal registry.
- CD deploys D to staging with configuration S.
- After staging checks, the release service authorizes D for production with configuration P.
- Production currently has two replicas running D, though one runtime config variable just changed due to a secret reference rotation.

Returning only "Commit C, image tag v1.4.2" misses **configuration differences** and whether replicas actually picked up the new effective values.

| Layer | Staging | Production | Can they match? |
| --- | --- | --- | --- |
| Source revision | Commit C | Commit C | Yes |
| Artifact digest | D | D | Should match under build-once |
| Test evidence | Unit, contract for C/D | Relies on D-linked evidence plus prod gates | Shared evidence, different test scope |
| Deployment configuration | S | P | Usually differs |
| Secret binding | Staging identity/secret refs | Production identity/secret refs | Usually differs |
| Deployment intent | Release D with S | Release D with P | Two distinct intents |
| Observed runtime | Are digest and config S applied? | Are digest and config P applied? | Must be observed independently |
| Health | Staging Ready | Production Ready or Degraded | Independent |

**Same digest does not imply identical behavior.** Conversely, the same source commit does not guarantee the same digest if toolchains, dependencies, or packaging differ.

## 3. Seven Entity Types That Must Never Be Merged

| Entity | Suggested identity | Primary question | Authoritative source |
| --- | --- | --- | --- |
| **SourceRevision** | Repository ID + commit/tree ref | Which source state was chosen? | Source provider/Git repository |
| **BuildRun** | Native CI run ID + platform ID | Who built with which inputs/profile? | CI execution engine |
| **TestReport/Evidence** | Report ID + subject refs | What was tested, with what outcome? | Test runner and evidence store |
| **ArtifactRecord** | Record ID + OCI digest | Which bytes were published? | Registry and verifier |
| **ReleaseRecord** | Release ID + policy revision | Which digest is approved for which scope? | Release policy/approval |
| **DeploymentIntent** | Deployment ID + desired generation | What digest/config should the environment run? | GitOps repo or deployment API |
| **DeploymentObservation** | Runtime revision + observation time | What digest/config is actually running and healthy? | CD controller/runtime |

Distinguish **logical entities** from **executions**. Service <code>booking-api</code> is long-lived; a build run is one execution; an artifact can serve multiple releases; each environment maintains its own deployment intent and observed state.

### 3.1. Related Identifiers

~~~text
componentRef       component:org-rental/booking-api
repositoryRef      repository:org-rental/booking-api
sourceCommit       2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc
buildRunRef        build-run:org-rental/build-381
testReportRef      test-report:org-rental/booking-api-381
artifactRecordRef  artifact:org-rental/booking-api-build-381
artifactDigest     sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
releaseRef         release:org-rental/booking-api-prod-42
deploymentRef      deployment:org-rental/booking-api-production
configRevisionRef  config-revision:org-rental/booking-production-19
~~~

All values are **hypothetical data**. Never use bare <code>main</code>, <code>latest</code>, or <code>production</code> as immutable evidence chain IDs.

### 3.2. Never Conflate Result with Eligibility

<code>BuildSucceeded</code> does not mean <code>ArtifactPublished</code>. <code>ArtifactPublished</code> does not mean <code>ReleaseEligible</code>. <code>ReleaseEligible</code> does not mean <code>DeploymentReady</code>. The lineage chain must track each conclusion and its source separately.

## 4. Lineage Map: From Commit to Runtime

~~~mermaid
flowchart TD
    SERVICE["Component booking-api"] --> SOURCE["SourceRevision C"]
    SOURCE --> BUILD["BuildRun build-381"]
    PROFILE["BuildProfile go-http-v3"] --> BUILD
    BUILD --> UNIT["Unit test report"]
    BUILD --> CONTRACT["Contract test report"]
    BUILD --> ART["Artifact digest D"]
    UNIT --> EVID["Evidence bundle for D"]
    CONTRACT --> EVID
    ART --> EVID
    EVID --> RELEASE["ReleaseRecord: D eligible for prod"]
    ART --> RELEASE
    RELEASE --> DEP["DeploymentIntent: prod digest D"]
    CONFIG["ConfigurationRevision P"] --> DEP
    DEP --> GIT["GitOps desired revision"]
    GIT --> CD["CD reconciliation"]
    CD --> OBS["Observed digest D + config P + health"]
~~~

The graph must support **forward** and **backward** traversal:

- From commit C: which builds? Which artifacts? Which deployments currently run them?
- From digest D: who built it, from which source, with what evidence, and in which environments is it deployed?
- From production deployment: which desired config revision, which observed config, and which policy approved it?
- From test report: did tests run on source or artifact, and does the result apply to this release?
- From an incident: was the latest change in source, image, config, secret reference, or runtime provider?

### 4.1. One-to-Many Relationships Are Normal

One commit can yield multiple build runs; one build run can emit multiple artifacts (image, migration bundle); one digest can be promoted to multiple environments; one deployment intent can span multiple observed revisions. Never design a model restricted to one-to-one links.

### 4.2. Edges Require Provenance

An edge stating "Artifact D was created by build-381" should be recorded by authoritative CI/registry systems—not typed arbitrarily by developers into the catalog. Critical links can store <code>sourceSystem</code>, <code>verifiedAt</code>, <code>evidenceRef</code>, and policy version for auditing.

## 5. Source Revision: A Commit Is Not the Complete Build Input

A Git commit captures a tree state and metadata in a repository; it **does not include** every input affecting build output.

### 5.1. Minimum Context to Capture

- Canonical repository ID, full commit ID, and resolved ref/branch.
- Source identity/trust: protected branch, reviews, CI trigger.
- Submodules, generated source, or dependent repositories if applicable.
- Build profile, toolchain, and runner image version.
- Dependency lockfiles and external package sources.
- Base image digest when building containers.
- Non-sensitive build arguments, CPU architecture, and build-time feature flags.
- How secrets are obtained (references/policies only, never values).
- Documentation/metadata for unpinned inputs and reproducibility limits.

### 5.2. Why the Same Commit Yields Two Different Digests

| Varying input | Example | Impact |
| --- | --- | --- |
| Toolchain | Compiler upgraded from patch A to B | Can change binary output |
| Base image | Tag <code>runtime:stable</code> pushed anew | Different base layers |
| Dependencies | Unpinned version ranges update | Different library code |
| Timestamps/build metadata | Embedded build timestamp | Different bytes despite identical source |
| Architecture | amd64 vs arm64 | Distinct artifacts |
| Build arguments | Different build-time flags | Different behavior |
| Generated code | Different generator/version | Different output |
| Runner/network state | Unpinned resource downloads | Reduced reproducibility |

Hence, **source commit is one link**, not the artifact identity key. For full traceability, record build inputs/profile alongside the output digest.

### 5.3. Protected Source Does Not Automatically Prove a Trusted Artifact

A reviewed commit could still be built by an untrusted runner or published erroneously. Release policies must verify **CI provenance/builder identity** and subject digest, not just branch names.

## 6. BuildRun: Recording a Specific Execution

~~~yaml
apiVersion: idp.example/v1
kind: BuildRun
metadata:
  id: build-381
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  execution:
    ciBackendRef: ci-backend:org-rental/enterprise-ci
    nativeRunId: "ci-8742"
    buildProfileRef: build-profile:go-http-v3
    builderIdentityRef: builder:org-rental/trusted-pool
  targets:
    - oci-image
status:
  phase: Succeeded
  startedAt: "2026-12-01T08:00:00Z"
  finishedAt: "2026-12-01T08:13:00Z"
  outputArtifactRefs:
    - artifact:org-rental/booking-api-build-381
  testReportRefs:
    - test-report:org-rental/booking-api-381
~~~

Illustrative data. <code>status</code> is observed-only and cannot be submitted in a create request to self-mark Succeeded.

### 6.1. Multiple Builds for One Commit

<code>build-381</code> and <code>build-382</code> may share a commit yet differ in builder version, architecture, or dependencies. Do not "inherit" test reports from build-381 onto build-382's artifact unless policy explicitly verifies applicability and checks subjects.

### 6.2. Never Alter Build History When Runtime Fails

A build that Succeeded yesterday remains Succeeded if production suffers a database connection failure today. Deployment observations or incident records reflect the new issue. Never turn a historical record into current operational status.

### 6.3. Idempotency and Native Runs

If the IDP invokes CI through an adapter, link <code>operationId</code> and <code>nativeRunId</code>. A post-dispatch timeout does not prove CI failed to start; reconcile via correlation tokens/source inputs before retrying to avoid duplicate builds.

## 7. Test Evidence: Knowing What Was Actually Tested

A pipeline may execute tests at several points:

1. **Source-level tests** on checkout C, such as lint and unit tests.
2. **Build-level tests** on build run outputs, such as binary or package tests.
3. **Artifact-level tests** directly exercising image digest D.
4. **Environment tests** on digest D deployed with configuration revision P.
5. **Operational checks** verifying post-rollout health/SLOs.

Never claim "digest D passed integration tests" when the suite only ran against a local dev binary **different** from image D without a documented linkage/verification mechanism.

### 7.1. Test Subject Model

| Test subject | Example | Scope of proof |
| --- | --- | --- |
| Commit C | Lint, unit tests on checkout C | Correctness of tested source |
| BuildRun B | Compile, package tests inside B | Specific build works under tested conditions |
| Artifact digest D | Smoke tests directly on image D | Artifact D meets tested criteria |
| Deployment revision R | Post-deploy integration tests on D+P | Behavior of running instance in environment |
| Dependency contract revision | API/schema/message compatibility | Compatibility within contract scope |

Test results must specify **subject type + subject ID**, rather than loosely attaching to the string "booking-api."

### 7.2. Illustrative TestReport

~~~json
{
  "testReportId": "booking-api-tests-381",
  "buildRunId": "build-381",
  "source": {
    "repositoryRef": "repository:org-rental/booking-api",
    "commit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  },
  "subjects": [
    {
      "type": "BuildRun",
      "ref": "build-run:org-rental/build-381"
    }
  ],
  "testProfileRef": "test-profile:release-verified-v3",
  "suites": [
    {"name": "unit", "status": "Passed", "passed": 216, "failed": 0},
    {"name": "contract", "status": "Passed", "passed": 18, "failed": 0}
  ],
  "overall": "Passed",
  "issuedAt": "2026-12-01T08:12:00Z",
  "evidenceLocationRef": "test-report:org-rental/booking-api-381"
}
~~~

This test report is **bound to the build run**; it does not claim those tests ran against the final image digest. If policy requires image D verification, a separate result or trusted attestation binding the test subject to D is needed.

### 7.3. Flaky Tests and Retries

When a failing test passes on retry, keep attempt history, reasons, and policy decisions. Never delete failed attempts from evidence just to display an "all-green" report. Quarantines require an owner, expiration, and risk-based approval—never silently dropping coverage.

## 8. Artifact Record: From Build Output to Immutable Content

An OCI image can be referenced by tag, yet tags can move. **Digests** identify manifest/index contents per protocol—forming the essential link matching the artifact that was tested, signed, stored, promoted, and deployed.

### 8.1. ArtifactRecord

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: booking-api-artifact-381
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  buildRunRef: build-run:org-rental/build-381
  sourceCommit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  artifact:
    type: oci-image
    registryRef: registry:org-rental/internal
    repository: services/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    sbomRef: sbom:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
status:
  phase: Verified
  lastRegistryVerificationAt: "2026-12-01T08:17:00Z"
~~~

Illustrative schema. Marking a catalog record <code>Verified</code> must rely on actual registry/evidence checks, never a user-supplied Boolean.

### 8.2. Tags and Digests Differ

~~~text
registry.internal.example/services/booking-api:production
   may point to D1 today, D2 tomorrow.

registry.internal.example/services/booking-api@sha256:aaa...
   identifies a manifest/index with a specific digest.
~~~

Deployments should persist approved digests; if a UI lets users pick tags, resolve tag → digest and audit the mapping at decision time.

### 8.3. Multi-Architecture Images

An OCI image index and each platform manifest carry distinct digests. When releasing multi-arch images, track whether deployments reference the index or a manifest; verify evidence/trust for the exact target object and platforms. Never take an amd64 test report and assume all arm64 variants are equally tested.

## 9. Provenance Links Source, Builder, and Artifact

**Build provenance** answers: which builder created artifact digest D, from which source, and with which recorded build inputs/parameters.

~~~mermaid
flowchart LR
    SRC["Source commit C"] --> PROV["Provenance statement"]
    INPUT["Toolchain + build profile"] --> PROV
    BUILDER["Trusted builder identity"] --> PROV
    PROV --> SUB["Subject: artifact digest D"]
    SUB --> RELEASE["Release verifier"]
~~~

An illustrative statement:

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
    "buildRunId": "build-381",
    "buildProfile": "go-http-v3",
    "builderIdentity": "builder:org-rental/trusted-pool"
  }
}
~~~

This is a conceptual model, **not a complete standard-compliant statement**. In real deployments, use tool-supported attestation formats and verify signatures, signer identities, trust roots, subject digests, and build-type constraints.

### 9.1. Signatures Do Not Replace Signer Verification

A cryptographically valid signature from a signer outside the trust policy is insufficient for promotion. The verifier must confirm **who signed**, **in what context**, **which digest was signed**, and **what trust level allows it**.

### 9.2. SBOMs Are Component Evidence, Not Safety Certificates

SBOMs support dependency and vulnerability investigations, yet do not prove software is flaw-free. Bind SBOMs to exact subject digests and record tool/version/generation scope; scan findings are point-in-time and shift as vulnerability feeds update.

### 9.3. Protecting Lineage Graph Edges

If an attacker can alter a record claiming "D was built by trusted builder," the lineage graph becomes a vehicle for forged evidence. Ingest provenance/evidence exclusively from authenticated sources, preserve immutable references, audit events, scope write rights, and re-verify at release time.

## 10. Deployment Configuration: Why Application Commits Are Not Enough

A deployment's behavior can change **without changing the image**:

- Feature flags change.
- Database logical bindings or endpoints change.
- Workload identities, permissions, or network policies change.
- Replica counts or resource limits change.
- Env vars or config maps are updated.
- Runtime secret references rotate.
- Routing, ingress, or rollout strategies change.
- Service class, policy baselines, or admission rules change.
- Downstream dependencies return different data or behaviors.

Therefore, deployment configuration needs a **ConfigurationRevision** or equivalent model with clear provenance and boundaries.

### 10.1. Three Configuration Layers

| Layer | Examples | Authorized party |
| --- | --- | --- |
| **Application intent** | Feature mode, logical resource refs, required capabilities | Service owner within permissions |
| **Platform effective config** | Namespace, IAM binding, placement, policy defaults | Platform control plane/policy |
| **Observed runtime config** | Mounted ConfigMap/secret versions, active env refs, actual replica spec | CD/runtime/controller |

Never let developers submit resolved cloud admin credentials directly in deployment manifests. They declare **intent** and **logical refs**; the platform resolves infrastructure bindings per environment/policy.

### 10.2. Configuration Can Come from Multiple Sources

An environment config may aggregate from:

- A GitOps repository with a commit ID.
- Application config/values files.
- Environment overlays.
- Versioned policy defaults.
- Secret manager references/version IDs.
- Service binding claims.
- Feature flag services with targeting/versions.
- Rollout profiles and runtime admission rules.

To answer "what configuration is production using?", track **sources, versions, precedence order, and applied status**—not just a single YAML file path.

## 11. Versioned and Sourced ConfigurationRevision

~~~yaml
# Illustrative IDP model, containing no plaintext secrets
apiVersion: idp.example/v1
kind: ConfigurationRevision
metadata:
  id: booking-production-config-19
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  sources:
    gitops:
      repositoryRef: repository:org-rental/deployment-config
      commit: "a7b53f0ad492c4e687fb4ec0eb8b66f2ce5324b6"
      path: environments/production/booking-api
    policyRevisionRef: policy:org-rental/workload-prod-v6
    featureFlagSnapshotRef: feature-snapshot:org-rental/booking-prod-22
  runtime:
    replicas: 3
    resourceClass: production-standard
    bindings:
      databaseRef: logical-db:org-rental/booking-production
    secretRefs:
      - secret-ref:org-rental/booking-db-credentials
  policy:
    dataClassification: confidential
status:
  phase: Resolved
  resolvedAt: "2026-12-01T09:00:00Z"
~~~

This example illustrates **references**, not a specific secret manager format. Never put plaintext secrets or sensitive values into catalogs, event logs, public attestations, or auto-generated filenames.

### 11.1. ConfigurationRevision Does Not Need Secret Bytes

Safe secret references, version IDs, or non-sensitive metadata can be stored for audit without logging secret values. When a secret rotates automatically, define **how to confirm the workload loaded the new version** without exposing bytes—such as rollout revisions, permitted mounted secret version metadata, controller observations, or health checks.

### 11.2. Config Fingerprints Must Be Defined Carefully

A fingerprint can be computed over a **canonicalized non-secret configuration** combined with version identifiers and policy revisions. Matching fingerprints are meaningful only when algorithm, normalization, and input scope match.

If secret values change while fingerprints exclude secret values, never declare two runtimes "identically configured." Distinguish:

- <code>declaredConfigRevision</code>: manifest/config source refs.
- <code>effectiveConfigRevision</code>: resolved policies/defaults/bindings.
- <code>observedConfigRevision</code>: confirmed runtime state.
- <code>secretVersionEvidence</code>: permitted non-secret metadata.

## 12. DeploymentIntent Binds Artifact and Configuration

A deployment release should never just say "run image v1.4.2." It must bind **digest D**, **configuration revision P**, and **environment E**.

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentIntent
metadata:
  id: booking-api-prod-deploy-42
  tenant: org-rental
  generation: 4
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  artifact:
    artifactRecordRef: artifact:org-rental/booking-api-build-381
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-production-19
  releaseRef: release:org-rental/booking-api-prod-42
  rolloutProfileRef: rollout-profile:org-rental/production-http
status:
  phase: Progressing
  observedGeneration: 3
  observedArtifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  observedConfigRevisionRef: config-revision:org-rental/booking-production-18
  conditions:
    - type: DesiredRevisionApplied
      status: "False"
      reason: RolloutPending
~~~

Desired generation 4 requests D+P19; observed generation 3 remains on B+P18. The system may be serving users stably with the old version, yet **the new rollout must not be reported as Ready**.

### 12.1. Tracing Both Source and Deployment Configuration

From this record, the portal can link to:

- ArtifactRecord → source commit C, build run, and test evidence.
- ConfigurationRevision → GitOps config commit G, policy revision, and secret refs.
- ReleaseRecord → approvals, risk decisions, and evidence.
- Observed CD/runtime → active digest/config, rollout health, and timestamps.

This answers "was a post-deploy outage caused by a code change or a config change?"

### 12.2. An Environment Can Hold Multiple Deployment Revisions

Retain desired/observed revision history instead of overwriting with only the latest entry. History shows when D1/P18 transitioned to D2/P19, who approved it, and what to restore on failure.

## 13. Release Identity Rules: Beyond Application Versions

A release can be understood as **the decision to use an artifact**; a deployment revision is **artifact + configuration + runtime target**. Keep these two identities separate.

### 13.1. Illustrative Release Manifest

~~~yaml
apiVersion: idp.example/v1
kind: ReleaseManifest
metadata:
  id: booking-api-release-42
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  build:
    buildRunRef: build-run:org-rental/build-381
    buildProfileRef: build-profile:go-http-v3
  artifact:
    artifactRef: artifact:org-rental/booking-api-build-381
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
  authorization:
    targetEnvironmentClass: production
    releasePolicyVersion: release-policy-v5
    approvalRef: approval:org-rental/production-change-42
status:
  phase: Eligible
  evaluatedAt: "2026-12-01T08:48:00Z"
~~~

A production-eligible release **is not automatically deployed**. Environment-specific config and observed status belong on deployment records.

### 13.2. When to Include Config in a Release Manifest

If a change requires **approving both artifact and config**, the release/change record should reference the specific configuration revision or constrain permitted versions. Deployment intent must then stay within the approved scope—never treat "D is production-eligible" as permission to deploy D with arbitrary risky configs.

### 13.3. One Release Can Have Multiple Deployments

The same artifact D can deploy to staging, production region A, and production region B at different times. Each deployment has its own config, rollout, and health—without creating extra builds or artifacts.

## 14. End-to-End Flow Integrating Existing CI/CD

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant SRC as Source Repository
    participant CI as Existing CI
    participant REG as Artifact Registry
    participant IDP as IDP Catalog/Release
    participant GIT as GitOps Configuration
    participant CD as CD Controller
    participant RUN as Runtime
    Dev->>SRC: Merge commit C
    SRC->>CI: Native build trigger C
    CI->>CI: Tests + build profile
    CI->>REG: Publish artifact digest D
    REG-->>CI: D confirmed
    CI->>IDP: Build run + test reports + provenance D
    IDP->>REG: Verify D and evidence
    Dev->>IDP: Request release D for production
    IDP->>IDP: Policy + approval + artifact trust
    Dev->>GIT: Propose config revision P
    GIT-->>IDP: Approved/merged revision G
    IDP->>GIT: Record/verify desired deployment D + P
    GIT->>CD: Desired manifest revision G
    CD->>RUN: Apply D and P
    RUN-->>CD: Observed digest/config + health
    CD-->>IDP: Runtime observation
    IDP-->>Dev: End-to-end linked delivery view
~~~

This diagram is **illustrative**, not a mandatory execution sequence for all organizations. Some environments use CI-driven CD instead of GitOps; the IDP may simply observe native builds when CI triggers via SCM. The focus is maintaining **one execution authority per action** and linking all outcomes.

### 14.1. Never Create Competing Writers

If GitOps manages the Deployment, the IDP should propose desired-source changes and track reconciliation—never patching the same image/config directly in Kubernetes and causing immediate drift.

### 14.2. A Critical Verification Point

When a GitOps PR merges, that only proves the **desired revision updated**, not that CD applied it. Observed runtime digest/config must come from CD/runtime APIs, never inferred from Git.

## 15. Identifying a Deployment Revision Accurately

A logical deployment key can trace:

~~~text
(component ID, environment ID, rollout operation ID)
    → desired artifact digest D
    → desired config revision P
    → desired GitOps revision G
    → observed workload revision(s)
    → observed digest(s) + effective config evidence
~~~

Never rely on <code>deploymentName=booking-api</code> alone to identify a release. During rolling updates, multiple replicas/ReplicaSets with different digests coexist; a single <code>Running</code> Boolean does not tell whether rollout finished.

### 15.1. Observing an Incomplete Rollout

~~~yaml
status:
  phase: Progressing
  observedGeneration: 4
  observed:
    targetDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    readyReplicas: 2
    desiredReplicas: 3
    activeRevisions:
      - digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        replicas: 2
      - digest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
        replicas: 1
  conditions:
    - type: RolloutComplete
      status: "False"
      reason: PreviousRevisionStillServing
~~~

**Matching desiredGeneration** alone does not prove every replica updated. Depending on contract, enforce explicit replica, traffic routing, health, and timeout conditions.

### 15.2. Config State Needs Runtime Evidence

To confirm P19 took effect, controllers can check rollout revisions, deployment spec hashes, or config version metadata from an authoritative source. Dynamic feature flags or non-restarting secret rotations need separate mechanisms. Never claim P19 is active simply because P19 exists in the catalog.

## 16. Desired, Effective, and Observed in Software Delivery

| Layer | Content | Example |
| --- | --- | --- |
| **Requested** | What artifact/config the caller wants deployed | Deploy D + P19 to production |
| **Admitted desired** | Authz/schema checked and intent recorded | Deployment gen4 |
| **Effective** | Policy resolves environment, rollout, quota, workload identity | D + P19 on valid target platform |
| **Last-applied** | What changes CD/controller actually submitted | Revision G applied |
| **Observed** | What live runtime confirms | D on 2/3 replicas, P19 on new revision |
| **Ready/health** | Whether the environment contract is met | RolloutComplete=False |
| **Operation result** | How the rollout attempt concluded | Rollout operation Running |

Never collapse all of these into a single <code>status=success</code> field.

### 16.1. Generation and Effective Revision

Changing desired spec increments generation. However, policies or rollout classes can change without user spec changes, producing a new **effective revision**. To verify compliance with a new policy, observe the actual effective revision—not merely <code>observedGeneration == generation</code>.

### 16.2. When Observations Are Uncertain

If the CD API times out, you lack evidence to state which digest is running. Return <code>Unknown/Stale</code> with <code>lastObservedAt</code> rather than keeping an unverified green badge. **Unknown** differs from **proven failed**.

## 17. Runtime Configuration: Keep Secrets Out of Artifacts and Evidence

An artifact remains reusable between staging and production when environment-varying settings live at runtime.

### 17.1. What Belongs in Runtime Configuration

- Connection/resource references rather than hardcoded provider hosts where abstractions exist.
- Feature flag profiles and target rule references.
- Database/queue binding references.
- Replicas, resource limits, and timeouts per class.
- External routes/domains and related policies.
- Workload identities.
- Secret manager references and rotation policies.

### 17.2. What to Avoid

- Baking production passwords/API keys into container images.
- Writing plaintext secrets into GitOps commits, artifact labels, or build provenance.
- Granting production secret access to untrusted PR builds.
- Computing fingerprints by logging raw sensitive env vars.
- Sharing one plaintext secret across environments/tenants.

### 17.3. Secret Rotation Also Needs Traceability

Image D may stay identical and Git config commit unchanged while a secret version rotates. The portal should display permitted details like **applied secret reference/version**, timestamp, and health status without exposing secret bytes.

Some runtimes cache secrets in-process; rotating a secret in the manager does not prove the app reloaded it. Runbooks must document workload reload/restart mechanisms.

## 18. Relationship Between GitOps Config and Releases

Under GitOps, the source of truth for **desired deployment** is typically the configuration repository, not the portal database.

### 18.1. Two Separate Commits

- **Application source commit C:** changes code of <code>booking-api</code>.
- **Deployment config commit G:** changes image digest, replicas, or environment config/rollout.

Store both; commit G never replaces commit C. When production shifts config P18 → P19 while keeping image D, **application commit remains C** while a new deployment revision is recorded.

### 18.2. Illustrative GitOps Overlay

~~~yaml
# Example YAML for deployment config, not a complete Kubernetes resource
componentRef: component:org-rental/booking-api
environmentRef: environment:org-rental/production
artifactRef: artifact:org-rental/booking-api-build-381
artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
configurationRevisionRef: config-revision:org-rental/booking-production-19
rolloutProfileRef: rollout-profile:org-rental/production-http
~~~

A GitOps controller or rendering engine translates approved manifests/overlays into native runtime resources. Do not assume this snippet applies directly to Kubernetes.

### 18.3. Branch Protection and Approvals Must Remain Enforced

The IDP may open PRs/commits in the right repository per permissions, yet must never bypass CODEOWNERS/required checks/environment approvals with an admin token just to save clicks. Self-service is a **controlled golden path**, not a security bypass.

## 19. Test Evidence and Deployment Config: Two Scopes of Proof

Artifact D may pass unit tests and image smoke tests; however, production stability also depends on config P, data, and network.

### 19.1. Layered Verification

| Stage | Subject | Purpose |
| --- | --- | --- |
| PR check | Source commit C | Lint, unit, static/contract checks |
| Trusted build | Build run B | Compile/package + required suites |
| Artifact verification | Digest D | Registry integrity, signature/provenance/SBOM |
| Staging rollout | D + config S + environment E | Smoke/integration tests in staging |
| Production release gate | D + approval/policy | Authorization to run D in production |
| Production rollout | D + config P + environment E | Runtime readiness and canary |
| Continuous monitoring | Observed deployment | SLOs, dependency health, incidents |

### 19.2. Never Assume Staging Tests Cover Production Config

Staging and production differ in replicas, IAM, data volume, and downstream endpoints. Staging tests are valuable evidence, yet never guarantee production P behaves identically. Release policies should state accepted differences and required post-deploy checks.

### 19.3. Config-Only Changes Still Need Verification

Changing a feature flag, resource limit, or secret reference can have major impact even when digest D is unchanged. Create deployment/change records and test/policy checks for the **config revision**—never skip them because "there's no new code commit."

## 20. Release Policy: Decisions Based on the Evidence Chain

A release gate may require:

1. Caller holds release permission for the component in environment E.
2. Artifact digest D exists in an approved registry.
3. D has provenance from trusted CI and valid source C.
4. Profile-required test suites Passed with properly linked subjects.
5. Class-appropriate SBOM/vulnerability/license/signature policies evaluated.
6. Configuration revision P exists, is valid, and contains no plaintext secrets.
7. P satisfies environment policies: workload identity, network, data residency, quotas.
8. Valid approval/change window if required by production.
9. No active security revocation/quarantine blocks D.
10. CD target can pull D and apply P per policy.

### 20.1. Illustrative Policy Decision

~~~json
{
  "releaseRequestId": "release-request-42",
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
  "decision": "Allowed",
  "policyVersion": "release-policy-v5",
  "evaluatedEvidence": [
    "test-report:org-rental/booking-api-381",
    "provenance:org-rental/booking-api-381",
    "signature:org-rental/booking-api-381"
  ],
  "approvalRef": "approval:org-rental/production-change-42"
}
~~~

Hypothetical representation only. <code>decision</code> must be written by the policy authority, never sent by clients.

### 20.2. When Evidence Is Missing

If no test report matches D, the release service should not assume "green CI run is enough." Return <code>Blocked</code> or <code>Unknown</code> appropriately, naming missing evidence and next actions.

### 20.3. Policies Can Change After Release

Previously approved artifacts can fall out of compliance after a new vulnerability or signer revocation. Retain the old policy version on historical decisions for audit, and re-evaluate active/new deployments via an appropriate incident workflow.

## 21. Bidirectional Traceability API Contract

The IDP can expose lineage query APIs/portals without replacing CI/registry/CD as executors.

### 21.1. Illustrative Endpoints

~~~http
GET /api/v1/components/{componentId}/delivery-history
GET /api/v1/build-runs/{buildRunId}
GET /api/v1/artifacts/{artifactRecordId}/lineage
GET /api/v1/artifacts/by-digest/{digest}
GET /api/v1/deployments/{deploymentId}/revision
GET /api/v1/environments/{environmentId}/running-artifacts
POST /api/v1/releases:validate
POST /api/v1/deployments
GET /api/v1/operations/{operationId}
~~~

Endpoints illustrate the IDP model. Path parameters like digests containing colons may need encoding or resolution depending on API conventions.

### 21.2. Query: "What Is Running in Production?"

~~~http
GET /api/v1/deployments/booking-api-production/revision HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "deploymentId": "booking-api-production",
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "desired": {
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
    "generation": 4
  },
  "observed": {
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
    "generation": 4,
    "readyReplicas": 3,
    "desiredReplicas": 3,
    "observedAt": "2026-12-01T09:16:00Z"
  },
  "lineage": {
    "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
    "buildRunRef": "build-run:org-rental/build-381",
    "artifactRef": "artifact:org-rental/booking-api-build-381",
    "releaseRef": "release:org-rental/booking-api-prod-42",
    "testReportRefs": ["test-report:org-rental/booking-api-381"]
  },
  "conditions": [
    {"type": "DesiredRevisionApplied", "status": "True"},
    {"type": "RolloutReady", "status": "True"}
  ]
}
~~~

This illustrates complete evidence. In practice, if observed config revision cannot be verified, **never** copy the desired revision into observed just to make the response look neat.

### 21.3. Reverse Query: Where Is a Digest Running?

The API can list active and historical deployments/environments using D, subject to tenant/data visibility rules. Knowing a digest never grants permission to read another team's production config or secrets.

## 22. Self-Service APIs Record Intent, Never Forged Evidence

A deployment request may look like:

~~~http
POST /api/v1/deployments HTTP/1.1
Content-Type: application/json
Idempotency-Key: booking-prod-deploy-42
Authorization: Bearer <access-token>

{
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "artifactRef": "artifact:org-rental/booking-api-build-381",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
  "rolloutProfileRef": "rollout-profile:org-rental/production-http"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-deploy-42

{
  "operationId": "op-deploy-42",
  "deploymentId": "booking-api-production",
  "phase": "Accepted",
  "links": {
    "operation": "/api/v1/operations/op-deploy-42"
  }
}
~~~

**HTTP 202 does not prove rollout occurred.** The API validates permissions, resolves refs, and checks policies; the workflow submits intent to CI/CD/GitOps per the chosen authority; the controller observes runtime convergence.

### 22.1. Fields Clients Must Never Set

- <code>testsPassed</code>.
- <code>artifactVerified</code>.
- <code>provenanceTrusted</code>.
- <code>observedGeneration</code>.
- <code>runtimeReady</code>.
- <code>approvalGranted</code>.
- <code>deploymentSucceeded</code>.

These are conclusions from authoritative sources, not self-service inputs.

### 22.2. Preventing Target Mutation Between Check and Use

A release service might inspect a tag pointing to D while runtime later pulls the tag after it moved to D2. Persist the resolved digest and deploy by digest. If a config ref is a mutable alias, pin its revision/ETag or use optimistic concurrency so nobody modifies config after approval.

## 23. Event-Driven Tracing Without Complete Dependence on Events

CI, registries, and CD may emit webhooks/status events. Events give fast updates but can be **dropped, duplicated, or reordered**.

### 23.1. Illustrative Event Envelope

~~~json
{
  "eventId": "event-delivery-381",
  "eventType": "ArtifactPublished",
  "sourceSystem": "enterprise-ci",
  "occurredAt": "2026-12-01T08:17:00Z",
  "operationId": "op-build-381",
  "nativeRunId": "ci-8742",
  "componentRef": "component:org-rental/booking-api",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "evidenceRefs": [
    "provenance:org-rental/booking-api-381"
  ]
}
~~~

Events must undergo **sender authentication**, tenant/component mapping checks, event ID/replay checks, and payload limits. Never let an untrusted event mark an environment <code>ProductionReady=True</code>.

### 23.2. Idempotent Ingestion

- Duplicate delivery of the same <code>eventId</code> never creates extra artifact records.
- Older events never overwrite newer observed generations.
- If <code>BuildSucceeded</code> arrives before <code>BuildRunning</code>, never revert terminal state to Running.
- When an event lacks full evidence, the adapter queries the source system instead of guessing.
- Periodic reconciliation cross-checks CI runs, registry digests, GitOps desired, and CD observed.

### 23.3. Last Observed and Freshness

Catalog projections must record <code>sourceSystem</code>, <code>lastObservedAt</code>, and stale/unknown conditions when needed. A "green" deployment on the portal that has not heard from CD for hours must not look real-time.

## 24. Lineage Graph and Service Catalog

The service catalog tells developers who owns a component, which system contains it, and which pipeline delivers it.

~~~mermaid
erDiagram
    SYSTEM ||--o{ SERVICE : contains
    TEAM ||--o{ SERVICE : owns
    SERVICE ||--o{ COMPONENT : contains
    COMPONENT ||--o{ SOURCE_REVISION : built_from
    SOURCE_REVISION ||--o{ BUILD_RUN : triggers
    BUILD_RUN ||--o{ TEST_REPORT : reports
    BUILD_RUN ||--o{ ARTIFACT_RECORD : produces
    ARTIFACT_RECORD ||--o{ RELEASE_RECORD : authorized_by
    RELEASE_RECORD ||--o{ DEPLOYMENT_INTENT : used_by
    CONFIG_REVISION ||--o{ DEPLOYMENT_INTENT : configures
    ENVIRONMENT ||--o{ DEPLOYMENT_INTENT : hosts
    DEPLOYMENT_INTENT ||--o{ RUNTIME_OBSERVATION : observed_as
~~~

### 24.1. Stable IDs and Reference Integrity

Catalogs should use canonical IDs for components, repos, teams, environments, artifacts, and deployments. URLs or display names can change; never use personal email addresses as ownership IDs.

If a ref fails to resolve, never invent an owner or reassign the component to the platform team just to keep deploying. Return <code>REFERENCE_NOT_RESOLVED</code> or trigger a review workflow.

### 24.2. Owner of Each Edge

| Relationship | Recommended source |
| --- | --- |
| Component → repository | Verified catalog/repository integration |
| Repository → source commit | Source provider |
| Commit → BuildRun | CI provider/trigger records |
| BuildRun → tests | Trusted test runner/evidence store |
| BuildRun → artifact | CI + registry verification |
| Artifact → release approval | Release policy authority |
| Deployment → config revision | GitOps/deployment controller |
| Deployment → observed digest | Runtime/CD observer |

When an edge becomes stale or contradictory, surface a diagnostic state; never overwrite provenance with unverified user-submitted links.

## 25. Versioning Schemas, Policies, and Configurations

The word "version" carries multiple distinct meanings:

| Version | Meaning | Example |
| --- | --- | --- |
| Source commit | Application source code state | Commit C |
| Build profile version | Toolchain/test/build workflow contract | go-http-v3 |
| Artifact digest | Image/package object bytes | D |
| API schema version | IDP request/response structure | idp.example/v1 |
| Resource generation | Desired spec revision | generation 4 |
| Configuration revision | Pinned configuration sources | P19 |
| GitOps commit | Desired deployment repository revision | G |
| Policy revision | Guardrails applied during evaluation | release-policy-v5 |
| Runtime revision | Revision observed by CD/runtime | ReplicaSet/rollout revision |
| Secret version reference | Secret version per authoritative source | Secret version ID, if safely disclosable |

Never overload a single <code>version: 4</code> field to represent all of these.

### 25.1. Schema Evolution Must Not Break Lineage

When <code>BuildRun</code> schema v1 upgrades to v2, canonical run IDs and artifact edges must remain intact for the same entity. Converters must not alter sourceCommit or drop meaningful testReportRefs. If v2 cannot express a v1 field, provide a migration path or explicit lossless-conversion error.

### 25.2. Policy Changes While Artifacts Remain Unchanged

Artifact D may have been release-eligible under policy v4, yet policy v5 demands a new attestation. Re-evaluate eligibility or apply documented grandfathering rules—never rewrite historical decisions. Preserve **the decision paired with the policy version active at that time**.

## 26. Authorization and Protecting Lineage Information

Lineage data is valuable yet can reveal repositories, packages, environments, topologies, secret references, and unreleased product plans.

### 26.1. Permissions by Action

| Action | Permissions to check |
| --- | --- |
| View service source commits/builds | Component/team scope |
| View test reports/logs | Artifact/build owner, secret redaction |
| View artifact metadata/digest | Repository visibility |
| Pull artifact bytes | Separate registry read entitlement |
| View production deployment/config | Environment authorization |
| View secret reference metadata | Per sensitivity; not public by default |
| Request release/deploy | Release/deployment permission |
| Approve changes | Policy authority |
| Mutate lineage/attestation/status | Authoritative sources only |

### 26.2. Knowing a Digest Never Grants Read Rights

A digest may be widely shared, yet **pulling bytes** still requires registry authorization; viewing metadata and viewing production configs may require different permissions. A lineage API must never return another tenant's sensitive config simply because the caller guessed an artifact hash.

### 26.3. Never Turn Sensitive Data Into Reversible Fingerprints

Hashing low-entropy secrets (like sensitive Boolean flags or short tokens) exposes them to guessing attacks. Only store metadata and fingerprints with clear justification and security review—never treat "hashed" as license to publish arbitrary configs.

## 27. Rollback: Code, Artifact, or Configuration?

When production errors spike after a deploy, you need to know **exactly what changed**.

| Scenario | Initial action | What to verify |
| --- | --- | --- |
| Only image changed D1 → D2 | Redeploy digest D1 if policy permits | DB/schema compatibility, feature flags |
| Only config changed P18 → P19 | Restore approved config revision P18 | Secrets/permissions/rollout behavior |
| Both image and config changed | Select known-good pair D1+P18 | Compatibility of the pair |
| Secret version changed | Rotate/restore per secret lifecycle policy | Credential validity and security incident |
| Provider/network policy changed | Platform replan/reconcile per policy | Do not casually weaken security controls |
| Data migration already ran | Simple app rollback may fail | Data, backward compatibility, restore plan |

### 27.1. A Known-Good Deployment Is a Complete Tuple

A "known-good" state may require:

~~~text
Component: booking-api
Environment: production
Artifact digest: D1
Configuration revision: P18
Release policy/approval: R40
Observed runtime revision: O40
Health evidence: H40 (with timestamp, scope)
~~~

Knowing commit C1 alone is insufficient if config changed or the database migrated.

### 27.2. Rollback Is a New Operation

Never rewrite old DeploymentIntent history to pretend the broken release never happened. Create a new operation setting desired back to an approved artifact/config and record actor, reason, approval, and observed outcome. Check current policy and compatibility, especially database schemas.

### 27.3. Hotfixes

A hotfix creates a new commit C-hotfix, build B-hotfix, artifact D-hotfix, evidence, and release decision. Never retag an old D-old as "hotfix" if bytes did not change and source does not match. Emergency paths may shorten approvals within policy bounds, never forge provenance.

## 28. Incident Response: Tracing All Changes from a Single Error

**Scenario:** production HTTP errors surge after a new deployment. The portal shows the image digest is unchanged from before, while the config revision incremented.

### 28.1. Diagnostic Steps

1. Identify component, environment, and incident onset time.
2. Read **observed digest/config revision**, not just desired.
3. Compare against the latest known-good deployment.
4. Trace release/generation/operation, GitOps commit, and approver.
5. If digest changed, trace artifact → BuildRun → source commit/tests/provenance.
6. If config changed, trace config revision → changed fields/policies/secret refs.
7. Compare desired/effective/observed states and Ready conditions.
8. Inspect dependencies/service bindings, rollout/canary traffic, and SLOs.
9. Choose rollback/mitigation based on change type—not guesswork.
10. Record audit, update runbooks, and add missing tests.

### 28.2. Quick Triage Table

| Symptom | Hypothesis to check | Evidence |
| --- | --- | --- |
| D unchanged, P changed | Config-only regression | GitOps config diff + observed config |
| D changed, P unchanged | Code/artifact regression | Commit diff + test/provenance |
| D, P unchanged, runtime fails | Infra/dependency/data change | Runtime/observability and dependency history |
| New desired D, old observed D | Rollout has not converged | CD status/conditions |
| Registry digest not found | GC, replication, permissions, or bad ref | Authoritative registry query |
| Test report points to other commit | Evidence mismatch | Report subject and BuildRun |
| Build passes, prod fails immediately | Environment config or test gaps | Staging/prod differences |
| New policy revision | Guardrails/defaults changed | Effective revision and policy audit |

### 28.3. Root Cause Is Not Automatically the Latest Commit

An incident may arise from config, data, external APIs, IAM, or secret rotation; lineage pinpoints **exactly what changed**, though it does not prove causality on its own. Telemetry, experiments, and disciplined investigation remain essential.

## 29. Common Pitfalls When Building Traceability Chains

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Displaying only image tags | Mutable tags hide actual bytes | Pin/record digests |
| Equating commit with artifact | Misses toolchains/build inputs | BuildRun + provenance |
| Treating green pipeline as Verified artifact | Registry/evidence may be missing | Verify subject digest |
| Omitting test subjects | Binds reports to wrong builds/artifacts | Subject type + ID |
| Testing source then claiming image tested | Overclaimed evidence | Record exact test scope |
| Rebuilding for production | Artifact differs from staging | Build once, promote digest |
| Baking environment config into image | Loses reuse, leaks secrets | Runtime config references |
| Logging plaintext secrets in lineage | Information leakage | Ref/version metadata, RBAC/redaction |
| Omitting GitOps config commits | Cannot debug config-only releases | ConfigurationRevision |
| Equating GitOps Merged with Running | False green | Observed runtime status |
| Not keeping old/new config revisions | Hard to roll back | Immutable revision history |
| Ignoring multiple active replicas | Reports Ready mid-rollout | Per-revision/rollout conditions |
| Missing source timestamps/freshness | Stale dashboards | lastObservedAt + Unknown |
| Webhooks self-asserting Ready | Event spoofing/false green | Verify sender and reconcile |
| Delayed events overwriting newer state | Phase regression | Generation/sequence guards |
| One version field for everything | Conflates schema/engine/config/release | Separate IDs/versions per layer |
| Storing caller-supplied lineage edges | Forged provenance | Trusted ingestion/authz |
| Not measuring coverage | Unknown how many releases lack proof | Traceability metrics |
| Rolling back by old tag | Tag moved and config differs | Known-good digest+config |
| Checking artifact only, skipping config policy | Deploys dangerous config | Release checks both D+P |
| Deleting audit trails after artifact GC | Hard incident forensics | Retention/tombstones/forensics |
| Letting everyone view production config | Exposes topology/secret refs | Scoped disclosure |
| Forcing developers across 6 tools | High friction despite stored data | Portal federated trace view |

## 30. Contract Tests and Invariants to Preserve

| Test | Expected outcome |
| --- | --- |
| Same commit produces two BuildRuns | Two run IDs and separate outputs/evidence |
| Image tag repoints to new digest | Older deployment retains resolved digest |
| CI report references C1, artifact built from C2 | Report rejected as evidence for D2 release |
| Artifact digest missing from registry | Catalog condition Missing/Unknown, never Verified |
| Provenance signer outside trust policy | Release blocked |
| SBOM subject digest mismatches | Evidence invalid, fails gate |
| Delayed CI completion event | Does not overwrite newer terminal state |
| Duplicate webhook | Does not duplicate build/artifact records |
| GitOps PR merged, CD not synced | Desired updated, observed pending |
| Rollout has 2/3 replicas on new D | Not marked complete if contract requires 3/3 |
| Same D, different config | Lineage distinguishes the two deployments |
| Config commit unchanged, secret rotated | Runtime change evidence/version recorded per policy |
| User submits <code>testsPassed=true</code> | API rejects/ignores field |
| Unauthorized caller reads prod config | API filters/denies per RBAC/ABAC |
| GitOps and IDP both attempt runtime patch | Blocked from creating dual writers |
| Quarantined artifact | New promotions/deployments blocked per policy |
| Rollback D1/P18 with incompatible DB schema | Guard or approval workflow triggered |
| Provider runtime API unavailable | Observed Unknown/Stale, no false green |
| Deployment generation 5, observed generation 4 | Target gen5 not marked Ready |
| Policy changes while desired stays same | Tracks effective revision, not just generation |
| Multi-arch image lacks arm64 evidence | Whole release profile not marked verified |
| GC requested on running artifact | Blocked by deployment reference |
| Tenant guesses another tenant's digest | Cannot read metadata/config cross-tenant |
| Read lineage from deployment back to commit | Complete edges, clear sources/timestamps |

### 30.1. Key Properties

- **Identity preservation:** canonical component/artifact IDs do not silently shift when schemas/projects rename.
- **Subject consistency:** reports/provenance always reference the exact source/build/artifact.
- **No silent evidence downgrade:** missing required evidence never becomes Passed.
- **Digest immutability:** deployments use approved content identities.
- **Config revision fidelity:** desired/effective/observed are tracked separately.
- **Authorization isolation:** viewers only see permitted scopes.
- **Idempotency:** event/API retries never duplicate links or deployment intents.
- **Audit completeness:** actor, action, time, policy revision, and outcome on critical decisions.
- **Freshness:** sources/timestamps on observations and stale warnings.
- **No false Ready:** green only when current revisions/conditions converge.

### 30.2. End-to-End Trace Test

Scaffold a component from a template, build protected commit C, verify test evidence and digest D, select config P, request release/approval, update GitOps desired state, observe CD rollout, and trace from runtime all the way back through C/B/D/P. Also test the **reverse path**: query from D to find all running environments and confirm retention protects D.

## 31. Organizing APIs and Storage: Keeping Relationships Searchable

An IDP can federate data from external sources via adapters instead of duplicating everything.

### 31.1. Choosing Where Data Lives

| Data | Authoritative source | What the catalog can store |
| --- | --- | --- |
| Source commit, branch protection | Source provider | ID + ref + verified timestamp |
| CI runs and step logs | CI engine | Native run ID, phase projection, deep link |
| Test report bytes | CI/evidence store | Report refs, subject, verification state |
| Artifact bytes/digest | Registry | Digest, repository ref, verification result |
| Provenance/signatures | Trusted attestation store/registry | Evidence refs, issuer/trust policy result |
| GitOps desired config | Git repository | Commit ID, path, config revision mapping |
| Runtime observation | CD/controller/runtime | Observed digest/config/health/time |
| Ownership | Directory/catalog governance | Stable Team ID and support route |
| Release policy decision | Policy/approval service | Decision ID, policy version, scope |

Never treat catalog projections as the sole source when live truth resides externally. Adapters must **revalidate or reconcile** when critical facts change.

### 31.2. Referential Integrity in Distributed Systems

A BuildRun may finish before the webhook delivering ArtifactRecord reaches the catalog. Do not emit a permanent "artifact does not exist" failure immediately; record <code>AwaitingArtifactEvidence</code> and reconcile. Conversely, when resource refs are deleted, keep tombstones/audits so historical releases stay traceable.

### 31.3. Pagination and Authorized Queries

Querying "all deployments using digest D" may span many pages and tenants; APIs must paginate, filter by scope, and bound results. Never dump every production environment to anyone who knows a hash.

## 32. Developer-Facing APIs and UI: Explain Instead of Just Drawing Graphs

A "Delivery Journey" page can display:

~~~text
Component: booking-api                 Owner: team-rentals
Source commit: C                       Verified protected branch
Build: build-381                       Succeeded / trusted profile
Tests: unit + contract                 Passed (subject build-381)
Artifact: digest D                     Registry object Verified
Provenance: trusted builder            Verified for digest D
Staging: D + config S18                Ready at 08:50
Production desired: D + config P19      generation 4
Production observed: D + config P18     Updating / config pending
Approval: release-42                   Approved for D + P19
Next action: view CD reconciliation
~~~

Crucially, descriptions must be *qualified*: source tests bound to B must not be labeled "image smoke-tested" without proof. Desired config P19 differing from observed P18 must stand out clearly.

### 32.1. Questions Developers Need Answered Quickly

1. Which build produced the deployed image?
2. Why is an image eligible or ineligible for production?
3. Which config source commit is currently desired?
4. Which replicas have not updated yet?
5. Did the failure originate in CI, registry, policy, CD, or runtime?
6. What was the latest known-good artifact/config?
7. Who is authorized to release, and who supports failures?
8. Where are logs/evidence without hunting across dashboards?

### 32.2. Never Turn the UI Into a Secret Vault

A delivery page can display logical secret names or permitted version metadata, yet must never offer a "Show raw production secret" button merely because the user owns the service. Secret visibility belongs under independent policy/secret manager controls.

## 33. Measuring Traceability and Software Delivery Experience

| Metric | Reference definition | Value |
| --- | --- | --- |
| **End-to-end trace coverage** | % of prod deployments traceable to source/build/artifact/config | Lineage completeness |
| **Verified artifact coverage** | % of deployments using digests with compliant provenance/evidence | Supply-chain assurance |
| **Test subject linkage rate** | % of releases with unambiguous report subjects | Evidence quality |
| **Config revision coverage** | % of runtimes with identified desired/observed config revisions | Config debuggability |
| **Lineage query latency** | Time to answer "what is running?" | UX and federation reliability |
| **Stale projection rate** | % of statuses exceeding freshness thresholds | Portal reliability |
| **False Ready incidents** | Count of portal Ready reports for wrong revisions | Conclusion accuracy |
| **Time to identify change** | Incident detection to pinpointing changed D/P | Incident response speed |
| **Time to verified artifact** | Build request to D holding valid evidence | Delivery speed |
| **Time to deployment Ready** | Approved intent to Ready revision | CD efficiency |
| **Rollback success/latency** | Restoring known-good D+P within policy | Recovery readiness |
| **Manual correlation steps** | Manual tool switches/ID lookups required | Developer friction |
| **Support tickets per 100 releases** | Platform assistance requests | Self-service quality |
| **Developer satisfaction** | Feedback after releasing/debugging | Product value |

### 33.1. Metric Segmentation

Segment by build profile, environment, service criticality, CI/CD backend, and change type (code-only, config-only, both). Never compare time-to-Ready for approval-gated production against staging sandboxes without context.

### 33.2. Metrics Must Not Create Perverse Incentives

Achieving 100% coverage where every test report merely references "booking service" proves nothing about the actual artifact. Metric definitions must require **valid subjects, freshness, and authoritative sources**, not just arbitrary links.

## 34. Practice Scenario: Code and Config Update for booking-api

**Context:** <code>booking-api</code> owned by <code>team-rentals</code>. CI uses the standard pipeline, registry holds OCI images, GitOps manages production deployments. Code change C2 builds into D2 after unit and contract tests. Simultaneously, operations updates runtime timeouts from config P18 to P19. Production currently runs D1+P18; staging already tested D2 with config S19.

### 34.1. Scenario Data

| Object | Example ID | State |
| --- | --- | --- |
| Source | C2 | Merged to protected branch |
| BuildRun | B2 | Succeeded |
| Test report | T2 | Unit/contract Passed, subject B2 |
| Artifact | D2 | Registry digest Verified |
| Provenance | V2 | Trusted builder, subject D2 |
| Release | R2 | Production eligible, approval covers D2+P19 |
| Config revision | P19 | GitOps PR approved/merged |
| Desired deployment | gen4 | D2+P19 |
| Observed deployment | gen3 | D1+P18, 3/3 ready |
| CD operation | O4 | Progressing |

### 34.2. Task A — Lineage Model

1. Diagram Source C2 → Build B2 → Test T2/Provenance V2 → Artifact D2 → Release R2 → Deployment gen4.
2. Connect config P19 and the GitOps commit to deployment gen4.
3. Assign the source of truth for each node/edge.
4. Distinguish stable component ID, BuildRun ID, artifact digest, and deployment generation.
5. Design the reverse query "Which environments use D2?" with authorization.
6. Explain why test T2 with subject B2 does not prove integration tests ran on D2 in production.

### 34.3. Task B — Conditions and Live State

1. Write portal status for production when desired is D2+P19 and observed is D1+P18.
2. Define <code>DesiredRevisionApplied</code>, <code>ArtifactVerified</code>, <code>ConfigApplied</code>, and <code>RolloutReady</code>.
3. Handle a CD webhook claiming success while 1 replica still runs D1.
4. Prevent status regression if an old gen3 event arrives after a gen4 event.
5. When the GitOps API is unreachable, should status return Unknown or False, and why?
6. If a secret rotates without changing the config Git commit, what extra evidence must lineage capture?

### 34.4. Task C — Policy and Rollback

1. Design a release gate for D2+P19 covering artifact, provenance, test subject, config policy, and approval.
2. Write the error response when T2 references the wrong source commit.
3. Describe how to prevent mutable-tag deployments after policy approves a digest.
4. Suppose production errors spike post-rollout; describe how to separate code regression from config regression.
5. Propose rolling back to D1+P18 including data/schema/secret/permission checks.
6. Write three negative tests for authorization and tampered lineage.

### 34.5. Task D — Measurement

Select at least five metrics demonstrating:

- Whether the runtime-to-source trace chain is complete.
- Whether test evidence binds to the exact subject.
- Whether desired/observed config converges and stays fresh.
- How quickly incidents are attributed to code vs config.
- Whether developers answer "what is running?" without switching across tools.

### 34.6. Reference Answers

**Lineage:** C2 identifies source; B2 captures profile/CI run; T2 carries subject B2; V2 attests source/builder for subject D2; ArtifactRecord holds registry digest D2; R2 records policy/approval; Deployment gen4 links D2 and P19. Every edge carries an authoritative source.

**Production status:** still serving D1+P18; **not Ready for gen4** even though the older workload is healthy. Display "Updating: desired D2+P19, observed D1+P18; CD Progressing."

**Conditions:** artifact D2 Verified can be True while ConfigApplied/DesiredRevisionApplied/rollout are False/Unknown. Aggregate Ready only when all mandatory conditions pass for the active generation/effective revision.

**Tampered evidence:** mismatched test subject or untrusted provenance signer → release Blocked with reason and next action; disallow client tampering.

**Rollback:** a new operation targeting known-good D1+P18 (if compliant with current policy), verifying DB migration/secret compatibility, then observing runtime—not merely swapping tags.

**Metrics:** end-to-end trace coverage, valid subject linkage, config revision coverage, false Ready incidents, and time to identify change.

## 35. Self-Check Questions

**Question 1.** Is commit C enough to identify the deployed image?  
**Answer:** No. You need build run, inputs/profile, and artifact digest.

**Question 2.** Do two builds of the same commit always yield the same digest?  
**Answer:** No. Toolchains, base images, architectures, dependencies, and other inputs can vary bytes.

**Question 3.** Do unit tests run on checkout C mean image D is smoke-tested?  
**Answer:** No. State exact test subjects and how evidence links to D.

**Question 4.** Is an image tag like <code>production</code> an immutable identity?  
**Answer:** No. Resolve and store digests and audit tag history.

**Question 5.** Does running the same digest in staging and production mean configs are identical?  
**Answer:** No. Runtime configs, secret refs, IAM, data, and feature flags typically differ.

**Question 6.** Does a merged GitOps PR mean runtime is already executing the new digest?  
**Answer:** No. Wait for CD reconciliation and observed runtime status.

**Question 7.** Can a Running deployment simultaneously hold both D1 and D2?  
**Answer:** Yes, during rolling updates. Track rollout conditions and replica/traffic distribution.

**Question 8.** Is a signed artifact automatically production-eligible?  
**Answer:** No. The verifier must check identity, subject digest, policy, and other gates.

**Question 9.** Does an SBOM prove an image is completely secure?  
**Answer:** No. It aids component analysis without eliminating risk.

**Question 10.** Does changing D1+P18 to D1+P19 require release/change tracking?  
**Answer:** Yes. Config-only changes can alter behavior without changing images.

**Question 11.** Should plaintext production secrets be stored in provenance for deployment reproducibility?  
**Answer:** No. Store permitted ref/version metadata and manage secrets separately.

**Question 12.** Does an unchanged Git config commit prove runtime secrets have not rotated?  
**Answer:** No. Secret rotations and dynamic flags have separate lifecycles.

**Question 13.** A test report says <code>Passed</code> for a different subject than the release artifact; can it be used?  
**Answer:** No, unless policy and verifiable evidence establish equivalence.

**Question 14.** Does BuildSucceeded equal ProductionReady?  
**Answer:** No. Registry, release eligibility, config/deployment, and runtime remain.

**Question 15.** When observed generation is below desired generation, can the new target be marked Ready?  
**Answer:** No. Evidence may belong to the old version.

**Question 16.** Policy revision changed while desired generation stayed constant; is comparing generation enough?  
**Answer:** No. Track effective revisions and observed policy compliance.

**Question 17.** Does a timeout reading runtime state mean the workload Failed?  
**Answer:** No. Report Unknown/Stale and retry/reconcile.

**Question 18.** Does rollback mean editing the old release record to mark it successful?  
**Answer:** No. Create a new operation toward a known-good artifact/config while preserving history.

**Question 19.** Does knowing another team's digest grant access to their production config?  
**Answer:** No. Metadata, artifact pulls, and config visibility have separate permissions.

**Question 20.** Can a lineage graph prove root cause on its own?  
**Answer:** No. It highlights what changed and supporting evidence; telemetry and investigation are still needed.

## 36. Traceability Implementation Checklist for the IDP

- [ ] Components/services/repositories carry canonical IDs and owner/support routes.
- [ ] Source revisions record full commit IDs and source trust context.
- [ ] BuildRuns record native CI run IDs, profiles/toolchains, and required build inputs.
- [ ] TestReports explicitly capture subject type/ID rather than vaguely referencing service names.
- [ ] ArtifactRecords retain registry digests and verify live object existence.
- [ ] Provenance/SBOM/signature/test evidence bind to exact artifact subjects.
- [ ] ReleaseRecords capture policy versions, approvals, and scope/environment classes.
- [ ] DeploymentIntents pin digests instead of mutable tags.
- [ ] ConfigurationRevisions store versioned GitOps/values/policy/feature refs.
- [ ] Secret values never appear in images, Git, logs, or lineage—only safe metadata.
- [ ] Desired/effective/observed config and artifact states are modeled separately.
- [ ] CD/runtime provide observed digests, conditions, and accurate timestamps.
- [ ] Rolling updates/partial rollouts are never prematurely reported Ready.
- [ ] No dual writers compete over the same deployment field/environment.
- [ ] Webhooks are authenticated, handle duplicates/out-of-order delivery, and pair with reconciliation.
- [ ] All critical edges store sources/provenance rather than caller-supplied claims.
- [ ] Forward/reverse queries support pagination and tenant-aware authorization.
- [ ] Artifact retention protects active deployment and rollback references.
- [ ] Runbooks separate code/config/infra changes and track known-good D+P tuples.
- [ ] Contract/E2E tests cover evidence mismatches, stale statuses, rollbacks, and permissions.
- [ ] Delivery dashboards show links, sources, and lastObservedAt without false greens.
- [ ] Metrics measure trace coverage, valid evidence, config revisions, and time to diagnosis.
- [ ] Expert content QA is a separate step after STEP 4, never equated with file write success.

## 37. Summary

**Linking commits, test results, artifacts, and deployment configuration** means building an **end-to-end evidence chain across software delivery**, not just pasting URLs into a service catalog. Source commits identify code; BuildRuns and profiles identify how it was built; TestReports specify *which subject* was tested; immutable artifact digests identify bytes; release records capture policies and approvals; configuration revisions express environment parameters; and CD/runtime confirm **what** digest and config are actually running.

The chain must uphold **canonical IDs, provenance, immutable references, scoped authorization, clear sources of truth, and freshness**. A verified artifact can still fail under bad configuration; a merged GitOps PR may remain unreconciled; identical commits do not guarantee identical images; and an old revision's Ready status never proves a new revision deployed. Keeping these distinctions prevents false greens and enables rollbacks to a verified **artifact + configuration** pair.
