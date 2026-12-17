# Pinning Versions and Safe Updates

## Learning Objectives

After this lesson, you can:

1. Explain why **dependency trust** belongs to security architecture: a library, container image, build tool, or CI action is code that the system trusts and permits to execute at varying privilege levels.
2. Distinguish **version pinning**, version ranges, lockfiles, immutable artifact digests, checksums, digital signatures, provenance, SBOMs, and build reproducibility; understand what each mechanism guarantees and what it does **not** guarantee.
3. Identify trust boundaries among developers, package registries, dependency resolvers, CI runners, artifact repositories, deployment controllers, and production runtime.
4. Design a **controlled update workflow**: inventory → risk detection → version selection → origin/change review → build/test/scan → sign and attest → canary → promotion → monitor → rollback/recovery.
5. Govern **transitive dependencies**, plugins, toolchains, lockfiles, build scripts, container base images, CI actions, and downloads outside package managers.
6. Apply examples across **npm/pnpm, Python, Gradle/Maven, Go, Cargo, Docker/Kubernetes, and GitHub Actions**, without confusing exact versions with digest pinning or treating illustrative snippets as validated configs for every environment.
7. Prioritize security patches by **exploitability, reachability, exposure, source trustworthiness, and business impact**, rather than counting CVEs or auto-updating everything to "latest."
8. Design **policy-as-code**, least-privilege build identities, staging promotion, auditing, rollback, emergency exceptions, and negative tests to reduce supply-chain compromise risk.

## 1. Scenario: Same Source Code, Two Builds Producing Two Different Outcomes

An invoice-processing service uses a package manager to install dependencies:

```json
{
  "dependencies": {
    "invoice-parser": "^4.2.0",
    "http-client": "~2.8.0"
  }
}
```

Two checkouts of the same commit occur:

```text
Developer A, day T0:
  resolver selects invoice-parser 4.2.3
  same dependency tree at T0
  tests PASS

CI, day T1:
  registry has invoice-parser 4.4.1 (matching ^4.2.0)
  transitive dependencies have also changed
  build PASSES yet behavior changes

Production, day T2:
  deployment script uses image tag :latest
  tag points to a different image than T1
  system exhibits unexplained outbound requests
```

Here at least three drift vectors exist: **version ranges**, an **unlocked dependency graph**, and **mutable container tags**. Passing tests once at T0 does not prove what gets deployed at T2 contains the same bytes.

One team reacts by freezing every dependency at old versions indefinitely. A year later, the system avoids unintended changes yet harbors numerous publicly disclosed vulnerabilities with no update process.

> **Principle:** Pin to know and control **exactly what is built and run**, while **updating continuously through a secure workflow**. Pinning without an update plan becomes "freezing risk"; updating without pinning/verification becomes "executing unapproved code."

## 2. Dependency Trust Is a Security Boundary

### 2.1. Dependencies Are Not Only Runtime Libraries

| Dependency Type | Example | What Impact Can It Cause? |
| --- | --- | --- |
| Direct application library | HTTP client, parser, auth SDK | Runs inside app process, sees data/tokens |
| Transitive library | JSON serializer, native parser | Runs even though developers never declared it directly |
| Build plugin | Compiler/linter/code generation plugin | Runs in CI with access to source and credentials |
| Install-time script | `postinstall`, build hook | Can execute immediately upon package installation |
| Compiler/runtime/toolchain | JDK, Node, Python, Go, native compiler | Affects artifact bytes and runtime behavior |
| Container base image | OS/runtime image | System libraries, filesystem permissions, CVEs |
| CI action / workflow dependency | Checkout/setup/deploy action | Exposed to source, secrets, permissions |
| Remote asset | Binary downloaded via URL | Bypasses resolver/lockfile |
| Infrastructure module/provider | IaC module, cloud provider plugin | Can alter IAM, networking, storage |
| API/SaaS dependency | Token introspection, KMS, vulnerability feed | Changes behavior/config outside deploy cadence |
| ML/data artifact or policy bundle | Model, rules, tokenizer, config | Can influence behavior, data, and security decisions |

**Pinning only application packages is insufficient** if a CI step runs `curl https://example.invalid/install.sh | sh` or deploys via mutable image tags.

### 2.2. Commonly Overlooked Trust Boundaries

```mermaid
flowchart LR
    DEV["Developer<br/>source + manifest"]
    REG["Public/private registry"]
    RES["Resolver + lockfile"]
    BUILD["Isolated CI builder<br/>restricted identity"]
    STORE[("Artifact registry<br/>immutable digest")]
    VERIFY["Verification/policy gate"]
    DEPLOY["Deployment controller"]
    PROD["Production runtime"]
    SIG["Approved signer/provenance"]

    DEV --> RES
    REG --> RES
    RES --> BUILD
    BUILD --> STORE
    BUILD -. "Build metadata" .-> SIG
    STORE --> VERIFY
    SIG --> VERIFY
    VERIFY --> DEPLOY
    DEPLOY --> PROD
```

The trust path must answer:

- Who can **modify manifests or lockfiles**?
- Who can publish/replace packages, and who authenticates the origin?
- Which **namespaces/registries** does the resolver accept? Is dependency confusion possible?
- Which network/filesystem/CI secret permissions do package install scripts hold?
- Are artifacts verified for digest, signature, and source-to-build binding?
- Who can alter **deployment references** without review?
- Does production fetch new dependencies at startup or runtime?

### 2.3. A Dependency Represents Granted Trust

Libraries running inside an application typically share its memory, network, environment variables, and process permissions. If the app holds DB admin credentials, a compromised dependency can use them.

Thus, **least privilege for runtime and build** is a crucial complement to pinning: never assume "pinned to the right hash" means code cannot be malicious, and never expose production secrets to CI runners executing unit tests.

## 3. Distinguishing "Pinning" Mechanisms

### 3.1. Version Ranges Are Not Exact Pins

Illustrative examples:

```text
^4.2.0       : may allow 4.x releases after 4.2.0 per SemVer
~4.2.0       : typically allows patches within the 4.2.x branch
>=4.2.0      : open-ended range, generally hard to control
4.2.3        : exact version per ecosystem resolver
image:stable : tag whose target can change
image@sha256:<digest> : content-addressed artifact reference
Git ref "v2" : tag that may be moved or recreated depending on permissions
Git commit SHA : specific commit reference, though trust/availability still apply
```

**Important:** Range syntax and semantics vary by ecosystem; `^0.x` and prereleases have different rules. Never apply an npm rule blindly to Python, Maven, or Cargo.

### 3.2. Exact Version Differs from Content Digest

A package version `4.2.3` points to an artifact governed by registry policy. **Do not assume** every registry enforces artifact immutability identically or is immune to operational incidents.

A **cryptographic digest** binds to the hashed bytes (within algorithm and serialization bounds). If a source returns bytes differing from a trusted digest, verification must FAIL. Still, a digest only proves **bytes match expectations**, not that the code is secure.

### 3.3. What Each Mechanism Actually Tells You

| Mechanism | Can Provide | Does Not By Itself Prove |
| --- | --- | --- |
| Exact version | Resolver selects a specific version | Package origin/authenticity, actual bytes |
| Lockfile | Resolved dependency graph and metadata per format | Absence of malicious dependencies; full environment reproducibility |
| Artifact digest | Bytes match expected digest | Initial digest was trustworthy; code is safe |
| Package integrity hash | Installed artifact matches digest in lockfile | Lockfile was not tampered with |
| Signature | Artifact/attestation signed by appropriate key/identity | Signer is uncompromised; build is benign |
| Provenance attestation | Links artifact to builder/source/workflow per claims | Claims are true if builder/issuer is compromised; test quality |
| SBOM | Component list within measured scope | Complete accuracy and absence of CVEs |
| Vulnerability scan | CVE/misconfig signals per database at scan time | Absence of unknown vulnerabilities; real reachability |
| Reproducible build | Can produce equivalent bytes when preconditions are met | Source/code logic is safe; full builder trust |
| Canary deploy | Observed impact on a limited cohort | Detection of all logic bombs or data exfiltration |

### 3.4. A Sensible Combination of Controls

For a sensitive release:

```text
Version manifest + lockfile
  + trusted dependency sources
  + artifact digest verification
  + restricted build environment
  + verified provenance/signatures where supported
  + security/reproducibility tests
  + immutable promotion reference
  + runtime least privilege and monitoring
```

No single checkbox replaces the full chain.

## 4. SemVer Is Not a Security Guarantee

### 4.1. Semantic Versioning Communicates Compatibility Intent

In SemVer ecosystems, major/minor/patch aim to signal API compatibility changes. Yet:

- A **patch** release can still introduce bugs, breaking behavior, or malware.
- A **minor** release can add new dependencies or alter network behavior.
- A **major** release may fix a severe vulnerability and merit upgrading despite breaking API changes.
- Packages do not necessarily follow strict SemVer even when version strings look like `x.y.z`.
- **Prereleases**, custom versions, and floating channels require separate analysis.

### 4.2. "Auto-Update Patches Only" Does Not Replace Review

Auto-updating patches reduces patch lag, yet a dependency compromise can land in a patch release. For high-privilege or security-critical artifacts, still require verification, changelog review as appropriate, tests, and controlled rollouts.

### 4.3. "Never Upgrade Major Versions" Is Also Risky

If an old branch reaches end of support and only a new major version receives security fixes, staying behind indefinitely can be worse than a controlled migration. Decide based on **vulnerability risk and safe rollout capability**, not solely major numbers.

### 4.4. True Layered Version Pinning

```text
Application dependency -> exact resolved package artifact
Transitive dependency  -> resolved graph/lockfile + integrity
Build plugin           -> exact plugin version + source
Toolchain              -> approved runtime/compiler version or digest
Container              -> immutable image digest
CI action              -> reviewed full commit SHA/attestation policy
Deployment             -> approved artifact digest
Remote binary          -> digest + verified supplier/provenance
```

Each layer has its own **trust authority and update cadence**; never maintain an unverified `versions.txt` and claim the whole system is pinned.

## 5. Lockfiles: Records of Resolver Decisions, Not Guarantees

### 5.1. What a Lockfile Solves

The manifest declares intent. The resolver selects specific versions and the transitive graph. The lockfile records those selections plus verification metadata, letting CI **install the exact reviewed graph** rather than re-resolving unexpectedly.

```text
manifest: app -> A ^2, B ^3

resolution T0:
  A 2.4.1
  B 3.2.0
  A -> C 1.7.3
  B -> C 1.7.3

lockfile:
  records exact resolved graph and integrity metadata

T1 install:
  frozen install must not silently resolve A 2.4.2
```

### 5.2. Lockfiles Must Be Committed and Reviewed

Treat the lockfile as an **input artifact affecting executable code**:

- Commit lockfiles for applications/build roots as appropriate.
- Review changes to transitives, registry URLs, scripts, checksums, and dependency counts.
- Never allow CI to silently "fix the lockfile and keep building" when manifest and lockfile disagree.
- Avoid resolving lockfile merge conflicts by manually splicing chunks without re-running the resolver.
- Standardize on one authoritative package manager/lockfile per project rather than keeping conflicting lockfiles out of habit.

### 5.3. Frozen Installs Are a Valuable Control

Example:

```text
Developer:
  modifies manifest and lockfile via intentional upgrade command
  runs tests
  commits reviewed changes

CI:
  uses frozen/clean installation
  if lockfile disagrees with manifest -> FAIL
  if artifact hash mismatches -> FAIL
```

### 5.4. Practical Limitations

Lockfiles do not necessarily lock:

- OS packages outside the package manager.
- Toolchains, compilers, and system libraries.
- DNS, external APIs, remote scripts, or runtime-downloaded models/data.
- Build flags, environment variables, time/locale/architecture.
- Platform-specific or optional packages selected by OS.
- Credentials, secrets, and registry policies.

To achieve reproducible builds, govern those inputs too and **verify actual reproducibility**, rather than merely checking that a `package-lock.json` file exists.

## 6. Transitive Dependencies and the Dependency Graph

### 6.1. Undeclared Code Still Executes with Privileges

An application calls `invoice-parser`; that package calls `zip-reader`; `zip-reader` depends on a native parser. A CVE in that native parser can impact the system even though the developer never wrote its name in the manifest.

```mermaid
flowchart TD
    APP["Billing API"]
    A["invoice-parser<br/>direct dependency"]
    B["http-client<br/>direct dependency"]
    C["zip-reader<br/>transitive"]
    D["native-codec<br/>transitive/native"]
    E["tls-utility<br/>transitive"]

    APP --> A
    APP --> B
    A --> C
    C --> D
    B --> E
```

### 6.2. Inventory Questions

- Is the package in **production runtime, dev/build/test, or optional** scope?
- Is it loaded/executed on any code path?
- Does it have install hooks, native modules, or network access?
- From which registry/namespace was it resolved?
- Who approves updates to **transitive** dependencies?
- Does a direct parent need upgrading or replacement to remediate a vulnerable transitive package?

### 6.3. Avoid Using Overrides as Permanent Fixes

Mechanisms like `overrides`, `resolutions`, or dependency constraints can force a transitive version, yet:

- Parent dependencies may be incompatible.
- API/ABI changes can introduce runtime bugs or security bypasses.
- Fixing a vulnerability in one component may require changes in the parent.
- Overrides can mask root causes and linger long after upstream releases a fix.

Record rationale, owner, and expiration, and run integration tests. When upstream updates, evaluate removing the override and returning to supported compatibility paths.

### 6.4. SBOMs Illuminate the Graph Without Guaranteeing Completeness

A Software Bill of Materials (SBOM) can follow formats like SPDX or CycloneDX. Understand:

- Was it generated from source manifests, resolved builds, or runtime artifacts?
- Does it cover transitive, native, statically linked, and system dependencies?
- Do components have clear versions, suppliers, and package URLs/digests?
- Are runtime-downloaded dependencies captured?
- Who verifies the SBOM binds to the **exact artifact digest**?

Never generate an SBOM pre-build and treat it as definitively reflecting deployed artifacts if the build can pull differing dependencies.

## 7. npm: Exact Graphs, Clean Installs, and Lifecycle Scripts

### 7.1. Manifest and Lockfile

A Node.js project may use:

```json
{
  "name": "billing-api",
  "private": true,
  "dependencies": {
    "invoice-parser": "4.2.3",
    "http-client": "2.8.6"
  },
  "devDependencies": {
    "test-runner": "1.3.1"
  }
}
```

**Package names and versions here are hypothetical examples**, not recommendations of real packages. With npm, `package-lock.json` records the resolved graph and typically includes tarball integrity metadata. Commit the lockfile and review its diffs.

### 7.2. CI Should Use `npm ci` Where Appropriate

```bash
# Inside a CI sandbox with controlled Node/npm versions:
npm ci
npm test
npm run build
```

`npm ci` is designed for clean, reproducible-style installs from the lockfile and fails if manifest and lockfile are inconsistent rather than mutating the lockfile. However, this **does not freeze the OS, Node runtime, install scripts, or all external inputs**.

### 7.3. Never Let CI Auto-Resolve Outside Review

Anti-pattern:

```bash
# Do not use this pattern when exact dependencies are required:
npm install
npm run build
git add package-lock.json
```

If a pipeline rewrites the lockfile or commits updates post-build, the executed graph may never have been reviewed by authorized humans. Developers run intentional upgrades; release CI must verify the **exact approved graph**.

### 7.4. Install Scripts Are Code Execution Paths

A package can use lifecycle scripts like `preinstall`/`postinstall` to fetch binaries or execute commands. During installation, they can inherit CI runner privileges.

Controls:

- Constrain process/runner permissions and network access.
- Use registry mirrors/allowlists and verified artifact sources.
- Review lifecycle script and package content changes by risk tier.
- Consider script-disabling modes where workflows allow, yet **evaluate packages requiring native builds or codegen** rather than blindly disabling scripts and assuming the build remains valid.
- Never place production secrets inside jobs that only perform dependency resolution.

### 7.5. `npm audit` Is a Signal, Not a Complete Policy

Vulnerability audits produce findings, yet still assess:

- Is the package in the production graph?
- Was the affected version actually installed?
- Is the vulnerable functionality reachable?
- Is an appropriate fixed version available?
- Are active exploits, exposure, or compensating controls present?
- Could tooling/feeds suffer false positives, missing metadata, or lag?

Never use raw CVE counts or unreviewed `audit --fix` to auto-decide production deployments.

### 7.6. Pin Toolchains and Registries

A lockfile generated by a different npm version can differ in format or resolution. Select controlled Node/npm versions in CI images or tool managers, configure scoped registry URLs/credentials, and prevent public-namespace packages of the same name from shadowing private packages.

## 8. pnpm/Yarn and Monorepos: Freezing the Actual Graph

### 8.1. pnpm Frozen Lockfiles

In pnpm projects, `pnpm-lock.yaml` captures the resolved graph; CI can run:

```bash
pnpm install --frozen-lockfile
pnpm -r test
```

Workspace and test commands are illustrative. **Pin the package manager version** via an appropriate mechanism (e.g., approved toolchain/corepack workflow) rather than letting every developer use arbitrary versions.

### 8.2. Yarn Has Its Own Semantics

Yarn (especially across major release lines) uses different commands, lockfile formats, and frozen/immutable flags. For instance, some workflows use `yarn install --immutable`; never assume `--frozen-lockfile` works identically across all Yarn versions.

### 8.3. Monorepos and Lockfile Scope

In a monorepo:

- Changing package A can alter hoisting or peer dependencies of package B.
- Shared lockfiles may cover packages targeting multiple runtimes.
- Mis-resolved merge conflicts can silently alter the graph.
- CI builds targeting only a subset must clearly define **which lockfile snapshot and workspace versions** apply.

Inspect graph diffs and run tests for affected consumers, not only the package whose manifest directly changed.

### 8.4. Private Packages and Dependency Confusion

Suppose `@company/internal-auth` must come strictly from a private registry. If toolchain scoping is misconfigured or falls back to public registries, an attacker-published package with the same name may be selected.

Controls:

- Configure **namespace-scoped registry routing**.
- Lock down private package publishing rights.
- Verify resolved URLs and metadata from trusted registries.
- Never place publish credentials in read-only install jobs.
- Audit any lockfile transitions from private to public registries.

Never assume matching version numbers prove two packages share a publisher.

## 9. Python: Exact Requirements, Hashes, and Source Builds

### 9.1. `==` Pins Versions, Not Everything

```text
# requirements.in (direct intent, example)
web-framework==3.1.4
serialization-lib==2.0.2
```

Names and versions are illustrative. A `requirements.txt` with only direct pins can still pull **unpinned transitive dependencies**, or behave differently across platform markers and extras.

### 9.2. Hash-Checking Mode

Pip supports hash-checking mode via `--require-hashes`. Format example (placeholder hashes cannot be installed):

```text
# requirements.txt (syntax illustration; DO NOT run with fake hashes)
serialization-lib==2.0.2 \
    --hash=sha256:<trusted-wheel-hash-for-platform-A> \
    --hash=sha256:<trusted-sdist-hash-if-approved>

web-framework==3.1.4 \
    --hash=sha256:<trusted-wheel-hash>
```

```bash
python -m pip install --require-hashes -r requirements.txt
```

In this mode, **dependencies require exact pins and hashes per pip rules**; all transitively resolved dependencies must have valid entries, not just these two example lines. Hashes must come from a trusted resolution/review process, never blindly copied from an attacker-controlled page after an incident.

### 9.3. Building Source Distributions Is Not Equivalent to Wheel Pinning

A source distribution (`sdist`) can execute a build backend, pull build requirements, and compile a wheel conditioned on environment and compiler. For stronger assurance:

- Inspect **platform-specific wheel artifacts** approved for use.
- Pin build dependencies, toolchains, indexes/registries, and environments.
- Consider building once in an isolated builder and promoting **wheelhouse/artifact digests** for runtime installs.
- Verify provenance/signatures where supported and required by policy.

An `sdist` hash proves source bytes, not that resulting wheel bytes remain identical when build inputs vary.

### 9.4. Constraints and Lock Tools

Python resolution/lock tools can produce fully resolved graphs/hashes per ecosystem. Whether using pip-tools, uv, Poetry, or another tool, verify:

- Does the lock pin transitives, extras, environment markers, and platform-specific artifacts?
- Does CI enforce a **non-re-resolving install mode**?
- Does build isolation fetch unpinned dependencies outside the lockfile?
- Are registry credentials and index routing configured safely?
- Do update bots open PRs enabling lock-diff reviews?

**Do not treat every `constraints.txt` as a complete lockfile:** constraints can bound versions without enumerating the entire install set.

## 10. Java/Gradle: Version Catalogs, Dependency Locking, and Verification

### 10.1. Do Not Confuse Version Catalogs with Locks

Gradle version catalogs centralize dependency/plugin version declarations, yet **do not automatically freeze the full resolved transitive graph**. Tight control requires dependency locking and verification.

Kotlin DSL example:

```kotlin
// build.gradle.kts — illustrative config
dependencyLocking {
    lockAllConfigurations()
}

dependencies {
    implementation("org.example:verified-library:2.4.1")
    testImplementation("org.example:test-support:1.7.0")
}
```

`org.example` and versions are placeholders, not real artifacts.

### 10.2. Generating and Reviewing Locks

```bash
# Run in a controlled build environment.
./gradlew dependencies --write-locks
./gradlew test
```

Then review and commit the generated lock state. Locks apply only to **resolved configurations**; ensure configurations used during build/release are covered and CI never silently rewrites locks.

### 10.3. Dependency Verification

Gradle provides dependency verification metadata for checksums and signatures. To bootstrap:

```bash
# Illustrative bootstrap step only; generated output must be reviewed.
./gradlew --write-verification-metadata sha256 help
```

Running this command does not itself prove downloaded files are trustworthy. **Review trusted origins and generated verification metadata** rather than accepting the first hash fetched from an unverified source as a rubber stamp for malware.

### 10.4. Build Plugins and the Wrapper

Do not lock only runtime dependencies:

- Pin versions of plugins, code generators, and annotation processors.
- Review plugin repositories and resolution strategies.
- Pin/verify the **Gradle wrapper distribution** per policy, protecting `gradle-wrapper.jar` and `gradle-wrapper.properties`.
- Restrict network/secret access for build scripts and plugins.
- Inspect JNI/native dependencies and Docker build toolchains.

A build plugin running in CI may hold broader access to source and secrets than runtime libraries.

### 10.5. Dynamic Versions Cause Drift

```kotlin
// DO NOT use for strictly pinned releases:
implementation("org.example:verified-library:2.+")
// or uncontrolled version ranges / changing snapshot modules.
```

Even with locks temporarily in place, upgrades or re-resolutions can pull unexpected versions. Enforce clear policies on changing/dynamic modules and snapshot repositories.

## 11. Maven: Dependency and Plugin Versions Must Be Explicit

### 11.1. Illustrative POM Example

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example.training</groupId>
  <artifactId>billing-api</artifactId>
  <version>1.0.0</version>
  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>verified-library</artifactId>
      <version>2.4.1</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

The compiler plugin version here illustrates structure only, **not a latest or currently recommended version**. Real Maven setups involve parent POMs, BOMs, `dependencyManagement`, profiles, `pluginManagement`, and repositories.

### 11.2. Dependency Mediation Differs from Lockfiles

Maven resolves transitive versions via dependency mediation and `dependencyManagement`. **Exact direct versions and BOMs do not automatically equal a full-graph lockfile** in every setup. Verify:

- Effective POM and dependency tree for target build profiles/environments.
- Plugin versions and parent/BOM versions.
- No `LATEST`/`RELEASE` markers or uncontrolled version ranges in releases.
- Snapshot repository policies; prevent swapping artifacts under mutable coordinates.
- Checksum/signature verification per repository manager/proxy policy.
- Promoted artifacts originating from trusted repositories.

### 11.3. Never Let CI Pick Arbitrary Mirrors

A modified mirror/repository configuration can redirect coordinates from a trusted internal repository to a public source. Control `settings.xml`, credentials, repository IDs, and publish permissions; keep deploy credentials out of compile-only jobs.

### 11.4. Plugins and Parent POMs Are High-Privilege Dependencies

A Maven plugin executes code during builds, and a parent POM can alter build lifecycles and repositories. Review them with the same rigor as runtime dependencies, not just `<dependencies>`.

## 12. Go Modules: Module Versions, Checksums, and `replace`

### 12.1. `go.mod` + `go.sum`

```go
module example.invalid/billing

go 1.23

require example.invalid/parser v1.4.2
```

```text
go.sum:
  verified hashes for module versions used by build
  (actual entries generated by Go tooling)
```

`go.sum` records checksums of module contents and `go.mod` files used/consulted; it is **not simply a universal lockfile covering all platform states**. Go module resolution follows specific rules such as Minimal Version Selection; toolchain versions, build tags, and replacements must also be considered.

### 12.2. Verifying Graphs and Provenance

```bash
go mod verify
go list -m all
go test ./...
```

These commands detect discrepancies and inspect build structure, yet do not guarantee code safety or toolchain reproducibility. Module checksum mechanisms behave differently for private modules and custom proxy settings.

### 12.3. `replace` and Local Paths

`replace` directives can point to forked modules, different branches/versions, or local filesystem paths. These represent trust-source changes requiring review. A local directory replacement cannot automatically produce reproducible artifacts in CI.

### 12.4. Private Modules and `GOPRIVATE`

Private module paths, proxies, and checksum database (`sumdb`) settings require an explicit trust model. Never leak private package names or credentials to unapproved public proxies; equally, do not disable all checksum/trust validation merely because a repository is private.

## 13. Rust/Cargo: Lockfiles, Sources, and Build Scripts

### 13.1. `Cargo.toml` vs. `Cargo.lock`

`Cargo.toml` declares constraints; `Cargo.lock` records the resolved graph. For application/binary releases, commit the lockfile and enforce **locked/frozen CI installs** per workflow:

```bash
cargo build --locked
cargo test --locked
```

`--locked` verifies the lockfile requires no updates. `--frozen` adds offline/network semantics—select based on CI needs without mistaking offline mode for proof of source trustworthiness.

### 13.2. `build.rs` and Procedural Macros

Rust dependencies can run **build scripts and procedural macros** during compilation. Even a dev/build-scoped dependency can alter build artifacts or read the build environment. Restrict build runner privileges and network access, and review origins, registries, and forks.

### 13.3. Crates.io and Git Dependencies

A dependency pointing to a Git branch or tag is not immutable pinning. Inspect the resolved commit in `Cargo.lock`, repository ownership, and provenance, and avoid mutable branches for releases.

### 13.4. Platform and Native Packages

`Cargo.lock` does not freeze the C compiler, linker, system OpenSSL, or native libraries. For sensitive artifacts, govern toolchains/base images and test integration on target platforms.

## 14. Container Images: Tags Are Names, Digests Are Artifact Identities

### 14.1. Mutable Tags

```dockerfile
# ANTI-PATTERN for strictly pinned releases:
FROM runtime.example.invalid/app-base:latest
```

Tags can be updated, causing builds at different times to pull different bytes. Even `:1.2.3` **is not inherently immutable** if the registry allows tag repointing or overwrites.

### 14.2. Pinning by Digest

```dockerfile
# Sample syntax; replace <verified-digest> with a real sha256 from a trusted source.
FROM runtime.example.invalid/app-base@sha256:<verified-digest>

WORKDIR /app
COPY ./dist /app
USER 10001:10001
CMD ["node", "server.js"]
```

A Dockerfile cannot actually build with placeholders; production builds need valid digests matching target platforms. Digest pinning stops base images from changing bytes when tags move, **not from carrying old CVEs**.

### 14.3. Multi-Architecture Digest Nuance

An image reference may point to a **manifest list/index digest** wrapping multiple platform-specific manifests. If architecture changes, actual platform image bytes can differ even under an unchanged top-level index digest. Document:

- Whether the digest refers to the index or platform manifest.
- Target architecture(s).
- Policy for per-platform verification and scanning.
- Actual deployed runtime image IDs and chains.

### 14.4. OS Packages Inside Docker Builds

```dockerfile
# Even with FROM pinned, this command pulls newer OS packages over time:
RUN apt-get update && apt-get install -y some-system-library
```

Pulling packages from mutable repositories breaks reproducibility. Manage **OS package versions, snapshots, mirrors, and integrity**, or build and promote approved base images alongside CVE patching plans.

### 14.5. Runtime Pinning in Kubernetes/Deployments

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      containers:
        - name: billing-api
          image: registry.example.invalid/billing-api@sha256:<approved-digest>
          securityContext:
            runAsNonRoot: true
```

This YAML is illustrative; digest placeholders are invalid for deployment. Admission policies should enforce **approved registries, digests, and provenance** when required by the threat model; release pipelines must never deploy `:latest` outside approved paths.

## 15. CI/CD Actions and Reusable Workflows: Pin Code Holding Deployment Authority

### 15.1. CI Is a Privileged Execution Environment

A third-party CI action may be able to:

- Read repository source code, files, and artifacts.
- Access workflow-granted environment variables and tokens.
- Modify produced artifacts or build metadata.
- Exfiltrate data over the network if egress is unrestricted.
- Alter release outputs or slip binaries into images.

Thus, **pinning CI dependencies is no less critical than pinning runtime libraries**.

### 15.2. Mutable Tags vs. Full Commit SHAs

```yaml
# DO NOT rely solely on mutable tags for security-sensitive actions:
steps:
  - uses: vendor/security-sensitive-action@v2
```

Example using a full commit SHA (illustrative string only; substitute a verified commit from the real repository):

```yaml
steps:
  - name: Run reviewed action
    uses: vendor/security-sensitive-action@0123456789abcdef0123456789abcdef01234567
```

**Pinning full SHAs** mitigates tags being moved to unreviewed code, yet does not by itself guarantee:

- That repository/commit is benign.
- The action does not fetch unpinned code via `curl` or a package manager at runtime.
- Internal dependencies of the action are pinned.
- Hosted runner/platform environments did not change outside control.
- The SHA came from a trusted source.

### 15.3. Least Privilege for Workflow Permissions

```yaml
# Illustrative GitHub Actions workflow snippet.
permissions:
  contents: read

jobs:
  verify-dependencies:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout reviewed source
        uses: actions/checkout@<reviewed-full-commit-sha>
      - name: Run validation
        run: echo "Dependency policy validation step"
```

`<reviewed-full-commit-sha>` is not a valid runnable ref. Action pinning **must pair with minimal permissions, secret hygiene, pull-request trust boundaries, and runner isolation**. Note also that `ubuntu-latest` is a moving environment label, not strictly reproducible.

### 15.4. Fork Pull Requests and Secrets

Never expose production deploy tokens to untrusted PR code or package install scripts merely because actions are SHA-pinned. Separate:

```text
PR validation:
  untrusted source + ephemeral restricted runner
  read-only minimal token, no production secrets

Protected release:
  reviewed commit + artifact digest + approved CI identity
  separate permissions and protected environment approvals
```

Workflow trigger events have distinct semantics; workflows running with elevated privileges over untrusted PR data require careful threat modeling.

### 15.5. Reviewing SHA Bumps

Update bots may propose PRs moving from commit A to B. Reviewers should:

1. Verify the repository/action genuinely belongs to the expected vendor.
2. Inspect diffs/changelogs, permissions, and changes to scripts/downloads.
3. Verify the origin of the new SHA.
4. Run policies/tests in unprivileged CI.
5. Promote to trusted deployment workflows only after passing gates.

Never allow bots to **self-approve and merge their own PRs** for security-sensitive changes unless strict, independently reviewed risk policies apply.

## 16. Remote Installers, `curl | sh`, and Binary Downloads

### 16.1. A URL Is Not a Pin

```bash
# ANTI-PATTERN: remote script contents can change between runs.
curl -fsSL https://downloads.example.invalid/install.sh | sh
```

Even when HTTPS authenticates the endpoint against a trust store, it **does not prove** the script matches a reviewed version, that publisher/CDN was uncompromised, or that it won't pull uncontrolled dependencies.

### 16.2. Controlled Binary Download Workflow

```text
1. Identify exact tool, publisher, and version.
2. Select platform/architecture-specific artifact.
3. Obtain expected digest/signature from an independent trusted source.
4. Download over protected transport.
5. Verify digest; where available, verify signature and expected identity.
6. Abort execution on mismatch or missing required verification.
7. Store/promote approved artifact to an internal immutable repository.
8. Execute in a least-privilege runtime.
```

### 16.3. Checksum Verification Example

```bash
# Linux example: run only with a real verified digest;
# never treat the placeholder below as a trusted value.
curl --fail --location --output tool.bin \
  "https://downloads.example.invalid/tool/v1.2.3/tool-linux-amd64"
printf '%s  %s\n' '<trusted-sha256-hex>' 'tool.bin' | sha256sum --check
```

If expected digests come from **the same compromised page** without an independent trust channel, matching hashes do not stop publisher/hosting compromises. Hash checks primarily detect **bytes deviating from expectations**.

### 16.4. What Digital Signatures Add Beyond Hashes

A signature binds an artifact to a signing key/identity provided:

- The verifier obtains expected signer/key/issuer from a **trust policy**.
- Signature and artifact binding are accurate.
- Certificate chain, transparency, and log policies are checked where applicable.
- Key rotation, revocation, and expiry semantics are properly handled.
- The verifier does not trust a boolean assertion supplied by the artifact sender.

A valid signature **does not guarantee** benign code if the signer is compromised or the publisher intentionally injects malware.

### 16.5. Mirrors and Caching

Internal mirrors reduce Internet reliance during builds and guard against deleted packages. Yet a mirror does not guarantee trust automatically:

- Who can import packages?
- Does import verify origin/integrity?
- Can the mirror overwrite existing versions?
- Is there a quarantine policy for suspect packages?
- Do mirror logs, retention, and snapshots support investigations?
- How resilient is the mirror when upstream registries go offline?

Never let builds fall back arbitrarily from an approved mirror to public URLs merely due to a mirror timeout.

## 17. Signatures, Attestations, and Supply-Chain Provenance

### 17.1. Provenance Tells How an Artifact Was Built

An attestation may describe:

```json
{
  "subject": {
    "name": "billing-api",
    "digest": {
      "sha256": "<illustrative-artifact-digest>"
    }
  },
  "buildDefinition": {
    "sourceRepository": "trusted-org/billing-api",
    "sourceCommit": "<reviewed-source-commit>",
    "buildWorkflow": "protected-release"
  },
  "runDetails": {
    "builderIdentity": "approved-ci-builder",
    "buildInvocationRef": "run-901"
  }
}
```

This is a **conceptual format**, not a full valid SLSA/in-toto predicate schema. Meaningful attestations must be signed/authenticated and **bound to the exact subject digest**.

### 17.2. Verify Claims Against Policy

Deployment controllers must not ask merely "does the artifact have any signature?" Verify:

- **Artifact digest** matches the requested image/build.
- Signer/issuer identity matches expected namespace/workflow.
- Provenance source repo and commit belong to an approved branch/release.
- Builder/environment belongs to a trusted build platform.
- Attestation predicate type/version and relevant claims conform to format.
- Revocation/expiry/transparency log policies where used.
- No TOCTOU swap between verification and deployment.

### 17.3. SLSA and in-toto Are Not On/Off Switches

Frameworks/formats like SLSA and in-toto structure provenance and trust. Real assurance depends on **actual isolation, tamper resistance, build platforms, and verification**, not a `SLSA=true` claim.

If a workflow runs scripts on a laptop and self-signs "trusted build," provenance merely reflects claims from an easily compromised host. Assess **builder trust**.

### 17.4. Keyless Signing and Expected Identity

Mechanisms like Sigstore use identity-based signing and transparency logs. Keyless does not mean "policy-free": verifiers must still check identity/issuer, artifact digest, certificate constraints, and relevant assertions.

Never accept an arbitrary signature from any identity just because cryptographic verification passes.

### 17.5. "Pinning the Signer" Also Needs a Lifecycle

Keys and identities rotate. Pinning a rigid certificate fingerprint without a rotation mechanism can cause release outages during rotation. Conversely, trusting every new key destroys security.

Design a **trusted identity/issuer policy and rotation procedure**, review authority changes, and retain evidence to verify historical artifacts.

## 18. Reproducible Builds and Hermeticity

### 18.1. Related Yet Distinct Concepts

- **Reproducible build:** building controlled source and build definitions in a suitable environment yields identical artifact bytes per agreed criteria.
- **Hermetic build:** a build relying on no undeclared or uncontrolled external inputs such as network, wall-clock time, or external environment within the build system's scope.

A build with a lockfile **is not automatically hermetic**. A hermetic build can still embed pinned malware.

### 18.2. Sources of Nondeterminism

| Source | Example | Control |
| --- | --- | --- |
| Timestamp | Build embeds current clock time | Deterministic timestamp policy |
| Locale/timezone | Sorting/output varies by environment | Standardized locale/zone |
| Compiler/toolchain | Different tool versions | Toolchain artifact digests |
| File ordering | Archive iteration order | Deterministic archive tooling |
| Randomness | Generated IDs/nonces in artifact metadata | Reproducible build parameters where applicable |
| Network | Script fetches latest release | Explicit pinned inputs / offline mirror |
| OS packages | Unpinned `apt`/`yum` updates | Approved OS/package repository snapshots |
| Native dependencies | Varying linkers/system libraries | Controlled base images/toolchains |
| Secrets | Values injected into build artifacts | Runtime secret separation, secret scanning |
| Architecture | `amd64`/`arm64` results differ | Platform-aware builds/provenance |

### 18.3. Rebuilding for Verification

A workflow may do:

```text
Signed source release + locked inputs
   -> Builder A -> Artifact digest D1
   -> Builder B -> Artifact digest D2

If D1 == D2 under agreed reproducibility criteria:
   improves confidence in build provenance
Else:
   investigate nondeterminism or compromise
```

This increases confidence, provided the builders and input sources are genuinely independent. Two builders compromised together do not form two independent witnesses.

### 18.4. Reproducibility Does Not Require Every Byte to Match

Some artifacts embed signatures, timestamps, or intentionally nondeterministic metadata. Policies may define **normalized comparisons or reproducible cores**. Never assume differing hashes automatically mean malware, nor ignore mismatches without investigation.

### 18.5. Build Secrets and Supply-Chain Blast Radius

Never let dependency install scripts read:

```text
PRODUCTION_DATABASE_PASSWORD
KMS_SIGNING_KEY
DEPLOYMENT_TOKEN_WITH_ADMIN_SCOPE
CUSTOMER_EXPORT_CREDENTIAL
```

Separate PR/test jobs from protected releases. Use short-lived identities/tokens scoped to exact audiences and resources; sign/publish build artifacts only in a dedicated protected step.

## 19. Vulnerability Management: Do Not Equate CVEs with Real Risk

### 19.1. A CVE Is a Signal Requiring Triage

When a scanner flags a CVE in a container parser, ask:

- Is the component inside the **exact deployed artifact**?
- Is the installed version actually affected, or patched via downstream backport?
- Does the service load or execute the vulnerable functionality?
- Can Internet actors or cross-tenant users reach that code path?
- Do exploits or confirmed active exploitation exist?
- Is there a vendor-confirmed fixed version, patch, or mitigation?
- Could updating introduce breaking changes impacting authentication or availability?
- Are other exploit paths present via transitive or OS components?

### 19.2. Roles of EPSS, CVSS, KEV, and VEX

Metrics and feeds such as CVSS (technical severity), EPSS (exploitation likelihood prediction), known exploited vulnerability catalogs (KEV), and VEX (product exploitability statements) aid triage.

However:

- Each metric/feed has distinct coverage, freshness, and limitations.
- VEX is not a pass to skip review; inspect **provenance and the rationale for "not affected."**
- A high-CVSS unreachable CVE differs in risk from an actively exploited flaw on a public endpoint.
- A malicious dependency **lacking any CVE** remains a severe incident.

### 19.3. Update Risk vs. Leaving Versions Unchanged

| Option | Benefit | Risk |
| --- | --- | --- |
| Keep old version | No immediate behavior change | Persistent CVE, EOL, technical debt |
| Upgrade patch | Quickly reduces CVEs | Regressions or compromised patch releases |
| Upgrade major | Long-term support, improved API/security model | Migrations, breaking changes |
| Backport fix | Minimal API changes | Must verify patch origin and carry maintenance burden |
| Vendor/fork internally | Control over code/patches | Becomes maintainer, provenance overhead |
| Replace dependency | Long-term trust/surface reduction | Integration cost, feature loss |
| Temporary compensating control | Reduces exposure pending fix | May be insufficient or forgotten |

### 19.4. "Update Everything Immediately" Is Not a Strategy

Bulk-updating hundreds of packages at once obscures root causes of regressions and can push unreviewed code into privileged environments. Workflows should support **small, prioritized updates with gated automation and transparent exceptions**.

### 19.5. "No Fix Available" Is Not a Reason to Stop Tracking

When no fixed version exists:

1. Verify actual exploitability/impact.
2. Apply network/isolation/feature mitigations per sound guidance.
3. Evaluate replacing, forking, or removing the dependency.
4. Record owner, reassessment deadline, and evidence.
5. Monitor for new disclosures and updates.
6. Never mark `ignore permanently` in scanners without review.

## 20. Dependency Inventory, SBOM, and Sources of Truth

### 20.1. Three Distinct Inventories

```text
Source dependency intent:
  package manifests, direct requirements, declared tools

Resolved build inventory:
  lockfile, actual downloads, compiler/build dependencies

Deployed artifact inventory:
  image digest, system packages, embedded modules, runtime imports
```

Some dependencies appear in only one or two layers; policies must specify which layer is scanned and reported.

### 20.2. Binding SBOMs to Artifact Digests

A report saying `billing-api includes vulnerable-lib 1.0` matters only if you know **which version/digest of `billing-api`**. Tie SBOMs to artifact identity and build provenance:

```text
artifact:
  registry.example.invalid/billing-api@sha256:<approved-digest>

SBOM:
  describes same artifact digest

attestation:
  signed by approved build identity
  source commit + build workflow + subject digest

deployment:
  admission verifies digest/policy
```

### 20.3. SBOM Drift

Containers installing OS packages at runtime or dynamically loading plugins introduce drift between build-time SBOMs and runtime reality. Evaluate dynamic extensions, auto-update agents, remote code loading, and job sidecars.

### 20.4. Do Not Log Credentials in Inventories

SBOM/artifact metadata can expose private package names and repository structures. Restrict read access and never embed tokens, private registry credentials, or secret-bearing download URLs into potentially public metadata.

### 20.5. Provenance Chains Must Be Verified from Build to Deploy

Generating an SBOM in CI for image digest D1 is insufficient if deployment via a mutable tag pulls D2. **Promote exact digests** and block image substitution after signature/attestation verification.

## 21. End-to-End Safe Update Workflow

### 21.1. Every Update Must Have a Clear Identity

Inputs to an update review:

```text
Dependency:
  ecosystem/package/module
  source registry or repository identity

Before:
  version/digest
  dependency graph and policy context

After:
  candidate version/digest
  new graph including transitive changes

Reason:
  CVE, supported version, bug fix, compatibility, EOL,
  functional change or proactive maintenance

Evidence:
  changelog/source review, integrity/provenance, SBOM delta,
  tests, rollout plan, owner and rollback reference
```

Never submit a PR titled simply "update dependencies" that swaps hundreds of unrelated packages and the compiler; verifying intent becomes nearly impossible.

### 21.2. Proposed State Machine

```mermaid
stateDiagram-v2
    [*] --> DETECTED: CVE or planned update
    DETECTED --> TRIAGED: owner + impact
    TRIAGED --> CANDIDATE: verified source/version
    TRIAGED --> REJECTED: not applicable / bad source
    CANDIDATE --> REVIEWED: graph + provenance reviewed
    REVIEWED --> BUILT: restricted reproducible-style build
    BUILT --> TESTED: security/integration tests pass
    TESTED --> STAGED: signed artifact digest
    STAGED --> CANARY: controlled rollout
    CANARY --> PROMOTED: monitors + gates pass
    CANARY --> ROLLED_BACK: regression/incident
    PROMOTED --> MONITORED: runtime verification
    REJECTED --> [*]
    ROLLED_BACK --> TRIAGED: new mitigation
    MONITORED --> [*]
```

Every transition has an **owner, evidence, and precondition**. For instance, `CANDIDATE→REVIEWED` is not satisfied merely because a bot opened a PR.

### 21.3. Step 1 — Triaging

1. Identify the package and version in the **actual deployed graph**.
2. Verify advisory origin, accuracy, and fixed versions.
3. Assess reachability, exposure, privileges, and exploitability.
4. Identify affected services/images.
5. Assign deadline and priority per policy/risk.
6. Document non-applicability with **verifiable rationale**, never rubber-stamping "false positive."

### 21.4. Step 2 — Creating a Candidate

- Fetch version/artifact from an approved publisher/registry.
- Inspect package metadata and publisher/maintainer changes.
- Update manifest and **resolved lockfile** together.
- Review transitive additions/removals, scripts, and permissions.
- Pin related toolchains/base images/CI actions.
- Never silently switch to lookalike names or unapproved public forks.

### 21.5. Step 3 — Validate

- Build in a restricted environment.
- Verify integrity/provenance per policy.
- Scan vulnerabilities/licenses/secrets as appropriate.
- Run unit, integration, and security regression tests.
- Test business invariants, performance, and compatibility.
- Generate an SBOM bound to the **exact artifact digest**.
- Deny network/publish/deploy credentials unneeded by validation jobs.

### 21.6. Step 4 — Promote

- Publish the artifact to an immutable registry by digest.
- Sign/attest using a trusted release identity in a protected workflow.
- Deploy to staging using the **exact artifact digest** destined for production.
- Roll out via canary/gradual stages per business impact.
- Production admission verifies source/digest/attestation and policy.
- Monitor errors and risks post-deploy.

### 21.7. Step 5 — Monitor and Close

"PR merged" does not mean "production protected." Verify:

- Which deployments now run the new digest?
- Are any nodes/regions still running the old vulnerable dependency?
- Did unexpected network egress, authz errors, or data mismatches appear?
- If rolled back, how is exposure of the old vulnerable version mitigated?
- Does the update issue close with evidence linked to actual deployments?

## 22. CI/CD Pipelines with Security Gates

### 22.1. Pipeline Diagram

```mermaid
flowchart TD
    PR["Dependency update PR"]
    SOURCE["Source identity / lockfile policy"]
    GRAPH["Dependency graph and SBOM delta"]
    VERIFY["Integrity / signature / provenance checks"]
    BUILD["Restricted build + tests"]
    SCAN["Vulnerability / secrets / policy scan"]
    ART[("Immutable artifact digest D")]
    ATTEST["Protected signing + build attestation"]
    STAGE["Stage D + integration tests"]
    CAN["Canary D + monitoring"]
    PROD["Promote exact digest D"]
    BLOCK["Block + triage / exception review"]

    PR --> SOURCE
    SOURCE --> GRAPH
    GRAPH --> VERIFY
    VERIFY --> BUILD
    BUILD --> SCAN
    SCAN --> ART
    ART --> ATTEST
    ATTEST --> STAGE
    STAGE --> CAN
    CAN --> PROD
    SOURCE -. "fail" .-> BLOCK
    GRAPH -. "unexpected" .-> BLOCK
    VERIFY -. "fail" .-> BLOCK
    SCAN -. "unapproved risk" .-> BLOCK
    CAN -. "regression" .-> BLOCK
```

### 22.2. Inspect Package Sources Before Executing Code

Crucial detail: **`npm ci` or build plugins can execute dependency code before scanners run**. If run on a runner holding production secrets, post-install scanning arrives too late.

Two-ring design:

```text
Untrusted dependency intake:
  resolve/download under restricted credentials
  static metadata/registry/graph checks where possible
  quarantined sandbox, no production secrets

Trusted release:
  build verified candidate
  run tests/scanners
  create immutable artifact with provenance
  protected identity publishes/promotes
```

Static inspection cannot always catch malicious scripts, making **sandboxing and privilege separation** the primary line of defense.

### 22.3. Do Not Defer Verification Until After Deployment

If an image deploys before scanners/attestation verifiers report "signature invalid," risk has already entered production. Enforce mandatory requirements **prior to promotion/admission**. Runtime detection is an additional layer, not a replacement for admission gates.

### 22.4. Artifact Promotion Prevents Rebuild Drift

Anti-pattern:

```text
Build staging from main -> image D1, tests PASS
Production deployment:
  rebuild source from main with floating dependencies
  -> image D2
  deploy D2 without repeating validation
```

Better design:

```text
Build once -> image D1
Verify/scan/sign D1
Stage D1 -> tests
Promote same D1 -> production
Verify admitted image digest == D1
```

If a pipeline must rebuild for specific reasons/requirements, treat D2 as a **brand-new artifact** and re-run corresponding gates rather than borrowing D1's test results.

### 22.5. Protecting Approvals and Exceptions

Reviewers of dependency updates must not be able to disable branch protection, skip CI, and merge/deploy without authority. For emergencies, define a **fast path** with TTL, scope, auditing, and retrospective review.

### 22.6. Managing Branch and Environment Trust

Untrusted forks/PRs must never access production deployment secrets or sign official release artifacts. Enforce protected branches, environment approvals, and short-lived workload identities, and test whether privileged users can bypass them.

## 23. Dependency Update Bots: Controlled Automation

### 23.1. How Bots Help

Bots can:

- Track new versions and advisories.
- Open small PRs updating manifests and lockfiles.
- Label by package, scope, and risk tier.
- Run CI and surface SBOM/graph deltas.
- Remind owners about EOL or overdue versions.

Bots are **proposers**, never production deployment authorities.

### 23.2. Merge Policies by Change Type

| Change Type | Suggested Flow |
| --- | --- |
| Low-risk library patch | Automated PR, full tests, policy-governed review/auto-merge |
| Security-critical runtime lib | Prioritized, provenance/behavior review, sensitive tests |
| Build plugin / CI action | Thorough review of source, permissions, and install scripts |
| Major upgrade | Migration plan, compatibility matrix, canary |
| Registry source change | Mandatory security review |
| Publisher ownership/maintainer change | Supply-chain risk review |
| Container base image | Digest update, OS CVE diff, platform tests |
| Actively exploited emergency CVE | Expedited protected path with owner and monitoring |

Never classify a "patch" as automatically low-risk if the package runs privileged code or install scripts.

### 23.3. Preventing PR Floods and Review Fatigue

If a bot opens 300 PRs per week, reviewers start rubber-stamping merges. Mitigate by:

- Batching by **risk, owner, and compatibility** within review capacity.
- Grouping routine noncritical updates while keeping security hotfixes separate.
- Auto-closing superseded/stale PRs cleanly.
- Attaching actionable summaries of transitive diffs.
- Capping concurrent PRs and prioritizing.
- Measuring lead time, review quality, and false positives.

### 23.4. Bots Should Not Hold High Privileges

Never grant bots the ability to:

- Self-approve and bypass all branch protections.
- Edit release policies or CI secrets so their own PRs pass.
- Publish package artifacts to trusted registries from unreviewed branches.
- Grant production deployment authorization.

A compromised bot token must never become a supply-chain single point of failure.

### 23.5. Auto-Merge Still Requires Safety Properties

In some organizations, auto-merging updates that pass mandatory gates is acceptable for low-risk dependencies. Require:

- Restrictions on dependency categories and version bumps.
- Verified provenance/registry/integrity.
- Required CI/security tests executed on the **exact merge commit** per policy.
- Branch protections immutable to the bot.
- Staged promotion and runtime monitoring.
- Fast disable/rollback capability with an explicit owner.

Never apply "all green tests → auto-deploy every dependency" when install scripts or runtime privileges are sensitive.

## 24. Safe Rollouts, Canaries, and Rollbacks

### 24.1. Dependency Updates Can Alter Behavior Outside APIs

A patch to an HTTP client can:

- Alter TLS/certificate validation defaults.
- Change retry behavior, redirect policies, or connection pooling.
- Modify headers, serialization, or authentication propagation.
- Introduce latency or memory growth.
- Emit new telemetry or network requests.
- Fail on tenant data edge cases.

Happy-path unit tests miss these. Run **sensitive regression tests** aligned with trust boundaries.

### 24.2. Canary Stages

```text
candidate artifact digest D
  -> isolated integration environment
  -> staging on representative synthetic fixtures
  -> small canary cohort/region
  -> controlled percentage rollout
  -> all production targets
```

Percentages and dwell times must follow risk/traffic policies rather than universal constants. For non-cohortable changes (database schemas, shared messaging protocols), design dedicated migration/compatibility strategies.

### 24.3. What to Monitor During Rollout

| Objective | Signals |
| --- | --- |
| Business correctness | Transaction failures, data integrity invariants |
| Security | Unexpected ALLOW/DENY, auth failures, policy bypasses |
| Privacy | New outbound endpoints, PII in logs, data exposure |
| Availability | Error rates, p95/p99 latency, resource usage |
| Supply chain | Actual running digest, unexpected binaries/modules |
| Operational | Crash loops, memory leaks, queue lag |
| Compatibility | API contracts, data migrations, client versions |
| Risk control | CVE findings fixed and no new unapproved exposures |

### 24.4. Which Version to Roll Back To?

Rolling back can restore a previously verified artifact digest, yet **that older artifact may harbor the very CVE being patched**. Safe rollbacks therefore require:

1. Knowing the **rollback reason** and risks of the older version.
2. Applying mitigations if the CVE is actively exploited.
3. Bounding the rollback window and requiring owner review.
4. Preserving audit/incident evidence rather than wiping metadata.
5. Avoiding database/schema rollbacks that corrupt data integrity.
6. Preparing the next forward-fix candidate.

### 24.5. Never Rebuild Rollback Artifacts

Checking out an old Git commit and rebuilding from floating dependencies may not reproduce the old artifact. Retain **previous approved image digests/artifacts** and verify their provenance, compatibility, and retention.

### 24.6. Kill Switches Must Not Disable Security

If a candidate dependency misbehaves, disable the **affected feature** or shift traffic back to the prior artifact—never set `DISABLE_AUTHZ=true` or turn off TLS verification to keep an API alive.

## 25. Policy-as-Code for Dependency Updates

### 25.1. Example Internal Policy

```yaml
# Illustrative contract, not syntax for a specific tool.
policyVersion: 5
releaseType: production
dependencySources:
  allowedRegistries:
    - packages.example.invalid/approved
  publicRegistries:
    approvalRequired: true
pinRequirements:
  runtimePackages: exact-resolved-version-with-integrity
  buildPlugins: exact-reviewed-version
  containerImages: approved-sha256-digest
  ciActions: approved-full-commit-sha
  toolchain: approved-version-or-digest
  remoteBinaries: verified-digest-and-source
releaseGates:
  frozenLockfile: true
  sbomBoundToArtifactDigest: true
  provenanceIdentityCheck: true
  minimumTests:
    - security-regression
    - integration
  vulnerabilityRiskReview: true
  protectedPromotion: true
exceptions:
  requiresOwner: true
  requiresReasonAndExpiry: true
  independentApprovalForCritical: true
```

No single tool necessarily supports every key above; build **real validators and tests**. Committed YAML unenforced by deployment controllers is merely decorative policy.

### 25.2. Risk-Tiered Policies

A low-privilege internal icon-rendering library warrants different gates than:

- JWT/security token validation libraries.
- Cryptographic code.
- HTTP clients handling credentials.
- Build plugins/CI actions running near network secrets.
- Container base images and package managers.
- IaC providers modifying infrastructure/IAM.
- SDKs controlling payments, KMS, or identity.

**Risk tiers assess privileges and exposure**, not package names alone.

### 25.3. Do Not Turn Every CVE into an Unconditional Hard-Fail

If a vulnerability database is unreachable or a finding does not affect the product, policies need a **triage/exception path** so teams aren't driven to turn off scanners altogether. Still, never treat `scannerUnavailable` as `riskAccepted` for critical releases requiring that signal.

### 25.4. Gate on the Resolved Graph and Actual Artifact

Do not check only `package.json`. A rule barring `vulnerable-lib` must inspect the resolved graph, SBOM/deployed artifact per defined coverage, and optional/native dependencies where applicable.

### 25.5. Preventing Policy Drift

Monitor:

- Which CI jobs omit frozen installs?
- Which release images still reference mutable tags?
- Which repositories still use `uses: vendor/action@v2` in privileged workflows?
- Who holds permissions to edit policy exceptions and deployment admission configs?
- Did any artifact from an unapproved registry reach production?

A CI warning may be insufficient if changes can take alternate paths; enforce at the **deployment boundary** and runtime admission per the threat model.

## 26. Attack Tree: Paths for Untrusted Dependencies into Production

### 26.1. Potential Scenarios

```mermaid
flowchart TD
    GOAL["Attacker-controlled code executes<br/>in trusted build/production"]
    REG["Compromise package source"]
    RES["Manipulate resolution"]
    BUILD["Compromise build stage"]
    ART["Substitute artifact"]
    RUN["Load code at runtime"]

    GOAL --> REG
    GOAL --> RES
    GOAL --> BUILD
    GOAL --> ART
    GOAL --> RUN

    REG --> PUB["Publisher/account takeover"]
    REG --> MAINT["Malicious maintainer/release"]
    RES --> CONF["Dependency confusion / typosquat"]
    RES --> FLOAT["Floating versions / mutable tags"]
    BUILD --> SCRIPT["Install hooks / plugins / runner token"]
    BUILD --> REMOTE["Unverified remote installer"]
    ART --> TAG["Tag move / registry overwrite"]
    ART --> CI["Unapproved deploy identity"]
    RUN --> DYNAMIC["Plugin/runtime download"]
    RUN --> PLAT["Excessive runtime privileges"]
```

### 26.2. Specific Attack Chains

| Attack Path | Precondition | Defense |
| --- | --- | --- |
| Typosquatting | Developer picks lookalike package | Registry/source allowlist, publisher review |
| Dependency confusion | Internal namespace resolves publicly | Registry namespace routing, private ownership |
| Maintainer takeover | Publishing account compromised | Publisher provenance, source review, isolated builds |
| Malicious patch | Patch release embeds malware | Locks + integrity + candidate review + sandboxing |
| Git tag move | CI action uses `@v2` | Pin reviewed full SHA, keep update cadence |
| Container tag move | Deploy `:latest` | Pin approved digest and admission verification |
| Build script attack | Install scripts read secrets | Restricted CI runners, split validation/release identities |
| Compromised mirror | Mirror alters content/metadata | Verify expected digests/signatures and mirror admin SoD |
| Signature confusion | Accepting any valid signer | Expected issuer/identity/workflow policy |
| Provenance forgery | Build self-asserts trusted claims | Independent builder/attestation verification |
| Stale vulnerable pin | Fix exists without updates | Continuous monitoring, SLA/owner, patch pipeline |
| Runtime plugin load | App loads modules by URL | Disable/allowlist dynamic loading, verify digests |
| Rebuild drift | Production rebuilds after staging | Build once / promote digest |
| Rollback abuse | Reverting to old CVE version off-plan | Rollback approval/mitigation/deadline |

### 26.3. Residual Attack Surface Even with Locked Graphs

Locking the resolved graph still leaves:

- **Trusted-but-compromised exact artifacts:** pinned malicious packages.
- **Uncontrolled install scripts:** pinned code still executing during build.
- **Overprivileged build/runtime:** flawed/malicious code exceeding needed bounds.
- **Unknown CVEs** and undiscovered bugs.
- **External API/config drift** outside the package manager.
- **Artifact substitution** post-test if deployment references remain mutable.
- **Key/signer compromise** despite cryptographically valid signatures.

Defense in depth and anomaly detection remain necessary alongside pinning.

### 26.4. Limits of Trust-on-First-Use (TOFU)

If tooling fetches a package on first run and writes its hash to a lockfile, later "integrity verified" checks prove only that bytes did not change since **that first fetch**. If that initial fetch was compromised, the hash locks in the malicious artifact.

When onboarding new dependencies, require **publisher/source review, provenance, or independent trustworthy expectations** by risk tier rather than letting an attacker define the expected hash.

## 27. Exceptions and Emergencies

### 27.1. Why Governed Exceptions Are Necessary

In practice you may encounter:

- False-positive scanner alerts or unreachable vulnerabilities.
- Temporary registry outages.
- Urgent security patches needing deployment before slow test suites finish.
- Missing upstream fixes requiring temporary internal backports.
- Legacy dependencies lacking provenance metadata.
- Critical tools lacking content-addressed pinning support.

If a policy only says "fail everything" with no governed channel, teams end up disabling gates project-wide or scripting uncontrolled workarounds.

### 27.2. Recommended Exception Record

```yaml
# Sample exception request description, not a valid scanner config.
exceptionId: dependency-exception-901
packageOrArtifact: runtime.example.invalid/parser
affectedServices:
  - billing-api
currentVersion: "4.2.3"
reason: "candidate upgrade has blocking compatibility regression"
riskEvidenceRef: "review-2026-901"
compensatingControls:
  - "disable vulnerable parser entry point"
  - "restrict exposure at service boundary"
owner: security-and-service-owner
approvedUntil: "2026-12-20"
reassessmentRequired: true
```

Values are illustrative. Exceptions must bind to **exact artifact/version/CVE/service/deployment scope and expiration**, never `ignoreAllVulnerabilities=true`.

### 27.3. Prevent One Actor from Waiving All Controls

Depending on risk, critical exceptions should require independent security approval or incident command authorization. A PR author should not be able to waive gates and sign a release without oversight.

### 27.4. Fast Path for Exploited Vulnerabilities

An emergency path may look like:

```text
Verified urgent advisory
  -> security + service owner triage
  -> approved patch/source and digest
  -> minimal mandatory regression/integrity tests
  -> protected build + signed artifact
  -> controlled rollout with enhanced monitoring
  -> complete remaining verification + retrospective
```

Shortening review timelines can be acceptable in emergencies, yet **never disable artifact identity validation or accept arbitrary sources**. Pre-define which controls are non-overridable.

### 27.5. Expired Exceptions Must Be Enforced

A "7-day" exception must not auto-renew forever. Upon expiration:

- Reassess risk with fresh evidence.
- Check for new fixed versions or mitigations.
- Block releases per policy if risk remains unapproved.
- Escalate to owners with an update plan.
- Audit renewal/modification decisions rather than silently extending deadlines.

### 27.6. Registry Outages and Offline Builds

An integrity-checked offline mirror keeps builds running during public registry outages. Still, "offline" does not automatically guarantee:

- Mirror artifacts were not tampered with.
- CVE databases/update policies remain fresh.
- Runtime artifacts lack severe flaws.

Record mirror snapshot timestamps and security intelligence blind spots. For critical releases, decide based on risk and policy rather than assuming everything cached is safe just because it builds.

## 28. Monitoring and Forensic Evidence for Dependency Trust

### 28.1. Key Signals

| Signal / Metric | Question Answered |
| --- | --- |
| Deployed artifact digests | Which exact versions is production running? |
| Lockfile/source drift | Are unapproved dependencies outside the graph present? |
| Unsigned/unverified artifacts | Did any release bypass verification? |
| Mutable image tag usage | Do any deployments fail to lock digests? |
| Package registry source changes | Did a dependency unexpectedly switch publisher/registry? |
| Build script network egress | Did install hooks contact unfamiliar endpoints? |
| Unexpected release token use | Did a build job abuse publish/deploy privileges? |
| Vulnerable components by service | Which services still carry risky versions? |
| Dependency update lead time | Are critical patches lagging? |
| SBOM-to-artifact binding gaps | Do scans/reports match deployed artifacts? |
| Provenance verification failures | Are identity/source/build claims failing? |
| Exception count/age | Are temporary risks becoming permanent? |
| Post-upgrade auth/error anomalies | Did a new dependency alter security semantics? |
| Rollback to known-vulnerable digest | Did a rollback reintroduce exposure? |

### 28.2. Logging Admission Decisions

```json
{
  "eventType": "artifact.admission.decision",
  "requestId": "deploy-request-901",
  "artifactDigest": "sha256:<illustrative-digest>",
  "environment": "production",
  "sourceRepository": "trusted-org/billing-api",
  "buildWorkflow": "protected-release",
  "provenanceVerified": true,
  "policyVersion": "dependency-policy-v5",
  "decision": "ALLOW",
  "reasonCode": "ALL_GATES_PASSED",
  "deployerIdentity": "approved-deploy-controller",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

Illustrative event schema. A `provenanceVerified=true` field sent by a client **is not evidence**; it must originate from an authoritative verifier/control plane. Even an `ALLOW` event does not prove runtime actually runs that digest—reconcile against live deployment state.

### 28.3. Artifact Evidence Must Have Its Own Provenance

A scan/provenance report must:

- Bind to the **subject digest**, timestamp, and policy version.
- Be produced by a trusted scanner/verifier identity.
- Remain invariant to mutable tag shifts.
- Be re-inspectable during incidents even if origin registries change.
- Exclude secrets and full private repository credentials.

### 28.4. Runtime Network Behavior

A new dependency might start sending telemetry to unintended domains. Monitor **egress anomalies** per service/workload/endpoint class, while avoiding assuming every new call is malicious—it may be valid behavior needing review.

### 28.5. "Zero Alerts" Does Not Mean Secure

If scanners stop syncing feeds or CI skips verification, finding counts drop to zero. Monitor:

- Last successful scan and policy evaluation timestamps.
- Feed freshness.
- Artifact coverage.
- Verification failure counts and verifier health.
- Percentage of artifacts with SBOM/provenance.
- Unowned services or services never rebuilt periodically.

## 29. Incident Response for Suspected Dependency Compromise

### 29.1. Common Indicators

- Same package version showing altered digest/metadata.
- Disclosed compromise of a publisher or registry.
- Update introducing unexplained install scripts or network destinations.
- CI job exfiltrating tokens to unfamiliar domains.
- Production artifacts lacking matching reviewed digests/attestations.
- CI action tag silently repointed.
- Runtime process opening unexpected sockets or reading secrets post-update.
- Code execution from remote scripts outside allowed pipelines.

### 29.2. Structured Investigation

1. **Determine scope:** affected packages/versions/digests, services, builds, environments, deployment windows.
2. **Preserve evidence:** lockfiles/manifests, CI logs, resolved download metadata, artifact digests, SBOMs, provenance, runtime logs.
3. **Inspect origin:** publisher, registry changes, tag/commit history, advisory reliability.
4. **Determine execution window:** did the package run at install/build, test, or production? Which credentials could it read?
5. **Contain spread:** quarantine candidate/package, block new installs/promotions per runbook.
6. **Restrict privileges / rotate:** revoke/rotate potentially exposed tokens/keys; audit CI/runtime IAM.
7. **Rollback / forward fix:** select known-good artifacts and mitigations; never rebuild blindly from floating dependencies.
8. **Controlled scan/rebuild:** verify graphs, sources, provenance, side effects, and actual runtime digests.
9. **Reconcile exfiltration / business impact:** inspect network egress, logs, object/artifact access, and authz changes.
10. **Post-incident:** add tests/gates, update owners, review mirror/registry/CI trust boundaries.

### 29.3. Distinguishing Package Compromise from Ordinary CVEs

A parser library CVE triggers when attackers send malicious input; a malicious package can **actively exfiltrate secrets inside its install script during CI build**. Response cannot stop at "upgrade library and deploy" if CI tokens leaked.

### 29.4. When Expected Digests Mismatch

Never update expected hashes blindly to turn a pipeline green. Determine:

- Was the artifact altered in the registry?
- Was the registry/mirror source right?
- Did platform-specific bytes differ?
- Was the lockfile/manifest modified?
- Was the download truncated/corrupted?
- Was signer/verification metadata targeting the wrong version?

Accept a new digest only through the **reviewed update workflow** with evidence; never automate away mismatches as onboarding steps.

### 29.5. Incident Declarations Require Evidence

A checksum mismatch does not automatically prove malicious intent; corruption or faulty caches happen. Conversely, a verified signature does not rule out signer compromise. Keep **suspected/confirmed/unverified** states explicit in incident reports.

## 30. Migration: From Floating Dependencies to Pinned, Maintained Releases

### 30.1. Inventory and Classification Phase

1. Catalog **runtime, build, CI, container, toolchain, IaC, and remote scripts**.
2. Reconcile source manifests, resolved graphs, and deployed artifacts.
3. Classify package sources (public/internal/vendor), privileged execution, and accessible data.
4. Record current versions/digests and unowned components.
5. Identify vulnerability findings and supported upgrade paths.

### 30.2. Prioritize High-Risk Entry Points First

If a mutable CI action holds deployment secrets, pinning and restricting privileges may outrank minor UI updates. If an app runs an actively exploited CVE on a public endpoint, mitigate it immediately without waiting for a "company-wide pinning program."

### 30.3. Pinning and Frozen Builds

1. Choose one lock/resolver strategy per ecosystem/workspace.
2. Resolve from approved registries/mirrors.
3. Review integrity and origin.
4. Commit manifests, lockfiles, and toolchain pins.
5. Enforce clean/frozen installs in CI and fail on drift.
6. Pin containers, CI actions, and remote binaries.

### 30.4. Moving Artifacts into Protected Promotion

- Build using least-privilege identities.
- Generate digest-bound SBOMs and provenance.
- Verify source/policy and sign per trust model.
- Promote the exact artifact digest from staging to production.
- Establish deployment admission and runtime drift monitoring.

### 30.5. Establishing Update Cadence

- Assign dependency/package owners per service.
- Configure update bots with reviewable PR scopes.
- Enforce risk-based security deadlines.
- Maintain canary/rollback processes.
- Require expirations and owners for exceptions/waivers.
- Conduct periodic audits of dependency graphs and build inputs.

**Pinning without cadence inevitably goes stale.**

### 30.6. Safely Migrating Legacy Dependencies

A 10-year-old project may rely on old versions lacking release metadata or lockfiles. Do not generate a lockfile via an arbitrary `npm install` in CI and bless it as an approved baseline. Instead:

1. Reconstruct the current resolved graph from the running environment/release.
2. Review source/artifact identities and retrievability.
3. Create a baseline lock documenting provenance and uncertainty.
4. Test compatibility, migrations, and security fixes in phases.
5. Transition from known-good artifacts to maintained versions.

### 30.7. Migration Rollbacks Must Not Revert to "Latest"

If a frozen build fails, fix the exact lockfile/resolver or roll back the toolchain to an approved version; never delete lockfiles and run open-range installs on protected CI to "recover quickly."

### 30.8. Evidence of Migration Completion

More than a paper checklist is required:

- Resolved graphs have locks/integrity enforced in CI.
- Source/registry/namespace policies are enforced.
- Build tools, CI actions, and containers are pinned and reviewed.
- Artifact signing/provenance/admission match deployed digests.
- Update/exception processes have clear owners.
- Critical CVEs and known malicious releases are triaged.
- Negative tests prove pipelines block drift/tampering and never fail open.

## 31. Test Matrix for Pinning and Safe Updates

**Definition of PASS:** not merely "CLI printed success." Verify the **actual dependency/artifact used**, confirm lockfiles were not silently altered, unauthorized sources are rejected, and no production side effects occur when gates fail.

### 31.1. Negative Tests: Resolution and Trust Sources

| # | Scenario | Invariant to Prove |
| --- | --- | --- |
| 1 | Manifest changed without updating lockfile | Frozen install FAILS without mutating lockfile |
| 2 | Lockfile contains package version violating policy | CI policy FAILS |
| 3 | Lockfile switches registry from private to public | Source policy blocks / requires review |
| 4 | Private namespace resolves to public package of same name | Dependency confusion control blocks |
| 5 | Package name resembles an approved dependency | Source/publisher review flags |
| 6 | Tarball bytes differ from integrity hash in lockfile | Install/integrity verification FAILS |
| 7 | Attacker swaps package and expected hash in unreviewed PR | Review/provenance/source gate refuses auto-acceptance |
| 8 | Transitive dependency outside allowlist appears | Graph-diff policy FAILS |
| 9 | Dev-only package has install hook reading CI env | Runner lacks prod secrets; security test catches |
| 10 | Package installed via `npm install` re-resolves in release CI | CI frozen-install gate FAILS |
| 11 | pnpm lock disagrees with workspace manifest | `--frozen-lockfile` FAILS |
| 12 | Wrong pip hash | `--require-hashes` FAILS |
| 13 | Missing pip hash or unpinned dep in hash-checking mode | Install FAILS per policy |
| 14 | Python sdist pulls unapproved build dependency | Build-isolation/source policy blocks |
| 15 | Gradle dynamic version appears in protected release | Dependency lock/policy gate catches |
| 16 | Gradle verification metadata mismatches artifact | Verification FAILS |
| 17 | Gradle plugin source shifts to unapproved repo | Plugin repository policy blocks |
| 18 | Maven parent/BOM/plugin version changed unreviewed | Effective build diff/review gate catches |
| 19 | Maven snapshot artifact replaced under same coordinate | Snapshot changing-module policy blocks/flags |
| 20 | Go `replace` points to external local path | CI reproducibility/source policy FAILS |
| 21 | Go private module fetched via unapproved public proxy | Registry/proxy policy blocks |
| 22 | Cargo Git dependency points to mutable branch | Lock/review/source policy flags |
| 23 | Build uses unapproved toolchain version | Toolchain verification FAILS |
| 24 | Install script attempts to read `PROD_DEPLOY_TOKEN` | Secret absent in PR/test jobs |
| 25 | Public registry down; tool falls back to arbitrary URL | Source policy FAILS; does not fail open |

### 31.2. Negative Tests: Artifacts, Provenance, and CI

| # | Scenario | Invariant to Prove |
| --- | --- | --- |
| 26 | Docker base tag `:latest` in release | Policy requiring digest → FAILS |
| 27 | Pinned image index resolves to unpermitted platform | Platform manifest/admission policy blocks |
| 28 | Dockerfile `apt-get install` pulls newer package on rebuild | Build input/reproducibility gate catches |
| 29 | CI action uses `@v2` in privileged job | Full SHA policy blocks |
| 30 | Action SHA changed to unreviewed commit | Source review/provenance gate blocks |
| 31 | Pinned action fetches unhashed remote script | Egress/source policy and review catch |
| 32 | Untrusted PR script accesses production release token | Token absent at that trust boundary |
| 33 | PR bot self-approves and merges when human review required | IAM/branch policy blocks |
| 34 | Build plugin attempts to upload source/secrets externally | Network egress/secret isolation blocks or alerts |
| 35 | Builder signs artifact outside protected release workflow | Signer identity/workflow policy DENIES |
| 36 | Attestation carries valid signature from wrong signer | Identity verification FAILS |
| 37 | Attestation subject is D1, deploying artifact D2 | Admission FAILS |
| 38 | Provenance claims wrong source repo or commit | Provenance policy FAILS |
| 39 | Valid signature yet untrusted builder identity | Provenance policy DENIES |
| 40 | Artifact manifest/hash fetched from same attacker-controlled host | Trusted expectation policy rejects auto-trust |
| 41 | Docker registry tag repointed after staging | Deploys exact D1, never fetches D2 |
| 42 | Production rebuilds from floating deps instead of promoting D1 | Release policy rejects untested D2 |
| 43 | Artifact swapped after scan and before deploy | Digest verification/admission blocks |
| 44 | Deployment controller accepts unsigned digest | Policy gate DENIES when signature required |
| 45 | Self-declared `approved=true` security exception | Only authority-approved records accepted |
| 46 | Maintainer disables policy check in PR | Branch/deployment boundary still enforces |
| 47 | CI fails security step yet artifact still publishes to prod | Protected promotion blocks |
| 48 | Remote installer downloaded over HTTPS fails hash check | Never executes |
| 49 | Mirror holds quarantined old artifact | Quarantine/policy denies install/promotion |
| 50 | Release artifact lacks digest-bound SBOM | Gate fails when SBOM required by policy |

### 31.3. Negative Tests: Updates, Exceptions, and Runtime

| # | Scenario | Invariant to Prove |
| --- | --- | --- |
| 51 | Patch update alters TLS verification defaults | Security regression test catches |
| 52 | HTTP client update leaks auth header on redirect | Auth propagation/egress test FAILS |
| 53 | Parser update accepts oversized input | Fuzz/integration/limit test catches |
| 54 | Runtime plugin downloads executable from unknown URL | Runtime network/dynamic-code policy blocks |
| 55 | Startup script downloads `latest` inside production container | Runtime supply-chain gate blocks |
| 56 | Critical CVE has fix yet owner fails to triage within SLA | Risk tracking alerts/escalates |
| 57 | Vulnerability exception expires | Stops bypassing policy |
| 58 | Exception for service A reused on service B | Scope binding DENIES |
| 59 | Waiver for CVE X used to suppress CVE Y | Exact advisory/scope validation catches |
| 60 | Release scanner unavailable; pipeline marks risk=0 | Failure policy blocks / requires authority |
| 61 | Canary shows security/authz regression yet auto-promotes | Promotion gate blocks |
| 62 | Rollback to digest carrying actively exploited CVE without mitigation | Protected rollback review/gate blocks |
| 63 | New release runs digest absent from deployed inventory | Runtime drift alert fires |
| 64 | SBOM covers only source graph, missing OS packages required by policy | Coverage gate FAILS |
| 65 | Unused vulnerable library marked affected without evidence | Triage requires scope/reachability evidence |
| 66 | VEX "not affected" from untrusted issuer | Does not auto-dismiss finding |
| 67 | Signing key rotates yet verifier lacks valid trusted identities | Fails securely; structured rotation |
| 68 | Deploy path bypasses admission (manual `kubectl`/tag) | Runtime/cluster policy blocks |
| 69 | Policy checker silent for a week reporting 0 findings | Verifier heartbeat/freshness alert fires |
| 70 | Internal package lookalike public collision via registry fallback | Namespace resolution gate catches |
| 71 | Parent update silently adds transitive native library | Graph/SBOM delta and review catch |
| 72 | Build artifact embeds plaintext CI secrets | Secret scan and build isolation FAIL |
| 73 | Signed artifact built from unapproved commit | Provenance source policy DENIES |
| 74 | Vendor account takeover publishes malicious hotfix | Intake quarantine, review, and blast-radius controls limit damage |
| 75 | CI action tag `v2` moves to new commit, workflow uses full SHA | Executed SHA remains unchanged |

### 31.4. Positive Tests

1. Installs exact locked graph from trusted registry in a clean runner without mutating the lockfile.
2. Exact direct/transitive packages match expected checksums and source policies.
3. Valid dependency PR changing version and lockfile surfaces an inspectable graph diff.
4. Package artifact matching approved source, expected hash, and signature is accepted.
5. Untrusted PR runs unit tests without requiring production secrets.
6. Protected release emits artifact digest, SBOM, and attestation for the **exact same subject**.
7. Staging and production deploy the **exact same digest** with zero rebuild drift.
8. Canary monitors metrics and promotes only after required checks pass.
9. Valid security patch fixes confirmed vulnerability without breaking authz behavior.
10. Time-bound scoped compensating controls apply when upgrades are blocked.
11. External registry outage does not cause releases to pull out-of-policy packages.
12. Approved mirror cache supports reproducible-style builds within defined bounds.
13. CI action updates from SHA A to B via reviewed PR without expanding workflow permissions.
14. Container base digest updates are scanned for OS/system packages per platform.
15. Valid key/signing identity rotations still verify historical releases within retention.
16. Runtime monitoring confirms nodes run approved digests.
17. Rollback uses a known-good digest with documented risks/mitigations if old CVEs exist.
18. Quarantined registry packages are barred from protected builds.
19. Complete SBOMs per coverage policy capture native, transitive, and OS components.
20. Update workflow resolves high-risk CVEs promptly without disabling verification gates.

### 31.5. Integration Tests Instead of Regex Checks Alone

A rule `image != ":latest"` catches only one tag while missing `:stable`, mutable semver tags, or installers outside the Dockerfile. Tests must verify **actual deployment digests** and policy sources.

Similarly, grepping YAML for `npm ci` does not prove another workflow isn't running `npm install` with a mutable graph and production tokens.

### 31.6. Sample Pseudo-Test for Artifact Provenance

```ts
describe("production artifact admission", () => {
  it("rejects artifact with mismatched attestation subject", async () => {
    const candidate = await fixtureImage({
      imageDigest: "sha256:digest-D2"
    });
    const attestation = await fixtureTrustedAttestation({
      subjectDigest: "sha256:digest-D1",
      sourceRef: "trusted-org/billing-api",
      workflow: "protected-release"
    });

    const decision = await admissionSandbox.evaluate({
      candidate,
      attestation,
      environment: "production"
    });

    expect(decision.allowed).toBe(false);
    expect(await deploymentSandbox.numberOfCreatedPods()).toBe(0);
  });

  it("rejects an untrusted registry even with a valid checksum", async () => {
    const packageArtifact = await fixtureArtifact({
      source: "unapproved-registry.example.invalid",
      checksumValid: true
    });
    const decision = await intakeSandbox.evaluate(packageArtifact);
    expect(decision.allowed).toBe(false);
  });
});
```

**Pseudocode:** Fixture methods and digest strings are hypothetical, not real sha256 hashes. Tests must execute actual policy verifiers/admission controllers in appropriate sandboxes. A mock hardcoding `decision.allowed=false` proves nothing about production enforcement.

### 31.7. Verifying End-to-End Content Addressing

Verify the chain:

```text
Build output digest D1
  == scan subject digest D1
  == SBOM subject digest D1
  == attestation subject digest D1
  == staged image digest D1
  == admission/production digest D1
```

Across multiple architectures, platforms, or artifact formats, policies must map identities accurately (index vs. manifest digest, layers vs. image digest, normalized build outputs); never compare two semantically different hashes and misdiagnose a mismatch.

## 32. Fault Injection in the Dependency Update Pipeline

### 32.1. Failure Points to Drill

```text
T1: Registry times out before downloading package
T2: Registry returns artifact bytes differing from expected checksum
T3: Mirror serves cached package that was revoked/quarantined
T4: Lockfile altered after PR review
T5: Package install script runs while runner lacks trusted network
T6: Build succeeds, SBOM generation fails
T7: SBOM succeeds, provenance signer unavailable
T8: Signature generated for D1, published artifact swapped to D2
T9: Attestation fetch times out at deployment controller
T10: Deployment tag repointed between admission and image pull
T11: Canary metrics/telemetry unavailable
T12: Canary exhibits high errors or unauthorized network egress
T13: Production rollout halfway across nodes; deployment controller crashes
T14: Rollback artifact registry offline or old key rotated
T15: Scanner/advisory feed stale yet pipeline reports zero findings
T16: Security exception TTL expires while release is pending
T17: CI runtime image changes with zero source changes
T18: Signer key/identity suspected compromised post-deployment
T19: Compromised bot opens flood of PRs against critical dependencies
T20: Transitive dependency yanked/unpublished on public registry
```

### 32.2. Pending or Denied Must Never Convert into Trust

When a mandatory verification service is unavailable, the state is **PENDING/UNVERIFIED**, never `ALLOW`. Define emergency exception policies with authority and evidence; never pass arbitrary code simply because a verifier timed out.

### 32.3. Retries Must Preserve Artifact Identity

If publish times out after the registry received the artifact:

- Verify whether the object/digest already exists.
- Retry using stable artifact IDs/checksums where supported.
- Never rebuild from floating dependencies and overwrite the same release tag.
- If bytes differ, treat as a conflict and investigate.

### 32.4. Mid-Rollout Deployment Failures

If one region runs D1 and another runs D2, audit/inventories must reflect reality rather than reporting `completed` just because the controller accepted the rollout command. Rolling back or forward must verify compatibility and data written during mixed states.

### 32.5. Canary Missing Telemetry Is Not PASS

If the metrics collector dies, a canary reporting zero errors does not prove stability. Require health/cadence signals and missing-metric rules; hold canary promotion until sufficient observations are collected per risk policy.

### 32.6. Testing Signing Identity Rotation

Valid new signer keys/identities must enter trust policies via review. Test that old releases still verify, new releases with the new identity verify, and revoked signers can no longer produce accepted artifacts. Signing-time and revocation semantics must align with technology and policy.

## 33. Practice Exercise: Dependency Update Compromises Build

### 33.1. Context

A SaaS company operates a billing and reporting service:

```text
Web + REST API
       |
       v
  Billing Service (Node.js)
       |
       +-- invoice-parser npm package
       +-- HTTP client
       +-- PostgreSQL DB
       +-- KMS payment token

CI:
  GitHub Actions workflow (uses: vendor/action@v2)
  Node/npm version selected by runner image
  npm install (not npm ci)
  build container with FROM node:latest
  docker push registry.example.invalid/billing:latest
  deploy billing:latest to production

Dependency Sources:
  public npm registry and one private namespace
  a remote shell installer for PDF generator
  no approved registry/mirror policy
```

The team observes:

1. `package.json` declares `invoice-parser: ^4.2.0` with no committed lockfile.
2. `invoice-parser` receives patch `4.2.9` after a maintainer account takeover.
3. The patch adds an install script posting selected environment variables externally.
4. CI runners can read production deployment tokens even during PR validation.
5. Staging built `4.2.7`, while production built `4.2.9` the next day.
6. Docker base uses `:latest`; OS packages differ across builds.
7. GitHub Action `@v2` can shift to new commits without any team PR.
8. Remote PDF installer runs over HTTPS with no checksum/signature pin.
9. Registry permits mutable `billing:latest`, which production always pulls.
10. Scanners run only after packages install and install scripts execute.
11. Build scripts hold artifact-push and production-deploy privileges.
12. Artifact scans attach to tags, never recording digests.
13. No SBOM or source-to-build attestations exist.
14. Vulnerability bot auto-merges patch PRs into `main` even for sensitive packages.
15. Reviewers check only direct package versions, ignoring transitive graphs.
16. An internal package shares a name similar to a public package with loose namespace config.
17. Production containers hold broad network egress and overprivileged DB credentials.
18. Team rule: "if CI FAILS on security scan, temporarily disable scan to deploy."
19. A fixed CVE in the HTTP library remains permanently ignored.
20. Recovery rebuilds old tags from source rather than storing known-good digests.
21. `amd64` and `arm64` image manifests differ, yet dashboards inspect only tags.
22. KMS key rotation broke verification of historical attestations for some verifiers.
23. Canary monitors only HTTP 500s, ignoring authz shifts and outbound egress.
24. Nobody holds an authoritative inventory of "exact versions running per region."

### 33.2. Tasks

1. Map **trust boundaries** across developer → registry → resolver → CI runner → artifact registry → admission → production.
2. Identify **at least 15 risks** classified by: resolution, publisher trust, install/build execution, artifact identity, deployment, and operational maintenance.
3. Distinguish exact direct pins, lockfiles, digests, signatures, and provenance in this scenario.
4. Propose how to preserve graph and **transitive integrity** for the Node service.
5. Select runtime/compiler/toolchain/container/CI action pins matched to the threat model.
6. Design ingress/egress for install/build runners: no production secrets, network allowlists, or sandboxes.
7. Separate CI PR validation from protected signing/release deployment.
8. Design private namespace routing to block dependency confusion.
9. Propose policy for the remote PDF generator: downloaded bytes, expected source, and verification.
10. Design digest-bound SBOMs, provenance, and checksums.
11. Design an admission policy mandating approved source/signer/build workflow and exact artifact digest.
12. Triage `invoice-parser 4.2.9`: installed scope, install-time execution, potentially exposed credentials.
13. Propose credential rotation and incident containment if CI tokens saw anomalous usage.
14. Design rollback to known-good digests without rebuilding from floating dependencies.
15. If the old digest carries another critical CVE, choose mitigations and rollback windows.
16. Design canary metrics for authz, outbound network, latency, business correctness, and memory.
17. Write at least 15 negative tests and 6 positive tests.
18. Design an exception workflow for emergency patches when scanner/provenance services are offline.
19. Define update cadences for runtime deps, build plugins, actions, and container base images.
20. Write an ADR choosing among "floating latest, no lock," "pin forever," and "reviewed immutable artifacts + continuous updates."

### 33.3. Solution Guidance: Protected Build Path

```mermaid
flowchart TD
    SRC["Reviewed source commit<br/>+ manifest/lock"]
    INTAKE["Restricted dependency intake<br/>verified registry + integrity"]
    BUILD["Ephemeral isolated builder<br/>no production secrets"]
    TEST["Security + integration<br/>+ privacy + authz tests"]
    SBOM["SBOM + provenance subject D"]
    IMG[("Immutable image digest D")]
    SIGN["Protected release signing identity"]
    STAGE["Staging digest D"]
    CAN["Canary digest D"]
    ADMIT["Production admission<br/>validate digest + claims"]
    PROD["Production running digest D"]

    SRC --> INTAKE
    INTAKE --> BUILD
    BUILD --> TEST
    TEST --> IMG
    IMG --> SBOM
    SBOM --> SIGN
    SIGN --> STAGE
    STAGE --> CAN
    CAN --> ADMIT
    ADMIT --> PROD
```

**Pinning:** Manifest specifies exact direct versions, committed npm lockfile, and `npm ci` in CI. Base and production images use reviewed digests; CI actions use full commit SHAs; toolchain versions are governed. Every external binary verifies expected bytes and publisher/origin.

**Registry:** Internal scopes resolve strictly to approved internal repos with no arbitrary fallback. Intake verifies registry URLs, artifact integrity, and publish identity/provenance by risk. Adding packages or changing publishers requires review.

**CI permissions:** PR validation cannot view deploy tokens, KMS release keys, or DB credentials. Build runners are ephemeral with network/FS bounds. Release signing and deployment run in separate steps accepting only reviewed sources and verified artifacts.

**Attestation:** Sign claims binding artifact D, source commit, and trusted builder workflow; production admission validates **expected identity and D**, never just "a signature exists."

**Operations:** Monitor artifact digests across all regions/platforms, transitive CVEs, policy drift, exception TTLs, build network anomalies, and signing/registry changes.

### 33.4. Sub-Scenario 1 — Version Pinned, Yet Publisher Compromised

Pinning `4.2.9` and its hash ensures builds consistently pull **the exact compromised version**. Therefore you still need:

- Source/publisher provenance and change reviews.
- Secret-free sandboxes when install hooks run.
- Behavior/network monitoring.
- Incident response, credential rotation, and quarantine.
- Evidence-backed package rollback or replacement.

Conclusion: **pinning prevents unintended drift; it does not eliminate malware already present in the selected version**.

### 33.5. Sub-Scenario 2 — Staging D1, Production D2

Even if staging tests PASS, if production rebuilds using `^4.2.0` and `:latest`, the resulting D2 must be treated as a separate release. The right approach is to **promote D1**, verify digest at admission/runtime, or fully re-test and attest D2. Never borrow D1's test results for D2.

### 33.6. Sub-Scenario 3 — Urgent Patch Needed, Scanner Disconnected

Do not disable all security gates. A sound workflow can:

1. Confirm advisory/fix from vetted sources.
2. Use approved mirrored artifacts alongside active integrity/provenance verification.
3. Preserve mandatory safety tests and protected release identities.
4. Issue an exception for the **single missing signal**, bound to exact digest, owner, and expiration if policy allows.
5. Limit rollout cohort and heighten monitoring.
6. Re-evaluate with the scanner upon recovery, close the exception, and retain audit records.

If policy forbids bypassing a critical verifier, hold pending and apply operational mitigations.

### 33.7. Post-Fix Proof Requirements

Teams must submit more than a screenshot of "CI green." Prove:

```text
Runtime graph       == approved lock/source set
Built artifact      == digest D
Scanned artifact    == digest D
Attested artifact   == digest D
Staged artifact     == digest D
Production artifact == digest D
Release identity    == expected protected builder/deployer
Rollout             == controlled and observable
Rollback target     == known approved artifact
Exceptions          == scoped and time-bound
```

## 34. Sample Architecture Decision Record (ADR)

```text
ADR-146: Pin Dependencies, Verify Provenance, and Update Under Control

Context:
- Billing SaaS relies on npm libraries, transitive packages,
  build plugins, container base images, GitHub Actions, remote
  scripts, and private registry packages.
- Version ranges, mutable tags, and rebuilds between staging/prod
  cause artifact bytes to drift outside review.
- Publisher compromise, dependency confusion, install hooks, and
  overprivileged CI expand the supply-chain attack surface.
- Freezing dependencies indefinitely builds CVE/EOL backlogs.
- Security fixes must reach production promptly with rollback plans,
  integrity/source validation, and auditing.

Objectives:
- Source, resolved dependency graph, toolchain, build artifact, and
  deployed image carry verifiable identity/checks.
- Untrusted dependency code never runs alongside production secrets.
- Package sources/registry namespaces cannot shift without review.
- Security updates follow risk with compatibility verification.
- Production runs the exact artifact digest verified/attested in staging.
- Never fail open when verification/scanners are unavailable.

Decision:
- Enforce exact direct pins, committed lockfiles, frozen installs on
  controlled toolchains, and integrity checks for resolved graphs.
- Namespace-based registry routing/allowlists, managed internal mirrors,
  and review of publisher/source and transitive dependency changes.
- Treat build plugins, code generators, OS packages, CI actions, and
  remote binaries as security dependencies matching execution privilege.
- Pin container base and production images by approved digest;
  privileged CI actions use reviewed full commit SHAs.
- Untrusted PR/install/build code runs in ephemeral restricted runners
  without deploy/KMS/customer secrets or wildcard egress.
- Protected release builders emit immutable artifact D, SBOM, and
  provenance/signatures bound to exact digest D and approved commit.
- Deployment controllers verify artifact digest, expected signer/build
  workflow/issuer/source/attestation policy prior to promotion.
- Build once, stage-test D, canary D, and promote D;
  never rebuild production from mutable graphs post-staging.
- Scan/triage CVEs by vulnerability validity, reachability, exploitation
  evidence, exposure, support status, and mitigations.
- Update bots only propose reviewable PRs; auto-merge restricted by risk
  tier with mandatory policy/test gates and protected releases.
- Emergency exceptions require owner, scope, artifact/CVE identity,
  rationale, approved expiry, and independent security review if critical.
- Artifact/runtime inventory and drift monitoring verify live digests,
  vulnerable components, provenance freshness, and overrides.
- Rollbacks target known-good digests with risk review; never revert to
  floating dependency rebuilds or disable security controls.
- Maintain negative/integration/fault tests for registry/publisher
  substitution, lock drift, tampering, signer confusion, CI privileges,
  canary regressions, exception TTLs, and verifier outages.

Alternatives Rejected:
- Using ^ranges, latest tags, and unlocked npm install in releases.
- Keeping lockfiles alone and assuming dependencies cannot be malicious.
- Trusting hashes fetched first time from unverified origins.
- Accepting signatures from any arbitrary signer.
- Running untrusted PRs with production deployment credentials.
- Rebuilding from main on production promotion instead of using D.
- Pinning all dependencies forever with no patch cadence.
- Auto-upgrading/auto-deploying every new version without behavior review.
- Bypassing all security scans and provenance checks on network errors.

Trade-offs:
- Requires maintaining manifest/lock/toolchain/image/CI/action updates.
- CI incurs extra time for verification, graph review, SBOM/provenance, tests.
- Full reproducibility depends on toolchain/platform/inputs, possibly
  requiring phased adoption with documented gaps.
- Retaining immutable artifacts/known-good rollbacks consumes storage.
- Scan/advisory false positives and missing metadata require exception
  workflows that can impact release SLAs.
- Security patches may occasionally require major migrations and canaries.
- Key/signing identity rotation requires trust-policy maintenance.

Acceptance Criteria:
- Protected builds fail on lock mismatch, integrity mismatch, or
  out-of-policy registry sources.
- Production/base image references and privileged CI actions pin to
  approved digests / full commit SHAs.
- Untrusted PR jobs and install hooks cannot read production credentials
  or self-deploy.
- Artifact D passes source/provenance/signer identity checks; SBOM, scan,
  staging, and production share the exact subject digest.
- Unmatched signer identity/workflow, missing attestation, or digest
  mismatch results in admission DENY per policy.
- Triage/update plans exist for critical vulnerable components alongside
  dependency source/maintainer change reviews.
- Canaries detect authz/availability/privacy regressions and block
  auto-promotion when metrics are missing or tests fail.
- Exceptions enforce owner/scope/TTL and prevent bots from waiving gates.
- Rollbacks use approved artifacts and mitigate known-exploited CVEs.
- Runtime audits/monitors detect unauthorized artifact deployments and
  drift among repo locks, released D, and live running images.

Residual Risks:
- Exact, signed, reproducible artifacts can still harbor malicious
  source or unknown vulnerabilities.
- Signer/builder/registry account compromise can break assumptions;
  requires SoD, monitoring, short-lived identities, and incident playbooks.
- Dynamic runtime plugins, OS/platform drift, and third-party services
  require separate policies outside pinned build graphs.
- Canaries cannot guarantee detection of covert data exfiltration.
- Keeping older versions during rollback carries risk needing mitigation
  and bounded remediation timelines.
```

## 35. Review Checklist for Pinning Versions and Safe Updates

### 35.1. Inventory and Scope

- [ ] Direct/transitive runtime dependencies are inventoried per service/environment.
- [ ] Build plugins, codegen, package managers, compilers/toolchains, and CI actions are inventoried.
- [ ] Container base/system packages and image artifact digests are managed.
- [ ] Remote scripts/binaries, IaC modules, SDKs, and dynamic runtime plugins are inventoried.
- [ ] Every dependency/source has an owner, purpose, exposure, and risk tier.
- [ ] Private/public registry namespaces and mirror routing are clearly documented.
- [ ] Resolved graphs/SBOMs bind to the exact service, platform, and artifact digest.
- [ ] Deployed runtime inventory verifies real digests, not just Git tags or version strings.
- [ ] New publishing sources or maintainer ownership changes trigger reviews.
- [ ] Runtime-fetched data/model/policy artifacts are not confused with build-locked packages.

### 35.2. Pins, Lockfiles, and Toolchains

- [ ] Direct packages follow approved constraints; release graphs are explicitly resolved/locked.
- [ ] Lockfiles are committed/reviewed with manifests and never mutated on protected CI.
- [ ] CI enforces clean/frozen installs per ecosystem and fails on lock mismatches.
- [ ] Integrity hashes verify against trusted expectations rather than blind TOFU bootstrapping.
- [ ] Transitive changes/additions are reviewed by risk tier.
- [ ] No dynamic/`latest` dependencies exist outside approved exceptions.
- [ ] Build plugins, parent BOMs, procedural macros, and install scripts are assessed as executable dependencies.
- [ ] Toolchain/runtime/compiler versions or artifact digests are governed.
- [ ] Native/system dependencies and optional platform packages sit within coverage policies.
- [ ] No conflicting lockfiles allow conditional resolver divergence.
- [ ] Local Git replacements/forks document provenance, commits, and intent.
- [ ] Multi-arch image indexes and per-platform manifests verify target platforms accurately.

### 35.3. Source Integrity and Provenance

- [ ] Registry sources/publishers are verified; private namespaces do not fall back publicly.
- [ ] Package integrity metadata and checksums verify inside protected processes.
- [ ] Unpinned/unreviewed remote installers do not run in release pipelines.
- [ ] Vulnerability/license/source reviews extend beyond direct dependencies.
- [ ] Where signatures are used, verifiers enforce expected signer/issuer/identity policies.
- [ ] Attestations bind **actual artifact digests** and expected sources/workflows.
- [ ] Build identity/provenance claims are checked by an authority separate from untrusted payloads.
- [ ] Signing key/identity rotation and revocation have runbooks and historical verification tests.
- [ ] SBOMs generate from actual builds/artifacts with stated coverage and digest linkage.
- [ ] Matching signatures/hashes are never treated as proof that "code contains no malware."
- [ ] Trusted mirrors/quarantines have owners, integrity policies, and import provenance.
- [ ] Artifact registries restrict overwrites/repointing and audit control-plane actions.

### 35.4. CI/CD and Runtime Privileges

- [ ] PR validation runs with minimal read-only permissions and zero production secrets.
- [ ] Install/build scripts lack network/secret privileges beyond necessity.
- [ ] Build runners are ephemeral/isolated appropriately; untrusted forks never touch release credentials.
- [ ] Privileged CI actions pin full reviewed commit SHAs rather than moving tags.
- [ ] Workflow permissions and environment protections are reviewed, including manual deploy paths.
- [ ] No `DISABLE_SECURITY_CHECKS=true` shortcuts exist outside approved exceptions.
- [ ] Protected builders produce artifacts while separate trusted identities sign/promote.
- [ ] Tests, scans, attestations, and admission all bind to the **exact artifact digest D**.
- [ ] Staging→production promotes D rather than rebuilding from mutable dependencies.
- [ ] Deployment admission blocks unexpected source/registry/digest/signature failures.
- [ ] Runtime containers/workloads run with least privilege and egress restrictions.
- [ ] Dynamic plugins and remote code downloads are blocked or policy-verified.
- [ ] No single CI user, bot, or token can unilaterally bypass all gates.

### 35.5. Update and Vulnerability Workflow

- [ ] Inventory reconciles deployed versions against fresh vulnerability/advisory feeds.
- [ ] Risk triage considers affected versions, exploit paths, exposure, reachability, and business impact.
- [ ] SLAs/owners exist for critical CVEs and actively exploited advisories per policy.
- [ ] "Not affected" claims carry evidence (scope/backport/reachability), not mere self-tagging.
- [ ] CVE tooling is not expected to catch all malicious dependencies or zero-days.
- [ ] Candidate updates check registry, publisher, transitive graph, install scripts, and compatibility.
- [ ] Update bots open PRs with diffs, tests, and reviews without publish/deploy authority.
- [ ] Auto-merge is bounded by risk tier; privileged build/security deps enforce commensurate gates.
- [ ] Overrides/forks/backports track owners/expiries, integration tests, and removal plans.
- [ ] Missing fixes trigger mitigations, replacements, or reassessment instead of infinite ignores.
- [ ] Major security patches include migration/canary plans where needed to reduce exposure.

### 35.6. Rollout, Rollback, and Availability

- [ ] Functional and security regression tests cover trust boundaries and data flows.
- [ ] Canary/gradual rollouts define success criteria, metrics, and traffic cohorts.
- [ ] Monitoring tracks authz, TLS, outbound egress, and data correctness—not only HTTP 500s.
- [ ] Promotion requires sufficient telemetry; "zero errors" from a dead verifier never counts as PASS.
- [ ] Runtime digest inventory verifies all nodes/regions/platforms post-rollout.
- [ ] Known-good rollback digests, SBOMs, and provenance remain retained appropriately.
- [ ] Rolling back to vulnerable versions assigns a risk/mitigation owner and deadline.
- [ ] Rollbacks never rebuild from floating dependency graphs.
- [ ] Security exceptions document owner, scope, affected CVE/artifact, rationale, and expiry.
- [ ] Registry/scan/provenance outages trigger safe failure policies without failing open.
- [ ] Playbooks cover quarantining suspect artifacts and rotating potentially exposed credentials.
- [ ] Evidence preserves builder/signer/deployer identities and policy/permission change audits.

### 35.7. Testing, Monitoring, and Governance

- [ ] Negative tests prove hash mismatches, lock mismatches, and registry substitutions fail.
- [ ] Tests cover dependency confusion, typosquatting, and private namespace routing.
- [ ] Tests verify third-party action mutable tags, bad SHAs, and CI secret isolation.
- [ ] Tests check invalid signatures, issuers, subject digests, and forged provenance.
- [ ] Tests verify staging D1 cannot approve deploying unverified production D2.
- [ ] Tests validate vulnerabilities against actual runtime artifacts and triage rules.
- [ ] Tests prove release gates hold during scanner/signer/mirror outages.
- [ ] Tests verify expired or cross-service exceptions cannot apply.
- [ ] Tests cover rollout regressions and data-compatible rollbacks.
- [ ] Tests verify multi-architecture/index semantics where applicable.
- [ ] Monitoring detects policy drift, live runtime digests, and dependency freshness.
- [ ] Incident runbooks cover supply-chain compromises, evidence preservation, and key rotation.
- [ ] ADRs document trust boundaries, alternatives, decisions, trade-offs, and residual risks.

## 36. Self-Assessment Questions

1. Why is version pinning a **determinism control** rather than an automatic guarantee of code safety?
2. Can a dependency impact security at install time before the application even runs? Why?
3. How do direct and transitive dependencies differ in risk analysis?
4. Why can a "test-only library" still pose a CI supply-chain risk?
5. How does `^4.2.0` differ from an exact pin `4.2.3` in SemVer ecosystems?
6. What property distinguishes an exact package version from a content digest?
7. Why can a container tag like `:stable` or even versioned tags still be mutable?
8. Which inputs does a lockfile capture, and which inputs remain unlocked?
9. What advantages does a frozen install offer over re-resolving inside release pipelines?
10. Why must CI never silently update the lockfile when manifest and lock disagree?
11. Can a lockfile with valid checksums lock in a malicious package?
12. What risk does Trust-on-First-Use create if the initial package fetch is already compromised?
13. Why do checksum hashes and signatures provide different assurances?
14. Should a valid signature from an out-of-policy signer be accepted?
15. Does a valid signature prove a package lacks malware?
16. How do SBOMs and attestations/provenance differ in what they prove?
17. Why must an SBOM bind to the **artifact digest**, not merely the repository commit?
18. Which deployed container components might a source-graph SBOM miss?
19. How does a reproducible build differ from a hermetic build?
20. Which factors beyond dependencies cause non-reproducible builds?
21. Why doesn't a Gradle version catalog replace dependency locking?
22. Why must newly generated Gradle verification metadata be reviewed?
23. How do Maven `dependencyManagement`/BOMs differ from an exact transitive lock?
24. Why must Maven or Gradle plugins and parent POMs be treated as high-privilege dependencies?
25. Is a Python requirements file pinning only direct packages sufficient for `--require-hashes`?
26. Why doesn't an `sdist` hash guarantee reproducible built wheels?
27. Is `go.sum` a lockfile reproducing full platform state?
28. How does a Go `replace` pointing to a local path hurt reproducibility?
29. How can Cargo `build.rs` or procedural macros affect a build?
30. Why inspect toolchains/compilers beyond `Cargo.lock`?
31. How do container image index digests differ from per-platform manifest digests?
32. If a Dockerfile `FROM` uses a digest yet runs unpinned `apt-get update`, can builds drift?
33. How do GitHub Actions `@v2` and full commit SHAs differ in risk?
34. Why is pinning an action's full SHA insufficient if it downloads remote scripts at runtime?
35. Distinguish PR validation trust boundaries from protected release workflows.
36. How does dependency confusion occur when internal package names resolve from public registries?
37. How does typosquatting differ from publisher account takeover?
38. If a compromised maintainer publishes a new patch, should an update bot auto-deploy it?
39. Why must build plugins and install hooks lack access to production credentials?
40. Is an internal mirror automatically trustworthy merely because it sits on the corporate network?
41. When a registry artifact hash mismatches, why must you never blindly update the expected hash?
42. Why verify identity/issuer/workflow alongside digital signatures?
43. What do provenance claims about source commit/builder tell you, and what are their limits?
44. If staging tested artifact D1 yet production deploys D2, do those test conclusions hold?
45. How do you ensure deployment controllers actually run the approved digest?
46. Why do runtime plugins/downloads require policies outside lockfiles?
47. What roles can CVSS, EPSS, exploit intelligence, and VEX play in triage?
48. Is a VEX "not affected" claim sufficient without reachability/build-context evidence?
49. Why can a component with zero CVEs still contain intentionally injected malware?
50. When only a new major version fixes a CVE, is pinning old versions forever appropriate?
51. When no fixed version exists, how should mitigations, expirations, and replacements be managed?
52. What compatibility risks do transitive version overrides/resolutions introduce?
53. How can update bots assist reviews without holding broad privileges?
54. What constraints should bound "auto-merge patch updates"?
55. Why monitor changes in source registry/publisher identity rather than version numbers alone?
56. Can a pipeline treat an unavailable scanner as meaning all dependencies are safe?
57. Which owner/scope/expiry/risk evidence fields must an exception carry?
58. Why can rolling back to an older digest remain risky even when validly signed?
59. What negative test proves CI actions/dependencies cannot read production secrets?
60. Why can't "PR merged" measure whether an update is complete?
61. If canary monitoring stops receiving data, can rollout count as PASS?
62. Which test catches a release tag repointed after scanning?
63. Why must runtime inventories record actual digests by region and architecture?
64. How should a valid checksum from an unapproved registry source be handled?
65. Which credentials might require rotation after a build-time package compromise?
66. Which incident evidence must be preserved to trace where a malicious package ran?
67. During signer rotation, what is needed to verify old releases while rejecting revoked signers?
68. Why must trust policies never rely on a producer-supplied JSON field `signatureValid=true`?
69. In an ADR, compare "pin forever," "always latest," and "pin artifacts + continuous updates."
70. Name at least five provable properties of a **safe dependency update** and five residual risks.

**Key Takeaway:** **Version pinning controls dependency determinism**—it is not a one-time decision to trust code forever and stop updating. A secure design locks **resolved graphs, toolchains, plugins, CI actions, base images, and artifact bytes** at critical boundaries; verifies **registries/sources, integrity, expected signers, provenance, and deployed digests**; and **tracks advisories to ship patches with review, tests, canaries, and rollbacks**. Never run packages/install scripts with excess privilege; never let CI rebuild or fetch `latest` after testing an artifact. The aim is a system that **knows precisely what it runs while retaining the capability to move safely to newer versions** when bugs or new threats emerge.
