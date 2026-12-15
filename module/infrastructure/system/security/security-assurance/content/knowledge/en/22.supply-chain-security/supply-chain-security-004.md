# Dependency pinning: Locking down dependencies to control the software supply chain

## 1. What is dependency pinning?

**Dependency pinning** is the practice of **binding a dependency's version or content identifier to an explicit, fixed value**, rather than letting the build process automatically select a newer version based on conditions that change over time.

Dependencies can include:

- Java, JavaScript, Python, Go, or other language libraries.
- Transitive dependencies pulled in by other libraries.
- Build plugins, compiler extensions, code generators, annotation processors.
- Container base images and operating system packages installed inside images.
- GitHub Actions, reusable CI workflows, or tools downloaded in pipelines.
- SDKs, CLIs, binaries, artifacts, or source code pulled from external repositories.
- Toolchains or runtimes affecting build outputs.

For example, configuring a library at version **1.2.3** is more specific than "accept any 1.x release." Similarly, referencing a container by **content digest** identifies exact contents better than a mutable tag.

The primary goal of pinning is **controlling unreviewed changes in the dependency graph**, making builds reproducible and components used explainable.

In the **SECURITY_SECURITY_ASSURANCE** module, pinning is a security control evaluated with evidence:

**Threat/risk → Security requirement → Pinning and resolution policy → Build verification → Artifact evidence → Finding → Remediation/retest.**

> **Pinning does not mean a dependency is safe.** A pinned version can still contain CVEs, malicious code, or come from an untrusted source. Pinning identifies *exactly what we are using*, while verifying integrity, provenance, vulnerabilities, maintainer risk, and updates are complementary controls.

### 1.1. Why is pinning important?

Today's build can differ from tomorrow's build even with unchanged source code if:

- Version range declarations allow fetching newer releases.
- A transitive dependency shifts during version resolution.
- An image tag points to a new image digest.
- A CI action uses a mutable branch/tag that gets updated.
- A build script downloads the "latest" binary from the Internet.
- A package mirror or repository returns altered metadata/artifacts.
- A build plugin changes even while application dependencies remain fixed.

Such changes can introduce compatibility bugs, vulnerabilities, malware, altered security behavior, or make investigations struggle to pinpoint when a dependency changed.

**Dependency pinning** helps protect these properties:

1. **Integrity of dependency selection:** builds do not silently switch to unapproved versions.
2. **Change control:** dependency changes are recorded and reviewed.
3. **Reproducibility of dependency graph:** the same graph can be reconstructed under defined conditions.
4. **Incident traceability:** knowing which artifacts contain an affected version.
5. **Verification repeatability:** SCA, test, and audit results bind to specific components.
6. **Blast-radius analysis:** identifying services, pipelines, and images using a risky dependency.

Pinning **does not by itself guarantee bit-for-bit reproducible builds**, because compiler versions, timestamps, environments, locales, external downloads, plugin behaviors, or other nondeterministic factors can still vary outputs.

## 2. Core terminology

| Term | Definition | Example |
| --- | --- | --- |
| **Direct dependency** | Dependency declared directly by the project | Orders API declares a JSON library |
| **Transitive dependency** | Dependency pulled in by another dependency | The JSON library pulls in a utility library |
| **Dependency graph** | Complete set of packages/versions/relationships selected by resolver | Web starter → HTTP library → codec |
| **Version range** | Expression permitting a set of versions | Greater/equal 1.2, less than 2.0 |
| **Dynamic version** | Resolver picks version at build time | `1.+`, `latest.release`, `latest` |
| **Exact version pin** | Specifies a single version identifier | `1.2.3` |
| **Lockfile** | Record of concrete resolution results, including transitive dependencies in scope | `package-lock.json`, `gradle.lockfile` |
| **Integrity hash/checksum** | Value used to check artifact bytes on download | SHA-256 verified from a trusted source |
| **Content digest** | Hash-based content identifier, commonly for images | Image reference by `sha256` digest |
| **Provenance** | Evidence of artifact origin and build process | Builder, source, build invocation |
| **SBOM** | Software component catalog for artifact/product | Components, versions, relationships |
| **Vulnerability management** | Detecting, assessing, and remediating known flaws | SCA/advisories/reachability/patches |
| **Artifact immutability** | Bytes of an artifact cannot change under a committed identifier | Content-addressable artifact |
| **Vendoring** | Placing dependency copies into source or a managed internal store | Vendored library directory |

### 2.1. "Version" is not "content"

Package name + version specifies the requested version, yet **does not prove downloaded bytes are immutable or came from a trusted source**.

Situations that can occur:

- Repository permits overwriting an artifact under the same version.
- Mirror is misconfigured or compromised.
- A registry uses mutable tags.
- Dependency resolves from a different source.
- Build script downloads files directly bypassing dependency locks.

Therefore separate two questions:

- **Which version did we request?** → version pinning.
- **Did we actually get the exact approved bytes and source?** → integrity/provenance verification.

### 2.2. "Reproducible" is not "repeatable"

A build may repeat on the same machine yet fail to reproduce elsewhere due to local caches or differing toolchains.

Levels of conclusion:

- **Version stable:** direct versions do not change.
- **Graph stable:** direct and transitive versions locked per resolver/scope.
- **Artifact integrity verified:** dependency bytes match trusted approved values.
- **Environment controlled:** toolchain, base image, plugins, and external inputs managed.
- **Reproducible output:** output artifacts match defined equivalence criteria, potentially bit-for-bit if system conditions allow.

Never rely on a single lockfile to conclude all levels above are achieved.

## 3. Threat modeling for dependency resolution

### 3.1. Threat scenarios

| ID | Threat scenario | Impact | Controls to examine |
| --- | --- | --- | --- |
| **DP-01** | Direct dependency uses dynamic version | Build pulls unreviewed release | Exact version/lock and gate |
| **DP-02** | Transitive dependency shifts while direct stays unchanged | Binary changes with unchanged code | Dependency lock/graph review |
| **DP-03** | Package registry publishes malicious release | Malware enters build/runtime | Version governance, provenance, integrity, review |
| **DP-04** | Package mirror serves different artifact | Artifact substitution | Verified checksum/signature, trusted repositories |
| **DP-05** | Internal package hit by dependency confusion | Pulls same-named package from public registry | Repository routing/namespace and source verification |
| **DP-06** | Developer fetches lookalike package name | Typosquatting | Allowlist, publisher/name review, source controls |
| **DP-07** | Container uses mutable tag | Deployment swaps base image unreviewed | Pin image digest and policy |
| **DP-08** | CI action uses mutable branch/tag | Pipeline runs unreviewed new code | Pin commit SHA, workflow review |
| **DP-09** | Pinned version goes un-updated for too long | Continues using vulnerable dependency | SCA, patch cadence, exceptions |
| **DP-10** | Build fetches binary from external script | Input absent from lock graph | Inventory external fetches, digests/signatures |
| **DP-11** | Lockfile altered without authorization alongside source change | Resolver accepts unexpected dependency | Diff review, approval, CI lock consistency |
| **DP-12** | CI runner cache holds wrong artifact | Skewed results or substitution risk | Cache controls, integrity verification, clean builds |
| **DP-13** | Build plugin/annotation processor compromised | Runs code in build, steals secrets | Build-time identity/secret isolation, pin/integrity |
| **DP-14** | Package install script causes side effects | Leaks CI tokens or alters build | Script governance, runner isolation, source review |
| **DP-15** | Deployed artifact differs from tested artifact | Security test evidence mismatches production | Digest identity, provenance, deployment verification |

### 3.2. Attacker capabilities to document

A good risk assessment says more than "supply-chain attack." Record:

- **What does the attacker control?** New packages, registry, mirror, build script, Git repository, or CI runner?
- **Preconditions:** Publish permissions, lockfile modification, creating colliding public packages, or compromising maintainers?
- **Trust boundaries:** Developer → package registry, CI → artifact mirror, registry → deploy.
- **Impact:** Remote code execution in build, secret theft, data tampering, artifact swap, outage?
- **Time window:** Which builds received the new dependency, which artifacts deployed?
- **Existing controls:** Review, policy, checksums, signatures, SBOM, network isolation?
- **Residual risk:** Does pinning prevent the threat or merely aid traceability?

### 3.3. What does pinning solve and not solve?

| Threat | How pinning helps | Supplemental controls needed |
| --- | --- | --- |
| Resolver auto-picks new release | Prevents drift if scope is properly locked | CI consistency checks |
| Registry gets new malicious version | Prevents automatic update to that version | Risk-based updates, package/source review |
| Current version already compromised | Does not cure it | Incident response, revoke/remove, provenance review |
| Registry swaps bytes for same version | Exact version may not suffice | Integrity digest/signature, trusted artifact source |
| CI action tag retargeted | SHA pin limits tag drift | Commit review, action trust, permissions |
| Dependency has known CVE | Pin keeps stability yet stays vulnerable | SCA, remediation, patch SLA |
| Dependency confusion | Pinning name/version does not prove origin | Repository routing, publisher/namespace policies |
| Malicious postinstall | Pin locks selected version yet script still runs | Runner isolation, permission policy, and review |
| Toolchain changes | Library locks do not govern it | Toolchain pinning and build environment controls |

**Pinning is one layer of defense-in-depth**, not a safety certificate for a package.

## 4. Verifiable security objectives

A dependency pinning program should have objectives such as:

- **DP-OBJ-01:** Dependencies downloaded in scoped builds/releases have defined sources and version/artifact identities.
- **DP-OBJ-02:** Direct and transitive dependency resolution does not drift outside reviewed changes.
- **DP-OBJ-03:** Critical artifacts undergo integrity checks against trusted data.
- **DP-OBJ-04:** Container images and CI actions use references sufficiently immutable per baseline.
- **DP-OBJ-05:** Adding or bumping dependency versions goes through risk-tiered review.
- **DP-OBJ-06:** Dependencies with vulnerabilities, maintainer compromise, or untrusted origins are detected and remediated.
- **DP-OBJ-07:** Released artifacts trace to source, dependency graph, build, and security results.
- **DP-OBJ-08:** Unauthorized or out-of-scope lockfile/pin updates are detected.
- **DP-OBJ-09:** Exceptions are approved, time-bound, and paired with compensating controls.
- **DP-OBJ-10:** Evidence can be provided for design, implementation, and operating effectiveness of pinning.

Objectives must become security requirements, acceptance criteria, and test cases—not slogans like "always use fixed versions."

### 4.1. Sample security requirements

**DP-REQ-01 — Lock the dependency graph**

> For in-scope release builds, the dependency resolver must use exact versions of direct and transitive packages defined by the reviewed manifest and lock state; if resolution requires altering lock state outside an approved change, CI must not report PASS.

**DP-REQ-02 — Artifact integrity**

> Mandatory-tier artifacts must be verified by checksum/signature or an approved integrity mechanism before use; mismatches must halt the build or transition to an error state, never silently falling back to untrusted sources.

**DP-REQ-03 — Trusted dependency sources**

> Package names belonging to internal namespaces must resolve solely from policy-permitted repositories/registries, never overridden by identically named packages in public sources.

**DP-REQ-04 — Controlled updates**

> Every pin/lock change on a release branch requires a change record linking package, old/new versions, rationale, security assessment, test results, and risk-tiered reviewer.

**DP-REQ-05 — Vulnerability refresh**

> Pinned dependencies must be checked periodically and upon security advisories/events; findings matching defined risk tiers require remediation or a time-bound risk decision per policy.

**DP-REQ-06 — Artifact traceability**

> Every released/deployed artifact must carry an immutable identifier or equivalent, plus records linking commit, build, dependency inventory, and security evidence used to approve the release.

Terms like "periodically," "risk tier," and "approved mechanism" must be bound to organizational policy/versions before implementation; this lesson does not prescribe universal SLAs.

## 5. Pinning mechanisms: versions, lockfiles, digests, vendoring

### 5.1. Exact direct version

For example, declaring **version 1.2.3** instead of "1.x".

**Pros:** simple; reviewers easily spot direct dependency changes.

**Limitations:** a direct dependency can pull transitive packages; these versions can still shift depending on resolver, metadata, or configuration unless locked.

### 5.2. Lockfiles for resolved dependency graphs

A lockfile typically records exact versions chosen when the resolver ran.

**Pros:**

- Stabilizes transitive versions within scope.
- Graph changes are reviewable via source control.
- CI can verify manifest and lock state consistency.
- Easy linkage to builds and SBOMs.

**Limitations:**

- Lockfiles generally do not govern dependencies outside their package management system.
- Ecosystems have distinct resolvers; lock semantics differ.
- Locks may omit build plugins, toolchains, or container base images.
- Locks do not inherently verify publishers or artifact contents.
- Committed lockfiles still drift if pipelines skip frozen/locked install modes.

### 5.3. Content-addressable pinning

An OCI image reference by **sha256 digest** specifies a content descriptor; a GitHub Action referenced by **full commit SHA** specifies a Git commit object in the appropriate Git system.

**Pros:** prevents mutable tags/branches from shifting to different contents.

**Limitations:**

- Digests/SHAs do not prove content is trustworthy or vulnerability-free.
- Copying the wrong digest into policy still points to the wrong artifact.
- Registries may delete content, making fetches fail despite immutable digests.
- Requires managing multi-platform manifest variants, origin/provenance, and update processes.

### 5.4. Vendoring and internal artifact repositories

Vendoring reduces reliance on fetching from the Internet on every build, while internal registries can enforce policies and cache artifacts.

Drawbacks include:

- Increased effort for patching and license tracking.
- Duplicated copies of components across repositories.
- May harbor malware/vulnerabilities longer if uninventoried.
- Requires verifying sources, checksums/provenance, and permissions to overwrite internal artifacts.
- An artifact mirror is not automatically trustworthy merely because it sits on the internal network.

### 5.5. Combined strategy

Policies typically require multiple layers:

| Layer | Example control |
| --- | --- |
| **Direct dependency** | Exact version or approved constraints |
| **Transitive dependency** | Lock state/pinned resolution |
| **Artifact bytes** | Hash/signature/verification metadata |
| **Registry/source** | Allowlist, namespace routing, restricted publishing |
| **Build toolchain** | Pin wrapper, JDK/runtime, build plugins |
| **Container** | Digest pin, image provenance, scanning |
| **CI pipeline** | Commit SHA pin for actions, minimal permissions |
| **Release artifact** | Digest + SBOM/provenance + deployment verification |
| **Operations** | SCA monitoring, patch updates, exception expiry |

## 6. Semantic versioning and version ranges

### 6.1. Semantic Versioning (SemVer)

When libraries follow SemVer, versions typically take the form `MAJOR.MINOR.PATCH`. However, **a SemVer label is merely a publisher promise**, not a guarantee that changes are genuinely compatible or secure.

Expressions allowing resolvers to pick newer versions trade stability for automatic updates.

Examples:

| Version expression | General meaning | Risk |
| --- | --- | --- |
| **1.2.3** | Select one specific version | Stable selection, yet still needs integrity |
| **1.2.+** | Permit newer patches in group per resolver | Auto-fetches unreviewed releases |
| **latest.release** | Pick latest release per resolver | Prone to drift over time |
| **^1.2.3** | In npm ecosystem, permits compatible range per caret rules | Updates if lockfile changes |
| **~1.2.3** | In npm ecosystem, permits corresponding patch-level updates | Varies upon re-resolution |
| **Tag "latest"** | Publisher can move tag | Does not identify immutable content |
| **Git branch "main"** | Pointer to current commit | Build runs code changing over time |

Exact range semantics depend on the **package manager and version**; never extrapolate npm syntax directly to Maven or Gradle.

### 6.2. Are ranges always banned?

Not necessarily. Libraries may intentionally permit ranges during development or in published consumer metadata. Yet for a **release artifact** aiming at a deterministic dependency graph, CI must lock and review selections.

Acceptable pattern:

- Manifest uses ranges per ecosystem convention.
- Lockfile fixes installed versions.
- CI uses commands that do not auto-update the lockfile.
- Updates occur only via reviewed and tested PRs.

Assess **actual stability of the resolved graph in the pipeline**, not just characters in a manifest.

## 7. Direct and transitive dependencies: why lock the entire graph?

Suppose Orders API uses `order-client 2.4.0`. It depends on:

- HTTP transport library `4.1.x`.
- JSON parser from a framework BOM.
- Utility library via version constraint.
- Platform-specific TLS adapter.

If direct version `2.4.0` is pinned yet the resolver still picks transitive versions from metadata/ranges, a fresh build could pull a different JSON parser.

### 7.1. Graph example

~~~mermaid
flowchart TD
    A["Orders API"] --> B["order-client 2.4.0"]
    A --> C["Spring / Framework BOM"]
    B --> D["HTTP library selected version"]
    B --> E["Utility library selected version"]
    C --> F["JSON library selected version"]
    D --> G["TLS adapter selected version"]
    H["Manifest + Constraints"] --> I["Dependency resolver"]
    J["Lock state"] --> I
    I --> K["Resolved dependency graph"]
    K --> L["SBOM / Artifact evidence"]
~~~

Versions in the diagram are illustrative and do not assert real packages exist or were evaluated.

### 7.2. Overlooked transitive paths

- Build plugins pulling separate libraries.
- Annotation processors running during compilation.
- Test runtime dependencies differing from compile runtime.
- Integration-test tooling with separate dependencies.
- Frontend build pipelines with `devDependencies` and `postinstall` scripts.
- Gradle/Maven wrappers or alternate npm runtimes.
- Code generators downloaded via tasks or scripts.
- Container OS packages outside Java/npm lockfiles.
- Serverless layers and platform-provided libraries.
- Native libraries fetched by OS/architecture.

Therefore, dependency inventory must tie to **build phases, configurations, platforms, and deployed artifacts**.

## 8. Gradle: pinning and dependency locking for Java

### 8.1. Exact versions in build.gradle.kts

Illustrative Kotlin DSL example:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    // Coordinates and versions are illustrative examples, not verified packages.
    implementation("org.example:orders-validation:1.2.3")
    testImplementation("org.example:test-support:4.5.6")
}
~~~

Pro: reviewers see direct versions. However, the code above **does not fully lock the transitive graph** or verify checksums.

When using version catalogs (e.g., `libs.versions.toml`), remember version catalogs **centralize declarations**, rather than locking all transitive dependencies.

### 8.2. Dependency locking

Gradle supports dependency locking, recording resolved versions for configurations where locking is enabled.

Illustrative DSL example:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Typical workflow:

1. Identify configurations in release and test scope.
2. Enable dependency locking per project standards.
3. Generate/update lock state via supported Gradle write-locks task.
4. Commit lock state to source control alongside manifests.
5. Run CI builds respecting lock state; never silently rewrite locks.
6. Change dependencies via PRs, reviewing diffs and running tests.
7. Retest and release digest/commit-bound artifacts.

Common Gradle command in lock-generation workflows (adapt to project/configurations):

~~~bash
./gradlew dependencies --write-locks
~~~

**Practical note:** commands and lock-state behavior vary by Gradle version, plugins, and actually resolved configurations. Enabling `lockAllConfigurations` does not prove every dependency entered a lockfile; inspect the **actually resolved graph** for release configurations. Do not run the command above on current projects outside work scope.

### 8.3. Dependency verification vs. dependency locking

Gradle provides **dependency verification** to check dependency integrity via metadata/checksums/signatures per configuration.

| Control | Question |
| --- | --- |
| Dependency locking | Which package version was selected? |
| Dependency verification | Does the fetched artifact match trusted identity/integrity metadata? |
| Repository policy | From which sources may artifacts be fetched? |
| SCA | Which advisories and risks apply to the selected version/artifact? |
| Build provenance | Who built the artifact, from which source and inputs? |

Protect verification metadata from unauthorized edits and **do not blindly trust** checksums fetched initially from the same potentially compromised source without review.

### 8.4. Gradle BOMs, platforms, and constraints

BOMs/platforms/constraints coordinate versions, yet do not automatically pin and verify every artifact.

For example:

- BOM selects a consistent family of versions.
- Constraint restricts a critical dependency.
- Lock state records resolution results across configurations.
- Verification metadata validates bytes/trust.

If a dependency upgrades due to constraint conflict resolution, review the **effective resolved version**, not just the manifest.

### 8.5. Build plugins and Gradle Wrapper

Do not pin only application dependencies. Check:

- Plugin versions declared in `pluginManagement` or `plugins` blocks.
- Plugin resolution repositories.
- Gradle Wrapper distribution and integrity verification.
- JDK/toolchain versions and build containers.
- Artifact downloads from custom tasks.
- Credential permissions inside build runners.

A compromised build plugin can run code before application tests execute and read CI secrets. Restricting build runner permissions and secret exposure are vital controls beyond pinning.

## 9. Maven: versions, BOMs, and effective dependency tree

### 9.1. Maven dependency management

Maven uses `dependencyManagement` and BOM imports to coordinate direct/transitive versions under its dependency resolution model.

Illustrative example:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example</groupId>
  <artifactId>orders-api</artifactId>
  <version>1.0.0</version>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.example</groupId>
        <artifactId>shared-policy</artifactId>
        <version>2.3.4</version>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>shared-policy</artifactId>
    </dependency>
  </dependencies>
</project>
~~~

Coordinates are fictional for illustration. Maven BOMs keep versions consistent across modules, yet reviewers must inspect the **effective POM and resolved dependency tree**.

### 9.2. Maven lacks a universal default lockfile like npm

In traditional Maven, direct/BOM/managed versions stabilize graphs, yet `dependencyManagement` should not be called a complete lockfile like `package-lock.json`.

For systems needing strict pinning:

- Avoid dynamic ranges and snapshots/mutable sources in releases if policy prohibits them.
- Manage dependency versions, BOMs, and transitive overrides with rationale.
- Pin Maven plugin versions and Maven Wrapper/toolchain.
- Check the effective dependency tree in CI.
- Evaluate extensions/tooling if full graph locking is needed.
- Verify repository/source and artifact integrity per baseline.

### 9.3. Plugin and snapshot risks

A project omitting explicit Maven plugin versions can experience shifting build behavior from plugin defaults or parent/toolchain updates. `SNAPSHOT` dependencies also carry update semantics differing from immutable releases.

Reviewers should ask:

- Which build plugins execute code?
- Are parent/BOM versions controlled?
- Do snapshots appear in the release chain?
- Can metadata or artifacts be overwritten under the same version?
- Does the artifact repository block overwrites and maintain audit logs?
- Does the build rely on local Maven cache to PASS?

## 10. npm and JavaScript: package-lock.json, npm ci

### 10.1. Manifest vs. lockfile

In npm:

- **package.json** declares direct dependencies and version ranges.
- **package-lock.json** records the resolved dependency tree and metadata needed for installation per corresponding npm version.
- **npm ci** performs lockfile-based installation, requiring manifest and lock state consistency rather than updating the lockfile like a standard `npm install`.

Simple `package.json` example:

~~~json
{
  "name": "orders-web-demo",
  "private": true,
  "dependencies": {
    "example-ui-package": "1.2.3"
  },
  "scripts": {
    "test": "node ./scripts/test.js"
  }
}
~~~

This package is illustrative and need not exist. Real projects must use approved package names and versions.

### 10.2. Controlled workflow

1. Developer proposes adding/upgrading a package via PR.
2. `package.json` and `package-lock.json` update in the same PR.
3. Review names, publishers, diffs, scripts, licenses, and SCA.
4. CI installs in frozen lockfile mode:

~~~bash
npm ci
~~~

5. Run tests/security scans.
6. Link artifact and SBOM to commit/lockfile.
7. Release gate blocks if lockfile is missing/mismatched or checks fail.

**`npm ci` does not prove every package is safe.** It enforces installing the locked dependency graph. Lockfiles hold integrity metadata per format; review metadata trust, registry resolution, and lifecycle scripts.

### 10.3. "Save exact" and ranges

Where exact direct versions are required, npm provides options to save exact versions instead of ranges. Still, **the lockfile is key to locking the transitive tree** in CI; never judge solely by whether `package.json` contains a caret.

Never take `package-lock.json` from an untrusted PR and automatically run it on a CI runner with access to production secrets.

### 10.4. Lifecycle scripts and devDependencies

Build tooling frequently executes package scripts. Inspect:

- `postinstall`/`prepare`/`prepublish` scripts.
- Whether packages download native binaries.
- Whether build and test dependencies run inside CI.
- Runner network egress and secret scope.
- Lockfile diff and registry trust.
- Lockfile format, npm version, and platform-specific dependencies.

Do not blindly toggle script-disabling flags in production if they break builds; evaluate by risk and verify per workflow.

### 10.5. Yarn and pnpm

Yarn/pnpm also provide lockfiles and non-updating install modes, yet **command names, semantics, and formats vary by version**.

General principles:

- Commit the lockfile.
- Pin the package manager/runtime used in CI.
- Use frozen/immutable lock modes supported by the running version.
- Review transitive changes.
- Never bypass integrity/security gates during updates.

Do not copy `npm ci` commands across ecosystems assuming equivalence.

## 11. Python and Go: differing semantics

### 11.1. Python requirements and hashes

A requirements file with exact versions is a starting point, yet **hash-checking mode** may be needed to lock distribution bytes across allowed platforms, wheels, and source distributions.

Illustrative command:

~~~bash
python -m pip install --require-hashes -r requirements.txt
~~~

To work, requirements must pin versions and supply valid hashes for resolved packages per pip version rules. Transitive dependencies must also be covered. Never simply add the flag to an unhashed file and assume CI is secure.

Consider:

- pip, Python runtime version, and target platform.
- Wheel vs. sdist and build-time dependencies.
- Private indexes, index ordering, dependency confusion.
- Build isolation and native extensions.
- Tooling's native locking mechanisms.

An sdist can execute build code, so pinning/hashing never replaces runner isolation or provenance review.

### 11.2. Go modules

In Go, `go.mod` specifies module requirements and `go.sum` stores checksums verifying module contents per Go tooling semantics. Go's resolver uses Minimal Version Selection rules distinct from npm/Gradle.

Check:

- Are `go.mod` and `go.sum` committed and reviewed?
- Does `go.sum` cover all entries needed for scoped builds?
- What are the module source (`GOPROXY`) and checksum database (`GOSUMDB`) policies?
- Are private module exemptions (`GOPRIVATE`) properly configured?
- Do `replace`/`exclude` directives introduce alternate sources or skip checks?
- Are Go toolchain versions and cross-platform builds governed?

`go.sum` **is not a claim that packages are safe**, and should not be equated with an npm lockfile.

### 11.3. Other ecosystems

Rust, .NET, PHP, and others have distinct locking mechanisms (`Cargo.lock`, `packages.lock.json`, etc.). Before enforcing a baseline, verify:

- Package manager/version.
- Whether the lockfile captures transitive packages.
- Application vs. library publication semantics.
- How CI enables locked/frozen restores.
- Availability of integrity and source verification.
- Whether platform/optional dependency graphs vary.

Never enforce rigid policies based solely on lockfile names.

## 12. Container image pinning

### 12.1. Mutable tags

Example:

~~~dockerfile
FROM registry.example.org/team/runtime:latest
~~~

Tag **`latest`** can be retargeted to another image. Even version-looking tags can be overwritten in some registries/workflows.

### 12.2. Digest pinning

A stronger pattern identifies images by digest:

~~~text
FROM registry.example.org/team/runtime@sha256:<verified-content-digest>
~~~

Angle-bracketed strings are placeholders, **not a directly runnable Dockerfile**. Real configurations must fill in digests verified via tooling/registries.

For multi-platform images, verify whether the digest points to an **image index/manifest list** or a single platform manifest. Record platform, base image lineage, and resulting digests in evidence.

### 12.3. Is pinning a digest enough?

No. A pinned image can still:

- Contain OS packages with CVEs.
- Leak credentials or secrets in layers.
- Have been built from an untrusted base image.
- Lack verified provenance.
- Be out of date on security patches.
- Be deployed to the wrong platform or run with risky configs.

Combine image scanning, provenance/signature verification per policy, runtime hardening, regular refreshes, and deployment identity verification.

### 12.4. OS package managers and image builds

A Dockerfile pinning its base image digest yet running "upgrade all packages from live repositories" still produces drifting results over time.

Review:

- Whether `apt`/`apk`/`dnf` pull from repository snapshots or live indexes.
- Package version constraints and repository pinning.
- Toolchains fetched via shell scripts.
- How layer caching affects resolution.
- Whether base digests and output image digests are explicitly recorded.
- Whether SBOMs come from the final artifact or only input manifests.

Image-level reproducibility requires controlling **all mutable inputs**, not just `FROM`.

## 13. Pinning CI/CD actions, workflows, and tools

### 13.1. CI actions by tag vs. commit SHA

A workflow might reference an action by branch/tag:

~~~yaml
# Risk illustration: tags can be moved.
steps:
  - uses: vendor/example-action@v1
~~~

Pinning to a Git commit identifier:

~~~yaml
steps:
  - uses: vendor/example-action@<full-verified-commit-sha>
~~~

This is an **illustrative placeholder**, not a ready-to-run workflow. Check current CI provider semantics and organizational trust policies.

Pinning full commit SHAs prevents tags from silently moving to unreviewed commits. Still, you must:

- Inspect the action repository, publisher, and commit.
- Restrict workflow/job permissions.
- Never pass production secrets to untrusted PRs.
- Inspect nested actions, container images, and external downloads.
- Monitor advisories, patches, and action updates.
- Enforce approval policies for SHA updates.

### 13.2. Reusable workflows and remote scripts

Other drift vectors:

- Reusable workflows referenced by branch.
- Remote installer scripts fetched directly.
- CLIs pulling latest releases from APIs.
- Git submodules tracking unpinned branches.
- Plugins or Docker images pulled by actions at runtime.
- Third-party hosted tasks with unspecified versions.

An inventory scanning only package managers misses these sources. Build input inventories must include **implicit/deferred downloads**.

### 13.3. CI runner permissions matter as much as pinning

Even a pinned action executes code; if a CI job holds write tokens, signing keys, or production cloud credentials, risk is severe if the pinned version is compromised or the workflow takes untrusted input.

Security controls:

- Minimal job permissions.
- Tight token scope/audience/TTL.
- Separation between build/test and deploy/sign.
- Protected environment approvals.
- Runner isolation and network egress controls.
- Artifact upload/download integrity.
- Auditing workflow changes and manual overrides.

## 14. Dependency confusion, typosquatting, and source trust

### 14.1. Dependency confusion

Suppose a project uses internal package `orders-core`. If the resolver can fetch a public package of the same name or prioritizes unintended sources, an attacker can publish a spoofed package.

**Exact name/version pinning is insufficient** without controlling registry identity and resolution order.

Required measures:

- Explicit namespaces/scopes for internal packages.
- Allow only trusted internal repositories for those namespaces.
- Never let higher public version numbers override source selection.
- Repository content filtering/routing.
- Review package URLs, publishers, and provenance.
- Negative tests confirming internal coordinates cannot resolve publicly.

### 14.2. Typosquatting

A developer accidentally adds a package resembling a real one. The lockfile may **faithfully lock the wrong package**, creating an illusion of stability.

Verify:

- Package name/namespace.
- Maintainer and publisher identity.
- Source repository and release provenance.
- Changes in install scripts and dependencies.
- History/trustworthiness commensurate with risk.
- Peer review before merging.

### 14.3. Private registries are not automatically safe

Internal artifact repositories need:

- Least-privilege write/publish permissions.
- Immutability policies or audited modifications.
- Approval/quarantine for packages mirrored from public sources.
- Retention and disaster recovery.
- Artifact integrity/signature verification.
- Environment separation, especially publishing vs. promotion.
- Monitoring for unexpected version replacements/deletions.

## 15. Integrity, signatures, and provenance

### 15.1. What do checksums verify?

A hash like SHA-256 compares received bytes against a known value.

If the expected hash comes from a **trusted source** protected from tampering, a mismatch proves the artifact differs. However, if hashes sit alongside artifacts on a compromised server, an attacker can swap both.

Therefore:

- Hash/metadata sources require an explicit trust model.
- Verification must occur before using the artifact.
- Mismatches must fail or trigger investigation, never auto-approve.
- Hash changes for the same version must be investigated as anomalies under immutability policies.
- Log evidence of expected vs. observed digests without logging secrets.

### 15.2. What do signatures verify?

Digital signatures show that an artifact or metadata was signed by the holder of a corresponding key and remained unmodified post-signing, **assuming sound trust/key policies**.

They do not prove:

- The signer was not compromised.
- Source code has no vulnerabilities.
- The build had no malicious steps.
- The signed artifact matches what ran in production.
- Identities/keys were well governed.

Reviews must verify signer identity, key/certificate trust, scope, revocation, transparency/attestations where applicable, and verification policies.

### 15.3. Provenance and build attestations

Provenance describes **which source, builder, environment/process, and inputs** produced an artifact. It provides key evidence linking:

- Source commit.
- Dependency manifests/lockfiles.
- Builder/workflow identity.
- Build steps and toolchain.
- Output artifact digest.
- Security scan/test results.

Never accept self-asserted provenance claims from untrusted pipelines as self-certification. Evaluate builder trust and attestation integrity.

### 15.4. SLSA and reference frameworks

Models like SLSA help set maturity goals for provenance/build integrity. Yet you must **map applicable requirements and exact specification versions** to the system. Stating "SLSA compliant" without scope, level, and evidence is inadequate.

## 16. Pinning and SBOM/SCA/VEX

### 16.1. What questions does an SBOM answer?

A **Software Bill of Materials** lists software components/relationships in a supported format, showing present packages, versions, and dependency relationships.

Lockfiles aid SBOM generation, yet **do not equal the final artifact's SBOM**. Artifacts may also contain:

- Native libraries.
- OS packages.
- Bundled binaries.
- Shaded Java dependencies.
- Frontend assets.
- Runtime plugins or platform libraries.

Generate or verify SBOMs from builds/artifacts matching the assessment goal.

### 16.2. How does SCA help?

SCA matches dependency versions against advisories and metadata. Distinguish:

1. Component/version present.
2. Advisory match.
3. Vulnerable function/reachability.
4. Real-world exploit conditions.
5. Business impact and risk decision.
6. Upgrade/remediation and retest.

A high-severity CVE is not always exploitable in a service, yet "not reachable" also needs valid evidence and must not become an indefinite exception.

### 16.3. VEX and applicability

Vulnerability Exploitability eXchange or equivalent records whether a component vulnerability affects a product with explicit rationale.

Never use unsubstantiated VEX statements to dismiss findings. Require source, version, product scope, justification, reviewer, expiration/triggers, and evidence.

### 16.4. Pinned does not mean patched

Because pinning preserves versions, a vulnerable package can remain locked for a long time. Maintain a **refresh/upgrade policy** driven by risk tiers and advisories.

The goal is **controlled change**, not **no change forever**.

## 17. Controlled dependency update process

### 17.1. Standard process

1. **Inventory:** know package, version, direct/transitive status, source, and consumers.
2. **Signal:** advisory, CVE, vendor notice, patch release, EOL, or roadmap.
3. **Assessment:** severity, exploit conditions, exposed paths, business impact.
4. **Plan:** determine old/new versions, alternatives, compatibility, rollout.
5. **Resolve:** update manifest/lock and provenance/integrity metadata per process.
6. **Review:** inspect graph diff, publisher, install scripts, licenses, new dependencies.
7. **Test:** functional, security, regression, and performance tests as needed.
8. **Promote:** build artifact, attach SBOM/provenance, deploy per release policy.
9. **Verify:** matching artifact digest and runtime behavior.
10. **Monitor:** errors, incidents, advisories, and rollback readiness.
11. **Record:** change ID, approvals, evidence, exceptions, affected products.

### 17.2. What should a dependency update PR contain?

- Package name, ecosystem, old/new versions.
- Direct or transitive; reason for update.
- Lockfile diff and changes in dependency graph.
- Source/publisher/repository identity.
- Vulnerability/advisory and compatibility notes.
- New install scripts/build plugin behavior.
- Integrity/provenance verification.
- Executed tests; explicit FAIL/NOT_RUN/BLOCKED states.
- Output artifact digest/SBOM where applicable.
- Owner, reviewer, and release decision.

Automation can open PRs, yet **changes must never be auto-accepted solely because a bot created them**.

### 17.3. Emergency patches and risk-based SLAs

During critical advisories:

- Identify consumers, exposure, and exploitability.
- Select rapid updates, feature toggles, isolation, WAF/egress mitigations, or other suitable measures.
- Run minimal tests sufficient to protect key invariants.
- Record approved emergency exceptions if normal steps are abbreviated.
- Retest and complete evidence post-emergency rollout.
- Re-check all other products using the same package.

Never invent "all Criticals in 24 hours" if the organization lacks supporting policy/capacity; cite source, tier, start clock, and approver.

### 17.4. Bounded rollbacks

Rollbacks can reintroduce vulnerabilities. Maintain:

- Previous known-good artifact digest.
- List of relevant security advisories.
- Approval to roll back to a version carrying risk.
- Recovery/forward-fix plan.
- Monitoring and post-change review.

Never roll back to a malicious package just because a new release has a functional bug; produce a safe replacement.

## 18. Case study: Orders API and web frontend

### 18.1. Hypothetical architecture

A SaaS platform includes:

- **Orders API:** Java/Spring Boot, built with Gradle.
- **Orders Web:** npm and frontend build pipeline.
- **PostgreSQL/Redis:** deployed via containers.
- **CI:** build/test/scan/sign/deploy.
- **Artifact registry:** stores images and build artifacts.
- **Production:** multi-tenant, sensitive order data.

Considered risk: an unreviewed or compromised dependency update could run code in CI, steal deploy credentials, or alter authorization handling.

### 18.2. Sample dependency inventory

| Source | Dependency category | Required control |
| --- | --- | --- |
| Orders API | Direct Maven coordinates in Gradle | Exact direct version/managed constraints |
| Orders API | Transitive Java libraries | Lock configurations and graph review |
| Gradle build | Plugins and wrapper | Pinned versions/distribution verification |
| Orders Web | npm packages | `package-lock.json` + `npm ci` |
| Frontend build | Node/npm toolchain | Runtime/package manager version control |
| Container | Base images | Digest pin + refresh + scan |
| CI workflow | Actions/reusable jobs | Commit SHA/reference verification and permissions |
| Tool scripts | Downloaded CLI/codegen | Fixed URL/content digest/source policy |
| Release image | Final artifact | Immutable digest + SBOM/provenance |

### 18.3. Risk scenarios and security claims

**THR-SC-01:** A transitive Java dependency auto-resolves to a new version after publisher compromise.

**Claim SC-01:** Release builds do not alter transitive resolved versions unless manifest/locks update through a reviewed change.

**THR-SC-02:** An npm package swaps to a newer version during frontend build.

**Claim SC-02:** CI installation from lockfiles does not generate a new graph; mismatches are errors or findings.

**THR-SC-03:** A CI action tag is moved to a malicious commit.

**Claim SC-03:** Pipeline code is referenced by approved commit identity; workflow changes are reviewed and run with minimal permissions.

**THR-SC-04:** A base image tag updates after SCA scanning.

**Claim SC-04:** Deployments use the exact content digest reviewed for scan/provenance; any difference blocks or triggers re-approval.

**THR-SC-05:** A pinned package gets a new CVE.

**Claim SC-05:** Vulnerability signals enter triage and remediation with owners, risk decisions, and retests, never ignored because the lockfile stayed static.

### 18.4. Java/Gradle illustration

~~~kotlin
plugins {
    java
}

// Exact scope and configuration must be defined for real projects.
dependencyLocking {
    lockAllConfigurations()
}

repositories {
    // Illustrative; production requires a trusted repository policy.
    mavenCentral()
}

dependencies {
    // Fictional dependency illustrating exact direct version.
    implementation("org.example:orders-policy-client:2.4.0")
    testImplementation("org.example:orders-security-fixtures:1.3.1")
}
~~~

Reviewers must verify: actually resolved configurations, committed lock state, managed version catalogs/BOMs/plugins, dependency verification, and CI not overwriting locks outside approved updates.

### 18.5. Frontend/npm illustration

~~~bash
# Requires an approved workflow and valid package-lock.json:
npm ci

# After locked resolution, run project checks:
npm test
~~~

Illustrative commands, not execution outputs. Inspect package scripts, runner permissions, SCA, audit/source policies, and build artifact identity.

### 18.6. Container reference illustration

~~~text
registry.example.org/orders-api@sha256:<verified-orders-api-image-digest>
~~~

Digest placeholders must be replaced with real hashes in deployment. Deployment evidence must record the actual runtime image digest, not merely a release tag.

### 18.7. Sample assessment outcomes

Two possible situations:

- **Design adequate, implementation unknown:** pinning policies/lockfile processes exist, yet build logs, artifact integrity results, and CI negative tests are missing.
- **Implementation gap:** `npm ci` runs on frontend, yet Gradle lacks lock states in releases and build plugins fetch `latest` scripts. Thus end-to-end dependency graph stability cannot be concluded.

The case study is hypothetical and does not assert any builds actually executed.

## 19. CI/CD gates and verification workflow

### 19.1. Pipeline assurance

~~~mermaid
flowchart TD
    A["Source change / Dependency update PR"] --> B["Manifest + Lockfile + Registry review"]
    B --> C["Version, publisher, scripts, policy checks"]
    C --> D{"Unapproved drift or source?"}
    D -- "Yes" --> X["Fail / Triage / Correct"]
    D -- "No" --> E["Locked and verified dependency restore"]
    E --> F["SBOM / SCA / Integrity checks"]
    F --> G{"Findings within release policy?"}
    G -- "No" --> Y["Remediate or authorized risk decision"]
    G -- "Yes" --> H["Build immutable artifact"]
    H --> I["Functional and security tests"]
    I --> J["Provenance / Artifact digest"]
    J --> K["Release approval / Deployment"]
    K --> L["Verify runtime artifact identity"]
    L --> M["Continuous advisories / Refresh / Retest"]
~~~

Never convert scanner timeouts, cache failures, or skipped steps into PASS.

### 19.2. What do CI gates verify?

| Gate | Expected result | Failure example |
| --- | --- | --- |
| Manifest-lock consistency | Dependencies resolve per lockfile | Lock state requires auto-update |
| Allowed version forms | No non-compliant dynamic versions | `1.+` or `latest` in release |
| Approved registry | Internal coordinates from permitted sources only | Dependency confusion |
| Integrity verification | Artifact hashes/signatures valid | Checksum mismatch |
| Source/publisher review | Publisher and source approved | Unreviewed new maintainer |
| Lockfile diff review | Changes have owners/rationale | Unexpected transitive graph shift |
| SCA/advisories | Findings handled per risk tier | Unresolved critical blocker |
| Build tool pins | Wrappers/plugins/toolchains defined | Runner auto-fetches `latest` |
| Image/CI refs | Digest/SHA pinned per baseline | Mutable tag in production |
| Release identity | Deployed artifact matches tested artifact | Retagged or rebuilt outside gate |

### 19.3. Sample policy-as-code

An illustrative policy record, **not direct configuration for a specific CI provider**:

~~~yaml
policy_id: "SEC-DP-RELEASE-DEMO"
scope:
  applications:
    - "orders-api"
    - "orders-web"
  environments:
    - "release"
    - "production"
requirements:
  direct_versions: "EXPLICIT_OR_APPROVED_RANGE_WITH_LOCK"
  transitive_resolution: "LOCKED"
  lockfile_in_source_control: true
  approved_repositories_only: true
  dependency_integrity_check: true
  image_digest_pinning: true
  ci_external_code_reference: "APPROVED_IMMUTABLE_ID"
  dependency_changes_need_review: true
  vulnerability_review: "RISK_TIER_BASED"
  prohibit_silent_lock_updates_in_ci: true
  prohibit_skip_as_pass: true
evidence:
  required:
    - "source-commit"
    - "lockfile-digest"
    - "resolved-dependency-graph"
    - "integrity-verification-result"
    - "sbom-reference"
    - "security-scan-result"
    - "output-artifact-digest"
exception:
  requires:
    - "risk-owner"
    - "reason"
    - "expiry"
    - "compensating-control"
~~~

Verify whether policy is **enforced**, not just written in YAML. A design document is not runtime evidence.

## 20. Negative tests for dependency pinning

### 20.1. Why test failure paths?

A pipeline that always passes may be ignoring lockfiles or disabling integrity checks. Run **controlled negative tests** in test environments without disrupting production.

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **DP-T01** | Manifest and lockfile consistent | Locked restore PASS |
| **DP-T02** | Edit manifest version without updating lockfile | Locked restore FAIL/BLOCKED |
| **DP-T03** | Introduce policy-violating dynamic version | Policy gate FAIL |
| **DP-T04** | Alter transitive version in lock without approval | Review/policy gate catches change |
| **DP-T05** | Artifact bytes differ from integrity metadata | Verification FAIL |
| **DP-T06** | Colliding public package for internal package | Does not resolve from public registry |
| **DP-T07** | CI action uses mutable ref when policy requires SHA | Static workflow policy FAIL |
| **DP-T08** | Base image uses unapproved mutable tag | Container policy FAIL |
| **DP-T09** | Dependency has advisory exceeding threshold | Triaged/blocked/excepted per policy |
| **DP-T10** | Scanner fails to run due to timeout | Gate must not report PASS |
| **DP-T11** | Released artifact digest differs from deployed digest | Deployment verification FAIL |
| **DP-T12** | Build plugin fetches `latest` binary via external script | Inventory/policy finding |
| **DP-T13** | Lockfile modified without required review | Branch/review gate FAIL |
| **DP-T14** | Build on clean runner without cache | Uses trusted sources and locked graph |
| **DP-T15** | Secret scanner detects credential in dependency scripts/logs | Incident/secret policy triggered |
| **DP-T16** | Dependency revoked/yanked from registry | Fails per resolution policy; never auto-substitutes |

Tests must be **authorized and run on fixtures containing no real secrets**. Simulate artifact mismatches or package confusion using controlled test registries/sources; never attack public registries.

### 20.2. Inspect more than CI exit status

A CI step failure may not stem from the intended policy. For example, a locked restore might fail due to lost Internet connectivity; a non-zero exit code alone cannot prove drift controls work.

Prove the **cause of failure**, capture policy decision logs/traces, and pair with corresponding positive tests.

### 20.3. Clean-room builds

Use clean runners/containers with:

- Pinned toolchain.
- Approved registry configs and credentials.
- No unverified artifact caches.
- Committed lockfiles.
- Offline/restricted network tests where feasible.
- Recorded output graphs and digests.
- Comparison against approved records.

Builds passing solely on laptops with local caches are weaker evidence of reproducibility from official sources.

## 21. Design, implementation, and operating effectiveness

### 21.1. Design effectiveness

**Question:** Does the pinning policy cover dependency inputs affecting artifacts and supply-chain threats?

Evidence:

- Build/dataflow diagrams and threat model.
- Pinning/integrity/source policies.
- Ecosystem, plugin, image, and action inventories.
- Versioning/update/exception requirements.
- CI gate designs and expected failure behaviors.
- Risk approvals and owner mappings.

### 21.2. Implementation effectiveness

**Question:** Do pipelines and repositories enforce the policy?

Evidence:

- Versioned manifests/lockfiles.
- Gradle/Maven/npm/toolchain configuration reviews.
- CI logs for locked restores and dependency verification.
- SCA/SBOM/manifest resolution outputs.
- Negative tests for drift and checksums.
- Digest/SHA-pinned image/action references.
- Artifact provenance records.

### 21.3. Operating effectiveness

**Question:** Do controls function across releases and security events?

Evidence:

- Dependency update PRs, approvals, and test histories.
- Drift violations and remediations.
- Advisory handling, patch cadence, risk acceptance.
- Exception expirations/reviews.
- Incident responses, affected artifact recalls, and retests.
- Production artifact digest verification.
- Registry publish and CI permission audits.

Creating a lockfile once does not prove continuous operation if subsequent builds can bypass it.

## 22. Evidence quality and assurance conclusions

### 22.1. Evidence metadata

Each release/update assessment should record:

- Service/product ID and release/version.
- Source commit, branch, and review ID.
- Build ID, builder identity, and toolchain.
- Lockfile path/hash, package manager version.
- Resolved graph or SBOM reference.
- Repository/source and verification policy version.
- Dependency verification results.
- SCA/advisory results with rule/database dates where applicable.
- Inspected image/action references.
- Output artifact digest and deployed digest.
- Test cases, actual results, and reviewer.
- Exclusions, exceptions, findings, and residual risk.

### 22.2. Evidence integrity and protection

Evidence requires:

- Verified origin/provenance at an appropriate level.
- Clear access controls and retention.
- Zero raw production credentials.
- Avoiding sensitive payloads, private registry tokens, or unnecessary personal data.
- Clear traceability from findings to fixed artifacts.
- Tamper indicators for unauthorized edits.
- Stored methodology/tool versions enabling independent re-verification.

### 22.3. Conclusion statuses

- **Effective within assessed scope:** evidence shows pinning/integrity/update controls worked across scope and period.
- **Partially effective:** some ecosystems/sources locked while uncovered build inputs remain.
- **Ineffective:** evidence shows silent build drift, ignored integrity mismatches, or bypassed policies.
- **Insufficient evidence:** lacking test/scan/runtime results to conclude.
- **Exception approved:** residual risk conditionally accepted; does not mean control passed.
- **Not applicable:** reviewed justification for why control does not apply.

A report stating "lockfile present" is only **one piece of evidence**, insufficient to conclude.

## 23. Handling supply-chain incidents involving pinned dependencies

### 23.1. When a pinned version is found malicious or vulnerable

1. Identify package, version, artifact digests, and affected products.
2. Inspect build logs, SBOMs, provenance, and artifact inventories.
3. Classify whether the package ran during build, was bundled, executed, or is dev-only.
4. Assess exposure, CI/runtime privileges, and exfiltration risks.
5. Trigger incident response if compromise indicators appear.
6. Contain: disable deployments, revoke affected tokens/secrets, isolate runners if needed.
7. Select safe version/alternative; update lock and integrity metadata.
8. Review source, dependencies, install scripts, and registries.
9. Rebuild/retest in a trusted environment.
10. Verify actual deployed artifact digests and monitor.
11. Preserve evidence per procedure; never leak secrets in tickets.
12. Update root causes, source policies, controls, and detection.

### 23.2. How does pinning aid investigation?

With quality lockfiles/SBOMs/provenance:

- Identify which releases contain the risky version.
- Identify which image digests to recall.
- Identify which CI builds executed install scripts.
- Locate affected consumers across tenants/environments.
- Pinpoint when the package first appeared.
- Prioritize rebuilds and retests.

If a dependency's registry content was altered under the same version, **version strings alone cannot distinguish them**; artifact digests and provenance are required.

### 23.3. Yanked or unavailable packages

When a pin points to a missing artifact, never automatically fall back to `latest` just to keep builds green.

Controlled options:

- Restore from a trusted internal mirror with verified integrity.
- Move to an approved patched version via PR.
- Select an alternative library with review.
- Temporarily block releases absent a trusted source.
- Conditionally accept risk within authorized bounds and document it.

Supply chain availability must be engineered without breaking integrity for convenience.

## 24. KPIs/KRIs for dependency pinning

| Metric | Meaning | Limitations |
| --- | --- | --- |
| **Pinned dependency coverage** | % of direct/transitive/components with stable identities | Population may omit external downloads |
| **Locked build coverage** | % of release pipelines enforcing locks | Passing jobs might still lack integrity checks |
| **Integrity verification coverage** | % of artifacts verified via hashes/signatures | Hash sources might be untrusted |
| **Immutable image/action references** | % of prod refs using digests/SHAs per policy | Digests do not prove absence of CVEs |
| **Unapproved graph drift** | Resolutions occurring outside reviewed changes | Zero findings ≠ detection works |
| **Dependency update latency** | Time from triage to verified patched release | SLAs vary by risk tier, not absolute numbers |
| **High-risk vulnerable pinned deps** | Packages carrying unaddressed risk | One package can have huge blast radius |
| **Unknown provenance components** | Components lacking origin/build evidence | Incomplete SBOMs can mask gaps |
| **Unreviewed lockfile changes** | Changes lacking approval | Requires enforceable rules |
| **Dependency confusion tests pass** | Verified source isolation | Applies only to tested namespaces |
| **Expired supply-chain exceptions** | Overdue accepted risks | Must never count as compliant |
| **Released artifact traceability** | Artifacts linked to source/build/SBOM | Must reconcile deployed digests |
| **CI gate completeness** | Checks completed without skipping | Green pipelines can mislead |

### 24.1. Example metric interpretation

Suppose a release pipeline inventories 120 dependency artifacts, of which 96 have policy-compliant version selection and integrity verification evidence.

- **Assessed coverage = 96/120 = 80%** across the inventoried population.
- The remaining 24 artifacts are **gaps/unknowns**, not harmless.
- If 1 of those 24 is a build plugin with production token access, risk may be severe.
- Never say "the supply chain is 80% secure."

### 24.2. Avoid KPIs that freeze updates

Rewarding "never changing lockfiles" can trap teams on CVE-ridden versions for years. Balance:

- Stable/controlled graphs.
- Patch freshness.
- Vulnerability remediation.
- Exception lifetimes.
- Artifact/source integrity.
- Detection/test effectiveness.

The goal is **controlled and timely evolution**, not stagnation.

## 25. RACI and governance

| Role | Responsibilities |
| --- | --- |
| **Application owner** | Select direct dependencies, evaluate compatibility, update and test |
| **Build/platform owner** | Wrappers/toolchains, lockfile enforcement, CI gates, runners |
| **AppSec/supply-chain security** | Threat models, pinning/integrity policies, vulnerability triage |
| **Artifact registry owner** | Publish controls, trusted mirrors, immutable artifacts/audits |
| **SRE/release engineering** | Artifact promotion/deployment identity, rollbacks |
| **Risk owner** | Residual risk/exception decisions within authority |
| **Assurance/auditor** | Review sources/evidence/coverage/independence |
| **Incident response** | Triage compromises, containment, rebuilds, and recovery |
| **Procurement/legal/compliance** | Vendor/contract/license obligations where applicable |

Illustrative RACI:

| Activity | App owner | Build/Platform | AppSec | Registry owner | Risk owner | Assurance |
| --- | --- | --- | --- | --- | --- | --- |
| Define pinning policy | C | R | **A/R** | C | C | C |
| Apply lockfiles | **A/R** | R | C | I | I | C |
| Source and artifact verification | R | **A/R** | C | R | I | C |
| Update and test dependencies | **A/R** | R | C | I | I | C |
| Vulnerability triage | R | C | **A/R** | C | C | C |
| Approved exceptions | C | C | C | I | **A/R** | I |
| Release artifact traceability | R | **A/R** | C | R | I | C |
| Independent assurance conclusion | C | C | C | C | I | **A/R** |

Assign roles per system and risk tier, preserving separation of duties for high-impact changes to pinning/verification policies.

## 26. Sample assurance record for dependency pinning

The YAML below is a **hypothetical template**, claiming no tests were actually run:

~~~yaml
assessment_id: "DEPENDENCY-PINNING-DEMO-004"
service: "orders-api"
module: "SECURITY_SECURITY_ASSURANCE"
chapter: "Supply chain security"
topic: "Dependency pinning"
assessment_scope:
  environment: "integration"
  commit: "DEMO_NOT_VERIFIED"
  build_id: "DEMO_NOT_VERIFIED"
  artifacts:
    - "orders-api-image"
  ecosystems:
    - "gradle"
    - "npm"
    - "oci-image"
    - "ci-actions"
risk_owner: "Orders Product Risk Owner"
control_owner: "Build Platform Owner"
requirements:
  - "DP-REQ-01"
  - "DP-REQ-02"
  - "DP-REQ-03"
  - "DP-REQ-04"
  - "DP-REQ-05"
  - "DP-REQ-06"
security_claims:
  - "Resolved versions cannot drift without reviewed change"
  - "Artifact integrity is checked against trusted metadata"
  - "Images and CI actions use approved immutable identities"
  - "Vulnerable pinned packages are monitored and remediated"
verification_plan:
  - id: "DP-T01"
    test: "locked-install-positive"
    result: "NOT_RUN"
  - id: "DP-T02"
    test: "manifest-lock-mismatch"
    result: "NOT_RUN"
  - id: "DP-T05"
    test: "integrity-mismatch-detection"
    result: "NOT_RUN"
  - id: "DP-T07"
    test: "mutable-ci-action-rejected"
    result: "NOT_RUN"
  - id: "DP-T11"
    test: "deployed-artifact-digest-match"
    result: "NOT_RUN"
evidence_refs: []
dependency_inventory_ref: null
lockfile_digest: null
sbom_ref: null
artifact_digest: null
source_policy_version: "NOT_VERIFIED"
design_review: "PENDING"
implementation_review: "NOT_VERIFIED"
operating_review: "NOT_VERIFIED"
findings: []
approved_exceptions: []
assurance_conclusion: "INSUFFICIENT_EVIDENCE"
confidence: "LOW"
next_action: "Review scope and execute locked build and negative tests"
~~~

To become real evidence, replace placeholders with verified data: tool versions, hashes, lockfiles, registry evidence, run IDs, reviewer, results, timestamps, exclusions, and risk decisions.

## 27. Common mistakes

### 27.1. Assuming exact versions lock the whole graph

A direct dependency can pull transitive versions. **Fix:** verify the effective graph and lock state.

### 27.2. Committing lockfiles while CI silently rewrites them

Builds still drift over time. **Fix:** frozen/locked installs; mismatches must fail or trigger review.

### 27.3. Treating lockfiles as integrity proof

Locks only fix resolution. **Fix:** verify checksums/signatures/provenance from trusted sources.

### 27.4. Using `latest` tags for images and CI actions

Tags/branches can move. **Fix:** digests/full SHAs per policy and reviewed update automation.

### 27.5. Pinning versions and never updating

Vulnerabilities persist indefinitely. **Fix:** SCA monitoring, patch cadence, and exception expirations.

### 27.6. Inspecting only libraries while ignoring build plugins

Plugins run code with CI privileges. **Fix:** inventory plugins, wrappers, and code generators.

### 27.7. Assuming private registries are inherently trustworthy

Registries can be misconfigured, allow overwrites, or be compromised. **Fix:** RBAC, audits, immutability policies, integrity verification.

### 27.8. Trusting source checksums hosted alongside altered artifacts

Hashes cease to be trusted references. **Fix:** approved verification metadata and independent checks.

### 27.9. Neglecting dependency confusion

Same-named packages can resolve from public registries. **Fix:** namespace routing, source allowlists, negative tests.

### 27.10. Skipping review of install scripts

Pinned packages still run malicious build scripts. **Fix:** script reviews, runner isolation, minimal credentials.

### 27.11. Letting security scanner failures pass the gate

Coverage gaps get concealed. **Fix:** separate FAIL/BLOCKED/NOT_RUN states.

### 27.12. Not checking which release artifact actually deployed

SCA scanned image A while production runs image B. **Fix:** artifact digest chain and deployment verification.

### 27.13. Treating manifest-derived SBOMs as complete

May miss OS/native/bundled components. **Fix:** generate/reconcile SBOMs from final artifacts per scope.

### 27.14. Verbally accepting CVEs

No reviewer/expiry/rationale. **Fix:** time-bound exceptions with evidence and risk owner.

### 27.15. Ignoring multi-platform variants

Image digests/indexes can map to multiple architectures. **Fix:** inspect platform artifacts and runtime digests.

### 27.16. Using local caches as proof of reproducibility

Clean runners might pull different artifacts or fail. **Fix:** clean builds with trusted sources and integrity policies.

### 27.17. Closing findings upon PR merge

Artifacts have not been rebuilt/deployed/retested yet. **Fix:** confirm build/version/artifact deployment and verified closure.

### 27.18. Assuming signed artifacts cannot contain malware

Signers/builders can be compromised. **Fix:** signer trust, code/process reviews, isolated builders, and monitoring.

## 28. Dependency pinning implementation and assessment checklist

- [ ] Dependency inventory covers direct, transitive, plugins, toolchains, and external downloads.
- [ ] Release scope, risk tiers, owners, and approved repositories defined.
- [ ] Direct dependency version selections are stable or locked per policy.
- [ ] Transitive graph locked with diff review mechanisms.
- [ ] CI uses frozen/locked restores without auto-updating lock states.
- [ ] Policy-violating dynamic versions/tags detected and blocked.
- [ ] Build plugins, wrappers, and code generators have version/source controls.
- [ ] Package managers/JDK/Node/Go/Python runtimes governed within scope.
- [ ] Dependency integrity verification enabled and tested negatively.
- [ ] Hash/signature metadata protected with appropriate trust models and write access.
- [ ] Private package namespaces cannot illegally resolve from public registries.
- [ ] Package origins/publishers/install scripts reviewed during updates.
- [ ] Container base images pinned by digest where policy requires.
- [ ] OS packages and external install scripts included in inventory.
- [ ] CI actions/reusable workflows pinned to appropriate immutable identities.
- [ ] CI runners enforce minimal permissions and secret isolation.
- [ ] SCA/advisory monitoring remains active even when pinned versions stay static.
- [ ] SBOM covers the deployed artifact, not just direct dependencies.
- [ ] Release artifacts carry digests and provenance/identity metadata.
- [ ] Deployed artifact digests reconciled against tested artifacts.
- [ ] Dependency update PRs include old/new versions, rationale, diffs, tests, and reviews.
- [ ] Manifest/lock/registry mismatches rejected or investigated.
- [ ] Scanner timeouts/skips never count as PASS.
- [ ] Policies exist for compromised/yanked/missing packages.
- [ ] Risk-based patching and emergency response processes exist.
- [ ] Rollbacks never blindly revert to known malicious/vulnerable packages.
- [ ] Exceptions record owner, risk decision, expiration, and compensating controls.
- [ ] Evidence captures commit, lockfile hash, tool versions, build ID, artifact digest.
- [ ] Negative tests exist for lock drift, integrity mismatches, and source confusion.
- [ ] Periodic reviews triggered when ecosystems/package managers/registries change.
- [ ] Conclusions state scope, exclusions, confidence, residual risk, and untested gaps.

Checklists support governance; **they do not replace evidence from real builds and releases**.

## 29. Practice exercises

### Exercise 1 — Distinguishing direct and transitive pinning

A project pins direct library `2.4.0` without a lockfile. Next day, a build picks a new transitive parser version.

Tasks:

1. Draw the dependency graph.
2. Identify possible causes of drift.
3. Propose lock and verification controls.
4. Write a negative test for mismatch.
5. List evidence needed to prove the fix.

### Exercise 2 — Evaluating an npm pipeline

A frontend commits `package-lock.json`, yet CI runs a command that can update the lock without failing when modified.

Design a gate covering:

- Frozen/locked install.
- Lockfile consistency.
- Change diff review.
- SCA and script risk.
- Integrity verification.
- Artifact digest/CI run evidence.

Explain why lockfile presence alone is insufficient.

### Exercise 3 — Container image updates

Production runs a runtime image by tag. Pre-release scanning evaluated digest A, yet at deployment the tag pointed to digest B.

Write security requirements, acceptance criteria, and a verification plan proving deployed digests match reviewed artifacts, addressing multi-platform and vulnerability refresh.

### Exercise 4 — Dependency confusion

An internal package collides in name with a public registry package. Write a risk scenario and controls for namespaces, repository routing, publisher trust, negative tests, and incident response. Never attack public registries outside authorized environments.

### Exercise 5 — Malicious pinned package

A package pinned and used for 6 months is disclosed as having a malicious install script.

List:

- Builds that may have executed the script.
- Affected artifacts/versions/digests.
- Potentially exposed permissions and secrets.
- How to contain, revoke, rebuild, test, and monitor.
- Evidence to retain and residual risk conclusions.

## 30. Self-check questions

1. What is dependency pinning and what is its main security goal?
2. How does an exact direct version differ in scope from a lockfile?
3. Why does pinning not automatically guarantee artifact integrity?
4. Is version `1.2.3` sufficient to verify bytes from a registry?
5. How does a reproducible dependency graph differ from a bit-for-bit reproducible build?
6. What risks do dynamic versions and mutable tags create?
7. Can a transitive dependency change while the direct version stays constant?
8. Does a Gradle version catalog replace a dependency lockfile?
9. How does Gradle dependency verification differ from dependency locking?
10. Is Maven `dependencyManagement` a full-graph lockfile?
11. What does `npm ci` control, and what does it fail to prove?
12. Why must npm package lifecycle scripts be managed?
13. What role does `go.sum` serve, and why should it not be equated with `package-lock.json`?
14. What conditions must `pip --require-hashes` satisfy?
15. Why is pinning a container image digest stronger than using the `latest` tag?
16. Does a digest prove a container image has no vulnerabilities?
17. What risk does pinning a GitHub Action by commit SHA reduce?
18. Why can a pinned CI action still be dangerous?
19. How does dependency confusion differ from typosquatting?
20. What controls does an internal registry need?
21. What is the limit of checksums fetched from the same compromised server?
22. How do signatures and provenance support integrity/trust?
23. How do SBOMs differ from lockfiles?
24. Does an SCA advisory match mean the package is exploitable?
25. Why must pinned dependencies still be updated for security advisories?
26. What evidence should a dependency update PR contain?
27. What test proves CI actually rejects lockfile mismatches?
28. Why does a CI failure from a network outage not prove pinning policies work?
29. How do you verify the deployed artifact matches the scanned artifact?
30. When a package is yanked, why not automatically fall back to `latest`?
31. What risks exist in build plugins and wrappers?
32. Why are local caches insufficient as reproducibility evidence?
33. How does design effectiveness differ from operating effectiveness in pinning?
34. Does an approved exception count as a security control PASS?
35. Does 80% coverage mean the supply chain is 80% secure?
36. Upon discovering a malicious pinned package, how should secrets and runners be audited?
37. Why should policies not reward keeping dependencies frozen forever?
38. Which changes should trigger re-evaluating pinning assurance?

## 31. Summary

**Dependency pinning** locks versions or content identifiers of components used in builds and releases, curbing dependency drift, improving reproducibility, and aiding supply chain investigations. An effective program coordinates **exact direct versions, transitive lockfiles, trusted repository routing, artifact integrity verification, digest/SHA pinning for images and CI, toolchain controls, SBOM/SCA, provenance, approved updates, and incident response**. Pinning does not prove package safety, block all malicious releases, or replace patch management; leaving vulnerable versions pinned indefinitely is itself a risk. In the **SECURITY_SECURITY_ASSURANCE** module, assess **risk → requirement → control → locked/verified build → artifact/deployment evidence → finding → remediation/retest**, separating design, implementation, and operating effectiveness. All conclusions must bind scope, commits, lockfiles, builds, artifact digests, tool versions, timestamps, test coverage, and residual risk; whenever dependency ecosystems or build pipelines change, assurance must be reassessed.
