# Pinning Immutable References Instead of Relying on Mutable Version Names

CI/CD pipelines frequently fetch code and tools from many sources outside the repository: actions/plugins, packages, container images, IaC modules, reusable workflows, compilers, and helper scripts. If a pipeline only references a mutable name such as `latest`, `stable`, `main`, or a release tag, the content downloaded on a subsequent run may differ from what was previously reviewed. An upstream change can then enter the runner directly and affect artifacts without producing a corresponding change in the organization's repository.

Within **DEVSECOPS_PIPELINE_SECURITY**, it is essential to **pin immutable references instead of relying solely on mutable version names**. Depending on the component type, an immutable reference may be a full commit SHA, an image digest, an exact package version accompanied by a checksum/integrity hash, or a verified copy stored in an internal registry. Pinning must apply to both direct and indirect dependencies, accompanied by a controlled update process so outdated code is not kept indefinitely.

## 1. Why Are Mutable Version Names Risky?

Reference names and actual content do not always have a one-to-one relationship:

- **Container tags:** `latest`, `stable`, or `v2` can be repointed by the publisher to a new digest.
- **Git branches:** `main`, `master`, or release branches keep moving as new commits arrive.
- **Git tags:** tags can be deleted and recreated or moved if the server does not enforce appropriate protection policies.
- **Package version ranges:** declarations like `^2.4`, `>=1.0`, or `*` may resolve to different versions on subsequent installs.
- **Actions/plugins by major tag:** referencing `@v3` can receive patches or new changes under the same tag name; if the tag is hijacked, it can point to malicious code.
- **Binary/script download URLs:** the same URL can return different content over time or depending on network location.
- **Modules and providers:** referencing Git branches, unlocked versions, or uncontrolled registry sources can alter the tools executed.

When a moving reference is used in a privileged pipeline, a new run may execute code a reviewer has never seen. This weakens build reproducibility, incident traceability, and proof that artifacts were built from approved inputs.

## 2. Distinguishing Human-Readable Names, Versions, and Content Identifiers

| Reference Type | Example | Characteristics | Safer Usage |
|---|---|---|---|
| Branch name | `main`, `release` | Moves with new commits. | Use full commit SHA for build inputs; track branches separately for updates. |
| Git tag | `v2.4.1` | Can be moved if policy allows. | Verify tag/release then pin commit SHA; verify signatures if supported upstream. |
| Image tag | `service:stable` | Can point to a different digest. | Use `service@sha256:...` after verifying the digest. |
| Package version | `2.4.1` | Identifies logical version, but distribution source may alter content or packages may be republished in some ecosystems. | Pin exact version in lockfile and verify checksum/integrity hash. |
| Version range | `^2.4`, `>=1.0` | Allows the resolver to select different versions. | Use reviewed lockfiles and lockfile-enforcing install modes. |
| Download URL | `/downloads/tool/latest` | Content at the URL can change. | Store artifacts by version/digest, verify checksums/signatures and release source. |
| Content digest | `sha256:<digest>` | Identifies exact content via cryptographic hash. | Verify digest from a trusted source and use that exact digest in the pipeline. |
| Commit SHA | Full SHA-1 or SHA-256 of a Git object | Identifies a specific commit in a repository. | Pin full commit; verify repository, history, and signatures per policy. |

A human-readable exact version remains valuable for change management, but is not always enough to prove downloaded content. A digest or checksum bound to specific content verifies that received bytes match approved data. A commit SHA must also be tied to the right repository; the same identifier string in a different repository does not represent the same trusted source.

## 3. Pinning Actions, Plugins, and Reusable Workflows

Actions and plugins run code inside the CI job context. They can read the workspace, environment variables, tokens, and data available to the job. If referenced by a moving tag, executable content can change without the workflow file changing.

Principles:

- Pin actions/plugins to a full commit SHA, not just a branch or major tag like `@v3`.
- Keep a human-readable version comment so maintainers know which release the SHA represents.
- Verify the upstream repository, publisher, and release before selecting a SHA.
- Review code and permission changes in an action before updating; pay attention to install scripts, downloaded binaries, and nested dependencies.
- For reusable workflows, pin the called workflow's revision and limit permissions passed from the caller.
- Do not pass all secrets or broad tokens to actions that only need to read code or write statuses.
- Separate third-party actions from jobs holding production secrets when unnecessary.

Illustrative example:

```yaml
steps:
  - name: Use reviewed action release
    # Replace placeholder string with verified full commit SHA.
    uses: vendor/security-action@<full-commit-sha> # release v2.4.1
```

Keeping the release tag in a comment helps readers identify the version, while the commit SHA is the reference used by the pipeline to fetch content. Do not copy a SHA from an example or blog post; obtain it from the official repository and verify the exact release. If upstream provides tag signatures or provenance, check them per policy before accepting.

Pinning an action does not automatically pin scripts or binaries downloaded by the action at runtime. Review the action's code to determine whether it fetches content from URLs, invokes package managers, or runs tools selected by moving tags. Nested inputs also need separate version/digest pinning and verification.

## 4. Pinning Container Images by Digest

Image tags like `build-tools:stable` or `database:15` are convenient for humans but can point to new content. For pipelines, use OCI digests to pinpoint a specific manifest/image.

```yaml
jobs:
  build:
    container:
      # Illustrative digest; replace with verified digest from a trusted registry.
      image: registry.example.invalid/build-tools@sha256:<64-hex-digest>
```

When pinning images:

- Verify the registry, namespace, and publisher; avoid confusing same-named images from other namespaces.
- Obtain the digest from an approved registry and check signatures/provenance if available.
- Record both the human-readable tag and the digest in component records, while runtime configuration references the digest.
- Specify platform/architecture-specific images when manifest lists contain multiple sub-images; record the actual digest pulled by the runner.
- Pin base images in Dockerfiles as well as images for service containers, runners, scanners, test databases, and auxiliary tools.
- Scan images per policy and update when patches are available; an immutable digest does not mean the image is vulnerability-free.
- Do not use the `latest` tag in release builds or high-privilege jobs.

In Dockerfiles, every `FROM` instruction must be examined. Pinning a base image does not guarantee that `RUN` commands fetching packages or scripts over the network are immutable. Lock package repositories, package versions, and input checksums during image builds.

## 5. Pinning Packages and Dependencies with Lockfiles

Package managers typically resolve dependencies from manifests and versioning rules. If only a manifest with version ranges is committed, two installations can choose different versions. Lockfiles record exact resolution results and often contain checksum/integrity metadata.

Practices to apply:

- Commit lockfiles alongside the repository for both applications and build tools when supported by the ecosystem.
- Use locked install modes, such as frozen/locked mode, so pipelines fail if the manifest and lockfile mismatch.
- Pin direct dependencies and inspect indirect dependencies recorded by the resolver.
- Verify package checksums/integrity hashes or signatures when supported by the package manager.
- Use approved registries; control namespaces and sources to reduce dependency confusion/typosquatting risks.
- Do not use install commands that ignore lockfiles or automatically upgrade dependencies in release jobs.
- Update lockfiles via pull requests with review, tests, and security scans.

Examples by ecosystem:

| Ecosystem | Lock File / Mechanism | CI Checks |
|---|---|---|
| Node.js | `package-lock.json`, `pnpm-lock.yaml`, or `yarn.lock` | Use frozen/immutable install mode; verify integrity and registry source. |
| Python | Dependency manager lockfile; pin versions and hashes | Install with mandatory hashes where supported; avoid unlocked dependencies. |
| Rust | `Cargo.lock` | Use `--locked` mode; verify crate source and checksum. |
| Go | `go.mod`, `go.sum` | Maintain checksums, control module proxy and versions; verify source modules. |
| Java | Managed lock/version catalog or dependency constraints; repository checksums where supported | Fix versions, repositories, and inspect resolved dependencies. |
| .NET | `packages.lock.json` and package source mapping | Use locked restore, control feeds and package sources. |
| Terraform | `.terraform.lock.hcl` | Use `terraform init -lockfile=readonly` in release pipelines and review provider hashes. |

Not all ecosystems have identical lockfiles. Choose the package manager's official locking mechanism, commit necessary files, and verify the pipeline actually respects them. An old lockfile does not replace security updates; maintain a review schedule and upgrade workflow.

## 6. Pinning IaC Modules, Providers, and Tools

IaC can modify infrastructure and often runs with significant cloud permissions. Unexpected changes to modules or providers can provision insecure resources, read state, or call unintended APIs.

- Pin providers to exact versions and commit lockfiles containing verified hashes.
- Pin modules to fixed versions if the registry guarantees immutability; if using a Git source, reference the full commit SHA.
- Do not reference modules via the `main` branch or mutable tags in deployment pipelines.
- Inspect module source registries, namespaces, publishers, and dependencies.
- Review module/provider changes and plan outputs before applying.
- Use separate roles for plan and apply when possible; grant apply permissions only after approval.
- Record IaC tool versions, providers, modules, and runner digests in provenance.

Example Git module reference:

```hcl
module "network" {
  source = "git::https://example.invalid/platform/iac-modules.git//network?ref=<full-commit-sha>"
}
```

Values in the example are placeholders. For registry modules, use fixed versions per registry rules and lock providers with a lockfile. Verify module origin and content before granting apply permissions.

## 7. Pinning Toolchains and Runner Images

Builds can become non-reproducible if compilers, SDKs, runtimes, or package managers are installed from channels that change over time. Managed CI runner images may also be updated on a schedule without workflow changes.

Controls include:

- Pin runner images or build containers by digest where supported by the platform.
- Lock versions of compilers, SDKs, runtimes, linkers, and package managers.
- Store toolchain manifests and download sources; verify binary checksums/signatures.
- Avoid installing OS packages from unpinned repositories during builds.
- If provider-managed runner images must be used, record actual versions, monitor changes, and check options to select specific images.
- Separate build, test, and deploy runners by permission; deploy runners do not need the full development toolchain.
- Build runners from reviewed configurations and prefer ephemeral runners for sensitive jobs.

Pinning toolchains fixes the environment but does not make them inherently safe. Monitor advisories, security releases, and EOL dates; schedule controlled updates rather than keeping old versions indefinitely.

## 8. Pinning Downloaded Scripts and External Binaries

Some pipelines download tools from URLs or run online install commands. A stable URL is not a content identifier. If a server, CDN, or release account is compromised, the same URL can return a different binary.

Apply:

- Prefer official packages/registries with versioning and verifiable metadata.
- Download from approved endpoints; restrict redirects and schemes/hosts.
- Verify checksums published via a trusted channel independent of the downloaded file.
- Verify digital signatures or attestations if supported by the vendor.
- Store verified binaries in an internal artifact repository by digest.
- Do not run `curl | sh` or download and immediately execute scripts without inspecting content and origin.
- Record source URL, digest, version, ingestion date, and approver.

A checksum is only meaningful when the expected value comes from a trusted source. If both the binary and the checksum are downloaded from the same compromised source, an attacker can swap both. Signatures must be verified using pre-established trusted public keys.

## 9. Pinning Indirect Dependencies and Nested Inputs

One direct package can pull in dozens of indirect dependencies. An action can call another action, an image can install packages at startup, an IaC module can reference submodules, and a build script can download compiler plugins. Pinning only the top-level component is insufficient if underlying inputs remain mutable.

To control the entire dependency tree:

1. Generate lockfiles or resolved dependency lists, including indirect dependencies.
2. Generate SBOMs for released artifacts or images.
3. Record digests and origins of base images, actions, plugins, toolchains, and binaries downloaded in the pipeline.
4. Review install scripts, lifecycle hooks, plugin loaders, and dynamic download commands.
5. Control package sources and registry namespaces; prevent resolvers from falling back to unapproved sources.
6. Scan dependencies/artifacts for vulnerabilities, licenses, and secrets.
7. Compare SBOMs across releases to detect new components or unexpected changes.

If a dependency is downloaded at runtime rather than build time, explicitly record the source and version the application actually receives. Components that can change while the application runs require separate evaluation because build-time pinning does not govern post-deployment downloads.

## 10. Verifying Origin and Content Before Pinning

Pinning a reference from the wrong origin only locks in the wrong content. Before accepting a commit SHA, digest, or checksum, verify:

- Do the repository, namespace, publisher, and registry match the official source?
- Does the version/digest match the announced release?
- Are tag signatures, package signatures, or attestations valid against the organization's trust root?
- Are there compromise notices, yanked versions, or security advisories?
- Do new dependencies request unusual permissions, install hooks, or network access?
- Have source code and changes been reviewed, scanned, and tested in an isolated environment?
- Does the recorded digest match what the runner actually downloads?

Do not trust solely on account names, stars, download counts, or top search rankings. Popularity signals do not prove publisher identity or artifact integrity.

## 11. Managing Controlled Pinning Updates

Immutable pinning stabilizes builds but can leave the organization on vulnerable old versions. Therefore, pinning must be paired with an active update process.

The update process should include:

1. **Detection:** bots or monitoring systems track new releases, advisories, EOL notices, and yanked packages.
2. **Proposal:** open pull requests updating SHAs/digests/lockfiles, stating old/new versions and release origin.
3. **Verification:** check publisher, signature, provenance, digest, and advisories.
4. **Review:** maintainers and code owners inspect changes, new dependencies, permissions, and script behavior.
5. **Testing:** run tests, scanners, compatibility checks, and independent builds where appropriate.
6. **Approval:** security gates must pass; exceptions require justification and expiration.
7. **Release:** merge changes, build new artifacts, record provenance, and monitor post-update.
8. **Revocation:** if the new version has issues, block the digest/version, revert to the verified version, or apply an approved fix.

Do not update pinned references by bulk-swapping SHA/digest strings without review. Automation can open pull requests, but acceptance still requires inspecting origin, change scope, and security results.

## 12. Handling Revoked or Suspected Compromised Pinned References

Immutable references can still point to malicious content or later be found vulnerable. When alerted:

1. Identify the affected commit/digest/version and alert source.
2. Locate all repositories, workflows, runner images, caches, artifacts, and environments using that reference.
3. Block the reference in registries/proxies or policies if malicious execution is a risk.
4. Halt affected release paths and preserve logs, lockfiles, SBOMs, provenance, digests, and audit events.
5. Assess permissions held by the component: secrets, tokens, registries, signing services, and cloud access.
6. Revoke/rotate potentially read credentials; isolate runners/caches if unauthorized execution is indicated.
7. Verify a replacement from a trusted source and update pins via review.
8. Rebuild affected artifacts on clean runners, verify digests/provenance, and deploy upon approval.

Do not immediately delete original artifacts or logs before preserving evidence. If the component only has a vulnerability without compromise signs, evaluate exploitability, exposure, and patches; if unauthorized publishing is indicated, follow supply chain incident response procedures.

## 13. Exceptions for Non-Pinnable References

Some services or tools do not provide digests, commit SHAs, or immutable versions. When replacement is not yet possible, record a time-bound exception with compensating controls:

- Specify the component, source, URL/tag, repositories, and consuming workflows.
- Explain why no immutable reference exists and which alternatives were considered.
- Restrict jobs, runners, networks, permissions, and environments allowed to use the component.
- Record checksums at ingestion and store an internal copy if licensing permits.
- Verify content on every update; do not automatically trust tags or URLs.
- Record the owner, approver, expiration date, and retirement plan for the exception.
- Re-evaluate when the vendor adds digest support, an alternative becomes available, or an advisory appears.

Do not use exceptions to bypass controls for high-privilege components or unknown sources. If origin/content cannot be verified and the component can execute in privileged jobs, consider blocking it from release paths.

## 14. Example Pinned Reference Chain

```text
Source repository: full commit SHA
CI action: full commit SHA + release tag in comment
Container image: OCI sha256 digest
Package dependencies: lockfile + checksum/integrity
Terraform provider: exact version + lockfile hash
Git module: full commit SHA
Build tool binary: version + checksum/signature
Output artifact: digest + signed provenance
```

This chain shows each component type has an appropriate identifier. Do not force every source into one mechanism: package managers need lockfiles and integrity; images need digests; Git sources need commits; binaries need checksums/signatures. All require trusted sources and verification evidence.

## 15. Immutable Reference Pinning Checklist

- [ ] No `latest`, `stable`, Git branches, or mutable tags are used as execution references in release pipelines.
- [ ] Actions/plugins/reusable workflows are pinned to full commit SHAs with verified upstream sources.
- [ ] Runner images, base images, and service containers are pinned by digest where supported.
- [ ] Direct/indirect packages are locked via lockfiles and checksum/integrity hashes.
- [ ] IaC providers/modules are pinned by version or commit with appropriate lockfiles/hashes.
- [ ] Externally downloaded binaries/scripts have controlled versions, checksums/signatures, and storage sources.
- [ ] Nested dependencies and runtime-downloaded content are identified.
- [ ] Registries/mirrors enforce source allowlists, restricted write permissions, versioning, and auditing.
- [ ] Pinned references are reviewed alongside workflow and dependency changes.
- [ ] A process exists for bots to propose updates, check advisories, and test before merging.
- [ ] Compromised digests or versions can be blocked/revoked and affected artifacts traced.
- [ ] Non-pinnable exceptions have owners, compensating controls, and expiration dates.
- [ ] SBOMs/provenance link dependencies, builders, and released artifact digests.
- [ ] Deployed artifacts are referenced by verified digests across environments.

## 16. Records to Retain for Auditing

For each third-party component, retain records containing:

1. **Source identity:** name, namespace, repository/registry, publisher, and internal owner.
2. **Execution reference:** commit SHA, digest, exact version, lockfile, and checksum/integrity hash.
3. **Verification evidence:** signatures, provenance, release metadata, digest source, and check results.
4. **Usage scope:** repositories, workflows, jobs, runner images, artifacts, and deployment environments involved.
5. **Update history:** before/after versions, pull requests, reviewers, tests, security gates, and effective dates.
6. **Support/risk status:** advisories, EOL, revocations, exceptions, compensating controls, and re-review dates.
7. **Release linkage:** SBOMs, artifact digests, provenance, signatures, and deployments using the component.

Re-evaluate when adding new actions/plugins, packages, images, providers, modules, or binaries; when upstream changes release mechanisms; and when advisories or compromise alerts occur. Pinning is effective when execution references pinpoint verified content, updates pass through review, and released artifacts trace back to every component used.
