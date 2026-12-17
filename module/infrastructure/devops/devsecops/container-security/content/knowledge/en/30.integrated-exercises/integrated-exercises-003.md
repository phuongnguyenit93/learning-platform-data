# Generating SBOMs, Scanning Images, and Planning Vulnerability Remediation

A container image can build successfully, run stably, and carry a valid signature, yet still contain libraries with critical vulnerabilities or an OS base that no longer receives patches. Conversely, a scanner can report hundreds of findings without showing which findings actually affect the workload, have a reachable execution path, or have already been backported by the vendor. A DevSecOps team needs a workflow connecting **artifact identification → SBOM generation → scanning the exact digest → risk analysis → remediation planning → rebuilding/re-verifying → controlled release → runtime verification**.

This integrated exercise belongs to the **Integrated Exercises** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It walks learners through a simulated capstone closely reflecting daily work across platform, application, and security teams. Learners build a software component inventory, generate SBOMs in open standards, scan images, distinguish CVEs from EOL, prioritize remediation by real-world impact, construct a remediation backlog, verify the post-fix image, and prepare release evidence.

> **Guiding Principle:** Scanner results are meaningful only when you know the exact **image digest, platform, SBOM, scanner version, CVE database, policy, and scan timestamp**. Never scan one tag and deploy a different digest. Never treat "0 findings" as absolute proof of safety. Never alter a report to turn a finding into PASS.

## Learning Objectives

After this lesson, you can:

1. Describe the end-to-end flow from source/build to SBOM, vulnerability scan, risk triage, remediation, and workload verification.
2. Distinguish image tag, image ID, OCI manifest digest, multi-architecture index digest, and platform-specific child digest.
3. Generate SBOMs using Syft or an equivalent tool in **SPDX** or **CycloneDX**, checking metadata, component coverage, and binding to a specific image.
4. Scan images with Trivy or an organization-approved scanner, recording scanner version, vulnerability DB age, configuration, and raw reports.
5. Evaluate findings based on CVSS, KEV, EPSS, reachability, exploitability, fix availability, exposure, workload privileges, and business impact.
6. Distinguish `NOT_AFFECTED`, `FIXED`, `MITIGATED`, `UNDER_INVESTIGATION`, and false positives; understand VEX as supplemental information requiring evidence.
7. Write a remediation plan with owner, deadline, package/base image upgrade approach, compatibility testing, rollback, and closure criteria.
8. Connect image scanning to signatures/provenance, registry promotion, Kubernetes admission, and runtime inventory.
9. Execute safe labs using approved images and synthetic finding data; never pull/run intentionally malicious images or exploit vulnerabilities.
10. Submit an evidence package with hashes, manifest, test results, and a `PASS / FAIL / INCONCLUSIVE / ACCEPTED_RISK` verdict aligned with scope.

## 1. Capstone Problem and Scope

### 1.1 Simulated Scenario

You are part of the DevSecOps team responsible for the **`invoice-api`** service. A release candidate is about to be promoted from a staging registry to production. The pipeline reports the image built successfully, but the security scan shows numerous findings. Some findings reside in the base OS and others in application dependencies. The application team wants to release early; the security team needs to know:

- Which exact image is being evaluated?
- Does the SBOM list all relevant components?
- Which findings affect the image, and which affect the running workload?
- Are any CVEs actively exploited in the wild or do they have available patches?
- Can individual packages/base images be upgraded, or is a runtime/framework upgrade required?
- How do we prove the remediated image was re-scanned and signed?
- Do admission/runtime controls prevent deploying an old digest by mistake?

**Data in this scenario is synthetic.** Service names, images, digests, CVEs, timestamps, and finding IDs do not represent any real product or vulnerability. Do not use these illustrative strings to file production tickets.

### 1.2 Scope of Work

```mermaid
flowchart TD
    A["Source + lockfiles + Dockerfile"] --> B["Build image"]
    B --> C["Identify image/index/platform digest"]
    C --> D["Generate SPDX/CycloneDX SBOM"]
    C --> E["Vulnerability scan"]
    D --> F["Correlate components + findings"]
    E --> F
    F --> G["Risk triage + VEX/exception if any"]
    G --> H["Remediation backlog + owner/deadline"]
    H --> I["Fix source/base/dependency"]
    I --> J["Rebuild + SBOM + rescan"]
    J --> K["Sign + provenance + registry promotion"]
    K --> L["Kubernetes admission + rollout"]
    L --> M["Runtime imageID + monitoring + evidence"]
```

This is an iterative cycle. If remediation alters the dependency graph, the **SBOM must be regenerated**; never attach an old image's SBOM to a new image. If the scanner database updates, new findings may appear even when the digest is unchanged—record both sets of results.

### 1.3 Deliverables

| Deliverable | Minimum Contents | Consumers |
| --- | --- | --- |
| Artifact identity record | Registry/repository, reference tag, digest, platform, build ID | CI, registry, release |
| SBOM | SPDX or CycloneDX, component/version, supplier/license where present | App, supply-chain security |
| Scan report | Scanner/version, DB timestamp, policy, findings, raw output | Security/SOC |
| Risk register | Finding, asset, severity, exploitability, reachability, owner | Product/security owner |
| Remediation plan | Action, owner, deadline, dependencies, rollback | Engineering/SRE |
| Verification package | New digest, SBOM/scan, signature/provenance, test result | Release approver |
| Runtime evidence | Deployment refs, Pod UID, imageID, node/platform, admission outcome | Platform/SOC/audit |

## 2. Environment Setup and Safety Rules

### 2.1 Lab Scope

The hands-on exercises use only:

- Local machine or lab/staging cluster authorized by its owner.
- **Organization-approved** images or images built by the learner from approved base images.
- Synthetic finding datasets and sample manifests provided by the lesson.
- Scanner/SBOM tools installed from trusted sources, with pinned/recorded versions.
- A dedicated evidence directory with restricted access; no kubeconfig, tokens, private keys, or real Secrets.

Never pull intentionally malicious images, run exploit PoCs, scan production registries/clusters, or attempt privilege escalation. If an approved base image is unavailable or the scanner DB fails to download, record `INCONCLUSIVE` instead of switching to an unverified image/source.

### 2.2 Tool Verification

Example on Bash (Linux/macOS/WSL):

```bash
set -euo pipefail

docker version
docker context show
syft version
trivy --version
kubectl version --client
```

Not every lab requires every tool. If the cluster uses containerd/CRI-O, the local Docker CLI does not represent node runtimes. Record the exact tools and versions actually used; never rely on outputs from an unapproved tool.

### 2.3 Environment Variables and Sensitive Data

- Never place registry tokens, cloud credentials, or private signing keys in `Dockerfile`, `ARG`, `ENV`, command history, or evidence reports.
- If a build needs private packages, use BuildKit secret mounts per internal guidance; verify the secret does not enter image layers or SBOMs.
- Never store full `docker inspect`, `kubectl get pod -o yaml`, or environment dumps in public artifacts.
- Use synthetic credentials/markers in labs. If a real credential is found written to a layer, treat it as an incident requiring revocation/rotation and evidence handling.

## 3. Identifying the Image Before Generating SBOMs and Scanning

### 3.1 Tag, Image ID, and Digest Are Not Interchangeable

| Identifier | Meaning | Limitation |
| --- | --- | --- |
| Tag (`:release`) | Mutable reference name | Does not guarantee pointing to the same artifact over time |
| Docker image ID | Identity of image config/content per Docker | Does not necessarily equal the registry manifest digest |
| OCI manifest digest | Digest of a specific image manifest | May be a platform-specific manifest |
| OCI image index digest | Digest of a multi-architecture manifest list | Nodes may run different child manifests |
| Kubernetes `image` | Reference in Pod spec | Expresses desired reference |
| Kubernetes `imageID` | Runtime-reported identity | Format depends on CRI; must normalize before comparing |

**Rule:** Generate SBOMs and scan from the exact artifact to be released; record digest and platform. For multi-arch images, verify coverage across every platform the cluster can schedule.

### 3.2 Inspecting an Authorized Local Image

Read-only command example:

```bash
docker context show
docker image ls --digests

# Thay bằng image local do bạn sở hữu trong lab.
IMAGE_REF="invoice-api:lab-candidate"
docker image inspect "$IMAGE_REF" \
  --format 'ID={{.Id}} CREATED={{.Created}} REPO_DIGESTS={{json .RepoDigests}}'
```

If `RepoDigests` is empty, the local image has no recorded registry digest yet. You can practice generating local SBOMs/scans to learn the workflow, but **you may not claim production digest verification**. After pushing to an authorized staging registry, retrieve the digest from the registry response and repeat the SBOM/scan against that digest.

### 3.3 Verifying the Same Artifact End-to-End

Record at minimum:

- Git commit and build run ID/attempt.
- Dockerfile/build context revision and base image digest.
- Image repository and immutable digest.
- OS/architecture of the inspected manifest.
- SBOM file hash, format, generator version.
- Scanner version, database timestamp, flags/policy.
- Registry promotion record and signature/provenance reference.
- Kubernetes desired image reference and runtime `imageID` post-deploy.

If any link fails to match, mark `GAP` and investigate before release.

## 4. SBOM: Software Component Inventory

### 4.1 What Is an SBOM and What Does It Help With?

A **Software Bill of Materials (SBOM)** is an inventory of components making up a software artifact. Depending on the tool and metadata sources, an SBOM can include:

- Package/component names and versions.
- Package URL (PURL), supplier/publisher, and identifiers.
- Dependencies/relationships between components.
- Licenses, checksums, and external references when available.
- Metadata about the SBOM generator tool, timestamp, target artifact, and format.

SBOMs support inventorying, vulnerability matching, license review, incident response, and impact analysis when a library gets a new advisory. **An SBOM is not a safety certification**: components may be omitted, versions inaccurate, dependency relationships incomplete, or build data altered.

### 4.2 SPDX and CycloneDX

| Format | Focus | Notes |
| --- | --- | --- |
| **SPDX** | Standard for exchanging component/license/supply-chain info | Has multiple versions and serial/document namespaces; validators must match version |
| **CycloneDX** | BOM for software/hardware/services and security use cases | Includes metadata, components, dependencies, vulnerabilities depending on schema/version |

Do not pick a format merely because a scanner supports it. Check schema version, required fields, encoding, generator, target digest, and downstream tool import compatibility.

### 4.3 Container SBOM Layers

An image may contain:

1. OS packages from distribution repositories.
2. Language packages (npm, pip, Maven, NuGet, Go modules, gems...).
3. Shared libraries/runtime dependencies.
4. Binaries or application artifacts copied from a build stage.
5. Components vendored/embedded into executables or bundles.
6. Metadata about the base image, build provenance, and platform.

A scanner unable to read a package manager database may miss OS packages; an SBOM generator may read package metadata yet fail to identify an embedded binary's version. Combine **SBOM generation, scanners, source lockfiles, and build provenance** to assess coverage.

### 4.4 When to Generate SBOMs

- **Source/build-time SBOM:** Useful for knowing dependencies declared or used during build.
- **Image SBOM:** Describes components detected inside the final container artifact.
- **Runtime context:** Reconcile what actually runs—never assume the built image is the deployed image.

For releases, prioritize the SBOM bound to the **final image's digest**; you can also retain source SBOMs to compare build vs. runtime and explain build-only components excluded from the final stage.

## 5. Generating SBOMs with Syft

### 5.1 Selecting the Right Target

Syft can catalog local images or image references the user is permitted to access. The example below uses an image already present on the lab machine:

```bash
set -euo pipefail

IMAGE_REF="invoice-api:lab-candidate"
syft version
docker image inspect "$IMAGE_REF" --format '{{.Id}}'

syft packages "$IMAGE_REF" \
  -o cyclonedx-json=sbom.cdx.json

syft packages "$IMAGE_REF" \
  -o spdx-json=sbom.spdx.json
```

The last two commands create two SBOM representations of the same local image. If the installed Syft tool/version does not support a requested format, check `syft version` and the installed binary's help; do not switch to an unverified generator. **A filename does not prove valid content**—parse/validate the schema and inspect metadata.

For artifacts in a registry, use an **immutable digest**:

```bash
# Ví dụ dạng reference; thay bằng digest đã được registry cấp và xác minh.
IMAGE_REF="registry.example.invalid/team/invoice-api@sha256:<approved-manifest-digest>"

syft packages "$IMAGE_REF" \
  -o cyclonedx-json=sbom-release.cdx.json
```

Do not store registry tokens in variables and echo them to logs. Authentication should follow organization-approved credential helpers/identities.

### 5.2 Checking the SBOM After Generation

Minimum checks:

- Document metadata and tool/generator version are present.
- Target image/repository/digest or sufficient evidence binds the SBOM to the artifact.
- Component name/version/PURL are meaningful; OS and language packages have reasonable coverage.
- Relationships/dependency graph contains data if dependency analysis is needed.
- Format/schema version is compatible with consumers; file is non-empty and untruncated.
- Generation timestamp, platform, command/config, and SBOM hash are recorded.

Do not count packages and declare completeness. Distroless/static binaries, vendored libraries, stripped package databases, and missing package manager metadata can all cause coverage gaps. Record **package discovery sources** and uncovered component types.

### 5.3 Creating an Evidence Manifest for the SBOM

```bash
set -euo pipefail

syft version > syft-version.txt
date -u +'%Y-%m-%dT%H:%M:%SZ' > sbom-generated-at-utc.txt

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum sbom.cdx.json sbom.spdx.json \
    syft-version.txt sbom-generated-at-utc.txt > sbom-SHA256SUMS
  sha256sum -c sbom-SHA256SUMS
elif command -v shasum >/dev/null 2>&1; then
  shasum -a 256 sbom.cdx.json sbom.spdx.json \
    syft-version.txt sbom-generated-at-utc.txt > sbom-SHA256SUMS
  shasum -a 256 -c sbom-SHA256SUMS
else
  echo "INCONCLUSIVE: no approved SHA-256 utility" >&2
  exit 1
fi
```

The hash command protects bytes only from the moment of hashing. When handing off to registry/release, you need an evidence vault, access controls, artifact provenance/attestation, and exact digest mapping. Do not put full reports containing internal data into public repositories.

## 6. Scanning Images with Trivy

### 6.1 Scanning the Exact Image and Saving Results

Example using an authorized local image:

```bash
set -euo pipefail

IMAGE_REF="invoice-api:lab-candidate"
trivy --version > trivy-version.txt

trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --format json \
  --output trivy-results.json \
  "$IMAGE_REF"
```

This is a vulnerability scanner example; do not restrict triaged findings only to HIGH/CRITICAL if policy requires reviewing all severities. You can run a full report and filter during analysis. Do not enable `--ignore-unfixed` merely to shrink finding counts: unpatched findings still need evaluation and may require mitigation.

For release candidates in a registry, use an immutable digest:

```bash
IMAGE_REF="registry.example.invalid/team/invoice-api@sha256:<approved-manifest-digest>"
trivy image --scanners vuln --format json \
  --output trivy-release-results.json "$IMAGE_REF"
```

**Never use mutable tags** in final evidence. If the scanner cannot reach the registry, DB, or artifact, the outcome must be error/unknown; never treat an empty report as zero vulnerabilities.

### 6.2 Inputs That Affect Scan Results

| Input | Why Record It? |
| --- | --- |
| Image digest and platform | Identifies the exact bytes/manifest analyzed |
| Scanner version | Matching engines/rules can change between releases |
| Vulnerability DB timestamp/version | New advisories may appear even if the image is unchanged |
| Scanner configuration | Which scanners are enabled, severity threshold, ignored statuses, policy |
| OS/vendor detection | Distro package backports may be evaluated differently from upstream |
| SBOM/generator version | Component catalog may differ by tool and source |
| Suppression/ignore file | Ignored findings change the verdict; requires owner/expiry |
| Exit code semantics | Distinguishes tool errors, findings, and policy failures |

Never compare scan results from two different days while ignoring DB versions. When the database updates, **the same digest can gain new findings**; that reflects a change in security knowledge, not necessarily an artifact change.

### 6.3 Scanning Is More Than a CVE List

In a complete container pipeline, check layers may include:

- Vulnerability scanner for OS and language packages.
- Secret scanner for tokens/keys committed or copied into the image.
- Misconfiguration scanner for Dockerfiles, Helm/Kubernetes manifests, and IaC.
- License/policy review per organizational requirements.
- Image signature/provenance verification.
- Runtime/behavioral detection and cluster admission.

Trivy supports different scanner/target modes; distinguish `trivy image` for images, `trivy config` for configurations, and `trivy fs` for source/filesystems. A single image vulnerability scan **does not automatically prove** Kubernetes manifests are safe or that secrets did not leak in Git.

### 6.4 Interpreting Reports

A finding typically includes: vulnerability ID, package, installed version, fixed version (if any), severity, title/description, references, status, and target. Cross-check:

1. Is the package actually present in the **exact image digest**?
2. Is the package version vendor-backported or carrying a revision suffix?
3. Does the vulnerable code path reside in an actively used component/feature?
4. Is there an exploit/KEV signal, high EPSS, or credible advisory?
5. Is there a fixed version or a way to replace the component/base image?
6. What network exposure, identity privileges, or sensitive data does the workload have?
7. Have mitigations been deployed and practically tested?

Do not self-declare `NOT_AFFECTED` just because a code path "looks uncalled." Evidence from source/config/runtime analysis and owner/reviewer sign-off are required.

## 7. Risk Analysis and Finding Prioritization

### 7.1 Do Not Prioritize by CVSS Alone

**CVSS** describes technical severity across standardized criteria; it is neither exploitation probability nor organization-specific impact. Combine it with:

- **CISA KEV:** Evidence that a CVE has been exploited in the wild; verify current catalog and applicability.
- **EPSS:** Estimated probability of CVE exploitation within a forecast window; a statistical signal, not a guarantee.
- **Reachability:** Is the vulnerable package/code present and can the code path be invoked by the workload?
- **Exploitability:** Public exploit availability, exploitation conditions, authentication/network prerequisites?
- **Exposure:** Internet-facing service, broad egress, tenant boundaries, node/host access.
- **Privilege/blast radius:** Root, Linux capabilities, privileged Pod, ServiceAccount/cloud IAM.
- **Business impact:** Data sensitivity, availability, regulatory requirements, service criticality.
- **Fixability:** Fixed version, vendor backport, rebuild compatibility, mitigations.

Do not arbitrarily add CVSS + EPSS + KEV into an ad-hoc "risk score" unless your organization has defined the methodology. Use an approved risk matrix and document prioritization rationale.

### 7.2 Reference Prioritization Matrix

| Priority | Suggested Criteria | Action |
| --- | --- | --- |
| **P0 — Emergency** | Known exploited/active exploitation or critical reachable flaw in high-exposure/blast-radius service | Incident/change escalation, containment, fix/disable affected path immediately per process |
| **P1 — Urgent** | Critical/high with high exposure or privilege, fix available, significant KEV/EPSS signal | Expedite urgent release, assign owner and short deadline per SLA |
| **P2 — Planned** | High/medium with impact but lower exposure/reachability, or no exploit signal yet | Schedule into sprint/remediation window, monitor advisories |
| **P3 — Monitor** | Low risk, not reachable, or verified mitigation, no active signal | Monitor, re-evaluate when DB/code/config changes |

This is a **reference template**, not fixed deadlines for every organization. Security policies, regulators, customer contracts, and incident commanders may mandate higher priorities.

### 7.3 Finding Triage Record

```yaml
# Synthetic record — không đại diện CVE thật.
findingId: "FINDING-DEMO-001"
vulnerabilityId: "CVE-DEMO-001"
artifact:
  repository: "registry.example.invalid/team/invoice-api"
  digest: "sha256:<synthetic-image-digest>"
  platform: "linux/amd64"
component:
  name: "demo-parser"
  version: "1.2.0"
  purl: "pkg:generic/demo-parser@1.2.0"
scanner:
  name: "Trivy"
  version: "recorded-version"
  databaseTimestampUtc: "2026-12-14T00:00:00Z"
assessment:
  severity: "HIGH"
  cvss: "review-source-score"
  kev: "NOT_LISTED_AT_ASSESSMENT_TIME"
  epss: "record-source-value-and-date"
  reachable: "UNDER_INVESTIGATION"
  internetExposed: true
  workloadPrivilege: "non-root, no extra capabilities"
decision:
  priority: "P1"
  status: "OPEN"
  owner: "invoice-api-team"
  dueUtc: "set-by-approved-SLA"
  rationale: "Synthetic example; triage requires verified evidence"
```

Values above are fake fixtures. Never use `CVE-DEMO-001` to look up real advisories or invent CVSS/EPSS scores. For real findings, cite source links, lookup timestamp, CVSS vector/version, KEV snapshot, EPSS assessment date, and reviewer.

### 7.4 When Can VEX Statuses Be Marked?

Vulnerability Exploitability eXchange (VEX) communicates the impact status of a vulnerability for a product/component. Common VEX statuses include:

- `affected`: component/product is affected.
- `not_affected`: has rationale and justification explaining why it is not affected.
- `fixed`: a remediating version/measure is in place.
- `under_investigation`: insufficient data to conclude.

VEX is not a way to erase findings from scanner reports. If marking `not_affected`, record a concrete justification (e.g., vulnerable code absent/not in execution path or verified mitigation), artifact/digest, version, reviewer, and evidence. Without sufficient evidence, keep `under_investigation`.

## 8. Vulnerability Remediation Planning

### 8.1 From Finding to Remediation Action

Never create a ticket titled merely "Fix CVE." A remediation item must answer:

1. Which finding, on which artifact digest/platform?
2. Which component/package and installed version?
3. What is the impact evidence and confidence level?
4. Which fixed version is vendor-supported? Is a backport available or is a major upgrade needed?
5. Does the action belong to the app team, base-image team, platform, or vendor?
6. Which dependency/compatibility tests must run?
7. What are the deadline/SLA, approver, and escalation conditions?
8. What rollback/fallback still meets security policy?
9. What evidence proves the finding is resolved?

### 8.2 Types of Remediation

| Action | When Appropriate | Closure Evidence |
| --- | --- | --- |
| Upgrade OS package/base image | Finding in distro/base layer with vendor patch | New digest, SBOM, scan, vendor advisory |
| Upgrade application dependency | Language package has fixed version | Lockfile diff, tests, SBOM, scan |
| Upgrade runtime/framework | Runtime branch EOL or multiple packages affected | Compatibility/security tests, new base digest |
| Replace dependency/feature | No fix or unmaintained package | Architecture review, tests, new SBOM |
| Rebuild/redeploy | Image source/dependencies fixed | New image digest and live imageID |
| Temporary mitigation | No fix yet or transition time needed | Deployed control, test evidence, expiry/review |
| False positive/Not affected | Evidence shows finding does not apply | VEX/justification, reviewer, source |

Never use suppression as remediation. A finding hidden from a dashboard can still exist in the image.

### 8.3 Priority Matrix Must Record Rationale

**Synthetic data** example:

| Finding | Signal | Exposure/Impact | Fix | Simulated Priority |
| --- | --- | --- | --- | --- |
| FIND-DEMO-001 | High, EPSS to check, no KEV evidence in fixture | Package in request path of internet-facing API | Fixed version available | P1 |
| FIND-DEMO-002 | Critical, KEV listed in fixture | Base package in workload authorized to read sensitive data | Vendor update available | P0 |
| FIND-DEMO-003 | Medium, no exploit signal | Package only in build stage and absent from final image | No runtime fix needed if final SBOM confirms | P3/Not in final artifact |
| FIND-DEMO-004 | High but component applicability unclear | Internal workload, reachability unverified | Requires owner inspection | P2/Under investigation |

These levels illustrate the thought process only. With real data, verify the CVE, advisory, package, image digest, exploit signal, workload context, and policy SLA; never copy sample priorities verbatim.

## 9. Remediation Backlog and SLA

### 9.1 Risk Register Template

| Field | Meaning |
| --- | --- |
| Finding ID / CVE | Finding and advisory identifier |
| Artifact digest / platform | Specific image and architecture |
| Component / installed version | Affected package |
| Fixed version / mitigation | Technical remediation |
| CVSS / KEV / EPSS | Severity/exploitation signals, with source/date |
| Reachability / exposure | Code path, ingress/egress, identity |
| Business criticality | Data/SLO/impact |
| Priority / due date | SLA per organizational policy |
| Owner / reviewer | Implementer and independent verifier |
| Exception / VEX | Reference, justification, expiry |
| Verification evidence | New digest, SBOM, scan, test, signature |

### 9.2 Example Remediation Plan

```yaml
# Kế hoạch giả lập, không phải tài nguyên Kubernetes.
remediationId: "REM-DEMO-2026-021"
service: "invoice-api"
artifact:
  oldDigest: "sha256:<old-image-digest>"
  platform: "linux/amd64"
finding:
  id: "FINDING-DEMO-001"
  component: "demo-parser"
  installedVersion: "1.2.0"
  targetVersion: "1.2.4"
  priority: "P1"
actions:
  - owner: "invoice-api-team"
    action: "Update lockfile and application dependency"
    status: "PLANNED"
  - owner: "container-platform"
    action: "Rebuild image with approved maintained base"
    status: "PLANNED"
  - owner: "devsecops"
    action: "Regenerate SBOM and rescan exact digest"
    status: "PLANNED"
verification:
  expectedFindingStatus: "FIXED_OR_NOT_PRESENT"
  expectedNewDigest: "sha256:<new-image-digest>"
  tests:
    - "unit/integration"
    - "SBOM validation"
    - "vulnerability scan"
    - "signature and provenance"
    - "staging rollout and runtime inventory"
deadlineUtc: "set-according-to-approved-SLA"
rollbackDigest: "sha256:<approved-supported-fallback>"
exceptionId: null
```

Do not use placeholder digests in deploy commands. A fallback must be verified as still supported, signed/with provenance, and past policy gates. If no safe fallback exists, document a roll-forward/traffic-shift or emergency decision plan.

### 9.3 SLAs Are Not Based on Severity Alone

SLAs may be tiered by P0/P1/P2/P3, but must also account for:

- Known exploited/active exploitation escalation.
- Internet-facing and high-privilege workloads.
- Unfixed findings or ended vendor support.
- Production vs. staging/dev; staging may hold real credentials/data.
- Elapsed time from discovery to **deploying the verified fix**, not just merging a PR.
- Exception request workflow, approver, and maximum duration.

Do not treat arbitrary due dates in a lesson as organizational policy. Follow approved policies, regulatory commitments, and risk owners.

## 10. Executing Remediation and Rebuilding

### 10.1 Fixing at the Artifact Source

If the finding is in an application dependency:

1. Locate the direct/transitive dependency in lockfiles and the SBOM.
2. Verify the fixed version from vendor/upstream advisories.
3. Update the lockfile via the package manager; review transitive changes.
4. Run unit, integration, contract, and compatibility tests.
5. Check license/security policies and secret handling.
6. Build a new image; never patch a running container via shell.

If the finding is in the OS/base image:

1. Choose a maintained, approved base image.
2. Pin the base image digest; verify vendor repository/backport status.
3. Rebuild the final image; do not merely update a tag in documentation.
4. Diff old vs. new SBOMs and identify changed packages.
5. Re-scan the exact new digest and all released platforms.

### 10.2 Sample Dockerfile for Review

This is a **structural sample**, not a complete directly buildable Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
# CI injects only an approved immutable digest; no secret is passed as ARG.
ARG APPROVED_BASE="registry.example.invalid/runtime@sha256:<approved-base-digest>"
FROM ${APPROVED_BASE}

WORKDIR /app
COPY --chown=10001:10001 app/ /app/
USER 10001:10001

ENTRYPOINT ["/app/server"]
```

In production, do not allow users to pick arbitrary base digests bypassing an allowlist. Use multi-stage builds to exclude compilers/build tools from the runtime image when unneeded; still **inspect the final image** since binaries can embed libraries or build artifacts containing sensitive data. Build secrets belong in secret mounts, never in image layers or stored build args.

### 10.3 Building the Image in a Local Lab

Run only after obtaining an approved base digest, source/app artifacts matching the Dockerfile, and verifying the Docker context is the local lab:

```bash
set -euo pipefail

APPROVED_BASE='registry.example.invalid/runtime@sha256:<approved-base-digest>'
docker build --pull=false \
  --build-arg APPROVED_BASE="$APPROVED_BASE" \
  --tag invoice-api:lab-candidate .

docker image inspect invoice-api:lab-candidate \
  --format 'ID={{.Id}} REPO_DIGESTS={{json .RepoDigests}}'
```

Replace the placeholder with a real approved digest; if the base image is not cached, the command stops due to `--pull=false`. Do not switch to an arbitrary tag or pull unverified images. The local tag serves the lab; when releasing to staging, push via the approved process, capture the registry digest, and regenerate SBOM/scan against that digest.

### 10.4 Verifying Dependency Changes

Compare:

- Added/modified/removed components in the SBOM.
- Version and PURL of affected packages.
- Base OS release, runtime version, CA bundle, and shared libraries.
- Whether image size/layer changes are reasonable.
- Whether CVE findings disappeared due to a fix or due to scanner/DB/config changes.
- Whether transitive dependencies or base updates introduced new findings.

Do not look solely at a drop in finding count. If 20 findings disappeared because the scanner failed to download its database, that is a verification failure, not remediation.

## 11. Verifying the Image After Remediation

### 11.1 A Release Candidate Must Pass Multiple Gates

```mermaid
flowchart TD
    A["New image digest"] --> B["SBOM generated for exact digest"]
    B --> C["Schema + component coverage checks"]
    C --> D["Vulnerability scan + DB freshness"]
    D --> E{"Findings within policy?"}
    E -- "No" --> F["Triage / fix / approved exception"]
    F --> B
    E -- "Yes" --> G["Secret + config + license checks"]
    G --> H["Signature + provenance verification"]
    H --> I["Promote exact digest to staging"]
    I --> J["Admission + rollout tests"]
    J --> K["Runtime imageID and monitoring checks"]
```

### 11.2 Finding Closure Criteria

| Status | Condition | Evidence |
| --- | --- | --- |
| `FIXED` | Package upgraded/patched and scanner no longer flags finding on new digest; clear rationale | New SBOM, scan, fixed package version |
| `NOT_PRESENT` | Component absent from final image | SBOM + package/source inspection |
| `NOT_AFFECTED` | Reviewed technical justification | VEX/analysis, affected code path evidence |
| `MITIGATED` | Compensating control deployed, tested, with expiry/review | Config/policy + test evidence |
| `ACCEPTED_RISK` | Risk owner accepts through process with TTL | Signed exception/ticket |
| `UNDER_INVESTIGATION` | Insufficient evidence | Owner, due date, next action |

Do not mark `FIXED` simply upon changing a lockfile version; prove the new artifact was built and properly deployed. Do not mark `NOT_AFFECTED` merely because an exploit could not be reproduced.

### 11.3 SBOM Diff and Vulnerability Diff

Two distinct comparisons:

- **SBOM diff:** How the package/component graph changed between old and new digests.
- **Vulnerability diff:** How findings changed between two scans.

When reading diffs, record scanner DB version and policy. If the SBOM is identical yet the vulnerability diff differs, check DB/advisory updates. If the SBOM changed yet the vulnerability diff did not, new dependencies may simply have no findings in the current DB—which does not mean zero risk.

### 11.4 Do Not Let Suppression Become a Shortcut

If an ignore/suppression is needed:

- Bind suppression to finding ID + component + appropriate artifact/policy scope.
- Include rationale, evidence, owner, reviewer, and expiry.
- Distinguish false positives from accepted risks and mitigations.
- Track expiring suppressions; scanner upgrades can alter finding IDs/matching.
- Never globally ignore an entire package family or severity just to reduce counts.

Suppressions must appear in the evidence report. A dashboard hiding a finding via suppression must never be reported as "scanner found nothing."

## 12. Image Signing, Provenance, and Registry Promotion

### 12.1 Binding the SBOM to the Image Digest

The SBOM must bind to the exact image digest via artifact references or governed attestations/provenance. When pushing a new image, the registry assigns a new digest; ensure:

1. SBOM target digest matches the built artifact.
2. Scan report uses the exact digest/platform.
3. Signatures/attestations reference the same digest.
4. Registry promotion preserves the digest or logs mapping if copy/re-sign occurs per policy.
5. Deployment manifests reference the exact approved digest.

### 12.2 Image Signatures and SBOM Attestations

Signatures verify an artifact was signed by an accepted signer/trust policy. Provenance describes the source/build process. SBOM attestations bind a BOM to an artifact. The three complement each other without substituting for one another:

- A signed image can still contain CVEs.
- A valid SBOM can list vulnerable packages.
- Valid provenance does not prove runtime config is secure.
- A clean scan does not prove the image came from a trusted builder.

Do not keep private keys directly on developer machines; use signing services/workload identities and trust policies per organizational process.

### 12.3 Promotion Gate

Promote only when:

- Image digest is identified and unchanged after scanning.
- SBOM is valid, has complete metadata, and is stored.
- Scanner DB is fresh per policy; DB/scan errors are HOLD.
- Findings exceeding thresholds are fixed, mitigated, or have approved exceptions.
- Secret/config/license checks pass requirements.
- Signature/provenance and signer identity are verified.
- Release approval links commit, build run, and digest.

Never use mutable tags as the sole signing/approval target. Never allow registry robot accounts to overwrite digests or production repos outside the approved pipeline.

## 13. Deploying Verified Images into Kubernetes

### 13.1 Desired State Using Approved Digests

Example staging Deployment with baseline hardening:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: invoice-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/team/invoice-api@sha256:<approved-image-digest>
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

This manifest is illustrative. Adjust probes, writable paths, Service, secrets, storage, NetworkPolicy, HPA/PDB, and resource sizing for the application. Do not apply with a placeholder digest or without approval. If the app needs to write files, mount approved volumes/paths rather than making the root filesystem arbitrarily writable.

### 13.2 Checking Admission Before Deploying

Before submitting requests, verify context, namespace owner, and permissions:

```bash
set -euo pipefail

kubectl config current-context
NS="invoice-staging" # Chỉ thay bằng namespace được cấp phép.
kubectl auth can-i create deployments.apps -n "$NS"

# Server-side dry-run: request được gửi tới API server nhưng không lưu object.
kubectl apply --dry-run=server -n "$NS" \
  -f deployment.yaml -o yaml
```

**Dry-run ALLOW** proves only that the request passed admission under the tested cluster/namespace/version/identity. It does not prove the image can be pulled, containers start, probes pass, runtime `imageID` matches, or the scanner found nothing. **Dry-run DENY** must be attributed to its exact source (PSA, webhook, RBAC, schema, quota) before counting as a test of a specific control.

If organizational policy mandates promotion via GitOps, do not run `kubectl apply` directly against production to bypass review. Update manifests via PR and verify the controller reconciles the exact revision.

### 13.3 Verifying Runtime Image Identity

After an approved staging release, read status within granted permissions:

```bash
kubectl get pods -n "$NS" -l app=invoice-api -o wide

kubectl get pods -n "$NS" -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" UID="}{.metadata.uid}{" NODE="}{.spec.nodeName}{"\n"}{range .status.containerStatuses[*]}{"CONTAINER="}{.name}{" IMAGEID="}{.imageID}{"\n"}{end}{end}'
```

Compare desired `image` in the Deployment template against runtime `imageID` per CRI/registry semantics. Do not expect the `imageID` string to match the index digest literally if the node runs a platform child manifest. Record Pod UID, node architecture, runtime, timestamp, and digest mapping.

### 13.4 Reconciling All Controllers

Do not stop at Deployments. Inventory must include:

- Deployments/ReplicaSets, StatefulSets, DaemonSets.
- Job/CronJob templates, running Jobs.
- Init containers, sidecars, and ephemeral/debug containers.
- Mutating webhooks that may inject containers/images.
- Other namespaces or GitOps-managed workloads in separate repositories.

Admission policies apply to new requests; they do not automatically fix running Pods. If remediation requires eliminating an old digest cluster-wide, reconcile both **desired controller references** and **observed Pod `imageID`s**.

## 14. Runtime Validation and Monitoring

### 14.1 Image Scanning Does Not End in CI

Post-deploy, continue verifying:

| Layer | Check | Evidence |
| --- | --- | --- |
| Image identity | Runtime imageID, Pod UID, node/platform | Kubernetes API/CRI inventory |
| Pod hardening | runAsNonRoot, capabilities, seccomp, read-only FS | Pod spec + admission result |
| Workload identity | ServiceAccount, token automount, cloud federation scope | RBAC/IAM config/audit |
| Network | Allowlisted ingress/egress and CNI policy | Network flow/policy evidence |
| Runtime behavior | Process/network/file alerts per approved rules | Falco/EDR event, sensor health |
| Availability | Readiness, latency, errors, restarts, saturation | Metrics/logs/SLO |
| Drift | Desired GitOps digest vs. live Pods/controllers | Reconciliation report |

### 14.2 Runtime Monitoring Does Not Replace Remediation

Falco/EDR can detect certain runtime behaviors, yet neither patches packages nor eliminates CVEs. NetworkPolicy reduces exposure without substituting for patching. Non-root/least privilege limits blast radius without replacing SBOMs and scans. Each control requires **its own claim** and its own test.

### 14.3 Post-Deployment Checks

- Pods run the exact promoted image digest, including platform mapping.
- No old containers remain running outside rollout scope.
- Admission and runtime policies remain at approved revisions.
- Scanner/SBOM/provenance evidence is retrievable.
- Falco/EDR sensors are healthy across in-scope nodes; no abnormal event drops.
- Service SLO/health has not degraded beyond change-plan thresholds.
- No new Secrets detected in image layers/logs/artifacts.
- Rollback/roll-forward plans remain viable and never revert to unapproved images.

## 15. Lab A — Generating an SBOM and Scanning an Approved Image

**Objective:** Generate SPDX/CycloneDX SBOMs for an authorized local or staging image, run vulnerability scans, and bind outputs to the exact artifact. The lab does not use intentionally exploitable images.

### 15.1 Preconditions

- Verified local Docker Engine context or authorized staging registry image.
- Organization-approved candidate image, not an arbitrary production image.
- Syft and Trivy installed from trusted sources; versions recorded.
- Dedicated working directory with permission to store evidence.
- If using a private registry, authenticate via approved credential helper/identity; never copy passwords into shell history.

If no image is available, request an approved demo image from the platform or stop the lab at `NOT_RUN`. Never pick an arbitrary vulnerable image from the Internet just to generate findings.

### 15.2 Guardrails and Identity

```bash
set -euo pipefail
umask 077

docker context show
syft version
trivy --version

IMAGE_REF="invoice-api:lab-candidate" # Thay bằng image do bạn sở hữu.
docker image inspect "$IMAGE_REF" --format '{{.Id}}'
```

Confirm `IMAGE_REF` belongs to the lab. If `docker context` points to an unverified remote Engine or the image is out of scope, **STOP**. Never switch context to production.

### 15.3 Generating the SBOM

```bash
set -euo pipefail

syft packages "$IMAGE_REF" \
  -o cyclonedx-json=sbom.cdx.json
syft packages "$IMAGE_REF" \
  -o spdx-json=sbom.spdx.json

test -s sbom.cdx.json
test -s sbom.spdx.json
```

If Syft cannot catalog the target or lacks output format support, save the redacted error and record `INCONCLUSIVE`. Never manually create empty files to make tests pass.

### 15.4 Scanning the Image

```bash
set -euo pipefail

trivy image --scanners vuln --format json \
  --output trivy-full-report.json "$IMAGE_REF"

test -s trivy-full-report.json
```

This command requires scanner completion; if DB download/network fails or the tool exits non-zero, save stderr safely and classify the cause. To fail CI on thresholds, configure exit codes via a separate policy; **never** alter reports or disable scanners to pass.

### 15.5 Verifying and Storing Evidence

Write a manifest file in the lab directory:

```text
image_ref: invoice-api:lab-candidate
docker_image_id: <value-from-inspect>
repo_digest: <value-if-available>
platform: <os/architecture>
syft_version: <exact-version>
trivy_version: <exact-version>
sbom_format: cyclonedx-json + spdx-json
scanner_database: <timestamp/version-if-reported>
scan_configuration: vuln scanner, full report
generated_at_utc: <timestamp>
limitations: local tag is not proof of registry digest
```

Hash the SBOMs, scan report, and manifest with SHA-256. Store raw reports in a restricted location; if sharing, produce a separate sanitized copy. Never place reports containing private registry paths or sensitive data into public repos.

### 15.6 Evaluation Criteria

| Check | PASS | FAIL/INCONCLUSIVE |
| --- | --- | --- |
| Image scope | Exact local/approved staging image | Unverified remote context → INCONCLUSIVE |
| SBOM | Both files non-empty, metadata/schema validated | Tool error/empty/corrupt → FAIL or INCONCLUSIVE per cause |
| Scanner | Report bound to exact image and scanner version | DB/image access error → INCONCLUSIVE |
| Evidence | Hash verify PASS, complete manifest | Hash mismatch → FAIL integrity |
| Artifact identity | Digest/platform verified or explicitly marked local-only | Tag presented as immutable digest → FAIL reporting |

**Lab A PASS** means only that the SBOM/scan/evidence workflow ran properly on the specific lab image; it does not mean the image has zero vulnerabilities.

## 16. Lab B — Triaging Synthetic Findings and Building a Remediation Plan

**Objective:** Practice analyzing severity/exploitability/reachability and writing a remediation plan using a **synthetic dataset**. No need to pull vulnerable images, look up fake CVEs, or assign real CVSS scores to synthetic CVEs.

### 16.1 Synthetic Finding Dataset

```yaml
dataset: "TRAINING_SYNTHETIC_ONLY"
artifact:
  name: "invoice-api"
  digest: "sha256:FAKE_IMAGE_DIGEST"
  platform: "linux/amd64"
findings:
  - id: "FIND-DEMO-01"
    vulnerability: "CVE-DEMO-001"
    component: "demo-parser"
    installed: "1.2.0"
    fixed: "1.2.4"
    severity: "HIGH"
    kev: "UNKNOWN"
    epss: "NOT_PROVIDED"
    reachability: "CONFIRMED_REQUEST_PATH"
    exposure: "INTERNET_FACING"
    privilege: "NON_ROOT"
  - id: "FIND-DEMO-02"
    vulnerability: "CVE-DEMO-002"
    component: "demo-base-package"
    installed: "4.0.0"
    fixed: "4.0.3"
    severity: "CRITICAL"
    kev: "LISTED_IN_TRAINING_FIXTURE"
    epss: "HIGH_IN_TRAINING_FIXTURE"
    reachability: "UNKNOWN"
    exposure: "INTERNAL_API"
    privilege: "READS_SENSITIVE_DATA"
  - id: "FIND-DEMO-03"
    vulnerability: "CVE-DEMO-003"
    component: "build-tool-only"
    installed: "2.0.0"
    fixed: null
    severity: "MEDIUM"
    kev: "NOT_LISTED_IN_TRAINING_FIXTURE"
    epss: "LOW_IN_TRAINING_FIXTURE"
    reachability: "NOT_IN_FINAL_IMAGE"
    exposure: "NONE_IN_RUNTIME"
    privilege: "NONE"
```

The KEV, EPSS, severity, and reachability fields are synthetic. In real practice, verify official sources, data timestamps, component applicability, and image digests.

### 16.2 Analysis and Prioritization

Answer for each finding:

1. Is the component present in the final image's SBOM?
2. Is there a fixed version? Does upgrading break API/ABI?
3. Does the finding have real KEV/exploit evidence? On what date was EPSS fetched?
4. Is the vulnerable code path reachable? What is the evidence?
5. What are the workload's exposure, data sensitivity, and privileges?
6. Action: fix, upgrade, replace, mitigate, investigate, or VEX?
7. Who are the owner, SLA deadline, and reviewer?

Sample conclusions:

| Finding | Proposal | Rationale |
| --- | --- | --- |
| FIND-DEMO-01 | P1, upgrade dependency to fixed version, run API/contract tests | Reachable on request path and service is internet-facing |
| FIND-DEMO-02 | P0, escalate to verify KEV/reachability immediately; prioritize base package patch | Critical/KEV signal in fixture, workload reads sensitive data |
| FIND-DEMO-03 | Verify absent from final image; document source/build-only scope | Never assume a finding affects runtime if the component is absent from the final artifact |

### 16.3 Writing the Remediation Record

Every ticket must include:

- Finding ID, artifact digest, component/PURL, installed/fixed version.
- CVSS vector, KEV/EPSS source/date, reachability/exposure evidence.
- Proposed fix and owner.
- Compatibility tests, rebuild, SBOM regeneration, re-scan.
- Deadline per SLA and escalation path.
- Security-reviewed rollback digest.
- Verification criteria and evidence location.

**Lab B PASS** when the learner explains priority choices rather than merely sorting by severity; unknowns remain preserved without inventing data; remediation actions have owners/deadlines/tests/evidence.

## 17. Lab C — Verifying Kubernetes Admission and Runtime Identity

**Objective:** Connect SBOM/scan outcomes to a hardened Kubernetes manifest and test admission. By default the lab uses **server-side dry-run** only; do not persist Pods, roll out to production, or create privileged Pods.

### 17.1 Preconditions

- Lab/staging cluster authorized by its owner with verified context.
- Namespace with Pod Security Admission `enforce=restricted` confirmed by platform.
- Permission for `create pods` in the namespace; no need for `pods/exec`, `secrets`, node access, or `cluster-admin`.
- Image reference is an approved candidate digest; placeholders must be replaced with a real digest **only in the lab environment**.
- Without a cluster/permissions, mark `NOT_RUN`; never borrow production kubeconfigs.

### 17.2 Checking Context and Permissions

```bash
set -euo pipefail

kubectl config current-context
NS="security-capstone-lab" # Namespace được platform giao.
kubectl auth can-i create pods -n "$NS"
```

If the context is wrong or permission is not `yes`, stop and record `INCONCLUSIVE`. Never switch namespaces or identities to bypass policy.

### 17.3 Positive Fixture: Valid Restricted Pod

Create `pod-allow.yaml` in a dedicated lab directory:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sbom-validation-positive
  labels:
    app: sbom-validation
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/invoice-api@sha256:<approved-image-digest>
      command: ["/app/server", "--self-test"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This is an illustrative fixture; the image must support the user/command and the digest must be an approved candidate. If the app lacks `--self-test`, substitute a benign check command supplied by the app owner; never use a shell to probe secrets or production filesystems.

### 17.4 Negative Fixture: Pod Security Violation

Create a copy `pod-deny.yaml` with the same spec, adding only `hostPID: true` under `spec` and renaming it `sbom-validation-negative`. This is a simulated request and must not be persisted or run:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sbom-validation-negative
spec:
  hostPID: true
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/invoice-api@sha256:<approved-image-digest>
      command: ["/app/server", "--self-test"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

The goal is solely to verify PSA Restricted rejects `hostPID`. Do not add `privileged`, `hostPath`, `hostNetwork`, or runtime socket mounts to test multiple things at once.

### 17.5 Running Server-Side Dry-Run and Verifying Reason

```bash
set -euo pipefail

kubectl create -n "$NS" --dry-run=server \
  -f pod-allow.yaml -o name

set +e
DENY_OUTPUT="$(kubectl create -n "$NS" --dry-run=server \
  -f pod-deny.yaml -o name 2>&1)"
DENY_EXIT=$?
set -e

if [ "$DENY_EXIT" -eq 0 ]; then
  echo "FAIL: hostPID fixture was accepted"
  exit 1
elif [[ "$DENY_OUTPUT" == *"violates PodSecurity"* &&
        "$DENY_OUTPUT" == *"hostPID"* ]]; then
  echo "PASS: hostPID was denied by PodSecurity"
else
  echo "INCONCLUSIVE: denial was not attributed to PodSecurity hostPID"
  exit 1
fi
```

**Expected:** Positive is accepted by the API server in dry-run; negative is rejected and the response explicitly cites PodSecurity/`hostPID`. `Forbidden`, timeout, webhook error, quota, or schema error is not proof of PSA PASS. If the negative fixture is ALLOWED in the target namespace, record FAIL enforcement and alert the platform owner; never deploy a real violating Pod.

### 17.6 Read-Only Runtime Identity

If a staging release has already been deployed by its owner via GitOps, inspect Pods within granted permissions:

```bash
kubectl get pods -n "$NS" -l app=invoice-api -o wide

kubectl get pods -n "$NS" -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" UID="}{.metadata.uid}{" NODE="}{.spec.nodeName}{"\n"}{range .status.containerStatuses[*]}{"IMAGEID="}{.imageID}{"\n"}{end}{end}'
```

Having no Pods because the lab was dry-run only is normal; record `NOT_APPLICABLE` for runtime evidence. If staging has Pods, reconcile `imageID`/architecture/digest mapping—never rely solely on Pod names or tags.

### 17.7 Lab C Criteria

| Test | Expected | PASS When |
| --- | --- | --- |
| Context/RBAC | Right cluster/namespace, `create pods=yes` | Identity/permission evidence matches |
| Positive dry-run | API accepts Restricted manifest | Not blocked by other policies; request not persisted |
| Negative dry-run | DENIED by PodSecurity due to `hostPID` | Response shows exact source/reason |
| Runtime inventory | Reconciled against exact digest if staging rollout exists | Pod UID/imageID/node recorded |
| Evidence | Fixture hash, UTC, client/server versions, redacted response | Manifest and explicit scope present |

## 18. Capstone — From Finding to Verified Release Candidate

### 18.1 Integrated Tasks

Acting as the DevSecOps team, complete the following sequence with an approved image:

1. Select the artifact and record identity/digest/platform.
2. Generate CycloneDX and/or SPDX SBOMs; validate schema/metadata.
3. Run vulnerability scan, saving tool version, DB timestamp, and raw report.
4. Triage findings by CVSS, KEV, EPSS, reachability, exposure, and business impact.
5. Build a remediation plan for findings exceeding policy.
6. Rebuild or produce a new candidate after remediation.
7. Regenerate the SBOM, re-scan the **new digest**, and compare SBOM/vulnerability diffs.
8. Verify signature/provenance and promotion policy.
9. Test admission/Pod hardening in the lab cluster.
10. Reconcile runtime `imageID` once staging rollout is approved.
11. Package evidence, test results, limitations, and release decision.

### 18.2 Release Decision Gate

| Gate | PASS | HOLD/DENY |
| --- | --- | --- |
| Artifact identity | Digest/platform identified | Mutable tag or digest mismatch |
| SBOM | Generated/validated, bound to exact digest | Empty file, invalid schema, missing mapping |
| Vulnerability scan | DB sufficiently fresh, findings handled per policy | Scan error, stale DB, unaddressed threshold violation |
| Risk triage | Owner/priority/justification backed by evidence | Unknowns marked clean |
| Remediation | Fix/mitigation deployed and verified | Only a ticket/PR exists, no new artifact |
| Signature/provenance | Trust policy accepts exact digest | Untrusted signer/wrong digest/missing attestation |
| Admission | Restricted workload ALLOWED, violation DENIED for right reason | PSA/webhook bypass or checker error |
| Runtime | Live imageID matches approved candidate | Old digest, unknown node/platform, sensor gap |
| Evidence | Manifest/hashes/reports/approvals traceable | Missing evidence or leaked Secret |

Final outcome:

- `RELEASE_READY`: All mandatory gates PASS within scope.
- `HOLD`: Missing evidence, scanner/registry/admission unavailable, or UNKNOWN status.
- `BLOCKED`: Unremediated policy violation lacking a valid exception.
- `ACCEPTED_RISK`: Only when an authorized risk owner approves a specific exception with TTL and compensating controls; never default this to `RELEASE_READY`.

### 18.3 Capstone Handover Package

| File/Record | Purpose |
| --- | --- |
| `artifact-identity.yaml` | Repository, digest, platform, source commit, build ID |
| `sbom.cdx.json` / `sbom.spdx.json` | Component inventory |
| `scan-report.json` | Findings, scanner version, DB timestamp/config |
| `risk-register.csv` or ticket set | Priority, owner, due date, action |
| `remediation-plan.yaml` | Fix, tests, rollback, approvals |
| `verification-report.md` | SBOM/scan/signature/admission/runtime results |
| `evidence-manifest.yaml` + `SHA256SUMS` | Hashes, timestamps, collector, storage references |
| `release-decision.yaml` | RELEASE_READY/HOLD/BLOCKED/ACCEPTED_RISK and rationale |

Never store raw credentials, kubeconfigs, signing keys, or Secrets in the handover package. Raw evidence belongs in a controlled vault; the release package references only exact IDs/hashes and sanitized copies.

## 19. Evidence Manifest and Final Report

### 19.1 Manifest Template

The template below is a **synthetic record**, not a Kubernetes object:

```yaml
schemaVersion: "container-security-evidence/v1-demo"
assessmentId: "CAPSTONE-DEMO-003"
classification: "TRAINING_SYNTHETIC"
createdAtUtc: "2026-12-14T10:00:00Z"
subject:
  service: "invoice-api"
  sourceCommit: "<commit-sha>"
  buildRunId: "<ci-run-id-and-attempt>"
  repository: "registry.example.invalid/team/invoice-api"
  imageIndexDigest: "sha256:<index-digest>"
  platformManifestDigest: "sha256:<child-digest>"
  platform: "linux/amd64"
sbom:
  generator: "Syft"
  version: "<exact-version>"
  format: "CycloneDX JSON"
  file: "sbom.cdx.json"
  sha256: "<hash-of-exact-file-bytes>"
scanner:
  name: "Trivy"
  version: "<exact-version>"
  databaseTimestampUtc: "<reported-db-time>"
  configuration: "vulnerability scanner; policy reference"
  report: "trivy-full-report.json"
  reportSha256: "<hash-of-exact-file-bytes>"
triage:
  findingsOpen: 0
  findingsFixed: 0
  acceptedRisk: 0
  underInvestigation: 0
  riskRegister: "risk-register-reference"
verification:
  signature: "verified-by-approved-trust-policy"
  provenance: "attestation-reference"
  admission: "restricted-positive-and-negative-tests"
  runtime: "pod-uid-imageid-and-node-evidence"
decision:
  status: "NOT_RUN"
  reviewer: "assigned-security-reviewer"
  limitations: "synthetic template; replace with verified evidence"
```

Do not enter fake finding counts or PASS statuses just to fill out the template. In practice, counts must come from inspected reports; distinguish suppressed, accepted-risk, fixed, and not-affected findings. Record `databaseTimestampUtc` only if reliably reported by the tool/DB; otherwise mark unknown and open a gap instead of guessing.

### 19.2 Chain of Custody

| Step | Record |
| --- | --- |
| Capture | Collector person/tool, source, UTC time, scope |
| Hash | SHA-256 and byte size of each artifact |
| Upload | Evidence vault ID, uploader, server receipt, access policy |
| Review | Reviewer, timestamp, decision, ticket/approval |
| Transfer | Sender/receiver, reason, pre/post hash verification |
| Retention | Retention class, legal hold if any, expiry |

Hashing proves bytes did not change after the hash was computed; it does not itself prove the collector/source is trustworthy. For critical evidence, use a vault with access audit/immutability and signatures/attestations per policy.

### 19.3 Reports Must Distinguish Statuses

| Status | Usage |
| --- | --- |
| `PASS` | Test actually ran, assertions held, and evidence is verifiable |
| `FAIL` | Assertion failed, policy bypassed, or artifact missed gate |
| `INCONCLUSIVE` | Scanner/DB/backend/permissions/source insufficient to conclude |
| `NOT_RUN` | Lab not executed or environment unavailable |
| `NOT_APPLICABLE` | Control does not apply in scope, with rationale |
| `ACCEPTED_RISK` | Authorized risk owner accepted via record with TTL |
| `FIXED` | Finding remediated and verified on new artifact |
| `UNDER_INVESTIGATION` | Insufficient evidence; has owner and next steps |

A report containing `INCONCLUSIVE` cannot roll up to `RELEASE_READY` if that gate is mandatory. Never treat `NOT_RUN` as PASS.

## 20. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Syft cannot read image | Image not local, registry auth, or daemon/runtime access error | Verify context, image reference, and permissions; record INCONCLUSIVE until resolved |
| SBOM has no OS packages | Distroless/stripped metadata or cataloger unrecognized | Cross-check base image, package DB, build/source SBOM, and generator version |
| SBOM package count changes | Generator/schema/platform/build context changed | Compare digest, tool version, platform, and source inputs |
| Trivy DB fails to download | Network/proxy/cache/registry mirror error | Do not report zero findings; restore DB per process or HOLD |
| Trivy report has zero findings | Image clean per DB/policy, unrecognized packages, or misconfigured scanner | Check scan completion, DB freshness, target digest, package coverage |
| Scanner flags CVE but vendor claims backport | Upstream vs. vendor version/advisory mapping differs | Verify vendor advisory/OVAL and package revision; store reviewed justification |
| Finding vanishes after adding ignore file | Suppression hid finding | Review scope/reason/expiry; do not mark FIXED |
| New CVE appears with unchanged digest | DB/advisory/ruleset update | Save old/new DB versions/times and re-triage |
| Local image has empty RepoDigests | Not pushed / no registry digest yet | Report local artifact identity only; push to approved staging then re-scan digest |
| Image index vs. Pod imageID differ | Multi-arch child manifest or CRI formatting | Map index → child digest per node architecture |
| Admission dry-run gets Forbidden | RBAC denies create request | INCONCLUSIVE for PSA; verify identity/role |
| Admission dry-run times out | API server/webhook/network unavailable | INCONCLUSIVE; do not count as policy DENY |
| Negative Pod blocked by another policy | Quota/webhook/schema/RBAC blocked before PSA | Do not count PSA PASS without the right reason |
| Runtime Pod still uses old image | Rollout incomplete, controller un-updated, node/Pod not recreated | Check Pod UID, controller templates, Jobs/CronJobs, and rollout status |
| Rollback reintroduces CVE image | Old revision held unapproved artifact | Use supported/approved fallback digest; never blind `rollout undo` |
| Hash mismatch | File modified, encoding/newline conversion, or transfer error | Keep original, log mismatch, inspect custody; never alter hash to match |
| Release gate PASS despite scanner error | Pipeline swallowed exit code or treated empty report as clean | Regression-test error path, required checks, and fail-closed policy |

### 20.1 Investigating "Zero Findings" Scanner Outputs

Before reporting clean, check:

1. Did the scanner actually exit successfully and does the report contain target metadata?
2. Was the DB downloaded/updated per policy?
3. Was the exact image digest/platform scanned, or merely a tag?
4. Was the vulnerability scanner enabled for the image?
5. Did the SBOM/catalog detect OS and language packages?
6. Did ignore/suppression rules mask findings?
7. Does the result apply to the final image, or only source/build stage?

If these cannot be verified, the verdict is `INCONCLUSIVE`, not `CLEAN`.

## 21. Capstone Checklist

### Artifact and SBOM

- [ ] Source commit, build run ID/attempt, Dockerfile revision, and base image digest recorded.
- [ ] Immutable image digest present; multi-arch includes index/child manifests and platform mapping.
- [ ] SBOM generated from the **final image**, not solely lockfiles/source.
- [ ] SPDX/CycloneDX schema validated, metadata and generator version recorded.
- [ ] OS, language, vendored/static components, and coverage gaps reviewed.
- [ ] SBOM hash and link to artifact digest verifiable.

### Vulnerability Scan and Triage

- [ ] Scanner version, DB timestamp/version, flags/config, and target digest saved.
- [ ] Scan completed; DB/network errors not treated as zero findings.
- [ ] Findings deduplicated and mapped to component/version/PURL.
- [ ] CVSS, KEV, EPSS, reachability, exploitability, exposure, and business impact evaluated.
- [ ] Vendor backports/applicability checked; not relying solely on upstream version.
- [ ] VEX/NOT_AFFECTED includes justification and reviewer; unknowns remain UNDER_INVESTIGATION.
- [ ] Suppressions have scope, reason, owner, expiry, and appear in the report.

### Remediation and Release

- [ ] Each finding has owner, priority, deadline/SLA, fix/mitigation, and test plan.
- [ ] Rebuild produces a new digest; SBOM and scan regenerated for that digest.
- [ ] Compatibility tests, security tests, and rollback plan verified.
- [ ] Signature/provenance/trust policy reference exact digest.
- [ ] Registry promotion does not alter the artifact after scan/sign.
- [ ] CI/admission fails closed when scanner, DB, or verifier cannot verify.

### Kubernetes/Runtime

- [ ] Pod spec uses approved digest and least-privilege `securityContext`.
- [ ] Admission positive/negative tests verify exact reasons.
- [ ] Live Pod `imageID`s/Pod UIDs/nodes reconciled against desired controller references.
- [ ] Init/sidecars/Jobs/CronJobs/DaemonSets/StatefulSets not overlooked.
- [ ] Runtime monitoring has sensor coverage/health and alert delivery evidence.
- [ ] SLO/health and rollout verified; no rollback to unapproved digests.

### Evidence and Conclusion

- [ ] Raw report and sanitized report, hashes/manifest, and chain of custody exist.
- [ ] No tokens, kubeconfigs, private keys, Secrets, or unnecessary PII present.
- [ ] Expected/observed, PASS/FAIL/INCONCLUSIVE/NOT_RUN distinguished.
- [ ] Scope, UTC time, tool versions, policy revision, and limitations recorded.
- [ ] Release decision has reviewer/owner and traceable evidence.

## 22. Self-Check Questions

1. How does an SBOM differ from a vulnerability scan report?
2. Why is an SBOM of the final image needed instead of relying solely on package lockfiles?
3. How do tag, Docker image ID, OCI manifest digest, and image index digest differ?
4. What kind of coverage gap can arise when an SBOM lists all OS packages but misses a vendored binary?
5. Why must Syft version, Trivy version, and vulnerability DB timestamp be recorded?
6. Why can new findings appear on the exact same digest two weeks later?
7. What distinct signals do CVSS, KEV, and EPSS provide?
8. Why might a HIGH finding be prioritized above a CRITICAL finding in a specific context?
9. When can VEX `not_affected` be marked and what evidence is required?
10. Why is `--ignore-unfixed` not a remediation strategy?
11. Should a finding that disappears after adding an ignore file be considered FIXED?
12. When the scanner DB is unavailable, what verdict should the pipeline return?
13. Why must you rebuild an image instead of running package upgrades via `kubectl exec`?
14. What should be compared in an SBOM diff vs. a vulnerability diff?
15. How do signatures, provenance, and SBOM attestations protect distinct claims?
16. Why is scanning a tag while deploying a different digest a break in the evidence chain?
17. What can admission server-side dry-run verify and what can it not verify?
18. Why is a Pod DENIED by RBAC not proof that Pod Security is working?
19. When a node runs ARM64, how do you reconcile `imageID` with an OCI index digest?
20. Which controllers/workloads besides Deployments must be inventoried?
21. What criteria allow closing a remediation finding as FIXED?
22. How does `ACCEPTED_RISK` differ from `MITIGATED` and `UNDER_INVESTIGATION`?
23. Why can rolling back to an old image reopen a vulnerability?
24. Which artifacts belong in a minimum evidence package for a release candidate?

## Official References

- [Syft — Documentation](https://github.com/anchore/syft): cataloging images/filesystems and generating SBOMs.
- [Trivy — Documentation](https://trivy.dev/latest/): scanning images, filesystems, configurations, and vulnerability databases.
- [SPDX — Specifications](https://spdx.dev/specifications/): SBOM schemas and formats.
- [CycloneDX — Specification](https://cyclonedx.org/specification/overview/): BOM schemas, components, dependencies, and VEX.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): prioritization source for CVEs with known exploitation evidence.
- [FIRST — EPSS](https://www.first.org/epss/): CVE exploitation probability estimation model.
- [FIRST — CVSS](https://www.first.org/cvss/): technical severity scoring methodology.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifests, digests, image indexes, and platform descriptors.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): building images and reducing build risks.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations.
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/): signing and verifying container images/attestations.
- [SLSA Framework](https://slsa.dev/): provenance and software supply-chain integrity.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digests, and pull behavior.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit and namespace labels.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted controls.
- [Kubernetes — Server-side dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run): non-persisting validation/admission and limitations.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): authorization by resource/verb/subresource.
- [NIST SP 800-218 — SSDF](https://csrc.nist.gov/pubs/sp/800/218/final): secure software development and verification practices.

**Version Notice:** CLI flags, SBOM schemas, vulnerability databases, vendor advisories, admission APIs, and runtime behaviors vary by version. Consult documentation matching your actual toolchain/cluster versions before operating. CVE/digest data in this lesson is synthetic; never use it as evidence of any real image's state. Labs are written for learners to run in authorized local/staging environments and **have not been executed against live systems**.

**Remember:** An auditable container DevSecOps workflow must connect **source/build → immutable image digest → SBOM → scanner + database → risk triage → remediation → rebuild/rescan → signature/provenance → registry → Kubernetes admission/runtime**. Each step needs an expected result, evidence, and an owner. Release only when mandatory gates PASS within scope; when sources are missing, scanners fail, or artifacts cannot be identified, keep **HOLD/INCONCLUSIVE**. Never turn "no findings seen" into "no risk exists."
