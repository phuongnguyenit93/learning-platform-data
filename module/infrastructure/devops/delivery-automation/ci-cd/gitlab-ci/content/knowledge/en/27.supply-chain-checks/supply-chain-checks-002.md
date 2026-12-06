# Scanning Container Images and Triaging Findings

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. A container image packages an application along with its base operating system, libraries, and runtime. An image may function correctly yet still contain outdated packages, libraries with disclosed vulnerabilities, or an end-of-life operating system.

Container image scanning helps detect vulnerable components before an image reaches a runtime environment. However, the list of findings typically spans various severities and contexts. Teams must determine which packages are affected, whether patches exist, whether vulnerabilities are realistically exploitable, and whether the image is actually deployed. This lesson covers integrating GitLab Container Scanning using Trivy, triaging findings, and establishing remediation policies.

After this lesson, learners will be able to:

- Explain the components inspected by a container image scanner.
- Scan the exact image that was built and is intended for release.
- Integrate GitLab Container Scanning into `.gitlab-ci.yml`.
- Read CVE, package, installed version, fixed version, and severity details.
- Combine CVSS, EPSS, KEV, exploitability, and exposure to prioritize remediation.
- Distinguish findings with fixes, without fixes, not affected, and with insufficient data.
- Configure warning thresholds, release gates, and controlled exceptions.
- Store JSON/SBOM reports, remediate issues, and rescan newly built images.

## 1. Why Scan Container Images?

Container images are typically built from a base image with runtimes, system libraries, and application dependencies layered on top. These components can harbor known vulnerabilities even when the application's own source code has not changed.

Examples:

- A Debian or Alpine base image includes an OpenSSL version with an existing CVE.
- A Java or Node.js runtime has reached end of life.
- An OS package has a security patch available, but the Dockerfile still installs an older version.
- Language libraries packaged into the image were not detected by a dependency scanner at the source repository level.
- An image built from a mutable base image tag causes the same Dockerfile to produce different components over time.

Image scanning reveals the packages actually present inside the built image. Scanning should occur before deployment, and images should be rescanned on a schedule because new advisories may be published after an image is released.

## 2. What Does the Scanner Inspect?

Container vulnerability scanners analyze the image's filesystem and metadata to identify the operating system, packages, and installed versions. Trivy, the scanner integrated into GitLab Container Scanning, detects vulnerabilities across OS packages and multiple programming language packages.

| Component | What Is Checked | Examples |
| --- | --- | --- |
| OS packages | Packages installed via the distribution's package manager. | `openssl`, `curl`, `libxml2`, `zlib`. |
| Language packages | Dependencies installed from language ecosystems when the corresponding scan capability is enabled. | Maven/Gradle, npm, pip, gems. |
| Runtimes and binaries | Programs or runtimes installed without package metadata, if the scanner supports this mode. | Self-compiled runtimes or directly extracted binaries. |
| OS lifecycle | Operating systems or distro versions that have reached end of support. | Base images using an EOL distro. |
| Image configuration | Some scanners inspect image configs for secrets or misconfigurations. | Image configs containing sensitive environment variables or running as root. |

Scope depends on the scanner, version, and configuration. With current GitLab Container Scanning, OS package scanning is enabled by default; to include language packages, set `CS_DISABLE_LANGUAGE_VULNERABILITY_SCAN: "false"`. If Dependency Scanning is also enabled, duplicate findings may appear because the two scanner types do not automatically deduplicate in all cases.

Image scanning does not replace SAST, secret detection, IaC scanning, or dynamic testing of running applications. For instance, an image scanner cannot prove whether an API enforces authorization properly.

## 3. Scanning the Final Image to Be Released

A pipeline should build an image once, assign a unique identifier, push it to a registry, and then scan that exact image. Rebuilding separately for the deploy step can produce contents different from the scanned image.

Recommended flow:

```mermaid
flowchart LR
    A[Source and Dockerfile] --> B[Build image]
    B --> C[Push image with unique tag]
    C --> D[Scan exact image reference]
    D --> E{Policy passed?}
    E -->|Yes| F[Promote same image]
    E -->|No| G[Remediate and build new image]
    G --> B
```

Do not scan only the base image and assume the application image is safe. The Dockerfile may install extra packages or copy vulnerable binaries. Likewise, do not scan only source dependencies, as the image can contain OS packages absent from the application manifest.

Prefer immutable image references:

```text
registry.example.com/team/service:4c2f7a1
registry.example.com/team/service@sha256:8b7d...e91a
```

Tagging by commit SHA identifies a specific build provided the registry prevents tag overwrites. Digests are stronger content identifiers because they point to a specific image manifest. Store the image reference or digest in pipeline artifacts or release metadata to ensure the deploy step uses the exact scanned image.

## 4. Integrating GitLab Container Scanning

GitLab provides the `Jobs/Container-Scanning.gitlab-ci.yml` template. The template creates the `container_scanning` job, uses the integrated Trivy analyzer, and outputs reports matching GitLab's container scanning schema.

Common prerequisites:

- The pipeline defines a `test` stage.
- An appropriate Linux Runner, typically using Docker or Kubernetes executors as required by the analyzer.
- The image has been built and pushed to the GitLab Container Registry or an external registry with valid credentials.
- The image belongs to a distribution supported by the scanner.

Abbreviated pipeline example:

```yaml
include:
  - template: Jobs/Container-Scanning.gitlab-ci.yml

stages:
  - build
  - test
  - deploy

build_image:
  stage: build
  script:
    - ./ci/build-and-push-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

container_scanning:
  stage: test
  variables:
    CS_IMAGE: "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
    CS_SEVERITY_THRESHOLD: "UNKNOWN"

deploy_production:
  stage: deploy
  needs:
    - build_image
    - container_scanning
  script:
    - ./ci/deploy-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

`build-and-push-image.sh` is a repository script; it must build and push the exact tag passed in. GitLab Container Scanning reads `CS_IMAGE` to determine which image to scan. The `test` stage runs after `build`, and `deploy_production` depends on the scan job so it does not deploy if scanning fails or does not run.

In this example, `CS_SEVERITY_THRESHOLD` sets the minimum severity included in scan results. It should not be mistaken for a complete release policy; configure gates and triage findings per team requirements. To block deployments when specific risk levels are found, establish an appropriate policy or exit-status check.

The GitLab Container Scanning template outputs `gl-container-scanning-report.json`; with supported analyzers, it can also generate a CycloneDX SBOM `gl-sbom-report.cdx.json`. The template handles uploading reports via GitLab's report artifact mechanism. If running another scanner manually, verify that the report conforms to GitLab's schema before declaring it under `artifacts:reports:container_scanning`.

Viewing JSON reports as artifacts is available across GitLab tiers; displaying findings in pipeline and merge request Security tabs depends on the tier. Per current feature matrices, Security tab/MR displays and vulnerability allowlists require GitLab Ultimate. Check your instance tier before designing a triage workflow centered on these UI views.

## 5. Selecting the Right Image and Registry Credentials

By default, GitLab Container Scanning can derive the image from `CI_APPLICATION_REPOSITORY` and `CI_APPLICATION_TAG`. Use `CS_IMAGE` to explicitly specify an image reference, especially when the image resides in an external registry.

Example for a private registry image:

```yaml
include:
  - template: Jobs/Container-Scanning.gitlab-ci.yml

container_scanning:
  variables:
    CS_IMAGE: "registry.example.com/platform/api:release-2026-12"
    CS_REGISTRY_USER: "$SCAN_REGISTRY_USER"
    CS_REGISTRY_PASSWORD: "$SCAN_REGISTRY_PASSWORD"
```

`SCAN_REGISTRY_USER` and `SCAN_REGISTRY_PASSWORD` should be protected CI/CD variables granted pull-only image permissions. Never store credentials in `.gitlab-ci.yml`, Dockerfiles, or artifacts. When scanning images from the project's own GitLab Container Registry, `CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` are typically supplied by GitLab according to project configuration.

If an external registry requires a token, create a read-only pull credential and rotate it periodically. Verify that the runner can reach the registry, TLS certificates are valid, and the image architecture matches. Do not enable insecure registries in production just to bypass certificate errors.

## 6. Scanning Image Archives Created in Earlier Jobs

In some pipelines, an image is built without being pushed to a registry yet. The image can be saved as an archive and passed to the scan job via artifacts.

Example:

```yaml
build_image_archive:
  stage: build
  script:
    - docker build -t service:"$CI_COMMIT_SHA" .
    - docker save service:"$CI_COMMIT_SHA" -o image.tar
  artifacts:
    paths:
      - image.tar

container_scanning:
  stage: test
  dependencies:
    - build_image_archive
  variables:
    CS_IMAGE: "archive://image.tar"
```

The scan job downloads the artifact from `build_image_archive` and analyzes the archive. This approach is useful in environments where pushing during the build phase is not possible, provided the artifact is protected from tampering and its retention covers the scan job. For standard release workflows, registries and digests provide better traceability.

## 7. Language Package and Multi-Architecture Scanning

Container scanners can detect OS packages and, when enabled, language packages bundled inside the image. Example:

```yaml
container_scanning:
  variables:
    CS_DISABLE_LANGUAGE_VULNERABILITY_SCAN: "false"
```

When enabled, it can detect Java, Node.js, Python, or other supported ecosystem libraries. If Dependency Scanning also analyzes the same dependencies from source manifests, inspect and triage duplicate findings before feeding them into metrics or gates.

For multi-architecture (multi-arch) images, a manifest list can point to different images for `linux/amd64`, `linux/arm64`, and other architectures. Scanning only the configured default platform does not guarantee that every platform was checked.

Example specifying the ARM64 platform:

```yaml
container_scanning:
  variables:
    TRIVY_PLATFORM: "linux/arm64"
```

Scan all architectures that production actually runs. If an image supports multiple platforms, run separate jobs per platform or use an appropriate pipeline matrix.

## 8. Reading a Vulnerability Finding

A finding typically contains fields identifying the affected package and remediation options:

| Field | Meaning | Triage Question |
| --- | --- | --- |
| Vulnerability ID | Identifier, usually a CVE or GHSA. | Is there an official advisory and updated info? |
| Package | Affected package. | Is this an OS package or an application dependency? |
| Installed version | Version present in the image. | Does the version fall within the affected range? |
| Fixed version | Patched version, if available. | Which version can we upgrade to? |
| Severity | Severity level provided by the data source. | How urgently should this finding be prioritized? |
| CVSS | Quantitative severity score. | What are the attack vector and impact? |
| Status | Impact status, such as `fixed`, `affected`, or `will_not_fix` if supported by the scanner. | Is there a patch or a determination of not affected? |
| Image | Scanned image reference. | Is this the exact image scheduled for release? |
| Layer/path | Location of the package or component. | Did the component come from the base image or an app build step? |

Illustrative example:

```text
Image: registry.example.com/team/api@sha256:8b7d...
Package: libexample
Installed: 1.4.2-r0
Vulnerability: CVE-2026-12345
Severity: HIGH
CVSS: 8.1
Fixed version: 1.4.2-r1
Status: affected
```

This example illustrates the field structure only and does not represent a real CVE. When handling real findings, open the original advisory and verify the distro and package version rather than relying solely on a summary title in a table.

## 9. Triaging by Severity and CVSS

GitLab and Trivy use common severity levels:

| Level | Interpretation | Reference Handling |
| --- | --- | --- |
| `UNKNOWN` | Insufficient data to assign a level. | Check the advisory and severity source; do not assume it is safe. |
| `LOW` | Limited impact under specific conditions. | Record and address during normal maintenance cycles. |
| `MEDIUM` | Notable risk, usually requiring additional exploitation conditions. | Assess exposure, fix availability, and remediation deadline. |
| `HIGH` | Major impact or relatively favorable exploitation conditions. | Prioritize fixing before release or within a short SLA. |
| `CRITICAL` | Very severe impact, potentially causing major compromise. | Typically blocks release until an approved mitigation is in place. |

CVSS is a scoring scale for technical severity. A CVSS score alone does not fully reflect the probability of exploitation in a specific environment. A CVE with a high CVSS score in an unused package may carry lower real-world risk than a lower-scoring finding that is actively exploited and directly exposed.

Severity ratings from a distro vendor may differ from NVD. For example, a vendor may backport a patch into its own package version whose version number differs from upstream. Trivy prioritizes vendor severity data in many cases to reflect how packages are distributed. Always inspect the severity source and fixed version for the exact distribution in use.

## 10. Combining EPSS, KEV, and Exploitability

To prioritize remediation, combine severity with real-world exploitation signals:

- **EPSS:** estimates the probability that a CVE will be exploited in the wild within a forecast window. Higher values increase investigation priority.
- **KEV (Known Exploited Vulnerabilities):** indicates that a vulnerability has been recorded as actively exploited in the corresponding catalog.
- **Exploit availability:** is there public exploit code or a documented exploitation technique?
- **Attack vector:** does it require network access, local access, or prior privileges?
- **Privileges and user interaction:** what privileges does an attacker need, and is user action required?
- **Exposure:** is the image Internet-facing, internal-only, or used solely in a build stage?
- **Reachability:** is the component loaded or invoked in an application execution path? Package presence alone does not prove vulnerable code can be triggered.

GitLab can display CVSS, EPSS, and KEV signals in vulnerability details depending on features and tier. Use these signals to prioritize, while still verifying the advisory, package, and deployment environment.

## 11. Triaging by Patch Status

Severity indicates impact; patch status indicates immediate remediability.

| Status | Meaning | Action |
| --- | --- | --- |
| Fixed version available | The vendor has released a patched package. | Upgrade the package or base image, rebuild, and rescan. |
| Affected, no fix yet | The package is affected with no patched release available. | Reduce exposure, disable vulnerable features, apply workarounds, and monitor advisories. |
| Not affected | Vendor data confirms the package/platform is unaffected. | Verify evidence and data source before closing the finding. |
| Under investigation | No conclusive determination yet. | Keep under investigation; do not auto-ignore. |
| Will not fix or fix deferred | The vendor has no fix planned or has deferred patching. | Assess risk, replace the package if necessary, and document the decision. |
| End of life | The distro or version is no longer supported. | Prioritize upgrading the base image to a supported version. |

Do not use `--ignore-unfixed` as a way to clean up reports. This option hides unpatched findings from output without making the package any safer. If filtering is needed to reduce noise, retain the full report somewhere and document the filtering policy explicitly.

## 12. Configuring Thresholds and Release Gates

Policies should separate three concerns:

1. **Collection:** the scanner generates an informative report.
2. **Triage:** the team determines which findings need immediate attention.
3. **Enforcement:** the pipeline decides whether to proceed or block release.

With GitLab Container Scanning, `CS_SEVERITY_THRESHOLD` sets the minimum severity the analyzer includes in output. Valid values are `UNKNOWN`, `LOW`, `MEDIUM`, `HIGH`, and `CRITICAL`. Filtering report output by severity does not replace organizational enforcement rules.

If `CS_REPORT_OS_EOL: "true"` is enabled, end-of-life OS findings are still included in the report regardless of `CS_SEVERITY_THRESHOLD`; their severity level is configured separately via `CS_REPORT_OS_EOL_SEVERITY`.

With standalone Trivy CLI, exit codes can drive a gate:

```bash
trivy image \
  --severity CRITICAL \
  --exit-code 1 \
  --format json \
  --output trivy-image-report.json \
  "$IMAGE_REF"
```

By default, Trivy may return exit code `0` even when vulnerabilities are found. `--exit-code 1` instructs it to fail when findings match the selected severity. In this example, only `CRITICAL` findings fail the command. The report artifact should still be uploaded using `when: always` so the team can investigate.

Example dedicated gate job:

```yaml
trivy_critical_gate:
  stage: test
  image: aquasec/trivy:0.XX.X
  script:
    - trivy image --severity CRITICAL --exit-code 1 --format json --output trivy-image-report.json "$IMAGE_REF"
  artifacts:
    when: always
    paths:
      - trivy-image-report.json
    expire_in: 14 days
```

Replace `0.XX.X` with a tested and pinned Trivy version in your system. JSON output directly from Trivy is a Trivy report; it does not automatically conform to GitLab's `gl-container-scanning-report.json` schema. To display results in the Security tab, use the GitLab analyzer or convert to a supported schema.

## 13. Building a Decision Matrix

Not every finding should be blocked identically. Sample policy:

| Condition | Reference Decision | Rationale |
| --- | --- | --- |
| `CRITICAL` with fixed version | Block release unless an approved exception exists. | Can be remediated directly before release. |
| KEV or active exploit, Internet-exposed image | Block or require urgent mitigation. | High real-world exploitation risk. |
| `HIGH`, fixed version available, package in runtime path | Prioritize fixing before production. | Patch exists and component is likely reachable. |
| `HIGH` without fix | Evaluate workarounds, exposure, and remediation deadline. | Cannot simply bump version immediately. |
| `MEDIUM` or `LOW`, no exploit signals | Record and address within maintenance SLA. | Lower risk, though tracking is still required. |
| `UNKNOWN` or insufficient scanner data | Investigate source and coverage. | Missing data does not mean zero risk. |
| OS is EOL | Plan base image replacement with high priority. | No longer receives regular security patches. |

This matrix is an example. Each organization must define its SLAs, system scope, compliance requirements, and risk tolerance. For Internet-facing services or sensitive data workloads, gate thresholds may be stricter.

## 14. Handling False Positives and Exceptions

Scanners may report findings needing further investigation due to missing package metadata, custom distros, vendor backports, or lagging advisories. Do not dismiss a finding merely because the team has not reproduced the bug.

Triage process:

1. Verify the image reference/digest and actual package.
2. Cross-check the distro, package version, and vendor advisory.
3. Verify `fixed`/`affected`/`not affected` status and version range.
4. Assess exposure, attack vector, and reachability.
5. Document evidence if concluding the finding is not applicable.
6. If an exception is needed, record the CVE, image/package, rationale, owner, expiration date, and compensating controls.
7. Periodically review exceptions when scanner databases or images change.

Avoid broad wildcard allowlists or suppressing entire packages. GitLab's `vulnerability-allowlist.yml` feature currently requires Ultimate; findings matching the allowlist are excluded from `gl-container-scanning-report.json`, so it must be governed as a controlled risk decision. With Trivy CLI, `.trivyignore` or policy suppression can be used, provided rationale and review dates are recorded.

Do not strip findings from reports merely to achieve a green pipeline. Exceptions should have an owner and expiration date; once supporting evidence or mitigations expire, return the finding to the remediation workflow.

## 15. Remediating Vulnerabilities in Images

When patches exist, prioritize fixing at the build source:

- Update the base image to a supported version.
- Upgrade OS packages via the package manager in the Dockerfile.
- Update Java/Node/Python dependencies via lockfiles or dependency management.
- Remove unnecessary packages from the final stage.
- Use multi-stage builds to keep compilers, package managers, and build tools out of runtime images when not needed.
- Rebuild, rescan, and release a new digest.

Example Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
COPY target/service.jar /app/service.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

This example merely illustrates a lean runtime image running as a non-root user. Real base images must be selected based on distro policy, support lifecycle, and scan results. Do not pin an old tag indefinitely; update base images on a schedule and rebuild periodically to pick up security fixes.

Do not patch running containers in-place as a long-term fix. Temporary runtime changes cannot be reproduced as immutable images and are lost when containers are replaced. Fix the Dockerfile or dependencies, build a new image, and redeploy.

## 16. SBOMs and Traceability

A Software Bill of Materials (SBOM) lists components identified within an image. GitLab Container Scanning with supported analyzers can generate a CycloneDX SBOM artifact `gl-sbom-report.cdx.json` alongside the vulnerability report.

SBOMs are useful for:

- Knowing which packages and versions an image contains.
- Locating affected images when a new CVE is disclosed.
- Tracing components back to releases, commits, and image digests.
- Supporting audits and sharing component lists with customers or operations teams.
- Diffing SBOMs between two versions to see which packages were added, upgraded, or removed.

An SBOM alone does not prove an image is secure. It is a component inventory; combine it with vulnerability reports, provenance, image signatures, and release policies.

Store reports and SBOMs alongside the image digest or release ID. Storing only by mutable tags like `latest` makes it impossible later to know which image contents a report belonged to.

## 17. Rescanning Images and Handling Scanner Errors

An image that scanned clean today may yield new findings when advisory databases update. Therefore, in addition to build-pipeline scanning, maintain scheduled rescans of deployed or registry-stored images.

When a scan fails, distinguish two situations:

- **Scanner completed and found vulnerabilities:** a report exists and must be triaged per policy.
- **Scanner did not complete:** registry returned 401, database failed to download, image not found, timeout, or no report was generated. This is an unknown state, not a clean result.

With GitLab Container Scanning, enable detailed logging via `SECURE_LOG_LEVEL: "debug"` during investigation. For external registries, check `CS_REGISTRY_USER`, `CS_REGISTRY_PASSWORD`, region, and pull permissions. For multi-arch images, check `TRIVY_PLATFORM`. For custom distro images, verify the scanner detects the OS and package metadata correctly.

If no report appears, inspect job logs and the `gl-container-scanning-report.json` path. Never generate an empty JSON file to turn a pipeline green, as downstream stages may mistakenly treat the scan as complete.

## 18. Complete Pipeline Example

The following example builds and pushes an image tagged by commit SHA, scans that image using GitLab Container Scanning, and only then allows deployment:

```yaml
include:
  - template: Jobs/Container-Scanning.gitlab-ci.yml

stages:
  - build
  - test
  - deploy

build_image:
  stage: build
  script:
    - ./ci/build-and-push-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

container_scanning:
  stage: test
  variables:
    CS_IMAGE: "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
    CS_DISABLE_LANGUAGE_VULNERABILITY_SCAN: "false"
    CS_REPORT_OS_EOL: "true"
    CS_SEVERITY_THRESHOLD: "UNKNOWN"

deploy_staging:
  stage: deploy
  needs:
    - build_image
    - container_scanning
  script:
    - ./ci/deploy-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" staging
```

This pipeline:

1. Builds and pushes the image tagged with the commit SHA.
2. Scans the exact built image reference.
3. Enables language package checks and OS EOL detection.
4. Retains scan reports per the GitLab template.
5. Only executes deployment once both build and container scanning jobs complete successfully.

Note: `CS_SEVERITY_THRESHOLD` sets the minimum finding severity written to the report. If the organization needs to block based on severity or EPSS/KEV, add appropriate enforcement via security policies or dedicated check steps; do not assume setting a threshold implements the entire risk policy. Pin analyzer images and toolchains to tested versions, and ensure the registry disallows overwriting commit tags.

## 19. Common Errors and Remediation

| Symptom | Common Cause | Remediation |
| --- | --- | --- |
| Scanning stale image or wrong tag | `CS_IMAGE` does not match the newly built image. | Pass the exact image reference from build to scan; verify digest. |
| Scanner cannot pull image | Wrong registry credentials, region, or pull permissions. | Use read-only credentials and verify registry access. |
| No findings despite old image | Unrecognized distro, stale database, or `--ignore-unfixed` filtered results. | Check OS detection, DB, and filter settings. |
| Language package findings missing | `CS_DISABLE_LANGUAGE_VULNERABILITY_SCAN` is enabled by default. | Set to `"false"` if language package checks are required. |
| Duplicate findings | Container scanning and dependency scanning both detect dependencies. | Triage by report type and avoid double-counting in policies. |
| Scan job green despite vulnerabilities | Scan job outputs report, but no enforcement policy is configured. | Configure a dedicated gate or security policy by severity/risk. |
| Pipeline fails with no report | Scanner crashed before creating the file or artifact path is wrong. | Check job logs, registry, DB, and report path; treat as scan incomplete. |
| Multi-arch image shows differing results | Only a single platform was scanned. | Use `TRIVY_PLATFORM` and scan every architecture used in production. |
| Finding has no fixed version | Vendor has not released a patch or package is EOL. | Apply workarounds, reduce exposure, or change base image. |
| Image still shows CVE after package upgrade | Stale build cache/stage, another package pins the vulnerable version, or tag was not updated. | Inspect final image, package tree, and digest; build/push a new tag. |

## 20. Container Image Scanning and Triage Principles

- Scan the final image to be released, not only source code or base images.
- Use immutable tags or digests and deploy the exact image that was scanned.
- Integrate GitLab Container Scanning before the deploy step.
- Understand the scope across OS packages, language packages, binaries, and image configurations.
- Read CVEs, packages, installed/fixed versions, severities, and advisory sources.
- Combine CVSS with EPSS, KEV, exposure, attack vector, and reachability.
- Distinguish findings with patches, without patches, not affected, and OS EOL.
- Separate report filtering from enforcement; generating a scan report does not mean a policy blocks deployment.
- Do not use `--ignore-unfixed` or broad allowlists to conceal unaddressed risks.
- Manage exceptions with rationale, owners, and review deadlines.
- Rebuild images from the Dockerfile, rescan, and release a new digest after remediation.
- Store vulnerability reports and SBOMs tied to release identity.
- Rescan running images periodically as advisory databases evolve.
- Treat scanner failures or missing reports as incomplete scans, not clean results.

Container image scanning gives teams visibility into the packages and runtimes shipped in release artifacts. By scanning the exact image, triaging by severity alongside exploitation context, and tying results to an explicit policy, pipelines catch risks early while preserving evidence for triage, remediation, and re-verification.

## References

- [GitLab Docs: Container scanning](https://docs.gitlab.com/user/application_security/container_scanning/)
- [GitLab Docs: Scan a Docker container for vulnerabilities](https://docs.gitlab.com/tutorials/container_scanning/)
- [GitLab Docs: Container scanning troubleshooting](https://docs.gitlab.com/user/application_security/container_scanning/container_scanning_troubleshooting/)
- [Trivy Docs: Vulnerability scanning](https://trivy.dev/docs/latest/scanner/vulnerability/)
- [Trivy Docs: Filtering findings by severity and status](https://trivy.dev/docs/latest/configuration/filtering/)
- [Trivy Docs: Exit codes](https://trivy.dev/docs/latest/configuration/others/)
