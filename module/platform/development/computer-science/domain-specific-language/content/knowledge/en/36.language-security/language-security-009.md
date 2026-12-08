# Tooling Supply Chain for a DSL

A DSL (*Domain-Specific Language*) project consists of more than a grammar and compiler source code. To create, test, package, and distribute a DSL release, the development team also depends on parser generators, compilers, build systems, package managers, libraries, plugins, container images, CI runners, artifact registries, and many other tools.

The **tooling supply chain** encompasses all people, processes, systems, and artifacts involved in building, testing, packaging, signing, distributing, and deploying software. In a DSL project, this chain includes both the language-creation tools and the dependencies used by the compiler and runtime.

A vulnerability in a parser generator, a hijacked build plugin, a spoofed package, or an artifact replaced after build can compromise the compiler and all executed DSL programs. Therefore, DSL security must examine both the source code and the tools that turn source into runnable artifacts.

For example, a pipeline may generate a parser from a grammar, compile the compiler, package the runtime, and publish an SDK. If an untrusted generator version is downloaded during build, the generated parser code may contain unexpected behavior even though the project's grammar and source code never changed.

Protecting the tooling supply chain aims to ensure that released artifacts originate from verified sources and dependencies, are built by trustworthy processes, have not been tampered with, and can be traced back to their origin.

## 1. Components of a DSL Supply Chain

A DSL supply chain typically spans multiple layers:

- Source repositories containing grammars, compiler, runtime, schemas, plugins, and tests.
- Development tools such as IDEs, formatters, linters, and parser generators.
- Build systems and package managers.
- Dependency registries and artifact repositories.
- CI runners, build workers, and container images.
- Vulnerability, license, and quality scanners.
- Systems generating SBOMs, provenance, and signatures.
- Distribution channels for compilers, runtimes, SDKs, and extensions.
- Deployment and update environments.

This chain can be viewed as a flow:

```mermaid
flowchart LR
    A["Source and grammar"] --> B["Toolchain and dependencies"]
    B --> C["Build / Generate"]
    C --> D["Test and scan"]
    D --> E["Package"]
    E --> F["SBOM and provenance"]
    F --> G["Sign artifact"]
    G --> H["Artifact registry"]
    H --> I["Verify and deploy"]
    I --> J["DSL Runtime"]
```

Each stage receives inputs, produces outputs, and relies on a specific set of permissions. Security must cover data integrity, tool identity, execution privileges, and traceability.

## 2. Why Does a DSL Supply Chain Have Specific Risks?

A DSL compiler or runtime may execute user-supplied logic. If the toolchain is compromised, the impact can spread from the build process to every DSL program running on the platform.

Examples:

- A tampered parser generator can emit a parser containing malicious code.
- A compiler plugin can read source, secrets, or build data.
- A spoofed runtime package can alter DSL semantics.
- A hijacked CI runner can steal signing keys.
- An overwritten artifact registry can serve the wrong compiler.
- An extension package can execute code in a runtime with broad privileges.
- An unverified container image can include planted binaries or tools.

DSLs often include code-generation components, schema registries, and plugin ecosystems. Consequently, the team must manage not only runtime dependencies, but also parser-generation tools, compilers, language servers, code generators, and generated artifacts.

## 3. Threat Model and Assets to Protect

Before applying technical controls, identify assets and trust boundaries.

Critical assets include:

- Source code and commit history.
- Grammars, schemas, and API contracts.
- Build scripts and generator templates.
- Dependency manifests and lockfiles.
- CI credentials and signing keys.
- Build artifacts and package metadata.
- SBOMs, provenance, and attestations.
- Release permissions and deployment credentials.
- DSL programs, extension packages, and runtime configurations.

Actors that can pose risks:

- External attackers submitting malicious pull requests.
- Compromised package maintainer accounts.
- Dependency takeovers or typosquatting.
- Plugins with excessive privileges.
- Compromised shared CI runners.
- Insiders with write access to artifacts or release signing.
- Replaced artifact mirrors or registries.
- Malicious build scripts introduced into source.

The threat model should determine what an attacker can read, modify, execute, or publish, and from there design least privilege and independent controls at every step.

## 4. Tooling and Dependency Inventory

You cannot protect components the team does not know it uses.

A good inventory should list:

- Tool name and vendor.
- Version.
- Download source.
- Checksum or signature if available.
- Intended purpose.
- Dependent build tasks or runtime components.
- Owner and party responsible for updates.
- License.
- Criticality level.
- Replacement or update procedure.

For a DSL, the inventory must include parser generators, grammar compilers, annotation processors, code generators, formatters, language server frameworks, plugins, schema compilers, and test engines.

### Dependency Graph

Build systems create graphs of direct and transitive dependencies. A single declared package can pull in dozens of additional dependencies. Risk does not reside solely in packages developers explicitly add.

You should be able to answer:

- Which packages are bundled into the compiler?
- Which packages are used only in tests?
- Which dependencies enter the runtime artifact?
- Which plugins execute during the build?
- Which versions are used in releases?
- Which components need updating when a vulnerability is disclosed?

## 5. Version Pinning and Lockfiles

Dependency versions must be controlled so builds do not unexpectedly pull in new versions.

Wide version ranges can cause two builds of the same source to pull different dependencies. Lockfiles record exact versions and typically source or checksum details.

Illustrative example:

```text
dependencies:
  parser-generator:
    version: 4.2.1
    source: internal-approved-registry
    checksum: sha256:...
  runtime-library:
    version: 3.8.0
    source: public-registry
    checksum: sha256:...
```

The syntax above is conceptual. Each package manager has its own lockfile format.

Pinning improves build reproducibility, yet does not mean a pinned version stays safe forever. When a dependency has a vulnerability, the team must deliberately update, review changes, and re-run relevant checks.

### Avoid Floating Dependencies

Never use unversioned dependencies, default branches, or movable tags in release builds. If referencing a source repository, pin an immutable commit hash and verify the repository belongs to a trusted organization.

## 6. Package Registries and Trusted Sources

Package managers often fetch dependencies from public or internal registries. If download sources are uncontrolled, attackers can introduce spoofed packages or alter published packages.

Controls:

- Use approved registries.
- Configure explicit namespaces and scopes.
- Block or gate untrusted repositories.
- Verify checksums or signatures where supported by the package manager.
- Use audited internal proxies or mirrors.
- Restrict who can publish packages.
- Protect critical package names against takeover.
- Guard against dependency confusion between internal and public packages.

### Dependency Confusion

If tooling looks up packages by name without distinguishing registries, an attacker can publish a public package sharing an internal package name. The package manager may mistakenly download the higher-versioned or misprioritized public package.

Configure scopes and registry mappings so internal packages resolve strictly from designated sources. Never rely on package names alone to establish trust.

## 7. Protecting Parser Generators and the Compiler Toolchain

Parser generators and compilers are especially critical because they transform grammars or DSL source into executable code.

Controls needed:

- Binary or package origin.
- Version and checksum.
- Publisher signature if available.
- Loaded plugins or extensions.
- Code-generation templates.
- Environment in which the generator runs.
- Permissions to read source and write outputs.
- Toolchain update and rollback procedures.

Whenever possible, builds should use toolchains packaged in immutable images or fetched from verified internal registries.

### Generated Code Is Also an Artifact

Code generated from grammars may be committed or packaged. If the parser generator is compromised, generated source can contain malicious behavior. Therefore, changes to generated code require diff reviews and provenance linking generator version and input grammar.

## 8. Build Scripts and Plugins

Build scripts typically access the filesystem, network, environment variables, and runner credentials. Plugins may execute code inside the same build process.

A build plugin is not mere configuration; it is an executable dependency.

Principles:

- Use plugins only from approved sources.
- Pin plugin versions.
- Review build script changes.
- Restrict build job permissions.
- Never grant signing credentials to jobs that do not need them.
- Never run untrusted scripts in environments holding secrets.
- Check whether plugins download additional binaries or scripts from the network.
- Monitor plugin behavior upon upgrades.

### Build Logic from Pull Requests

Pull requests can modify build scripts or plugin declarations. If CI runs that code with registry write tokens, an attacker can exfiltrate credentials or publish counterfeit artifacts.

Builds and tests for untrusted pull requests must run with minimal privileges, no release secrets, and no write access to trusted caches or registries.

## 9. CI Runners and Build Isolation

CI runners are the execution environment for source and build scripts. If a runner is shared across jobs without proper resets, data or credentials can leak between jobs.

Controls:

- Use ephemeral runners or clean workspaces.
- Separate build/test jobs from release/sign jobs.
- Never run untrusted code on runners holding long-lived credentials.
- Restrict network egress where possible.
- Run under non-administrative users.
- Use container images pinned by digest.
- Wipe workspaces and temporary credentials after jobs.
- Keep runners and host OS patched.
- Monitor anomalous behavior.

### Build Isolation

Containers, VMs, or sandboxes can restrict filesystems and networking. Containers package environments but are not automatically absolute security boundaries; container privileges, kernel, mounted volumes, and credentials still require control.

If builds require network access to fetch dependencies, restrict endpoints and use a dependency proxy. Hermetic builds reduce network dependence during task execution.

## 10. Hermetic Builds

A **hermetic build** depends solely on declared and controlled inputs rather than implicit state on the build machine.

Common sources of non-determinism:

- Tools discovered via `PATH`.
- Machine-specific environment variables.
- Dynamically downloaded packages.
- Locale and timezone.
- Current timestamp.
- Files outside the workspace.
- Network responses.
- Unpinned dependencies.
- Caches from unknown origins.

To make builds more hermetic:

1. Lock toolchains and dependencies.
2. Declare all inputs in the build graph.
3. Use deterministic build environments.
4. Restrict network access.
5. Normalize encoding, locale, and timezone.
6. Prohibit undeclared files outside the workspace.
7. Emit outputs into dedicated directories.
8. Record build configurations and versions.

Hermeticity aids reproducibility and reduces opportunities for attackers to inject inputs from the external environment.

## 11. Reproducible Builds

A **reproducible build** is the ability to produce identical artifacts from the same source, dependencies, and toolchain under defined conditions.

Two independent builds can compare artifact checksums to confirm identical outputs. If they differ, investigate timestamps, paths, random seeds, file ordering, or environment factors.

For a DSL, reproducibility can apply to:

- Generated parsers.
- Compiler binaries.
- Language servers.
- Runtime packages.
- SDKs and generated client/server code.
- Plugin packages.
- Container images.

Reproducible builds assist artifact verification, yet do not prove the original source is safe. Malicious source can still be built reproducibly. Combine them with code review, scanning, provenance, and policy.

## 12. Artifact Provenance

**Provenance** is information describing the origin and creation process of an artifact.

A provenance statement may record:

- Source repository and commit.
- Build workflow and job identity.
- Builder image or runner identity.
- Toolchain versions.
- Dependency materials.
- Build parameters.
- Build timestamp.
- Artifact digest.
- Relationship between inputs and outputs.

Provenance lets recipients verify which source and which process produced an artifact.

### Attestation

An attestation is a structured claim about an artifact or its build process, typically signed by a trusted identity. Consumers can verify the signature, subject digest, and predicate before accepting an artifact.

An attestation is only meaningful when trust policy clearly defines who is allowed to publish and which builders are trusted.

## 13. SBOM — Software Bill of Materials

A **Software Bill of Materials (SBOM)** is an inventory of software components contained in an artifact or product.

An SBOM may include:

- Package name.
- Version.
- Package identifier.
- Supplier or origin.
- Dependency relationships.
- License.
- Hash or reference.
- Metadata of the containing artifact.

For a DSL, an SBOM can list compiler dependencies, runtime libraries, parser generator components, plugins, and packages bundled with the SDK.

An SBOM helps teams respond rapidly when a dependency vulnerability is disclosed: which products use that package, at which version, and which components pull it in.

### An SBOM Is Not a Security Certification

An SBOM only describes components based on collected data. It does not prove packages are vulnerability-free, malware-free, or securely built. Pair it with vulnerability scanning, provenance, and policy.

## 14. Artifact Signing and Verification

After building and packaging, artifacts can be digitally signed. Signatures let recipients verify the artifact has not been altered and was signed by a trusted identity.

Conceptual flow:

```mermaid
flowchart TD
    A["Build artifact"] --> B["Compute digest"]
    B --> C["Generate provenance and SBOM"]
    C --> D["Sign artifact / attestation"]
    D --> E["Publish to registry"]
    E --> F["Consumer downloads artifact"]
    F --> G["Verify signature and digest"]
    G --> H{"Trust policy satisfied?"}
    H -->|Yes| I["Allow install or deploy"]
    H -->|No| J["Reject and alert"]
```

Signing does not encrypt the artifact. It provides proof of integrity and signer identity. If the private signing key is stolen, an attacker can sign malicious artifacts. Therefore, key management is as important as enabling signing.

### Digest

A digest is a hash of the artifact's contents. Consumers should verify digests after downloading to detect corruption or replacement. Digests also identify immutable artifacts.

## 15. Managing Signing Keys and Identities

Signing keys are high-value assets. If a key is compromised, an attacker can produce artifacts that verify as coming from the organization.

Management controls:

- Store private keys in appropriate KMS or HSMs.
- Restrict who and which jobs may request signing.
- Use short-lived identities or workload identities where possible.
- Never store keys in source, images, or logs.
- Separate build permissions from signing permissions.
- Maintain rotation and revocation procedures.
- Audit every signing operation.
- Define how to handle artifacts signed with a revoked key.

### Keyless Signing

Some systems use CI workflow identities instead of storing long-lived private keys. A signing service authenticates workload identity and issues short-lived signatures.

This model reduces secret-management risk while still requiring policies defining which repositories, branches, workflows, and builders are permitted to sign.

## 16. SLSA and Supply-Chain Assurance Levels

SLSA (*Supply-chain Levels for Software Artifacts*) is a framework of practices for strengthening build integrity and provenance trust.

Common concepts include:

- Defined build process.
- Verifiable builder identity.
- Automatically generated provenance.
- Appropriate build isolation and permissions.
- Controlled source and dependencies.
- Artifacts bound to the process that built them.

Never treat a SLSA level label as proof that software has no vulnerabilities. It describes assurances about how artifacts were built and what provenance is provided. Teams must define requirements suited to real risks and build systems.

## 17. Vulnerability Scanning and Management

Dependency scanners compare discovered packages against vulnerability databases and advisories.

Scanning can happen at multiple points:

- When adding dependencies.
- On a recurring schedule.
- Before merging.
- When cutting a release.
- When new SBOMs or advisories are published.

Results should report package, version, vulnerability ID, severity, affected range, and dependency path.

### Do Not Rely Only on Severity

A critical vulnerability in an unexecuted package carries a different risk than a high-severity bug in a parser processing untrusted input. Evaluate:

- Is the component included in the artifact?
- Is the vulnerable code reachable?
- Can DSL inputs trigger it?
- Are mitigations or patches available?
- Are there active exploits or additional advisories?

Policies can block releases past thresholds, provided a documented exception process exists with approvers and remediation deadlines.

## 18. Licenses and Legal Provenance

Dependencies can carry licenses with varying distribution terms. A commercial artifact may require license notices, source offers, or other obligations depending on the license and usage.

CI can:

- Collect license metadata.
- Detect unapproved licenses.
- Generate third-party notices.
- Check prohibited packages.
- Record exceptions and justifications.

Avoid inferring licenses solely from package names or a single file when metadata is ambiguous. License compliance requires explicit policies and reviews.

## 19. Plugin Ecosystem and Extension Packages

A DSL may let users install plugins extending grammars, built-in functions, formatters, or runtime behavior. Plugins expand the attack surface because they can execute during builds or at runtime.

A plugin system must define:

- Manifests and plugin identities.
- Versions and dependencies.
- API/ABI compatibility.
- Requested permissions.
- Distribution sources.
- Signatures and provenance.
- Sandbox model.
- Updates and revocation.
- Compatibility policies.

### Least Privilege for Plugins

A formatter plugin only needs to read source and return formatted text. It does not need production database access or arbitrary networking.

Runtime plugins may require specific capabilities. The host should display requested permissions and deny permissions not permitted by policy.

### Plugin Signing

Registries can require plugins to be signed by verified publishers. Clients verify signatures and compatibility before installation. Signatures do not replace plugin reviews or sandboxed execution.

## 20. Protecting Schema Registries and Generated Artifacts

DSLs often rely on shared schemas, grammar packages, or API contracts. If the schema registry is tampered with, the compiler may accept or reject programs under wrong semantics.

Controls needed:

- Who may publish schemas.
- Are schema revisions immutable?
- Do consumers pin revisions?
- Is compatibility checked before publishing?
- Do schema-generated artifacts have provenance?
- Are caches invalidated when schemas change?

Generated parsers, client SDKs, and server stubs must also link to their source contract, generator version, and options. If generated artifacts are published separately, they need digests and provenance just like other packages.

## 21. Protecting Container Images and Toolchain Images

CI commonly runs builds inside container images holding the JDK, parser generator, package manager, and scanning tools.

Images must be:

- Pulled from approved registries.
- Pinned by digest rather than mutable tags alone.
- Scanned for dependency and OS package vulnerabilities.
- Signed and verified if supported by the process.
- Updated regularly.
- Built from reviewed Dockerfiles or recipes.
- Run with minimal privileges.
- Free of leftover compiler caches or unnecessary credentials.

Tags like `latest` can point to different images between builds. Digest pinning identifies the exact image in use.

Never place signing keys, registry passwords, or secrets into image layers. Deleting a secret in a later layer does not remove it from image history.

## 22. Secure Release Pipeline

Build, test, package, sign, and deploy should be distinct steps with separate permissions.

A release pipeline might:

1. Check out a reviewed commit.
2. Verify branch, tag, and commit policies.
3. Restore dependencies from trusted registries.
4. Build in a pinned environment.
5. Run tests and security scans.
6. Generate SBOM and provenance.
7. Compute digests and sign artifacts.
8. Publish to a controlled registry.
9. Verify artifacts after publishing.
10. Deploy artifacts by verified digest.

Pull-request jobs generally need neither publish nor signing privileges. Release jobs should use protected environments, approvals, and narrowly scoped workload identities.

### Immutable Releases

Once published, never overwrite the same version tag with a different artifact. Use immutable versions and digests so consumers know precisely which binary is installed.

## 23. Artifact Registries and Package Distribution

Registries store artifacts and metadata. They also form a trust boundary between publishers and consumers.

Controls:

- Authentication and authorization for pull/push.
- Namespaces by project or organization.
- Restricted publish permissions.
- Immutable version policies.
- Retention and deletion policies.
- Audit logs.
- Replication with digest verification.
- Malware and vulnerability scanning where available.
- Signature and provenance checks on download.

If mirrors or proxies exist, ensure mirrors cannot silently swap packages. Digests and signatures let consumers verify contents independently of the download location.

## 24. Consumer-Side Verification

Protecting the publisher is not enough. Developer workstations, downstream CI, and production deployments must also verify artifacts before use.

Consumers can check:

- Artifact digest matches metadata.
- Signature is valid.
- Signer satisfies trust policy.
- Provenance points to an authorized repository and workflow.
- Source commit belongs to a valid branch or release tag.
- Builder image and toolchain are accepted.
- SBOM does not violate policy.
- Artifact version is compatible with the runtime.

If any mandatory check fails, the installer or deployment controller must reject the artifact or require an explicit exception workflow.

## 25. Supply-Chain Incident Response

When a dependency, plugin, or toolchain is found compromised, the team must determine the blast radius.

Common steps:

1. Identify the affected package, version, digest, and time window.
2. Find builds, artifacts, and releases that used that component.
3. Inspect provenance, CI logs, and signer identities.
4. Isolate at-risk credentials or runners.
5. Revoke or mark affected artifacts untrusted.
6. Produce clean builds with verified dependencies.
7. Re-sign and re-release artifacts.
8. Notify consumers per procedure.
9. Check whether runtimes or DSL programs were affected.
10. Preserve evidence and update policies to prevent recurrence.

### Revocation and Rebuild

Deleting a package from a registry is insufficient if artifacts have already been downloaded or installed. You must know which digests were affected, where they are running, and how to update or roll back.

If a signing key is compromised, revoke the key, update trust stores, and identify every artifact signed during the untrusted window.

## 26. Example Artifact Provenance Manifest

A simple manifest can record build metadata:

```json
{
  "artifact": {
    "name": "dsl-runtime",
    "version": "2.4.0",
    "digest": "sha256:..."
  },
  "source": {
    "repository": "example/dsl-platform",
    "commit": "abc123..."
  },
  "builder": {
    "workflow": "release.yml",
    "identity": "trusted-ci-release",
    "imageDigest": "sha256:..."
  },
  "materials": [
    {
      "name": "parser-generator",
      "version": "4.2.1"
    },
    {
      "name": "runtime-library",
      "version": "3.8.0"
    }
  ]
}
```

This is a conceptual example, not a substitute for standard provenance schemas. In real systems, use an attestation format supported by tools and consumers, complete with signature and subject digest.

## 27. Developer Workstation Policies

The supply chain starts on developer machines. Workstations may hold source, registry tokens, SSH keys, and signing access.

Useful practices:

- Use managed toolchain versions.
- Never run scripts from unknown-origin dependencies.
- Enable MFA for source control and package registries.
- Use short-lived credentials.
- Keep OS and IDEs/plugins updated.
- Separate work and personal accounts.
- Avoid storing production signing keys on developer machines unless required.
- Verify packages before installing.
- Review build script and dependency changes.
- Report suspicious packages or extensions.

Developers should not have to verify every dependency manually. Platforms should automate inventory, policy enforcement, and alerts to minimize manual steps.

## 28. Common Security Mistakes

**Scanning source code only.** Parser generators, plugins, dependencies, and build images can also be compromised. Inventory the entire toolchain.

**Using wide version ranges in releases.** Builds can pull different dependencies across runs. Pin versions and use lockfiles.

**Trusting registries because of familiar names.** Packages can suffer takeovers or dependency confusion. Verify namespaces, sources, digests, and publishers.

**Granting pull requests write access to caches or registries.** Untrusted code can replace artifacts used by releases. Separate trust boundaries and writer privileges.

**Using long-lived runners holding secrets.** One compromised job can steal leftover credentials. Prefer ephemeral runners and short-lived secrets.

**Omitting provenance.** Hard to trace which commit and builder created an artifact. Emit attestations bound to digests.

**Signing without verifying.** Signatures do nothing if consumers do not check signers and policies. Enforce verification before installing or deploying.

**Leaving signing keys in long-lived CI variables.** Tokens can leak via logs or malicious jobs. Use KMS/HSM or workload identities and separate permissions.

**Not pinning container images.** Mutable tags can change contents. Pin digests and verify images.

**Treating SBOMs as proof of safety.** SBOMs only list components. Combine scanning, provenance, review, and policies.

**Leaving plugins uncontrolled.** Plugins can run code with build or runtime privileges. Pin, sign, restrict capabilities, and sandbox.

**Lacking artifact revocation procedures.** Downloaded malicious artifacts can keep running. Track digests, revoke, and rebuild.

## 29. Process for Securing the Tooling Supply Chain

Implementation can follow this sequence:

1. Inventory source, grammars, compilers, parser generators, plugins, dependencies, build images, and artifacts.
2. Build dependency graphs and identify which components enter releases.
3. Select approved registries and namespaces.
4. Pin toolchains and dependencies; maintain lockfiles.
5. Review build scripts, plugins, and workflow changes.
6. Use clean, ephemeral, least-privileged runners.
7. Make builds hermetic and deterministic as far as possible.
8. Scan dependencies, container images, and licenses per policy.
9. Generate SBOMs for released artifacts.
10. Generate provenance and attestations bound to artifact digests.
11. Sign artifacts using securely managed identities.
12. Publish to registries with access control and auditing.
13. Verify signatures, provenance, and policies on the consumer side.
14. Monitor advisories and update dependencies under control.
15. Establish incident response, revocation, and rebuild procedures.
16. Periodically test build reproducibility and recovery from compromise.

## 30. Self-Check Questions

1. What is the tooling supply chain and which components does it include in a DSL project?
2. Why do parser generators and compiler toolchains require special protection?
3. How do dependency inventories and dependency graphs aid vulnerability investigations?
4. How do version pinning and lockfiles support reproducibility?
5. Under what circumstances does dependency confusion occur?
6. What risks can build plugins pose to CI runners?
7. Why should untrusted pull requests not receive signing or publish credentials?
8. How does a hermetic build differ from a reproducible build?
9. What evidence do provenance and attestations provide about an artifact?
10. How does an SBOM help scope vulnerability impact?
11. Why must artifact signing be paired with key management?
12. What build assurances does SLSA focus on?
13. How should dependency scanning account for reachability and context?
14. How should a DSL plugin ecosystem control identity, permissions, and versions?
15. How should container images be pinned and verified?
16. What should consumers verify before installing or deploying an artifact?
17. If a parser generator is compromised, which artifacts must the team trace and remediate?
18. Design a secure release pipeline for a DSL compiler, from commit to package registry and deployment, specifying each job's permissions.

The tooling supply chain determines which source and dependencies become the compiler, runtime, and extensions users actually install. When toolchains are pinned, builds are isolated, artifacts carry SBOMs and provenance, signatures are verified, and release privileges are restricted, a DSL project reduces the risk that a single compromised component spreads across the entire ecosystem.
