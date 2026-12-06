# Checking Vulnerabilities, SBOMs, or Signatures at Appropriate Checkpoints

A container image passes through multiple stages before running in production: source code is checked, dependencies are resolved, the image is built, pushed to a registry, tested, approved, and deployed. Scanning only once or signing an image at the end of a pipeline without verifying at deployment time can leave organizations exposed to newly disclosed vulnerabilities, accidental deployment of the wrong artifact, or running images of unknown origin.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how images and layers are built, distributed through registries, executed in runtimes, and managed across the deployment lifecycle. This lesson explains where to place vulnerability, Software Bill of Materials (SBOM), signature, and provenance checkpoints in CI/CD; how to bind evidence to the exact image digest; and how to enforce policies from build through deployment.

## 1. Why Are Multiple Checkpoints Needed?

Each check answers a different question:

| Mechanism | Key Question | Generated Evidence |
|---|---|---|
| Dependency/source scan | Do source code or declared dependencies carry vulnerabilities or risks? | Dependency, secret, license, or source finding reports |
| Image vulnerability scan | Do actual packages inside the image have known CVEs? | Vulnerability report tied to image and scan timestamp |
| SBOM | Which software components are inside the artifact? | Inventory of components and dependencies |
| Image signature | Does the artifact match the digest and was it signed by a trusted identity? | Cryptographic signature |
| Provenance/attestation | From which source and build process was the artifact built? | Verifiable claims about builder, source, and build process |
| Deployment policy | Does the artifact satisfy criteria to run in this environment? | Allow/deny decision with rationale |

No single mechanism replaces the others. An SBOM does not prove the absence of CVEs; a clean scanner report does not prove the artifact came from trusted source; a valid signature does not mean the image has no vulnerabilities.

## 2. Identifying the Artifact to Protect

Tags like `payments-api:2.7.0` are convenient for humans, yet can be updated to point to different contents. A digest identifies specific manifest content:

~~~text
registry.example.com/team/payments-api@sha256:<digest>
~~~

Scan, SBOM, signature, provenance, and deployment decisions should bind to the digest. If a pipeline scans a tag and the tag is overwritten before deployment, the scan evidence may no longer apply to the running artifact.

For multi-architecture images, a tag can point to an OCI image index containing multiple child manifests, such as `linux/amd64` and `linux/arm64`. Identify the index digest, published platforms, and child manifests selected by runtimes. Policies must ensure all target platforms are checked.

A crucial operational rule is building one candidate artifact, checking that artifact, and promoting the exact same digest from staging to production. Never rebuild images per environment if you want to preserve the link between verification results and deployed content.

## 3. Placing Checkpoints in the Pipeline

A pipeline typically arranges controls in the following sequence:

~~~mermaid
flowchart TD
    A[Commit / pull request] --> B[Source, dependency, secret, and license checks]
    B --> C[Build candidate image]
    C --> D[Push image by digest to registry]
    D --> E[Generate SBOM from final image]
    E --> F[Scan CVEs per platform]
    F --> G[Evaluate policy and exceptions]
    G -->|Pass| H[Sign image and issue attestations]
    G -->|Fail| X[Block release or remediate]
    H --> I[Verify signature, provenance, and SBOM]
    I --> J[Deploy exact digest]
    J --> K[Rescan registry and monitor runtime]
~~~

Checkpoints can be grouped into phases:

1. **Pull request:** catch risky dependencies, committed secrets, insecure build configs, and incompatible licenses as early as possible.
2. **Post-build:** inspect the final image, generate an SBOM, and scan packages and configurations.
3. **Pre-release:** enforce policies on severity, exploitability, fixed versions, and exceptions.
4. **Pre-deploy:** verify digest, signatures, signer identity, and mandatory attestations.
5. **Post-deploy:** monitor runtimes and rescan registry images as CVE data evolves.

Not every heavy check must run on every commit. Position checkpoints for rapid feedback without skipping mandatory controls prior to release.

## 4. Checking Dependencies Before Building

At the source/PR stage, scanners analyze lockfiles and manifests for CVEs or unapproved licenses. Examples:

- npm: `package-lock.json` or `pnpm-lock.yaml`.
- Java: Maven/Gradle dependency graphs and lock/version catalogs if used.
- Python: requirements/lock files.
- Go: `go.mod` and `go.sum`.
- .NET: `project.assets.json` and package references.

Early source scanning alerts developers to dependencies needing upgrades before image builds occur. However, lockfiles do not capture everything in the final image: base images, OS package-manager installations, manually downloaded binaries, or libraries copied from build stages may never appear in application manifests.

Source scans therefore complement image scans. Never use a dependency scan report as a substitute for scanning the final image filesystem.

## 5. Scanning Build Configurations and Secrets

Before or during builds, inspect Dockerfiles and build contexts to catch:

- Running containers as root unnecessarily.
- Using end-of-life base images.
- Using mutable tags where digests should be pinned.
- Copying the entire repository or unnecessary files into the image.
- Leaving package manager caches or toolchains in the runtime image.
- Baking passwords, tokens, or private keys into layers.
- Passing secrets via `ARG` or `ENV`.

Secrets can persist in earlier layers even if a Dockerfile deletes files in a later layer. Use BuildKit secret mounts for secrets required during builds and run secret scanners on repositories and build contexts.

Example mounting a secret in a Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=package_token \
    TOKEN="$(cat /run/secrets/package_token)" && \
    /usr/local/bin/fetch-private-dependency
~~~

The fetch command in the example represents a project tool. The secret is mounted temporarily inside the build step rather than committed into an ordinary layer. Still ensure the command neither prints secrets to logs nor copies them into outputs.

## 6. Generating an SBOM from the Final Image

An SBOM (Software Bill of Materials) inventories the components present inside an artifact. Depending on format and tooling, it can record package names, versions, suppliers, component identifiers, licenses, and dependency relationships.

Two widespread formats:

- **SPDX:** standard for representing component and license information.
- **CycloneDX:** SBOM and software supply-chain data format.

Generate an SBOM from an image using Syft:

~~~bash
syft registry.example.com/team/payments-api:2.7.0 \
  -o cyclonedx-json > payments-api.sbom.cdx.json
~~~

Or SPDX JSON:

~~~bash
syft registry.example.com/team/payments-api:2.7.0 \
  -o spdx-json > payments-api.sbom.spdx.json
~~~

Generating the SBOM from the final image records packages actually shipped in the runtime artifact. If you need visibility into build tools or dependencies present only in build stages, scan the build environment separately or retain a build-stage SBOM for governance needs.

SBOM completeness depends on tool detection capabilities. Unlabeled binaries, bundled libraries, or custom packages might not be fully detected. Reports should record the generating tool and version, format, image digest, and timestamp.

## 7. An SBOM Is Not a Vulnerability Report

An SBOM describes components. A vulnerability scanner matches those components against advisory/CVE databases. You can re-evaluate an existing SBOM when new CVEs emerge without rebuilding the image, provided the SBOM is sufficiently detailed and package metadata remains accurate.

| Document | Answers |
|---|---|
| SBOM | Which components and versions does the image contain? |
| Vulnerability report | Which components are affected by known advisories/CVEs? |
| License report | Which licenses do components carry and do they comply with policy? |
| Provenance | Which source, builder, and process produced the artifact? |
| Signature | Was the artifact digest signed by a trusted identity? |

An SBOM does not guarantee an image is secure. Nor does it capture runtime details such as loaded processes, host configuration, or exploitability paths.

## 8. Scanning Images for Vulnerabilities

After building, scan the final image to identify OS packages and application dependencies with CVEs. Example with Trivy:

~~~bash
trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  registry.example.com/team/payments-api:2.7.0
~~~

Pipelines can fail when findings exceed a threshold:

~~~bash
trivy image \
  --scanners vuln \
  --severity CRITICAL,HIGH \
  --exit-code 1 \
  registry.example.com/team/payments-api:2.7.0
~~~

Option to filter out unpatched findings:

~~~bash
trivy image --ignore-unfixed --severity HIGH,CRITICAL \
  registry.example.com/team/payments-api:2.7.0
~~~

Do not rely on `--ignore-unfixed` as your sole report if policy requires visibility into vulnerabilities lacking fixes. For pushed images, prefer scanning by digest reference rather than tag alone.

Grype is another option:

~~~bash
grype registry.example.com/team/payments-api:2.7.0
~~~

Scanners can yield differing results due to data sources, package cataloging methods, distro backport handling, and database update times. When discrepancies arise, compare package identity, distro release, installed version, advisory, and fixed version.

## 9. Evaluating Severity and Exploitability

Severity is a prioritization signal, not the sole release criterion. When reviewing findings, examine:

- CVSS score or vendor severity rating.
- Presence of public exploits or listing in CISA Known Exploited Vulnerabilities (KEV).
- EPSS or other exploitation probability signals if used by your organization.
- Whether the package is active in the runtime image and reachable from request paths.
- Whether exploitation prerequisites align with container configuration and process privileges.
- Availability of a fixed version or vendor-supported workaround.
- Whether the image runs in production, a build stage, testing, or internal tooling.

A Critical CVE in a network-exposed package warrants top priority. A finding in a build-only tool absent from the final runtime image carries different exposure, though the build environment still needs protection.

Never assume a package is unaffected simply because a scanner seems to report a false positive or an old version string. Many distros backport patches without changing upstream version numbers in ways scanners expect. Cross-check official vendor advisories and changelogs.

## 10. Setting Policy Gates for Vulnerability Scans

Policy gates translate scan findings into pass/block decisions. Example:

| Condition | Recommended Action |
|---|---|
| Critical with known exploit and exposed production image | Block release, require remediation |
| Critical/High with fixed version available | Require upgrade and rebuild before release |
| High without available fix | Assess exposure, mitigate, and grant time-bound exception |
| Medium/Low | Record and remediate within SLA |
| Suspected false positive | Review evidence and approve exception |
| Base OS reached end of life | Migrate to a supported base image |

This is a design template, not a universal threshold for every organization. Actual policies must reflect service criticality, data sensitivity, exposure, SLOs, regulatory obligations, and patching capacity.

Exceptions should record:

- Affected CVE/package and image digest.
- Rationale for inability to fix yet and assessment evidence.
- Mitigating controls.
- Owner and approver.
- Expiration date and closure criteria.

Never maintain permanent ignore files merely to keep dashboards clean. Whenever a fixed version ships, a new exploit emerges, or the image is rebuilt, exceptions must be re-evaluated.

## 11. Signing Images for Integrity and Signer Authenticity

Image signatures bind to an artifact's digest, allowing consumers to verify the digest was signed by a trusted identity or key. Example with Cosign using a key:

~~~bash
cosign sign --key cosign.key \
  registry.example.com/team/payments-api@sha256:<digest>
~~~

Verification:

~~~bash
cosign verify --key cosign.pub \
  registry.example.com/team/payments-api@sha256:<digest>
~~~

These commands illustrate key-based signing/verification. Manage private keys in a KMS or secret store, restrict who may sign, and safeguard public keys/trust policies on the verifier side.

Cosign also supports keyless signing in OIDC-enabled environments. With keyless signing, verifiers must validate identity, issuer, and certificate constraints per policy; never accept any signature merely because its certificate is cryptographically valid.

A signature only proves the digest was signed by an authorized signer under the trust policy. It does not prove the image lacks CVEs, has a complete SBOM, or came from a secure build pipeline. Binding those claims requires issuing and verifying corresponding attestations.

## 12. Signing After Verification and Binding to Immutable Digests

A standard release sequence is:

1. Build candidate image.
2. Push image so the registry assigns a digest.
3. Generate SBOM and scan the exact digest/platform.
4. Enforce policy gates.
5. If passed, sign the digest and emit attestations.
6. Archive reports, SBOMs, provenance, and release records.
7. Deploy that exact digest.

If an image is modified or rebuilt after signing, the digest changes and the old signature no longer validates the new artifact. Re-run required checks and sign the new digest.

Avoid workflows that scan a tag, rebuild under the same tag, and deploy without rescanning. Tags do not guarantee content immutability.

## 13. SBOM Attestations and Cosign

SBOMs can be attached as attestations bound to the image digest. Example:

~~~bash
cosign attest \
  --key cosign.key \
  --type cyclonedx \
  --predicate payments-api.sbom.cdx.json \
  registry.example.com/team/payments-api@sha256:<digest>
~~~

Verify attestation:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type cyclonedx \
  registry.example.com/team/payments-api@sha256:<digest>
~~~

Syntax and predicate types depend on the Cosign version and attestation format. Check corresponding documentation, verify the subject digest inside the predicate, and enforce signer/identity policies.

Attestations bind structured claims to an artifact. They do not automatically make the claim truthful; verifiers must still trust the issuing identity and the process generating the predicate.

## 14. Provenance and Build Attestations

Provenance describes how an artifact was produced. Depending on the standard and builder, it can include:

- Source repository and revision.
- Build definition or workflow.
- Builder identity/version.
- Input materials and dependencies.
- Build parameters.
- Build timestamp and outcome.
- Output artifact digest.

Provenance verifies whether an image came from an authorized repository, branch, workflow, and builder. It complements image labels like commit SHAs: labels are self-declared metadata, whereas signed attestations let verifiers validate build origin.

Never accept provenance based solely on repository name. Constrain workflow identity, issuer, source ref, builder, and subject digest via policy. If untrusted users can modify the builder or workflow, provenance may reflect an unsafe build process.

## 15. Pre-Push and Post-Push Checkpoints

Local image scanning before pushing provides rapid feedback. However, prior to release, verify the pushed image by exact digest:

| Timing | Benefits | Limitations |
|---|---|---|
| Pre-push | Fast feedback, blocks bad images before reaching registry | May not fully represent final published/indexed artifact |
| Post-push by digest | Inspects the exact artifact deployments will pull | Requires registry access and pipeline time |
| At deploy time | Blocks non-compliant artifacts from entering environments | Depends on verifier/admission integration |
| Post-deploy/periodic | Detects newly disclosed CVEs or drift | Does not replace pre-run checks |

For systems with automated registry scanning, scan results may update asynchronously after push. Pipelines must wait for scan completion and evaluate the exact digest rather than treating upload completion as verified.

## 16. Checking Multiple Platforms

Multi-architecture image indexes contain child manifests per platform. A scanner running on an AMD64 host may default to scanning only the AMD64 child manifest, while ARM64 production nodes run a different artifact under the same tag.

Process:

1. Inspect the image index to list platforms.
2. Identify the index digest and child manifest digests.
3. Scan every platform supported by your deployment targets.
4. Generate or store platform-specific SBOMs if components differ.
5. Enforce policy across all target platforms.
6. Sign and deploy the appropriate digest/index per distribution strategy.

Inspect manifest details:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/team/payments-api:2.7.0
~~~

Use platform-selection flags if supported by your tools. Otherwise, pull or reference individual child manifest digests to scan their exact contents. Never treat a scan of one architecture as proof for all architectures.

## 17. Verification at Deployment Time

CI may build and sign the right image, yet deployment could still select the wrong tag, digest, or registry. Before running workloads, deployment systems should verify:

- The image reference is an approved digest.
- The signature is valid and the signer/identity is on the allowlist.
- Provenance confirms an authorized source and workflow.
- SBOM attestations bind to the same subject digest.
- Vulnerability status complies with current policy.
- Any exceptions remain valid and match the artifact/environment.

With Kubernetes, admission controllers or policy engines can verify signatures and attestations before admitting workloads. With standalone Docker Engines, verification can execute in the deployment pipeline or tooling before invoking `docker run`/Compose.

Never verify signatures once in CI and skip verification at deployment. The runtime trust boundary must validate the artifact actually requested.

## 18. Promoting the Same Digest Across Environments

A reliable process builds once and promotes the same digest:

~~~text
Build -> Scan -> SBOM -> Sign -> Staging -> Verify -> Production
~~~

Staging and production run the identical digest. Only runtime configuration—such as environment variables, secrets, networking, and volumes—changes per environment.

Rebuilding for production can yield an artifact different from staging despite using the same source commit. In that case, SBOMs, scans, provenance, and signatures must be regenerated for the new digest.

Promoting the same digest links staging verification directly to the production artifact and supports rolling back to known-good digests.

## 19. Continuous Scanning After Release

CVEs can be disclosed after an image has already been deployed. An image that was clean at build time can become vulnerable once new advisories publish.

Best practices:

- Store SBOMs indexed by image digest.
- Maintain an inventory of running images and retained registry images.
- Rescan whenever vulnerability databases or advisories update.
- Prioritize CVEs with active exploits or affecting exposed packages.
- Open remediation tickets/deadlines for affected images.
- Verify images are rebuilt, signed, and deployed after remediation.

Do not overwrite old reports when new reports arrive. Historical records show when vulnerabilities were discovered, which artifacts were impacted, and when remediation occurred.

## 20. Example Pipeline Using Common Tools

The example below illustrates the sequence of operations. Registry values, digests, keys, and versions must be supplied by the pipeline from trusted sources:

~~~bash
# 1. Build and push image; save build metadata to capture digest.
docker buildx build \
  --push \
  --metadata-file build-metadata.json \
  -t registry.example.com/team/payments-api:2.7.0 .

# 2. Extract digest from Buildx metadata.
DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
IMAGE_REF="$(printf '%s@%s' 'registry.example.com/team/payments-api' "$DIGEST")"

# 3. Generate SBOM from artifact by digest.
syft "$IMAGE_REF" -o cyclonedx-json > payments-api.sbom.cdx.json

# 4. Scan vulnerabilities and fail pipeline per example policy.
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE_REF"

# 5. Sign digest after gates pass.
cosign sign --key cosign.key "$IMAGE_REF"

# 6. Attach SBOM attestation to the exact digest.
cosign attest --key cosign.key --type cyclonedx \
  --predicate payments-api.sbom.cdx.json "$IMAGE_REF"
~~~

This example assumes Docker Buildx, `jq`, Syft, Trivy, and Cosign are installed; registry login succeeded; and signing keys are securely provisioned. Never store private keys in repositories or images. In production systems, consider KMS/keyless identities, builder provenance, and deployment-time verification policies.

After publishing, retain:

- Image digest.
- SBOM and SBOM digest.
- Scan report, scanner version, and database timestamp.
- Signature/attestation references.
- Provenance.
- Commit, workflow run, and release ID.

## 21. Verifying Signatures and Attestations at Deployment

Example verifying an image signature:

~~~bash
cosign verify --key cosign.pub "$IMAGE_REF"
~~~

Verify SBOM attestation:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type cyclonedx \
  "$IMAGE_REF"
~~~

After verifying, policy engines or deployment scripts must inspect the attestation payload, subject digest, and signer identity. Never check only for exit code `0` while ignoring whether the attestation type and subject match.

In keyless signing, replace static public keys with trust policies specifying the OIDC issuer, certificate identity, and source/workflow constraints. Exact rules depend on the CI system and certificate issuance setup.

## 22. Managing Signing Keys and CI Identities

Signatures are only meaningful when private keys or issuing identities are protected:

- Store keys in KMS/HSM or a secret manager.
- Restrict which workflows may sign.
- Separate build, approval, and deploy permissions where risk warrants.
- Never print tokens or private keys to logs.
- Maintain rotation, revocation, and key-compromise response procedures.
- Verifiers must pin trust roots or identity policies from trusted governance sources.
- Audit who or which workflow signed each digest.

Do not allow arbitrary pull request branches to sign production artifacts. Workflows from forks or untrusted sources must have lower privileges than protected release workflows.

## 23. Handling False Positives, False Negatives, and Exceptions

Scanners can produce false positives due to package detection quirks, distro backports, or advisory mapping gaps. They can also produce false negatives when missing binaries, bundled packages, or unscanned platforms.

When reviewing:

1. Identify the package, ecosystem, distro, and revision.
2. Read the vendor's advisory.
3. Check for fixed versions or backport evidence.
4. Cross-check multiple scanner sources if needed.
5. Record a scoped, time-bound exception if remediation is not yet possible.
6. Retain original reports and approval evidence.

Exceptions should not apply globally across all image versions or entire repositories when only one digest is impacted. Bind exceptions to the image digest, CVE, rationale, owner, and expiration date.

## 24. Common Mistakes When Placing Controls

| Mistake | Consequence | Fix |
|---|---|---|
| Scanning only source dependencies | Misses OS packages or binaries in image | Scan the final image |
| Scanning only once at build time | Misses newly disclosed CVEs post-release | Rescan on advisory/database updates |
| Generating SBOM from lockfiles and treating it as image SBOM | Misses base OS and build-installed packages | Generate SBOM from final image |
| Scanning mutable tags | Report may not match deployed artifact | Scan and record digests |
| Scanning one platform | Misses packages on remaining architectures | Scan each child manifest |
| Signing image before policy gates | Non-compliant image receives trusted signature | Sign only after gates pass, or reflect status explicitly in attestations |
| Assuming signature proves zero CVEs | Confuses integrity with vulnerability status | Verify signatures and scan evidence separately |
| Verifying signature without checking signer | Accepts artifacts from untrusted identities | Enforce issuer, identity, workflow, and source policies |
| Deploying tags instead of digests | May run different content than scanned artifact | Deploy by digest |
| Rebuilding when promoting to production | Artifact differs from staging despite same source | Promote the same digest |
| Non-expiring exceptions | Findings ignored indefinitely | Mandate owner, rationale, and expiration |

## 25. Image Delivery Checkpoint Checklist

- [ ] Source and dependencies checked before build.
- [ ] Secrets, Dockerfiles, and build contexts scanned.
- [ ] Image built using controlled builders and workflows.
- [ ] Image pushed and identified by digest.
- [ ] SBOM generated from final image and stored alongside digest.
- [ ] Vulnerability scans cover packages and all target platforms.
- [ ] Policy gates evaluate severity, exploitability, fixed versions, and exposure.
- [ ] Exceptions include owner, evidence, and expiration date.
- [ ] Image signed only after passing release gates.
- [ ] Signature verifier checks exact digest and signer identity.
- [ ] SBOM/provenance attestations bound to subject digest.
- [ ] Deployment verifies signatures and policies before execution.
- [ ] Staging and production promote the same digest.
- [ ] Reports, SBOMs, provenance, and release records retained for traceability.
- [ ] Registry inventory rescanned when new advisories publish.

## 26. Key Takeaways

- Vulnerability scans, SBOMs, signatures, and provenance represent distinct forms of evidence.
- Source scans detect risks early; image scans inspect actual packages inside the final artifact.
- SBOMs inventory components, while scanners match components against CVEs/advisories.
- Signatures bind to digests and signer identities; a valid signature does not prove the absence of vulnerabilities.
- Provenance documents source and build process; verifiers must validate identity and subject.
- Scanning, signing, attesting, and deploying must all reference the exact same image digest.
- Multi-platform images require checking every platform and associated manifest.
- Policy gates must consider severity, exploitability, exposure, fixed versions, and time-bound exceptions.
- Verify signatures and attestations at the deployment boundary.
- Promote the same digest between staging and production to preserve the verified artifact.
- Rescan active images when vulnerability databases or advisories update.

A trustworthy image delivery pipeline generates and retains evidence at the right moments: checking source before building, generating SBOMs and scanning images after building, signing digests once policy gates pass, and verifying signatures and attestations prior to deployment. When all evidence points to an immutable artifact and is re-verified in the runtime environment, operations teams can trace provenance, assess risk, and prevent non-compliant images from reaching production.
