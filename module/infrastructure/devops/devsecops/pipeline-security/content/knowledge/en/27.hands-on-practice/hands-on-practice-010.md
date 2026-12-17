# Building a Single-Build, Digest-Verified, Stage-by-Stage Promotion Flow

A secure release process must prove that the package running in production is the exact package built by a trusted builder, verified, and approved. Rebuilding in staging or production, relying on mutable tags, or comparing only version names breaks the chain of evidence. A sound release pipeline builds the artifact once, identifies it by digest, gathers provenance/SBOM/scan evidence, verifies signatures and policy, and promotes that exact artifact across registries or environments without altering its contents.

This hands-on lab constructs a sample CI/CD flow for a container image. Learners build a candidate from a pinned source revision, record its digest, generate SBOM and provenance, run vulnerability scans, sign and verify the artifact, and then promote the identical digest through staging and production. At every stage, the pipeline verifies that subject digest, approval, policy, and target still match. If a registry copy changes the digest, evidence no longer binds to the same subject and the flow must halt for re-evaluation.

This lesson applies across the entire CI/CD pipeline security scope: source and workflow definitions, runners, dependencies, secrets, artifact registries, signing/provenance, security gates, and deployments. The goal is not merely getting a build command to exit zero; the goal is creating an auditable chain of evidence, scoping per-job permissions, and ensuring no package deploys if identity, digest, or security decisions are invalid.

## Lab Objectives

After completing this lab, learners can:

- Design pipelines across build, inspect, scan, attest, verify, promote, and deploy stages.
- Pin source revisions, workflow revisions, dependencies, and base images per policy.
- Build a candidate artifact once and record its immutable digest.
- Generate SBOMs and provenance referencing the exact subject digest.
- Run security scans and enforce results per policy.
- Sign and verify artifacts using authorized builder identities.
- Promote the exact artifact across candidate, staging, and release registries.
- Compare digests at origin, destination, and runtime.
- Separate permissions and machine identities per job.
- Halt pipelines when evidence is missing, stale, revoked, or mismatched.
- Retain release records sufficient to audit and reconstruct decisions.

## 1. Lab Scenario and Architecture

### Scenario

A team develops `service-a`. They need to build an image for a specific commit, inspect dependencies and vulnerabilities, prove which builder created the image, and deploy that identical image to staging and production.

Desired flow:

1. Source control identifies the commit and workflow revision.
2. The build job runs on an appropriate runner and writes strictly to the candidate repository.
3. The registry returns the pushed image's digest.
4. SBOM, provenance, and scan reports bind to that digest.
5. The signing/verification service checks builder identity and evidence.
6. The security gate issues a decision for that exact digest.
7. Release approvers approve digest, config, and environment scope if required by policy.
8. The promotion service copies the image and required referrers/evidence to the next registry.
9. The destination digest is compared against the candidate digest.
10. The deployment controller deploys by digest rather than mutable tags.
11. Runtime inventory confirms the running image digest.
12. Audit records link source, build, evidence, approval, promotion, and deployment.

### Flow Diagram

~~~mermaid
flowchart TD
    A["Source commit + workflow revision"] --> B["Build job / trusted runner"]
    B --> C["Candidate image + digest"]
    C --> D["SBOM + provenance"]
    C --> E["Vulnerability scan"]
    D --> F["Signature and provenance verification"]
    E --> G["Security gate"]
    F --> G
    G --> H{"Gate passed?"}
    H -- "No" --> X["Block and record evidence"]
    H -- "Yes" --> I["Approval bound to digest and scope"]
    I --> J["Promote same OCI package"]
    J --> K["Compare destination digest"]
    K --> L{"Digest unchanged?"}
    L -- "No" --> X
    L -- "Yes" --> M["Deploy by digest to staging"]
    M --> N["Verify staging runtime"]
    N --> O["Production approval / policy"]
    O --> P["Deploy same digest to production"]
    P --> Q["Verify production runtime + audit"]
~~~

### Lab Components

| Component | Role | Least Privilege |
|---|---|---|
| Source repository | Stores code and workflows | Build job reads only selected revision |
| CI orchestrator | Coordinates jobs and stores results | Per-job tokens; no shared credentials |
| Build runner | Builds candidate images | Push candidate only; no production deploy |
| Candidate registry | Stores built images | Build identity writes only to candidate namespace |
| Scanner | Inspects artifacts | Read digest, write reports |
| SBOM/provenance producer | Generates origin metadata | Write evidence bound to subject digest |
| Signing/verifier | Signs and verifies | Signing authority separated from build scripts |
| Approval service | Records decisions | Holds no deployment apply permissions |
| Promotion service | Moves artifacts | Read candidate, write release namespace |
| Deployment controller | Deploys images | Apply exact digest and resource scope |
| Audit store | Stores events | Append-only; executors cannot delete |

### Assumptions and Limits

Illustrative commands use OCI container images and common tools such as Docker Buildx, Syft, Grype, Cosign, Crane, and kubectl. Equivalent tools may be substituted if control conditions remain intact. Tool and action versions must be pinned to the organization's baseline.

Practice against sandbox registries, clusters, and clouds. Never use production credentials or real data. Values like `example.invalid`, registry names, and identities here are placeholders. Replace them with lab-assigned test endpoints and identities; never embed secret values in source, command history, or Markdown.

## 2. Environment Setup

### Tools and Access

Required:

- Git client to fetch source revisions.
- Docker Buildx or equivalent builder.
- Sandbox OCI registry with candidate and release namespaces.
- Syft or equivalent SBOM generator.
- Grype/Trivy or organization-approved scanner.
- Cosign or equivalent signer/verifier.
- Crane or registry-native promotion tool.
- `kubectl` and a sandbox cluster with test staging/production namespaces.
- `jq` to parse build metadata.
- CI workload identity/OIDC or short-lived lab-issued credentials.

Verify tool versions before starting:

~~~bash
git --version
docker buildx version
syft version
grype version
cosign version
crane version
kubectl version --client
jq --version
~~~

If a tool is missing, install from trusted sources and pin its version. Never download arbitrary binaries at job runtime.

### Environment Variables

Set non-secret variables:

~~~bash
export SOURCE_REPO="https://example.invalid/org/service-a.git"
export SOURCE_REV="REPLACE_WITH_APPROVED_COMMIT"
export CANDIDATE_IMAGE="registry.example.invalid/candidate/service-a"
export RELEASE_IMAGE="registry.example.invalid/release/service-a"
export CANDIDATE_TAG="lab-run-001"
export RELEASE_TAG="1.0.0-lab"
export EXPECTED_BUILDER="https://ci.example.invalid/builders/trusted-release"
export OIDC_ISSUER="https://issuer.example.invalid"
export EXPECTED_IDENTITY="https://ci.example.invalid/org/service-a/workflows/release.yml@refs/heads/main"
export STAGING_NAMESPACE="service-a-staging"
export PRODUCTION_NAMESPACE="service-a-production"
~~~

Check mandatory variables and verify the source revision exists:

~~~bash
test -n "$SOURCE_REV"
test -n "$CANDIDATE_IMAGE"
test -n "$RELEASE_IMAGE"
git ls-remote "$SOURCE_REPO" "$SOURCE_REV"
~~~

In a real lab, clone the repository and check out the exact commit:

~~~bash
git clone "$SOURCE_REPO" service-a
cd service-a
git checkout --detach "$SOURCE_REV"
test "$(git rev-parse HEAD)" = "$SOURCE_REV"
~~~

If `SOURCE_REV` is an abbreviated SHA, resolve it to the full commit SHA prior to building. Save the full SHA in the release record. Never build from a moving branch and record the branch name as if it were an immutable source identity.

### Check Repository State

~~~bash
git status --short
git rev-parse HEAD
git show -s --format='%H%n%an%n%aI%n%s' HEAD
~~~

The working tree must be clean, or all changes must be committed and reviewed first. Never include unreviewed local files in the build context. Inspect `.dockerignore` to avoid copying secrets, credential files, sensitive test fixtures, or unneeded directories into the image.

## 3. Defining Trust Boundaries and Per-Job Permissions

### Job Separation

| Job | Input | Output | Identity |
|---|---|---|---|
| Source validation | Commit/workflow revision | Source validation record | SCM read-only |
| Build | Source and pinned materials | Candidate image/digest | Candidate publisher |
| SBOM/provenance | Digest and build metadata | SBOM/attestation | Evidence writer |
| Scan | Digest | Scan report/decision | Scanner reader |
| Sign/verify | Digest and trusted evidence | Signature/verification result | Signing service |
| Approval | Digest, config, risk summary | Approval record | Authorized approver |
| Promotion | Approved digest | Release repository object | Promotion identity |
| Deploy staging | Approved digest/config | Staging deployment | Staging deploy identity |
| Deploy production | Approved digest/config/approval | Production deployment | Production deploy identity |
| Audit | Events from all stages | Immutable release record | Audit writer |

No single job should hold all pipeline permissions. Build identities need no production access; scanners need no permission to modify artifacts; approvers need no deploy credentials; deploy identities need no permissions to write registries or alter policies.

### Per-Job Permissions

Apply these principles:

- Read-only by default.
- Only the build job can push candidates.
- Only the signing service can exercise signing authority.
- Only the promotion service can write to the release namespace.
- Only deployment identities can apply resources in their designated namespaces.
- Tokens carry explicit audiences, scopes, and TTLs.
- Never share credentials via artifacts, caches, or workspaces.
- Never let untrusted pull requests receive secrets or release identities.
- Required policies are enforced outside workflows editable by proposers.

### Approvals Do Not Replace Enforcement

A workflow may show a manual approval step, yet the deployment API must still verify the approval payload, digest, scope, and expiry. If users can call the API or GitOps controller via another path bypassing the gate, the approval step is purely cosmetic.

## 4. Building the Candidate Once

### Build from Pinned Source Revision

Assign a unique candidate tag per run, while using the digest as the real identifier:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=max \
  --sbom=true \
  --push \
  --metadata-file build-metadata.json \
  --tag "$CANDIDATE_IMAGE:$CANDIDATE_TAG" \
  .
~~~

This command instructs the builder to generate provenance/SBOM metadata per Buildx capabilities and push the image to the candidate registry. In organizational environments, verify the builder in use is managed and metadata is produced by a trusted control plane.

Read the digest returned by the builder:

~~~bash
DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
test -n "$DIGEST"
case "$DIGEST" in
  sha256:*) ;;
  *) echo "Invalid image digest"; exit 1 ;;
esac
printf 'Candidate subject: %s@%s\n' "$CANDIDATE_IMAGE" "$DIGEST"
~~~

Never infer digests from tags or by rebuilding the image in a later job. Digests must come from the builder's push output or the authoritative registry.

### Verify the Registry Returns the Identical Digest

~~~bash
REGISTRY_DIGEST="$(crane digest "$CANDIDATE_IMAGE:$CANDIDATE_TAG")"
test "$REGISTRY_DIGEST" = "$DIGEST"
~~~

If digests mismatch, stop. Inspect registry responses, tag movement, multi-platform indexes, and builder outputs. Never pick one value arbitrarily and proceed.

### Record the Build Record

Release records require at minimum:

- Repository and full source commit.
- Workflow/reusable workflow revision.
- Builder identity and runner image digest.
- Build invocation ID.
- Output-affecting build parameters.
- Dependency/base image materials and digests.
- Candidate image reference and digest.
- Start/finish timestamps.
- Build metadata/provenance reference.

Never log credentials or secret-bearing environment variables. Build records should be stored outside the runner workspace with immutable references.

## 5. Generating SBOMs and Inspecting Dependencies

### Generate SBOM from the Exact Digest

~~~bash
syft "$CANDIDATE_IMAGE@$DIGEST" \
  -o spdx-json=sbom.spdx.json
~~~

Verify file non-emptiness and record its checksum:

~~~bash
test -s sbom.spdx.json
sha256sum sbom.spdx.json
~~~

The SBOM must describe the built artifact, not merely the source tree. For multi-platform images, check whether policy requires SBOMs for the manifest index, each platform manifest, or both. Never assume a single platform's SBOM covers all platforms.

### Check SBOM Quality

Verify:

- The SBOM includes the subject/image digest.
- Components include versions and package identifiers where possible.
- Base image and direct/transitive dependencies are identified.
- No secrets or unnecessary internal data appear.
- Tool version and format version are recorded.
- Report links to the build invocation.

If the SBOM omits critical components or cannot bind to the digest, treat evidence as incomplete. Never mark pass merely because a JSON file exists.

### Attach SBOM as Evidence

SBOMs may reside in an evidence store or attach to the registry via an organizationally approved artifact attestation mechanism. Either way, the release record must hold the SBOM digest and a reference to the subject image.

Never edit an SBOM after generation while keeping the old checksum. If normalization/transformation is required, store the new output, tool/version, and relationship to the original.

## 6. Running Vulnerability Scans and Security Gates

### Scan by Digest

~~~bash
grype "$CANDIDATE_IMAGE@$DIGEST" \
  --output json \
  --file vulnerability-report.json \
  --fail-on high
~~~

The `--fail-on` flag is illustrative. Actual thresholds must come from policy modules and risk classifications. Scanners must have clear database/feed versions and completion statuses.

Verify the report:

~~~bash
test -s vulnerability-report.json
sha256sum vulnerability-report.json
~~~

Record:

- Subject digest.
- Scanner/tool version.
- Vulnerability database version/timestamp.
- Severity threshold.
- Finding IDs and package references.
- Exception/waiver IDs if applicable.
- Exit status and policy decision.
- Scan start/end timestamps.

### Distinguish Scan Failure from Scanner Unavailability

Separate these statuses:

- `PASS`: scan completed with zero policy violations.
- `FAIL`: findings exceed threshold or violate policy.
- `ERROR`: scanner failed to execute or report invalid.
- `UNKNOWN`: unable to verify subject/evidence.
- `WAIVED`: valid exception only, matching subject/scope and unexpired.

Never turn `ERROR` or `UNKNOWN` into `PASS`. If the scanner service is unavailable, keep the pipeline blocked/pending per policy; never skip scanning to protect release schedules.

### Gate Decision

The gate evaluates holistically:

- Valid SBOM bound to exact digest.
- Completed scan with fresh evidence.
- Findings within threshold or valid waivers.
- Provenance and builder identity satisfy policy.
- Valid signatures.
- Artifact not quarantined/revoked.
- Current policy version enforced.
- Other required checks completed.

Gate decisions must bind to digest and store reason codes. Never record only `passed=true`.

## 7. Generating and Verifying Provenance

### What Does Provenance Prove?

Provenance describes relationships among artifact, source, builder, materials, and execution. It lets verifiers evaluate:

- Which builder created the artifact.
- Which source revision was used.
- Which dependencies/base images resolved.
- Which build parameters took effect.
- Which invocation produced the output.
- Build timestamp and environment.
- Which subject digest was produced.

Self-asserted provenance from arbitrary jobs is untrustworthy if that job could alter builder and source claims. Prefer provenance produced by a managed builder/control plane or signed by an identity trusted by the verifier.

### Abbreviated Provenance Structure Example

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/candidate/service-a",
      "digest": {
        "sha256": "REPLACE_WITH_IMAGE_DIGEST_HEX"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.invalid/buildtypes/container/v1",
      "externalParameters": {
        "repository": "org/service-a",
        "sourceRevision": "FULL_COMMIT_SHA"
      },
      "internalParameters": {},
      "resolvedDependencies": [
        {
          "uri": "git+https://example.invalid/org/service-a",
          "digest": {
            "gitCommit": "FULL_COMMIT_SHA"
          }
        },
        {
          "uri": "oci://registry.example.invalid/base/runtime",
          "digest": {
            "sha256": "BASE_IMAGE_DIGEST_HEX"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.invalid/builders/trusted-release"
      },
      "metadata": {
        "invocationId": "CI_RUN_ID",
        "startedOn": "2026-12-14T10:00:00Z",
        "finishedOn": "2026-12-14T10:05:00Z"
      },
      "byproducts": []
    }
  }
}
~~~

This is an abbreviated educational structure, not valid provenance until placeholders are populated with real data and schemas validated. In the lab, fetch provenance from the builder or generate with approved tooling; never hand-fill claims merely to pass gates.

### Verify Subject and Builder

Verifiers must check:

- Subject digest equals `$DIGEST`.
- Builder ID belongs to the allowlist.
- Source repository and commit match the request.
- Workflow revision and invocation ID are valid.
- Materials/base images include digests.
- Build parameters conform to policy.
- Provenance signature/attestation chain is valid.
- Attestation is unrevoked and satisfies policy.

If provenance cites the right tag but wrong digest, reject. If builder identity differs from expected builder, reject or escalate per policy; never trust implicitly merely because the artifact sits in an internal registry.

## 8. Signing Artifacts and Verifying Signatures

### Sign by Digest

Using Cosign keyless/OIDC in the lab:

~~~bash
cosign sign --yes "$CANDIDATE_IMAGE@$DIGEST"
~~~

The signing identity must come from the workload identity granted to the signing job/service. Never store long-lived private keys in repositories or runners. If using key-based signing, protect keys in KMS/HSM and restrict signing privileges by policy.

### Verify Signatures

~~~bash
cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$CANDIDATE_IMAGE@$DIGEST"
~~~

Replace identity/issuer with real lab values. Never use overly broad patterns like any repository or any branch when releases are permitted only from specific workflows/refs.

### Verify Attestations

~~~bash
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$CANDIDATE_IMAGE@$DIGEST"
~~~

After verifying, inspect predicate contents: subject, builder, source revision, workflow, and materials. A valid signature proves only that an identity signed data; policy must still decide whether that identity is authorized to sign that artifact class.

### Separate Build and Signing Authority

Build jobs create images without direct access to signing keys. The signing service receives digest and evidence, checks policy, and signs only then. This limits compromised build code from arbitrarily signing artifacts.

## 9. Creating Release Candidate Records and Approvals

### Release Record

Create an immutable record linking:

~~~yaml
release_candidate:
  service: "service-a"
  source:
    repository: "org/service-a"
    revision: "FULL_COMMIT_SHA"
    workflow_revision: "WORKFLOW_COMMIT_SHA"
  builder:
    identity: "TRUSTED_BUILDER_ID"
    invocation_id: "CI_RUN_ID"
    runner_image_digest: "sha256:..."
  artifact:
    reference: "registry.example.invalid/candidate/service-a"
    tag: "lab-run-001"
    digest: "sha256:..."
  evidence:
    sbom_digest: "sha256:..."
    provenance_ref: "evidence://provenance/..."
    scan_report_digest: "sha256:..."
    signature_ref: "registry-referrer-or-signature-id"
  gate:
    policy_id: "container-release-baseline"
    policy_version: "POLICY_VERSION"
    decision: "PASS"
    evaluated_at: "2026-12-14T10:10:00Z"
  approval:
    request_id: "CHANGE_OR_RELEASE_REQUEST"
    payload_digest: "sha256:..."
    expires_at: "2026-12-14T12:00:00Z"
~~~

Illustrative templates do not constitute real approvals. Approval services must verify principal, authority, payload digest, expiry, and scope.

### Bind Approvals to the Exact Subject

Approvals should bind to:

- Artifact digest.
- Source commit and workflow revision.
- Provenance/SBOM/scan evidence references.
- Deployment config/manifest digest.
- Environment and resource scope.
- Policy version.
- Change window and expiry.
- Required approver authority.

If any input material changes, the pipeline must revalidate or require fresh approval. Never approve a mutable tag and allow the tag to move afterward.

## 10. Promoting the Exact Package Across Registries

### Distinguish Build from Promotion

Promotion moves verified artifacts from one repository/stage to another. Promotion should never rebuild from source. If staging and production hold different artifacts due to rebuilds, they are no longer the same subject and require fresh evidence flows.

### Copy by Digest

Example using Crane to copy an image manifest:

~~~bash
crane copy \
  "$CANDIDATE_IMAGE@$DIGEST" \
  "$RELEASE_IMAGE:$RELEASE_TAG"
~~~

This illustrates copying the image. Signatures, attestations, and OCI referrers may be stored separately depending on registry/tooling. Use organization-approved promotion mechanisms that preserve or transfer all referrers/evidence. Never assume copying an image automatically carries all signatures/attestations.

### Verify Destination Digest

~~~bash
DEST_DIGEST="$(crane digest "$RELEASE_IMAGE:$RELEASE_TAG")"
printf 'source=%s\ndestination=%s\n' "$DIGEST" "$DEST_DIGEST"
test "$DEST_DIGEST" = "$DIGEST"
~~~

If digests differ:

- Halt promotion.
- Never alter the approval record to match the new digest.
- Investigate media-type conversion, manifest indexes, compression, or registry rewrites.
- Determine whether the new output is functionally equivalent or changed subject.
- If a new subject was created, re-run scan/provenance/signature/approval per policy.

Never ignore mismatches simply because image versions or tags match.

### Verify Evidence at Destination

Post-promotion:

- Verify signatures at the destination reference and digest.
- Verify provenance subjects.
- Check SBOM/scan report references.
- Verify destination ACLs and immutability.
- Confirm zero overwrites occurred.
- Record promotion identity, source/destination digests, and operation ID.

If registries require re-signing due to trust domain boundaries, record the new signer, policy, source signature, and unchanged digest. Re-signing must never mask content modifications.

## 11. Promoting Artifacts Through Staging

### Digest-Pinned Deployment Manifest

Abbreviated manifest example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
  namespace: service-a-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: service-a
  template:
    metadata:
      labels:
        app: service-a
    spec:
      containers:
        - name: service-a
          image: registry.example.invalid/release/service-a@sha256:REPLACE_WITH_DIGEST_HEX
          imagePullPolicy: IfNotPresent
~~~

Substitute the verified digest. Never use `latest`, `stable`, or mutable release tags in production manifests. If manifests render via Helm/Kustomize, retain source values, chart/overlay revisions, and rendered manifest digests.

### Validate and Deploy to Staging

~~~bash
kubectl diff -f staging-manifest.yaml
kubectl apply --dry-run=server -f staging-manifest.yaml
kubectl apply -f staging-manifest.yaml
~~~

In real CI, only the deployment identity holds permission to apply to the staging namespace. Admission controllers should verify signatures/provenance and policy rather than blindly trusting prior pipeline steps.

### Verify Staging Runtime

~~~bash
kubectl rollout status deployment/service-a \
  --namespace "$STAGING_NAMESPACE" \
  --timeout=180s

kubectl get pods \
  --namespace "$STAGING_NAMESPACE" \
  -l app=service-a \
  -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'
~~~

Reconcile digests in `imageID` against the approved value. If runtimes emit alternate formats, normalize via a tested adapter rather than comparing prefix strings or tags.

Also check:

- Pods/replicas are ready.
- Deployment revision matches.
- No image pull fallbacks occurred.
- Admission events show policy pass.
- Runtime image digests match the approved digest.
- Smoke tests/health checks pass.
- Deployment record includes execution ID.

If runtime digests differ, halt further promotion and investigate. Never advance to production solely because staging health checks passed.

## 12. Promoting from Staging to Production

### Pre-Production Conditions

Re-verify:

- Candidate/release digest remains the approved value.
- Signatures and provenance remain valid.
- SBOM and scan evidence remain fresh.
- No new findings or quarantines/revocations appeared.
- Staging actually ran the exact digest.
- Smoke/acceptance tests passed.
- Deployment config digest has not changed.
- Production approval remains valid.
- Target/account/namespace fall within scope.
- Change window has not expired.
- Production deploy identity holds least privilege.

Never reuse staging approvals as production approvals unless original policy and payloads explicitly covered both environments.

### Production Manifest

The production manifest must specify the identical digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
  namespace: service-a-production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-a
  template:
    metadata:
      labels:
        app: service-a
    spec:
      containers:
        - name: service-a
          image: registry.example.invalid/release/service-a@sha256:REPLACE_WITH_DIGEST_HEX
          imagePullPolicy: IfNotPresent
~~~

Differences in replicas, resource limits, configs, or environment variables may be valid, provided they are governed by separate deployment configurations and approval scopes. The artifact digest itself must stay identical.

### Deploy and Verify Production

~~~bash
kubectl diff -f production-manifest.yaml
kubectl apply --dry-run=server -f production-manifest.yaml
kubectl apply -f production-manifest.yaml

kubectl rollout status deployment/service-a \
  --namespace "$PRODUCTION_NAMESPACE" \
  --timeout=300s

kubectl get pods \
  --namespace "$PRODUCTION_NAMESPACE" \
  -l app=service-a \
  -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'
~~~

Execute using an approved deployment service/identity, never a personal admin account. Compare runtime image IDs against the release digest. Record health, rollout, admission, and runtime inventory results.

## 13. Designing Multi-Stage Workflows

### Logical Pipeline

~~~yaml
name: build-verify-promote

on:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  build:
    permissions:
      contents: read
      packages: write
      id-token: write
    outputs:
      image_digest: BUILD_JOB_DIGEST_OUTPUT
    steps:
      - name: Checkout reviewed source
        # Use the organization's approved immutable action reference.
        run: echo "Checkout exact source revision"

      - name: Build candidate once
        run: echo "Build and publish candidate; export digest"

  evidence:
    needs: build
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Generate SBOM and provenance
        run: echo "Generate evidence for build digest"

      - name: Scan exact digest
        run: echo "Scan candidate digest and enforce policy"

      - name: Sign after policy validation
        run: echo "Request signing service for verified digest"

  promote:
    needs: [build, evidence]
    permissions:
      id-token: write
    environment: release
    steps:
      - name: Verify approval and promote
        run: echo "Promote exact digest; verify destination digest"

  deploy_staging:
    needs: promote
    permissions:
      id-token: write
    environment: staging
    steps:
      - name: Deploy by digest
        run: echo "Deploy approved digest and verify runtime"

  deploy_production:
    needs: deploy_staging
    permissions:
      id-token: write
    environment: production
    steps:
      - name: Revalidate and deploy
        run: echo "Revalidate approval, evidence, scope and digest"
~~~

This is an illustrative workflow blueprint, not a runnable configuration as-is. Replace placeholders with approved actions/commands, pin actions by full commit SHA, use verified outputs, and configure environment protections externally. Never grant production deploy privileges to a job solely because the workflow declares an environment.

### Notes on Outputs and Cross-Job Artifacts

- Digests must pass via format-validated outputs.
- Evidence references must point to immutable records.
- Never pass secrets via job outputs or artifacts.
- Downstream jobs must verify prior job outputs rather than trusting workspace files.
- Runners may differ across jobs; do not rely on shared filesystems.
- Approvals and revocations are re-read from authoritative sources at execution time.
- Workflow revisions bind into provenance and release records.

### Pinning Actions and Reusable Workflows

Actions and reusable workflows must be pinned to organization-approved immutable references. Review action updates like source code because actions can read tokens, secrets, and workspaces. Record reusable workflow version/revision and owner in provenance.

## 14. Automating End-to-End Digest Verification

### A Single Subject Digest

Construct `IMAGE_REF` from candidate reference and digest:

~~~bash
IMAGE_REF="$CANDIDATE_IMAGE@$DIGEST"
printf '%s\n' "$IMAGE_REF"
~~~

Use the identical subject for:

- SBOM.
- Vulnerability scan.
- Provenance.
- Signature.
- Gate decision.
- Approval payload.
- Promotion source.
- Deployment manifest.
- Runtime verification.

For multi-platform images, capture both the index digest and individual platform manifest digests. Policies must specify which subject gets approved and which runtime digests to compare.

### Verifying Bindings

A validator must confirm:

- Digest format is valid.
- Artifact exists in the registry.
- Provenance subject matches digest.
- SBOM subject matches digest.
- Scan report subject matches digest.
- Signature subject matches digest.
- Approval payload includes that digest.
- Promotion destination returns the identical digest.
- Deployment config specifies the identical digest.
- Runtime image ID matches digest.

Never compare only tags against `releaseTag`. Tags can move; digests establish content identity.

### Handling Mismatches

Any mismatch must:

1. Transition pipeline status to blocked.
2. Deny credentials to subsequent steps.
3. Log both digest values and their data sources.
4. Identify the step that altered the subject.
5. Preserve evidence and audits.
6. Create a finding/incident if tampering is suspected.
7. Resume only after subject/evidence verification and proper approvals.

## 15. Failure Modes and Required Handling

| Scenario | Mandatory Behavior |
|---|---|
| Build returns no digest | Halt; never substitute a tag |
| Registry digest differs from build metadata | Halt and investigate |
| SBOM missing subject or empty | Block per policy |
| Scanner timeout/error | Never treat as pass |
| Findings exceed threshold | Block or require valid waiver |
| Provenance missing builder identity | Reject |
| Signature wrong identity/issuer | Reject |
| Approval expired/revoked | Do not issue credentials |
| Artifact digest changed post-approval | Invalidate and re-review |
| Promotion changed digest | Halt; evaluate new subject |
| Referrers/signatures not transferred | Do not promote to evidence-requiring stages |
| Staging runtime digest mismatches | Halt production promotion |
| Production target out of scope | Deployment API denies |
| Audit store unavailable | Pause side effects per policy |
| Retry after change window | Revalidate or request new approval |
| Runner quarantined | Cancel job and revoke identity |

Never use manual overrides to convert `UNKNOWN`/`ERROR` into `PASS`. When emergency exceptions are needed, follow policy, bind subject/scope/expiry, and log audits.

## 16. Audits and Release Evidence

### Release Evidence Bundle

Each release should include:

- Source repository/full commit.
- Workflow/reusable workflow revision.
- Builder ID, runner image digest, and invocation ID.
- Build parameters and resolved materials.
- Candidate artifact reference and digest.
- SBOM digest/reference.
- Provenance digest/reference.
- Scan report digest, scanner/database versions, and decision.
- Signature/attestation verification results.
- Policy ID/version and gate reason.
- Approval ID, approver authority, scope, and expiry.
- Promotion source/destination and digest comparison.
- Staging/production deployment IDs.
- Runtime image digest and health result.
- Rollback reference and incident/change ID if applicable.

### Minimum Audit Events

| Event | Key Fields |
|---|---|
| Build completed | run ID, source SHA, builder, image digest |
| Evidence created | subject digest, tool/version, evidence digest |
| Gate evaluated | policy version, decision, reason |
| Artifact signed | signer identity, subject digest, signature reference |
| Approval recorded | approver, authority, payload digest, expiry |
| Promotion completed | source/destination, source/destination digest |
| Deployment started | executor, target, config digest, artifact digest |
| Runtime verified | workload, imageID, observed digest, result |
| Exception/revocation | exception ID, status, actor, reason, timestamp |

Audits must reside outside runners with separate deletion controls. Never log secrets, tokens, or private keys.

## 17. Step-by-Step Hands-On Exercises

### Exercise A — Build and Capture Digest

1. Check out the reviewed full source commit.
2. Verify a clean working tree.
3. Build the candidate image exactly once.
4. Push the candidate image and save build metadata.
5. Read the digest from builder output.
6. Read the digest from the registry.
7. Compare both values.
8. Record source SHA, workflow revision, builder ID, and digest.

**Pass criteria:** candidate exists, digest is valid, build record links exact source and builder, zero out-of-process rebuilds occurred.

### Exercise B — Generate Evidence and Gate

1. Generate SBOM from the candidate digest.
2. Inspect SBOM subject and format.
3. Scan the exact digest.
4. Save scanner/database versions and report digest.
5. Verify provenance builder/source/materials.
6. Sign the artifact using an authorized signing identity.
7. Verify signatures and attestations.
8. Run the gate per policy.
9. Record decision and reason code.

**Pass criteria:** all evidence references the identical digest; scan completed; provenance/signature valid; gate passes per policy or blocks with clear reason.

### Exercise C — Promote Exact Artifact

1. Obtain approval bound to digest and release scope.
2. Check expiry/revocation.
3. Copy image from candidate to release registry by digest.
4. Transfer signatures/attestations/referrers via supported mechanisms.
5. Compute digest at destination.
6. Compare source and destination digests.
7. Verify evidence at destination.
8. Record promotion identity and audit.

**Pass criteria:** destination digest equals candidate digest; required evidence still verifies; release ACLs/immutability match policy.

### Exercise D — Deploy to Staging and Production

1. Render digest-pinned staging manifest.
2. Compute rendered config digest.
3. Review/approve per policy.
4. Deploy staging using a staging-scoped identity.
5. Verify runtime `imageID`.
6. Run smoke/acceptance tests.
7. Revalidate production approval, expiry, evidence, and target.
8. Render production manifest pinning the exact same artifact digest.
9. Deploy production using a separate production identity.
10. Verify runtime `imageID` and log audits.

**Pass criteria:** staging and production run the identical artifact digest; deployment configs/approvals match scope; runtime evidence is stored.

### Exercise E — Test Negative Paths

Execute in the sandbox:

- Move a tag to point to a different digest after scanning.
- Attempt to promote a digest lacking provenance.
- Attempt to use a signature from a non-allowlisted identity.
- Supply a scan report referencing a different digest.
- Let an approval expire prior to promotion.
- Modify the manifest after approval.
- Attempt to deploy an image using a mutable tag.
- Attempt to invoke the deployment API using the build identity.
- Copy an image while dropping referrers/evidence.
- Create a runtime deployment whose digest mismatches the release record.

**Pass criteria:** every invalid action is blocked at its boundary with a reason code and audit event; the pipeline never proceeds under a false pass.

## 18. Lab Verification Checklist Table

| Item | Evidence | Result |
|---|---|---|
| Source revision | Full commit SHA | Pass/Fail |
| Workflow revision | Immutable revision | Pass/Fail |
| Builder identity | Provenance/builder record | Pass/Fail |
| Candidate digest | Build metadata + registry digest | Pass/Fail |
| SBOM | Subject digest + SBOM checksum | Pass/Fail |
| Scan | Report + policy decision | Pass/Fail |
| Provenance | Attestation subject/materials/builder | Pass/Fail |
| Signature | Verification output | Pass/Fail |
| Approval | Payload digest + scope + expiry | Pass/Fail |
| Promotion | Source/destination digest equality | Pass/Fail |
| Referrers/evidence | Destination verification | Pass/Fail |
| Staging | Runtime `imageID` | Pass/Fail |
| Production | Runtime `imageID` + deployment record | Pass/Fail |
| Least privilege | IAM/registry/deploy permission snapshots | Pass/Fail |
| Audit | End-to-end correlation | Pass/Fail |
| Negative tests | Denials + reasons + audits | Pass/Fail |

Never mark pass based solely on screenshots or tag names. Evidence must carry digests and authoritative sources.

## 19. Sample Release Manifest and Promotion Record

### Release Manifest

~~~yaml
release:
  service: "service-a"
  source:
    repository: "org/service-a"
    commit: "FULL_COMMIT_SHA"
    workflow_revision: "WORKFLOW_REVISION"
  builder:
    id: "TRUSTED_BUILDER_ID"
    invocation_id: "CI_RUN_ID"
    runner_image_digest: "sha256:..."
  artifact:
    media_type: "application/vnd.oci.image.index.v1+json"
    candidate: "registry.example.invalid/candidate/service-a"
    release: "registry.example.invalid/release/service-a"
    digest: "sha256:..."
  evidence:
    sbom_digest: "sha256:..."
    provenance_digest: "sha256:..."
    scan_report_digest: "sha256:..."
    signature_verified: true
  policy:
    id: "container-release-baseline"
    version: "POLICY_VERSION"
    decision: "PASS"
  approval:
    id: "APPROVAL_ID"
    payload_digest: "sha256:..."
    expires_at: "2026-12-14T12:00:00Z"
~~~

### Promotion Record

~~~yaml
promotion:
  id: "PROMOTION_ID"
  source:
    reference: "registry.example.invalid/candidate/service-a"
    digest: "sha256:..."
  destination:
    reference: "registry.example.invalid/release/service-a"
    tag: "1.0.0-lab"
    digest: "sha256:..."
  operation:
    identity: "promotion-workload-identity"
    started_at: "2026-12-14T10:30:00Z"
    completed_at: "2026-12-14T10:31:00Z"
    result: "success"
  verification:
    digest_match: true
    signature_verified: true
    provenance_verified: true
    evidence_refs_preserved: true
~~~

Templates illustrate schemas only. Any `success` record must be generated from real verification results, never pre-populated by the workflow prior to checks.

## 20. Analysis Questions and Completion Criteria

### Analysis Questions

1. Why is building once and promoting by digest safer than rebuilding per environment?
2. If a tag stays unchanged while the digest changes, which evidence must be regenerated?
3. Why must scan reports reference the subject digest rather than only package version?
4. What could happen if a build job holds production deploy permissions?
5. If a registry copy preserves the image digest without copying signatures/attestations, can promotion continue? Why?
6. When a promotion destination digest differs from source, what must be determined before resuming?
7. Why must the deployment controller inspect digests at runtime?
8. Which fields besides artifact digest must bind into the approval payload?
9. When a scanner is unavailable, what should the gate status be and why?
10. How do you prove staging and production run the identical approved artifact?

### Completion Criteria

- Artifact is built once from a pinned source revision.
- Digest is obtained from authoritative builder/registry outputs and stored.
- SBOM, provenance, scan, signature, and approval all reference the identical subject.
- Gates reject missing, mismatched-digest, stale, or revoked evidence.
- Promotion copies the exact OCI package and verifies destination digest.
- Referrers/signatures/attestations are preserved or re-verified per policy.
- Staging and production use the identical artifact digest.
- Deployment identities are separated and scoped per environment.
- Runtime digests are verified post-deployment.
- Negative tests prove mismatches and bypasses are blocked.
- Audit bundles link source, build, evidence, approval, promotion, and deployment.
- Zero secret values exist in source, workspace artifacts, or audit records.

A single-build, digest-verified, stage-by-stage promotion flow creates an end-to-end chain of trust from source to runtime. Artifacts are built once, identified by digest, accompanied by SBOM/provenance/scans/signatures, checked by gates and approvals, and promoted without altering the subject. Every registry and deployment boundary re-verifies digest, evidence, scope, and execution privileges; runtime state is reconciled against release records. Whenever any condition mismatches, the pipeline halts and preserves evidence rather than silently rebuilding or reusing stale approvals.
