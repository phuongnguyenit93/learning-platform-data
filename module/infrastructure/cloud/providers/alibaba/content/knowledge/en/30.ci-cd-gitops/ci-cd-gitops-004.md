# Dependency Scanning, Image Scanning, and Artifact Provenance in CI/CD and GitOps

## 1. Context: A Secure Artifact Is More Than a Working Image

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud, spanning access control, VPC, ECS, OSS, databases, containers, serverless, and monitoring. As applications move to automated deployment on **Container Service for Kubernetes (ACK)**, pipelines must do more than run tests and produce an image. Teams must answer:

- Which **direct and transitive libraries** does the application use? Which versions have known vulnerabilities?
- Do images pushed to the registry contain vulnerable **OS packages**, runtimes, or binaries?
- Which **commit, workflow, and builder** produced the artifact, and could it have been swapped after testing?
- Is the image GitOps is about to deploy the exact image that passed checks and approvals?
- Who has permission to modify workflows, sign artifacts, or update images in production?

**Software supply chain security** protects the chain from source code, dependencies, build steps, artifacts, and container registries to deployment. Three pillars of this lesson:

1. **Software Composition Analysis (SCA):** scanning dependencies, matching vulnerabilities, and identifying safe upgrades.
2. **Image scanning and hardening:** scanning packaged images, shrinking the attack surface, and pushing artifacts to registries by immutable identifiers.
3. **Provenance and integrity:** recording evidence of what source built the artifact, signing/verifying images, and permitting deployment only for vetted artifacts.

This content belongs to the **CI/CD and GitOps** chapter, using the context of a Java Spring Boot application packaged as an OCI image, pushed to **Alibaba Cloud Container Registry (ACR)**, and deployed to ACK via Argo CD or an equivalent GitOps controller. Image scanning, artifact signing, provenance, admission, and logging features in Alibaba Cloud products depend on edition/plan/region; do not assume they are enabled automatically just because a registry or cluster exists.

## 2. Software Supply Chain Diagram Requiring Control

~~~mermaid
flowchart LR
    A["Git repository\nsource + lockfile"] --> B["CI trusted runner\nlint + test + SCA"]
    B --> C["Build OCI image"]
    C --> D["Scan image + generate SBOM"]
    D --> E{"Quality/security gate"}
    E -->|Pass| F["Push image to ACR"]
    E -->|Fail| X["Stop / handle exception"]
    F --> G["Image digest + signature\n+ provenance/attestation"]
    G --> H["PR updating GitOps\nimage@sha256:..."]
    H --> I["Review and policy"]
    I --> J["GitOps controller"]
    J --> K{"Admission\nverify policy"}
    K -->|Pass| L["ACK workload"]
    K -->|Fail| Z["Deny deployment"]
    L -.-> O["Audit, metrics, logs and alerts"]
~~~

The diagram depicts the **target policy flow**. In practice, where SBOM generation/artifact signing occurs can vary: for instance, scanners integrated into ACR or dedicated organizational services. What must never break is the verifiable link across **source revision → build/scan results → image digest → deploy decision**.

### 2.1. Identifying Risks by Stage

| Stage | Risk | Mitigation |
| --- | --- | --- |
| Source | Unreviewed commits, malicious CI workflow edits | Branch protection, review, CODEOWNERS, access control |
| Dependencies | Hijacked packages, typosquatting, transitive vulnerabilities | Lockfiles, SCA, version pinning, trusted package sources |
| Build | Compromised runners, leaked secrets, uncontrolled script downloads | Runner isolation, temporary identities, restricted network/secrets |
| Artifact | Vulnerable images or content altered after scanning | Final image scan, immutable digests, signing/attestation |
| Registry | Overwritten tags, overly broad push/delete rights | Least-privilege ACL/RAM, retention, auditing, digests |
| GitOps | Manifests referencing mutable tags drifting over time | Deploy by digest, PR review, provenance checks |
| Cluster | Someone deploys unapproved images directly | Admission policies, RBAC, auditing, exception controls |

**No scanner catches everything**: SCA mainly matches previously recorded vulnerabilities; image scanning does not guarantee application security in authentication, authorization, data handling, or business logic. Combine code reviews, security testing, and runtime controls.

## 3. Standardizing Inputs for Meaningful Scan Results

A pipeline is non-reproducible if two builds of the same commit pull different dependencies. Before configuring scanners:

1. **Pin source revision:** reviewed commit SHA and branch/tag.
2. **Lock dependencies appropriately:** use lockfiles or traceable dependency management. For Maven/Gradle, govern BOMs, plugins, repositories, and locks where applicable; for npm use package-lock.json with npm ci; for Python use tool-generated lockfiles.
3. **Pin builders:** JDK, Maven/Gradle, Node, scanner versions, Dockerfiles, runner images, and CI actions/plugins.
4. **Pin base images:** prefer digests over tags alone; run a tested digest update cycle.
5. **Separate build from production:** runners use dedicated identities; deployment has restricted permissions and approval gates.
6. **Store metadata:** repository, commit, build ID, builder identity, timestamp, artifact digest, SBOM source, scanner version, and gate results.

### 3.1. Direct and Transitive Dependencies

Suppose an app declares dependency A, which pulls B, which pulls C. If C has a CVE, checking only directly declared packages misses the risk. SCA must analyze the **dependency graph** to its detectable depth while distinguishing **build/test** dependencies from those shipped in the runtime artifact.

In Java, build plugins, annotation processors, and package managers are also part of the supply chain. SCA handles standard application dependencies well, yet may miss binaries fetched outside package managers or custom scripts; inventory extra download steps separately.

### 3.2. Controlling Package Sources and Checksums

- Use only approved repositories/mirrors, avoiding misconfigured proxies that cause **dependency confusion** between internal and public packages.
- Never pipe downloaded network scripts directly into execution without verifying source and integrity.
- Verify toolchain checksums/signatures per organizational procedures; release signing does not substitute for trusting the signer.
- Scope and key CI caches properly. Poisoned caches can cause differing build outputs across runners.
- Pin third-party CI actions by commit SHA or platform-supported pinning mechanisms; review permissions and provenance before upgrading.

## 4. Dependency Scanning with SCA

### 4.1. What Information Does SCA Provide?

SCA typically matches package names/versions against vulnerability databases. A useful finding needs at least:

| Field | Role |
| --- | --- |
| Package and version | Identifies the component |
| Dependency origin | Direct vs. transitive, runtime vs. build-only |
| CVE/GHSA/OSV identifier | Links the vulnerability record |
| Severity/CVSS and scoring source | Prioritization triage; does not replace risk analysis |
| Fixed version if available | Guides upgrade planning |
| Usage context and exploitability | Assesses real-world impact |
| Exception evidence | Approver, expiration, and compensating controls |

**High CVSS does not mean every application is exploitable.** Evaluate whether the package ships at runtime, whether code paths reach the vulnerable function, configuration context, Internet exposure, handled data, and priority signals like active exploitation. Conversely, do not mark something "unaffected" merely because a scanner failed to prove reachability.

### 4.2. Example Source Repository Scan Flow

Hypothetical example for a Spring Boot Maven project:

~~~bash
# Run in the repository on a CI environment with pinned toolchains.
mvn -B -DskipTests package

# Trivy can scan vulnerabilities from supported manifests/lockfiles.
trivy fs --scanners vuln --severity HIGH,CRITICAL --exit-code 1 .
~~~

This is an **initial check layer**. Filesystem scanning depends on Trivy's format detection and version; it does not guarantee discovering all dependencies inside obfuscated or uniquely packaged JARs. For higher confidence, combine Java-ecosystem SCA such as OWASP Dependency-Check or other organization-standardized tools.

Example Maven plugin invocation when a compatible plugin/version is configured in the project:

~~~bash
mvn -B org.owasp:dependency-check-maven:check
~~~

Plugins and CVE databases may need API key/cache configs and custom failure thresholds; in CI, pin the plugin version, control feed updates, and archive reports. Do not treat a newly published advisory as evidence the build itself changed: **vulnerability data evolves over time**.

### 4.3. SCA Gate Policy

An illustrative policy template:

| Finding | Action |
| --- | --- |
| Critical in runtime dependency, fix exists, potentially reachable | Block release; upgrade version or obtain specially approved exception |
| High in runtime dependency | Require triage and fix within SLA; block when policy applies |
| CVE in test-only dependency | Record, evaluate CI runner risk path, prioritize separately from runtime |
| Advisory mismatched with actual version/package | Verify package URL, CPE, upstream; document false positive |
| No fixed version available | Evaluate mitigations, swap packages, isolate functionality; time-bound exception |
| Scanner DB error/failed feed download | Report unreliable scan status; never publish as passed |

These thresholds are **operational examples** that must be tailored to product risk. Never automatically ignore all High/Critical findings just to turn pipelines green.

### 4.4. CVE Remediation Workflow

1. Identify the exact package and the dependency chain introducing it.
2. Check for a fix and assess code compatibility for an upgrade.
3. Assess runtime environment and data exposure impact.
4. Run unit/integration/regression tests with the updated version.
5. Produce a new artifact, re-run SCA and image scans, and never reuse signatures from the old image.
6. If an exception is needed, log ticket, owner, justification, compensating controls, and expiration date.

## 5. SBOM: Software Bill of Materials for Artifacts

A **Software Bill of Materials (SBOM)** describes the components making up software and their relationships. Two common formats are **CycloneDX** and **SPDX**. SBOMs help answer "do we use package X version Y?" when a new CVE drops, even months after release.

An SBOM is useful when it includes:

- Package name, version, package URL (purl), or equivalent identifier.
- Direct/transitive relationships, covering OS, application, and runtime packages detectable by the tool.
- Artifact identifier (especially **OCI digest**) and generator tool version.
- Generating organization/system metadata and timestamp.
- Signatures or integrity mechanisms when stored and transmitted across systems.

### 5.1. Generating an SBOM from an Image

Example using **Syft**:

~~~bash
IMAGE="registry.example.invalid/team/shop-api:dev-test"
syft "$IMAGE" -o cyclonedx-json=sbom.cdx.json
~~~

**registry.example.invalid** is a placeholder; replace it with the real ACR path and built image. **sbom.cdx.json** is a CI artifact to store with proper access control, retention, and association with the image digest.

**Source SBOMs** and **image SBOMs** can differ: the final image omits build dependencies while adding OS packages and the JRE; both views add value. An SBOM is a **component inventory**, not proof that code is vulnerability-free or built from an authorized commit.

### 5.2. Binding SBOMs to Digests, Not Just Tags

A tag like **shop-api:latest** can later point to a different image. When outputting an SBOM, record:

~~~text
repository: registry.example.invalid/team/shop-api
source_commit: <git-commit-sha>
image_digest: sha256:<64-hex-characters>
sbom_format: CycloneDX JSON
scanner_version: <pinned-version>
build_id: <trusted-ci-run-id>
~~~

This metadata is a **template**; replace placeholders before use. To guarantee integrity, save SBOMs in a controlled artifact store and/or generate an attestation bound to the image digest, then verify the attestation signature. Do not treat self-asserted JSON as trustworthy provenance if the builder or file-writing channel can be tampered with.

### 5.3. SBOM vs. Vulnerability Report

| SBOM | Scanner Report |
| --- | --- |
| Present components and versions | Components matched against known advisories |
| Stored for future CVE lookups | Results depend on database state at scan time |
| Supports inventory and release traceability | Supports CVE remediation and release gates |
| Does not assess exploitability itself | Includes severity, but requires reachability analysis |

Store both SBOMs and scan reports alongside the **artifact digest**, commit, and build ID so reports from one version are never misapplied to another.

## 6. Building and Scanning Container Images

### 6.1. Two Risk Layers in an Image

A Java image typically comprises:

1. **Base image:** Linux packages, TLS libraries, JRE/JDK, and runtime config.
2. **Application layer:** JARs, dependencies, configurations, native libraries, and files added by the Dockerfile.

Scanning dependencies pre-build catches issues in the source graph; **scanning the final image** captures what is actually packaged. Trivy, Grype, or equivalent scanners detect supported OS packages and dependencies, though each tool has detection limits and its own advisory feeds.

### 6.2. Minimal Dockerfile for Spring Boot

Assuming a Java build already produced **target/shop-api.jar**:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 target/shop-api.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Checklist items:

- Use a **JRE** instead of a JDK when the runtime does not need build tools.
- Run with a **non-root UID**. Grant write permissions only to specific directories the app needs; avoid making the entire filesystem writable.
- Choose base images from trusted sources and **pin by real digest** in production pipelines—e.g., **FROM repository:tag@sha256:...** after verifying the digest.
- Create **.dockerignore** to keep secrets and extraneous outputs out of the build context.
- Never pass AccessKeys, tokens, or passwords via Dockerfile **ARG/ENV** or layers; if builds need secrets, use approved builder secret mounts.
- Enable read-only root filesystems, drop capabilities, seccomp, and Kubernetes liveness/readiness probes once application compatibility is verified.

Minimal, non-root images reduce attack surface but do not prove zero CVEs. Re-run tests and scans every time the base image updates.

### 6.3. Scanning Images Before Pushing to ACR

Pipeline shell example, assuming Docker and Trivy are installed at pinned versions:

~~~bash
IMAGE="registry.example.invalid/team/shop-api:commit-abcdef"

docker build --pull -t "$IMAGE" .

# Save report for review; this command only generates JSON.
trivy image --format json --output image-scan.json "$IMAGE"

# Illustrative severity-based gate.
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE"
~~~

Trivy pulls CVE data from an updated database; configure caches and trusted data sources. Exit code **1** on the gate command indicates findings matching policy (or tool error depending on scenario); pipelines must distinguish **scan succeeded and found CVEs** from **scanner failed to execute**.

Do not enable flags like **--ignore-unfixed** by default just to pass: lacking a patch does not eliminate risk. If an organization accepts ignoring certain findings conditionally, track an exception list with review dates.

### 6.4. Checking Misconfigurations and Secrets in Images

Beyond CVEs, check for:

- Containers running as root, unnecessary writable filesystems.
- Exposed ports or packages/tools introducing unnecessary risk.
- Secrets, access keys, or production config files copied into images.
- Dockerfiles downloading unchecksummed binaries, using drifting tags, or executing scripts from unverified URLs.
- EOL packages and runtimes.

Scanners offer misconfiguration and secret scanning depending on the tool. Distinguish scan results from runtime testing and cluster RBAC; a CVE-free image can still be exploited via application logic flaws.

## 7. Alibaba Cloud Container Registry (ACR) in the Defense Chain

**ACR** stores and distributes container images/artifacts for Alibaba Cloud workloads. On supported editions/features, the Alibaba Cloud ecosystem also offers vulnerability scanning, image governance, and security integration via products like **Security Center**. Verify exact edition, region, RAM permissions, quotas, image scanning policies, and reporting behavior before relying on built-in features.

### 7.1. Configuring the Registry with Least Privilege

- Create clear namespaces/repositories per application group and environment.
- Grant **push** permissions to trusted CI identities; ACK workloads usually need **pull** only.
- Use private/VPC endpoints when supported and network-appropriate to reduce Internet exposure.
- Protect release versions, restricting tag overwrite/deletion and configuring retention per registry capabilities.
- Enable auditing, alert on anomalous activity, and correlate who pushed/deleted artifacts.
- Configure image scanning per plan capabilities; if service scanning does not cover an artifact, enforce CI scanning as a mandatory step.

A registry can hold tags and digests for the same image. **Tags are mutable labels**, whereas **SHA-256 digests** identify manifest/artifact content in an OCI registry under distribution semantics. For reproducible deployments, GitOps manifests should use gated digests.

### 7.2. Push and Digest Retrieval Flow

In CI, after scanners pass and ACR authentication succeeds via an approved mechanism:

~~~bash
IMAGE="registry.example.invalid/team/shop-api:commit-abcdef"
REPOSITORY="registry.example.invalid/team/shop-api"

docker push "$IMAGE"

# Example using crane to retrieve the digest from the registry after pushing.
DIGEST=$(crane digest "$IMAGE")
IMAGE_REF="$REPOSITORY@$DIGEST"
printf 'Image release: %s\n' "$IMAGE_REF"
~~~

Tag **commit-abcdef** is illustrative; in practice use full commits or conflict-free build IDs and control tag overwrites. **crane** is an external utility that must be installed/pinned in the runner. Once the digest is captured, all signing, attesting, and GitOps updates must use this exact **IMAGE_REF** so tag drift between steps cannot occur.

For **multi-architecture manifest lists/indexes**, the index digest differs from per-platform image digests. Scan/sign/verify workflows must specify which target is checked and define policies for architectures running in ACK.

## 8. Artifact Provenance: Proving Build Origin

**Provenance** records **which artifact was built, by which builder, from which source, with which parameters and process**. Standard attestations often follow the **in-toto** model and **SLSA** provenance schema to supply machine-verifiable policy evidence.

### 8.1. Key Provenance Fields

| Component | Meaning |
| --- | --- |
| Subject artifact digest | Exact artifact being attested |
| Source repository + commit | Source code of the build |
| Build definition | Workflow and build steps used |
| Builder identity | System/identity that executed the build |
| Build invocation | Build ID, timestamp, public-safe parameters |
| Materials/dependencies | Build inputs or references when schema supports |
| Signature / trust root | Verifies who issued the attestation and detects tampering |

Example metadata snippet **that is not a signed attestation**:

~~~json
{
  "subject": "registry.example.invalid/team/shop-api@sha256:<digest>",
  "source_revision": "<full-git-commit>",
  "builder": "<trusted-builder-identity>",
  "build_run": "<ci-run-id>",
  "scanner": "<tool-and-version>"
}
~~~

Arbitrary JSON written by anyone does not prove origin. To serve as a release gate, metadata must be emitted by a **trusted** build process, specify the right subject digest, be signed/attested under the organization's trust model, and have the verifier validate the **issuing builder's identity**—not merely mathematical signature validity.

### 8.2. Differences Between Signatures, SBOM, and Provenance

| Evidence | Question Answered | What It Does Not Prove |
| --- | --- | --- |
| Image digest | Are these the exact referenced manifest/artifact bytes? | Who built it or whether it is secure |
| Image signature | Did a trusted identity/key sign this digest? | That the image has zero CVEs |
| SBOM | Which packages are in the image per the tool? | That each package is safe or the build is trustworthy |
| Scan result | What did the scanner find against its DB/policy at scan time? | That all risk is eliminated |
| Build provenance | Which source/workflow/builder created the artifact per attestation | That the builder is safe if the trust model is flawed |
| Admission decision | Did the image meet active rules before entering the cluster? | That runtime can never be exploited |

Signatures and provenance only hold value when bound to an **artifact digest**. Rebuilding the same source commit can change the digest, requiring fresh evidence for the new artifact.

### 8.3. SLSA and Trust Levels

**SLSA (Supply-chain Levels for Software Artifacts)** is a framework for raising build chain assurance. Requirements and levels depend on the specification version; read the exact target version when adopting. In practice:

1. Reduce the ability to modify workflows without authorization.
2. Separate build permissions from deploy permissions and evidence issuance.
3. Capture provenance **automatically from a builder with verifiable identity**.
4. Attest both subject digest and source revision.
5. Verifiers accept only allowlisted builders/sources/workflows.
6. Avoid relying on self-reported data from a potentially compromised runner.

Provenance can verify that artifact creation met specific criteria, yet **never replaces SCA, image scanning, and application testing**.

## 9. Image Signing and Verification with Sigstore Cosign

**Cosign** is a Sigstore ecosystem tool supporting signing and verifying OCI images and attestations. Two common approaches:

- **Key-managed signing:** uses securely managed keys, optionally integrated with KMS if supported by tooling and environment. Requires signing permissions, rotation lifecycle, and key-compromise procedures.
- **Keyless signing:** uses CI OIDC identity and short-lived certificates under Sigstore workflows; verifiers must assert expected **OIDC issuer and certificate identity**, not just signature validity.

### 9.1. Digest Signing Example

Assuming the image was pushed to ACR and **IMAGE_REF** holds the exact repository@sha256:digest:

~~~bash
# Run only on CI with release authority and valid OIDC identity.
cosign sign --yes "$IMAGE_REF"
~~~

This is a **keyless** example in an environment configured for identity support. If the runner lacks OIDC or cannot reach required verification/transparency services, it may fail; organizations can use KMS keys or other approved signing schemes. Never put private keys in repositories or unprotected CI variables.

### 9.2. Identity-Bound Keyless Verification Example

Assuming the release pipeline lives in GitHub Actions with an explicitly permitted repository and workflow:

~~~bash
cosign verify \
  --certificate-identity \
    "https://github.com/example-org/shop/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer \
    "https://token.actions.githubusercontent.com" \
  "$IMAGE_REF"
~~~

**example-org/shop** is a dummy value; substitute your real CI identity. Other CI systems have different OIDC issuers/certificate identities—never copy this command verbatim expecting to verify signatures from Codeup, Jenkins, or runners using different identities. For key-based signing, use the corresponding verification method trusting the right public key.

**Important:** cosign verifying an image signature does not verify provenance's allowed source commit/workflow, nor that the scan gate passed. When using attestations, **verify attestation + predicate + signer identity + subject digest + policy contents**.

### 9.3. Avoiding Common Mistakes

- Signing a **mutable tag** instead of a digest, then deploying after the tag changes.
- Accepting "a valid signature from anyone" rather than pinning the release identity.
- Signing an image that failed scans or differs from the tested digest.
- Generating provenance via a self-written file inside an unprotected job.
- Allowing the same account to edit main, edit workflows, sign images, and deploy to production without review.
- Storing private keys in broadly shared secrets or printing key data to logs.
- Lacking a trust-revocation process when a signer or runner is compromised.

## 10. GitOps: Turning Vetted Artifacts into Authorized Deployments

In GitOps, the cluster syncs from desired state in Git. Controllers like **Argo CD** watch manifest/Kustomize/Helm repositories and apply changes to ACK. To stop tags from drifting after review, manifests must reference **images by digest**.

### 10.1. Kubernetes Manifest Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      containers:
        - name: shop-api
          image: "registry.example.invalid/team/shop-api@sha256:<digest-64-hex>"
          ports:
            - containerPort: 8080
~~~

Replace **<digest-64-hex>** with the real digest before applying. Even if tags are used during build workflows, **production GitOps manifests** should be updated with scanned and signed digests.

### 10.2. Secure Promotion Workflow

1. CI runs tests and SCA on reviewed commits.
2. CI builds the image, scans the final image, and generates an SBOM.
3. If gates pass, CI pushes to ACR, retrieves the digest, and generates/signs evidence using an authorized identity.
4. A bot or operator opens a **PR against the GitOps repository** changing the target environment's image digest.
5. The PR displays old/new digests, source commit, links to scan results, SBOM/provenance, and release identity.
6. Reviewers verify policy and approve the PR; the GitOps controller syncs using environment-scoped permissions.
7. An **admission policy** in ACK validates the image before accepting Pods, per your deployed solution.
8. Post-rollout, monitor health, error rates, latency, replica counts, and ability to roll back to a known-good digest.

Argo CD is a **state reconciliation controller**, not an automatic signature or CVE verifier. To enforce policies, integrate admission controllers (e.g., Kyverno, OPA Gatekeeper with image verification, or another supported solution) and manage policies as code. Specific CRDs/fields/configs vary by admission controller version, so check docs before applying.

### 10.3. What an Admission Policy Should Check

| Condition | Objective |
| --- | --- |
| Image comes from an allowed registry/repository | Block unmanaged artifact sources |
| Image is pinned by digest | Prevent tag drift |
| Valid signature from a trusted signer | Verify integrity and release identity |
| Provenance subject matches image digest | Prevent substituting evidence from another artifact |
| Source repo/branch/workflow/builder in allowlist | Block unapproved build sources |
| SBOM/scan attestation meets policy if used | Bind security checks to releases |
| Namespace/image/time-bound exceptions | Allow emergency handling with minimized blast radius |

Policy engines must be configured to **deny or properly govern** missing evidence. Also design webhook/policy engine high availability and authorized break-glass recovery paths so verification outages do not lock down the entire cluster.

## 11. Sample CI Pipeline Across Verification Gates

The shell snippet below illustrates **pipeline logic** on an authorized runner with Maven, Docker, Trivy, Syft, crane, and cosign installed. These commands are not a complete workflow: ACR login, tool pinning, OIDC/KMS permissions, source checkout, and opening GitOps PRs are implemented by your CI platform.

~~~bash
set -euo pipefail

# A. Check source code, dependencies, and tests
mvn -B clean verify
trivy fs --scanners vuln --severity HIGH,CRITICAL --exit-code 1 .

# B. Build image and scan final artifact
IMAGE="registry.example.invalid/team/shop-api:commit-abcdef"
REPOSITORY="registry.example.invalid/team/shop-api"
docker build --pull -t "$IMAGE" .
trivy image --format json --output image-scan.json "$IMAGE"
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE"
syft "$IMAGE" -o cyclonedx-json=sbom.cdx.json

# C. Publish only after gates above pass
docker push "$IMAGE"
DIGEST=$(crane digest "$IMAGE")
IMAGE_REF="$REPOSITORY@$DIGEST"

# D. Sign digest in CI with appropriate OIDC/key policy
cosign sign --yes "$IMAGE_REF"

# E. Subsequent pipeline steps:
# - Generate/store provenance from trusted builder bound to IMAGE_REF
# - Verify scan, SBOM, attestation, and identity per policy
# - Open GitOps PR to update IMAGE_REF
printf 'Approved candidate image: %s\n' "$IMAGE_REF"
~~~

**Important prerequisites before copying:** image names, build inputs, certificate identities, registry auth, and provenance generation commands must be filled in by your project team. **mvn clean verify** may produce a JAR named differently from **target/shop-api.jar** in this lesson's Dockerfile; align artifact names in the build script. The shell snippet intentionally stops at **release candidate** without auto-creating PRs or applying to production without review.

### 11.1. Defining Each Gate's Status

| Gate | PASS | FAIL |
| --- | --- | --- |
| Unit/integration tests | Meets test thresholds | Failures or unable to run |
| Dependency SCA | No policy-violating findings, or valid exception | Policy-violating CVEs, scanner missing required data |
| Image scan | Final image passes policy | CVEs/secrets/misconfigs violate policy |
| SBOM | SBOM generated matching image/version | Missing SBOM or metadata mismatches digest |
| Provenance | Trusted builder, source, workflow, and subject digest verified | Missing evidence or unauthorized signer/builder |
| Image signature | Matches digest and identity | Missing/invalid/unallowlisted signature |
| GitOps review | PR approved, manifest pins digest | Mutable tag used, missing review or evidence |
| Admission | Image satisfies namespace/cluster policy | Untrusted source, wrong digest, or invalid attestation |

Clearly distinguish **scanner failed** from **scanner passed, no findings**. If the CVE database fails to download yet the pipeline marks it green, gate quality silently degrades.

### 11.2. Avoiding Over-Privileged CI

Pipelines should separate permissions:

- **Test/scan job:** needs no registry push or cluster deploy rights.
- **Publish job:** pushes only to the required ACR repository on approved release branches/tags.
- **Sign/attest job:** holds signing rights only from trusted environments and workflows; attests the exact image digest.
- **GitOps update job:** opens PRs on the config repo without bypassing branch protection.
- **GitOps controller:** namespace/resource-scoped deploy rights; never grant cluster-admin for every workload.

Applications running on ACK only need appropriate **image pull** permissions. Never inject ACR push accounts into production Pods.

## 12. Operating Vulnerability Risk, Exceptions, and Supply Chain Incidents

### 12.1. From CVE Detection to Patching

Every finding needs an **owner, priority, deadline, remediation status, and re-scan evidence**. Do not rely solely on CVE counts; an actively exploited High on a public service may matter far more than dozens of Mediums unreachable at runtime.

A triage backlog can classify findings as:

| Severity | Sample Decision |
| --- | --- |
| Active exploitation on public endpoint | Emergency priority; consider temporary isolation/blocking |
| Critical/High with fix, runtime affected | Upgrade dependency/base image, test, and rebuild |
| No fix available, mitigations exist | Record compensating controls, owner, early review |
| Confirmed false positive | Document upstream reference and time-bound exception |
| Affects build tooling only | Assess CI runner, permission, and secret risks; still remediate |

**VEX (Vulnerability Exploitability eXchange)** communicates technical impact assessments for vulnerabilities rather than serving as an arbitrary "ignore CVE" label. It requires technical justification and accountable ownership.

### 12.2. Controlled Exception Process

Approve exceptions only when containing:

1. **Specific artifact/package/CVE or policy**, never blanketing an entire severity level.
2. **Technical rationale and risk level** backed by evidence.
3. **Owner and independent approver** for high risks.
4. **Compensating controls** such as reduced privileges, network restrictions, or disabling risky features.
5. **Expiration date**, pre-expiry warnings, and mandatory re-scans.
6. **Environment scope**: dev cannot self-approve exceptions for prod.

Do not hardcode permanent exceptions into scanner CLIs as flags ignoring all findings. If a policy accumulates too many exceptions, revisit threshold definitions and dependency upgrade strategies.

### 12.3. Responding to Tampered Images or Compromised Signers

1. Halt releases from suspect workflows/identities; preserve forensic evidence.
2. Identify image digests, registry repositories, and clusters/namespaces running those digests.
3. Revoke compromised push/sign rights and remediate workflows/runners/secrets per actual scope.
4. Re-verify the chain of custody for deployed images.
5. Perform controlled rollback to a known-good **and verified** digest.
6. Rebuild from a clean builder, scan, re-sign, update GitOps, and tighten admission policies as needed.
7. Preserve a timeline from Git audits, CI logs, ACR audits, ACK events, and enabled observability systems.

Rolling back to a signed image containing known vulnerabilities is not automatically safe. Weigh exploitation risk alongside system availability.

## 13. Pipeline Observability, Compliance, and Cost Control

On Alibaba Cloud, leverage signals from **ACR**, enabled security/scan features, CI logs, Kubernetes audit logs, and observability services like **Simple Log Service (SLS)**, **CloudMonitor**, or other suitable products. Verify specific integration capabilities on your account.

### 13.1. Operational Metrics to Track

| Metric | Meaning |
| --- | --- |
| Percentage of artifacts with SBOM | Inventory coverage |
| Percentage of images scanned and signed | Release gate enforcement |
| Time from CVE disclosure to patch | Risk-reduction velocity |
| Open Critical/High findings vs. SLA | Real security backlog |
| Scan failure rate from tool/DB issues | Pipeline reliability |
| Overdue exceptions count | Unreviewed risk debt |
| Workload percentage pinned by digest | Deployment reproducibility |
| Admission denials by reason | Detection of invalid images/manifests |
| Build + scan + verify duration | Impact on delivery speed |

Do not speed up slow builds by turning off scanners. Instead, layer checks: fast scans on PRs, final image scans on releases, and **periodic re-scans** of deployed digests whenever CVE databases update.

### 13.2. Budgeting

Cost drivers include:

- CI runners, CPU/memory/disk for building and scanning.
- Network traffic to advisory DBs and registries, cache storage.
- Storage and requests for images/SBOMs/attestations in ACR/OSS or artifact stores.
- Image security scanning and vulnerability management features per edition/plan.
- Retaining CI logs, registry audits, and ACK audit logs.
- Operational overhead for policy engineering, false-positive triage, and dependency upgrades.

When deploying operationally, check Alibaba Cloud pricing **for your exact region, edition, and effective date**. Scanning a 2 GB image versus a 200 MB image carries different overhead; costs cannot be extrapolated solely from pipeline counts.

### 13.3. Separating Responsibilities to Prevent Governance Gaps

- Developers are responsible for dependency/source fixes.
- Platform teams own CI templates, runners, registry IAM, image policies, and GitOps controllers.
- Security teams define risk thresholds, policies, exceptions, and monitoring.
- Release owners approve promotions and bear rollback accountability.

Each group needs sufficient data to verify decisions without sharing credentials or granting everyone write permissions.

## 14. Lab Exercise: Implementing an Artifact Verification Chain

**Assignment:** Using a sample Spring Boot application deployed on ACK, build a pipeline producing an OCI image in ACR with SCA, image scanning, SBOM, signing, and digest-based GitOps promotion. Live production deployment is unnecessary; run in an approved lab account and namespace.

### Step 1 — Preparation

Create source and GitOps repositories; create appropriate ACR namespaces/repositories and configure a CI identity with minimal required permissions. Pick a runner with pinned Maven/Docker/Trivy/Syft/Cosign/Crane versions; review image tag/retention rules.

### Step 2 — Run SCA

Use a Maven project with locked or clearly versioned BOMs/dependencies. Run SCA and save an organization-accepted JSON/HTML report. Introduce a test dependency with a known advisory on a lab branch to test the gate **without promoting the vulnerable build to real environments**. Inspect the report to understand why it triggered.

### Step 3 — Build, Scan, and Generate SBOM

Build the image on a controlled runner, scan the final image, and export a CycloneDX SBOM. Record **commit SHA**, **build ID**, image name, image digest, and scanner version. If the gate fails, the pipeline must not push the image to the release repository.

### Step 4 — Push and Sign

Push to ACR, capture the digest from the registry, and sign that exact digest via OIDC or an appropriate KMS policy. Verify the signature against the right issuer/certificate identity or public key. If your organization uses a trusted builder generating SLSA provenance/attestations, verify the subject digest alongside the builder/source/workflow allowlist.

### Step 5 — Update GitOps

Open a PR replacing the digest in the lab environment manifest. Reviewers inspect links to scan/SBOM/commit/provenance. After merging, the GitOps controller syncs to ACK; admission policies reject invalid signatures/sources if enabled.

### Step 6 — Simulate Rejection Cases

Test **in an authorized lab environment**:

1. Image referenced by a mutable tag instead of a digest.
2. Image digest differing from the signed digest.
3. Image from an unallowlisted registry.
4. Image with CVEs exceeding policy thresholds or a failed scanner execution.
5. Attestation with an unauthorized signer/source.

Record rejection reasons; never relax rules just to "let production pass." Restore the manifest and confirm workload stability.

### Step 7 — Handover

| Item | Required Evidence |
| --- | --- |
| SCA | Direct/transitive dependency report, findings, and remediation |
| Image scan | Final image report by digest, gate outcome |
| SBOM | CycloneDX or SPDX bound to release digest |
| Registry | Image stored in ACR with proper push/pull permissions |
| Integrity | Signature verification against authorized signer identity |
| Provenance | Verified trusted builder, source revision, and subject digest |
| GitOps | PR changing image digest, review, sync status |
| Admission | Evidence of both allowed and denied test cases |
| Operations | Alerts, logs, owner, time-bound exceptions, and rollback plan |

## 15. Common Mistakes

1. **Scanning only dependency manifests:** misses base images, JRE/OS packages, and build-time binaries.
2. **Scanning images only by tag:** tags get overwritten, severing the scan result from what actually deploys.
3. **Trusting CVSS blindly:** ignores runtime exposure, reachability, real exploits, and available fixes.
4. **Not saving SBOMs:** leaves teams unable to identify which past releases contain newly disclosed CVEs.
5. **Marking scans passed when the scanner errors:** lets pipelines proceed without security evidence.
6. **Signing artifacts before checking them:** signatures prove who signed, not that the artifact is clean.
7. **Verifying signatures without identity constraints:** accepts artifacts signed by outsiders.
8. **Self-generating provenance JSON and calling it trusted:** fails to guarantee metadata originated from a trusted builder.
9. **Giving CI permissions to deploy directly to production:** creates high risk if workflows or secrets are compromised.
10. **Not enforcing at the cluster:** users with Kubernetes access can bypass GitOps if admission/RBAC allows it.
11. **Granting unexpired exceptions:** weaknesses persist indefinitely.
12. **Never re-scanning running images:** new CVEs can be published after release.

## 16. Pre-Production Pipeline Checklist

- [ ] Branch protection, reviews, and workflow/source edit controls are enabled.
- [ ] Dependencies are version-managed and source-verified, covering both direct and transitive packages.
- [ ] SCA has explicit policies, archives reports, and separates scanner errors from findings.
- [ ] Final OCI images build on trusted toolchains with minimal privileges and pass policy scans.
- [ ] SBOMs are generated from final artifacts, stored by digest, and retrievable later.
- [ ] Release images in ACR have clear digests, least-privilege push/pull rights, and auditing.
- [ ] Signatures/attestations are created by trusted release identities; verifiers check identity and issuer/keys.
- [ ] Provenance captures source, workflow, builder, and subject digest; verified against policy.
- [ ] GitOps PRs use image@sha256:digest, undergo review, and link to gate results.
- [ ] ACK enforces appropriate RBAC/admission policies to curb out-of-band deployments.
- [ ] Time-bound exception processes, CVE remediation SLAs, signer revocation, and tested rollbacks exist.
- [ ] Scan coverage, deployed images, new CVEs, admission denials, and costs are monitored.

**Conclusion:** Securing CI/CD supply chains on Alibaba Cloud requires linking **dependency scan → image scan → SBOM → digest → signature/provenance → GitOps review → admission** into a continuous chain of evidence. An artifact should reach ACK only when the team can prove **which exact build it is, where it came from, which controls it passed, and who approved it**.

## Reference Material

- [Alibaba Cloud Container Registry](https://www.alibabacloud.com/help/en/acr/)
- [Alibaba Cloud Security Center](https://www.alibabacloud.com/help/en/security-center/)
- [Terraform / Infrastructure as Code does not replace supply chain controls](https://developer.hashicorp.com/terraform)
- [SLSA: Supply-chain Levels for Software Artifacts](https://slsa.dev/)
- [Sigstore Cosign](https://docs.sigstore.dev/)
- [CycloneDX](https://cyclonedx.org/)
- [SPDX](https://spdx.dev/)
- [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/)
- [Trivy documentation](https://trivy.dev/latest/docs/)
- [Syft](https://github.com/anchore/syft)

Verify the guidance above against the exact tool versions and Alibaba Cloud capabilities in use before deploying to live systems.
