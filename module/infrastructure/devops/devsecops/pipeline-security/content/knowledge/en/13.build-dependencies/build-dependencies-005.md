# Identifying Packages with Confusable Names or Inappropriate Publishers

CI/CD pipelines frequently download dependencies from public registries, internal registries, or package proxies. A package declaration that looks very similar to a familiar library name can be a spoofed package, a package published by an unrelated publisher, or a public package resolved in place of an internal package. If the package is installed on a runner holding secrets, tokens, or artifact write permissions, malicious code inside the package can execute right during the build.

Attackers can exploit typos, lookalike names, similar namespaces, or discrepancies between internal and public registries. Even a package with a valid name is not guaranteed to come from the right publisher: the organization name, source repository, maintainers, or publishing account may have nothing to do with the project the development team intends to use. Download counts, polished descriptions, or plausible version strings are insufficient to prove publisher identity.

Protecting pipelines requires verifying both **package coordinates** (ecosystem, namespace, name, version, and registry) and **publisher origin identity**. You must govern registries, lock dependencies, review changes, check provenance/signatures, and restrict permissions during installation. This lesson focuses on how to identify packages with confusable names or inappropriate publishers before they enter builds and released artifacts.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish between typosquatting, combosquatting, dependency confusion, and namespace/publisher spoofing.
- Determine full package coordinates and the registry the package manager actually uses.
- Evaluate publishers based on namespace ownership, source repositories, release history, signatures, and provenance.
- Configure registries and package source mappings to prevent misresolving internal packages from public sources.
- Review new dependencies and transitive dependencies before allowing them to run on runners.
- Combine lockfiles, integrity hashes, signatures, provenance, and security scans.
- Respond when a spoofed package or compromised publisher is detected.

## 1. Common Types of Package Confusion

### Typosquatting: Exploiting Typing Mistakes

Attackers publish packages whose names closely resemble popular packages or internal packages. Users or install scripts may mistype a name and receive code from a different publisher.

Illustrative examples:

| Intended Package | Confusable Name | Signs to Check |
|---|---|---|
| `@acme/build-auth` | `@acm3/build-auth` | Lookalike character in the namespace |
| `request-client` | `requests-client` | Added or missing character |
| `company-logger` | `company-logger-plus` | Suffix suggesting an official extension |
| `image-parser` | `image-parsr` | Missing character while still looking familiar |

A similar name does not automatically prove malicious intent. However, any new package with a name close to an existing dependency must be reviewed before acceptance.

### Combosquatting: Combining Brand Names with Common Words

Combosquatting pairs a project or brand name with words like `secure`, `official`, `helper`, `plugin`, or `cli` to create the impression of an affiliation. For example, a package named closely after an internal tool may describe itself as an official integration even though the publisher does not belong to the organization that owns the project.

Do not rely on descriptions, logos, or the word `official` in the name. Verify the publisher, source repository, and official documentation through channels already trusted by the organization.

### Dependency Confusion: Misresolving Internal Packages

An organization may use internal packages with names that are not registered or protected on public registries. If the package manager configuration searches multiple registries, a public package with the same name can be chosen instead of the internal package. Some tools resolve versions across a set of sources and can pick the version with a higher number rather than prioritizing the internal registry as operators expect.

Example:

- An internal repository needs the package `acme-build-config`.
- The package manager is configured to search both a public registry and an internal registry.
- An external publisher registers a public package with the same name and a higher version.
- The build job downloads the public package and executes that publisher's code.

This risk is especially notable when the package has install scripts, plugins, or code executed during the build. Identical package names do not mean the publisher or contents are the same.

### Namespace Confusion and Package Scope

An ecosystem may distinguish packages by namespace, scope, group, or registry. If configuration checks only the package name and ignores the namespace, a package from another organization can be mistaken for an internal package.

Identify exact package coordinates:

- Ecosystem/package manager.
- Namespace, scope, or group.
- Package name and version.
- Registry/source URL.
- Publisher or owner.
- Digest/integrity of the downloaded content.

For example, `@acme/logger` and `logger` are two distinct coordinates even though the trailing name is identical. Never automatically substitute a scoped package with an unscoped package or vice versa.

### Homoglyphs and Unicode Differences

Certain Unicode characters closely resemble Latin letters. A displayed name may look like an official package while actually containing different characters. Depending on the ecosystem, registries may normalize or reject some name forms, but you should not rely on visual display alone to catch them.

When reviewing an unfamiliar package:

- Inspect the name at the character and Unicode code-point level if suspicious.
- Compare namespaces using canonical registry identifiers.
- Avoid copying package names from untrusted content.
- Use an allowlist of verified package coordinates.

### Inappropriate Publisher or Maintainer

A package can have the right name yet the wrong publisher. Situations requiring scrutiny include:

- The package changes ownership without a trustworthy announcement.
- A new maintainer account appears right before an unusual release.
- The source repository does not belong to the expected organization or project.
- Metadata links to inconsistent websites or source code.
- A package with a long release history suddenly adds anomalous code or permissions in a new version.
- A publisher account is compromised or a publishing token is leaked.

Do not assume a package is safe merely because it has been used for years. Publisher identity and ownership status must be monitored over time.

## 2. Verifying Package Coordinates and Registries

### Do Not Rely Only on Short Names

When a dependency is proposed, record full coordinates rather than only the name:

| Field | Question to Answer |
|---|---|
| Ecosystem | Is it npm, PyPI, Maven, NuGet, Go, Cargo, or another ecosystem? |
| Namespace/scope | Which organization or group owns the package? |
| Package name | What is the exact name, and is it case-sensitive or normalized? |
| Version | Is it an exact version or a range? |
| Registry | From which source is the package downloaded? |
| Publisher | Which account or organization published it? |
| Source repository | Is the linked source code the official repository? |
| Integrity | Is there a checksum, digest, or lockfile hash? |
| Provenance/signature | Is there build origin and signer evidence? |

A dependency declared in a manifest can be resolved by the package manager via user config, environment variables, config files on the runner, or proxies. Inspect the actual effective configuration in the CI environment, not just the manifest in the repository.

### Verifying Publishing Origin Independently

Verification steps can include:

- Open the package page from the official registry approved by the organization.
- Verify the namespace belongs to the right organization or publisher.
- Follow the source repository link from the official page and cross-check it with project documentation.
- Inspect release history, maintainers, and ownership changes.
- Compare package metadata against release notes and tags in source control.
- Verify signatures, attestations, or provenance against the organization's trust root.
- Check whether the package has been flagged, yanked, or quarantined.

Do not use links inside a README or notices supplied by an unfamiliar package as the sole verification source. Locate official sources through independent channels already trusted by the organization.

### Popularity Is Not Verification Proof

Download counts, stars, review scores, or search rankings help gauge popularity, but they do not prove a legitimate publisher. These metrics can be manipulated or reflect past history before a package was taken over.

A package with few downloads may be a legitimate internal dependency; a popular package can also be compromised. Decisions must be based on coordinates, publisher, source, content, and release evidence.

## 3. Preventing Misresolution Between Internal and Public Registries

### Protecting Internal Namespaces

Organizations must define internal namespaces and package names, then protect them:

- Use dedicated scopes/groups for organizational packages.
- Register or reserve internal names on appropriate registries when needed to prevent another publisher from claiming them.
- Use an internal registry or policy-enforcing proxy instead of letting every runner freely query multiple registries.
- Allow publishing to internal namespaces only by authorized identities.
- Review namespace or package source changes as security changes.
- Inspect package IDs and actual sources in the lockfile.

Internal package names should follow a consistent convention. Avoid short common names or names prone to colliding with public packages if the ecosystem lacks protected namespaces.

### Configuring Explicit Package Sources

Do not rely on registry order in configuration as a security boundary. Some package managers query multiple sources and pick the best-matching version; the internal registry is not necessarily prioritized simply by being listed first.

For example, with npm, an internal scope can be mapped to a private registry:

```ini
@acme:registry=https://packages.example.internal/npm/
registry=https://registry.npmjs.org/
```

Scope configuration is only meaningful if the namespace is protected and publish permissions are controlled. Check the lockfile to confirm that internally scoped packages are actually fetched from the intended registry.

With pip, avoid using `extra-index-url` as a secure isolation mechanism for internal packages if multiple indexes are searched together. Pip can evaluate candidates across multiple indexes and select the best-matching version. Prefer a single controlled index/proxy, or use source-mapping and policy mechanisms appropriate to the ecosystem.

With NuGet, use Package Source Mapping to bind package IDs or patterns to permitted feeds. With Maven, control `groupId` and repositories in managed settings. With Go, govern private module sources and proxy/checksum policies per organizational rules. Verify the exact behavior of the package manager and version being run.

### Disallowing Unintended Fallbacks

A fallback configuration can cause an internal package missing from a private registry to be fetched automatically from a public source. For sensitive namespaces, a missing-package error should fail the build so the owner can resolve it; never automatically search for an identically named package at another source.

- Declare explicit registries/sources per namespace.
- Block or quarantine unapproved new packages.
- Prevent runners from adding registries via environment variables or personal configs.
- Use managed package manager configurations checked in CI.
- Monitor actual source URLs in lockfiles and dependency download logs.
- Reject builds if an internal package appears from a disallowed registry.

## 4. Reviewing Publishers Before Adding a Dependency

### New Package Acceptance Process

Before admitting a new package into builds:

1. Identify the technical need and why an already-approved component cannot be used.
2. Verify the name, namespace, registry, and publisher.
3. Verify the source repository and its relationship to the publisher.
4. Review releases, commits, diffs, and transitive dependencies.
5. Inspect install scripts, plugin hooks, binaries, or automatically executed code.
6. Check signatures, provenance, checksums, and SBOM if available.
7. Run scans and tests in a secretless sandbox.
8. Identify permissions, network access, and data the package can access.
9. Record the owner, purpose, pinned version, and review outcome.
10. Only after acceptance allow the package into trusted build flows.

### Warning Signs Requiring Deep Investigation

| Indicator | Why It Needs Scrutiny |
|---|---|
| Name closely resembles a popular dependency or internal package | Possible typosquatting or namespace confusion |
| New publisher unrelated to the project | Origin identity mismatches expectations |
| Source repository does not exist or lacks official links | Hard to verify source code and release process |
| New package has an unusually high version number | May exploit the resolver to outrank an internal package |
| Major release changes with vague release notes | Contents may not match the description |
| New install script or post-install hook | Code can execute immediately on dependency install |
| Adds runtime binary downloads from unfamiliar domains | Supply chain introduces an unvetted source |
| Sudden change in maintainers or publish rights | Possible takeover or ownership transfer |
| Signature/provenance mismatches publisher | Publishing origin evidence is untrustworthy |
| Package lacks maintenance activity or incident responsiveness | Hard to get patches and verify status |

A single indicator is not enough to conclude a package is malicious. Combine evidence and document the rationale for acceptance, rejection, or further investigation.

## 5. Locking Dependencies and Controlling Installed Content

### Lockfiles Must Reflect Source and Content

After verifying a package, use a lockfile or equivalent mechanism to fix versions and integrity. Check that the lockfile contains:

- Full package coordinates.
- Resolved version.
- Registry/source URL if supported by the format.
- Checksum or integrity hash.
- Transitive dependencies.
- Platform or marker info affecting package selection.

Commit the lockfile to the repository and use frozen/locked/immutable install modes in CI. Do not regenerate the lockfile from manifest ranges inside release jobs.

### Checking Transitive Dependencies

A package from a legitimate publisher can still pull in dependencies from other publishers. Review the graph to detect:

- Newly added indirect packages.
- Lookalike namespaces or unfamiliar registry sources.
- Unmaintained versions or versions with advisories.
- Dependencies with install scripts or binaries.
- Unexplained checksum changes.

SCA and SBOMs help enumerate dependencies and detect known vulnerabilities, though they do not guarantee catching malicious packages or spoofed publishers. Combine source, provenance, behavioral checks, and registry policies.

### Isolating the Installation Process

Treat unverified packages as executable code. During review/canary steps:

- Use ephemeral runners and sandboxes.
- Do not supply production secrets or cloud permissions.
- Restrict network egress to required registries and services.
- Do not mount the Docker socket or sensitive host directories.
- Keep separate caches for untrusted packages.
- Do not promote artifacts built in a sandbox as release artifacts without going through the official build and verification flow.

## 6. Example: Preventing a Public Package from Spoofing an Internal Package

Suppose an organization uses an internal package `acme-build-config` in workflows. A runner is configured to search both an internal registry and a public registry. A public package with the same name is published with a higher version. If the resolver selects the candidate from the public registry, the external publisher's code can execute during the build.

Control design:

1. Move the internal package to a protected namespace, such as the `@acme` scope.
2. Map that scope to a governed internal registry.
3. Restrict publish rights on that namespace to the build platform's identity.
4. Configure the package manager on runners from a managed file rather than arbitrary home directories.
5. Use a lockfile explicitly recording package scope, version, source, and integrity.
6. Block fallback to the public registry for internal namespaces.
7. Add CI policies checking that internal packages do not appear from out-of-allowlist sources.
8. Scan the dependency graph and review every new package.
9. Log actual registries/sources to enable investigation.
10. Test in a sandbox repository with a simulated colliding package to confirm the resolver does not download the wrong one.

Illustrative npm configuration:

```ini
@acme:registry=https://packages.example.internal/npm/
registry=https://registry.npmjs.org/
```

This configuration is only one part of the solution. The organization must also protect the scope, verify the lockfile, and inspect actual package sources. If the internal namespace is unmanaged or a job can override the config, a standalone mapping is insufficient protection.

## 7. Controlling Publishers and Provenance

### Verifying Relationships Between Package, Source, and Publisher

A package may link to a source repository, yet that metadata is declared by the publisher and can be falsified. Verify from multiple sides:

- Does the project's official documentation link to that package registry?
- Does the organization or publisher control the corresponding namespace?
- Do release tags/commits in source control match the package version?
- Does the attestation identify a trusted builder, source repository, and workflow?
- Is the signature bound to a signer identity accepted by policy?
- Were maintainer changes announced and approved?

If the package supports provenance under an organization-accepted standard, verify the signature and claims regarding source/builder before admitting it to a release. Do not merely check that "an attestation exists"; check that the signer and source are valid.

### Signatures Do Not Replace Content Inspection

A valid signature proves the artifact was signed by the corresponding key or identity. If a publisher is compromised, the legitimate publisher itself can sign malicious content. Therefore, combine:

- Diff and release note reviews.
- Vulnerability and malware scans.
- SBOM and dependency graph inspection.
- Behavioral checks in a sandbox.
- Comparing changes in permissions, networking, and install scripts.
- Monitoring advisories and publisher status.

### Establishing an Auditable Allowlist

For critical packages, maintain a policy specifying:

- Package ID and namespace.
- Permitted registry.
- Verified publisher/source repository.
- Permitted version or range.
- Immutable references and checksums.
- Signature/provenance status.
- Owner and review date.
- Exceptions, justification, and expiration date.

Allowlists must be managed as code and independently reviewed. Do not let a new package be accepted automatically simply because its name matches a broad pattern.

## 8. Detecting and Handling Spoofed Packages

### Detection Signals

Monitor for:

- New dependencies appearing in a lockfile without a change request.
- Internal packages downloaded from a public registry.
- Changes in publisher, namespace, or source repository.
- Packages with anomalous versions or new releases that do not correspond to source control.
- New install scripts or network calls to unfamiliar domains.
- Hash/integrity changes outside an approved pull request.
- Runners downloading packages outside the allowlist.
- Artifacts or SBOMs containing unapproved dependencies.

Alerts should contain package ID, registry, version, lockfile path, workflow run ID, and owner. Never include secrets or tokens in alerts.

### Response Procedure

When a spoofed package or compromised publisher is suspected:

1. Halt builds/releases using the affected package.
2. Block the package ID, version, or publisher in the registry proxy and policy.
3. Identify repositories, workflows, runners, and timeframes in which the package was downloaded.
4. Check registry logs to determine source URLs and accessing identities.
5. Assess which secrets, tokens, signing keys, or credentials the package could have read.
6. Revoke sessions and rotate credentials at risk of exposure.
7. Identify artifacts built during the affected window and digests released.
8. Select a replacement package from a verified publisher or roll back to a safe version.
9. Rebuild artifacts, generate new provenance/SBOM, and run security gates.
10. Inspect running environments and redeploy if older artifacts were impacted.
11. Document root cause, scope, decisions, and policy changes.

Do not just delete the package from the lockfile and resume releasing. Determine whether code executed and whether credentials may have been accessed.

## 9. Testing Registry Policies and Package Resolution

Test on a sandbox repository or registry to prove the package manager selects the right source:

| Test Scenario | Expected Outcome |
|---|---|
| Public package shares name with internal package | Build still pulls from the internal registry or fails closed |
| Package has a name similar to an approved dependency | Policy requires review or rejects |
| Internal package missing from configured registry | Build fails; no fallback to public registry |
| Publisher or source repository changes | Requires review and re-verification |
| Lockfile contains a registry URL outside allowlist | CI policy rejects |
| Integrity hash mismatch | Installation fails |
| Transitive dependency adds a new package | Diff and scan detect it before merge |
| Package introduces a new install script | Review and sandbox verify behavior |
| Runner attempts to access an unapproved registry | Network/policy blocks and logs it |
| Package signed by an untrusted signer | Gate rejects the package |
| Package quarantined after prior use | New builds blocked and related artifacts investigated |

### Testing Runner Configurations as Well

Package resolution can be affected by user config files, environment variables, proxies, and caches. Tests must run in the actual runner image or an equivalent environment with a clean configuration. Do not test only on a developer machine and conclude CI is safe.

## 10. Package and Publisher Review Checklist

- [ ] Package has full coordinates: ecosystem, namespace, name, version, and registry.
- [ ] Name shows no signs of typosquatting, combosquatting, namespace confusion, or misleading Unicode characters.
- [ ] Publisher and namespace ownership are verified via independent sources.
- [ ] Source repository, releases, maintainers, and change history align with the project.
- [ ] Signatures/provenance are verified against trusted signers and sources.
- [ ] Internal and public registries are separated using controlled scopes/source mappings.
- [ ] No unintended fallback exists for internal packages.
- [ ] Lockfiles record versions, sources, and integrity; CI uses frozen/locked mode.
- [ ] Transitive dependencies, install scripts, and runtime binaries have been reviewed.
- [ ] New packages are installed in a sandbox without production secrets.
- [ ] CI policies block package IDs, publishers, or registries outside the allowlist.
- [ ] Logs capture actual registries/sources, workflow run IDs, and package owners.
- [ ] Procedures exist for quarantine, credential revocation, artifact rebuilds, and handling compromised packages.
- [ ] Allowlists have owners, review dates, and expirations for exceptions.

Identifying packages with confusable names or inappropriate publishers requires checking names, namespaces, registries, publisher identity, and actual contents. When registries are controlled, lockfiles record accurate sources, publishers are verified, and new packages run only in least-privilege environments prior to acceptance, pipelines reduce the risk of misinstalling dependencies and limit impact if a third-party package is spoofed or taken over.
