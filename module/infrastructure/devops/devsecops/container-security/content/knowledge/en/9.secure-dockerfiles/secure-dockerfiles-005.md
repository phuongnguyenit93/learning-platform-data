# Verifying Packages or Files Downloaded During Build

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Building end-to-end container security across build, distribution, and workload execution: image design, vulnerability scanning, SBOM, registry protection, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Secure Dockerfiles.  
> **Topic:** Protecting the software supply chain at the moment **packages, binaries, archives, dependencies, or source code are fetched to build an image**.  
> **Principle:** Never treat “downloaded over HTTPS” or “build succeeded” as proof that content has been verified.

## 1. Scenario: A Single Download Command Can Alter the Entire Image

A team builds an image for `billing-api`. The Dockerfile contains:

```dockerfile
FROM debian:bookworm-slim AS builder

RUN apt-get update \
    && apt-get install -y ca-certificates curl

RUN curl -fsSL https://downloads.example.invalid/vendor/tool/latest/tool.tar.gz \
    -o /tmp/tool.tar.gz \
    && tar -xzf /tmp/tool.tar.gz -C /opt/vendor
```

Every CI run reports **build successful**. Yet nobody knows whether today's `tool.tar.gz` matches last week's; the image may have been built from altered contents on the server. Security also lacks checksum origin, signatures, archive file listings, or post-extraction execute permissions.

The problem is not `curl` or HTTPS being inherently insecure. The problem is that **bytes entering the image lack an explicit content identity and verifiable trust evidence**.

From this scenario, distinguish five questions:

1. **Integrity:** do downloaded bytes match an approved value?
2. **Authenticity:** who published or signed those bytes, and how is the trusted key verified?
3. **Version identity:** which exact release, package version, commit, or digest did the build retrieve?
4. **Provenance:** from which source, builder, and workflow was the artifact created?
5. **Safety/fitness:** does the artifact contain malware, CVEs, unacceptable licenses, unexpected logic, or broad file permissions?

**Checksums do not replace signatures, signatures do not replace vulnerability scans, and scans do not replace functional testing.** This lesson focuses on combining evidence rather than trusting a single indicator.

### Learning Objectives

After this lesson, learners can:

- Categorize download sources entering Docker builds: OS package repositories, language package registries, HTTP archives, Git, and external images.
- Distinguish HTTPS, SHA-256, digital signatures, trusted repository metadata, and build provenance.
- Explain risks of mutable URLs, mutable tags, dependency confusion, compromised publishers/keys, build caches, and time-of-check/time-of-use.
- Apply `sha256sum -c` or `ADD --checksum` accurately and interpret checksum mismatch errors.
- Understand trust models of APT, RPM/DNF, and APK; avoid disabling package signature verification.
- Use lockfiles and hash verification for npm, pip, and Go aligned with each ecosystem's model.
- Restrict credentials when fetching private artifacts via BuildKit secret mounts and runner permissions.
- Structure multi-stage builds so download/verification tools are excluded from the final runtime image.
- Design CI workflows spanning fetch, verification, scanning, SBOM, attestation, signing, and digest deployment.
- Investigate replaced artifacts or checksum/signature mismatches without “fixing” errors by blindly accepting new hashes.

## 2. What to Verify, Where, and Before Doing What?

An image commonly aggregates data from multiple origins:

```mermaid
flowchart TB
    SOURCE["Source repo / Dockerfile"]
    BASE["Base image by tag or digest"]
    OS["OS package repositories"]
    LANG["npm, PyPI, Go modules..."]
    FILE["HTTP(S) binary / tar archive"]
    GIT["Git repository / submodule"]
    BUILD["Container builder / CI job"]
    VERIFY["Check integrity + authenticity + policy"]
    FINAL["Final runtime image"]
    CHECK["SBOM + vulnerability scan + functional tests"]
    REG["Registry + provenance/signature + deploy"]
    SOURCE --> BUILD
    BASE --> BUILD
    OS --> VERIFY
    LANG --> VERIFY
    FILE --> VERIFY
    GIT --> VERIFY
    VERIFY --> BUILD
    BUILD --> FINAL --> CHECK --> REG
```

This diagram shows **trust boundaries to evaluate**, not an assertion that every tool verifies in this exact order. For example, APT verifies repository metadata and packages during installation, whereas `sha256sum` checks are typically an explicit Dockerfile step.

### 2.1. Minimum Control Points

| Source | Target to Identify | Appropriate Evidence |
|---|---|---|
| Base image | Which artifact was chosen? | Approved registry/repository, image digest, signature/provenance when required |
| OS package | Which repo and version provided the package? | Signed repository metadata/package signature per ecosystem, keyring trust, version/snapshot |
| HTTP(S) archive/binary | Do bytes match the approved release? | Pinned SHA-256, detached signature, and publisher trust when available |
| Git source | Which commit/tag/repository? | Full commit ID, signed commit/tag per policy, repository provenance |
| npm dependency | Which tarball, from which registry? | Lockfile/integrity, registry policy, lifecycle script review |
| Python wheel/sdist | Which distribution file? | Exact version + hash in lockfile/requirements, trusted index |
| Go module | Which module version and content? | `go.sum`, Go checksum database where applicable, private module controls |
| External image/stage | Which image supplied the binary? | Pinned digest, SBOM, signature/provenance, and image scan |

### 2.2. Build Only from Owned Inputs

A control inventory should record: upstream/publisher, version, expected hash or commit, URL/mirror, owner, approval date, update conditions, license, CVE handling, and rollback procedure. If a dependency lacks an identifiable owner, investigate before making it a production component.

## 3. Four Terms Commonly Conflated

### 3.1. HTTPS/TLS: Protects the Transport Channel

HTTPS authenticates the endpoint against the client's CA/trust store and encrypts bytes in transit. That is vital, yet **does not prove the server is serving the exact artifact approved by your team**.

If a repository or publisher account is compromised, HTTPS delivers malicious files cleanly over completely valid TLS.

### 3.2. Hashes: Identify Exact Bytes

SHA-256 produces a digest from content. Comparing downloaded bytes against a trusted stored digest provides strong detection of **content alteration**.

Yet SHA-256 cannot answer “who authored this file?” If an adversary alters both the file **and** checksum from an unverified single source, the match will still PASS.

### 3.3. Digital Signatures: Verify the Signer Under Trust Policy

Digital signatures bind content to a signing key. Verification is meaningful when:

- The public key/certificate provenance is verified.
- The fingerprint, identity, or publisher policy is approved.
- The signed content matches the consumed data.
- Algorithms, expiry/revocation, key rotation, and timestamps/transparency (if needed) are evaluated.

A valid signature proves the artifact was signed by a trusted key, **not that the program lacks security vulnerabilities**.

### 3.4. Provenance/Attestation: Who Built It, From Where, With What?

Build provenance describes builder, source revision, build parameters, dependencies, and artifact digest. Signed attestations verify claims against trust policy. They do not guarantee clean source or uncompromised builds if the builder/identity itself was breached.

| Control | Question It Can Answer | Does Not Prove on Its Own |
|---|---|---|
| HTTPS | Was the channel to the endpoint authenticated/encrypted? | Content wasn't altered by the publisher |
| Pinned SHA-256 | Do downloaded bytes match the approved hash? | Author identity, zero CVEs |
| Signature | Was data signed by a trusted key/identity? | Non-malicious code, sound logic |
| SBOM | Which components did the tool detect? | Zero missed binaries, zero vulnerabilities |
| Vulnerability scan | Are known findings present per scanner DB? | Absolute safety or exploitability |
| Provenance | Was the artifact produced by an attested workflow? | Clean inputs, invulnerable builder |
| Functional/security tests | Did the app pass the tested cases? | Absence of all dangerous behaviors |

**Practical conclusion:** use every piece of evidence strictly within the scope it actually proves.

## 4. Trust Chain: Avoid Verifying Checksums from the Compromised Source Itself

Suppose CI executes:

```bash
curl -fsSLo tool.tar.gz https://downloads.example.invalid/release/tool.tar.gz
curl -fsSLo SHA256SUMS https://downloads.example.invalid/release/SHA256SUMS
sha256sum -c SHA256SUMS
```

This is meaningful only if the checksum file is **independently trusted**. If upstream or a CDN is compromised to alter both files, an attacker swaps the binary and updates the hash accordingly.

### 4.1. Simple Threat Model

```mermaid
flowchart TD
    PUB["Publisher / build artifact"]
    FILE["Binary / archive"]
    HASH["Expected hash / signature"]
    TRUST["Approved trust root<br/>key, policy, reviewed lockfile"]
    CI["CI build"]
    VERIFY{"Verification PASS?"}
    USE["Allow into image"]
    BLOCK["Halt build + investigate"]
    PUB --> FILE --> CI
    HASH --> VERIFY
    TRUST --> VERIFY
    CI --> VERIFY
    VERIFY -->|"Yes"| USE
    VERIFY -->|"No"| BLOCK
```

If `HASH` is fetched from the same untrusted source and auto-accepted, the `TRUST` branch is bypassed.

### 4.2. Stronger Sources for Expected Values

- Digests recorded in dependency manifests/lockfiles under code review and change control.
- Checksums verified via the publisher's release signature.
- Public keys or certificate identities verified during vendor onboarding.
- Artifacts/digests cached in immutable or audited internal repositories.
- Allowlists approved by security/platform teams.
- Release metadata carrying verified provenance and signatures.

### 4.3. TOFU and Key Rotation

**Trust on First Use (TOFU)** trusts a key/hash on initial observation and detects later shifts. Useful in limited workflows, it is weak if the first observation is exposed to attack.

When vendors rotate keys, verify notices/new keys over trusted channels. Never auto-import new fingerprints just because verification returned `NO_PUBKEY` or equivalent.

## 5. Same Version Name Does Not Guarantee Identical Content

Three drifting examples:

- `https://vendor.example.invalid/releases/latest/tool.tar.gz`: URL can serve newer files.
- Git branch `main` or tag `v2.4.0`: refs can shift absent immutability policies and access controls.
- Docker image tag `team/api:stable`: registry tags can be updated to new digests.

Distinguish:

| Identifier | Strength | Limitation |
|---|---|---|
| Human-readable version `2.4.0` | Easy discussion/release notes | Does not bind bytes |
| Archive SHA-256 | Binds exact archive bytes | Does not prove author alone |
| Git commit ID | Pinpoints commit object in Git | Trust depends on repo/signature/process |
| Image digest | Pinpoints image artifact | Does not authenticate publisher or patch status |
| Signature/attestation | Links bytes/digest to trust identity | Trust root itself can be compromised |

**Useful formula:** *version + digest/commit + publisher trust + test evidence*, never just a clean-looking tag.

## 6. Foundational Technique: Using `sha256sum -c` Properly

On Linux builders with GNU coreutils or equivalent:

```bash
# In CI/staging, assuming tool.tar.gz was downloaded.
sha256sum tool.tar.gz
```

This **computes the observed digest**; it does not prove it matches expectations. To verify, compare against an approved expected hash.

Common checksum manifest format:

```text
<64-hex-sha256-from-approved-source>  tool.tar.gz
```

Two spaces represent standard input formatting accepted by `sha256sum -c` for binary/text files per tool rules. `<...>` is a placeholder, **not a valid checksum**.

```bash
# vendor-tool.sha256 holds the reviewed hash and filename.
sha256sum -c vendor-tool.sha256
```

Success output typically reads:

```text
tool.tar.gz: OK
```

On mismatch, the command exits non-zero with a check failure message. Inside Dockerfile `RUN`, ensure non-zero **fails the build**; never mask failures with `|| true`, `; exit 0`, or unchecked wrappers.

### 6.1. A Workflow Logging Digest Without Verifying It

```bash
# INSUFFICIENT TO AUTHENTICATE PUBLISHER:
curl -fsSLo tool.tar.gz https://downloads.example.invalid/tool.tar.gz
sha256sum tool.tar.gz
```

Printing the digest post-download records what arrived, without confirming organizational authorization. If the source was already tampered with, the log still looks “fine.”

### 6.2. When the Hash Differs from Expectations

Never update the manifest immediately. Record expected/observed hashes, URL, timestamp, response metadata, provenance, and release records; freeze publishing until root cause is verified.

## 7. Dockerfile Example: Downloading an Archive with a Reviewed Hash

A clean practice is **committing the approved checksum into source**; the builder uses it to verify downloads.

Suppose the repo holds:

```text
Dockerfile
checksums/
  vendor-tool-linux-amd64.sha256
```

`checksums/vendor-tool-linux-amd64.sha256` must match format:

```text
<approved-64-character-sha256-hex>  tool.tar.gz
```

Illustrative Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
COPY checksums/vendor-tool-linux-amd64.sha256 ./vendor-tool.sha256

RUN set -eu; \
    curl --fail --show-error --silent --location \
      --proto '=https' --proto-redir '=https' \
      https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
      --output tool.tar.gz; \
    sha256sum -c vendor-tool.sha256
```

**Do not run verbatim:** `example.invalid` URL and placeholder checksum are not real artifacts. This is a verification pattern, not an instruction to download real binaries.

### 7.1. Analyzing Each Security Control

1. `curl --fail` turns HTTP errors into non-zero exits; `--show-error`/`--silent` surfaces failures without progress-bar clutter.
2. `--proto '=https'` and `--proto-redir '=https'` constrain initial and redirect protocols per curl support.
3. Version `2.4.0` aids human tracking, while the fixed checksum binds bytes.
4. The checksum manifest is reviewed alongside source; changing it creates an auditable diff.
5. `set -eu` aborts on failed commands or unset variables per shell semantics.
6. `sha256sum -c` fails on content mismatch with no command masking the exit code.

### 7.2. Remaining Work

This snippet **checks the hash only**. Before unpacking/executing, pipelines still need to:

- Verify checksum origin/publisher and trust chain.
- Inspect archive entries, symlinks/paths/file modes.
- Verify licenses, SBOM, CVEs, and runtime requirements.
- Exclude `curl`, CA package manager, archives, and extra compilers from final stage.
- Test the tool in an appropriate sandbox before copying exact artifacts.

### 7.3. Never Pass Expected Hashes via Unconstrained `ARG`

`ARG EXPECTED_SHA256` works for configuration, yet if any caller can pass arbitrary hashes to “make CI pass,” pinning loses force. Prefer reviewed manifests/lockfiles or CI policies enforcing allowlisted hashes.

## 8. `ADD --checksum`: Alternative for HTTP(S) Sources

On supporting Dockerfile frontends/BuildKit, `ADD` verifies checksums of remote HTTP(S) sources:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

# Placeholder: substitute verified 64-hex-digit SHA-256.
ADD --checksum=sha256:<approved-64-hex> \
    https://downloads.vendor.example.com/releases/2.4.0/tool.tar.gz \
    /tmp/tool.tar.gz
```

Advantage: download and digest check appear in a single instruction without installing `curl` just to fetch.

### 8.1. Remaining Limitations

- Checksums must originate from approved sources.
- SHA-256 does not prove publisher without an independent trust root.
- HTTP URL archives are written as **downloaded files**, not auto-extracted like `ADD` on local tars.
- Tar or binary contents still require inspection before entering runtime.
- Builders/frontends must support the syntax; do not assume identical behavior across all BuildKit versions.
- Files fetched from URLs via `ADD` get default modes per Dockerfile semantics; in non-root images check exact permissions/owners rather than assuming executability.

### 8.2. When to Use `ADD` vs. a Fetch Stage?

| Scenario | Suitable Approach |
|---|---|
| Public artifact with verified SHA-256 digest | `ADD --checksum` can be clean and clear |
| Artifact needing detached signature or deep content inspection | CI fetch/verify or fetch stage with dedicated tools |
| Private artifact requiring credentials | BuildKit secret/SSH mounts or CI identity; never bake tokens into Dockerfile |
| License/SBOM/malware checks needed pre-build | CI fetch/verify exporting approved artifacts |
| Offline/hermetic runtime builds | Maintain pinned internal artifact store; supply via context/internal mirror |

Never pick tooling solely by `COPY`/`ADD`/`curl` name. Trust comes from **inputs, hashes, publishers, and verification**, not the instruction keyword.

## 9. Digital Signatures: How Do They Differ from Comparing SHA-256?

Suppose a vendor ships:

```text
tool.tar.gz
tool.tar.gz.asc
```

`tool.tar.gz.asc` can be a detached OpenPGP signature. If your organization verified the vendor's public key and stored it in a trusted keyring, verify with `gpgv`:

```bash
# In a test environment with an approved vendor keyring:
gpgv --keyring /usr/local/share/keyrings/vendor-approved.gpg \
  tool.tar.gz.asc tool.tar.gz
```

If verification passes, it proves the signature matches a key trusted in the keyring. You must still answer: **how was the key in that keyring verified?**

### 9.1. Root of Trust Sits Outside the Downloaded Files

Never:

1. Download a binary from an untrusted source.
2. Download the public key from the same untrusted page.
3. Verify using that newly fetched key.
4. Conclude the author is independently authenticated.

Confirm fingerprints/publishers via vendor onboarding, trusted vendor notices, PKI, key transparency, or organizationally approved procedures.

### 9.2. How to Resolve `NO_PUBKEY` Errors

If a key is missing, **never fetch and trust the first key found**. Verify fingerprint, owner, expiry, rotation procedure, and repository association before updating the keyring.

If a signature is invalid, stop using the artifact and investigate: tampered file, mismatched signature, legitimate key rotation, or security incident.

### 9.3. Signatures Can Be Valid While Code Remains Vulnerable

Publishers can accidentally ship CVEs or suffer build system compromise. Pair signatures with scans, provenance, tests, and update policies. **Authentication does not equal safety.**

## 10. APT: Package Manager with Its Own Verification Model

On Debian/Ubuntu, APT typically uses **signed repository metadata**, such as `InRelease` or `Release` plus signatures, and hashes inside metadata to validate package files.

Trust chain:

```mermaid
flowchart TB
    KEY["Trusted repository signing key"]
    RELEASE["Signed InRelease / Release metadata"]
    INDEX["Package indexes with linked hashes"]
    DEB[".deb package bytes"]
    APT["APT update/install"]
    KEY -->|"Verifies signature"| RELEASE
    RELEASE --> INDEX --> DEB
    APT --> RELEASE
    APT --> DEB
```

**Important note:** In the standard model, APT verifies **repository metadata signatures**, rather than requiring every individual `.deb` to carry its own signature directly like RPM. Hashes in metadata bind to `.deb` bytes.

### 10.1. Minimal Dockerfile Pattern

```dockerfile
FROM debian:bookworm-slim

RUN set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    rm -rf /var/lib/apt/lists/*
```

Strengths:

- Uses the distro's package manager and repository verification.
- Pairing `apt-get update` and `install` in one `RUN` avoids stale index caches mismatching installs.
- `--no-install-recommends` trims unneeded extra packages.
- Cleans package lists within the same layer.

This example is **not a complete image** and does not claim `bookworm-slim` is current at run time. Production requires pinning base digests, checking maintenance schedules, and regular rebuilds.

### 10.2. Strictly Avoid Disabling Authentication to “Fix Builds”

Red flags in reviews:

- `--allow-unauthenticated`.
- APT configs permitting unsigned repositories.
- Ignoring invalid signature warnings.
- Importing arbitrary GPG keys without verifying fingerprints.
- Letting all repositories trust one overly broad key.

If a vendor key expired or repo metadata broke, verify key rotation notices, check system clock, network/proxies, and repository policy—never disable verification.

### 10.3. Scoped Keys via `signed-by`

For third-party APT repos, use Deb822 `.sources` referencing a dedicated keyring:

```text
Types: deb
URIs: https://packages.vendor.example.invalid/debian
Suites: stable
Components: main
Signed-By: /usr/share/keyrings/vendor-approved.gpg
```

Illustrative config only. The keyring file must hold the exact key, **fingerprint-verified prior to installation**. `Signed-By` binds that repository source to its specific key rather than placing vendor keys in global trust needlessly.

Do not copy legacy patterns like `curl ... | apt-key add -` or `trusted=yes` just to silence warnings.

### 10.4. Pinning Package Versions May Not Remain Reproducible Long-Term

`apt-get install package=1.2.3-1` specifies a desired version, yet packages can be pruned from repos or repo metadata can change over time. Long-term reproducibility may require:

- Verified internal repository snapshots/mirrors.
- Fixed base digest.
- Package version and architecture.
- Valid signed metadata/keys.
- Release manifest recording exact inputs.

Do not confuse version pinning with byte-for-byte reproducibility across the whole Docker build.

## 11. RPM/DNF and APK: Follow Each Ecosystem's Trust Model

Never replace a package manager's native verification with ad-hoc hash scripts without understanding its ecosystem.

### 11.1. RPM/DNF

On RPM-family distros, repo/package policies commonly use GPG signatures and options like `gpgcheck=1`; repository metadata checks depend on tooling and config, such as `repo_gpgcheck=1` on supporting repos.

```text
# Example repo attributes to verify on RPM-family systems.
gpgcheck=1
repo_gpgcheck=1
gpgkey=https://packages.vendor.example.invalid/keys/repo-signing-key
```

**Do not copy verbatim:** URL is illustrative. Even when `gpgkey` uses HTTPS, verify the key's fingerprint and bind it to the right repository.

`rpm --checksig` inspects package signatures/digests in compatible environments, though interpreting `NOKEY`, valid signatures, or digest-only varies by version and trust database. Never treat “digest OK, signature NOKEY” as publisher authentication.

### 11.2. Alpine APK

APK relies on repository metadata and signature verification against trusted keys per Alpine/tooling version. Ensure:

- Only approved repositories are configured.
- Trusted keys and config sources are verified.
- Verification is never disabled and arbitrary mirrors are disallowed.
- Version controls and update schedules exist.
- Final images are scanned and checked for library/runtime compatibility.

Package install example:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
```

Syntax sample only; does not assert `3.21` remains supported at runtime. Do not pick Alpine merely for small size if the app needs glibc or native addons incompatible with musl.

### 11.3. General Package Manager Principles

| Dimension | What to Verify |
|---|---|
| Repository | Approved URL/mirror and publisher |
| Trust root | Keyrings/fingerprints, key update permissions |
| Metadata | Signatures/hashes checked by package manager |
| Package | Version, architecture, digest/signature per ecosystem |
| Pinning | Versions/snapshots/locks or release manifests |
| Builder | Signature verification never disabled |
| Runtime | Package manager excluded from final image if unneeded |
| Inventory | SBOM, scans, and update/rollback sources |

## 12. npm: What Are Lockfiles and `integrity`?

With npm, `package-lock.json` pins resolved versions/trees and records `integrity` (Subresource Integrity hashes) for package tarballs.

CI/build example:

```dockerfile
FROM node:22-bookworm-slim AS deps
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev
```

`npm ci` enforces alignment with `package.json` and avoids rewriting lockfiles like `npm install` does during updates. It improves build consistency, yet **does not prove package publishers are trustworthy**.

### 12.1. What Lockfiles Provide

- Exact resolved dependency tree.
- Binding package tarballs to integrity hashes when present.
- Reduced drift from semver ranges.
- Reviewable diffs when developers update packages.

### 12.2. What Lockfiles Do Not Guarantee

- Whether the package was registered by the expected owner.
- Whether maintainer accounts or registries were compromised.
- Whether lifecycle scripts execute arbitrary code during build.
- Whether packages contain CVEs or unwanted behavior.
- Whether install scripts pull extra remote payloads at install time.

### 12.3. Lifecycle Scripts and Dependency Confusion

npm packages can execute scripts during installation per npm design. With low-trust sources, this creates code execution risk **inside the builder**, where networks, caches, or secrets may exist.

Consider `npm ci --ignore-scripts` where compatible with apps and packages. Never enable blindly, as native addons or legitimate build scripts may break; test carefully and restrict install-stage privileges/network.

Also audit internal package names, scopes, and registry mappings to mitigate **dependency confusion** when public packages collide with private names.

## 13. Python pip: Requiring Hashes per Distribution

With pip, `--require-hashes` enforces that installed packages match recorded hashes.

Illustrative requirements file:

```text
# Structural template only; substitute real versions and hashes.
example-lib==1.2.3 \
    --hash=sha256:<approved-wheel-sha256>
```

Command:

```bash
python -m pip install --require-hashes -r requirements.txt
```

### 13.1. Conditions for Meaningful Hash Enforcement

- Packages must be pinned to exact versions.
- **Every package in the resolved dependency graph** (including transitive dependencies) must have valid hashes per pip rules.
- Multiple hashes may be needed for platform/architecture-specific wheels/sdists.
- Requirements/lockfile sources must be reviewed.
- Repositories/indexes and credentials require separate trust policies.

Never hash a single top-level dependency and assume the entire dependency tree is locked.

### 13.2. Wheels vs. Source Distributions

When pip builds from `sdist`, build backends execute code to compile wheels, raising builder supply-chain risk. Use `--only-binary=:all:` when **all dependencies offer matching wheels**, without assuming every project qualifies.

Conditional example:

```bash
python -m pip install --require-hashes --only-binary=:all: \
  -r requirements.txt
```

Test on exact target architecture and Python version. If wheels are missing, never pivot to unverified URLs/repositories just to “get a green build.”

### 13.3. Private Indexes and Dependency Confusion

If using `--extra-index-url` or multiple indexes, understand pip's candidate selection and the risk of public packages shadowing internal names. Prefer scoped internal proxies/mirrors or strict index routing rather than letting internal names resolve accidentally from public indexes.

## 14. Go Modules: `go.sum` and the Checksum Database

Go modules record versions and content checksums in `go.mod` and `go.sum`. By default, Go uses the public checksum database to cross-verify module downloads in a publicly auditable ecosystem.

```bash
# Inside a Go builder with reviewed source and go.mod/go.sum:
go mod download
go mod verify
```

`go mod verify` checks downloaded modules in the cache against recorded checksums per Go tooling. It does not prove source modules lack malicious code or compromised upstream maintainers.

### 14.1. Private Modules

Variables like `GOPRIVATE`, `GONOSUMDB`, and `GONOPROXY` govern internal modules. When bypassing the public checksum database for private modules, rely on alternate controls: Git commits/provenance, repository ACLs, internal proxies/caches, and dependency reviews.

Never set `GOSUMDB=off` globally to silence checksum errors; that strips an important verification layer and requires explicit exception review.

### 14.2. Why `go.sum` Still Requires Review

- Developers can bump module versions/hashes.
- Transitive dependencies can be introduced indirectly.
- Module repositories or release processes can be compromised.
- Code generators or toolchains can introduce new build inputs.

Hash mismatches must trigger investigation—never delete `go.sum` and re-fetch fresh hashes.

## 15. Git: Commit Pinning vs. Signer Verification

A build fetching source directly:

```dockerfile
# Unpinned template: repository can move default branch.
ADD https://git.example.invalid/team/crypto-helper.git /src/crypto-helper/
```

Risk: the default branch shifts, changing source without changing the Dockerfile.

### 15.1. Full Commits and Signed Releases

A stronger choice pins a reviewed Git commit ID and, where release policy requires, verifies signed commits or tags against approved keys/identities.

- **Commit ID:** identifies exact commit state and history in Git's object model.
- **Signed commit/tag:** authenticates the signer against a trust root; verify signing keys/certs.
- **Repository access:** restricts who can move refs, though does not replace signatures.
- **Dependency review:** source still requires scanning and testing.

### 15.2. `ADD --checksum` with Git

Supporting Dockerfile frontends accept `ADD --checksum` on Git sources to pin commits (distinct from `sha256:...` for HTTP). Verify your active frontend's syntax/version. Use **full commit IDs** and Git source policies rather than default branches or unpinned tags.

Structural illustration:

```dockerfile
# Template only; substitute real commit ID and verify frontend/policy.
ADD --checksum=<approved-full-git-commit> \
    https://git.example.invalid/team/crypto-helper.git#v2.4.0 \
    /src/crypto-helper/
```

When verifying signatures or handling complex private repos, checking out and verifying in CI before `COPY`ing reviewed sources into the builder is often easier to audit.

### 15.3. Do Not Keep `.git` at Runtime Just to Know Versions

Runtime images should hold only required artifacts and release metadata. Store commit SHAs in provenance/OCI labels instead of copying full Git history and private remotes unless functionally mandatory.

## 16. Dependency Confusion and Typosquatting: Checksums Do Not Solve Everything

If an internal package named `payment-utils` is imported, yet the package manager resolves a public namesake instead, you can **pin the wrong package's hash with total precision**.

Mitigations:

- Scopes/namespaces for internal packages.
- Explicitly routed registries/indexes.
- Allowlisted private mirrors/proxies.
- Publisher and package ownership verification.
- Reviewing lockfiles alongside manifests.
- Restricting risky install scripts per policy.
- Logging registry sources and resolved URLs in build evidence where supported.

### 16.1. Typosquatting

A name close to a popular package may belong to an unrelated publisher. A hash confirms exact bytes of that wrong package, not that you picked the right package.

Review package names, repositories, maintainers/publishers, and dependency diffs—never just CVE counts.

## 17. Build Cache: Can Serve Stale Bytes or Hurt Reproducibility

BuildKit and builders cache steps and inputs. Remote sources can change while the Dockerfile stays static; cache reuse depends on builder/source settings.

**Never assume:**

- Every `RUN curl ...` always pulls a fresh file.
- Every `ADD URL` always receives the newest version.
- An uncached build guarantees safe contents.
- A cache hit guarantees the artifact still satisfies current trust policies.

### 17.1. Why `--no-cache` Does Not Fix the Supply Chain

Disabling cache forces fresh downloads, yet without pinned hashes you may silently pull **altered** artifacts. Pin checksums/commits, verify trust, and scan/test final digests.

### 17.2. Shared Caches and Compromised Builders

Caches shared across projects/runners expand trust boundaries. Enforce:

- Partitioning caches by trust level.
- Keeping secrets out of cache layers.
- Governing cache push/pull permissions.
- Reviewing remote cache imports.
- Running builds on isolated runners.
- Never treating unverified caches as organization-approved artifacts.

### 17.3. Two Types of Reproducibility

- **Input determinism:** every package/archive/commit/base digest is pinned.
- **Byte-for-byte reproducibility:** identical inputs and environment yield byte-identical outputs.

Input determinism is foundational; byte-for-byte reproducibility further requires governing compilers, timestamps, environments, filesystem ordering, and package snapshots.

## 18. Multi-Stage: Separating Download/Verify Tools from Runtime Images

Useful pattern:

```mermaid
flowchart LR
    PIN["Lockfile/checksum/release manifest"]
    FETCH["Fetch stage: curl / package manager"]
    VALID["Verify: checksum/signature, archive inventory"]
    BUILD["Build/test stage"]
    FINAL["Final runtime image: binaries/deps only"]
    SCAN["SBOM + scan + test final digest"]
    PIN --> FETCH --> VALID --> BUILD --> FINAL --> SCAN
```

Instructional Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates curl tar \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
COPY checksums/vendor-tool.sha256 ./tool.sha256
RUN set -eu; \
    curl -fsSL --proto '=https' --proto-redir '=https' \
      https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
      -o tool.tar.gz; \
    sha256sum -c tool.sha256; \
    mkdir -p /opt/vendor; \
    tar -xzf tool.tar.gz -C /opt/vendor

FROM gcr.io/distroless/static-debian12:nonroot AS runtime

# Assumes archive was inspected and contains /opt/vendor/bin/tool.
COPY --from=fetch --chown=65532:65532 \
     /opt/vendor/bin/tool /usr/local/bin/tool

USER 65532:65532
ENTRYPOINT ["/usr/local/bin/tool"]
```

**Do not run verbatim:** URL and checksum are placeholders, and archive layout `bin/tool` is assumed; verify paths, architecture, dynamic libraries, execute modes, and safe unpacking.

### 18.1. Advantages

- `curl`, `apt`, `tar`, and fetch-stage package metadata stay out of final.
- Only the needed executable copies into runtime.
- Hashes are verified before unpacking/copying into final.
- Runtime runs non-root on a minimal base.

### 18.2. Limitations

- Multi-stage does not replace publisher verification via checksums.
- Even hash-verified archives can hold unsafe content if a wrong digest was approved or the publisher was breached.
- Binaries may need runtime shared libraries copied or provided by a matching base.
- Unpacking tars with malicious paths/symlinks must be protected; `sha256sum` does not validate path safety.
- Fetch tools can remain in builder caches/intermediate stages; govern builder security and retention.

## 19. Archive Verification: Passing Checksums Does Not Mean Safe Unpacking

Archives contain internal files. Risks include:

- Unexpected entry paths, `..`, absolute paths, or symlinks.
- Executables unrelated to functionality.
- Improper file modes/owners.
- Hidden files, credentials, or sensitive configs.
- Archive bombs or abnormally large uncompressed payloads.
- Dependencies/embedded binaries with CVEs.

### 19.1. Inventory Archives Before Unpacking

In a lab environment on an integrity-verified archive:

```bash
tar -tf tool.tar.gz
```

Review entry paths and types. To inspect metadata:

```bash
tar -tvf tool.tar.gz
```

**Never unpack untrusted archives as root in production.** Use least-privilege sandboxes, filesystem quotas, and path/symlink inspection first. Extractors differ in safety checks; never assume an archive is harmless based on `.tar.gz`.

### 19.2. TOCTOU: Verifying Then Re-Downloading Is Wrong

A pipeline that verifies `tool.tar.gz`, deletes it, and re-fetches the same URL to unpack **is no longer consuming the verified bytes** if the URL is mutable.

Always **verify the exact file that gets consumed**. If unpacking/copying occurs in a subsequent step, ensure nothing alters or re-fetches the artifact in between.

### 19.3. File Permissions

After unpacking, inspect executable bits and write permissions. Run binaries as non-root UIDs where appropriate; never fix permission errors with `chmod -R 777`.

## 20. BuildKit Secrets: Authenticating Private Sources Without Baking Tokens into Images

Private package repositories require credentials. Dangerous approach:

```dockerfile
# DO NOT USE: tokens can leak in image/build metadata or logs.
ARG PRIVATE_TOKEN
RUN curl "https://user:$PRIVATE_TOKEN@packages.example.invalid/tool" \
    -o /tmp/tool
```

Risk: credentials can surface in command lines, logs, history, caches, or artifacts depending on builder/script behavior.

### 20.1. Secret Mounts

BuildKit provides `RUN --mount=type=secret`:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

# fetch-private-artifact is an organization-vetted placeholder tool.
RUN --mount=type=secret,id=repo_token,required=true \
    /usr/local/bin/fetch-private-artifact
```

Secrets can be passed via CI/CLI mechanisms scoped to the needed step. Test scripts to confirm they:

- Never print tokens to stdout/stderr.
- Never write tokens to output files/layers.
- Never transfer secrets into the final stage.
- Never hold push/admin rights when download-only suffices.
- Expire rapidly.
- Still verify artifact digests/signatures post-fetch.

### 20.2. SSH Mounts for Private Git

BuildKit offers SSH mounts for SSH-agent workflows. This avoids copying private SSH keys into images, yet still requires checking host keys/trust, repository permissions, agent forwarding, and fetched code. Authenticating to Git servers does not replace commit pinning.

### 20.3. When Secrets Leak into Layers

Deleting in a subsequent layer does not scrub bytes from earlier layers. Assess registry/cache/log exposure, revoke/rotate credentials, rebuild cleanly from trusted inputs, and inspect the new artifact.

## 21. Never Pipe Internet Scripts Directly into Shells

Concerning pattern:

```dockerfile
# NOT RECOMMENDED: downloads and executes unreviewed script immediately.
RUN curl -fsSL https://install.example.invalid/setup.sh | sh
```

Problems:

- No version/digest.
- Script can change over time.
- Executes immediately with the build step's privileges, often builder root.
- Script can invoke subcommands, add repo keys, fetch more artifacts, or read secrets.
- Stream/download failures may be masked by shell pipe behavior.
- Hard to reproduce and audit.

### 21.1. Alternatives

- Use package managers with signed metadata from approved repositories.
- Download the **script file** to a temp location, verify hash/signature/publisher, and review contents before running.
- Pin script versions and all secondary dependencies.
- Execute in isolated builders with minimal network/credentials.
- Copy verified outputs to the final stage.

Never add `curl -k`, `wget --no-check-certificate`, `GIT_SSL_NO_VERIFY=1`, or equivalents to bypass TLS errors without investigating the trust chain.

## 22. Isolating Build Networks and Data Sources

Docker builds can access networks distinct from production containers. **Production Pod `NetworkPolicy` does not automatically govern CI runners/build containers.**

Controls:

- Restrict builder egress to approved registries/mirrors.
- Deny broad Internet access during dependency installs if unneeded.
- Separate runners for untrusted code vs. production releases.
- Use audited private mirrors or artifact repositories.
- Segregate credentials across stages/projects/environments.
- Never mount host Docker sockets into untrusted build jobs arbitrarily.
- Use offline/no-network phases to verify builds do not pull undisclosed external inputs where feasible.

### 22.1. When to Use `RUN --network=none`?

BuildKit supports network modes per `RUN` step. Once inputs are fetched/verified, verification or compile steps requiring no network can run isolated:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS verify
COPY checksums/tool.sha256 /tmp/tool.sha256
COPY vendor/tool.tar.gz /tmp/tool.tar.gz

RUN --network=none cd /tmp && sha256sum -c tool.sha256
```

Illustrative snippet requiring real files and valid checksums in context. `--network=none` on one step **does not prove the entire pipeline is hermetic**; earlier steps and other inputs remain governed separately.

### 22.2. Build Runner Privileges

`RUN` executes inside the build container user, yet the builder daemon, caches, networks, mounts, and credentials carry distinct privileges. Untrusted Dockerfiles represent **code execution** inside builders, making runner isolation part of your threat model.

## 23. Changed Package Signing Keys: Treat as a Security Event

Suppose APT reports an unverifiable repository signature or RPM reports a mismatched signing key.

Never:

- Disable `gpgcheck` or APT authentication.
- Accept new keys lacking fingerprint/owner verification.
- Dismiss errors because “the repo uses HTTPS.”
- Swap in unapproved public mirrors.
- Add `--allow-unauthenticated` to turn CI green.

Instead:

1. Record URL/repo, currently trusted key ID/fingerprint, timestamp, and exact error.
2. Check builder clock/time sync.
3. Verify release/key rotation announcements via official channels.
4. Cross-check fingerprints through trusted channels.
5. Review repo/key updates in source/CI with proper approvers.
6. Update scoped keyrings and rebuild.
7. Scan/test final images, preserving incident evidence if compromise is suspected.

Verification failures can stem from valid configuration issues; **do not jump to conclusions of compromise**, nor shrug them off as annoying noise.

## 24. On Checksum Mismatch: Investigation Runbook

```mermaid
flowchart TD
    START["CI verification mismatch"]
    FREEZE["Halt publishing, preserve evidence"]
    INPUT["Record URL, expected/observed hash, artifact, timestamp"]
    CHECK{"Valid release/change?"}
    VERIFY["Verify publisher, signature, provenance, and new release"]
    INCIDENT["Investigate upstream/mirror/CI compromise"]
    UPDATE["Review manifest/hash update"]
    REBUILD["Rebuild from approved inputs"]
    QA["SBOM + CVE scan + tests + deploy digest"]
    START --> FREEZE --> INPUT --> CHECK
    CHECK -->|"Evidence exists"| VERIFY --> UPDATE --> REBUILD --> QA
    CHECK -->|"Unclear / no"| INCIDENT
    INCIDENT -->|"Verify new source"| VERIFY
```

### 24.1. Data to Record

| Attribute | Reason |
|---|---|
| URL, repository, registry, and redirects | Identify actual origin |
| Expected hash and observed hash | Detect which bytes changed |
| Version/tag/commit | Reconcile release |
| Builder ID, image/base digest, time | Reproduce environment |
| CI job ID, source commit, approver | Tie event to changes |
| Signature/publisher trust result | Separate integrity from authenticity |
| Cache/mirror configuration | Locate where altered bytes entered |
| Released image digests | Scope blast radius |
| Used credentials | Assess exposure or abuse risk |
| Decision and owner | Close change-control loop |

### 24.2. Never Purge Evidence Before Understanding the Issue

If CI auto-clears caches, swaps hashes, and continues building, security loses visibility into which artifacts shipped. Per playbook, retain redacted hashes/logs/provenance and quarantine suspicious files where authorized without running them in production.

### 24.3. If a Bad Artifact Was Already Deployed

- Identify final image digests and Pods/Deployments running them.
- Halt rollouts; evaluate rollback based on risk.
- Gather registry/build/signature audits, runtime logs, and network telemetry.
- Assess secret/credential exposure across builder and workloads.
- Rotate impacted credentials where plausible risk exists.
- Rebuild from trusted sources and deploy by digest.
- Tighten dependency approval policies, CI isolation, and alerting.

**Reassigning an image tag** does not update running Pods without a proper rollout; verify live runtime image IDs and deployment status.

## 25. Designing CI: Verify Before Artifacts Enter the Final Image

Recommended pipeline:

1. **Source review:** check Dockerfiles, dependency manifests, lockfiles, and checksum diffs.
2. **Resolve inputs:** pinpoint base digests, package versions, external URLs/Git commits.
3. **Least-privilege fetch:** egress allowlists, no long-lived root credentials.
4. **Verify:** package-manager signatures, checksums, detached signatures/provenance per source.
5. **Inspect:** check archive paths, binary types, package publishers, licenses.
6. **Build:** multi-stage keeping only needed runtime artifacts in final.
7. **SBOM:** inventory components on final image digest.
8. **Scan:** vulnerabilities, secret/config policies, and related findings.
9. **Test:** startup, DNS/TLS, native libs/deps, UID/GID, volumes, probes.
10. **Sign/attest/publish:** sign and attach provenance per trust policy; restrict registry privileges.
11. **Deploy:** reference verified digests, enforce admission/runtime policies.
12. **Monitor/rebuild:** track CVEs, upstream releases, and periodic updates.

### 25.1. Reviewable Input Manifest Template

```yaml
# Input declaration template; not tied to a specific CI tool schema.
artifact:
  name: vendor-tool
  owner: platform-security
  source: https://downloads.example.invalid/releases/2.4.0/tool.tar.gz
  version: "2.4.0"
  sha256: "<approved-64-hex>"
  publisher_identity: "vendor-release-key-approved"
  architecture: linux-amd64
  usage: build-tool-only
  destination_stage: builder
  verification:
    checksum: required
    signature: required-if-available
    archive_review: required
  review:
    approver: "release-owner"
    ticket: "CHANGE-EXAMPLE"
```

Values are **illustrative**, not directly importable into CI. Real policies define schemas, signature verification methods, exception scopes, and evidence retention.

### 25.2. Pipeline Halt Conditions

Fail builds/publishes when:

- Checksums or signatures mismatch.
- New trust keys remain unapproved.
- Sources lie outside allowlists when required by policy.
- Fetched critical dependencies lack pinned versions/digests.
- Archives contain prohibited paths/metadata.
- Secrets are detected in images/layers per policy.
- Critical SBOM/scan/test gates fail.
- Mandatory provenance/signatures fail generation or verification.

Never use `SKIP_VERIFY=true` lacking owner/expiration to push production past gates.

## 26. SBOMs and Vulnerability Scans After Verification

Verification proves **expected bytes arrived**, yet those bytes can still harbor vulnerabilities.

### 26.1. Scan the Final Image, Not Just Downloaded Files

A vendor archive holds multiple binaries and libraries, while Docker builds may copy only a subset. Input and final SBOMs/scans serve complementary goals:

- **Input scan:** identifies risks in artifacts before consumption.
- **Final scan:** confirms which files/packages actually reside in the runtime artifact.
- **Runtime telemetry:** shows which components execute or invoke network/file APIs.

### 26.2. Bind Evidence to Digests

A scan report for `billing-api:latest` is far weaker than one bound to the published image's `sha256:...`. Tags mutate over time.

| Evidence | Bind To |
|---|---|
| Vendor archive checksum | File bytes/version |
| Git signed commit | Commit ID + key/identity |
| OS packages | Repo metadata, version, image digest |
| SBOM | Final image digest |
| Vulnerability report | Final digest + scanner/database timestamp |
| Signature/provenance | Artifact digest, builder/source identity |
| Kubernetes deployment | Running image ID/digest and Pod UID |

### 26.3. Do Not Equate “Zero Findings” with “Zero Issues”

SBOMs/scanners can miss statically linked binaries, manually copied files, or unsupported ecosystems. Combine filesystem/layer inventories, dependency manifests, scans, and tests.

## 27. Base Images and Registries Require Verification Too

This lesson covers packages/files fetched **during builds**, yet `FROM` also pulls images from registries:

```dockerfile
# Tag may change if registry permits.
FROM debian:bookworm-slim
```

Environments needing strict pinning should use approved registry/source digests paired with controlled update workflows.

### 27.1. Pinning Digests Does Not Patch Vulnerabilities

Digests freeze content. When upstream patches a base, old digests still point to old bytes. Maintain rebuild schedules, dependency bumps, scanner alerts, and change approvals.

### 27.2. Image Signatures and Provenance

Registries support signing/attestations via tools/policies like Sigstore/Cosign. Verification configs must specify publisher identity, trust root, and artifact digest. Checking merely that “some signature exists” without verifying **who signed and whether that workflow is permitted** is insufficient.

### 27.3. `COPY --from` External Images

`COPY --from=external-image` pulls binaries from another image into a stage. That source must be digest-pinned and verified like any other dependency, even without explicit `curl`/`ADD` lines.

## 28. Supply-Chain Attack Paths to Understand

### 28.1. Upstream Package Maintainer Compromise

An adversary gains permission to publish a new version under an existing package name. Package managers check hashes accurately **for that malicious package**. Mitigate via publisher identities, release reviews, dependency approvals, and scans/tests.

### 28.2. Compromised Repository Signing Key

An attacker holding a trusted signing key produces metadata/signatures passing current policy. Mitigate by protecting/rotating keys, narrowing trust scope, anomaly detection, transparency/provenance where appropriate, and release reviews.

### 28.3. Dependency Confusion

Builds pull a public package colliding in name with an internal package. Weak lockfiles or registry mappings fetch wrong code. Enforce routing/index policies and ownership checks.

### 28.4. Mutable Git Tags or Tar URLs

Today's build and tomorrow's build fetch the same ref/URL yet receive altered bytes. Digest/commit pinning and artifact retention enable detection and rollback.

### 28.5. Compromised CI Runners/Caches

Runners can alter inputs, forge reports, or steal build secrets. Enforce runner isolation, auditing, and provenance verification from trusted builders rather than trusting hash checks performed inside a compromised runner.

### 28.6. Arbitrary Execution via Package Install Scripts

Even inside `npm ci` or `pip install` from sdists, build/install code executes in the builder. Restrict network, credentials, package sources, and audit lifecycle/build scripts. Never run untrusted PR builds with the same privileges and secrets as protected release pipelines.

## 29. Practice A — From Observed Checksum to Approved Checksum

> **Environment:** staging/lab using harmless learner-created files only. Never fetch/run unknown binaries on production hosts.

Suppose you hold `tool.tar.gz` and a review-protected release manifest. Run:

```bash
sha256sum tool.tar.gz
sha256sum -c vendor-tool.sha256
```

Complete the table:

| Question | Evidence |
|---|---|
| Actual filename and size? | File metadata |
| Observed SHA-256? | `sha256sum tool.tar.gz` |
| Origin of expected SHA-256? | Manifest/approval/signature |
| Do both match? | Exit status of `sha256sum -c` |
| Who approved the hash? | Change/ticket/release owner |
| Was the artifact scanned/tested? | SBOM, vulnerability, and functional evidence |

**Guided answer:** A passing hash proves bytes match the manifest. It is insufficient unless the manifest itself was properly approved/trusted.

## 30. Practice B — Reviewing a Dockerfile Fetching Unpinned Files

Snippet to review:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y curl
RUN curl -fsSL https://downloads.example.invalid/tool/latest/tool \
    -o /usr/local/bin/tool \
    && chmod +x /usr/local/bin/tool
ENTRYPOINT ["/usr/local/bin/tool"]
```

### 30.1. Identify Issues

- Base unpinned by digest where strict environments require it.
- Remote tool uses `latest`.
- No checksum/signature/publisher validation.
- `curl` remains in the runtime image.
- No non-root owner/UID.
- No scan/provenance/tests.
- Missing checks for dynamic dependencies, command behavior, and licenses.
- Unverified whether vendor published it or contents were altered.

### 30.2. Remediation Direction

Use approved checksums, fetch/verify in a dedicated stage, inspect archives/binaries, copy executables to a runtime base, run non-root, and test. Select compatible bases for dynamically linked binaries. Never “fix” issues by adding `--insecure` or disabling signature verification.

## 31. Practice C — Repository Signature Failure

When CI runs `apt-get update` and warns about signatures/keys:

**Hypotheses:**

1. Key expired/rotated legitimately.
2. Builder system clock skewed.
3. Mismatched repo metadata/signature or faulty proxy/cache.
4. Mirror or artifact source unexpectedly replaced.
5. Misconfigured trust key or wrong repository.
6. Repository/CI compromise.

**Workflow:** preserve logs and sources, verify publisher announcements/key fingerprints, inspect builder clocks/mirrors, and review keyring updates. Never enable unsigned repos or bypass signatures.

**Acceptance:** builds resume only after the new trust root or accurate source is verified, reviewed, and tested.

## 32. Practice D — Lockfile Diffs During Dependency Updates

A PR modifies `package-lock.json` or `go.sum` while application code barely changed.

**Investigation questions:**

- Which packages/modules changed versions or integrity checksums?
- Did registries/repositories/publishers change?
- Were new install scripts/build hooks introduced?
- Were new transitive dependencies added?
- Are matching release/vulnerability advisories documented?
- Is there a business justification and change owner?
- Does the build enforce approved mirrors/checksum databases?
- Were new hashes reviewed, or merely auto-regenerated by tooling?

**Lesson:** Lockfile diffs are **security review inputs**, not noise to auto-accept.

## 33. Practice E — Verifying Remote Files in Multi-Stage Builds

Design requirements:

1. Select a stable simulated URL—never `latest`.
2. Store expected digests under source review.
3. Use a fetch stage with TLS verification.
4. Fail the build if `sha256sum -c` errors.
5. Inspect archive contents in an authorized environment.
6. Copy only required executables or runtime data to final.
7. Verify the final image contains no extra curl/compilers/secret files.
8. Generate SBOM, scan, and test the final digest.
9. Record provenance and rollback digests.

No real external URL needs to be hit to learn the workflow; create dummy lab artifacts to verify every validation step.

## 34. Pre-Release Verification Checklist

### Provenance and Versions

- [ ] Every major package/file/Git input has an identified source and owner.
- [ ] Remote files have approved SHA-256 digests or equivalent verification.
- [ ] Digital signatures (when present/required) verified against approved keys/identities.
- [ ] Git sources commit-pinned where reproducibility is needed; no blind reliance on mutable branches/tags.
- [ ] Base/external images meet digest and registry trust policies.
- [ ] Checksums, lockfiles, and repository configs reviewed.
- [ ] No auto-updating hashes on mismatch without upstream verification.

### Package Managers and Build Environment

- [ ] APT/RPM/APK repository signing/trust policies remain enabled.
- [ ] Third-party repository keys have verified fingerprints and tight trust scopes.
- [ ] Package versions and repository snapshots governed appropriately.
- [ ] npm/pip/Go lockfile/hash verifications enabled per ecosystem and reviewed.
- [ ] No insecure TLS flags bypassing errors.
- [ ] Install/build scripts and transitive dependencies evaluated.
- [ ] Builder runners/caches/egress isolated and authorized.
- [ ] No secrets in Dockerfile args, logs, layers, or caches.

### Artifacts and Release

- [ ] Archives checked for paths, symlinks, modes, and contents prior to unpacking.
- [ ] Consumption steps use **exact verified file bytes**, never re-fetching mutable URLs post-verification.
- [ ] Multi-stage builds exclude surplus fetch tools/sources/secrets from final.
- [ ] Final image holds SBOM and vulnerability scan bound to exact digest.
- [ ] Functional tests, TLS, DNS, runtime UID/GID, file permissions, and probes PASS.
- [ ] Provenance/signatures and registry permissions meet policy.
- [ ] Deployments pin digests with rollback readiness.
- [ ] Verification failures halt publishing and create incident/change evidence.
- [ ] Plans exist for dependency/key/trust-root updates and long-term CVE remediation.

## 35. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “HTTPS suffices to prove a file is clean.” | HTTPS protects transport; it does not replace publisher integrity/provenance. |
| “Computing SHA-256 means the file is authenticated.” | Must compare against a trusted expected hash, not just print observed hashes. |
| “Hashes fetched from the same server are independent proof.” | A compromised server can swap both file and hash. |
| “Valid signatures mean zero CVEs.” | Signatures vs. vulnerability/functional testing address different risks. |
| “If the package manager installed it, repo checks aren't needed.” | Package-manager trust relies on configured keys and repos. |
| “APT verifies signatures on every `.deb` like RPM.” | APT typically checks signed repository metadata and metadata-listed package hashes. |
| “Pinning versions guarantees permanent reproducibility.” | Repos/mirrors/tags change; digests/snapshots/retention are needed. |
| “`npm ci` proves packages have trustworthy publishers.” | Lockfiles/integrity bind bytes, not package ownership. |
| “Deleting `go.sum` fixes download errors.” | That discards integrity evidence; investigate mismatches. |
| “`RUN curl` is safer than `ADD URL`.” | Both require verifying source and bytes. |
| “`--no-cache` is guaranteed safer.” | It may fetch unapproved altered bytes. |
| “BuildKit secret mounts protect everything.” | Scripts can still print/copy tokens to output or logs. |
| “Zero CVE findings means a clean artifact.” | Scanners have coverage and advisory limits. |
| “Multi-stage builds authenticate binaries.” | Multi-stage separates tools; it does not verify publishers. |
| “Checksum mismatch is just a minor CI glitch.” | It may indicate legitimate updates or supply-chain incidents requiring verification. |

## 36. Build Download Source Review Report Template

```text
DEPENDENCY-REVIEW-ID:
Workload/service:
Dockerfile path / stage / instruction:
Artifact name / purpose:
Source type: APT / RPM / APK / npm / pip / Go / Git / HTTP(S) / image
Publisher/maintainer:
Repository/index/URL/registry:
Version/ref/tag:
Pinned identity: hash / Git full commit / image digest:
Where expected identity was obtained:
Publisher trust root / key fingerprint:
Signature/provenance verification:
CI runner and network boundary:
Build secret delivery:
Observed hash and verification exit status:
Install/build scripts run:
Archive/binary inspection:
Runtime file paths / owner / mode:
SBOM/scan reference:
Final image digest:
Functional/security tests:
Update approver and expiration:
Rollback:
Disposition: APPROVED / REJECTED / INVESTIGATE
```

**Never include private keys, access tokens, passwords, MFA secrets, or customer data** in reports. Store raw evidence in ACL-protected, retention-governed evidence stores per workflow.

## 37. Key Terminology

- **Integrity:** assurance content has not changed relative to an expected value.
- **Authenticity:** verifying origin or publisher based on trusted keys/identities.
- **SHA-256 digest:** cryptographic hash value representing exact bytes.
- **Expected hash:** approved digest used for matching, not a hash freshly computed post-download.
- **Detached signature:** signature stored separately from the signed payload.
- **Trust root:** key/certificate/identity anchor deciding which signatures are trusted.
- **Repository signing:** signature mechanism verifying ecosystem metadata/packages.
- **Lockfile:** pinned dependency versions and metadata constraining resolution.
- **Mutable reference:** URL/tag/branch whose contents can change under the same name.
- **Git commit ID:** immutable commit identifier in Git's object model.
- **Image digest:** content-addressable identifier for an image artifact.
- **Build provenance:** attested metadata describing artifact build origin/workflow.
- **SBOM:** software component inventory within tool detection capabilities.
- **Vulnerability scan:** analysis of disclosed vulnerabilities across recognized components.
- **Dependency confusion:** resolving internal package names against external registries.
- **Typosquatting:** misleadingly similar package names aiming to trick users.
- **TOFU:** establishing trust upon first observation.
- **TOCTOU:** risk of data changing between time of check and time of use.
- **BuildKit secret mount:** mechanism delivering temporary secrets to build steps without traditional layer baking.
- **Multi-stage build:** separating builders/fetchers from the final runtime image.
- **Hermetic build:** build aiming to eliminate undeclared inputs and uncontrolled network access.
- **Fail closed:** halting execution on failed checks instead of silently continuing.
- **Defense in depth:** layering multiple controls rather than relying on one piece of evidence.

## 38. Summary: Right Bytes, Right Source, Right Process, Right Final Artifact

In DevSecOps Container Security, **every downloaded package is a dependency and a trust boundary**. No download step should be considered “safe” merely for using HTTPS, displaying a version string, or finishing cleanly.

Six core principles:

1. **Identify sources and owners:** know every package, archive, Git commit, or image entering the build.
2. **Pin contents:** use approved checksums, commit IDs, or digests; never trust `latest` or mutable tags blindly.
3. **Authenticate publishers:** verify signatures/repository metadata against properly governed keys/trust roots.
4. **Constrain builders:** use verifying package managers, isolated runners, network policies, short-lived secrets, and multi-stage builds.
5. **Inspect actual consumed artifacts:** verify before unpacking/execution; never re-fetch mutable URLs post-verification; emit SBOM/scan/tests on final digests.
6. **Fail closed and preserve evidence:** mismatches halt publishing, trigger investigation, and update manifests/hashes only under review.

**Core takeaway:** Builds are trustworthy only when backed by verifiable answers to three questions: **“Which exact bytes did we fetch?”, “Why do we trust they are authorized for release?” and “Was the final artifact tested, scanned, and distributed under its exact digest?”** Combining these with non-root execution, seccomp, secret controls, registry policies, and runtime monitoring curbs supply-chain risks from Dockerfile to running container.
