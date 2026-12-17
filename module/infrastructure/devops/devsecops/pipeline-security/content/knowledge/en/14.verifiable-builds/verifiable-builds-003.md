# Pinning Tools, Base Images, and Mutable Inputs

A fixed source commit is not enough to produce a reproducible build. During a build, the pipeline also uses actions, compilers, package managers, dependencies, container images, externally downloaded scripts, operating system repositories, and much other data. If these inputs are referenced by mutable names such as `latest`, `main`, `v4`, or a version range, two builds from the same source commit can still run different code and produce different artifacts.

In the **Verifiable Builds** section of module `DEVSECOPS_PIPELINE_SECURITY`, this lesson focuses on **pinning tools, base images, and mutable inputs**. The module scope covers protecting the entire CI/CD pipeline from source code and workflow definitions to runners, dependencies, secrets, and release artifacts. The goal is to identify every input affecting the build, fix them using appropriate identifiers, verify integrity, and maintain a controlled update process. Pinning versions shows exactly what the pipeline used; provenance and digests prove the relationship among inputs, builder, and artifact.

## 1. Why Do Mutable Inputs Pose Risks?

A mutable reference is a name or URL whose target content can change over time. Examples:

- An action invoked by a tag such as `@v4`, while the tag can be moved to another commit.
- A container image using the `latest` or `stable` tag instead of a digest.
- An install script downloaded from a URL pointing to the `main` branch or latest release.
- Dependencies declared with version ranges like `^2.4` and re-resolved on every build.
- Build tools installed using the latest version or a broad version range.
- Operating system packages installed from rolling repositories without locking a snapshot or version.
- Git submodules or secondary repositories checked out by branch instead of commit.
- Runners using a `latest` image or a scheduled hosted image update without recording the actual version.

Key risks:

1. **Non-reproducible builds:** the same source commit yields different outputs because tools or dependencies changed.
2. **Unreviewed changes:** external component maintainers update a tag or package without a corresponding pull request in the organization's repository.
3. **Supply chain attacks:** a publisher or registry account is compromised and releases malicious content under a familiar version name.
4. **Evidence mismatch:** test or scan results are generated with one version of a tool/dependency while the released artifact uses another version.
5. **Difficult investigation:** inability to determine exactly which binary, image, or package participated in producing the artifact.

Input pinning is part of the trust boundary. Any component capable of executing code, modifying the filesystem, or affecting build outcomes must be treated as a security-relevant input.

## 2. Distinguishing Versions, Tags, Commit SHAs, and Digests

Not all pinning methods provide the same level of immutability.

| Reference Type | Example | Characteristics | Appropriate Use |
|---|---|---|---|
| Mutable name | `latest`, `stable`, `main` | Content can change without workflow changes | Avoid using as a build input identifier |
| Version range | `^2.4`, `>=1.8` | Resolver may pick a different version on subsequent runs | Only use when lockfiles lock the result and check integrity |
| Version/tag | `v4`, `2.4.1` | Readable, but can be moved or republished depending on the registry | Combine with lockfiles, registry policies, and source verification |
| Commit SHA | Full Git SHA | Points to a specific commit in Git history | Pinning GitHub Actions, reusable workflows, and Git sources |
| Content digest | `sha256:...` | Identifies content by hash | Pinning container images, binaries, or artifacts |
| Verified checksum | SHA-256 of downloaded file | Detects files differing from the expected value | Verifying binaries/tools downloaded from official sources |

With GitHub Actions, pinning an action to its full commit SHA fixes the invoked code. Version comments help human readability, but comments do not control execution content. For OCI images, use digests `@sha256:...` to select exact content. For packages, use lockfiles and integrity hashes supported by the package manager.

Pinning does not equate to trust. A SHA or digest can pin a malicious version. Before pinning, still verify the owner, distribution source, signature/provenance, and permissions the component will receive.

## 3. Inventorying Every Input Affecting the Build

Start by building an inventory from workflow to final artifact. Do not look only at `uses:` or `FROM` lines; trace everything downloaded, installed, or executed at every step.

| Input Group | Examples to Record | How to Pin |
|---|---|---|
| CI actions and reusable workflows | Source repository, commit SHA, workflow revision | Full reviewed SHA |
| Runner/host image | OS, image version, architecture, runner version | Managed image ID/version; record actual runtime |
| Container images | Registry, repository, platform, digest | OCI digest; check signatures/provenance |
| Compilers and SDKs | Version, build number, checksum | Exact version and verified download source |
| Package managers | npm, pip, Maven, Gradle, NuGet, Go | Pin tool version; enable locked/frozen mode |
| Dependencies | Direct and transitive packages, registry, integrity | Lockfile, hash/signature, and allowed registries |
| OS packages | Repository, snapshot, package version | Repository snapshot and specific versions |
| External scripts/binaries | URL, release version, checksum, signer | Fixed-version URL, checksum/signature |
| Secondary repositories | URL, ref, commit, submodule SHA | Commit SHA and verified owner/source |
| Build configuration | Flags, environment, locale, timezone, build args | Save configuration and eliminate non-deterministic values |
| Cache | Namespace, key, creator source, digest if available | Partition by trust domain and verify content |

The inventory should be bound to a specific build rather than being static documentation. When inputs change, you can compare before/after builds and pinpoint which factor caused the difference.

## 4. Pinning CI Actions, Reusable Workflows, and Tools

### GitHub Actions and Reusable Workflows

Actions are executable code inside a job and can use permissions, secrets, filesystem, and network granted to the job. Use full commit SHAs instead of only tags.

Example:

```yaml
steps:
  - uses: actions/checkout@<40_HEX_COMMIT_SHA>
  - uses: actions/setup-node@<40_HEX_COMMIT_SHA>
    with:
      node-version-file: .nvmrc
```

`<40_HEX_COMMIT_SHA>` is a placeholder that must be replaced with a verified SHA from the official repository. Version comments help reviews, but upgrades must review the new SHA, changelog, dependencies, and requested permissions. Reusable workflows also need to be pinned to a SHA; record revisions of both caller and called workflow.

Organization/enterprise policies can restrict allowed actions, such as permitting only internal actions or SHA-pinned actions. Allowlists must be maintained and reviewed periodically; an allowlisted action still needs updating when advisories or publisher changes occur.

### Compilers, SDKs, and Build Tools

Do not install compilers using `latest` in release jobs. Use exact versions in manifests or version files, verify download sources and checksums. If tools are downloaded from GitHub Releases or vendor sites, verify signatures/checksums per official instructions. Record binary version and digest in build metadata.

If an installer automatically downloads the latest version or self-updates at runtime, check whether the version can be locked. If it cannot be locked, package the tool inside a digest-pinned build image or use an internal mirror with an approval process.

## 5. Pinning Container Images and Base Images

A container image is a collection of filesystem layers and metadata. Tags like `node:22`, `python:3.12-slim`, or `latest` can point to new images when publishers update them. Use digests to ensure identical content is pulled across builds.

In a Dockerfile:

```dockerfile
# Placeholder digest: replace with the verified digest for the intended platform/manifest.
FROM node:22.11.0-bookworm-slim@sha256:<64_HEX_DIGEST>

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
```

Points to check:

- Verify image registry and repository belong to the legitimate owner.
- Pin digests instead of mutable tags. For multi-architecture images, identify the manifest list digest or the image manifest appropriate for the platform the builder will use.
- Check signatures and provenance if provided by the publisher; verify signer identity against trust policy.
- Record base image digest, platform, final image, and builder.
- If the Dockerfile has multiple `FROM` instructions, pin every base image.
- Inspect images used in `jobs.<job>.container`, service containers, scanner images, and build tool images; do not check only the application Dockerfile.

`--pull` can pull the latest content of a mutable tag; with a digest reference, content remains determined by the digest. Even so, verify the digest before building. Do not rely on local caches to prove an image comes from the right source.

## 6. Locking Dependencies and Package Managers

Lockfiles turn dependency resolution results into inspectable inputs. However, a lockfile is only effective if the pipeline actually uses an installation mode that honors the lockfile and verifies content.

Ecosystem examples:

| Ecosystem | File/Control | Controlled Installation |
|---|---|---|
| npm | `package-lock.json` | `npm ci`; do not re-resolve with `npm install` in release build jobs |
| pnpm | `pnpm-lock.yaml` | `pnpm install --frozen-lockfile` |
| Yarn | `yarn.lock` | Use the immutable/frozen mode matching the Yarn version |
| Python | Lockfile with versions and hashes | `pip install --require-hashes -r requirements.lock` |
| Go | `go.mod`, `go.sum` | Keep checksums and use verified module mode |
| Maven/Gradle | Dependency lock/verification metadata | Enable dependency locking and appropriate checksum/signature verification |
| NuGet | `packages.lock.json` | Enable locked mode during restore |

Beyond lockfiles, control package sources:

- Only use organization-approved registries or internal mirrors.
- Isolate internal package namespaces from public registries to mitigate dependency confusion.
- Verify integrity hashes and signatures where supported by the ecosystem.
- Do not let build scripts modify lockfiles and proceed as if inputs were reviewed.
- Monitor transitive dependencies and install scripts that can execute code.
- Record package registry, version, and checksum in SBOM or build metadata.

Lockfiles can contain package download URLs; review these URLs to prevent dependencies from resolving from unexpected sources. When switching registries or mirrors, verify that packages and checksums still match approved sources.

## 7. Pinning Operating System Packages and Repositories

Install commands like `apt-get install curl`, `apk add git`, or `yum install openssl` can pull different versions over time as repositories update. Pinning only the package name or version in the command may not suffice if the repository changes or removes that version.

To reduce variance:

- Use repository snapshots or internal mirrors with immutable history.
- Pin exact package versions and record architecture and distribution release.
- Verify repository metadata and package signatures using the OS mechanism.
- Manage package lists in manifests/build images rather than installing ad hoc in jobs.
- Update snapshots through a process with review, scanning, and testing.
- Record the digest of the final OS image.

For example, a build image might pin the base image digest yet still run `apt-get update` against a mutable repository. In that case, the final image can differ even when `FROM` is unchanged. For builds requiring high reproducibility, use repository snapshots or toolchain images pre-populated with needed packages and released via a verifiable process.

## 8. Controlling Externally Downloaded Scripts, Git Refs, and Network Data

Some build steps download scripts or binaries at runtime. A stable URL does not mean stable content.

Avoid patterns like:

- `curl https://example/install.sh | bash` when the URL points to mutable content.
- `git clone` on the default branch or `git checkout main`.
- Downloading `tool-latest-linux-amd64` without verifying digest/signature.
- Using manifests from unpinned URLs to determine dependencies.
- Calling external APIs to fetch the latest version during build without recording results.

Instead:

1. Use release URLs with specific versions or resolved commits/tags.
2. Download the file first, verify checksum/signature, and only then execute.
3. Pin secondary repositories to commit SHAs and verify owner/source.
4. Use internal mirrors or controlled artifact stores if external sources are unstable.
5. Record URL, version, digest, and retrieval timestamp.
6. Restrict network egress so builds only reach approved endpoints.

Example verifying a binary with SHA-256 on Linux:

```bash
set -euo pipefail

curl --fail --location --output tool.tar.gz \
  "https://downloads.example.invalid/tool/1.8.2/tool-linux-amd64.tar.gz"

printf '%s  %s\n' "$EXPECTED_SHA256" tool.tar.gz | sha256sum --check
tar -xzf tool.tar.gz
```

The `.invalid` domain and `EXPECTED_SHA256` variable are illustrative placeholders. In practice, URLs must come from official sources and checksums must be obtained/verified over an independent trusted channel. If the checksum is downloaded concurrently from the same compromised source, the match is insufficient to verify the publisher.

## 9. Reducing Sources of Non-Determinism and Non-Reproducibility

Even when all versions are pinned, builds can still vary due to implicit inputs:

- Current timestamps embedded in binaries or archives.
- Differences in file ordering, locale, timezone, or encoding.
- Random seeds, absolute workspace paths, or runner hostnames.
- Build scripts calling network services for runtime data.
- Compilers/plugins self-updating or downloading components during the build.
- Caches containing results from other runs or different trust domains.
- Unrecorded environment variables and build flags.
- Uncontrolled changes to runner images or kernels.

To improve reproducibility:

- Normalize locale, timezone, and environment variables affecting output.
- Use `SOURCE_DATE_EPOCH` or equivalent mechanisms if supported by tools.
- Fix random seeds where the build process permits.
- Separate dependency resolution from building and save the input manifest.
- Restrict network access during the build step after dependencies are fetched.
- Only use caches partitioned by trust domain with keys containing complete inputs.
- Record runner image/version, toolchain, build flags, and configuration.
- Compare digests across independent builds when strict reproducibility is required.

Not every project can achieve bit-for-bit reproducible builds immediately. Until it is achieved, still record full inputs, verify sources, pin versions, and generate provenance to explain differences.

## 10. Example Workflow Combining Pinned Actions, Toolchain, and Base Image

The example below illustrates a workflow that checks and builds an image. Checkout/build actions are pinned by full SHA placeholders; the base image is pinned by digest in the Dockerfile. Replace placeholders with verified values before applying.

```yaml
name: verified-build

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout event commit
        uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - name: Set up pinned Node.js
        uses: actions/setup-node@<40_HEX_COMMIT_SHA>
        with:
          node-version-file: .nvmrc
          cache: npm

      - name: Install locked dependencies
        run: npm ci

      - name: Test
        run: npm test

      - name: Build container image
        run: docker build --pull --tag local/app:${{ github.sha }} .

      - name: Record build inputs
        run: |
          node --version
          npm --version
          docker version
          git rev-parse HEAD
```

Key points to understand:

1. `actions/checkout` and `actions/setup-node` must be pinned to reviewed SHAs. Placeholder SHAs are not usable directly.
2. `.nvmrc` must contain an exact Node version, not `node`, `lts/*`, or a version range. Pin or record the package manager version if it affects outputs.
3. `npm ci` installs from `package-lock.json`; the pipeline should review lockfiles and verify integrity.
4. `runs-on: ubuntu-24.04` fixes the OS major/minor image label, but hosted runner images still receive updates. Record the actual image version in logs; if strict reproducibility is required, use organization-managed runner images with immutable digests/versions and a dedicated update process.
5. The Dockerfile needs all `FROM` instructions pinned by digest. `docker build --pull` does not make a digest mutable; the digest still identifies specific content.
6. `docker version`, toolchain versions, and source SHA are recorded to aid correlation. In real systems, store them with artifact metadata/provenance and the final image digest.
7. The example does not yet generate signatures or attestations. The release step needs to add provenance generation and verification per organizational policy.

## 11. Safe Pin Update Process

Pinning does not mean keeping one version forever. Old versions can contain CVEs, reach end-of-life, or be yanked. Scheduled and emergency update processes are needed:

1. Monitor advisories for actions, compilers, images, packages, OS repositories, and publishers.
2. Identify where affected versions/digests are used via inventory and SBOM.
3. Inspect the new release: owner, distribution source, changelog, signature, provenance, and dependencies.
4. Update pins/lockfiles in a dedicated pull request; review all permission or script changes.
5. Run tests, SAST/SCA, license checks, image scans, and build verification.
6. Compare digest/provenance against policy; approve before merging new pins into protected branches.
7. Revoke or block old versions when compromise evidence exists; re-evaluate artifacts built with those versions.
8. Record approver, timestamp, justification, and verification evidence.

For high-privilege components such as deploy actions, CI plugins, or signing tools, require deeper review and maintain a dedicated allowlist. Tools like Dependabot can propose updates, but new pins should not be auto-accepted without verifying source and permissions.

## 12. Linking Pins with Provenance, SBOM, and Security Gates

An auditable build must record not only the source commit but also tool and environment inputs. Metadata/provenance should include:

- Source repository, ref, and commit SHA.
- Workflow file/revision, run ID, and builder identity.
- Action/reusable workflow commit SHAs.
- Runner OS/image version, architecture, and runner group.
- Container base image digest and platform.
- Compiler, SDK, package manager, and tool versions.
- Lockfile hash, registry, and dependencies/SBOM.
- OS package snapshot or image digest.
- External scripts/binaries along with checksums/signatures.
- Build flags, environment, and non-default inputs.
- Artifact digest, signature/attestation, and security gate results.

Security gates can reject builds if actions are not SHA-pinned, images lack digests, lockfiles are not in frozen mode, external binaries lack checksums/signatures, registries are outside the allowlist, or provenance omits required inputs. Gates must also verify that the final artifact is the exact one scanned and tested.

An SBOM describes what components are inside a product, while provenance describes how the product was created. The two forms of evidence complement each other: the SBOM helps locate affected packages; provenance helps identify the builder, workflow, and inputs that produced that artifact.

## 13. Build Input Review Checklist

- **Actions:** Are actions/reusable workflows pinned to full SHAs and source owners verified?
- **Tools:** Do compilers, SDKs, package managers, and plugins have exact versions, download sources, and checksums/signatures?
- **Images:** Are all base images, service containers, and scanner images pinned by digest?
- **Dependencies:** Are lockfiles complete, installation modes frozen/locked, and integrity verification enabled?
- **OS packages:** Are repositories/snapshots and package versions reproducible?
- **External scripts:** Are URLs fixed-version, with checksums/signatures verified before execution?
- **Git sources:** Do secondary repositories/submodules use commit SHAs and approved owners?
- **Runner:** Are actual image version/architecture recorded; can the runner be recreated and updated in a controlled way?
- **Mutable inputs:** Are there any uncontrolled `latest`, branch, mutable tag, version range, or runtime API inputs?
- **Cache:** Are namespaces and keys bound to complete inputs and trust domains?
- **Reproducibility:** Are timestamps, locale, timezone, random seeds, and network inputs controlled?
- **Provenance:** Are tools, images, dependencies, source, and artifact digests linked in build evidence?
- **Updates:** Is someone responsible for tracking advisories and updating pins on time?

An input with an unidentified origin or unverifiable integrity must be blocked from release builds. Exceptions must have an owner, justification, scope, compensating controls, and review expiration date.

## Conclusion

Pinning tools, base images, and inputs ensures every build uses the same set of reviewed components. Use commit SHAs for actions and Git sources, digests for images, lockfiles for dependencies, checksums/signatures for binaries, and snapshots for OS repositories. Combine inventory, provenance, SBOM, security gates, and a controlled update process to preserve reproducibility while addressing new vulnerabilities promptly. A build is only verifiable when the organization knows both the source and every input that participated in creating the artifact.
