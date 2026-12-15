# Container Scan: Scanning and Validating Container Security

> Chapter: Validation and testing  
> Topic: Container scan

## Learning Objectives

After this lesson, learners will be able to:

- Explain the scope and limitations of scanning container images, build configurations, and running workloads.
- Identify risk layers inside an image: base OS, packages, application libraries, binaries, secrets, configurations, and metadata.
- Organize image scanning across build, registry, deployment, and operations workflows.
- Interpret scanner results, evaluate impact in context, and verify false positives or backported patches.
- Establish release-blocking thresholds, time-bound exceptions, and remediation workflows.
- Verify that the scanned image is the exact image deployed while preserving evidence and SBOMs.

## 1. What is a container scan?

A container scan analyzes an image, its internal components, and related configurations to detect security risks before or during workload deployment. Depending on the tool and scan mode, results may cover OS package vulnerabilities, application library flaws, binaries, exposed secrets, insecure image settings, software licenses, and component inventory data.

Containers are typically distributed as immutable images addressed by digest. An image can contain multiple filesystem layers, OS-vendor-managed packages, dependencies installed by language package managers, compiled binaries, and developer-added files. Each component has its own update lifecycle and vulnerability identification method.

Container scanning helps teams catch vulnerable components before images reach production. It also supports software inventorying, patch prioritization, control verification, and tracking changes across builds.

Container scanning does not prove an application is completely safe. Scanners can miss logic flaws, authorization bugs, bad runtime configurations, vulnerabilities triggered only under specific features, or unsigned malicious behavior. Therefore, image scanning must pair with configuration reviews, application testing, deployment controls, and runtime monitoring.

## 2. What to scan

Scanning scope should span the entire container build and usage chain, not solely the final image.

| Target | Details to Inspect | Example Risks |
|---|---|---|
| Base image | OS, default packages, image age, publishing source | End-of-life base image or critical CVEs |
| OS packages | Packages and versions installed via apt, apk, dnf, or equivalents | System libraries with published vulnerabilities |
| Application dependencies | npm, pip, Maven, NuGet, Go modules, and other dependencies | Exploitable application libraries |
| Binaries and files | Embedded components, runtimes, executables, unknown files | Outdated binaries, uninventoried components |
| Secrets | Tokens, private keys, passwords, credentials, API keys | Secrets baked into images or layers |
| Image configuration | User, entrypoint, command, exposed ports, metadata | Container running as root or unusual settings |
| Build definition | Dockerfile, build context, scripts, manifests | Installing unpinned packages, fetching unverified artifacts |
| Orchestration | Pods, Deployments, Jobs, Helm charts, policies | Privileged containers, hostPath, or overly broad service accounts |
| Registry and artifacts | Tags, digests, signatures, provenance, access controls | Image tampering or unverified origins |
| Runtime workload | Running image, drift, processes, mounts, effective permissions | Workload running stale images or drifted configs |

Distinguish image scanning from runtime security monitoring. Image scanning analyzes an artifact at a point in time. Runtime monitoring observes processes, system calls, networking, file access, and behavior while containers execute. Both complement each other without replacing one another.

## 3. Building an image inventory and ownership

Before scanning, catalog images being built, stored in registries, and deployed. An ownerless image or one with unknown provenance is difficult to patch or revoke promptly.

Each inventory record should include:

| Field | Details |
|---|---|
| Image name | Registry, repository, and image name |
| Tag | Human-readable reference tag |
| Digest | Immutable manifest or image index identifier |
| Owner | Team accountable for the application and image |
| Base image | Base image, supplier, and version |
| Build pipeline | Workflow or system producing the artifact |
| Source revision | Commit or source code version |
| Target environment | Dev, test, staging, or production |
| Platforms | Built architectures, e.g., amd64 or arm64 |
| Scan status | Tool, scan timestamp, scanner database, and results |
| SBOM | Location, format, and digest of the component catalog |
| Exception | Rationale, approving owner, mitigations, and expiration |

Never rely on mutable tags like `latest` to identify artifacts. Tags can be reassigned to different digests. Scan reports must bind to digests so teams can prove which exact image was verified.

Reconcile the inventory against registries, pipeline configurations, and running workloads. Unused images should be confirmed with owners before deletion; ownerless images should be triaged under asset management procedures.

## 4. Types of container scan findings

### Package and library vulnerabilities

Scanners match package names, versions, and component identifiers against vulnerability databases. Output typically lists CVEs, severity, affected versions, and fixed versions if available.

A CVE inside an image does not guarantee the application exposes an exploitable flaw. Evaluate whether the package is installed, invoked at runtime, whether the relevant feature is enabled, whether an attacker can reach it, and whether environmental mitigations apply.

### Exposed secrets

Secret scanners search for credential-like strings such as API tokens, private keys, passwords, or access keys. Findings must be handled as potential incidents: verify origin, assess possible usage, and rotate or revoke the secret.

Deleting a secret from the filesystem in the final layer does not remove it from the image. If a secret was written in an earlier layer, its data persists in layer history. Remove the secret source from the build context, rebuild cleanly from scratch, and rotate exposed credentials.

### Image and Dockerfile configuration

Tools also inspect image metadata or build files for signs such as:

- Running processes as root unnecessarily.
- Using base images from unknown sources or past end-of-life.
- Using tags instead of digests in reproducible environments.
- Installing build tools or unnecessary packages into runtime images.
- Downloading scripts from the Internet and executing them without verifying origin or checksums.
- Omitting user, health check, or required directives.
- Copying the entire build context, pulling extraneous files or secrets into the image.

Not all configuration warnings carry identical risk. Evaluate them against how the container is deployed and operational requirements.

### Malware and unwanted components

Some scanners check for malware files or signatures. Effectiveness depends on the engine, signature set, and artifact types. A clean result does not prove an image is free of novel malware or anomalous behavior. Pull images from trusted sources, verify signatures, and monitor runtime behavior.

## 5. Reproducible image scanning workflow

A strong workflow identifies inputs, tool versions, vulnerability data, policy settings, and artifact digests.

Reference workflow:

1. Build the image from an identified commit and build context.
2. Record base image, dependency lockfiles, non-sensitive build arguments, and output digest.
3. Scan the image immediately after build.
4. Generate an SBOM and store scan reports bound to the digest.
5. Evaluate findings against policy and deployment context.
6. Block release if agreed thresholds are violated.
7. Sign the image and appropriate attestations after passing release checks.
8. Push verified artifacts to the registry.
9. Deploy the exact approved digest.
10. Re-scan when new CVEs emerge or images change; monitor running images.

Scanning must occur early enough for developers to fix bugs within the same build cycle. Additionally, registries and production inventories must be re-scanned because CVE databases evolve after images ship.

## 6. Scanner usage examples

The examples below illustrate Trivy usage in a pipeline. Verify tool versions, organizational settings, and exact syntax for your installed version before adding to live pipelines.

### Scanning an image

```bash
trivy image --scanners vuln,secret registry.example.com/team/report-api:1.8.2
```

This requests vulnerability and secret scanning on the specified image. Use the digest instead of a tag when binding reports to immutable artifacts:

```bash
trivy image registry.example.com/team/report-api@sha256:REPLACE_WITH_DIGEST
```

The digest value in the example must come from the pipeline build output or registry. Never copy the literal placeholder string into real commands.

### Filtering severity levels

```bash
trivy image --severity HIGH,CRITICAL registry.example.com/team/report-api:1.8.2
```

Filtering highlights high-severity findings, though full reports should not be discarded. Preserve complete results to track trends, newly discovered issues, and re-evaluations when context shifts.

### Scanning IaC and Kubernetes configurations

```bash
trivy config --severity HIGH,CRITICAL ./deploy
```

The scanned directory should contain real configuration files such as Dockerfiles, Kubernetes manifests, Helm charts, or Terraform supported by your scanner version. Verify files are actually recognized and parsed; a directory unsupported by parsers cannot be treated as checked.

### Generating an SBOM

```bash
syft registry.example.com/team/report-api:1.8.2 -o cyclonedx-json=sbom.cdx.json
```

An SBOM (Software Bill of Materials) catalogs software components recognized in an artifact. It supports CVE matching, dependency inventorying, and rapid response when new library flaws are disclosed.

An SBOM is not a security certification. Completeness depends on scanners, package metadata, binaries, and detection accuracy. Record the format, tool version, generation timestamp, and corresponding image digest.

## 7. Evaluating results and risk

Do not prioritize solely by CVSS score. Triage must weigh multiple factors:

- Severity and vulnerability class.
- Public exploit availability or active exploitation signs.
- Whether the component lies on an execution path or is externally reachable.
- Whether the service holds access to sensitive data or elevated privileges.
- Whether the workload is exposed to the Internet or untrusted networks.
- Availability of patches, updates, or practical mitigations.
- Image environment and how many workloads run that digest.
- Finding age and policy remediation SLAs.

For example, a critical flaw in a library called by a public endpoint outweighs a flaw in a build tool absent from the runtime image. Still, build tools can endanger the pipeline if exploited during builds; do not ignore them solely because they do not run in production containers.

### Interpreting scanner results accurately

| Case | Assessment Approach |
|---|---|
| CVE with available fix | Identify fixed version, upgrade, and re-scan |
| CVE without fix | Assess exploitability, restrict exposure, mitigate, and set review date |
| Misidentified package | Inspect metadata, files, and detection logic; submit evidence to adjust |
| Distro backported patch | Cross-check official vendor advisory, package release, and status |
| Unused dependency | Verify execution paths and activation conditions; consider removing |
| Exposed secret | Verify safety, revoke/rotate, strip from build source |
| Image lacks package inventory | Check whether scanner supports the OS/format; add SBOM and other checks |

Some distributions backport security patches without changing upstream version strings the way scanners expect. In such cases, never mark false positives purely on upstream version numbers. Use official vendor advisories, package releases, changelogs, and technical evidence. Record suppression rationale and approver.

## 8. Release-blocking policies

Scan policies must define pass/fail criteria before pipelines run. For example, organizations may block releases when:

- Real secrets or private keys appear in the image.
- Critical vulnerabilities with available fixes exceed acceptable thresholds.
- The image uses an end-of-life base image or unapproved source.
- Required owner, SBOM, or provenance evidence is missing.
- Image configurations violate mandatory baselines.
- Scan results cannot be linked to the artifact digest being deployed.

Policies must specify finding categories, severities, applicability rules, SLAs, exception approvers, and expiration rules. Avoid one-size-fits-all thresholds across workloads with vastly different data, exposure, and operational profiles.

Do not block every release over any Medium warning without triage governance; doing so drives excessive exceptions and erodes control effectiveness. Conversely, never use high thresholds to overlook secrets or directly impactful misconfigurations.

## 9. CI/CD integration

Pipelines should scan artifacts post-build and pre-release. Reports must be stored as pipeline artifacts and linked to commit, build ID, image digest, scanner version, and database.

Conceptual pipeline workflow example:

```yaml
stages:
  - build
  - scan
  - package-evidence
  - release

scan-image:
  stage: scan
  script:
    - trivy image --scanners vuln,secret "$IMAGE_DIGEST"
    - trivy config ./deploy
  allow_failure: false

create-sbom:
  stage: package-evidence
  script:
    - syft "$IMAGE_DIGEST" -o cyclonedx-json=sbom.cdx.json
  artifacts:
    paths:
      - sbom.cdx.json
```

This is illustrative pipeline-style YAML; stage names, environment variables, digest passing, and artifact syntax must be adapted to your real CI/CD system. A scanner returning exit code zero does not automatically prove policy passed if configured only to emit reports without threshold enforcement. Inspect exit codes, reports, and release gate logic explicitly.

Pipelines must:

- Use up-to-date runners and scanners from trusted installation sources.
- Update vulnerability databases under control and record database versions or timestamps.
- Avoid printing registry tokens or secrets into logs.
- Use least-privilege registry permissions for pull/push.
- Retain reports and SBOMs according to retention policy.
- Prevent scan jobs from being silently skipped.
- Bind scan results to artifacts via digest.
- Retain full scan results even when policy gates block only specific severities.

## 10. Registry scanning and released images

An image that was clean at build time can accumulate new alerts when CVEs are disclosed later. Re-scan stored and deployed images continuously.

Registry scanning workflows should:

1. Collect repositories, tags, digests, and push timestamps.
2. Identify which digests are deployed across environments.
3. Re-scan images on database updates or schedules.
4. Match new findings against SLAs and exposure levels.
5. Ticket owners and track until patched or excepted.
6. Prune or quarantine old images per retention and incident procedures.
7. Audit permissions for pushing, pulling, overwriting tags, and deleting artifacts.

Never assume registry scanning automatically covers every repository or architecture. Check scan status, parser errors, unsupported images, and missed digests.

## 11. Base images and reducing attack surface

Base images directly dictate how many packages, tools, and libraries exist inside the final image. Selecting small, minimal, maintained images reduces the component inventory, though small images are not automatically secure.

Good practices:

- Select base images from approved suppliers with clear update policies.
- Prefer versions under active security support.
- Pin digests when reproducible builds and protection against tag mutation are needed.
- Update base images on schedule and on critical advisories.
- Use multi-stage builds to separate toolchains from runtime images.
- Copy only required artifacts and runtime files into the final stage.
- Clean package caches and temp files within the same layer; deleting in a later layer does not erase data from prior layers.
- Exclude compilers, shells, package managers, or debug tools from runtime images unless needed.
- Use distroless or minimal images when supported by the application and operations.

Multi-stage Dockerfile example:

```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/report-api ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/report-api /report-api
USER nonroot:nonroot
ENTRYPOINT ["/report-api"]
```

This illustrates only the multi-stage pattern; verify base image tags and digests, runtime compatibility, CA certificates, timezones, users, and dynamic library needs. Distroless images contain few debug utilities, so prepare external logging, health checks, and diagnostics outside the container.

## 12. Scanning secrets in build contexts and image layers

Secrets can enter images from many sources: `.env` files, repo credentials, config files, build arguments, environment variables, build logs, or accidentally copied files.

Preventive controls:

- Use `.dockerignore` to exclude unnecessary files from the build context.
- Never pass secrets via Dockerfile `ARG` or `ENV` as a secret storage mechanism.
- Use BuildKit secret mounts or builder secret mechanisms for temporary build-time credentials when truly needed.
- Never copy home directories or entire repositories into runtime images.
- Scan every layer and build artifact with appropriate scanners.
- Rotate any secret previously committed, written to a layer, or logged.
- Decouple runtime secrets from images; inject via controlled secret managers or orchestrators.

Example `.dockerignore`:

```text
.git
.env
.env.*
*.pem
*.key
secrets/
coverage/
node_modules/
tmp/
```

Tailor this list to each project. Avoid accidentally excluding files needed for builds, and never treat `.dockerignore` as the sole defense: secrets can still enter images via scripts or other artifacts.

## 13. Checking deployment configurations

Image scanning cannot validate every Pod or container runtime setting. Scan manifests and test admission policies to detect settings that escalate privileges or widen attack paths.

Settings to review:

- Containers running under non-privileged UIDs where possible.
- `allowPrivilegeEscalation: false`.
- Dropping unnecessary Linux capabilities.
- Applying an appropriate seccomp profile.
- Read-only root filesystems where supported by the application.
- Privileged mode disabled absent an approved justification.
- Restricting `hostPath`, `hostNetwork`, `hostPID`, and `hostIPC`.
- Never mounting Docker/container runtime sockets into ordinary workloads.
- Restricting service accounts and automatic token mounting.
- Setting appropriate resource requests/limits and probes.
- Restricting ingress/egress via network policies.

Example Pod security context:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-api
  namespace: reporting
spec:
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.com/team/report-api@sha256:REPLACE_WITH_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
```

This is a baseline example; replace the digest with a real value and tune volumes, user, ports, and permissions per application. Configurations must be tested in a cluster enforcing matching policies. Manifest scanning does not prove an admission controller enforced the policy or that live workloads were not mutated post-deployment.

## 14. SBOMs, signatures, and provenance

An SBOM provides a component list for an artifact, helping organizations identify which images carry affected packages when new vulnerabilities emerge. Common formats include SPDX and CycloneDX.

A container release record can bind together:

- Image digest.
- SBOM and SBOM digest.
- Scan reports.
- Commit or source revision.
- Build pipeline and builder identity.
- Base image and dependency metadata.
- Artifact signature.
- Provenance/attestations covering artifact creation.
- Policy decisions and approved exceptions.

Signatures verify origin and integrity against trust policies; they do not prove contents lack vulnerabilities. Provenance describes how an artifact was built; evidence quality depends on the builder, identity, and attestation verification.

At deployment time, admission controllers or release systems can verify signatures, provenance, and approved digests. Never check only that a signature exists; verify the signer identity, build origin, policy, and that the artifact digest matches the running image.

## 15. Verifying deployed images

A common risk is scanning a tag and later deploying that tag after the registry points it to another digest. When that happens, scan evidence no longer proves the running artifact was tested.

To preserve continuity:

1. Build the image and capture the digest from build output or registry.
2. Scan that exact digest.
3. Store reports, SBOM, and policy decisions bound to the digest.
4. Sign the artifact or generate attestations per workflow.
5. Allow releases only for policy-approved digests.
6. Reference digests in deployment manifests rather than mutable tags.
7. Post-deployment, reconcile live workload `imageID`/digest against approved digests.
8. Monitor drift and out-of-pipeline changes.

For multi-architecture images, distinguish the image index digest from platform-specific manifest digests. Know whether the scanner scanned the index, each platform, or only one manifest. Confirm actual node architectures run the exact verified variant.

## 16. Handling findings and exceptions

When scanners flag issues, remediation workflows need owners, priorities, deadlines, and closure evidence.

| Finding Type | Action |
|---|---|
| Critical/High with fix | Upgrade package or base image, rebuild, re-scan, and verify digest |
| No fix available | Assess exploitability, restrict exposure, apply mitigations, set review date |
| Exposed secret | Revoke/rotate, inspect usage logs, remove from source, and rebuild |
| Insecure configuration | Fix Dockerfile/manifest, test compatibility, and re-scan |
| Evidenced false positive | Store advisory or package evidence, create owner-assigned time-bound suppression |
| Unused image | Verify no dependent workloads, then retire per procedure |
| Unknown-origin image | Quarantine, verify origin and provenance before use |

Exceptions must state the CVE or rule, affected digest, rationale, exploitability assessment, compensating mitigations, approver, and expiration date. Never suppress an entire package or repository when only one version or digest is at issue.

Do not delete findings from history just to turn dashboards green. Reports should distinguish new, in-progress, remediated, verified false positive, and active exception states.

## 17. Testing the effectiveness of the scan pipeline

Test the scanner and policy gates themselves to confirm they catch the right flaws, return accurate statuses, and block non-compliant artifacts.

Tests runnable in a test repository or registry:

- Use a test image containing a known vulnerable package and confirm the scanner reports the expected CVE.
- Use fixtures containing mock secret strings (never real credentials) to verify secret detection.
- Use Dockerfiles/manifests intentionally violating baselines to verify misconfiguration detection.
- Build a clean image to ensure pipelines do not falsely block.
- Swap a digest post-scan in a test environment to confirm release gates catch mismatches.
- Simulate scanner database or registry unavailability to confirm pipelines fail closed per policy.
- Check that reports bind the exact commit, digest, scanner version, and database timestamp.
- Confirm expired suppressions reactivate automatically.

Never introduce real secrets or real malware into test environments. Use purpose-built fixtures with controlled access.

### Test matrix

| Scenario | Expected Result |
|---|---|
| Image has CVEs exceeding policy threshold | Pipeline blocks release |
| Image contains mock secret | Detected, release blocked |
| Image meets policy | Pipeline proceeds |
| Scanner or vulnerability DB unavailable | Pipeline errors clearly and follows fail policy |
| Tag points to another digest post-scan | Release rejects digest mismatch |
| Multi-arch image | Report specifies which platforms were scanned |
| CVE with backported advisory | Verification workflow and evidence exist |
| Expired suppression | Finding is re-evaluated |
| Running image differs from approved digest | Drift or policy violation alert fires |

## 18. Tracking metrics

Metrics for evaluating a container scanning program:

- Percentage of production images inventoried with owners and digests.
- Percentage of running images scanned within the defined window.
- Percentage of images with digest-bound SBOMs.
- Count of open Critical/High findings and mean finding age.
- Mean time from CVE disclosure to identifying affected images.
- Time from finding detection to deploying patched images.
- Percentage of overdue or ownerless exceptions.
- Percentage of releases with valid reports, SBOMs, signatures, and provenance per policy.
- Percentage of live workloads running exact approved digests.
- Scan failure rate or images unrecognized by scanners.

Never use percentage of "clean" images as the sole metric. An organization can appear artificially clean if scanners skip images, databases go stale, scans fail open, or suppressions are overly broad.

## 19. Illustrative scenario: CVE detected in an API image

A development team releases `report-api` version 1.8.2. The pipeline scans the image by tag and reports an OS package with a High CVE. The image is deployed to Kubernetes in staging and production.

**Investigation**

- Identify the built image digest and the running digests.
- Inspect the package, version, base image, and vendor advisories.
- Verify the scanner database and scan timestamp.
- Check for package patches or base image updates.
- Inspect workload endpoints and privileges to assess exposure.

**Remediation**

- Update the base image or package to the fixed version.
- Rebuild the image from the identified source.
- Re-scan the new digest.
- Generate an SBOM and save the report.
- Verify the policy gate passes.
- Sign the artifact per procedure.
- Deploy the new digest and verify `imageID` on the Pods.
- Monitor application errors and rollout health.

If the vendor confirms a backported patch while the scanner still alerts on the upstream version, save the advisory and package release evidence, review a time-bound suppression, and monitor scanner database updates. Never dismiss alerts solely because the displayed version looks different.

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Scanning only at build time | Post-release CVEs go undetected | Re-scan registries and workload inventories |
| Scanning only by tag | Results are not reliably bound to the artifact | Bind reports to digests |
| Ignoring secrets in older layers | Credentials persist inside image layers | Remove from source, rebuild cleanly, and rotate |
| Relying solely on CVSS | Priorities ignore exposure and exploitability | Combine context, exploits, privileges, and data |
| Overly broad suppressions | Masks new findings or other images | Scope suppressions by rule/digest with expiration |
| Ignoring scanner errors | Pipelines release without actual scans | Define fail policies and check exit codes |
| Scanning one platform | Misses other running image variants | Scan each platform or verify coverage |
| Scanning images while ignoring manifests | Workloads may run privileged or mount host | Scan IaC and verify admission/runtime |
| Assuming small images are safe | Vulnerable packages or binaries may remain | Scan and inventory like any image |
| Not storing SBOMs | Hard to locate affected images on new CVEs | Generate, store, and bind SBOMs to digests |
| Not checking runtime images | Workloads may run artifacts different from reports | Verify `imageID` and drift |
| Missing owners | Findings miss remediation deadlines | Assign owners in inventory and tickets |

## 21. Deployment checklist

### Inventory and scope

- [ ] Inventory tracks images, owners, repositories, tags, and digests.
- [ ] Base images, architectures, and deployment environments are defined.
- [ ] OS packages, application dependencies, binaries, and secrets are covered.
- [ ] Dockerfiles, build contexts, and deployment manifests are scanned.
- [ ] Image scanning is distinguished from runtime monitoring.

### Tools and pipelines

- [ ] Scanners and vulnerability databases come from trusted sources and stay updated.
- [ ] Scans bind to immutable digests.
- [ ] Pipelines handle exit codes and scanner errors explicitly.
- [ ] Policy gates enforce checks on secrets and threshold violations.
- [ ] SBOMs and reports are stored alongside artifacts.
- [ ] Signatures/provenance and trust-policy verification exist where required.
- [ ] Secrets are kept out of build logs and image layers.

### Remediation and operations

- [ ] Findings have owners, SLAs, and remediation evidence.
- [ ] Exceptions have narrow scope, approvers, and expiration dates.
- [ ] Registries are re-scanned when new CVEs emerge.
- [ ] Running workloads are reconciled against approved digests.
- [ ] Scanner, policy gate, and digest-mismatch tests exist.
- [ ] Procedures exist to retire old or unknown-origin images.
- [ ] Drift tracking and periodic reporting are active.

## 22. Hands-on exercises

**Exercise 1: Scanning a test image**

Select an application image in a learning environment. Scan for packages and secrets, saving reports with the digest. Record scanner version, database update timestamp, and coverage limits.

**Exercise 2: Interpreting and prioritizing findings**

Pick three distinct findings. For each, document CVE or rule, package, version, severity, exploitability, exposure, fix availability, and priority action. Distinguish fixable findings from cases needing mitigation.

**Exercise 3: Inspecting a Dockerfile**

Review base image, user, installed packages, build context, secrets, and multi-stage builds. Propose changes to minimize runtime components and remove unnecessary files.

**Exercise 4: Testing a policy gate**

Using approved test fixtures or test images, simulate pass, fail, scanner unavailable, and digest mismatch scenarios. Confirm the pipeline returns accurate statuses and preserves complete evidence.

**Exercise 5: Tracing a CVE**

Simulate a newly disclosed CVE in a popular package. Use SBOMs or inventories to locate affected images, identify running workloads, owners, patching plans, and post-deployment verification evidence.

**Completion criteria**

Learners complete the module when they can scan an image by digest, interpret results, explain scanner limitations, generate SBOMs, assess findings in context, design policy gates, and verify running workloads match tested artifacts.

## Glossary

- **Container image:** an immutable artifact used as a template to create containers.
- **Layer:** a filesystem layer within an image's structure.
- **Digest:** a hash-based content identifier used to reference immutable artifacts.
- **CVE:** a public identifier for a documented vulnerability.
- **SBOM:** a catalog of software components present in an artifact.
- **Provenance:** evidence describing the origin and build process of an artifact.
- **Attestation:** a structured statement accompanied by evidence about an attribute or workflow step.
- **Image registry:** a repository for storing and distributing container images.
- **Multi-stage build:** a build pattern using multiple stages to separate build tools from runtime images.
- **Backport:** applying a security fix to a vendor-maintained release branch.
- **False positive:** an alert that does not reflect an actual vulnerability in the tested artifact or context.
- **Runtime monitoring:** observing workload behavior while containers execute.

Container scanning is valuable when results bind to exact digests, are evaluated in context, and lead to owner-driven action. Combining inventory, SBOMs, policy gates, origin verification, and live workload checks enables teams to catch risky components early and control what enters production.
