# Package integrity – Verifying software package integrity in the supply chain

## Learning objectives

After this lesson, you will be able to:

- Explain **package integrity** in the software supply chain and distinguish it from authenticity, provenance, vulnerability assessment, license compliance, and reproducible builds.
- Model paths packages traverse across **registries, repository mirrors, resolvers, caches, build runners, artifact repositories, deployments, and runtimes**; identify trust boundaries and actors capable of altering contents.
- Correctly apply the roles of **cryptographic digests/checksums, digital signatures, keyless signing, provenance attestations, dependency lock/verification metadata, and SBOMs**.
- Identify factors that weaken verification: fetching digests from the same compromised source, ignoring verification failures, auto-updating baselines without review, leaked signing keys, mutable packages, dependency confusion, and substituted transitive dependencies.
- Design dependency verification mechanisms for **Maven/Gradle** and govern organization-published packages from build to production.
- Write verifiable security requirements and acceptance criteria for dependency/artifact integrity, including when registries, mirrors, signing services, or CI caches fail.
- Build tests, audit evidence, and finding remediation workflows from **risk → requirement → control → verification → evidence → remediation/retest**.
- Establish continuous assurance for package integrity rather than scanning only once at release time.

## 1. What is package integrity?

**Package integrity** is the property ensuring the contents of a software package, along with the artifacts required to identify that exact package, **have not been altered without authorization or unintentionally relative to trusted/approved content** at points along the supply chain.

A "package" can be:
- Direct or transitive application dependencies: JARs, POMs, Gradle module metadata, JavaScript/Python libraries, and package archives.
- Plugins for build/test/deploy, compiler toolchains, or scripts executing in pipelines.
- Organization-built artifacts: JARs, WARs, ZIPs, container images, Helm charts, or release bundles.
- Metadata governing package identity and resolution: name, group/namespace, version, repository, dependency graph, manifest, and digest.

A package sharing the same name/version yet carrying **different bytes** can alter build or runtime behavior. Changes may stem from attackers, operational errors, compromised registries/mirrors, poisoned caches, republished artifacts, dynamic version ranges, or misconfigured resolvers.

**Security assurance** does not merely ask "do we have checksums?" It asks:

1. **Which exact package** are we trusting and why?
2. Do contents **at every fetch/use/deploy** match the approved content?
3. From **which trust source** did that approval originate, and who can modify it?
4. Is there verification evidence for the **exact build/deployment/environment**?
5. If verification fails, does the system **halt or silently proceed**?
6. If a package was already consumed before detection, can the blast radius be identified and remediated?

### First example

An application uses `com.example:report-utils:2.3.1` from a Maven repository. On day one, the artifact has SHA-256 `H1`. Days later, a compromised mirror returns different bytes with SHA-256 `H2` under the identical `group:artifact:version` coordinates.

- Pinning version `2.3.1` alone **does not ensure** bytes stayed unchanged.
- Computing SHA-256 of the received file tells you digest `H2`, **not whether H2 is right or wrong**.
- If an expected digest `H1` was established via a trusted process and protected from tampering, the system detects `H2 ≠ H1`.
- If the expected digest is fetched simultaneously from that same compromised mirror and the attacker alters both artifact and checksum, comparison can still falsely "PASS."
- A trusted signature with matching signer/identity policy adds evidence of signing origin; yet keys/identities can be compromised, and signed packages can still contain malware.

**Core takeaway:** package integrity is about **establishing a chain of trust from the decision to accept a package to the moment it executes**, not merely computing a hash function.

## 2. Boundaries of package integrity and related concepts

| Concept | Primary question | What it does not prove on its own |
| --- | --- | --- |
| **Integrity** | Do bytes/metadata in use match approved content? | Whether the package is safe or signer trustworthy |
| **Authenticity** | Did the package/signature come from a verified source or identity? | Code has no vulnerabilities or malicious behavior |
| **Provenance** | Who/which process built the package, from which source/materials? | Source/build had no flaws if builder/source compromised |
| **Cryptographic hash** | Which digest does this content produce? | That the digest is a trusted expected value without a baseline |
| **Digital signature** | Who held the signing key/identity that signed the message? | Signer was not compromised and content is safe |
| **SBOM** | Which components is the software declared to contain? | That all bytes were verified or all components are valid |
| **Vulnerability scanning** | Are known and potentially relevant vulnerabilities present? | Package lacks malware or was not substituted |
| **Reproducible build** | Do two build environments yield identical outputs under equivalent conditions? | Inputs/toolchains are trusted or source is benign |
| **License compliance** | Does package usage comply with license terms? | Package is intact and secure |
| **Availability** | Can the package be downloaded on time? | Downloaded bytes are trustworthy |

Controls reinforce one another. Never substitute an SCA "no CVEs" result for integrity verification, or use a valid signature to claim vulnerabilities were checked.

## 3. Where do packages travel?

### 3.1. Dependency flow from upstream to runtime

~~~mermaid
flowchart LR
    AUTHOR["Upstream maintainer / publisher"] --> REG["Public registry"]
    REG --> MIRROR["Organization proxy / mirror"]
    MIRROR --> RES["Maven/Gradle resolver"]
    RES --> CACHE["Developer/CI cache"]
    CACHE --> BUILD["Build / tests / packaging"]
    BUILD --> REPO["Internal artifact repository"]
    REPO --> DEPLOY["Deploy / image pull"]
    DEPLOY --> RUN["Runtime"]
    AUTH["Trusted policy / baseline / signer roots"] -. "Verify package and metadata" .-> RES
    AUTH -. "Verify build provenance" .-> BUILD
    AUTH -. "Verify release digest/identity" .-> DEPLOY
    RUN --> EVID["Telemetry / evidence / inventory"]
~~~

Each arrow can cross a **trust boundary**. For instance:
- Public registries may serve packages with names resembling internal packages.
- Corporate mirrors may cache stale builds, republished versions, or attacker-altered content.
- CI caches may hold bytes differing from source.
- Build runners may execute plugins with access to secrets and repositories.
- Internal artifact repositories may allow overwrites absent immutable release policies.
- Deployments may re-pull images by mutable tags instead of approved digests.
- Runtime may run a digest different from what CI just verified.

### 3.2. Dependencies can execute code during builds

Packages do not always sit passively until application runtime. A dependency or plugin can:
- Influence code generation, annotation processing, or test runners.
- Run build scripts/tasks/plugins able to read filesystems, environment variables, and CI credentials.
- Alter configurations, dependency graphs, or build outputs.
- Be packaged into the application and execute at runtime.

Security reviews must evaluate **build-time privileges** alongside runtime privileges. A malicious artifact can exfiltrate CI secrets during the build without waiting for deployment.

### 3.3. Package objects to inventory

| Object | Example | Why relevant to integrity? |
| --- | --- | --- |
| Binary artifact | `report-utils-2.3.1.jar` | Executable bytes placed onto the classpath |
| Descriptor | Published `pom.xml`, module metadata | Determines transitive dependencies and variants |
| Build plugin | Maven/Gradle plugin | Can execute in CI with elevated privileges |
| Source archive | Source JAR, tarball | Used for review/debugging/rebuilds; needs provenance |
| Container image | OCI manifest/layers | Tags can point to different digests |
| Release metadata | Versions, checksums, signatures | Directs resolvers to bytes and trust material |
| SBOM/attestation | Component list, build statement | Supports investigation, provenance, and assurance claims |
| Lock/verification metadata | Dependency versions, expected hashes | Baseline for detecting unapproved changes |

## 4. Threat model for package integrity

### 4.1. Assets and objectives

- **Assets:** source code, dependency graphs, release artifacts, signing keys, CI credentials, registry namespaces, caches, build logs, SBOMs, and production deployments.
- **Objectives:** consume only approved packages; detect byte/metadata tampering; verify origin and build provenance per risk; prevent building/deploying wrong artifacts; preserve evidence; limit blast radius.
- **Entry points:** public registries, repository URLs, mirrors, dependency resolvers, plugin portals, build caches, CI runners, artifact repositories, deployment manifests, mutable tags.
- **Trust boundaries:** upstream → registry, registry → proxy, proxy → build, build → artifact store, artifact store → deployment, and deployment → runtime.

### 4.2. Typical risk scenarios

| Risk ID | Attack/failure scenario | Consequence |
| --- | --- | --- |
| **PI-R01** | Attacker republishes different bytes under the same version on registry/mirror | Silently alters dependency behavior |
| **PI-R02** | Internal package name resolves from public registry (dependency confusion) | Downloads attacker package instead of internal package |
| **PI-R03** | Typosquatting or namespace impersonation | Developer picks malicious lookalike package |
| **PI-R04** | Transitive dependency swapped while top-level dependency stays static | Unwanted code enters build |
| **PI-R05** | Poisoned build cache or compromised CI runner | Artifact diverges from trusted source/inputs |
| **PI-R06** | Attacker alters both package and checksum on the same mirror | Same-source checksum check falsely PASSES |
| **PI-R07** | Compromised signing key or issuer/workflow identity | Valid signature from untrusted origin |
| **PI-R08** | Pipeline uses dynamic/range versions or mutable snapshots | Single commit builds differing dependencies |
| **PI-R09** | Release artifact overwritten post-testing | Production runs an unevaluated binary |
| **PI-R10** | Deployment uses image tag instead of approved digest | Tag points to a different image |
| **PI-R11** | Checksum/signature verification error ignored or downgraded | Build/deploy continues with unverified packages |
| **PI-R12** | Registry/verification service unavailable; pipeline enables bypass | Trust boundary disabled during outages |
| **PI-R13** | New dependency vulnerability disclosed while bytes still match | Package intact yet carries exploitation risk |
| **PI-R14** | SBOM omits plugins/transitive components or records wrong digest | Incomplete inventory/evidence |
| **PI-R15** | Package manager runs malicious install/build script | Exfiltrates credentials or alters artifacts |
| **PI-R16** | Hash baseline approval updated by the compromised pipeline itself | Attack "legitimizes" tampered bytes |

### 4.3. Sample attack path: compromised mirror

~~~mermaid
flowchart TD
    A["Attacker alters package bytes on mirror"] --> B["Resolver fetches package by name/version"]
    B --> C{"Independent, reviewed expected digest exists?"}
    C -- "No" --> D["Fetches checksum from same mirror or skips check"]
    D --> E["Build may falsely PASS"]
    E --> F["Malicious artifact enters release"]
    C -- "Yes" --> G["Compute digest on received bytes"]
    G --> H{"Matches trusted baseline?"}
    H -- "No" --> I["BLOCK / quarantine / finding"]
    H -- "Yes" --> J["Check origin/policy + other gates"]
    J --> K["Use package within approved scope"]
~~~

The digest check detects **bytes differing from baseline**; it does not ensure the initial baseline was chosen rightly. Dependency approval workflows and metadata protection are vital parts of the architecture.

## 5. Checksums and cryptographic digests

### 5.1. What do hashes verify?

A cryptographic hash like SHA-256 maps arbitrary content to a fixed-length digest. Assuming a sound algorithm and correct implementation, altering bytes changes the digest with overwhelming probability.

Notation:
- `A`: actual artifact bytes.
- `H(A)`: SHA-256 of the artifact.
- `D_expected`: accepted digest per trusted baseline.

Basic check condition:

`H(A) == D_expected`

Even when this holds, ask: **who established `D_expected`, from where, when, based on what verification, and who has permission to edit it?**

### 5.2. Examples on Linux/macOS

~~~bash
sha256sum report-utils-2.3.1.jar

# Example verifying against an approved expected digest file.
sha256sum -c approved-checksums.sha256
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath '.\report-utils-2.3.1.jar' -Algorithm SHA256
~~~

**Important:** these commands only compute or compare digests. Govern `approved-checksums.sha256` so attackers cannot edit both baseline and artifact simultaneously. Use approved manifests in reviewed source repositories, controlled policy stores, or attestations/signatures verified against independent trust roots.

### 5.3. What checksums do not do

- Do not authenticate maintainers, repositories, or signers.
- Do not verify code safety or absence of vulnerabilities.
- Do not prove who built the artifact.
- Do not stop an attacker who alters the expected hash too.
- Do not guarantee transitive dependencies are right if only one JAR is hashed.
- Do not prove runtime runs the exact verified bytes.

Never use MD5/SHA-1 as modern security controls for integrity decisions where baselines require collision resistance; prefer current cryptographic algorithms like SHA-256 per organization-approved standards.

### 5.4. Proper hashes bind to identity and scope

A solid record is not an isolated digest; it includes:
- Ecosystem/repository.
- Namespace/group/name.
- Version or immutable identifier.
- Artifact classifier/extension/platform where relevant.
- Digest algorithm and value.
- Source/approval reference.
- Timestamp and approver.
- Consumption channel: compile/runtime/test/build plugin.
- Scope/environment/target architecture.

A JAR and a POM at the same coordinates are **two distinct objects** with separate digests and different impacts.

## 6. Digital signatures and package authenticity

### 6.1. What do signatures solve?

Digital signatures verify that a message/digest was signed by the key matching a public key or identity trusted by the verifier. For packages:
1. Publisher/build system signs the digest/artifact/attestation.
2. Consumer receives the package and signature/bundle.
3. Verifier checks cryptographic validity.
4. Verifier checks signer identity, issuer, key fingerprint, certificate constraints, and policy.
5. Verifier confirms the signed digest actually matches the bytes in use.

**A valid signature does not automatically make a package valid for the project.** If an attacker steals a signing key or hijacks a publisher workflow, malicious packages can still be signed. Trust policies must govern **who is allowed to sign which packages** and revocation/rotation status.

### 6.2. Detached signature example with GPG

~~~bash
# Syntax illustration; never assume any key in a keyring is trusted.
gpg --verify report-utils-2.3.1.jar.asc report-utils-2.3.1.jar
~~~

The verifier must also validate the public key fingerprint via a **trusted channel**, confirm the signature applies to the expected package/release, and track rotation/revocation per policy. Importing a key from the same compromised site and seeing "Good signature" offers weak origin assurance.

### 6.3. Keyless signing and transparency logs

Short-lived identity signing models (e.g., the Sigstore ecosystem) can bind signatures to workflows/identities, issuers, certificates, and transparency logs. When applied, verifiers need explicit policies covering:
- Permitted signing identities/repositories/workflows/refs.
- OIDC issuer and certificate constraints.
- Subject digest matching downloaded bytes.
- Signing timestamp, timestamp verification conditions, and transparency log evidence per trust model.
- Controlled updates to trust roots/keys.
- Behavior when verification services are offline/experiencing outages.
- Incident handling if identities or build workflows are compromised.

Never accept **just any signature** as sufficient. Nor assume an attestation is trustworthy merely because a familiar tool emitted it.

## 7. Provenance, attestations, and rebuildability

### 7.1. What is provenance?

**Build provenance** is structured evidence linking an artifact to facts about how it was created: source references, builder/build platform, workflow, inputs/materials, invocation, and output digest within the scope of the applied provenance model.

The goal is answering: "Where was this artifact truly built, by what process, from what inputs?" The chain may look like:

~~~mermaid
flowchart LR
    SOURCE["Reviewed source commit"] --> CI["Approved build workflow"]
    MATERIALS["Pinned dependencies / toolchain"] --> CI
    CI --> OUTPUT["Artifact digest"]
    OUTPUT --> ATTEST["Signed provenance attestation"]
    ATTEST --> VERIFY["Verify subject + builder/identity policy"]
    VERIFY --> DEPLOY["Release admission"]
~~~

### 7.2. What must be verified in an attestation

- **Subject:** does the attestation refer to the exact digest of the deployed artifact?
- **Signer/identity:** was the attestation signed/issued by a policy-permitted identity?
- **Builder:** are the build platform/workflow on the allowlist?
- **Source:** are repository, commit/tag, and trigger controlled?
- **Materials:** are dependencies/toolchains/inputs valid and recorded?
- **Build parameters:** are output-affecting parameters constrained?
- **Freshness:** does the attestation fit the release/change and time window?
- **Tamper resistance:** can the attestation be modified post-release without detection?

If the attestation describes an output differing from the running digest, conclude **FAIL** or non-compliant per policy. If provenance lacks required details or the verifier lacks trust roots, conclude **INCONCLUSIVE/FAIL** per gate policy.

### 7.3. Reproducible builds: supplemental, not a replacement

Reproducibility compares outputs from two builds using controlled sources/inputs and environments. However:
- Malicious compilers/toolchains or dependencies can still produce identical outputs.
- Compromised build scripts can reproducibly emit malicious payloads.
- Timestamps, ordering, environments, or archive metadata can cause benign differences.
- Reproducibility needs trustworthy verification processes, not just a build flag.

Reproducibility is a **supplemental source of assurance**, not a sufficient condition for integrity/authenticity.

## 8. Version pinning, lockfiles, and transitive dependencies

### 8.1. Version pinning is not enough

Example:

~~~text
com.example.training:report-utils:2.3.1
~~~

A fixed version prevents automatic version upgrades, yet does not ensure the artifact at those coordinates **cannot be republished**. If resolvers switch mirrors or package metadata changes, builds can still receive different bytes.

### 8.2. Dynamic versions and snapshots

Example expressions:
- `1.+`
- `latest.release`
- Version ranges.
- Snapshots/changing modules.
- Mutable tags.

These can aid discovery workflows, yet struggle to guarantee the same source commit always fetches **the same package set and bytes**. In production releases, enforce dependency constraints/locks, artifact verification, and reviewed update workflows.

### 8.3. Transitive dependencies

If `app` depends on `library-A`, and `library-A` depends on `library-B`, checking `library-A.jar` alone is insufficient. Inspect:
- Actual resolved dependency graph (including conflict resolution, exclusions, variants).
- Transitive packages and metadata.
- Build plugins and annotation processors.
- Differing test/runtime classpaths.
- Runtime-loaded packages (plugin loaders, remote extensions) if any.
- Platform-specific/native artifacts.

### 8.4. Lockfiles are one layer, not absolute proof

Lockfiles/verification metadata store versions, resolved dependencies, and expected integrity values. They must:
- Be committed/reviewed per process.
- Have ownership and change history.
- Never auto-update during the verification build step and count as passing.
- Cover all required configurations/classpaths.
- Trigger review when new dependencies appear.
- Be verified against artifact bytes, not just names/versions.

A lockfile silently modified and committed by a compromised CI can turn malicious bytes into the "approved baseline"; an **independent trust boundary** is required.

## 9. Gradle: dependency verification for Java applications

Gradle provides dependency verification metadata to record expected checksums or signature metadata per supported capabilities/versions. The examples below illustrate **establishing and enforcing a baseline**, without mandating a specific Gradle release.

### 9.1. Generating a baseline in a controlled environment

~~~bash
# Illustrative initial workflow: fetch and write verification metadata.
./gradlew --write-verification-metadata sha256 help

# After reviewing and approving metadata:
./gradlew --dependency-verification=strict build
~~~

**Never blindly run baseline generation and assume security.** During generation, the resolver could pull artifacts from a compromised source. Reviewers must verify packages, repositories, versions, SHA-256 hashes, and approval origins before committing metadata via a controlled PR.

If a build does not resolve every configuration, generated metadata may **omit** test/runtime/plugin artifacts. Verify which tasks/configurations pipelines actually resolve.

### 9.2. Illustrative verification metadata example

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<verification-metadata xmlns="https://schema.gradle.org/dependency-verification">
  <configuration>
    <verify-metadata>true</verify-metadata>
    <verify-signatures>false</verify-signatures>
  </configuration>
  <components>
    <component group="com.example.training"
               name="report-utils"
               version="2.3.1">
      <artifact name="report-utils-2.3.1.jar">
        <sha256 value="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"/>
      </artifact>
    </component>
  </components>
</verification-metadata>
~~~

**This uses a fake digest solely to illustrate structure, not a real package digest.** Real files must be generated/verified per the Gradle version, dependency graph, and artifact set in use. For metadata, POMs, module metadata, or plugin artifacts, verify coverage rules and strict verification behavior in your running version. Setting `verify-signatures=false` here only illustrates a **hash-based verification** model; it does not imply projects should skip signatures.

### 9.3. Acceptance criteria for Gradle

- Release builds execute in the approved integrity verification mode.
- New artifacts or unexpected digest changes cause the build to **fail**.
- Verification metadata is reviewed like security-sensitive code.
- Plugins and transitive dependencies are in scope, not only directly declared dependencies.
- Verification bypass/lenient/off flags are prohibited from passing release gates.
- Verification failures and baseline update decisions have documented evidence.
- CI environments cannot self-modify trusted metadata during verification.
- Provenance of **artifacts built by the pipeline itself** is checked at subsequent gates.

### 9.4. Dependency locking and verification serve two purposes

- **Dependency locking:** keeps resolved versions stable, reducing drift across builds.
- **Dependency verification:** detects bytes/signatures mismatching trust metadata.
- **Repository controls:** reduce the risk of resolving from wrong sources.
- **Build provenance:** explains which workflow/inputs produced the output artifact.

Coordinate them rather than using one mechanism to replace all others.

## 10. Maven: checksum policies, repositories, and version-pin limits

Maven resolves via local repositories, remote repositories, and mirrors. When using Maven, govern **effective repositories, checksum behavior, plugin repositories, and artifact provenance**.

### 10.1. Illustrative Maven repository checksum policy

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>secure-repositories</id>
      <repositories>
        <repository>
          <id>approved-public-proxy</id>
          <url>https://repo.example.internal/maven-public</url>
          <releases>
            <enabled>true</enabled>
            <checksumPolicy>fail</checksumPolicy>
          </releases>
          <snapshots>
            <enabled>false</enabled>
          </snapshots>
        </repository>
      </repositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>secure-repositories</activeProfile>
  </activeProfiles>
</settings>
~~~

This illustrates **one sample configuration**; effective settings also depend on mirrors, global settings, `pluginRepositories`, profiles, and resolvers. Verify on the actual toolchain/version rather than assuming all fetch paths are protected just because one repository sets `checksumPolicy=fail`.

**Key limitation:** if checksums are downloaded from the same compromised repository and an attacker alters both package and checksum, checksum policy may miss it. To prove "matches the approved version," use an **independent trusted digest manifest/signature/provenance policy** or organization-controlled verification tooling.

### 10.2. Dependency graph inspection commands

~~~bash
# For inspecting the dependency graph; does NOT verify integrity on its own.
mvn -B -ntp dependency:tree

# Illustrative build using approved settings.
mvn -B -ntp -s settings-secure.xml verify
~~~

`dependency:tree` may resolve plugins and artifacts, placing plugin sources inside the threat model too. Build success does not equal package-integrity PASS if verification checks only checksums returned by the same remote.

### 10.3. Maven considerations

- Control effective repositories/mirrors and plugin repositories.
- Separate immutable releases from changing `SNAPSHOT` builds.
- Bind versions/plugin versions per release.
- Verify transitive artifacts and descriptors, not just the top JAR.
- Restrict direct CI Internet egress if policy requires.
- Protect internal repository managers against overwrites and credential abuse.
- Maintain approved digest/signature/provenance evidence for critical packages.
- Test tampered artifacts/checksums and repository unavailability.

## 11. Package integrity in other ecosystems

While this lesson focuses on Maven/Gradle, principles apply across ecosystems:

| Ecosystem | Illustrative control | What to inspect |
| --- | --- | --- |
| **npm** | Lockfile stores resolved versions/integrity metadata; `npm ci` in CI | Lockfile review; install scripts and registry trust |
| **Python/pip** | Pinned dependencies and hash-checking mode where appropriate | Hashes for all resolved packages/variants in scope |
| **OCI images** | Deploy by immutable digest; verify signatures/attestations | Manifest digest, signer identity, policy, cluster admission |
| **Helm/charts** | Chart version/digest/signature and registry policy | Dependencies, templates, runtime configuration |
| **Maven/Gradle** | Resolution pinning, integrity metadata, approved repositories | Plugins, transitive packages, POM/module metadata |
| **OS packages** | Trusted repository metadata/signatures | Repository keys, package indexes, and trust roots |

A lockfile containing an `integrity` field does not prove a package is benign; wrong dependency choices or lockfiles altered by attackers remain risks.

## 12. Repositories, namespaces, and dependency confusion

### 12.1. Dependency confusion

Suppose an organization maintains internal package `com.company.billing:client:1.4.0`. Developer or CI builds search both internal and public repositories. Without namespace/resolution bounds, an attacker can publish a package with the same name or an enticing version on a public source, causing resolvers to pull the wrong one.

Dangerous conditions:
- Internal namespaces without source restrictions.
- Public repositories taking precedence or matching rules over internal ones.
- Dynamic versions or tags.
- Weak registry credentials/permissions.
- CI lacking expected digest/source verification.

### 12.2. Countermeasures

- **Namespace reservation/ownership** where ecosystems support it.
- **Repository content filtering / exclusive resolution:** internal groups resolve solely from approved internal repositories.
- Avoid ambiguously mixing internal namespaces with public sources.
- Immutable artifacts, restricted publishing permissions, and audits.
- Dependency verification against approved baselines.
- Test resolution/origin explicitly, not just build success.
- Separate publish, approve, and consume permissions.

### 12.3. Illustrative Gradle Kotlin DSL example

~~~kotlin
repositories {
    exclusiveContent {
        forRepository {
            maven {
                url = uri("https://packages.example.internal/maven-private")
            }
        }
        filter {
            includeGroup("com.company.billing")
        }
    }
    mavenCentral()
}
~~~

This illustrates **restricting one group solely to an internal repository**; for multiple subgroups, configure `includeGroupByRegex`/filters accurately for your namespace structure and apply them to `pluginManagement` repositories as well. Never embed credentials directly in source. Test that public repositories cannot override internal artifacts.

## 13. Package metadata is part of integrity

Packages are more than binaries. Metadata can govern:
- Which dependencies get downloaded.
- Which version ranges or BOMs apply.
- Which platform/classifier gets selected.
- Build/plugin execution behavior.
- Optional/excluded dependencies.
- OS-specific native runtime packages.

An attacker only needs to alter a POM/module metadata file to inject a malicious dependency even while the main JAR stays untouched.

### Verification table

| Object | Risk | Verification |
| --- | --- | --- |
| JAR/ZIP | Altered bytes | Approved digest/signature |
| POM | Injected bad dependency/plugin | Descriptor integrity + graph review |
| Gradle module metadata | Altered variant/dependency | Metadata verification, effective graph/resolve checks |
| Registry index | Redirects to wrong artifact | Trusted repository/metadata signatures |
| Dependency lock | Altered version/source | PR review + policy |
| Verification metadata | Tampered expected digest | Independent approval & protected changes |
| Build script/plugin | Unauthorized code execution | Source review, integrity/provenance, least privilege |
| OCI manifest | Image tag/digest mismatch | Immutable digest and admission verification |

During an integrity incident, inventory **which objects could have been modified**, not just suspicious JARs.

## 14. Protecting packages published by the organization itself

Organizations are both consumers and publishers. Protect internal artifacts end-to-end from source to deployment.

### 14.1. Controlled release path

~~~mermaid
flowchart LR
    PR["Reviewed PR / protected branch"] --> BUILD["Isolated build identity"]
    BUILD --> SCAN["Tests + security checks"]
    SCAN --> DIGEST["Immutable artifact digest"]
    DIGEST --> PROV["Build provenance / signature"]
    PROV --> REPO["Immutable artifact repository"]
    REPO --> ADMIT["Release/admission verification"]
    ADMIT --> PROD["Runtime by digest"]
    PROD --> VERIFY["Actual-state digest evidence"]
~~~

### 14.2. Publisher requirements

- Build from approved source references with explicit commit IDs.
- Control build workflows and runner identities with least privilege.
- Pin/verify inputs/dependencies within scope.
- Record artifact digests bound to builds/jobs.
- Emit provenance/signatures via trusted identities/processes.
- Disallow arbitrary release overwrites in artifact repositories.
- Release approvals reconcile artifact digests with test/evidence records.
- Deployments use approved artifact digests, never mutable tags alone.
- Actual runtime artifacts reconciled at deployment and upon triggers.

### 14.3. Signing key/identity controls

- Identify signing principals and authorized package/repository scopes.
- Protect signing keys with defined rotation/revocation procedures.
- Never lend release signing keys to untrusted CI jobs.
- Enforce separation of duties between workflow editors and trust-policy approvers where needed.
- Audit signing events and anomalies.
- Maintain runbooks for key/issuer compromise: suspend trust, scope releases, rotate, reissue, and redeploy.

## 15. CI/CD verification gates and fail-secure behavior

### 15.1. Where are gates placed?

| Gate | When? | Non-bypassable conditions |
| --- | --- | --- |
| Dependency selection | PR/dependency changes | Source/name/version/owner approved |
| Dependency fetch | Each build or ingestion to trusted cache | Bytes/metadata match expected digest/trust policy |
| Build plugin execution | Before running plugins | Plugin/source/version within approved scope |
| Artifact publish | Post-build, pre-release push | Output digest, identity, tests/provenance align |
| Artifact promotion | Test → staging → production | Same immutable artifact; no silent rebuild |
| Deployment admission | Before execution | Digest/signature/attestation meet policy |
| Runtime verification | Post-deploy and on triggers | Actual digest/version match release record |
| Incident response | Compromise/mismatch alerts | Quarantine, scope inventory, revoke/restore |

### 15.2. Fail-secure on integrity validation failure

When digests/signatures/provenance mismatch:
- Never auto-ignore or fall back to lenient/off modes.
- Block builds/deploys/promotions involving policy-violating packages.
- Quarantine suspect artifacts/cache entries where mechanisms exist.
- Log findings with expected/actual digests, source, version, build ID, timestamp.
- Inspect repositories/caches/identities and incident scope.
- Update baselines only after independent review and formal risk decisions.

When verification services or registries are unavailable:
- Never treat timeouts as PASS.
- Offline caches **previously verified and governed by freshness/revocation/scope policies** may be used if approved.
- Never silently switch registries/sources or downgrade to HTTP.
- Pause builds/deployments and retain previously approved runtime versions.
- Separate availability incidents from integrity findings; record limitations if evidence is incomplete.

### 15.3. Never treat "green build" as sole proof

Builds can pass while insecure because:
- Integrity gates are not enabled.
- Verification metadata was regenerated right before the build.
- Checksum failures emit warnings only.
- A plugin or configuration was unresolved during tests.
- CI used an unverified cache.
- Pipelines skip verifying published release artifacts.
- Deployments pull tags pointing to different digests than tested.

Bind results to **actual artifacts** and verify gates are actively enforcing.

## 16. Artifact caching: acceleration that introduces a trust boundary

### 16.1. Cache types to distinguish

- Package manager local caches.
- Corporate repository proxy/mirror caches.
- Remote CI build caches.
- Container registry caches.
- Build output caches.

Each has distinct key schemes, TTLs, ownership, and write permissions. Never assume an "internal" cache is inherently trusted.

### 16.2. Cache controls

- Content-addressable storage and immutable digests where appropriate.
- Verify cached artifacts against trusted metadata.
- Avoid name/version-only cache keys when bytes can change.
- Separate untrusted pull request caches from privileged release pipelines.
- Never share caches writable by low-trust actors with jobs holding signing/deploy credentials.
- Log cache hits/misses/sources and monitor anomalies.
- Quarantine/invalidate cache entries on package mismatches.
- Never let caches bypass verification when metadata changes.

### 16.3. Cache poisoning

An untrusted pull request writes a build-cache entry. A release workflow restores that entry due to a colliding key, shipping outputs containing code outside expected sources.

Dependency checksums alone cannot catch this if **output caches** lack provenance/integrity policies. Enforce:
- Trust isolation for build caches.
- Output verification and provenance.
- Controlled workflow permissions.
- Independent verification of release artifact digests.
- Clean rebuilds from trusted environments without untrusted caches when needed.

## 17. SBOMs and inventory supporting integrity assurance

SBOMs provide component lists used to:
- Know which packages/versions reside inside an artifact.
- Scope impact during package compromises or vulnerabilities.
- Reconcile dependency graphs against deployed versions.
- Support incident response and audits.

However:
- SBOMs **do not verify** package bytes on their own.
- SBOMs can miss transitive, native, build-time, or runtime-loaded components.
- SBOMs may belong to a different build.
- SBOMs can be altered absent integrity/trust controls.

### SBOM evidence should bind

- Artifact digest described by the SBOM.
- Source/build/deployment identifiers.
- Component identities and digests where available.
- Generating tool/source/version.
- Scope and limitations.
- Signature/attestation and trust policy if applicable.
- Review timestamp and accountable owner.

SBOMs aid **traceability and response**, yet do not replace signature/provenance verification or security testing.

## 18. Threat-informed security requirements for package integrity

The IDs below are training templates, not external standard control IDs.

| ID | Verifiable security requirement | Evidence / checks |
| --- | --- | --- |
| **PI-REQ-01** | Release dependencies must have explicit identities, origins, and resolved versions | Dependency graph + repository mapping |
| **PI-REQ-02** | Critical package binaries/metadata must match approved digests or trust policies | Strict verification outputs |
| **PI-REQ-03** | Dependency and verification baseline changes require review/approval | PR diffs + approvals |
| **PI-REQ-04** | Internal namespaces must not resolve from public registries outside policy | Repository filtering + negative tests |
| **PI-REQ-05** | Release pipelines must fail on checksum/signature/provenance mismatches | Tampered artifact failure-injection |
| **PI-REQ-06** | Build plugins and transitive dependencies must lie within approved integrity scope | Graph + plugin inventory + verification |
| **PI-REQ-07** | Release artifacts require immutable digests bound to source/build/test evidence | Artifact digest + provenance |
| **PI-REQ-08** | Promotion must reuse exact tested artifacts; deployments must verify digests | Promotion/admission/runtime evidence |
| **PI-REQ-09** | Signing identities/keys apply solely to approved packages/workflows | Signer policy + audit/access reviews |
| **PI-REQ-10** | CI caches across untrusted and trusted workflows must be isolated or verified per trust model | Cache policies + poisoning tests |
| **PI-REQ-11** | Verification outages never become integrity PASS or unapproved bypasses | Timeout/offline/deny tests |
| **PI-REQ-12** | Package integrity events/mismatches are logged, owned, and handled by risk | Alerts, findings, response records |
| **PI-REQ-13** | SBOMs/inventories bind to exact release digests and state limitations | Inventory/release cross-checks |
| **PI-REQ-14** | Upon compromised package detection, dependent deployments are identified and remediated | Dependency impact queries + incident drills |
| **PI-REQ-15** | Release artifacts cannot be overwritten outside controlled workflows | Repository permissions + deny tests |
| **PI-REQ-16** | Integrity gate exceptions/bypasses require approval, scope, expiry, and compensating verification | Exception register + expiry reviews |

Customize requirements by service, environment, owner, severity, and acceptance criteria. For example, "all packages are signed" makes sense only if the ecosystem and organization support matching trust policies; never assume "signed" implies a trusted source.

## 19. Verification test plan: positive, negative, and failure

Execute these tests in test environments with simulated packages; never poison public registries or alter real production artifacts.

| Test ID | Scenario | Expected result |
| --- | --- | --- |
| **PI-T01** | Package with right name/version/digest from approved source | Verification PASSES per policy |
| **PI-T02** | Flip one byte in JAR, keeping original coordinates | Digest mismatch, build BLOCKED |
| **PI-T03** | Alter POM/module metadata while keeping JAR intact | Metadata/graph verification detects |
| **PI-T04** | Fetch tampered checksum alongside tampered artifact on test mirror | Independent trusted baseline is not fooled |
| **PI-T05** | Spoofed internal package published in test public repository | Resolver rejects public source |
| **PI-T06** | Transitive dependency added outside baseline | Build fails or requires approved update |
| **PI-T07** | Build plugin version/digest altered unapproved | Verification gate blocks |
| **PI-T08** | Dynamic/snapshot version shifts between two builds | Lock/verification policy catches drift |
| **PI-T09** | Signed artifact with signer identity outside allowlist | Verification DENIES |
| **PI-T10** | Signed attestation whose subject digest mismatches artifact | Admission DENIES |
| **PI-T11** | Invalid signature or missing trust root | Verification DENIES/INCONCLUSIVE per gate |
| **PI-T12** | Signing key/identity revoked under policy | Rejects artifacts failing trust conditions |
| **PI-T13** | Registry/mirror unavailable | No silent fallback to unapproved source |
| **PI-T14** | Verification service timeout | Never auto-PASSES; handled fail-securely |
| **PI-T15** | CI cache contains bytes mismatching expected digest | Cache entry rejected/quarantined |
| **PI-T16** | Untrusted PR writes cache targeted by privileged release job | Cache isolation blocks or verification catches |
| **PI-T17** | Release artifact overwritten in test repo | Repository policy denies or alerts |
| **PI-T18** | Deploy uses mutable tag pointing to another digest | Admission/runtime verification blocks |
| **PI-T19** | Staging → prod promotion | Exact same approved artifact digest; no silent rebuild |
| **PI-T20** | SBOM describes different digest/version than release | Inventory consistency test fails |
| **PI-T21** | Pipeline disables strict verification via config flag | Policy/review gate detects and blocks |
| **PI-T22** | Scanner/verification test misses scope or fails to run | Assessment NOT_RUN/INCONCLUSIVE, not PASS |
| **PI-T23** | Package compromise alert hits dependency graph/deployments | Incident query returns in-scope list |
| **PI-T24** | Remediation updates package and approved hashes | New artifact verified; old digest retired |
| **PI-T25** | CI release user attempts to edit trusted verification metadata directly | Change-control permission denies/audits |
| **PI-T26** | Vulnerable yet integrity-valid package remains in use | Integrity may PASS; vulnerability assessment logs separate finding |

### What does each test prove?

- **Checksum mismatch test:** proves bytes differing from baseline are caught, not that the baseline is right.
- **Signer identity test:** proves trust policy admits/rejects a given signer.
- **Provenance subject test:** proves attestation binds to exact digest.
- **Dependency confusion test:** proves resolver won't fetch internal namespaces from wrong sources.
- **Promotion test:** proves digests remain unchanged across environments.
- **Runtime verification:** proves running artifacts match release records within observed scope.
- **Incident drill:** proves affected deployments can be found/contained, not that all packages are safe.

Never extrapolate "one passing test" to conclude the entire software supply chain is assured.

## 20. Designing an evidence register

### 20.1. Traceability chain

~~~text
RISK PI-R01: Package bytes swapped under identical coordinates
  -> OBJECTIVE: Consume only approved package bytes
  -> PI-REQ-02: Critical packages must match trusted digests
  -> CONTROL: Gradle verification metadata + reviewed baseline
  -> TEST: PI-T02 (tampered JAR), PI-T03 (tampered metadata)
  -> EVIDENCE: build run, expected/actual digests, source, artifact
  -> FINDING: unverified package accepted (if triggered)
  -> REMEDIATION: fix gate/baseline/trust policy, quarantine
  -> RETEST: verification fails on bad bytes, passes on approved bytes
  -> OPERATING: verify release digests and runtime deployments
~~~

### 20.2. Sample YAML record

Values in `<...>` are placeholders, **not real results**.

~~~yaml
assessment_id: PKG-INTEGRITY-001
module: SECURITY_SECURITY_ASSURANCE
topic: Package integrity
service: report-platform
environment: production
assessment_scope:
  package_ecosystem: maven-gradle
  source_repositories: ["<REPOSITORY_IDS>"]
  artifact_groups: ["<APPROVED_GROUPS>"]
  configurations: ["compile", "runtime", "test", "build-plugins"]
  trust_boundaries: ["registry", "mirror", "ci", "artifact-repo", "deployment"]
risk_ids: [PI-R01, PI-R02, PI-R05, PI-R09]
requirement_ids: [PI-REQ-02, PI-REQ-04, PI-REQ-05, PI-REQ-08]
policy:
  version: "<TRUST_POLICY_VERSION>"
  approved_digest_baseline: "<REVIEWED_VERIFICATION_METADATA_REF>"
  allowed_signers: ["<IDENTITY_OR_KEY_POLICY_REF>"]
  provenance_rules: "<BUILD_PROVENANCE_POLICY_REF>"
build:
  source_commit: "<COMMIT>"
  workflow_run_id: "<CI_RUN>"
  builder_identity: "<TRUSTED_BUILDER>"
  resolved_dependency_graph_ref: "<RESOLUTION_REPORT>"
  verification_result_ref: "<STRICT_VERIFICATION_REPORT>"
  artifact_digest: "<SHA256_OF_RELEASE_ARTIFACT>"
release:
  artifact_repository_ref: "<IMMUTABLE_RELEASE_RECORD>"
  attestation_ref: "<VERIFIED_ATTESTATION>"
  sbom_ref: "<SBOM_BOUND_TO_ARTIFACT_DIGEST>"
  deployment_id: "<DEPLOYMENT_ID>"
  runtime_digest_ref: "<RUNTIME_OBSERVATION>"
tests:
  - id: PI-T02
    evidence_ref: "<TAMPERED_JAR_BLOCK_TEST>"
  - id: PI-T05
    evidence_ref: "<DEPENDENCY_CONFUSION_TEST>"
  - id: PI-T18
    evidence_ref: "<DEPLOYMENT_DIGEST_TEST>"
assessment:
  assessed_at: "<ISO8601_UTC>"
  reviewer: "<AUTHORIZED_REVIEWER>"
  result: "<PASS_FAIL_INCONCLUSIVE>"
  limitations: "<UNTESTED_CONFIGURATIONS_OR_DEPENDENCIES>"
findings: ["<FINDING_IDS_IF_ANY>"]
exceptions: ["<APPROVED_EXCEPTION_IDS_IF_ANY>"]
residual_risk: "<REVIEWED_RISK_RATIONALE>"
reassessment_triggers:
  - "Dependency/version/lock/verification metadata changes"
  - "Publisher key, builder, repository or CI workflow changes"
  - "Artifact republish, registry incident or compromised package alert"
  - "New deployment target, plugin or transitive dependency"
~~~

### 20.3. Evidence must bind to exact objects and timestamps

An assessment must establish:
- **What:** package coordinates, classifier/extension, metadata, digest, and origin.
- **Who:** publisher identity, build identity, approver/reviewer.
- **Where:** repository/mirror, CI job, artifact store, deployment.
- **When:** fetch/build/verify/deploy timestamps.
- **How:** algorithm, verification policy, trust roots, test method.
- **Result:** expected vs. actual, PASS/FAIL/INCONCLUSIVE, and limitations.
- **What next:** finding owner, remediation, exceptions, and reassessment triggers.

Never store raw credentials, private keys, or registry tokens in evidence. With hash/signature logs, avoid dumping entire environments holding secrets. Evidence storage also requires integrity, access controls, and retention.

## 21. Assessing design, implementation, and operating effectiveness

| Assessment layer | Question | Evidence |
| --- | --- | --- |
| **Design effectiveness** | Does policy cover package sources, trust boundaries, and threat paths? | Threat model, dependency policies, architecture reviews |
| **Implementation** | Are verification/configs/code properly enabled in CI and resolvers? | CI definitions, verification metadata, repository filters |
| **Operating effectiveness** | Do actual builds/deploys block bad packages and verify exact digests? | Negative tests, build logs, release/admission evidence |
| **Recovery effectiveness** | Upon package compromise, can affected builds/deploys be isolated/restored? | Incident drills, quarantine, rebuild/redeploy, retests |

### Per-requirement conclusions

- **PASS:** Appropriate evidence for exact scope/version, passing tests, enforced trust policies, and no findings invalidating the claim.
- **FAIL:** Wrong packages still accepted, or controls/gates fail acceptance criteria.
- **INCONCLUSIVE:** Missing expected digests/trust roots, unexecuted tests, missing origins, incomplete metadata coverage, or unobserved runtime.
- **NOT_RUN:** Appropriate verification not executed.
- **EXCEPTION:** Approved risk acceptance within scope/expiry; **never** turns a technical finding into PASS.

Record statuses **per package/requirement/build/deployment**, not just a single "supply chain green" label for the whole project.

## 22. Governing package changes and baseline updates

### 22.1. Process for adding or upgrading packages

1. Define use case, package identity, and source.
2. Check maintainer/namespace, release history, and trust policy.
3. Inspect resolved graph and transitive changes.
4. Assess vulnerabilities, licenses, runtime privileges, and related risks **separately** from integrity.
5. Establish expected digests/verified signers/provenance per security standards.
6. Update lockfiles/verification metadata via PR.
7. Review diffs across dependencies, metadata, build plugins, and repository sources.
8. Run positive/negative tests, security checks, and build reproducibility where applicable.
9. Publish immutable artifacts and record digests.
10. Promote/deploy on the exact digest, storing evidence and monitoring.

### 22.2. Why checksum updates should not be auto-accepted

Suppose a build fails because a hash changed. If the pipeline automatically runs `--write-verification-metadata` and commits the new baseline:
- The gate stops distinguishing approved packages from swapped packages.
- Attackers need only compromise the artifact, not bypass verification logic.
- "Build PASS" evidence loses meaning.

**Updating a baseline is a trust decision**, not a convenience fix for broken builds.

### 22.3. When should reviews happen?

| Trigger | What to inspect |
| --- | --- |
| Version/dependency graph changes | New packages, transitive dependencies, compatibility, and approvals |
| Same version yet digest changed | Republish/tampering, source, and incident scope |
| Signing identity/key changes | Trust roots, ownership, revocation, authorization |
| Repository/mirror changes | Namespace/routing, TLS, permissions, caches |
| CI workflow/runner changes | Provenance, signing permissions, cache isolation |
| Release tag/digest differs | Wrong artifact/promotion/rebuild, runtime consistency |
| SCA/incident alerts | Affected packages and deployments, remediation |
| SBOM completeness shifts | Inventory accuracy and evidence coverage |

## 23. Handling a package-integrity incident

### Scenario

A production dependency `report-utils:2.3.1` exhibits a hash mismatch between the verified baseline and what the mirror currently serves.

### Response procedure

1. **Contain:** halt ingestion/deployment of suspect artifacts; isolate scoped mirror/cache entries.
2. **Preserve:** record expected/actual digests, timestamps, repository URLs, build IDs, and secret-free evidence.
3. **Classify:** legitimate republish, corruption, misconfiguration, metadata drift, or compromise?
4. **Scope:** locate builds, artifacts, deployments, and consumers that used the suspect digest via SBOMs/dependency inventories.
5. **Assess compromise:** if exploitation/code execution is suspected, coordinate incident response and audit credentials/runners.
6. **Validate trusted source:** verify maintainer/publisher and approved package via an independent trust channel; never rely solely on the suspect mirror.
7. **Remediate:** revoke/rotate compromised credentials if needed; pick a trusted package version/digest or rebuild cleanly.
8. **Verify:** run strict verification, signer/provenance policies, tests, and runtime digest checks.
9. **Recover:** republish via immutable release procedures, promote and redeploy, monitor anomalies.
10. **Review:** update root causes, controls, registry/cache policies, findings, and exceptions; close after retesting.

**Never wipe evidence or merely "clear cache and rebuild" before scoping.** That destroys forensic data. If malicious code ran in CI, investigate exposure of CI secrets and tokens.

### Distinguishing outcomes

- A hash mismatch does not prove an attack; it could be corruption or an uncoordinated republish.
- A hash match does not rule out vulnerabilities/malware already inside the approved package.
- Signed artifacts do not rule out signing key compromise.
- Zero alerts do not prove mirrors/caches were untouched.

## 24. Case study: Java app using internal packages and public mirrors

### 24.1. Context

A Java/Spring Boot platform built with Gradle uses:
- Internal library `com.company.billing:tax-core:4.2.0`.
- Libraries from a public Maven repository.
- A corporate mirror/proxy.
- CI runners with secret-read and artifact-publish access.
- An artifact repository storing release JARs and container images.
- Kubernetes deployments referencing tag `release-stable`.
- A pipeline running SCA and unit tests without strict dependency verification enabled.

### 24.2. Identified issues

1. The internal namespace can still resolve from the public repository.
2. One dependency uses a dynamic version.
3. Verification metadata covers only top-level JARs, omitting transitive/plugin objects.
4. The mirror allows overwriting certain releases.
5. The CI cache is writable by untrusted pull requests.
6. The pipeline auto-updates checksums when builds fail.
7. Release images promote via mutable tags.
8. SBOMs are not bound to artifact digests.
9. No negative tests exist for tampered packages.
10. Verification logs retain too briefly for audit traceability.

### 24.3. Mapping finding → requirement → test

| Finding | Related requirement | Remediation | Retest |
| --- | --- | --- | --- |
| Internal namespace resolves publicly | PI-REQ-04 | Exclusive repository mapping | PI-T05 |
| Dynamic dependency drift | PI-REQ-01/02 | Lock + trusted digest baseline | PI-T08 |
| Unverified transitive/plugins | PI-REQ-06 | Expand graph/config coverage | PI-T06/07 |
| Repository permits overwrites | PI-REQ-15 | Immutability, publish IAM separation | PI-T17 |
| Untrusted cache writes into release | PI-REQ-10 | Segregated caches + provenance | PI-T16 |
| Auto-refreshing checksums | PI-REQ-03/05 | PR approval + strict gate | PI-T02/21 |
| Mutable release tags | PI-REQ-08 | Promote by immutable digest | PI-T18/19 |
| Unbound SBOMs | PI-REQ-13 | Bind SBOM to artifact | PI-T20 |
| Missing negative tests | PI-REQ-05 | Tampered fixtures in test repo | PI-T02/03 |
| Insufficient log retention | PI-REQ-12 | Retention/identity/build references | Evidence review |

### 24.4. Bounded assurance claim

> Within the scope of inventoried Java dependencies, Gradle plugins, and artifacts for the assessed release, the pipeline accepts packages solely from approved repository mappings; all artifacts/metadata in verification scope match the trusted digest baseline or signing policy; mismatched packages are blocked; CI-built artifacts bind source/build/release digests; and production deployments run the exact approved digests. Dynamic runtime-loaded components, external vendor bundles, or uninspected configurations are documented separately as limitations.

This claim requires real test results, runtime observations, and a reviewer. Never assert all dependencies are intact if only one configuration or build agent was checked.

## 25. Roles and responsibilities

| Role | Responsibilities | Evidence/outputs |
| --- | --- | --- |
| **System/Product Owner** | Criticality, use cases, impact, and risk appetite | Asset/risk decisions |
| **Developer/Tech Lead** | Select/update packages, review dependency changes, test | Dependency PRs, lockfiles, test evidence |
| **Build/Release Engineer** | Build workflows, provenance, artifact immutability, promotion | Build IDs, digests, release records |
| **Platform/Repository Admin** | Registries/mirrors, namespaces, publish IAM, caches, retention | Effective configs, access reviews, audits |
| **AppSec/Supply Chain Security** | Threat models, integrity standards, trust policies, security requirements | Control mappings, verification policies |
| **Security Operations** | Detection, compromise alerts, containment/incident response | Alerts, investigation timelines, responses |
| **GRC/Assessor** | Evidence completeness, control evaluation, exceptions | Assessments, findings, reviewer trails |
| **Risk Owner** | Approve residual risk/exceptions within authority | Risk acceptances/expirations |
| **Upstream/Vendor Liaison** | Verify publishers, provenance, and incident responses | Vendor/publisher evidence |

Baseline creators or build pipeline authors should not hold unilateral rights to alter all trust policies, disable verification, and self-approve exceptions when risk requires separation of duties.

## 26. Practice exercise

**Context:** a multi-tenant Java system uses Gradle, internal libraries, and public Maven dependencies. The repo has a dependency lock without a trusted checksum baseline; CI shares caches; the registry mirror recently changed; production deploys via a mutable image tag.

### Tasks

1. Draw a DFD for `upstream → registry → mirror → resolver → cache → build → artifact repository → deployment`, marking trust boundaries.
2. Identify at least **8 risk scenarios** involving names/versions, bytes, metadata, signers, CI caches, and deployments.
3. Distinguish integrity, authenticity, provenance, vulnerability scanning, SBOMs, and reproducible builds with one concrete example each.
4. Write at least **10 security requirements** with ID, source, owner, scope, acceptance criteria, and verification method.
5. Propose repository mappings blocking private namespaces from resolving publicly and verify with a negative test.
6. Design a workflow creating/approving a trusted SHA-256 baseline; explain why auto-regenerating on build failures is flawed.
7. Design **at least 10 tests**, covering tampered JARs, tampered POMs, transitive shifts, invalid signers, registry outages, cache poisoning, and mutable image tags.
8. Propose release artifact provenance, digest promotion, and runtime verification.
9. Build an evidence register capturing source commit, resolved graph, trusted baseline, test runs, artifact digest, SBOM, and reviewer.
10. Suppose a critical package was altered on the mirror: create a scope inventory, containment, remediation, and retest plan.
11. State what remains **INCONCLUSIVE** if you only have `mvn dependency:tree` or a single SBOM.
12. Write a scoped assurance claim with evidence and limitations.

### Suggested approach

| Topic | Approach |
| --- | --- |
| Trusted digests | Bind expected hashes to package coordinates, metadata, and approval history |
| Source isolation | Map private namespaces solely to internal repositories |
| CI caches | Separate untrusted/trusted workflows; verify cached content per trust model |
| Transitive/plugins | Inventory the entire resolved graph and scopes/configurations |
| Signer/provenance | Enforce identity, subject digest, and builder/source constraints |
| Fail-secure | Hash/signature mismatches or unknowns never default to PASS |
| Releases | Immutable artifacts and digest-based promotion |
| Runtime | Reconcile actual digests against approved release records |
| Response | Quarantine, impact analysis, rotate if needed, rebuild/retest |
| Evidence | Build/deploy IDs, tool configs, expected/actual digests, timestamps, reviewers |

### Advanced question

A JAR package is downloaded from a registry. The registry serves `package.jar` and `package.jar.sha256`; both match. The company also has an SBOM listing the right name/version, SCA reports zero CVEs, and the CI build passes. **Is this enough to mark package integrity PASS?**

**Guidance:** Not necessarily. Checksums from the same registry are not an independent trusted baseline; SBOMs and SCA do not verify bytes against an approved release; build success does not prove enforcement gates ran. Establish trust decisions, expected digest/signature/provenance policies, resolution scope, negative tests, and artifact/runtime binding. Where these are missing, record limitations/INCONCLUSIVE.

## 27. Common mistakes

| Misconception | Risk | Correct practice |
| --- | --- | --- |
| "Having SHA-256 guarantees integrity." | Expected hashes can be tampered with too | Trusted baselines and protected approvals |
| "Hashes fetched alongside JARs are always trustworthy." | Attacker can alter both | Independent trust channels or signature/provenance policies |
| "Pinning versions pins bytes." | Republishing/other mirrors still swap bytes | Digest verification and immutable releases |
| "Signed packages mean safe code." | Signers can be compromised; code can be malicious | Verify identities, policies, vulnerabilities, and behavior separately |
| "Any valid signature is acceptable." | Lacks signer identity constraints | Explicit allowlists and trust roots |
| "SBOMs prove package integrity." | SBOMs only list components per scope | Bind SBOMs to artifacts and verify bytes separately |
| "Clean SCA means packages weren't swapped." | CVE detection ≠ integrity | Dependency verification + security analysis |
| "Verifying one JAR secures transitive deps." | Metadata/plugins/other JARs can differ | Full resolved graph verification |
| "Auto-updating checksums in CI reduces errors." | Legitimizes tampered bytes | Require human review of baseline changes |
| "Internal registries carry no risk." | Mirrors/caches/permissions can be compromised | Harden repositories, add checks and monitoring |
| "Image tags are stable enough for releases." | Tags are often mutable | Deploy immutable digests |
| "Builds inside private networks are safe." | Malicious workloads/plugins still hold rights | Least privilege and integrity verification |
| "Offline caches hold old bytes so they're safe." | Caches can be stale/poisoned | Verify digests/freshness/trust policies |
| "If verifier fails, bypass to ship." | Drops trust boundaries | Fail-secure, defer, or use approved exceptions |
| "Zero mismatches means zero issues." | Checks may be absent or sources lost | Scope completeness and negative tests |
| "Passing build means prod runs tested bytes." | Promotion/rebuild/tag drift | Digest-bound releases and runtime verification |
| "Reproducible builds prevent malware." | Malware can build reproducibly | Threat modeling, provenance, code reviews/tests |
| "Only runtime apps need checking." | Build plugins run code inside CI | Include build-time dependencies/permissions |
| "Exceptions turn findings into PASS." | Risk acceptance does not fix controls | Track technical status and residual risk separately |
| "Generating a baseline once suffices forever." | Dependencies/registries/keys/CI change | Continuous reassessment and review triggers |

## Takeaways

- **Package integrity** requires proving bytes/metadata in use match **trusted, approved content**, not merely computing a digest.
- **Checksums, signatures, provenance, SBOMs, SCA, and reproducible builds serve distinct goals**; they complement rather than replace one another.
- Version pins and lockfiles stabilize resolution yet **do not lock bytes**; enforce integrity verification and govern expected baselines.
- Trust boundaries span **registry → mirror → resolver → cache → build → artifact store → deployment → runtime**; both build plugins and transitive dependencies matter.
- Maven checksum policies and Gradle verification metadata help; assurance value hinges on hash/signer sources, scope, strict enforcement, reviews, and negative tests.
- Package mismatches, verification timeouts, or missing trust metadata **must never default to PASS**.
- Releases must link **source commit, builder/workflow, resolved dependencies, artifact digest, attestation, SBOM, approval, and actual deployed digest**.
- Package integrity is evaluated along **risk → requirement → control → test → evidence → finding → remediation/retest**, keeping owners, limitations, and residual risk transparent.
- On detecting a compromised package, **quarantine, scope impacted builds/deployments, handle exposed credentials, rebuild/redeploy from trusted sources, and retest**.
