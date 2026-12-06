# CI Pipeline for Building Images, Testing, and Publishing Artifacts

A sound Continuous Integration (CI) pipeline turns source code changes into verifiable, traceable, and reproducibly deployable artifacts. For applications running on Kubernetes, the artifact is typically an OCI-compliant container image, potentially accompanied by an SBOM, test results, build provenance, and a digital signature. CI must validate the source, build the image, test the exact image to be released, run vulnerability and policy checks, and publish the image under an immutable identifier.

This pipeline connects directly to the workload lifecycle on the cluster. Deployments should only reference images that have been built and verified; staging and production should run the exact same digest to prevent environments from accidentally running different builds. If an image is rebuilt between environments—even from the same source tag—the base image or dependencies may have changed and produced a different artifact.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how to structure a CI pipeline from commit to artifact, how to test images and Kubernetes manifests, how to manage registries and credentials, and how to hand off verified artifacts to the deployment process.

## 1. Where Does CI Fit in the Release Process?

CI automatically verifies code changes on pull requests, merges, or release creation. Its goal is to catch defects early and produce reproducible artifacts. Continuous Delivery/Deployment (CD) takes the CI-verified artifact and deploys it to target environments according to policy.

~~~mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Lint, format, static checks"]
    B --> C["Unit tests and dependency checks"]
    C --> D["Build candidate container image"]
    D --> E["Smoke / integration test image"]
    E --> F["Scan image and generate SBOM"]
    F --> G["Provenance + signature + policy gate"]
    G --> H{"Allowed to release?"}
    H -->|"No"| I["Fail pipeline, save reports"]
    H -->|"Yes"| J["Publish immutable artifact"]
    J --> K["Record digest and metadata"]
    K --> L["CD deploys same digest to staging"]
    L --> M["Acceptance / approval"]
    M --> N["Promote same digest to production"]
~~~

Steps that do not depend on each other can run in parallel. For example, linting and unit tests can run concurrently; image scanning only runs after the image is built; publishing a release only runs when all mandatory gates succeed.

### 1.1. Source, Build Artifact, and Release Artifact

Three entities should be distinguished:

- **Source revision:** the Git commit or tag identifying the exact input source code.
- **Build artifact:** the OCI image produced from source, base image, dependencies, and build configuration.
- **Release artifact:** the image that has passed tests and policy gates and has been published with its digest and required metadata.

One commit can produce multiple artifacts if built for different CPU architectures, build arguments, or configurations. Conversely, a single image digest can be referenced by multiple tags or environments. Therefore, the commit SHA traces the source, while the digest identifies the actual image content.

### 1.2. CI Should Not Have Production Deployment Privileges by Default

Pipelines checking pull requests often execute code submitted by contributors. If that pipeline has permission to read production secrets, write to the release registry, or deploy to clusters, malicious code in a pull request could exfiltrate credentials.

| Pipeline / Identity | Appropriate Permissions |
|---|---|
| Pull request from internal branch | Checkout, lint, test, temporary build; no production secrets. |
| Pull request from fork | Check source in a restricted environment; no write-privileged secrets. |
| Merge into protected branch | Build candidate and write to candidate repository with limited permissions. |
| Release tag or protected workflow | Publish/promote gate-verified artifacts; sign and generate attestations. |
| CD deployment identity | Update workloads only in authorized namespaces/clusters. |

Do not place long-lived tokens into logs or build arguments. Prefer OIDC/workload identity and short-lived credentials, granting read/write access only to the specific repositories, namespaces, or environments required.

## 2. Defining Triggers and Pipeline Execution Rules

Pipelines should run at meaningful points and be bound to a specific revision.

Common triggers:

- Pull request: verify code, unit tests, policies, and manifests.
- Push to protected branch: build a candidate for the merged commit.
- Release tag: confirm the version and publish the artifact.
- Scheduled run: re-scan dependencies or released images when new advisories appear.
- Manual approval: authorize promotion to production when organizational conditions are met.

Do not rely on branch names alone as proof of trust. Verify that the workflow actually ran from a protected branch/tag and check who has permission to create or modify tags. A tag can be moved if the Git server does not protect tags; a registry tag can also be overwritten if immutability is not enabled.

### 2.1. Pull Requests and Forks

Pull requests from forks can contain arbitrary code. Do not run contributor-controlled scripts in jobs that hold production secrets. If integration tests are needed, use isolated runners, restricted network permissions, and read-only credentials or single-use tokens.

For post-merge pipelines, verify that the exact reviewed commit is being built. Do not pull an artifact from an untrusted workflow merely because a branch or tag name matches.

### 2.2. Avoiding Duplicate Pipelines and Unnecessary Builds

A documentation-only change may not need an image build. Path filters or rules can be used to run only relevant jobs. However, path filters must include Dockerfiles, lockfiles, build scripts, base image configurations, and any files affecting the artifact.

When a job is retried, preserve the same source revision and build inputs. If dependencies or base images use mutable tags, a retry could produce a different image even though the commit has not changed.

## 3. Preparing the Build Context and Dockerfile

The build context is the set of files sent to the builder. An overly broad context slows down builds and can inadvertently include sensitive files in the image. Use `.dockerignore` to exclude unnecessary files:

~~~text
.git
.github
.env
.env.*
*.pem
*.key
node_modules
coverage
tmp
dist
*.log
~~~

The actual exclusion list must fit the project. Do not exclude files needed by the build, and do not treat `.dockerignore` as the sole secret management mechanism.

### 3.1. Multi-Stage Builds

Multi-stage builds separate the compile/test environment from the runtime image. The final image contains only the binaries or packages required to run, reducing image size and attack surface.

Illustrative example for a Node.js application:

~~~dockerfile
FROM node:22-alpine AS build
WORKDIR /src

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build
RUN npm prune --omit=dev

FROM node:22-alpine AS runtime
ENV NODE_ENV=production
WORKDIR /app

COPY --from=build --chown=node:node /src/package.json ./
COPY --from=build --chown=node:node /src/node_modules ./node_modules
COPY --from=build --chown=node:node /src/dist ./dist

USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
~~~

This example must be adapted to the application structure. If the build produces native modules, the runtime image must include compatible system libraries. Pin base images by digest when strict reproducibility is needed, update base images through a security process, and avoid floating tags like `latest` in production.

### 3.2. Dependencies Must Be Locked and Traceable

Use lockfiles and reproducible install modes such as `npm ci`, hash/lock-pinned `pip install`, or equivalent tools. Do not let builds resolve unexpected latest dependency versions on their own.

Record the following details:

- Commit SHA and Git repository.
- Builder and build tooling versions.
- Base image digest.
- Lockfiles and dependency versions.
- Non-sensitive build arguments.
- Target architecture and platform.
- Build timestamp and pipeline identity.

If the build requires credentials to download private packages, use BuildKit secret mounts or the builder's secret mechanism. Do not pass passwords/tokens via `ARG` or `ENV` because they can appear in image metadata or layers.

## 4. Validating Source Before Building

Source validation steps typically include:

| Check | Goal | Examples |
|---|---|---|
| Formatting/lint | Standardize code and catch static issues. | ESLint, Ruff, golangci-lint. |
| Type/static analysis | Catch type errors and certain logic bugs before runtime. | TypeScript compiler, mypy, staticcheck. |
| Unit tests | Verify small units and business logic. | Jest, pytest, go test. |
| Dependency policy | Detect outdated dependencies, licenses, or advisories. | Lockfile audit, SCA scanner. |
| Secret scanning | Detect accidentally committed tokens/keys. | Secret scanner in CI. |
| Manifest validation | Catch invalid Kubernetes YAML schemas or policy violations. | kubeconform, appropriate server-side dry-run. |

Unit tests usually run before image builds for fast feedback. However, they do not replace testing the final image; an image can miss files, have the wrong user, have an incorrect entrypoint, or lack runtime libraries even when unit tests pass.

### 4.1. Tests Must Not Depend on Implicit Environments

Tests must explicitly declare dependencies and fixtures. If tests call a database or message broker, the pipeline should spin up pinned-version service containers or ephemeral dependencies and tear them down after the job.

Do not use production data or production credentials in tests. Test data must be reproducible and free of real personal data unless protected by appropriate safeguards.

### 4.2. Test Failures Must Fail the Pipeline

Do not downgrade test failures into non-blocking warnings if they are mandatory gates. Avoid commands that ignore errors or scripts that always exit 0 to produce a falsely green pipeline.

If flaky tests exist, triage them, assign an owner, and set a remediation deadline. Retries can help distinguish transient flakes, but pipelines should not retry indefinitely until a run passes by chance.

## 5. Building Container Images Reproducibly

Builds should use a specific source revision, dependency lockfiles, and controlled base images. The builder itself should have an explicit version and configuration.

Example of building a candidate image with Docker Buildx:

~~~bash
IMAGE="registry.example.com/team/catalog"
REVISION="$(git rev-parse HEAD)"
CANDIDATE_TAG="candidate-$REVISION"

docker buildx build \
  --platform linux/amd64 \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  --metadata-file build-metadata.json \
  --provenance=mode=max \
  --sbom=true \
  .
~~~

This example assumes CI is already authenticated to the registry with write permissions to the candidate repository. The `build-metadata.json` file can contain the `containerimage.digest` field so the pipeline writes the full digest to `image-digest.txt` and passes it to the verification job. Depending on the Buildx and registry versions, how provenance/SBOM are exported and digests are saved may vary; inspect the builder output and verify that attestations were actually stored rather than enabling a flag and assuming they were published.

### 5.1. Building a Candidate Before Release

A safe pattern is to push the image to a candidate/private repository first, then test and scan that exact digest. A candidate is not treated as a release and must not be automatically pulled by production clusters.

Advantages:

- Enables pulling the exact image for smoke/integration tests.
- Scans the final image rather than only scanning source or the Dockerfile.
- Captures the digest immediately after build.
- If tests fail, the candidate is never promoted.
- Avoids rebuilding after testing.

If an organization requires publishing only after tests pass, the image can be built into an OCI archive or local builder, tested, and then that exact artifact pushed. Ensure the push step does not rebuild a different image. For multi-platform images, test each platform or inspect the manifest/index and corresponding runtimes.

### 5.2. Build Once, Avoid Mutable Tag Dependencies

Do not use the `latest` tag as a release identifier. Tags can be overwritten or repointed to different images; the digest is the content-addressed identifier of the manifest.

References look like:

~~~text
registry.example.com/team/catalog:git-a1b2c3d
registry.example.com/team/catalog:v2.4.1
registry.example.com/team/catalog@sha256:0123456789abcdef...
~~~

An actual digest has the full hash length. Once the pipeline finishes building, capture the digest from builder output or the registry API. Never synthesize a digest from a tag name or commit SHA.

### 5.3. Multi-Architecture Images

If a cluster has both `amd64` and `arm64` nodes, the image needs a manifest list/image index containing the corresponding platforms. Buildx can build multiple platforms:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  .
~~~

The image index digest represents the collection of platform manifests. When a Pod runs on a node, the runtime selects the manifest matching its architecture. Test the image on each architecture; a binary built only for `amd64` will fail to start on `arm64`.

## 6. Testing the Exact Built Image

After building, CI should pull and run the image by candidate digest. This check catches packaging-only issues:

- Incorrect entrypoint or command.
- Missing runtime files or certificates.
- UID/GID lacking required read/write permissions.
- Port not listening as expected.
- Health endpoint not working.
- Missing runtime dependencies or shared libraries.
- Image failing to run on the target architecture.

Example:

~~~bash
docker pull "$IMAGE@$DIGEST"

docker run --rm \
  --name catalog-smoke \
  -p 18080:8080 \
  "$IMAGE@$DIGEST"
~~~

Once the container is running, CI calls the health endpoint or runs a dedicated test script. The commands above only illustrate startup; an actual pipeline needs to run the container in the background, wait for readiness, send test requests, then stop the container and collect logs on failure.

### 6.1. Smoke Tests and Integration Tests

Smoke tests check minimal conditions: the process starts, the health endpoint returns the expected result, required configs load, and the application can handle a simple request.

Integration tests verify interactions across multiple components, such as:

- API connecting to a database and executing a test transaction.
- Worker receiving and acknowledging messages from a test broker.
- Service calling a mocked or sandbox dependency.
- Application handling timeouts, retries, and dependency errors as expected.

Do not let tests call production endpoints or send real emails/payments. Use mocks, sandboxes, or ephemeral services.

### 6.2. Testing in an Ephemeral Kubernetes Cluster

Some behaviors only appear when running inside Kubernetes: `securityContext`, Service DNS, ConfigMap/Secret mounts, readiness/liveness probes, NetworkPolicies, and resource requests/limits.

CI can spin up an ephemeral cluster using tools like `kind` or a dedicated integration environment, deploy manifests/Helm charts, run tests, collect logs/events, and tear down the environment. Keep the test Kubernetes version compatible with target clusters.

~~~bash
kubectl apply --dry-run=client -f k8s/
kubectl apply --dry-run=server -f k8s/
~~~

Client-side dry-run mainly validates client-side structure. Server-side dry-run sends requests to the API server to check schema/admission against the target cluster; it requires appropriate permissions and environment. Neither replaces real integration testing.

## 7. Vulnerability Scanning and Image Policy

The final image can contain OS packages, application libraries, runtimes, and binaries. Scanning source or lockfiles does not catch every package included in the image. Therefore, scan the built image by digest.

Check categories:

- OS packages and CVEs.
- Application dependencies.
- Secrets or private keys inadvertently present in layers.
- Dependency licenses and usage policies.
- Image configuration: user, exposed ports, entrypoint, and metadata.
- Whether the base image is on an approved list.

Example using Trivy:

~~~bash
trivy image \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  "$IMAGE@$DIGEST"
~~~

Exact syntax and policies should be checked against the scanner version in use. The pipeline should save reports in JSON/SARIF or a format accepted by the security dashboard.

### 7.1. Setting Clear Blocking Thresholds

Not every CVE is exploitable in the application's context. Policies can consider severity, exploitability, whether the package is loaded/used at runtime, network exposure, and approved exceptions.

When granting an exception:

- Record the affected CVE/package and image digest.
- Record the technical justification and risk assessment.
- Assign an accountable owner.
- Set an expiration date and remediation plan.
- Do not apply blanket exceptions across all images or repositories.

Do not automatically ignore all findings just to keep pipelines green. Conversely, do not block releases over an unrelated finding without a triage and risk-decision process.

## 8. Generating SBOMs, Provenance, and Signatures

An image digest identifies image content, but a software supply chain also needs evidence of components and origin.

### 8.1. SBOM

A Software Bill of Materials (SBOM) lists the software components inside an artifact: packages, versions, dependency relationships, and license info depending on the format.

Common formats include SPDX and CycloneDX. An SBOM can be generated from source/lockfiles and from the final image; each offers a different view. For container images, store the SBOM attached to the released image's digest.

SBOMs help:

- Find affected images when a new CVE emerges.
- Audit packages and licenses.
- Support compliance audits and inventory tracking.
- Compare dependencies across versions.
- Trace packaged components.

An SBOM does not prove an image is secure. It is an inventory of components; it must be paired with vulnerability scanning and policy checks.

### 8.2. Build Provenance

Provenance describes how an artifact was produced: source repository/revision, builder, build workflow, parameters, and input materials. Attestations bind provenance to the image digest.

Provenance helps answer:

- Which repository built this image?
- Which commit was the input?
- Which workflow and builder produced the artifact?
- Which base image and dependency materials were used?
- Was it built by a trusted pipeline?

A self-written JSON file generated by a pipeline does not automatically count as trustworthy provenance. It requires a verifiable attestation format, builder identity, and signature.

### 8.3. Image Signatures

A digital signature bound to a digest lets consumers verify that the artifact came from a trusted identity and its content has not been tampered with. Cosign or an equivalent signing system can be used.

Illustrative example:

~~~bash
cosign sign --yes "$IMAGE@$DIGEST"
cosign verify \
  --certificate-identity-regexp "https://github.com/example-org/example-repo/" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE@$DIGEST"
~~~

Identity and issuer parameters must match the actual CI/OIDC system. Do not copy example identities verbatim into production. Signing permissions should be restricted to protected release workflows; untrusted pull requests must never access signing identities.

### 8.4. Attestations and Verification at Deployment

SBOMs and provenance can be stored as OCI artifacts/attestations linked to the image digest. CD or admission policies can require:

- Image is signed by a trusted identity.
- Provenance originates from an allowed repository and workflow.
- Source revision is on a protected branch/tag.
- SBOM and scan reports exist.
- Image violates no security policies.

Kubernetes does not automatically verify OCI signatures simply because a manifest uses an image digest. An admission controller or policy integration must be installed and configured to enforce verification before Pods are admitted.

## 9. Publishing Artifacts to the Registry

A container registry stores OCI image manifests, layers, and related artifacts such as SBOMs, signatures, or attestations. The registry needs access, retention, and immutability policies.

Publishing steps typically include:

1. Authenticate to the registry using short-lived credentials.
2. Push the candidate or release image.
3. Capture the digest returned by the builder/registry.
4. Re-pull the image by digest and verify reachability.
5. Publish or attach attestations/SBOMs/signatures.
6. Store metadata and gate results in the release system.
7. Expose only accepted digests to CD.

### 9.1. Readable Tags, Content-Addressed Digests

Tags can reflect commit SHAs or versions:

~~~text
registry.example.com/team/catalog:git-a1b2c3d
registry.example.com/team/catalog:v2.4.1
registry.example.com/team/catalog@sha256:...
~~~

Tags are useful for human readability and lookup. However, tags can change if the registry allows overwriting. A digest is the content-addressed identifier of a manifest or image index and is suited for pinning in production manifests.

A registry can enable immutable tags for release repositories. Even so, store the digest separately and deploy by digest rather than relying solely on tags.

### 9.2. Do Not Publish from Pull Requests to the Release Repository

Pull requests can run untrusted code. Candidate builds from PRs should go into a separate namespace/repository with short retention and restricted write permissions. The release repository should accept artifacts only from protected workflows.

You can separate:

- A candidate repository for build/test.
- A release repository for policy-passing images.
- A production repository or read-only mirror for production clusters when permission isolation is needed.

Repository layout depends on the registry and organizational model; the goal is to limit blast radius if candidate credentials are exposed.

### 9.3. Registry Authentication and Pull Secrets

CI uses credentials to push; nodes/kubelet use credentials to pull private images. These two permissions should be separated:

- CI push identity: writes only to the repositories it builds.
- CD identity: updates only workloads and deployment metadata.
- Node image pull identity: reads only the repositories needed by workloads.

In Kubernetes, `imagePullSecrets` or platform-supported workload/node identity mechanisms can be used. Never embed registry passwords into images or source repositories. Secrets must be protected, rotated, and namespace-scoped.

## 10. Promotion: Same Digest Across Environments

Once an artifact is tested and signed, staging and production should run the same digest. Promotion is a change in trust status or usage authorization for an artifact, not a rebuild from source.

~~~mermaid
flowchart LR
    A["Source commit"] --> B["Build candidate"]
    B --> C["Candidate digest"]
    C --> D["Tests + scan + SBOM"]
    D --> E["Sign + attest"]
    E --> F["Accepted release digest"]
    F --> G["Deploy staging"]
    G --> H["Acceptance"]
    H --> I["Deploy production"]
~~~

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/catalog@sha256:0123456789abcdef...
          ports:
            - containerPort: 8080
~~~

The digest in the example is shortened for illustration; real manifests must use the full digest. The production manifest should reference the exact same digest that ran in staging, unless there is a decision to build a new artifact and re-run full verification.

If an image must be copied to another registry, use a registry-aware tool that preserves manifests/indexes and platform layers. After copying, verify the destination digest; some retag/copy operations or registry conversions can produce a different manifest digest. Attestations and signatures also need to be copied or re-issued via supported procedures.

### 10.1. Environment Configuration Should Not Alter the Image

Staging and production may differ in ConfigMaps, Secrets, replicas, resource requests, network policies, and dependency endpoints. Manage these differences as deployment configurations rather than building separate images per environment just to bake in URLs or credentials.

Keeping images immutable makes rollbacks and audits clear. Never bake secrets or production configurations into image layers.

### 10.2. Rollback Means Reverting to a Known Artifact

When a new release fails, rollback should reference a previously verified digest. Do not rely on the `latest` tag or rebuilding old source because base images or dependencies may have changed.

Maintain release history: digest, commit, deployment config, timestamp, and approver. Rolling back an image does not automatically roll back database schemas or data; migrations require backward-compatible strategies.

## 11. Example Overall CI Pipeline

The template below is a vendor-neutral pipeline structure. Job names and syntax depend on the CI engine, while gate ordering and handoff data should remain consistent.

~~~yaml
stages:
  - validate
  - test
  - build-candidate
  - verify-image
  - publish

validate-source:
  stage: validate
  script:
    - ./ci/lint.sh
    - ./ci/check-manifests.sh

unit-tests:
  stage: test
  script:
    - ./ci/unit-tests.sh
    - ./ci/dependency-audit.sh

build-candidate:
  stage: build-candidate
  needs:
    - validate-source
    - unit-tests
  script:
    - ./ci/build-and-push-candidate.sh
  artifacts:
    paths:
      - image-digest.txt
      - build-metadata.json

verify-image:
  stage: verify-image
  needs:
    - build-candidate
  script:
    - ./ci/smoke-test-by-digest.sh
    - ./ci/integration-test-by-digest.sh
    - ./ci/scan-image-by-digest.sh
    - ./ci/generate-sbom.sh
    - ./ci/verify-policy.sh
  artifacts:
    paths:
      - sbom.spdx.json
      - scan-report.json
      - test-report/

publish-release:
  stage: publish
  needs:
    - build-candidate
    - verify-image
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./ci/sign-and-attest.sh
    - ./ci/promote-digest.sh
    - ./ci/write-release-metadata.sh
~~~

This is intentional pseudocode; the `CI_COMMIT_REF_PROTECTED` variable and `artifacts` structure follow conventions from specific CI platforms rather than universal syntax. When translating to GitHub Actions, GitLab CI, or Jenkins, map `needs`/dependencies, artifact passing, protected refs, and OIDC permissions to the actual platform.

### 11.1. Artifacts Passed Between Jobs

The build job should output at least:

- Image repository.
- Full image digest.
- Source commit SHA.
- Build metadata/provenance reference.
- Platform/architecture.
- Builder version and build timestamp.

The verify job takes the digest from the build job and uses that exact digest for pulling, smoke testing, integration testing, and scanning. Do not reconstruct an image reference from a tag once the digest is known.

The publish job checks gate success, protected source, and policies. It signs/promotes the exact verified digest. Never rebuild the image inside the publish job.

### 11.2. Retaining Test Reports and Scan Reports

Pipelines should retain test reports, coverage, scan reports, and SBOMs according to an appropriate retention policy. Artifact logs must not contain credentials, secrets, or production data.

When a job fails, retain the reports needed for debugging. However, do not publish a failed image to the release repository merely for inspection convenience; the candidate repository can hold temporary artifacts with separate permissions and retention.

## 12. Optimizing Speed Without Sacrificing Reliability

Slow CI reduces feedback frequency and tempts developers to skip tests. Speed can be improved by:

- Caching package managers and build layers.
- Running linting/unit tests in parallel.
- Building images only when changes affect the artifact.
- Separating fast tests from long integration tests.
- Using runners with appropriate CPU/memory/network capacity.
- Keeping dependency mirrors close to runners.
- Scoping BuildKit caches by branch and trust boundary.
- Reusing initialized test services within a job where appropriate.

Caches are speedups, not proof that an artifact has been verified. Caches from untrusted pull requests must not overwrite release caches if doing so could alter build outputs. Never cache secrets or tokens.

### 12.1. Reproducible Builds and Deterministic Outputs

A reproducible build aims to produce identical outputs from identical inputs. Reproducibility can be affected by:

- Changing base image tags.
- Unpinned dependencies.
- Embedded build timestamps or file timestamps.
- Build scripts downloading binaries from mutable URLs.
- Different architectures or compiler versions.
- Different build arguments or environment variables.
- Untracked files slipping into the build context.

Not every build yields the exact same digest from the same source. Even when deterministic builds are not guaranteed, capture complete provenance and use the actual artifact digest as the release identifier.

## 13. Handling Failures and Retries in Pipelines

Each job needs appropriate timeouts, logs, and retry conditions.

| Failure | Common Cause | Resolution |
|---|---|---|
| Unit test fail | Code regression or broken test fixture. | Fix source/tests; do not publish release. |
| Build fail | Invalid Dockerfile, dependency, builder, or build context. | Inspect build logs, lockfile, and base image. |
| Registry push denied | Expired credentials or insufficient repository permissions. | Check identity and scoped write permissions. |
| Smoke test fail | Wrong entrypoint, config, port, or runtime dependency. | Run image by digest and collect logs. |
| Image scan fail | Findings exceed policy or scanner failed to fetch DB. | Triage findings; distinguish policy violations from scanner outages. |
| SBOM missing | Tool error or artifact not passed between jobs. | Check job dependencies and artifact paths. |
| Signature verify fail | Wrong identity/issuer, mismatched digest, or missing attestation. | Compare digest, OIDC identity, and registry artifacts. |
| Promote fail | Digest missing at destination or missing copy permissions. | Check registry, platform manifests, and permissions. |
| Deploy pull error | Cluster missing pull credentials or registry network failure. | Check `imagePullSecret`, node identity, and registry reachability. |

Do not infinitely retry deterministic failures such as test failures or policy denials. Retries are only appropriate for transient failures like registry/network timeouts and must use backoff and a retry cap.

### 13.1. Distinguishing Pipeline Failures from Application Failures

A scan job failing to download the vulnerability database is different from an image having CVEs above the threshold. A registry timeout is different from rejected credentials. Pipelines must return clear statuses and logs so operators do not bypass a security gate simply because CI infrastructure is failing.

For mandatory security gates, if verification cannot run because a scanner or signature service is unavailable, policy can fail closed and wait for recovery. If an organization has a break-glass procedure, it requires explicit approval, audit logging, scope, and expiry.

## 14. Handing Off Artifacts to Kubernetes

CI should output a release record readable by CD. A simple record can include:

~~~yaml
release:
  service: catalog-api
  source:
    repository: https://example.com/team/catalog
    revision: a1b2c3d4
  image:
    repository: registry.example.com/team/catalog
    digest: sha256:0123456789abcdef...
    platforms:
      - linux/amd64
      - linux/arm64
  verification:
    unitTests: passed
    integrationTests: passed
    vulnerabilityPolicy: passed
    sbom: sbom.spdx.json
    signature: verified
  build:
    workflow: protected-release
    builder: buildx
~~~

This is an illustrative structure, not a Kubernetes API object. The release record should store the full digest, source revision, and links to reports/attestations. Do not include credentials or secrets in the record.

CD can use the release record to update Helm values, Kustomize image references, or Deployment manifests. A policy should verify the digest and signature before applying.

### 14.1. GitOps and Image Updates

In a GitOps model, CI does not necessarily need cluster access. CI updates the image digest in the configuration repository; the GitOps controller detects the change and synchronizes desired state.

This flow separates permissions:

- CI builds/tests/signs/publishes the image.
- Release automation creates a commit updating the digest.
- The GitOps controller reads reviewed config and deploys.
- Admission policy verifies image identity/signature.
- Monitoring confirms rollout and health.

Do not grant CI `cluster-admin` just to update a Deployment. Use a narrowly scoped service identity or GitOps to minimize direct permissions.

### 14.2. Rollout and Post-Deploy Readiness

CI success does not guarantee a production application will run healthily. After CD updates the digest, verify:

- Deployment rollout completes.
- Pods are scheduled and images pull successfully.
- Startup/readiness probes pass.
- Service/EndpointSlice has Ready backends.
- Error rate, latency, and business metrics are within thresholds.
- HPA and resource usage are normal.
- No crash loops or OOM events occur.

If rollout fails, CD can pause the rollout, roll back the digest, or shift traffic back to the stable version according to the defined strategy.

## 15. Securing Pipeline Credentials and Permissions

A pipeline is a workload with access to source code, registries, and sometimes clusters. Treat pipelines as production components with their own threat model.

Principles:

- Use short-lived tokens via OIDC when supported by the platform.
- Do not store credentials in source, Dockerfiles, or image layers.
- Separate pull and push tokens.
- Allow only protected branch/release workflows to sign or publish.
- Restrict runner network access.
- Do not run untrusted pull request code on runners holding secrets.
- Rotate credentials and revoke immediately upon suspected exposure.
- Keep audit logs for push, delete, retag, sign, and promotion actions.
- Protect workflow files and action/plugin dependencies.
- Pin actions/tools by reviewed version or digest.

When using self-hosted runners, runners can retain filesystem, process, or credential residue between jobs. Use ephemeral runners or reset environments after each job; avoid running untrusted PRs on runners that hold secrets or connect to management networks.

## 16. Registry Retention and Artifact Lifecycle

Registries need clear retention policies:

- Candidate images have short lifetimes if not promoted.
- Release images are retained per rollback and audit policies.
- Never delete digests referenced by active workloads or release records.
- Clean up old tags while ensuring required digests remain pullable.
- Retain corresponding SBOMs, signatures, and provenance with releases.
- Monitor storage usage and image pull latency.
- Verify backups/replication if the registry is a critical dependency.

Deleting a tag does not always immediately remove manifests/layers; garbage collection depends on the registry. Conversely, garbage collection can remove unreferenced images if retention policies are misconfigured. Test cleanup procedures on the candidate repository first.

## 17. Common Design Mistakes

- **Rebuilding images for staging and production:** the two environments may run different artifacts despite the same source tag.
- **Using `latest` in Deployments:** makes the actual image hard to identify and rollbacks unreliable.
- **Testing only source code:** misses packaging, entrypoint, filesystem, or runtime dependency errors.
- **Scanning lockfiles but not the image:** misses OS packages or binaries in the final image.
- **Publishing before testing and sharing one repository:** unverified images may be pulled accidentally by production consumers.
- **Not saving the digest:** overwritten tags break deterministic release traceability.
- **Passing secrets in `ARG`/`ENV`:** secrets can leak via image metadata or layers.
- **Using broad CI tokens:** one compromised job can overwrite/delete images or deploy out-of-scope workloads.
- **Signing images from untrusted pull requests:** attackers can produce artifacts treated as trusted.
- **Assuming an SBOM proves an image is safe:** an SBOM only lists components; scans and policies are still needed.
- **Assuming Kubernetes verifies signatures automatically:** an admission integration or policy controller is required.
- **Retrying tests indefinitely:** masks flaky tests and yields falsely green pipelines.
- **Not testing each architecture:** multi-arch images may run on one node pool and fail on another.
- **Not retaining reports/provenance:** hampers origin investigations and CVE impact assessments.
- **Using candidate artifacts in production:** bypasses promotion and release gates.
- **Registry cleanup deleting active digests:** new Pods or rollbacks fail to pull images.

## 18. Container Workload CI Design Checklist

- [ ] Pipeline is bound to a clear commit SHA and protected ref.
- [ ] Pull requests have no access to production secrets.
- [ ] Lint, static analysis, and unit tests run before publishing.
- [ ] Dependencies are locked and the build context is controlled.
- [ ] Dockerfile uses multi-stage builds and embeds no secrets.
- [ ] Base image versions/digests are managed.
- [ ] Candidate image is built once with a full digest captured.
- [ ] Smoke/integration tests run against that exact image digest.
- [ ] Kubernetes manifests are validated against the target cluster.
- [ ] Image scans enforce policies and store reports.
- [ ] SBOM is generated for released artifacts.
- [ ] Provenance binds source revision, builder, and build inputs.
- [ ] Signatures are created using a trusted identity.
- [ ] Release repository accepts only gate-passed artifacts.
- [ ] Staging and production use the exact same digest.
- [ ] CD/GitOps holds only necessary permissions.
- [ ] Admission policies verify images as required.
- [ ] Registry retention preserves artifacts needed for rollback.
- [ ] Rollout health is verified after deployment.
- [ ] Runbooks exist for build, scan, signing, registry, and rollout failures.

## 19. Self-Check Questions

1. How do CI and CD differ in goals and access permissions?
2. Why should pull request pipelines not hold production secrets?
3. How do source revision, build artifact, and release artifact differ?
4. How do the build context and `.dockerignore` affect image security?
5. How do multi-stage builds reduce image size and attack surface?
6. Why is it necessary to test the exact built image instead of running only unit tests?
7. How does an image digest differ from an image tag, and why should production pin digests?
8. How does a candidate repository separate unverified images from releases?
9. Which three questions do SBOM, provenance, and signatures answer?
10. Why does an SBOM not prove an image is secure on its own?
11. How do you ensure staging and production run the exact same artifact?
12. When copying images between registries, what must be verified?
13. What component does Kubernetes need to enforce image signatures before admitting Pods?
14. Why should CI not have `cluster-admin` just to update a Deployment?
15. How can registry retention affect rollbacks and rescheduling?

A CI pipeline that builds images, runs tests, and publishes artifacts must bind every step to the same source revision and image digest. Source checks catch bugs early; image tests verify the actual deployable package; scans, SBOMs, provenance, and signatures create evidence of composition and origin; the registry stores immutable artifacts; CD deploys the exact approved digest. When pipeline permissions are scoped, artifacts are traceable, and promotion avoids rebuilding images, Kubernetes workload delivery becomes consistent and controllable.
