# Version Pinning and Integrity Verification of Downloaded Packages

In `DEVSECOPS_PIPELINE_SECURITY`, pipelines frequently download libraries, compilers, actions, plugins, container images, and build tools from external registries or distribution systems. If only a version range is declared or a mutable tag is used, the same commit can receive different content across runs. Without integrity verification, a package replaced in transit or at the distribution source can enter the runner and affect source code, artifacts, or release steps.

Version pinning and integrity verification answer two related but distinct questions: **which version does the pipeline intend to use**, and **do the downloaded bytes match the accepted content**. Version pinning makes dependency resolution results predictable; checksums/digests detect mismatched content; signatures and provenance provide evidence about the publishing source and build process. No single mechanism completely replaces the others.

## 1. Why Version Pinning Is Necessary

A dependency declared with a version range like `>=2.0`, `^4.1`, or a tag like `latest` can resolve to different versions across different builds. When a publisher releases a new version, a registry updates metadata, or a tag is moved, the pipeline can download different content even though the application commit has not changed.

Consequences can include:

- Non-reproducible builds: the same source commit produces different dependency graphs or artifacts.
- Regressions: a new version changes APIs, default behavior, or compatibility in ways not yet caught by tests.
- Supply-chain compromise: a replaced version or tag can inject malicious code into the build.
- Difficult investigations: inability to determine the exact packages used in a released artifact.
- Control bypass: a dependency change occurs because the resolver automatically picks a new version without a pull request review.

Version pinning helps clearly identify the package and version the pipeline needs to use. However, a specific version can still be redistributed or compromised if the source does not protect content. Therefore, pinning must be combined with integrity verification and managed distribution sources.

## 2. Distinguishing Identification and Verification Mechanisms

| Mechanism | What It Proves | Limitations |
|---|---|---|
| Version pin | Selects a specific version per ecosystem conventions | Does not by itself prove the downloaded artifact is authentic or the publisher is valid. |
| Lockfile | Records resolved versions and integrity metadata per the package manager | Needs reviewed updates; effectiveness depends on the ecosystem and restore mode. |
| Checksum/hash | Whether the current content matches the expected digest | If the checksum comes from the same compromised source, an attacker can replace both the package and the checksum. |
| Digital signature | Content was signed by the key corresponding to the verified signature | Requires trusting the right key, publisher identity, and key management process. |
| Provenance/attestation | Artifact was built from the declared source, builder, and process | Requires verifying the attestation, signer/builder identity, and policy; having a provenance file alone is not enough. |
| SBOM | Which components are declared in the artifact/image | Does not prove packages are safe or untampered. |
| Reproducible build | Equivalent artifact can be recreated from defined inputs | Requires suitable environment/build process; does not replace source and signature verification. |

A sound process identifies versions, locks resolution results, verifies content, and checks origin according to risk level. For tools with high privileges on runners or in publish/deploy jobs, stronger verification is needed than for packages used only in a test sandbox.

## 3. Pinning Direct and Transitive Dependencies

Direct dependencies are declared in the project's manifest. Transitive dependencies are pulled in by other packages. If only direct packages are pinned, transitive dependencies can still change depending on registry metadata or the resolver.

Principles:

- Pin direct versions according to conventions appropriate for the package manager.
- Commit the lockfile to the repository if the ecosystem supports it and the project uses a lockfile.
- Use install/restore modes that honor the lockfile and fail when the manifest and lockfile are inconsistent.
- Do not automatically regenerate the lockfile in release jobs; lockfile changes must go through pull request review.
- Compare the entire dependency graph before and after upgrades.
- Inspect the source registry, integrity metadata, and licenses of transitive dependencies.
- Limit unnecessary dependencies; every new package increases the code brought into the build.

### Version Ranges and Exact Versions

Syntaxes such as `^`, `~`, `>=`, wildcards, or tags allow the resolver to pick different versions. They are useful for library development but are not always suitable for every pipeline. In build/release environments, the lockfile must record actual versions; installation tools must run in locked/frozen mode so they do not alter resolution results automatically.

Pinning should not be understood as keeping a version forever. Pinned versions still need to be updated through a controlled process to receive security patches and bug fixes. The goal is intentional, reviewed, and traceable dependency changes rather than silent changes on every build.

## 4. Lockfiles and Immutable Installation Modes

A lockfile is a record of dependency resolution. It typically includes exact versions, download sources, and hash/integrity metadata. Pipelines should use installation modes that do not automatically modify the lockfile.

| Ecosystem | Common File/Mechanism | Modes or Checks to Consider |
|---|---|---|
| Node.js/npm | `package-lock.json` or equivalent lockfile | `npm ci` installs from the lockfile and fails if the manifest does not match; inspect package integrity metadata. |
| Python/pip | Requirements/constraints and hashes in requirements | `--require-hashes` requires hashes for packages installed in hash-checking mode; requires pinning all relevant dependencies properly. |
| Go | `go.mod`, `go.sum` | `go mod verify` checks downloaded module cache against recorded checksums; govern `GOSUMDB`/proxy per policy. |
| .NET/NuGet | `packages.lock.json` | Use locked restore mode so dependency resolution is not automatically updated. |
| Container | Image reference | Use `@sha256:...` digests instead of floating tags in sensitive jobs. |
| Git dependency/action | Commit reference | Pin immutable commit SHAs; verify the repository and publishing source. |
| Maven/Gradle | Tool-specific dependency lock/verification metadata | Enable dependency locking or dependency verification; manage checksums/signatures from trusted repositories. |

Capabilities and syntax vary by tool version. Check the documentation for the package manager in use and test behavior when the lockfile is missing, modified, or out of sync. Do not assume merely committing a lockfile is enough if the job still runs commands that can automatically update it.

## 5. Checksum and Digest Verification

A hash such as SHA-256 creates a fingerprint of the content. When downloading a package or binary, compute the file's hash and compare it with the expected value obtained from a trusted source. If the two values differ, stop the pipeline and investigate; do not retry downloading multiple times and ignore a mismatch.

Example on Linux:

```bash
sha256sum tool.tar.gz
sha256sum --check tool.tar.gz.sha256
```

Example in PowerShell:

```powershell
Get-FileHash -LiteralPath '.\tool.zip' -Algorithm SHA256
```

In these examples, the checksum file must be generated/received through a trusted process and formatted appropriately for the verification tool. `Get-FileHash` only computes the hash; the operator must compare the output against the expected digest. Do not treat a hash downloaded from the same unverified endpoint as sole proof.

### Hashes and Signatures Are Different

Hashes help detect content that differs from a known digest. A digital signature binds content to a signing key; during verification, you must know which publisher owns the key and how that key is trusted. If an attacker replaces a package and generates a new checksum, the hash can still match the fake checksum. Signatures/provenance can provide stronger evidence if the trust root and signer identity are managed independently.

### Verifying Digests at Time of Use

For container images, artifacts, or binaries used repeatedly, store the verified digest and reference that exact digest in subsequent jobs. Do not verify a tag and then pull that tag again in the deploy step if the tag can change between those two points in time. Use immutable digests to connect build, scan, publish, and deploy steps.

## 6. Signature and Origin Verification

A signature is meaningful only when the signer identity and signature scope are verified. You must know:

- Who or which system signed the package/image/binary?
- Does the signing key belong to the official publisher or an approved builder?
- Where are the public key/trust root obtained from, and who manages them?
- Does the signature cover the exact artifact/digest being downloaded, or only other metadata?
- Are expiration, revocation status, or signer policies checked?
- Is provenance/attestation verified regarding repository, commit, workflow, and builder?

In ecosystems supporting Sigstore/cosign or equivalent signing mechanisms, enforce verification policies per official documentation. For example, container signature verification must bind the expected signer/issuer identity, not merely check that "a signature exists." For GPG or X.509 signatures, verify the fingerprint/certificate chain against a managed trust store. Do not automatically trust every key found in the same registry as the artifact.

## 7. Managed Download Sources and Registries

Not all registries have the same level of control. Pipelines should prefer official sources or internal mirrors that have synchronization, verification, and metadata retention processes.

Requirements for distribution sources:

- Registries/repositories are allowlisted and bound to approved publishers/namespaces.
- TLS and certificate verification are enabled; do not bypass certificate errors to let the pipeline continue.
- Packages are downloaded by specific version/digest; do not use URLs of unknown origin.
- Internal mirrors preserve digests, signatures, metadata, and upstream origin.
- Controls exist for new packages, replaced packages, yanked releases, and publisher transfers.
- Ability to block packages/versions known to be compromised or prohibited by policy.
- Write permissions to registries/mirrors are separated from read permissions of test runners.

An internal mirror helps control sources and reduce reliance on external endpoints, but a mirror does not by itself prove a package is safe. If a mirror syncs a malicious package or fails to verify its upstream, it simply stores the risk in another location. Integrity and provenance must be verified before a package enters an approved area.

## 8. Pinning Actions, Plugins, Workflows, and Container Images

Pipeline components can be referenced by mutable tags or names. For jobs with secrets or write privileges, pin immutable content and review updates.

| Component | Preferred Reference | Checks on Update |
|---|---|---|
| GitHub-style action or Git dependency | Full commit SHA | Source repository, tag/commit, diff, publisher, permissions, and dependencies. |
| Reusable workflow | Commit SHA or platform-supported immutable revision | Triggers, job permissions, secret inheritance, runners, and gates. |
| Container image | `image@sha256:digest` | Digest, signature, SBOM, user, entrypoint, packages, and capabilities. |
| Plugin/tool binary | Exact version and checksum/signature | Download source, integrity, install scripts, and runtime permissions. |
| Compiler/SDK | Specific version from a managed source | Release artifact, checksum/signature, toolchain dependencies, and build changes. |

If the platform mandates using tags, understand tag protection mechanisms and how moved tags are detected. Organizations can use bots to open pull requests updating SHAs/digests periodically; reviewers still need to inspect content and impact rather than blindly accepting automated changes.

## 9. Handling Dynamically Downloaded Packages in Pipelines

Some workflows download binaries or installers at runtime. This is a notable risk because the executed code may not appear in the project's dependency manifest or lockfile.

Pattern to avoid:

```bash
curl -fsSL https://downloads.example.invalid/tool/latest/install.sh | bash
```

This pattern downloads mutable content and executes it immediately without verifying a digest or signature. A better design is:

- Specify an exact version and official release source.
- Download the artifact to a temporary file inside an isolated runner.
- Verify the checksum/signature against independently trusted metadata.
- Check the publisher, version, and platform/architecture.
- Execute only after all verification steps succeed.
- Record the digest, source, and version in build metadata/SBOM.
- Do not run installers with administrative privileges unless needed; prefer baking tools into an approved image.

If a tool has an auto-update mechanism, disable or govern it per policy to avoid changes outside the pinning process. Do not let bootstrap scripts download the latest version on every build without review.

## 10. Protecting Lockfiles and Update Workflows

A lockfile is part of the software supply chain and should be protected like source code. Lockfile changes can introduce hundreds of transitive dependencies or alter downloaded content.

Controls:

- Keep the lockfile in version control and protect it with CODEOWNERS/application or build owners.
- Require review when the lockfile changes, especially when new packages, new registries, or changed integrity metadata appear.
- Use dependency update bots but restrict bot permissions; pull requests must run policy, license, vulnerability, and test checks.
- Do not allow pull request jobs to overwrite the lockfile on the main branch or update dependencies during release.
- Check that the manifest and lockfile are in sync; the build must fail if a lockfile update is needed but disallowed.
- Record the reason for the upgrade, before/after versions, and relevant advisories.
- Maintain rollback capability by retaining previous commits/lockfiles and identifying the impact of older versions.

Do not approve a lockfile just because a bot created the pull request. A bot can identify a new version, but it does not fully evaluate the permissions, behavior, source, and risks of a dependency in the pipeline's context.

## 11. Examples of Safe Installation Modes

The commands below illustrate lockfile-based installation or integrity checking modes. Use the exact package manager and version supported by the organization.

### npm

```bash
npm ci
```

`npm ci` installs according to the lockfile and does not update the lockfile like a standard `npm install` flow. The pipeline should fail if the manifest and lockfile do not match. Review changes to `package-lock.json`, integrity metadata, and package lifecycle scripts.

### Python/pip

```bash
python -m pip install --require-hashes -r requirements.txt
```

Hash-checking mode requires declaring hashes for installed packages per pip's rules. The requirements file needs to pin versions and provide appropriate hashes for every artifact allowed to be installed. Verify that no dependencies are skipped or sourced outside policy.

### Go

```bash
go mod verify
```

This command checks whether modules downloaded into the module cache match recorded checksums. It does not by itself replace reviewing `go.mod`, `go.sum`, module sources, and proxy/checksum database policies.

### Container image

```text
registry.example.invalid/team/builder@sha256:<approved-digest>
```

The job uses an approved digest instead of a floating tag. Verify the digest from the registry, signature/provenance per policy, and the image's SBOM.

## 12. Handling Mismatches or Invalid Sources

When a hash does not match, a signature is invalid, a digest changes, or a registry returns an artifact with the wrong version, the pipeline must halt before executing the package. Do not automatically try a random mirror and continue without verifying the source and content.

Handling procedure:

1. Stop the install/execution step and mark the integrity gate as failed.
2. Save the package name, version, source URL/registry, expected digest, actual digest, timestamp, and run ID; do not store secrets in logs.
3. Verify metadata from the official publishing source and an independently trusted channel.
4. Check advisories, compromise notices, publisher changes, or registry incidents.
5. If the package may already have executed, identify affected runners/jobs/artifacts and revoke exposed credentials.
6. Update the lockfile/digest via a reviewed pull request once a valid version is confirmed.
7. Reopen the pipeline only after verifying integrity, source, and test results.

Do not overwrite the expected digest with the actual digest just to make the pipeline green. A mismatch is an investigation signal; changing a digest must be a reviewed decision backed by origin evidence.

## 13. Linking Dependencies to Released Artifacts

Once dependencies are verified, retain information so you know which components went into a released artifact. Build metadata, SBOMs, and provenance should link:

- Source commit and repository.
- Lockfile/manifest digest.
- List of direct and transitive dependencies with versions.
- Package sources, integrity digests, and signatures/provenance if available.
- Builder image digest, toolchain, and workflow/run ID.
- Artifact digest and security gate results.

Publish/deploy jobs should reference artifacts by digest and verify provenance before acting. Do not rebuild from floating dependency ranges during the publish step. If an artifact must be rebuilt, generate new metadata, re-verify dependencies, and re-run relevant gates.

## 14. Implementation Checklist

- [ ] Direct and transitive dependencies are identified; versions are pinned per ecosystem.
- [ ] Lockfiles are committed, reviewed, and used in locked/frozen mode in CI.
- [ ] Jobs do not automatically update dependencies or lockfiles during build/release.
- [ ] Packages/actions/images/tools are fetched from approved sources and publishers.
- [ ] Downloaded artifacts are verified by checksum/digest; signatures/provenance are checked when available.
- [ ] Trust roots/public keys are managed independently from package/checksum files downloaded from the same source.
- [ ] Container images, actions, and reusable workflows are pinned to immutable digests/commits when appropriate.
- [ ] Dependency graphs and SBOMs are compared on upgrades; new packages, licenses, and advisories are reviewed.
- [ ] Install scripts, lifecycle hooks, network endpoints, and dynamic download behaviors are inspected.
- [ ] Hash mismatches, invalid signatures, missing packages, or unknown sources fail the pipeline.
- [ ] Runners install dependencies in an isolated environment without unnecessary release credentials.
- [ ] Build metadata/provenance links source, lockfile, builder, dependencies, and artifact digest.
- [ ] Periodic update, rollback, and response procedures exist for compromised packages/registries.
- [ ] Evidence of pinning, integrity, signatures, tests, and approvals is retained by commit/run ID.

Version pinning ensures the pipeline uses the exact dependencies that were reviewed; lockfiles preserve resolution results; checksums/digests detect content mismatches; signatures and provenance help verify the publishing origin. When these mechanisms are enforced in an isolated build environment and linked to the final artifact, the pipeline reduces the risk of accepting unapproved code or tools from the external supply chain.
