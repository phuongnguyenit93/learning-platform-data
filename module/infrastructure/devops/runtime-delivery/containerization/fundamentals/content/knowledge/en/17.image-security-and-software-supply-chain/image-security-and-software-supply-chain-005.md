# Scanning Images for Vulnerabilities and Understanding Scan Limitations

Container images carry a base operating system, libraries, runtimes, and application dependencies. An image can run smoothly while still containing packages with CVEs, end-of-life libraries, or unpatched components. Image scanning helps surface known problematic components so engineering teams can prioritize updates before release and throughout the deployment lifecycle.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how images are constructed from layers, distributed through registries, and executed in runtimes. This lesson guides you through scanning images with common tools, interpreting results in context, and understanding why a single report cannot prove an image is completely secure.

## 1. What Do Scanners Look For?

Image scanners typically inspect an image's filesystem and metadata to identify software components, then match versions against vulnerability databases. Depending on the tool, a scanner can detect:

- Operating system packages such as OpenSSL, `curl`, `glibc`, `busybox`, or package managers.
- Application dependencies such as npm, Maven, Gradle, pip, RubyGems, and Go modules.
- Binaries or libraries with sufficient metadata for version identification.
- Certain dangerous configurations, secrets, or licenses if corresponding scanners are enabled.

When an affected package version is found, the tool cross-references advisories/CVEs and reports fields such as package, installed version, fixed version, CVE ID, severity, and path or package source where determinable.

Vulnerability scanning focuses on known problematic software components. It does not automatically prove:

- The application lacks logic bugs or vulnerabilities introduced by its own code.
- Malware or malicious behavior is absent.
- Exposed secrets are absent from layers, logs, or configurations.
- The runtime, kernel, host, and network are securely configured.
- Every dependency was accurately identified by the scanner.

These checks complement one another; never collapse an image vulnerability scan result into an overall security conclusion.

## 2. CVEs, Advisories, and Vulnerability Databases

**CVE (Common Vulnerabilities and Exposures)** is an identifier for a publicly disclosed vulnerability. A CVE record may link to descriptions, affected products, references, and severity assessments.

Scanners usually combine multiple sources:

- CVE databases and data from NVD.
- Linux distribution advisories such as Debian, Ubuntu, Alpine, Red Hat, or other vendors.
- Package and language ecosystem advisories.
- Scanner-vendor-specific metadata.

Not all sources update simultaneously or express versions in the same format. A distribution may backport security patches into a package while keeping most of the upstream version intact. Thus, naive version number comparisons can yield inaccurate results without considering vendor release revisions and advisories.

For example, a package with an upstream version lower than the latest release is not necessarily vulnerable if the vendor backported the fix. Conversely, a package with a version newer than a generic threshold might still be affected by a vendor-specific advisory.

Scan results depend on database freshness. Reports must record scan timestamp, scanner version, and database state so differences between scans can be reproduced and explained.

## 3. Common Result Fields

| Field | Meaning |
|---|---|
| Package | Identified component |
| Installed version | Version found inside the image |
| Fixed version | Version marked as fixed by an advisory, if available |
| Vulnerability ID | CVE or advisory identifier |
| Severity | Severity level per the scoring source |
| Package type | OS package or application dependency |
| Location | Path, manifest, or metadata aiding traceability |
| Data source | Advisory or database source used for the finding |
| Published/modified time | When the advisory was published or updated |

One package can be linked to multiple CVEs. Conversely, one CVE can appear across multiple packages or paths within the same image. Examine package identity, ecosystem, and advisory before summing affected component counts.

Levels such as Critical, High, Medium, and Low classify severity, typically based on CVSS or data-source rules. Severity does not directly indicate the probability of successful exploitation inside your organization's environment.

## 4. Scanning Images with Trivy

Trivy is a scanner capable of checking images, filesystems, repositories, and certain configurations. To scan solely for image vulnerabilities and filter for High/Critical levels:

~~~bash
trivy image --scanners vuln --severity HIGH,CRITICAL registry.example.com/team/api:1.2.0
~~~

Scan a local image:

~~~bash
docker build -t payments-api:local .
trivy image payments-api:local
~~~

Show only vulnerabilities with a scanner-recognized fix:

~~~bash
trivy image --ignore-unfixed --severity HIGH,CRITICAL payments-api:local
~~~

The `--ignore-unfixed` option helps focus on findings with an upgrade path, yet hides unpatched vulnerabilities. Never use this filtered output as the sole report if policy requires visibility into full exposure.

Export a JSON report to save as a CI artifact:

~~~bash
trivy image --format json --output trivy-report.json payments-api:local
~~~

Option names and detailed behavior can vary by Trivy version. Record the tool version with the report and consult documentation matching the version in use.

## 5. Scanning Images with Grype

Grype is a vulnerability scanner for images and supported artifact sources. Example:

~~~bash
grype payments-api:local
~~~

Scan an image from a registry:

~~~bash
grype registry.example.com/team/api:1.2.0
~~~

Export JSON:

~~~bash
grype registry.example.com/team/api:1.2.0 -o json > grype-report.json
~~~

Grype uses a package catalog and vulnerability database to match packages against advisories. Results may differ from Trivy due to differences in package cataloging, data sources, version comparison rules, and database update times.

If two scanners disagree, do not pick the less severe result out of convenience. Compare package names, ecosystems, distro releases, installed versions, fixed versions, advisory sources, and database timestamps.

## 6. Scanning with Docker Scout

Docker Scout provides component and vulnerability analysis for images. Example:

~~~bash
docker scout cves payments-api:local
~~~

Scan a pushed image:

~~~bash
docker scout cves registry.example.com/team/api:1.2.0
~~~

Results can be grouped by package, vulnerability, and remediation availability. Availability depends on Docker CLI version, plugins, and Docker Scout service access.

Do not assume Trivy, Grype, and Docker Scout will output identical CVE counts. Each tool maintains its own data feeds, detection algorithms, package handling, and filtering defaults.

## 7. A Repeatable Image Scanning Workflow

A simple lab workflow:

1. Build the image from a Dockerfile.
2. Record the image tag and digest.
3. Update the scanner database per tool mechanics.
4. Run the scan with defined severity and scanner settings.
5. Save the JSON or machine-readable report.
6. Inspect Critical/High findings and identify source packages.
7. Update packages/base images or document justified exceptions.
8. Rebuild the new image and rescan.
9. Compare before and after reports.

Example:

~~~bash
docker build -t payments-api:1.2.0 .
docker image inspect --format '{{index .RepoDigests 0}}' payments-api:1.2.0
trivy image --severity HIGH,CRITICAL --format json --output scan-before.json payments-api:1.2.0
~~~

If the image has not been pushed yet, `RepoDigests` may be empty. You can track the local image using its image ID; after pushing, record the registry-returned digest to pinpoint the immutable artifact.

Do not save only the final report. Before/after reports prove which findings were eliminated by patching and which still persist.

## 8. Reading Results by Risk Level

Severity is a starting point for prioritization, not the sole automated decision. When evaluating a finding, consider:

- **Severity:** CVSS score or vendor severity.
- **Exploitability:** whether an exploit is public or real-world exploitation evidence exists.
- **Exposure:** whether the package is used in processes, endpoints, or externally reachable paths.
- **Exploitation prerequisites:** does it require local access, user interaction, special configs, or network access?
- **Impact:** can it leak data, execute code, escalate privileges, or cause denial of service?
- **Patch availability:** is a fixed version or vendor-supported workaround available?
- **Image role:** is it a production, build-only, test, or internal utility image?

A Critical CVE in a network-reachable package actively used by the process needs high priority. A High CVE in an unloaded component or build-only environment may pose a different actual risk, yet still needs assessment because the package could be invoked via another path or copied into the runtime image.

Sources such as CISA Known Exploited Vulnerabilities (KEV) and EPSS add signals on known exploitation or estimated exploitation probability. They do not replace analyzing exploit conditions and system-specific exposure.

## 9. Fixed Versions and Remediation Limits

If a scanner reports a fixed version, check where that package originated:

- An OS package installed via `apt`, `apk`, `dnf`, or another package manager.
- A dependency declared in a lockfile.
- A binary downloaded directly or copied into the image.
- A library supplied by the runtime or base image.

Prefer updating via official package or dependency managers, then rebuilding the image. Never patch a running container directly as a long-term fix; changes inside a container vanish on recreate and fail to yield a verifiable artifact.

A fixed version may be missing because:

- The vendor has not released a patch yet.
- The distribution uses backports and the scanner needs advisories to recognize them.
- The package is end-of-life or no longer tracked by the database.
- The scanner does not recognize a vendor-specific patch.
- The dependency requires a major version upgrade with breaking-change risk.

When no patch exists, reduce exposure by removing unneeded packages, disabling vulnerable features, restricting network or process privileges, switching to a supported base image, and tracking advisories. These are temporary risk mitigations, not equivalents to the CVE being fixed.

## 10. Why Do Scan Results Have False Positives?

A false positive is a reported finding where the package is actually unaffected given the environment or vendor state. Common causes:

- The scanner compares upstream versions without recognizing a distro backported fix.
- A package is misidentified due to missing metadata or vendor-customized binaries.
- An advisory applies to a different distro release.
- A package shares a name across different ecosystems or packaging schemes.
- The scanner has not updated to the latest advisory data.
- A package was patched separately without clear metadata indicators.

When suspecting a false positive:

1. Identify the exact distro, release, package name, and revision.
2. Read official vendor advisories rather than relying solely on CVE summaries.
3. Check package changelogs/release notes and patch evidence.
4. Cross-check results with another scanner if needed.
5. Document an exception with an owner, justification, and expiration date.

Never dismiss a finding simply because a package "looks unused." You need concrete evidence regarding the package, deployment, and impact scope.

## 11. Why Do Scan Results Have False Negatives?

A false negative is a real vulnerability that the scanner fails to detect. Common causes:

- The scanner cannot identify binaries or packages lacking metadata.
- Dependencies are directly bundled/vendored without manifests or lockfiles.
- Components are downloaded at runtime instead of residing inside the image.
- The database lacks the CVE/advisory or is out of date.
- The package ecosystem or distro is not fully supported.
- The scanner checked only one platform of a multi-architecture image.
- The flaw lies in configuration, application logic, or runtime behavior rather than a known package.
- Software was copied from another stage or installed in a way the scanner fails to catalog.

Zero findings does not mean an image has zero vulnerabilities. It only means the scanner found no components matching its database and inspection scope at that moment.

## 12. Effects of Docker Layers and Multi-Stage Builds

Scanners typically analyze the final image filesystem, yet layer and artifact handling differs by tool. OCI images store immutable layers; deleting a file in a later layer does not erase bytes written in an earlier layer.

Example:

~~~dockerfile
FROM debian:bookworm
RUN apt-get update && apt-get install -y curl
RUN apt-get purge -y curl && rm -rf /var/lib/apt/lists/*
~~~

The final filesystem may no longer show the `curl` package in the merged root filesystem, yet the older layer still holds the downloaded data. Depending on the scanner and check type, removed packages may not appear in the final catalog even though bytes persist in layers. Avoid installing unneeded packages and deleting them in later layers; combine install/cleanup in a single layer or use multi-stage builds to copy only needed artifacts.

With multi-stage builds, the final runtime image does not necessarily hold builder-stage packages. Scanning the runtime image focuses on artifacts shipped in the final image. If policy mandates checking toolchains/build environments, scan the build stage or corresponding build artifacts separately.

Do not confuse scanning an image filesystem with scanning source code or build contexts. Secrets copied into a layer and deleted in a later layer can still remain in image history/layer data. Use build secret mounts and dedicated secret scanning for repositories and build contexts.

## 13. Multi-Architecture Images and Scan Coverage

A multi-platform tag can point to an OCI image index or Docker manifest list where each platform has its own child manifest, such as:

- `linux/amd64`
- `linux/arm64`
- `linux/arm/v7`

Each child manifest can contain different packages and binaries. A scanner running on an AMD64 host may pick the AMD64 manifest when resolving a tag, while ARM64 production runs a different image under the same tag.

To avoid blind spots:

1. Inspect the image index and list of published platforms.
2. Identify the child manifest digest for every supported platform.
3. Scan each platform or specify platforms as supported by the scanner.
4. Record both digest and platform inside the report.
5. Release only after all target platforms have been evaluated.

You can inspect an image index:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.2.0
~~~

Output displays manifests/platforms published by the registry. Where scanners support platform selection, use the appropriate flag per tool version docs. Otherwise, pull or reference child manifest digests individually to ensure the scanner analyzes the right artifact.

## 14. SBOMs Add Context to Scan Results

A Software Bill of Materials (SBOM) is an inventory of software components inside an artifact. An SBOM can describe packages, versions, suppliers, dependency relationships, and component identifiers.

You can generate an SBOM using Syft:

~~~bash
syft payments-api:local -o cyclonedx-json > payments-api.sbom.json
~~~

SBOMs help:

- Reveal which packages an image contains.
- Compare components between two releases.
- Match newly disclosed CVEs against already released images.
- Store component evidence alongside image digests.
- Support investigations when a library or package turns out problematic.

An SBOM is not a security certification. It can miss components if the scanner fails to identify them, does not reflect runtime state, and does not assess exploitability itself. Record the SBOM generator, format, version, and artifact digest.

## 15. Structuring Scans in CI/CD

A sound pipeline can be organized into gates:

~~~mermaid
flowchart TD
    A[Source and lockfiles] --> B[Dependency/source checks]
    B --> C[Build image]
    C --> D[Generate SBOM]
    D --> E[Scan image per platform]
    E --> F[Evaluate policy]
    F -->|Pass| G[Push/publish artifact]
    F -->|Fail| H[Fix or time-bound exception]
    H --> C
    G --> I[Sign and store provenance]
    I --> J[Deploy by digest]
    J --> K[Rescan periodically as database updates]
~~~

Artifacts and records to retain:

- Commit/source revision.
- Dockerfile and build configuration.
- Image digest, tag, and platform.
- Scanner name/version and database timestamp.
- SBOM and scan reports.
- Policy thresholds and approved exceptions.
- Remediation and release outcomes.

Do not scan only once at build time. New CVEs can be disclosed after an image is published; rescan the registry or deployed image inventory on a schedule and upon major advisories.

## 16. Building Release-Gating Policies

Scan policies must define pipeline blocking criteria. Example:

| Condition | Recommended Action |
|---|---|
| Critical with known exploit and exposed image | Block release, prioritize emergency remediation |
| Critical/High with fixed version | Block per policy or require fix before release |
| High without a patch | Evaluate exposure, mitigate, and grant time-bound exception |
| Medium/Low | Record, track, and address per SLA |
| Suspected false positive | Require evidence and exception review |
| End-of-life OS | Upgrade base image or plan platform migration |

This is a policy design template, not a universal threshold. Blocking thresholds must factor in workload type, data sensitivity, exposure, SLOs, patchability, and organizational rules.

Exceptions must include:

- Specific vulnerability/package.
- Affected image digest or release.
- Justification for temporary acceptance and supporting evidence.
- Mitigating controls.
- Approving owner.
- Expiration date and closure criteria.

Never use permanent ignore files just to turn dashboards green. Exceptions must be revisited when fixed versions arrive, new exploits surface, or images are rebuilt.

## 17. Limits of Evaluating Severity and Exploitability

CVSS describes severity based on technical properties of a vulnerability. It does not always reflect actual exposure. For example:

- A library with high CVSS used only in the build stage and absent from the runtime image.
- A High package sitting inside a public API with a call path to the vulnerable function.
- A CVE with a public exploit where the container does not enable the affected feature.
- A flaw requiring local access where the container runs privileged or mounts sensitive host paths, changing exploitation conditions.

When prioritizing, combine CVSS with KEV/EPSS, network exposure, privileges, package reachability, runtime configuration, and processed data sensitivity.

Never claim a package is "unreachable" merely because searching source code does not show its name. Dependencies can load indirectly via plugins, reflection, or calls from other binaries. Reachability analysis requires ecosystem-appropriate tooling and evidence.

## 18. Scanners Do Not Replace Configuration and Runtime Checks

Image vulnerability scans do not fully evaluate:

- Whether containers run as root or non-root.
- Whether `privileged` mode or overly broad capabilities are enabled.
- Whether the root filesystem is read-only.
- Whether the Docker socket or sensitive host paths are mounted.
- Whether secrets are baked into the image or environment variables.
- Whether network policies and port publishing are appropriate.
- Whether runtime actually executes the scanned image digest.
- Whether the host kernel, container runtime, and orchestration layer are patched.

Combine checks:

| Check | Scope |
|---|---|
| Image vulnerability scan | Known CVEs in packages and dependencies |
| SBOM | Software components contained in an artifact |
| Secret scan | Exposed credentials/tokens in source or artifacts |
| Misconfiguration scan | Dockerfiles, Compose, Kubernetes, and related configs |
| Malware/integrity scan | Indicators of malware or unexpected changes per tool capability |
| Runtime monitoring | Process, network, file behavior, and drift while running |
| Host/platform patching | Kernel, Docker Engine, `containerd`, and host OS |

## 19. Handling a Finding End-to-End

Suppose a scanner reports a High CVE in the OpenSSL package of an API image:

1. Record the image digest, platform, package name, installed version, and advisory.
2. Check whether the package comes from the OS or is bundled by the application.
3. Read the distro/vendor advisory to determine if a patched release exists.
4. Review the fixed version and application compatibility.
5. Update the base image or package in the Dockerfile.
6. Rebuild the image from controlled sources.
7. Generate an SBOM and rescan the exact digest/platform.
8. Compare before/after reports; confirm the finding disappeared or explain why it remains.
9. Run functional tests and other security checks.
10. Publish the artifact by digest, storing reports and provenance.

If no fixed version exists, document an exception, reduce exposure, and monitor advisories. Never patch packages directly inside a running production container because those changes are absent from the image artifact and disappear on container recreate.

## 20. Useful Commands for Image Investigation

Inspect image and digest:

~~~bash
docker image inspect --format '{{.Id}} {{json .RepoDigests}}' payments-api:local
~~~

Inspect layer history:

~~~bash
docker history --no-trunc payments-api:local
~~~

Check OS metadata inside a container if the image has a shell and package metadata:

~~~bash
docker run --rm --entrypoint sh payments-api:local -c 'cat /etc/os-release'
~~~

Distroless or `scratch` images may lack shells and package managers. In those cases, use scanners/SBOM tools that read the image directly or inspect build pipeline metadata; do not conclude an image has no packages simply because `sh` cannot run.

For pushed images, use digests instead of mutable tags when scan evidence must tie to an exact artifact:

~~~text
registry.example.com/team/api@sha256:<digest>
~~~

Tags can move to another digest after a scan. Deploying by tag without digest verification risks running a different artifact than the one scanned.

## 21. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Scanner reports no package database found | Minimal image or stripped package manager metadata | Use binary/SBOM cataloging and verify components manually |
| Two scanners report different CVE counts | Different databases, advisory mappings, or package detectors | Compare packages/versions/sources and DB timestamps |
| Old package version yet vendor states patched | Distro backport or custom revision | Cross-check vendor advisories and changelogs |
| No fixed version available | Vendor has not released patch or package is EOL | Reduce exposure, change platform, or issue time-bound exception |
| Tag scan checked unexpected platform | Scanner picked host platform or default index entry | Identify child manifest digests and scan each platform |
| Clean scan yet runtime still exploited | Unknown CVE, logic bug, misconfiguration, or runtime exposure | Combine source, config, secret, and runtime checks |
| Finding disappeared after deleting package in later layer | Scanner catalogs final filesystem or skips old layers | Inspect layers/history and keep sensitive data out of layers |
| Scan report not reproducible | Scanner/DB updated or tag moved to new digest | Save scanner version, DB timestamp, and image digest |

## 22. Pre-Release Image Checklist

- [ ] Identify image digest and all target release platforms.
- [ ] Update vulnerability database and record scan timestamp.
- [ ] Scan OS packages and application dependencies.
- [ ] Store SBOM and scan reports.
- [ ] Evaluate Critical/High findings by exposure, exploitability, and fixed version.
- [ ] Cross-check vendor advisories when suspecting backports/false positives.
- [ ] Inspect unrecognized packages or manually bundled components.
- [ ] Scan every supported child manifest/platform.
- [ ] Resolve findings with fixed versions by rebuilding the image.
- [ ] Record exceptions with owner, reason, and expiration date for unfixable findings.
- [ ] Combine secret, misconfiguration, and runtime checks.
- [ ] Deploy the exact scanned digest and sign/record provenance per workflow.
- [ ] Schedule periodic rescans of active images as databases/advisories update.

## 23. Key Takeaways

- Image scanners identify packages/dependencies and match them against CVE/advisory databases.
- Results depend on scanner, database, distro metadata, package detection, and scan timing.
- Vendor backports can cause simple version comparisons to yield false positives.
- Metadata-less binaries, bundled dependencies, or unscanned platforms can cause false negatives.
- Severity does not equal exploitability in a specific environment; factor in exposure, reachability, KEV/EPSS, and fixed versions.
- Scanners typically inspect image artifacts; source code, build contexts, runtimes, and hosts need separate checks.
- Multi-platform images hold distinct child manifests; identify and scan each platform accurately.
- SBOMs reveal components yet do not prove an image is secure.
- Store reports alongside image digest, scanner version, and database timestamp for traceability.
- Rebuild images from controlled sources after patching; never treat live container edits as durable remediation.
- Rescan periodically because new advisories can emerge after an image has been released.

Image scanning is a critical source of evidence in the software supply chain, yet results reflect only the components a scanner can detect and data available at scan time. By binding reports to digests, assessing findings in context, managing time-bound exceptions, and combining complementary security layers, operations teams can make better risk-informed release decisions.
