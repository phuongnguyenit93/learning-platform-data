# Verifying Packages After Final Processing Rather Than Only Before Packaging

A pipeline may scan source code, inspect binaries, and verify dependencies before packaging, yet the final release package can still differ from what was inspected. Steps such as compression, archive creation, metadata injection, version stamping, embedded signing, installer creation, manifest addition, or container image rebuilding can alter bytes, add files, remove files, or pull in new components. If security gates run only before those steps, the pipeline has not proven that the exact artifact users download or production receives is the artifact that was inspected.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, the target requiring verification is the final package after every transformation that can affect release content. Pipelines must inspect the structure and contents of the complete package, verify signatures and metadata, compute the final digest, and bind the SBOM, provenance, and security gate results to that exact digest. Once verified, any byte change or repackaging creates a new object that must be re-verified.

## 1. Why Pre-Packaging Checks Are Insufficient

Inspecting source or a build directory answers questions about inputs and outputs at one point in time. It does not prove that the final archive, installer, package registry object, or image preserves those exact contents.

Several post-processing steps can alter an artifact:

- Compression or archive creation can add files, alter paths, change file permissions, or accidentally include temporary files in the package.
- Injecting version, build number, manifests, or metadata can modify file contents.
- Symbol stripping, minification, bundling, or binary optimization produces bytes different from the previously scanned binary.
- Embedded signing, such as signing executables or JARs, can modify the package itself.
- Creating an installer can add install scripts, services, drivers, or configurations absent from the original build directory.
- Container packaging can add layers, labels, entrypoints, users, scripts, or a different base image.
- Repackaging or publishing can alter manifests, compression, file permissions, or archive contents.
- Release tooling can generate extra checksums, metadata, or auxiliary files after security gates.

For example, a pipeline scans the `dist` directory, then builds an installer containing an extra install script and a configuration file. Earlier scan results do not cover the added files. Similarly, a checked binary can be swapped with another copy when the signing or packaging step reads the wrong path.

The principle is to identify the exact **release object** and inspect it after the final transformation step. Do not infer that a package is safe simply because its source components passed checks.

## 2. Distinguishing Objects Requiring Verification

A build process can have multiple valid digests at different stages. Clearly record which digest represents source, intermediate binaries, final packages, image manifests, or signature files.

| Object | Example | Role in Verification |
|---|---|---|
| Source revision | Commit SHA and workflow revision | Identifies the code and build definition used |
| Build output | Binary or `dist` directory | Intermediate output prior to packaging |
| Final package | Archive, installer, package file | The object users or systems actually receive |
| OCI image digest | Digest of image manifest/index | Immutable image content identifier |
| Signature | Detached signature, embedded signature, or certificate | Proves signing origin and integrity per signing mechanism |
| SBOM | List of artifact components | Describes actual components contained in the package |
| Provenance/attestation | Statement about builder, source, and process | Links artifact to how it was created |
| Release reference | Package version, registry coordinate, or deployment record | Enables tracing released artifacts |

Do not use filenames, version strings, or mutable tags as sole proof of artifact identity. Use the cryptographic digest of the final content and maintain the relationship between that digest and the source commit, builder, package coordinate, signature, and deployment.

## 3. Identifying the Final Processing Boundary

Before designing security gates, inventory every step capable of altering contents or how the package is installed/executed. Do not look solely at commands in the workflow; inspect invoked scripts, plugins, actions, build tools, signing services, and publish tools.

Questions to answer:

1. Which step produces the final archive, installer, or image?
2. After package creation, do any steps modify bytes, add files, strip, recompress, or inject metadata?
3. Is the signature embedded into the artifact or stored as a separate detached file/attestation?
4. Does any publish step convert, repackage, or generate registry-specific manifests?
5. Do final tools execute scripts or plugins from dependencies?
6. At what path, registry coordinate, or digest does the actual release package reside?
7. Which artifact does the scanner inspect and which artifact does the release job upload?

Place the verification boundary after the final step that can modify the package. If the registry or release platform transforms content itself, verify the object after publishing by re-fetching by digest or calling an API that returns an immutable digest from the registry.

## 4. Inspecting the Complete Package After Creation

After the package is created, verify integrity, structure, and contents:

- Compute the digest of the final file/package and record its size.
- Check archives for unexpected files, duplicate filenames, path traversal, or files outside the allowlist.
- Inspect actual packaged executables, install scripts, plugins, drivers, and configuration files.
- Check permissions, ownership, symlinks, entrypoint, default user, and metadata if supported by the format.
- Extract or mount packages inside a sandbox to scan contents; never run installers directly on privileged runners.
- Compare the file list against a reviewed manifest or package layout.
- Verify the package contains no secrets, tokens, private keys, temporary files, debug dumps, or runner data.
- Verify dependencies and binaries inside the package match the lockfile/SBOM or approved inventory.

Scanning the build directory before packaging remains useful for catching defects early. However, final package inspection is mandatory to catch changes introduced during archiving, installer creation, signing, or publishing. The two inspection layers answer different questions.

### 4.1. Scanning Packages Without Executing Their Code

Never execute install scripts or executables from an unverified package merely to inspect it. Use scanners supporting archive formats, or extract inside an isolated environment without secrets and write permissions.

When extracting archives, protect the scanner against:

- Path traversal such as `../` escaping the extraction directory.
- Symlinks pointing outside the inspection area.
- Archive bombs exhausting CPU, memory, or disk.
- Duplicate filenames or case-sensitivity differences across operating systems.
- Special files, hardlinks, or dangerous permissions.

The scanner should record the input package digest, scanner version, policy, result, and timestamp. If a scanner only accepts an extracted directory, preserve the mapping between the archive digest and extracted file tree to prove results belong to that exact package.

## 5. Verifying After Signing and Stamping

Not all signing approaches have the same effect:

- **Detached signatures:** the signature is stored as a separate file or object. The package typically does not change bytes, but the signature must reference the exact digest of the package.
- **Embedded signatures:** the signature or signing metadata is written directly into the file/package. Signing can alter artifact bytes or structure.
- **Separate attestations/provenance:** statements are stored outside the artifact and contain the subject digest. Statements must be verified alongside the corresponding artifact.

With embedded signing, the typical order is create package, sign, then verify the signature and compute the digest of the signed file. Do not scan the package before signing and assume signing does not alter content. With detached signatures, compute the package digest and verify that signatures/statements all resolve to the same digest.

If stamping, signing, metadata injection, or repackaging runs after the last scan, re-run relevant checks on the post-transformation object. A valid signature only proves the signature matches the signed content and signing identity/policy; it does not by itself prove the package is free of vulnerabilities or malware.

### 5.1. Recommended Processing Sequence

A general sequence:

1. Build from pinned source and dependencies.
2. Run early checks on binaries or output directories to catch defects before packaging.
3. Create the package/installer/image candidate.
4. Perform final transformations: stripping, compression, metadata, version stamping, and assembly.
5. Sign in the required format; if embedded signing alters the package, treat it as a content transformation.
6. Scan and inspect the complete package after all transformations.
7. Verify signature, certificate, signer identity, timestamp, and signing policy.
8. Compute the final digest of the exact object to be released.
9. Generate or verify SBOM, provenance, and security results bound to the final digest.
10. Publish the exact digest; re-fetch or verify the digest returned by the registry.
11. Record release/deployment entries referencing the immutable digest.

If policy requires signing after scanners finish, sign the final package and then re-verify signature and digest. If signing modifies content, ensure scan results still apply to the final content or re-scan after signing. There is no single order for every format; the mandatory rule is that every content transformation precedes final verification of the released artifact.

## 6. Binding SBOM and Provenance to the Exact Digest

An SBOM generated from source or a build directory may not accurately reflect the final package if packaging adds or removes components. For the final package, generate or verify inventory from actual contents after transformations complete.

Provenance needs to link:

- Subject as the digest of the final package/image.
- Source repository and commit SHA.
- Workflow/build definition revision.
- Builder identity and build environment.
- Input dependencies/materials and critical tool versions.
- Timestamp and creation process of the artifact.
- Final transformation, signing, and packaging steps affecting content.

If the SBOM or provenance was generated prior to stamping/embedded signing, evaluate whether it still accurately describes the final content. If the package's digest changed, the old statement no longer directly attests to the new package. Generate a new statement or attach a verifiable transformation relationship.

Do not use tags like `latest` as subjects instead of digests. For OCI images, use the digest of the manifest or index corresponding to the image actually deployed. For archives or installers, use the hash of the final file stored in the registry/release store.

## 7. Verifying Objects After Publishing

Some registries or release services transform metadata, generate manifests, convert formats, or process packages on upload. Therefore, the pre-publish digest must be compared against the digest stored or returned by the registry.

The process should:

1. Compute the digest prior to upload and save it with the run ID.
2. Upload the exact verified file or image without rebuilding/repackaging in the publish job.
3. Obtain the registry digest or immutable identifier.
4. If possible, download the object or read contents by digest and recompute.
5. Compare digests; on mismatch, halt release and investigate.
6. Attach signatures, SBOM, provenance, and scan results to the digest users will download or environments will deploy.

Do not let release jobs select packages by mutable tag and assume the tag still points to the scanned object. Promote the same digest between staging and production; if a new package must be created or format converted, treat it as a new artifact and re-run security gates.

## 8. Example Pipeline for Final Package Verification

The shell example below illustrates the principle: complete packaging, scan the exact final file, verify signature, and compute the final digest. The `ci/` scripts represent internal pinned and reviewed tools; they must accept the exact package file without rebuilding or altering content.

~~~bash
set -euo pipefail

package="out/release/application.tar.gz"

# Package has been created and all stamping/repackaging steps are complete.
test -s "$package"

# Scan the exact final package; scanner must not execute package contents.
ci/scan-package --input "$package" --policy release

# Verify signature against organizational trust policy.
ci/verify-package-signature --input "$package" --policy release-signers

# Compute digest after transformation and verification steps.
sha256sum "$package" > out/release/application.tar.gz.sha256

# Create release metadata referencing the final digest.
ci/create-release-record \
  --package "$package" \
  --digest-file out/release/application.tar.gz.sha256
~~~

If `verify-package-signature` or `create-release-record` modifies the package, this ordering is no longer valid: content-modifying steps must precede scanning/signature verification with final digest computation afterward. Checksum files must also be protected or signed; do not place a checksum beside a package and treat it as independent evidence if both could be modified together.

For OCI images, reference the digest after pushing and verify signatures/provenance on that digest. Do not rely on tags alone. For installers with embedded signatures, verify the signature on the final signed file and record the hash of that exact signed file.

## 9. Security Gates Must Bind to the Final Artifact

Security gates can encompass multiple distinct results:

| Gate | Inspection Target | Evidence to Bind |
|---|---|---|
| Malware/file scan | Final package/archive/image | Input digest, scanner version, policy, and result |
| Vulnerability scan | Actual components inside the package | SBOM or inventory bound to digest |
| Secret scan | Files and metadata inside the package | Digest, scan scope, and result |
| Package structure | Files, paths, permissions, entrypoint, and scripts | Package manifest and validation result |
| Signature verification | Final package and signer | Digest, signer identity, certificate chain, and policy |
| Provenance verification | Final artifact and builder | Subject digest, source, workflow, and builder identity |
| License/policy | Components in package | SBOM digest, policy version, and decision |
| Release approval | Released digest | Approver, environment, timestamp, and artifact digest |

A `PASS` result is meaningful only when the gate's input is the exact artifact. If a scanner inspects an intermediate file while the release job uploads another file, the pass status does not protect the released package. Each gate must record its input digest, and the pipeline must confirm that digest matches the final promoted digest.

Do not allow exceptions by swapping tags or skipping scans without documenting owner, justification, scope, expiration, and approval. If the artifact changes after a gate passes, the old decision must be treated as no longer applicable to the new digest.

## 10. Detecting Discrepancies Between Inspected and Released Artifacts

Monitor for signals:

- Digests before and after signing/stamping/repackaging differ without a declared transformation step.
- The digest recorded by the scanner does not match the digest of the published package.
- The registry returns a digest different from the pre-upload digest.
- The final package contains files, scripts, or dependencies absent from the manifest/SBOM.
- Signature is valid, yet subject digest is not the artifact being released.
- Provenance subject points to an intermediate binary instead of the final package.
- Release job pulls package by mutable tag or recreates the package after gates.
- Temporary files, secrets, debug symbols, or environment configs appear in the release package.
- Final processing tools or plugins change version/configuration unexpectedly.

Logs must record run ID, job ID, source SHA, workflow revision, package coordinate, digests at each stage, signer identity, scanner/policy version, registry digest, and deployment reference. Do not log secrets or private keys. Use evidence storage independent of runners so jobs cannot alter recorded results.

## 11. Responding When the Final Package Mismatches Evidence

If digest, contents, or signature mismatch:

1. Halt publishing or promotion; do not deploy a package with discrepancies.
2. Quarantine the object in the registry/release store if already uploaded.
3. Preserve package, digest, signature, SBOM, provenance, logs, and run references for investigation.
4. Identify which post-processing step altered contents and which job/principal executed it.
5. Inspect runners, tools, plugins, signing services, registries, and artifact transfers.
6. If credentials or signing keys are suspected compromised, revoke/rotate and audit other artifacts signed during the same window.
7. Rebuild/repackage from verified source and builders; generate new digest, scans, signature, and provenance.
8. Re-release only after all applicable gates pass for the new final digest.

Do not edit checksums or provenance to match an unverified package. Evidence must describe the actual artifact and its creation origin; if a discrepancy cannot be explained, treat the artifact as untrusted.

## 12. Checklist for Verifying After Final Processing

- [ ] All steps capable of altering bytes, adding/removing files, or changing package metadata are identified.
- [ ] Final security gates run on the complete archive, installer, or image.
- [ ] Package contents are inspected in a sandbox; unverified code is never executed.
- [ ] Files, paths, permissions, scripts, dependencies, and secrets inside the package are inspected.
- [ ] Embedded/detached signatures are verified strictly against the final package digest.
- [ ] Digest is computed after all content transformations.
- [ ] SBOM and provenance accurately describe the final package and subject digest.
- [ ] Scanner, policy version, results, and input digest are stored.
- [ ] Pre-upload digest is compared against the immutable object in the registry.
- [ ] Release/deployment uses the verified digest rather than mutable tags alone.
- [ ] Any post-gate modification forces re-verification of the new artifact.
- [ ] Procedures exist to quarantine, investigate, and rebuild when digests or evidence mismatch.

## Conclusion

Verifying source or binaries before packaging is necessary, yet does not prove the final release package is safe. Compression, metadata injection, embedded signing, installer creation, layer addition, or repackaging can alter contents and introduce new execution paths. Pipelines must scan the complete package after transformations, verify signatures against the exact digest, generate SBOMs/provenance bound to the final subject, and compare digests with objects stored in the registry. When an artifact changes after security gates, treat it as a new artifact and re-run corresponding checks before publishing or deploying.
