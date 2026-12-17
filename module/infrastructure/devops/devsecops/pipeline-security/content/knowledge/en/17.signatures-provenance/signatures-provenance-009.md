# An SBOM Describes Components, Not Package Trustworthiness

In module `DEVSECOPS_PIPELINE_SECURITY`, a Software Bill of Materials (SBOM) helps teams know which libraries, packages, modules, frameworks, and system components an artifact contains. SBOMs support dependency inventory, license review, blast-radius assessment during vulnerability disclosures, and component traceability across the software supply chain. However, **an SBOM is an inventory description of components, not a certification that a package or artifact is trustworthy**.

An SBOM may accurately list package names and versions while failing to prove the package came from an official registry, was not substituted, was built from reviewed source, or contains no malware. Even a signed SBOM shows only that the statement was signed by a specific identity and remained unaltered after signing; trustworthiness still depends on the signer, data sources, SBOM generation method, and the binding between the SBOM and the actual artifact.

To evaluate a software package, pipelines must combine SBOMs with digests, package/artifact signatures, provenance, registry origin, lockfiles, check results, and builder policies. Each piece of evidence answers a distinct question. Never use an SBOM in place of origin, integrity, or release-authority verification.

## 1. What an SBOM Tells You

An SBOM is a structured list describing the components making up a piece of software or artifact. Depending on tooling and format, an SBOM can contain:

- Package/component names, versions, suppliers, or namespaces.
- Package URLs (PURLs), CPEs, or other identifiers for recognizing components.
- Declared licenses, package checksums, or hashes.
- Relationships between direct packages and transitive dependencies.
- Components declared, detected inside binaries/images, or pulled from package managers.
- SBOM creator details, creation timestamp, tool, and tool version.
- Source attributes, files, layers, or scopes analyzed by the tool.

SBOMs are helpful for answering questions such as: does the artifact use library `libX`; which packages sit on affected versions; which dependencies were pulled transitively; which packages carry licenses needing review; which components appear in the released image?

SBOMs cannot by themselves answer: was the package actually released by the official maintainer; was the registry compromised; were package bytes replaced after publishing; was the binary built from published source; do dependencies harbor malicious behavior; did the artifact pass security gates?

| Information in SBOM | Practical Value | What Cannot Be Inferred from It Alone |
|---|---|---|
| Name and version | Identify packages, look up advisories | That the package came from the official supplier |
| PURL/CPE | Standardize identifiers for matching | That identifiers were not forged or misassigned |
| Dependency relationships | Understand direct/transitive graphs | That the dependency graph covers every runtime component |
| Package hashes | Compare bytes against reference values | That reference hashes came from a trusted source |
| Licenses | Support license obligation reviews | That declared licenses are complete or match actual contents |
| Timestamp/tool metadata | Know when and with which tool the SBOM was created | That the tool observed everything and remained untampered |
| SBOM signature | Verify signer identity and statement integrity | That SBOM contents are accurate or packages are safe |

## 2. Distinguishing SBOMs from Other Evidence

Evidence types across the software supply chain complement one another. A trustworthy pipeline understands what each piece proves and its limitations.

| Evidence | Primary Question | Limitations to Remember |
|---|---|---|
| SBOM | Which components is the artifact described as containing? | May be incomplete, wrong, stale, or unbound to the exact artifact |
| Digest/checksum | Does content match an expected hash value? | Does not prove the issuing origin of the expected hash |
| Package/artifact signature | Does content match a verified signature and signer? | Does not prove content lacks vulnerabilities or malware |
| Provenance | From which source, builder, and process was the artifact created? | Trustworthy only when attestation and builder identity are verified |
| Lockfile | Which packages/versions were expected during dependency resolution? | Does not prove packages came from the right source or safe bytes |
| Vulnerability scan | Do components match known advisories? | Does not detect every bug or malicious behavior |
| VEX | What is the impact/exploitability status of a vulnerability for a product? | Does not replace SBOMs, provenance, or package verification |
| Build attestation | Which inputs, builder, and outputs did the build run declare? | Claims must be authenticated and cross-checked against actual artifacts |

For example: an SBOM shows an image holds a specific version of `openssl`. A vulnerability scanner matches that version against advisories. Provenance shows which commit and builder created the image. Signatures confirm the image digest was signed by an accepted signer. Digests pinpoint the exact image being deployed. No single piece of evidence replaces the full chain.

## 3. SBOMs Do Not Prove Package Origin

Package names and versions can collide across registries or namespaces. An entry named `acme-utils` version `2.1.0` in an SBOM does not reveal whether the package came from an internal registry, a public registry, or a compromised mirror.

Common origin risks:

- **Dependency confusion:** internal packages resolved from public registries due to multi-source configurations or mis-mapping.
- **Typosquatting:** packages with names nearly identical to official packages injected into the dependency tree.
- **Namespace takeover:** maintainer accounts or namespaces hijacked.
- **Registry compromise:** registries/mirrors serving altered content or forged metadata.
- **Package substitution:** downloaded content mismatching the expected release.
- **Build-from-source mismatch:** SBOM describes source dependencies while the actual artifact holds different binaries.
- **Unrecorded downloads:** install scripts downloading binaries or dynamic plugins outside package managers, absent from the SBOM.

An SBOM can list completely valid names, versions, and PURLs while still describing a counterfeit package. Therefore, verify registries, namespaces, maintainers, package signatures/provenance, and digests against package-origin policies. For internal packages, enforce explicit source mappings and approved registries; never infer origin from package names.

## 4. SBOMs Do Not Prove Package Integrity

Integrity answers whether bytes in use match previously determined bytes. An SBOM can carry checksums, yet checksums hold meaning only when reference values come from trusted sources and are verified against actual files.

For instance, if an attacker swaps a package on a mirror and simultaneously replaces an SBOM or checksum generated on that mirror, both records can match while describing tampered content. An unsigned SBOM pulled from the same untrusted source establishes no independent trust anchor.

To verify integrity:

1. Obtain expected digests from release records, provenance, or independently authenticated metadata.
2. Download packages/artifacts from allowlisted registries.
3. Compute actual content digests and compare against expected values.
4. Verify package/artifact signatures where supported by the supplier.
5. Check signer identity, issuer, trust root, and signing scope.
6. Record final digests in build records and link to SBOMs/provenance.

Never treat filenames, tags, or version labels as proof of integrity. A package carrying the same version can have its bytes swapped if a registry permits overwrites or mirrors lack immutability policies.

## 5. SBOMs Do Not Prove Packages Are Non-Malicious

An SBOM describes components recognizable by tooling. It does not thoroughly analyze the behavior of every byte in a package and cannot conclude code contains no backdoors, data-exfiltration logic, or conditionally triggered behavior.

A malicious package can still exhibit:

- Syntactically valid names, versions, and licenses.
- Normal-looking dependency trees.
- PURLs pointing to familiar package names.
- Zero known CVEs at scan time.
- An SBOM generated and signed by an internal pipeline.

Additional controls may include source review, maintainer/release vetting, malware scanning, static/dynamic analysis, sandbox execution, package signature verification, provenance verification, and restricting install-job privileges. For closed packages or binaries lacking inspectable source, require supplier evidence, signatures, provenance, independent assessments, and runtime controls.

Never equate "no CVEs" with "safe". Vulnerability databases track only publicly disclosed/cataloged vulnerabilities; malicious behaviors and unknown flaws may not surface in scan results.

## 6. Choosing SBOM Formats and Understanding Limitations

Two widespread formats are SPDX and CycloneDX. Both express components and relationships, yet differ in data models, fields, and representation capabilities. Choose a format based on tooling, consumers, regulatory/customer needs, and ecosystem; avoid round-trip conversions that drop metadata.

| Format | Characteristics | Usage Considerations |
|---|---|---|
| SPDX | Open standard focused on packages, files, licenses, relationships, and supply-chain data | Specify schema version and profile; verify mandatory fields and license data |
| CycloneDX | SBOM standard supporting components, services, dependency graphs, and security use cases | Specify schema version, component types, and dependency relationships |

A syntactically valid JSON file is not necessarily a complete or accurate SBOM. Validate against the corresponding schema and inspect identifiers, relationships, timestamps, suppliers, tool metadata, and subject artifacts. Consumers should explicitly publish accepted schema versions to prevent parsers from misreading or skipping critical fields.

If an organization supports both formats, designate the authoritative format, conversion rules, and retention of unmapped data. Never rely on a lossy converted copy as sole evidence when policies require dropped fields.

## 7. Generating SBOMs from the Exact Artifact to Release

SBOMs can be generated from source trees, lockfiles, package managers, filesystems, container images, or binaries. Each vantage point sees a different slice of the system.

| Generation Method | Can Detect | Common Blind Spots |
|---|---|---|
| Manifest/lockfile analysis | Declared dependencies and resolved versions | Dynamically downloaded packages, vendored code, or manually copied files |
| Source tree scanning | Package files, manifests, and some vendored libraries | Components appearing only post-build or inside base images |
| Filesystem/image scanning | OS packages, files, and image components | Dynamic dependencies, runtime-loaded plugins, or files hidden across layers/volumes |
| Binary analysis | Identifiable libraries or symbols inside binaries | Static linking, stripped symbols, custom formats, and false positives/negatives |
| Build-process collection | Components actually consumed during the build | Tools can miss out-of-band processes or uninstrumented downloads |

A sound workflow typically combines manifest/lockfile analysis with scanning the final artifact. Source SBOMs show intended dependencies; final-image/package SBOMs verify actual packaged content. If the two SBOMs diverge, account for which packages were added, removed, or altered during build.

Generating SBOMs before packaging can miss dependencies copied into an image later. Generating SBOMs solely from an image can miss original source or dependency resolution context. Generate SBOMs at appropriate points and bind them to the specific artifact's digest.

## 8. Assessing SBOM Completeness and Quality

Not all SBOMs have equal quality. A file listing hundreds of components is not necessarily complete; a file with few components may be accurate for a small app or may have missed numerous dependencies.

Quality checks should examine:

- **Scope:** does the SBOM describe source, package, image, layer, or the full artifact?
- **Completeness:** are direct, transitive, OS, vendored, and runtime components covered?
- **Identity:** do packages carry names, versions, PURLs/CPEs, or suitable stable identifiers?
- **Relationships:** does the dependency graph express accurate, non-contradictory links?
- **Supplier/source:** are origins or suppliers recorded when determinable?
- **Hashes:** do checksums bind to exact components/files and allow verification?
- **Tool metadata:** are the SBOM generator tool and version recorded?
- **Timestamp:** are generation time and analyzed revision explicit?
- **Subject binding:** does the SBOM reference the published artifact's digest?
- **Schema validity:** does the document validate against its declared SPDX/CycloneDX version?

Explicitly document limitations: unsupported formats, excluded directories, dynamically fetched dependencies, unversioned packages, or scan errors. Never silently treat incomplete data as complete.

An SBOM may succeed generation while containing `unknown` versions or missing PURLs. That does not necessarily render it useless, yet consumers need visibility into per-component confidence to decide whether to accept or require supplemental evidence.

## 9. Linking SBOMs to Artifacts via Digest and Provenance

SBOMs must bind to a specific artifact. Without a subject digest or clear identification of the described artifact, consumers could mistakenly apply an inventory to another package.

A record can link:

- Artifact name/type and digest.
- Repository, commit SHA, and build run ID.
- Builder identity and workflow revision.
- SBOM format/schema version and SBOM digest.
- Tool/version and analyzed scope.
- Provenance/attestation reference.
- Creation timestamp and policy version.

Conceptual metadata example:

```json
{
  "subject": {
    "name": "payments-api",
    "digest": {
      "sha256": "<ARTIFACT_DIGEST>"
    }
  },
  "sbom": {
    "format": "SPDX",
    "version": "SPDX-2.3",
    "digest": "<SBOM_DIGEST>",
    "scope": "final-container-image"
  },
  "build": {
    "repository": "acme/payments-api",
    "commit": "<SOURCE_COMMIT_SHA>",
    "runId": "build-4821",
    "builder": "trusted-release-builder"
  }
}
```

Values are placeholders and this is not a standard attestation schema. In production systems, use supported provenance/attestation formats, sign statements using controlled builder identities, and verify subject digests before consumer acceptance.

Never link an SBOM merely by placing two files next to each other inside an archive. An attacker can swap both artifact and SBOM. Use signed attestations or records linking artifact digest and SBOM digest, store them in permission-isolated stores, and verify issuing origin.

## 10. What Signing an SBOM Achieves and What It Does Not

Signing an SBOM protects document integrity and authenticates the identity that signed the statement. Consumers can detect post-signing tampering and evaluate whether the signer is permitted to issue inventories for that product.

However, an SBOM signature does not prove:

- The SBOM generator observed every component.
- The SBOM accurately reflects the final artifact.
- Packages listed in the SBOM came from trusted registries.
- Packages contain no malware or unknown vulnerabilities.
- The signer reviewed each dependency.
- The artifact was built through a secure process.

An SBOM signed by a trusted builder can still omit dependencies if the scanner lacks support for a format. A vendor-signed SBOM proves the vendor issued the inventory, yet consumers still need to verify package digests and artifact signatures. Signer identity is only one input to a trust decision.

When signing an SBOM, sign an attestation whose subject is the artifact digest and whose predicate contains the SBOM or a reference to the SBOM digest. This binds inventory directly to the artifact. If the SBOM is generated post-build, record builder/tool identity and timestamp; if generated from a published image, store the scanned image digest.

## 11. Example: Generating an SBOM for a Container Image

The following example uses Syft to produce SPDX JSON from an image identified by digest. Image name and digest are placeholders; substitute an actually built and verified image. CLI flags can change across Syft versions, so pin tool versions and consult documentation for your deployed release.

```bash
set -euo pipefail

IMAGE_REF="registry.example.com/acme/payments-api@sha256:<VERIFIED_IMAGE_DIGEST>"

# Generate inventory from the final image, not solely from the source tree.
syft "$IMAGE_REF" -o spdx-json=sbom.spdx.json

# Validate schema and policy with tools pinned inside the runner image.
./ci/validate-sbom.sh sbom.spdx.json "$IMAGE_REF"

# Compute SBOM digest to link into the build record.
sha256sum sbom.spdx.json > sbom.spdx.json.sha256
```

This example does not prove Syft detects every component. `validate-sbom.sh` must check schema, component identities, scope, and subject digest—not merely file existence. The SBOM digest must be recorded in a protected build record. Never place a checksum file next to an SBOM and trust both if jobs lack proper write boundaries.

For private images, grant minimal registry read tokens strictly to the scanning job and avoid printing tokens to logs. Scanners should run on clean runners, pull images by digest, and enforce appropriate network egress. If image scanning unpacks layers, protect temporary directories and clean up upon completion.

## 12. Example: Attaching an SBOM to an Image via Attestation

A common approach is creating an attestation whose subject is the image digest and whose predicate contains the SBOM. With Cosign, syntax and predicate types vary by version; validate the illustrative example below against your pinned tool version:

```bash
set -euo pipefail

IMAGE_REF="registry.example.com/acme/payments-api@sha256:<VERIFIED_IMAGE_DIGEST>"

# Executed only by jobs whose workload identity is constrained by trust policy.
cosign attest --yes \
  --type spdxjson \
  --predicate sbom.spdx.json \
  "$IMAGE_REF"

# Consumers verify attestation against allowed identity and issuer.
cosign verify-attestation \
  --type spdxjson \
  --certificate-identity "<APPROVED_BUILDER_IDENTITY>" \
  --certificate-oidc-issuer "<APPROVED_OIDC_ISSUER>" \
  "$IMAGE_REF"
```

Values in angle brackets are placeholders. Verify your Cosign version and predicate type; identity and issuer must match actual trust policies. Verification commands must be paired with policy checks on predicate contents and subject digest. Successful signature verification via `verify-attestation` does not by itself prove SBOM completeness or package trustworthiness.

Signers should be isolated from untrusted build/test jobs. If the same job can edit SBOMs, swap artifacts, and invoke the signer, signatures can certify data forged by a malicious job. Use controlled builder identities, signing policies, and artifact stores; consumers independently verify provenance, SBOM attestations, and artifact digests.

## 13. Combining SBOMs with Package Signatures and Registry Origin

To evaluate packages, verify both inventory and origin for critical packages. Higher-privilege or direct dependencies warrant stricter requirements than low-impact packages.

A package verification workflow may include:

1. Identify the package via PURL, namespace, version, and source registry.
2. Cross-check the package against reviewed lockfiles and source mappings.
3. Verify digest/checksum against trusted metadata.
4. Verify package signatures/provenance if supported by the supplier.
5. Inspect maintainers, ownership, release history, and advisories.
6. Assess transitive dependencies, install scripts, and runtime behavior.
7. Record outcomes in dependency inventory and policy records.

If a package lacks signatures, that does not automatically mean it is malicious; however, log the missing evidence and apply compensating controls such as internal registries, verified checksums, source reviews, or sandboxing. Conversely, a validly signed package can still carry malware or vulnerabilities; evaluate content and publishing origin.

Never equate package signatures with SBOM signatures. Package signatures protect the specific artifact/package. SBOM signatures protect the inventory document. Provenance links artifacts to creation processes. Because objects and claims differ, consumers must verify each category properly.

## 14. Using SBOMs for Vulnerability Review and VEX

SBOMs support vulnerability management by providing component lists for advisory matching. However, scanner outcomes depend on package identifiers, versions, vulnerability feeds, and component mapping.

Limitations:

- Packages may be misidentified due to missing PURLs/CPEs or versions.
- Advisories may not yet be published or databases may lag.
- Version strings can contain vendor backports causing simple version comparisons to raise false positives.
- Dependencies may exist inside an image without being loaded at runtime, or conversely be loaded dynamically post-deploy.
- Vulnerability impact can vary by build method, compiler flags, or configuration.

VEX (Vulnerability Exploitability eXchange) supplements impact statuses for vulnerabilities against a specific product—such as affected, not affected, fixed, or under investigation per the chosen schema. VEX can explain why an advisory does not impact a given configuration, yet requires trusted sources and rationale; never use VEX to arbitrarily dismiss findings.

SBOMs and VEX help prioritize vulnerability remediation, yet do not verify whether packages came from legitimate origins. A malicious package with zero CVEs remains dangerous. Combine origin verification, signatures, provenance, and behavioral analysis.

## 15. SBOM-Based Security Gates

Pipelines can use SBOMs as gate inputs, provided acceptance criteria are explicitly defined. Never require merely "an SBOM file exists" and pass the release.

Example gate policy:

| Check | Suggested Acceptance Condition | Action on Failure |
|---|---|---|
| SBOM presence | Generated for final artifact | Halt release or regenerate SBOM |
| Schema | Valid under accepted SPDX/CycloneDX version | Reject invalid document |
| Subject binding | SBOM/attestation digest binds to exact artifact digest | Reject SBOMs unlinked to artifact |
| Completeness | Mandatory fields and scope present | Log finding or require supplementation |
| Component identity | Critical packages carry identifiers adequate for lookup | Require inventory fix or manual review |
| Source policy | Packages come from allowed registries/namespaces | Block dependencies from unapproved origins |
| Integrity/signature | Package digests and signatures valid when required by policy | Quarantine package/artifact |
| Vulnerability policy | Findings within thresholds or covered by valid exceptions | Block release or route to review |
| Provenance | Builder/source/workflow are trusted | Do not sign/publish |
| Attestation signer | Identity and issuer within trust policy | Reject evidence |

Gates must distinguish `pass`, `fail`, `error`, and `not_run`. If the SBOM generator crashes, parsers fail schema checks, or vulnerability databases are unreachable, never treat that as zero findings. Exception decisions require an owner, rationale, expiration, and approval; exceptions must bind to specific digests.

## 16. Versioning, Updating, and Storing SBOMs

SBOMs provide value when consumers can retrieve the right inventory for the right artifact and know which tool created it. Store SBOMs in artifact repositories or evidence systems with appropriate access controls and retention.

Manage:

- SBOM format and schema version.
- Artifact digest and SBOM digest.
- Repository, commit, workflow/run ID, and builder identity.
- Tool/version, scan scope, and creation timestamp.
- Provenance/attestations and signer identity.
- Validation, vulnerability scan, and policy gate results.
- Dependency database/ruleset versions where results depend on them.
- Rescan schedules when new advisories emerge.
- Relationships among older artifacts, rebuilds, and corresponding SBOMs.

Never edit an old SBOM in place to reflect a new state. If components change or the artifact is rebuilt, issue a new SBOM bound to the new digest. If vulnerability databases update while the artifact stays unchanged, generate new scan results linked to that same artifact digest while preserving timestamps and database versions to distinguish evaluation runs.

SBOMs can reveal internal details such as private packages, module names, versions, file paths, or product architecture. Do not make every SBOM public by default. Classify data, restrict readers, and share only approved versions with customers or consumers.

## 17. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating SBOMs as safety certifications | Skipping origin, integrity, and package behavior checks | Combine digests, signatures, provenance, and scans |
| Generating SBOMs only from source trees | Missing components added to images/packages post-build | Also generate SBOMs from final artifacts |
| Generating SBOMs only from images | Missing dependency resolution or source context | Combine lockfile/source inventories and provenance |
| Unbound SBOMs lacking artifact digests | Inventory may be applied to wrong artifacts | Use subject digests and verified attestations |
| Trusting signed SBOMs as package trust | Signatures protect only statements and signer identity | Verify package origin, digests, package signatures, and builders |
| Relying on name/version to infer origin | Counterfeit packages can reuse identifiers | Check registries, namespaces, PURLs, digests, and maintainers |
| Treating zero CVEs as zero risk | Malware or unknown flaws do not appear in databases | Review origins, behavior, and execution permissions |
| Skipping schema/quality checks | SBOMs may omit components or relationships | Validate schema, scope, completeness, and tool metadata |
| Reusing old SBOMs for new artifacts | Inventory no longer reflects current content | Generate and bind new SBOMs to new digests |
| Gates checking only file existence | Empty/wrong/unbound SBOMs pass | Gate on schema, subject, origin, and policy |
| Publishing unclassified SBOMs openly | Exposes internal package structure and product details | Restrict access and share under controlled distribution |

## 18. Checklist for Evaluating SBOMs and Package Trustworthiness

- [ ] SBOM accurately describes target scope: source, package, image, or final artifact.
- [ ] SBOM specifies format/schema version and passes validation.
- [ ] Components include proper identifiers such as name, version, PURL/CPE, and supplier where available.
- [ ] Direct/transitive dependency relationships are captured within tool capabilities.
- [ ] Tool/version, timestamp, revision, and analysis limitations are recorded.
- [ ] SBOM is linked to artifact by digest, not solely by filename/tag.
- [ ] Artifact and SBOM digests are fetched/recorded via protected evidence sources.
- [ ] Provenance confirms source, builder, workflow, and output digest per policy.
- [ ] Package sources/registries/namespaces are allowlisted and cross-checked with lockfiles.
- [ ] Package digests/checksums and signatures are verified when available or policy-mandated.
- [ ] Signed SBOMs are never treated as proof that packages lack malware or vulnerabilities.
- [ ] Vulnerability scans, VEX, and security gates evaluate the exact artifact digest.
- [ ] Gate states distinguish pass/fail/error/not_run; missing data never defaults to pass.
- [ ] SBOMs and attestations are stored with proper permissions, retention, and audits.
- [ ] Rebuilt artifacts or changed dependencies generate new SBOMs bound to new digests.
- [ ] Investigation procedures exist when SBOMs mismatch artifacts or packages appear compromised.

SBOMs give pipelines visibility into software components, yet package trustworthiness must be evaluated using multiple independent pieces of evidence. Verify packages come from authorized origins, contents match expected digests, signatures belong to appropriate signers, and provenance accurately describes builds—while confirming SBOMs were generated from the exact artifact with quality sufficient to support scanning. When evidence is linked via digests and explicit policies, SBOMs become a valuable component of the trust chain rather than a mistaken guarantee that every dependency is safe.
