# Building Container Images, Versioning, and Pushing to ACR

> **Chapter:** CI/CD and GitOps  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Developing, deploying, and operating applications on Alibaba Cloud, from accounts, permissions, VPC, ECS, OSS, and databases to containers, serverless, and event integration. This lesson uses Java 21/Spring Boot on Container Service for Kubernetes (ACK), builds images with Docker, and pushes artifacts to Alibaba Cloud Container Registry (ACR).

## 1. Why Are Image Building and Management Part of CI/CD?

An application running smoothly on a laptop is not guaranteed to deploy reliably to ACK. If each environment rebuilds source code independently, base images or dependencies can drift even when the Git commit is identical. If an overwritable **latest** tag is used, on-call engineers cannot tell which exact version is running or what to roll back to.

The release pipeline should establish a linked chain of evidence:

**Git commit → testing → container build → version tag → image digest → ACR → GitOps manifest → ACK → monitoring.**

Lesson objectives:

1. Distinguish Dockerfile, container image, registry repository, tag, digest, and image architecture.
2. Create a multi-stage Dockerfile for a Java/Spring Boot application, reducing size and avoiding root execution.
3. Choose version tagging rules traceable to Git commits/releases.
4. Distinguish ACR Personal Edition and Enterprise Edition, especially registry endpoints.
5. Log in, tag, push, and verify images on ACR without leaking credentials.
6. Integrate build/push into CI, managing dependencies, image scans, and SBOMs.
7. Put digests into GitOps, deploy to ACK, and roll back to the exact artifact.
8. Troubleshoot common permission, network, tag, CPU architecture, and security errors.

In the **CLOUD_PROVIDERS_ALIBABA** module, the container image bridges application source code and cloud infrastructure built with VPC, ACK/ECS, RAM, databases, and monitoring systems. ACR is a registry—it does not replace CI/CD or a GitOps controller.

## 2. Architecture from Source to Production

~~~mermaid
flowchart LR
    G["Git commit / PR review"] --> CI["CI: Maven tests, SAST/SCA"]
    CI --> D["Docker/BuildKit build"]
    D --> S["Scan / SBOM / provenance"]
    S --> ACR["ACR: private image repository"]
    ACR --> HASH["Verify registry digest"]
    HASH --> PR["GitOps PR updating image digest"]
    PR --> ARGO["Argo CD / Flux"]
    ARGO --> ACK["Alibaba Cloud ACK"]
    ACK --> OBS["ARMS + SLS + Prometheus"]
    OBS --> GO["Go / rollback decision"]
~~~

A release should follow the **build once, deploy many** principle: create one tested image, then deploy the exact same **digest** to staging and production. Never rebuild the same Git commit on a different runner just to produce a "production build," as base tags, Maven dependencies, build tools, and timestamps can alter the output.

Responsibility groups:

| Activity | Tool/Role | Output |
|---|---|---|
| Source review | Git and CI | Approved commit |
| Build/test | Maven, Docker/BuildKit | Executable JAR and image |
| Scan | SAST/SCA/image scanner | Artifact-linked findings |
| Publish | ACR with RAM/registry credentials | Image manifest and digest |
| Approval | Release/security owner | Artifact cleared for deploy |
| Desired state | GitOps repository | Manifest/Helm values containing digest |
| Reconciliation | Argo CD, Flux, or CD controller | ACK runs target configuration |
| Verification | ACK, ARMS, SLS, Managed Service for Prometheus | Readiness, logs, traces, SLOs |

## 3. Container Image, Tag, Digest, and Manifest

### 3.1. Components

| Term | Meaning | Notes |
|---|---|---|
| Dockerfile | Image build recipe | Requires version control and code review |
| Image layer | Packaged filesystem/metadata slice | Cacheable and reusable |
| Local image ID | Image identifier inside Docker daemon | Does not necessarily match registry digest |
| Namespace | Group of repositories on registry | Separates teams or products |
| Repository | Collection of images sharing a name | Holds multiple versions/tags |
| Tag | Label like 1.4.2 or git-7f3a21d0c482 | Can be reassigned unless locked |
| Digest | Content hash of manifest, usually sha256 | Immutable reference to manifest |
| OCI image index | Set of manifests per platform | Used for multi-architecture |
| SBOM | Inventory of components/dependencies | Supports vulnerability assessment |
| Provenance | Evidence of build source and process | Aids supply chain verification |

Full reference example:

~~~text
demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api:1.4.2-g7f3a21d0c482
|____________ registry domain ____________|namespace/repository|_____ tag _____|
~~~

Digest reference example:

~~~text
demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api@sha256:<real-manifest-digest>
~~~

Strings in angle brackets are **placeholders**, not usable digests. After pushing, obtain the real digest from the registry/build output.

**Tags are not immutable proof.** Another image can be pushed to the same tag if ACR policy permits. GitOps becomes hard to control when image contents change while the manifest in Git stays unchanged. Keep tags for human readability and **digests** for deterministic machine deployment.

### 3.2. Digests in Multi-Architecture Builds

An image built for **linux/amd64** may not run on **linux/arm64** ACK nodes. Multi-platform images have an OCI index digest pointing to per-architecture manifests. The index digest differs from each platform-specific digest.

~~~bash
docker buildx imagetools inspect \
  demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api:1.4.2
~~~

When using multi-arch, record the image index digest if supporting multiple architectures. Test the runtime and native libraries on each target platform; having a multi-arch manifest does not automatically guarantee the application runs properly.

## 4. ACR Personal Edition and Enterprise Edition

### 4.1. Choosing the Right Endpoint

Alibaba Cloud Container Registry offers **Personal Edition** and **Enterprise Edition**. Do not guess domains from a region and paste them into pipelines, as endpoints differ across editions and Personal instance generations.

| Instance Type | Illustrative Address | How to Confirm |
|---|---|---|
| Enterprise Edition | demo-registry.cn-hangzhou.cr.aliyuncs.com | ACR EE domain/access control page |
| New Personal Edition | crpi-xxxx.cn-hangzhou.personal.cr.aliyuncs.com | Instance Repository/Access Credentials |
| Legacy Personal Edition | registry.cn-hangzhou.aliyuncs.com | Instance Repository/Access Credentials |
| Custom EE domain | Provisioned/configured custom domain | Verify DNS, TLS, and policies |

The strings above are examples for **China (Hangzhou)**. Every practical command must substitute the **real registry domain of your instance in the chosen region**.

For Personal Edition, Alibaba Cloud docs highlight endpoint differences between new/legacy instances and limitations of **GetAuthorizationToken** on Personal Edition. Enterprise Edition offers temporary credentials/management features depending on configuration. Do not assume one token approach works across every instance.

### 4.2. Preparing the Repository

In the ACR console:

1. Select the target account, region, and instance.
2. Create a namespace, e.g., **learning**, if absent.
3. Create a repository, e.g., **checkout-api**.
4. Set the repository to **private** unless public access is explicitly permitted.
5. Configure push/pull permissions for the RAM user/role or registry principal.
6. Check network access, Internet/VPC endpoints, allowlists, and domains.
7. Configure retention, vulnerability scanning, and image lifecycle per edition/plan.
8. Save the repository URL for pipeline use; never guess URLs.

**Registry repositories differ from Git repositories:** Git holds source code; ACR holds images. One Git commit can produce multiple images, and one image can carry multiple tags.

### 4.3. When to Use Personal vs. Enterprise?

| Criterion | Recommendation |
|---|---|
| Personal labs, small lessons | Personal handles basic Docker push/pull |
| Multi-team/namespace production | Evaluate Enterprise by features, scale, and budget |
| Strict network/credential governance | Check access control features on the actual edition |
| Scanning, lifecycle, cross-region distribution | Verify features are supported/enabled in the chosen plan |
| Cost | Review instance, storage, bandwidth, and quota pricing by region |

Do not treat "Enterprise" as automatic security, or "Personal" as synonymous with public. Inspect actual settings, permissions, and terms of use.

## 5. Prerequisites for a Java/Spring Boot Project

Suppose the project layout is:

~~~text
checkout-api/
  pom.xml
  src/
    main/
      java/
      resources/
    test/
      java/
  Dockerfile
  .dockerignore
~~~

Requirements:

- Java 21, Spring Boot 3.x, and Maven configured for an executable JAR.
- Docker Engine or Buildx/BuildKit.
- ACR instance and repository with write permissions.
- Build runner with network connectivity to the registry.
- Reviewed source revision.
- ACK cluster/namespace to test pulls and rollouts if performing the GitOps portion.

For multi-module Maven or Gradle projects, adjust the sample Dockerfile, as copying only **pom.xml** and **src** will not suffice for every repository.

### 5.1. Testing Before Packaging

~~~bash
mvn -B -ntp clean verify
~~~

The **verify** command runs project-configured checks; it does not automatically replace SAST, SCA, container image scanning, or business authorization tests.

When using **spring-boot-maven-plugin**, the build must produce an executable JAR. Confirm the exact JAR file before writing the Dockerfile, especially when Maven generates multiple JAR artifacts.

### 5.2. Role-Separated Pipeline

CI build/push only needs permissions for the designated repository. ACK pull only needs **read/pull** permissions. GitOps automation only needs rights to edit the config repository or open PRs. Avoid granting full Alibaba Cloud administrative rights to a shared credential.

## 6. Multi-Stage Dockerfile for Spring Boot

The example below assumes a single-module Maven project producing **one** executable JAR in target.

~~~dockerfile
# Build stage: Maven + JDK
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml ./
RUN mvn -B -ntp dependency:go-offline

COPY src ./src
RUN mvn -B -ntp -DskipTests package

# Runtime stage: JRE and application only
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --from=build --chown=10001:10001 \
    /workspace/target/*.jar /app/app.jar

USER 10001:10001
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75.0 -XX:+ExitOnOutOfMemoryError"

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Explanation:

- The **build** stage includes Maven/JDK and source code to produce the JAR.
- The **runtime** stage contains only the JRE and JAR, omitting the entire Maven toolchain.
- **USER 10001:10001** runs the application as non-root.
- **EXPOSE 8080** is metadata only; it does not open Internet exposure.
- **JAVA_TOOL_OPTIONS** bounds heap relative to container memory; benchmark and tune the JVM in practice.
- **-DskipTests** is used because tests already ran earlier in CI. If building Docker standalone, run tests in the stage or remove the flag so verification is not skipped.
- **COPY target/*.jar** works only when a single valid JAR exists. For multi-module setups, auxiliary JARs, or multiple artifacts, fix the JAR name in Maven or select the exact artifact.
- Base tags here are for teaching; production should **pin base images by vetted digests**, manage periodic updates, and scan for CVEs.

### 6.1. Why Is Multi-Stage Safer?

~~~mermaid
flowchart LR
  SRC["pom.xml + Java source"] --> BUILDER["Maven/JDK build stage"]
  BUILDER --> JAR["Executable JAR"]
  JAR --> RUNTIME["Runtime JRE, non-root user"]
  RUNTIME --> IMAGE["checkout-api OCI image"]
~~~

Reduces attack surface by excluding Maven, compilers, and source code from the runtime image. Still, the base image/JRE contains OS libraries that may have CVEs, requiring scanning and updates.

### 6.2. .dockerignore

~~~text
.git
.github
.idea
.vscode
target
*.log
.env
.env.*
*.pem
*.key
**/secrets/**
~~~

The goal is avoiding sending Git history, keys, and extraneous files into the Docker build context. Do not use overly broad patterns that omit required files. Even with targeted COPY instructions in the Dockerfile, guard against later stages or future Dockerfile edits.

**If a secret was ever committed**, .dockerignore does not undo exposure: revoke/rotate the secret and audit previously built images, artifacts, or logs.

### 6.3. Leveraging Cache Properly

In the Dockerfile, copying pom.xml before src caches Maven dependencies when source code changes without dependency changes. With BuildKit, cache mounts can be used:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -ntp dependency:go-offline
COPY src ./src
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -ntp -DskipTests package
~~~

This is a **drop-in replacement for the build stage**. To use it, enable BuildKit appropriately and do not duplicate two build stages with the same name. Caching speeds up builds but does not replace dependency governance and trusted sources.

## 7. Building and Running Images Locally

### 7.1. Build

~~~bash
docker build --progress=plain -t checkout-api:build .
~~~

Verify:

~~~bash
docker images checkout-api
docker image inspect checkout-api:build
~~~

### 7.2. Running on Loopback

~~~bash
docker run --rm --name checkout-local \
  -p 127.0.0.1:8080:8080 \
  checkout-api:build
~~~

If the application has Spring Boot Actuator and a health endpoint:

~~~bash
curl -f http://127.0.0.1:8080/actuator/health
~~~

Without Actuator, run another project-defined API smoke test. Bind only **127.0.0.1** in labs to avoid accidentally exposing local ports to external networks.

### 7.3. Verifying Non-Root User

~~~bash
docker image inspect checkout-api:build --format '{{.Config.User}}'
~~~

Expected output is user **10001:10001**. This alone does not guarantee Kubernetes Pod security; at deployment time add securityContext, resource limits, NetworkPolicy, and access policies.

## 8. Versioning from Git Commits and Releases

### 8.1. Tagging Conventions

A recommended policy:

~~~text
Git commit: 7f3a21d0c482
Release: 1.4.2

Image tag: 1.4.2-g7f3a21d0c482
Secondary tag: git-7f3a21d0c482
For dev only, if truly needed: dev-20261129-7f3a21d0c482
~~~

Each release build should have a unique tag without overwriting previously released tags. Use a sufficiently long Git SHA to minimize collisions and validate tag syntax against registry rules.

| Image Reference | Characteristics | Recommendation |
|---|---|---|
| checkout-api:latest | Mutable tag, ambiguous | Never use as production source |
| checkout-api:develop | Continuously overwritten | Dev/test only per policy |
| checkout-api:1.4.2 | Human-readable release | Prevent overwriting |
| checkout-api:1.4.2-g7f3a21d0c482 | Shows version and commit | Good for traceability |
| checkout-api@sha256:... | Points to exact manifest | Preferred in GitOps/prod |

### 8.2. Multiple Tags, Same Image

~~~bash
docker build -t checkout-api:build .

docker tag checkout-api:build checkout-api:1.4.2
docker tag checkout-api:build checkout-api:git-7f3a21d0c482

docker image inspect checkout-api:1.4.2 --format '{{.Id}}'
docker image inspect checkout-api:git-7f3a21d0c482 --format '{{.Id}}'
~~~

Two tags can point to the same local image ID. When pushing multiple tags, check the remote digest. For multi-arch images, store the index digest separately.

### 8.3. A Tag Containing a Commit Is Not Proof of Provenance

Any actor with push permissions can apply a tag resembling a commit SHA. To increase trust:

- Protected branches/tags and code review.
- Managed CI builders, never running untrusted pull requests with production credentials.
- Record OCI labels for source/revision/build ID.
- Attach scan outputs and SBOMs to the digest.
- Image signing/provenance when required by policy.

**Build once, deploy many:** staging and production pull the exact same tested digest. Do not rebuild the same commit in production because the output can differ.

## 9. Logging into ACR Securely with Docker

### 9.1. Logging into Enterprise Edition

Example for an Enterprise instance:

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
docker login "$REGISTRY"
~~~

Enter username/password when prompted by Docker. **The registry password is not your Alibaba Cloud console password.** Obtain credentials and issuance rules from **Access Credentials** of your actual ACR instance.

### 9.2. In CI: Using password-stdin

When the runner receives ACR_USERNAME and ACR_PASSWORD from a secret store:

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"

printf '%s' "$ACR_PASSWORD" \
  | docker login "$REGISTRY" \
      --username "$ACR_USERNAME" \
      --password-stdin
~~~

Never echo passwords or enable shell tracing **set -x**. Protect the runner's credential store and log out/delete credentials after the job. Prefer short-lived credentials when supported by the edition and integration.

### 9.3. Network and RAM Permissions

Login failures are not always caused by passwords:

- Wrong edition, instance, domain, or region.
- DNS, firewall, Internet allowlist, or VPC routing.
- Registry endpoint blocking connections from the runner.
- Account lacking repository permissions.
- Wrong registry password/username or expired credentials.
- Misconfigured TLS/proxy/CA.

Do not open unrestricted public Internet access or attach AdministratorAccess just to bypass permission errors. Check access paths and specific permissions.

## 10. Docker Tag, Push, and Verify on ACR

### 10.1. Complete Commands on ACR Enterprise

Commands use a sample registry and assume namespace **learning** and repository **checkout-api** exist:

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
REPOSITORY="$REGISTRY/learning/checkout-api"
TAG="1.4.2-g7f3a21d0c482"
IMAGE_REF="$REPOSITORY:$TAG"

docker build -t checkout-api:build .

docker login "$REGISTRY"
docker tag checkout-api:build "$IMAGE_REF"
docker push "$IMAGE_REF"

docker buildx imagetools inspect "$IMAGE_REF"
~~~

Replace REGISTRY, repository, and tag with real values. Docker push uploads necessary layers and the manifest to ACR. In the ACR console, open the repository and inspect **Image Versions** to confirm the tag appears.

### 10.2. Retrieving the Real Digest

Push/inspect output provides the manifest or index digest. **Never fabricate a fake sha256 string for deployment.** A CI system should capture the digest output programmatically via builder/registry APIs and store it in the release record.

Test pulling back:

~~~bash
docker pull "$IMAGE_REF"
docker images
docker image inspect "$IMAGE_REF"
~~~

The build runner pulling successfully does not guarantee ACK can pull: cluster nodes may use a different network path and identity.

### 10.3. Deploying by Digest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: "demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api@sha256:<real-digest>"
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
~~~

**<real-digest> is a placeholder and must be replaced with the actual registry digest.** This sample Deployment lacks readiness/liveness probes, resources, Secrets, volumes, and network controls required for production.

### 10.4. Why Should Tags Never Be Overwritten?

If tag 1.4.2-g7f3a21d0c482 is overwritten with a new image, rollback and release reproducibility become ambiguous. Where the registry supports immutable tags, enable the appropriate policy; otherwise, enforce CI rules rejecting pushes to existing tags and restrict push rights. Even with immutable tags, configure a **retention policy** so running or rollback-eligible images are not deleted.

## 11. Multi-Architecture: AMD64 and ARM64

For mixed ACK node pools, use Docker Buildx multi-platform builds:

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
IMAGE_REF="$REGISTRY/learning/checkout-api:1.4.2-g7f3a21d0c482"

docker buildx ls
docker buildx inspect --bootstrap

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t "$IMAGE_REF" \
  --push \
  .

docker buildx imagetools inspect "$IMAGE_REF"
~~~

Use only when both the builder and base image support those platforms. Some native/JNI dependencies or image layers are incompatible with ARM64, so run smoke tests on every target platform.

With **--push**, the builder pushes the multi-arch index directly to the registry without loading everything into the local Docker daemon. Therefore, do not rely on **docker images** alone to verify multi-arch publishing.

## 12. Sample CI Pipeline for Build–Version–Push

### 12.1. Recommended Stages

~~~mermaid
flowchart LR
    C["Checkout pinned commit"] --> T["Maven verify"]
    T --> SC["SAST, SCA, secret scan"]
    SC --> B["Build container"]
    B --> IM["Image scan + SBOM"]
    IM --> P["ACR push"]
    P --> DG["Verify digest"]
    DG --> PR["PR GitOps"]
    PR --> R["ACK rollout + SLO check"]
~~~

CI should archive test results, build ID, commit SHA, image tag, image digest, and scan reports. If scanning occurs after push, use quarantine/release approval mechanisms before allowing production to consume that image.

### 12.2. Illustrative Bash Script

~~~bash
#!/usr/bin/env bash
set -euo pipefail

test -n "$ACR_USERNAME"
test -n "$ACR_PASSWORD"
test -n "$RELEASE_VERSION"

REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
REPOSITORY="$REGISTRY/learning/checkout-api"

SHORT_SHA="$(git rev-parse --short=12 HEAD)"
TAG="$RELEASE_VERSION-g$SHORT_SHA"
IMAGE_REF="$REPOSITORY:$TAG"

mvn -B -ntp clean verify
docker build -t "$IMAGE_REF" .

printf '%s' "$ACR_PASSWORD" \
  | docker login "$REGISTRY" \
      --username "$ACR_USERNAME" --password-stdin

docker push "$IMAGE_REF"
docker buildx imagetools inspect "$IMAGE_REF"
docker logout "$REGISTRY"

printf 'Published: %s\n' "$IMAGE_REF"
~~~

Assumes **ACR_USERNAME**, **ACR_PASSWORD**, and **RELEASE_VERSION** are injected securely by CI. This is a sample script; it lacks full error-branch handling or scanning and does not write the digest to a machine-readable artifact.

In production, add:

1. Protected release branches/tags and RELEASE_VERSION format validation.
2. Prevention of overwriting released tags.
3. Maven artifacts/test results tied to the exact Git SHA.
4. Dependency, image, and secret scanning; evaluate findings before deployment.
5. Persist the digest from builder/registry APIs into an immutable release artifact.
6. Verify base digests, image architecture, and provenance.
7. Restrict CI permissions; never supply production credentials to untrusted PRs.
8. Create a pull request updating GitOps by digest rather than mutating live Deployments directly.

### 12.3. GitHub Actions, GitLab CI, Jenkins, and Alibaba Cloud Build Service

Orchestration tools differ, but the principles remain identical:

| Stage | Policy |
|---|---|
| Source checkout | Protected revision |
| Test | Fail fast if unit/integration tests break |
| Credentials | Secret store; least-privilege push rights |
| Build | Controlled base/JDK versions |
| Publish | Environment-matched ACR repo/namespace |
| Metadata | Commit, build ID, tag, digest, SBOM |
| Approval | Security scan and reviewer |
| GitOps | PR/merge updates digest |
| Deploy | Controller reconciles desired state |
| Verify | ACK readiness and SLI/SLO |
| Rollback | Revert digest, do not rebuild |

ACR Enterprise also supports **building images from source repositories** depending on enabled features; whether building on ACR or external runners, enforce equivalent traceability and security gates.

## 13. GitOps: From Image Digest to ACK

### 13.1. Why Must the Git Manifest Be Updated?

GitOps relies on Git as the source of truth for desired configuration. CI should not quietly run commands updating production Deployments while bypassing Git. Instead, CI opens a PR changing the image reference from digest A to digest B.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI Runner
    participant R as ACR
    participant Git as GitOps Repo
    participant CD as Argo CD / Flux
    participant K as ACK Cluster
    Dev->>CI: Merge approved commit
    CI->>CI: Test, build, scan
    CI->>R: Push tag and image
    R-->>CI: Manifest digest B
    CI->>Git: Create PR with digest B
    Git-->>CI: Approved / merged
    CD->>Git: Reconcile desired state
    CD->>K: Update Deployment
    K->>R: Pull image by digest B
    K-->>CD: Rollout/readiness result
~~~

### 13.2. Helm Values

~~~yaml
image:
  repository: demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api
  digest: "sha256:<real-digest>"
  pullPolicy: IfNotPresent
~~~

The Helm chart must actually support the **digest** field and render as **repository@sha256:...**; not every chart follows this structure. Inspect the rendered manifests before merging.

### 13.3. Rollback

If a release causes rising 5xx errors or business failures:

1. Identify the digest of the previously stable build.
2. Revert the GitOps commit or open a PR restoring the image to the old digest.
3. Let Argo CD/Flux sync per procedure.
4. Check ACK Pods, readiness, logs, traces, error rate, and SLOs.
5. Document the incident, root cause, and final decision.

**Image rollback does not automatically roll back RDS schemas or data.** Separate compatible migration, backup, and data rollback strategies are required.

## 14. ACK Pulling Private Images from ACR

Successfully pushing to ACR does not automatically mean ACK can pull the image. Verify:

- Registry domain/DNS is reachable from nodes/clusters.
- Private repository grants appropriate pull permissions.
- Pod/node identity or imagePullSecret works properly.
- VPC endpoint/Internet route/allowlist matches the edition and region.
- Image digest still exists and was not deleted by retention.
- Architecture matches nodes, and entrypoint/app config are valid.

### 14.1. ImagePullSecret

When a cluster lacks integrated ACR pull support, Kubernetes imagePullSecrets can be used. Illustrative example:

~~~yaml
spec:
  imagePullSecrets:
    - name: acr-pull
  containers:
    - name: checkout-api
      image: "demo-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api@sha256:<real-digest>"
~~~

In production, provision Secrets via an organization-approved mechanism, restrict read access, rotate credentials, and avoid committing plaintext/base64 secrets to Git. **Kubernetes Secret Base64 encoding is not secure encryption.**

### 14.2. Checking Pull Error Causes

~~~bash
kubectl -n checkout get deployment checkout-api
kubectl -n checkout get pods -o wide
kubectl -n checkout get events --sort-by=.lastTimestamp
kubectl -n checkout describe pod <pod-name>
~~~

These diagnostic commands require cluster permissions; redact printed output before sharing. **ImagePullBackOff** and **ErrImagePull** can stem from authorization, DNS, TLS, registry network, wrong digest, or retention.

## 15. Container Supply Chain Security

| Link | Threat | Mitigation |
|---|---|---|
| Git | Unreviewed commits, secrets in source | Branch protection, review, secret scan |
| Maven dependencies | Vulnerable or untrusted packages | SCA, BOM management, version pinning |
| Base image | OS/JRE CVEs, mutable tags | Image scan, base digest pinning, patch cadence |
| CI runner | Leaked AccessKey/registry password | Isolated runners, least privilege, secret store |
| Dockerfile | Root runtime, secrets baked into layers | Multi-stage, non-root USER, BuildKit secrets |
| ACR | Accidental public repo, overwritten tags | Private repositories, permissions, immutable policy |
| ACK | Wrong or unscanned image pulled | Digest pinning, policies, admission control if used |
| Runtime | Over-privileged containers | SecurityContext, RBAC, NetworkPolicy, logs/metrics |

### 15.1. Do Not Pass Secrets via Docker ARG

Example to avoid:

~~~dockerfile
ARG PRIVATE_REPO_PASSWORD
RUN some-command --password="$PRIVATE_REPO_PASSWORD"
~~~

ARG or RUN commands can expose values in build history, metadata, or logs. If Maven needs private repository credentials, use BuildKit secret mounts backed by secure secret delivery:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=maven_settings,target=/root/.m2/settings.xml \
    mvn -B -ntp -DskipTests package
~~~

This is an **illustrative RUN snippet** requiring proper BuildKit/secret provider configuration. Never COPY a settings.xml containing passwords into the image or Git.

### 15.2. SBOM and Image Scanning

- SCA for Maven dependencies and transitive vulnerabilities.
- Container scan for image OS/JRE/packages.
- Secret scanning for repositories and build artifacts.
- SBOMs enumerate packages to accelerate triage.
- Scan reports must be bound to the **exact published digest**.
- Findings are evaluated by exploitability, scope, and release policy.

A clean scanner result does not prove a Java API is free of BOLA/IDOR or business logic flaws. Separate application security testing is required.

### 15.3. Signatures and Provenance

Digests identify content, **but do not prove who built it**. For sensitive systems, add image signing/attestation, provenance from protected CI, and admission policies on ACK. Separate signing keys and approval rights from image push rights when risk dictates.

## 16. Optimizing Size, Caching, and Cost

Large Java images slow down pulls, prolong rollouts, and increase bandwidth usage. Ways to improve:

- Multi-stage builds copying only runtime artifacts.
- Use an appropriate JRE instead of the full build toolchain.
- Keep the Docker context small with .dockerignore.
- Build Maven/BuildKit caches while isolating credentials.
- Consider Spring Boot layered JARs or buildpacks where beneficial.
- Avoid unpatched legacy base images just to save a few megabytes.
- Choose the right image architecture to avoid pulling unusable images.
- Keep only necessary CA certificates and native libraries.

Cost drivers: ACR instances, storing many tags/images, build runners, image scans, cross-region egress, bandwidth, and ACK node I/O. Configure retention to purge unneeded images, but **never delete digests currently running or needed for rollback**.

## 17. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| docker login unauthorized | Wrong username or registry password | Check Access Credentials |
| docker push denied | Missing push rights or repo missing | Check namespace/repository permissions |
| no basic auth credentials | Not logged in to the right domain | Log in to the exact ACR endpoint |
| x509 certificate error | DNS/TLS/CA or proxy misconfiguration | Verify TLS chain; do not disable verification |
| Push timeout | Runner cannot reach registry/allowlist | Check Internet/VPC routes and firewalls |
| manifest unknown | Tag/digest missing or deleted | Inspect Image Versions and retention |
| ImagePullBackOff | ACK lacks pull credentials or network | Inspect Pod events, imagePullSecrets, and domain |
| exec format error | Wrong image CPU architecture | Check buildx platforms and nodes |
| CrashLoopBackOff | Java config/DB/runtime permission | Inspect logs, readiness, resource limits |
| Java version mismatch | Runtime JRE older than compile target | Use JRE matching bytecode version |
| Tag updated but Pod unchanged | Mutable tag/GitOps unchanged | Use digests and update Git manifest |
| Image scan PASS but deployed digest differs | Scanned wrong artifact | Tie scan reports to digests |
| Rollback still broken | Incompatible database migration | Separate data/schema rollback plan |

Never fix auth errors by enabling anonymous pull on private repositories or granting AdministratorAccess. Troubleshoot sequentially: **endpoint → network → auth → authorization → manifest → platform → runtime**.

## 18. End-to-End Lab Exercise

**Scenario:** A Spring Boot checkout-api is being prepared for lab deployment to ACK. Use an authorized ACR instance without touching production.

### Step 1 — Identify Source

Record Git commit SHA, Java/Maven version, image name, region, ACR namespace, repository, and owner.

### Step 2 — Run Tests

~~~bash
mvn -B -ntp clean verify
~~~

### Step 3 — Build and Smoke Test

~~~bash
docker build -t checkout-api:build .
docker run --rm -p 127.0.0.1:8080:8080 checkout-api:build
~~~

Verify the app runs, executes as non-root, and contains no secrets in the image.

### Step 4 — Choose Version Tag

For example, release 1.4.2 and Git SHA 7f3a21d0c482 yield tag **1.4.2-g7f3a21d0c482**. Document the rule prohibiting tag reuse.

### Step 5 — Prepare ACR

Create a **private** repository in the target region and retrieve the registry domain/Access Credentials from the console. Verify push permissions for the lab principal.

### Step 6 — Push

~~~bash
REGISTRY="demo-registry.cn-hangzhou.cr.aliyuncs.com"
IMAGE_REF="$REGISTRY/learning/checkout-api:1.4.2-g7f3a21d0c482"

docker login "$REGISTRY"
docker tag checkout-api:build "$IMAGE_REF"
docker push "$IMAGE_REF"
docker buildx imagetools inspect "$IMAGE_REF"
~~~

Replace placeholders with real info, record the digest, and confirm the tag appears under Image Versions.

### Step 7 — Pull and Verify Platform

Pull the image with an authorized identity and check amd64/arm64. If using ACK, verify Pods can pull from private ACR and function properly after rollout.

### Step 8 — GitOps Pull Request

Update the lab manifest/Helm values from the old digest to the new digest; include commit, scan results, owner, and rollback plan in the PR.

### Step 9 — Monitor the Release

Observe Pod readiness, logs, traces, HTTP error rates, and business SLIs in ACK/ARMS/SLS/Prometheus. Do not conclude a release succeeded solely because Deployment Available is true.

### Step 10 — Rollback

In the lab, revert the image digest in the GitOps repository back to the previously verified build. Explain why DB migrations require a separate strategy.

**Acceptance:** Maven verify PASS; image build/run PASS; tag includes Git SHA; repository is private and push succeeded; real digest recorded; pull/CPU platform verified; GitOps PR uses digest; no leaked credentials; security checks and rollback plan in place.

## 19. Self-Check Questions

1. How does a container image differ from a running container?
2. Why use a multi-stage Dockerfile for Java/Spring Boot?
3. Does the EXPOSE instruction automatically create a public Internet listener?
4. Is tag 1.4.2 always immutable? How does a digest help?
5. Does rebuilding the same commit guarantee producing the same digest?
6. Why can't you guess the registry domain for every ACR Personal Edition instance?
7. How does a registry password differ from an Alibaba Cloud console password?
8. How should CI push permissions and ACK pull permissions be separated?
9. Why shouldn't Docker ARG carry API Keys or passwords?
10. Does a tag containing a Git SHA completely prove provenance?
11. How do you verify an image supports ARM64 and AMD64?
12. Why doesn't a successful push guarantee ACK can pull the image?
13. If GitOps uses a mutable tag, what state-drift scenarios can happen?
14. Why shouldn't imagePullSecrets containing credentials be committed to Git?
15. Should scan reports be bound to a tag or a digest?
16. How does retention deleting an active manifest impact rollouts/rollbacks?
17. Does an image rollback automatically revert an RDS schema to the previous version?
18. When docker login returns an x509 error, why shouldn't you disable TLS verification?
19. Which two distinct aspects do digests and image signatures protect?
20. Which metrics prove users are unaffected after a release?

## 20. Summary

~~~mermaid
flowchart TD
    A["Review Git commit"] --> B["Maven tests"]
    B --> C["Multi-stage image build"]
    C --> D["Version tag + metadata"]
    D --> E["Private ACR push"]
    E --> F["Verify digest, architecture, scan"]
    F --> G["GitOps PR by digest"]
    G --> H["ACK pull and rollout"]
    H --> I["Business health / SLO verification"]
    I --> J["Release evidence and rollback target"]
~~~

Five core principles: **build from trusted sources, apply traceable versions, publish with least privilege, deploy via verified digests, and use GitOps with observability to govern rollouts and rollbacks.**

## References

- [Alibaba Cloud ACR — Enterprise Edition push/pull](https://www.alibabacloud.com/help/en/acr/getting-started/use-a-container-registry-enterprise-edition-instance-to-push-and-pull-images): repository, login, tag, push, and pull workflows.
- [Alibaba Cloud ACR — Personal Edition push/pull](https://www.alibabacloud.com/help/en/acr/user-guide/use-a-container-registry-personal-edition-instance-to-push-and-pull-images): endpoint differences between legacy/new instances.
- [Alibaba Cloud ACR — Basic Docker operations](https://www.alibabacloud.com/help/en/acr/getting-started/basic-operations-on-docker): Docker login, push, and pull.
- [Alibaba Cloud ACR — Access credentials](https://www.alibabacloud.com/help/en/acr/user-guide/configure-access-credentials): registry passwords and authentication options.
- [Alibaba Cloud ACR — Build images with Enterprise Edition](https://www.alibabacloud.com/help/en/acr/user-guide/build-images-on-container-registry-enterprise-edition-instances): building from source repositories.
- [Alibaba Cloud ACR — Login/push/pull troubleshooting](https://www.alibabacloud.com/help/en/acr/support/faq-about-errors-of-docker-login-docker-push-and-docker-pull): common errors.
- [Alibaba Cloud ACR — Terms and concepts](https://www.alibabacloud.com/help/en/acr/product-overview/terms): repository, tag, registry address.
- [Alibaba Cloud ACK](https://www.alibabacloud.com/help/en/ack/): deploying and operating Kubernetes on Alibaba Cloud.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating builder and runtime.
- [Docker — Multi-platform images](https://docs.docker.com/build/building/multi-platform/): buildx and multi-architecture manifests.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest, descriptor, and index.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): imagePullPolicy and image digests.
- [Spring Boot — Container Images](https://docs.spring.io/spring-boot/reference/packaging/container-images/index.html): packaging Spring Boot applications.
