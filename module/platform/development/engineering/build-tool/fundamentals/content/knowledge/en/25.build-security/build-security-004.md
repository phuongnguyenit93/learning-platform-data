# Avoiding Downloading the Wrong Artifact with the Same Name from Unintended Repositories

A dependency can be declared with the exact right coordinates and still be downloaded from an untrusted source. In the Java ecosystem, a library name or coordinates like `group:artifact:version` do not by themselves prove which repository an artifact came from, who published it, or whether its contents match what was reviewed. When a build searches for the same coordinates across multiple repositories, search order, mirror configuration, content filters, and verification policies determine which artifact gets used.

This risk arises in several situations: an internal library is missing from a private repository and is instead found in a public repository; a popular package is spoofed using a look-alike name; the same coordinates are published with different contents across two sources; or a build script adds an unintended repository. These are supply-chain risks, with dependency confusion and typosquatting being two prominent examples.

To avoid downloading the wrong artifact, you must control **which sources are allowed to provide each group of coordinates**, scope repositories appropriately, verify artifact contents, and check actual origins in CI. Locking versions or inspecting the dependency tree is necessary but not sufficient: versions specify which artifact is requested, while repository policies and verification control where the artifact comes from and whether its contents are trustworthy.

## 1. Artifact Identity and Repository Origin Are Two Different Pieces of Information

In the Maven repository layout, a dependency is typically identified by:

```text
groupId:artifactId:version
```

Example:

```text
com.example.billing:payment-client:3.2.1
```

These coordinates tell the build tool which module to resolve. They do not inherently bind a single provider to the module. Multiple repositories can host the same coordinates, even the same version with different JAR contents or metadata.

Distinguish between:

| Concept | Question Answered | Example |
|---|---|---|
| Coordinates | Which module is requested? | `com.example.billing:payment-client:3.2.1` |
| Repository origin | Which server/repository was the module fetched from? | `https://repo.company.example/releases` |
| Artifact integrity | Do the downloaded contents match verified contents? | Approved SHA-256 or checksum. |
| Publisher authenticity | Was the artifact signed by a trusted identity? | Digital signature and verified public key. |
| Provenance | From which source, workflow, and process was the artifact built? | Attestation/SLSA provenance bound to a commit and build pipeline. |

Two artifacts with the same coordinates can still differ byte-for-byte. Thus, "right group, artifact, and version" is only a module identification condition, not proof of origin or integrity.

## 2. Situations That Can Cause a Build to Download the Wrong Artifact

### 2.1. Dependency Confusion

Dependency confusion occurs when a build expects an internal package, but the repository policy allows searching for that package in public sources. An attacker can publish a package with the same name or coordinates in a public registry with a higher selected version or malicious contents.

For example, an organization uses internal coordinates:

```text
com.acme.platform:identity-client:1.0.0
```

The private repository does not yet have this module due to an incomplete publish or misconfiguration. If the build also searches public repositories and does not restrict the internal namespace, it may pull an artifact with the same coordinates from a public source.

```mermaid
flowchart TD
    A[Build requests com.acme.platform:identity-client] --> B{Repository policy}
    B -->|No group restriction| C[Module missing in private repository]
    C --> D[Public repository searched next]
    D --> E[Artifact with same coordinates published by third party]
    E --> F[Build uses wrong artifact]
    B -->|Internal group exclusively restricted| G[Search only designated private repository]
    G --> H[If module is missing, resolution fails]
```

The danger is that the build can still succeed. A missing dependency fails loudly with an error; a spoofed dependency with the same coordinates can pass resolution and only manifest abnormal behavior at runtime.

### 2.2. Typosquatting and Package Name Confusion

Typosquatting uses names nearly identical to popular dependencies to exploit typos or carelessness during review. For example, a package name might differ by one character, use a hyphen instead of a dot, or add an inconspicuous word.

```text
org.apache.commons:commons-text
org.apache.common:commons-text
```

These two coordinates are not the same. The build tool does not know whether the author made a typo; it resolves the exact coordinates requested. Therefore, review dependency diffs, use version catalogs or centralized dependency management, verify publishers, and restrict ad-hoc dependency additions.

### 2.3. Same Coordinates, Different Contents Across Repositories

A released module should be treated as immutable. If the same `group:artifact:version` is published with different contents to two repositories, build results can depend on which repository is chosen, cache state, or environment.

This can happen because:

- An internal repository overwrites an existing release.
- A mirror proxy returns metadata/artifacts different from upstream.
- An artifact was replaced after a security incident.
- Two teams publish colliding coordinates to two independent repositories.
- Local builds and CI use different repository lists or mirrors.

Never republish a release version with new contents. If an artifact needs changes, release a new version and retain historical metadata so older builds remain reproducible.

### 2.4. Unintended Repositories Added via Build Scripts

A subproject, plugin, included build, or Maven profile can add its own repositories. In a large build, it becomes very hard to tell where a module is fetching dependencies from if repositories are declared in scattered places.

Sources to inspect:

- Gradle `settings.gradle(.kts)` and `build.gradle(.kts)`.
- `pluginManagement.repositories`.
- `dependencyResolutionManagement.repositories`.
- `buildscript.repositories` and repositories of included builds/build logic.
- Maven `<repositories>` and `<pluginRepositories>` in POMs.
- Maven `settings.xml`, active profiles, and mirrors.
- Init scripts, enterprise build logic, CI setup, and the repository manager.

### 2.5. Local Repositories or Caches Holding Stale Artifacts

Local artifacts can obscure the real source. Gradle's `mavenLocal()` and the Maven local repository (`~/.m2/repository`) may hold modules installed manually by a developer. If local contents differ from the artifact published on the server, local builds and CI can diverge.

CI caches can also restore previously downloaded dependencies. Caches are a performance optimization, not proof that an artifact still comes from an approved source. Combine caches with lockfiles, repository policies, and checksum/signature verification.

## 3. Foundational Rule: Internal Namespaces Must Have Clear Ownership

Organizations should define namespaces for internal artifacts and designate the sole repository permitted to serve each namespace.

Example:

| Namespace | Permitted Source |
|---|---|
| `com.acme.*` | Company's private Maven repository. |
| `com.acme.platform.gradle.*` | Private Gradle plugin repository. |
| Approved public dependencies | Maven Central or a controlled internal mirror. |
| Vendor-specific artifacts | Vendor repository or approved internal mirror. |

Group ID conventions should be governed at the organizational level. Teams should not pick arbitrary groups without ownership, as loose namespaces increase the risk of name collisions and dependency confusion.

A key principle is: if a group is defined as internal, and the private repository lacks the module, resolution should fail rather than searching for a module with the same group in a public repository. This must be enforced via exclusive repository policies or appropriate mirrors/allowlists.

## 4. Gradle: Understanding Repository Order and Repository Stickiness

Gradle resolves dependencies from repositories declared in the repository handler. Repository order matters: Gradle searches for modules down the list. Once it finds a module's metadata in a repository, Gradle binds that module to that repository and fetches the module's artifacts from the same repository; it does not arbitrarily mix metadata from one source with a JAR of the same coordinates from another source.

Example:

```groovy
repositories {
    maven {
        name = 'companyRepo'
        url = uri('https://repo.company.example/maven')
    }
    mavenCentral()
}
```

If `companyRepo` does not have the module, Gradle can continue searching the next repository. If the public repository contains the same coordinates and the module is found there, the public artifact can be used. Thus, simply placing a private repository first is not a strong enough policy for internal namespaces.

If Gradle finds metadata in the first repository, yet the corresponding artifact is missing or fails to download, resolution can fail instead of fetching a JAR with the same coordinates from another repository. This source stickiness helps prevent mixing metadata and artifacts across repositories, but does not stop an untrusted repository from serving a module in the first place.

## 5. Gradle Content Filters and `exclusiveContent`

Gradle supports content filtering to restrict which modules a repository is permitted to provide. Distinguish two concepts:

- `content { include... }` restricts which modules are searched in that repository.
- `exclusiveContent` specifies that a set of modules may only be fetched from the designated repository and excludes them from all other repositories in the same repository handler.

If you only use `content { includeGroup(...) }` on a private repository, that group can still be searched in other public repositories if those public repositories allow all content. When a namespace needs exclusive protection, `exclusiveContent` expresses the policy more clearly.

### 5.1. Example: Restricting an Internal Group

In `settings.gradle`:

```groovy
dependencyResolutionManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'companyInternal'
                    url = uri('https://repo.company.example/maven-releases')
                }
            }
            filter {
                includeGroupByRegex 'com\\.acme(\\..*)?'
            }
        }

        mavenCentral()
    }
}
```

In this example, `com.acme` and its subgroups are searched exclusively in `companyInternal`. If the private repository lacks a module in that namespace, Gradle will not fetch a module with that group from Maven Central.

You can restrict a specific group:

```groovy
content {
    includeGroup('com.acme.billing')
}
```

Or a specific module:

```groovy
content {
    includeModule('com.acme.billing', 'payment-client')
}
```

When writing regexes, verify that they match the exact group IDs. An overly broad regex can pull public dependencies into an internal namespace; an overly narrow regex can allow internal modules to leak to other repositories if not exclusively protected.

### 5.2. Using `exclusiveContent` for Multiple Namespaces

If an organization has multiple internal repositories, each namespace can be mapped to its owning source:

```groovy
dependencyResolutionManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'billingRepo'
                    url = uri('https://repo.company.example/billing')
                }
            }
            filter {
                includeGroupByRegex 'com\\.acme\\.billing(\\..*)?'
            }
        }

        exclusiveContent {
            forRepository {
                maven {
                    name = 'platformRepo'
                    url = uri('https://repo.company.example/platform')
                }
            }
            filter {
                includeGroupByRegex 'com\\.acme\\.platform(\\..*)?'
            }
        }

        mavenCentral()
    }
}
```

Each namespace is tied to a specific repository. If an internal repository manager already proxies and manages all artifacts, a single internal repository can act as the sole source for multiple namespaces, depending on organizational policy.

### 5.3. Centralizing Repositories in Settings

For multi-project builds, `dependencyResolutionManagement` enables centralized repository management:

```groovy
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'companyInternal'
                    url = uri('https://repo.company.example/maven')
                }
            }
            filter {
                includeGroupByRegex 'com\\.acme(\\..*)?'
            }
        }
        mavenCentral()
    }
}
```

`FAIL_ON_PROJECT_REPOS` causes the build to fail if any subproject attempts to declare its own repository. This prevents a module from silently adding a public repository or an unreviewed URL.

`PREFER_SETTINGS` prioritizes repositories in settings and ignores project-level repositories; `PREFER_PROJECT` prioritizes project repositories. Choose the mode based on policy, though when strict control of dependency sources is the goal, `FAIL_ON_PROJECT_REPOS` makes violations easiest to detect.

Note: repository management for project dependencies and repositories for the plugins DSL are two separate scopes. `repositoriesMode` does not replace `pluginManagement.repositories` configuration.

## 6. Gradle Plugin Repositories Also Need Separate Control

Plugins declared via `plugins {}` are resolved in the plugin management scope. A repository added to `dependencyResolutionManagement.repositories` does not automatically become a plugin source.

Example:

```groovy
pluginManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'companyGradlePlugins'
                    url = uri('https://repo.company.example/gradle-plugins')
                }
            }
            filter {
                includeGroupByRegex 'com\\.acme\\.gradle(\\..*)?'
            }
        }

        gradlePluginPortal()
    }
}
```

For internal plugins, ensure filters cover both the marker artifact and the implementation artifact. A plugin marker typically has a group derived from the plugin ID, whereas the implementation module may use a different group. If the marker is found but the implementation falls outside the filter or resides in an undeclared repository, plugin resolution still fails.

If using `resolutionStrategy.eachPlugin { useModule(...) }` to map plugin IDs to implementation modules, ensure that module is served from an approved internal repository. Never let an internal plugin ID fall back to the public portal simply because its marker is missing.

`buildscript {}` repositories are yet another separate scope. Legacy build logic declaring `buildscript.repositories` and `buildscript.dependencies { classpath(...) }` must be controlled separately. Included builds or `build-logic` have their own settings and repository policies; do not assume the root policy automatically applies to standalone build logic.

## 7. Avoid `mavenLocal()` and Personal Repositories in Trusted Builds

`mavenLocal()` is useful when developing a library locally and testing it in another project. However, a local repository is not a centrally governed source:

- Artifacts may be installed from unreviewed source code.
- The same coordinates/version may contain different contents than CI.
- Developers may accidentally pick up stale artifacts installed earlier.
- Builds may pass locally while CI cannot resolve those artifacts.

Do not include `mavenLocal()` in the repository list of release or CI builds unless there is a specific, controlled reason. To test local artifacts, use a separate development workflow and confirm release builds pull artifacts strictly from approved repositories.

Similarly, avoid personal filesystem repositories, `flatDir`, or temporary URLs in shared builds. Such sources may lack complete module metadata and make provenance hard to verify.

## 8. Maven: Controlling Repositories with Mirrors and Settings

Maven determines repositories from configurations in POMs, profiles, and settings. `settings.xml` supports mirrors to redirect repository requests through another endpoint, typically an internal repository manager.

Example mirroring all repository requests through an internal proxy:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>company-mirror</id>
      <name>Company approved artifact mirror</name>
      <url>https://repo.company.example/maven-all</url>
      <mirrorOf>*</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

A `mirrorOf` value of `*` instructs Maven to use this mirror for every mirrored repository as configured. The internal repository manager is responsible for proxying approved public sources and serving internal artifacts. This centralizes source control and avoids each project connecting directly to multiple repositories on the Internet.

In some organizations, policy mirrors only external repositories via `external:*` or excludes a specific repository ID. Understand the exact `mirrorOf` pattern selected and check effective settings to ensure no repository bypasses the proxy.

### 8.1. Mirrors Differ from Repository Declarations

A POM can declare repositories:

```xml
<repositories>
  <repository>
    <id>vendor-releases</id>
    <url>https://repo.vendor.example/releases</url>
  </repository>
</repositories>
```

A mirror in settings maps a repository ID/selection pattern to a different URL when Maven makes requests. This allows an organization to keep POMs relatively independent of environment-specific mirror infrastructure.

A mirror does not automatically create an artifact backup or verify the publisher. The repository manager behind the mirror needs appropriate proxy policies, quarantine, allowlists, checksum/signature validation, and auditing.

### 8.2. Dependency Repositories and Plugin Repositories

Maven has two types of declarations:

- `<repositories>` for project dependencies.
- `<pluginRepositories>` for Maven build plugins.

Build plugins are also software downloaded and executed during the build. Therefore, plugin sources must be controlled just like regular dependencies. Mirror policies in Maven settings should be checked for both dependency and plugin resolution; do not inspect only the `dependency:tree` of application libraries.

### 8.3. Checking Effective Settings and Effective POM

Maven can inherit repositories and profiles from multiple places. Use:

```bash
mvn help:effective-settings
mvn help:effective-pom
```

These commands show the configuration after merging settings/POMs and active profiles. For debug logs:

```bash
mvn -X -B verify
```

Logs reveal which URLs Maven accesses and which artifacts are downloaded. Handle logs carefully so tokens or credentials are not exposed.

## 9. Maven Dependency Mediation Is Not Repository Security

Maven uses dependency mediation rules, commonly described as nearest definition, to pick a version when multiple transitive dependencies require the same artifact. This rule answers **which version is selected in the dependency graph**, not **which repository the artifact is downloaded from**.

Example:

```text
application
├── library-a
│   └── common-api:2.0
└── legacy-adapter
    └── common-api:1.4
```

Maven may pick a version based on proximity to the project in the graph or via `dependencyManagement`. Even if version `2.0` is selected, the build still must control the repository source for those coordinates.

Similarly, Gradle conflict resolution and dependency constraints decide which version/variant is selected, whereas repository filtering/exclusive policies decide where modules are allowed to resolve from. Never use `dependencyManagement`, BOMs, version catalogs, or dependency locking as the sole defense against dependency confusion.

## 10. Version Pinning and Dependency Locking

Fixed versions prevent dynamic versions from changing silently over time:

```groovy
dependencies {
    implementation 'com.acme.platform:identity-client:2.4.1'
}
```

Avoid dynamic declarations in release builds unless there is an explicit refresh policy:

```groovy
dependencies {
    implementation 'com.acme.platform:identity-client:+'
}
```

Dynamic versions can cause a subsequent build to select a newer version. That increases the chance of picking up an unintended artifact if repository policies do not restrict namespaces.

Gradle dependency locking preserves resolved versions:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Lock states can then be generated/updated with the appropriate Gradle task, such as running a build with `--write-locks`. Lockfiles keep version resolution reproducible. They do not lock repository origins or prove artifact contents are trustworthy.

Maven can use `dependencyManagement`/BOMs, Enforcer rules, and version policies to govern versions. The same principle applies: version pinning reduces unexpected version drift, while mirror/repository policies and verification control origin and content.

## 11. Verifying Artifact Checksums and Signatures

Repository policies restrict sources. Dependency verification detects artifact contents that deviate from approved data.

### 11.1. Checksums

Checksums such as SHA-256 can detect artifacts modified relative to a trusted checksum:

```text
artifact: payment-client-3.2.1.jar
SHA-256: 9f... (illustrative value)
```

If a checksum is retrieved from the same untrusted repository during the same download, an attacker can swap both the artifact and the checksum. Thus, a checksum is only strong when the reference value comes from an independent trusted source or has been reviewed and committed to the project repository.

### 11.2. Gradle Dependency Verification

Gradle supports dependency verification using checksums and signatures. Verification metadata is stored in `gradle/verification-metadata.xml`.

Initial checksum metadata can be generated:

```bash
./gradlew --write-verification-metadata sha256 help
```

This command writes/updates checksums observed during resolution. Before committing, review dependency origins and checksums; never run the command and blindly accept all new values without verification.

Configuring strict verification in settings:

```groovy
dependencyVerification {
    verificationMode = VerificationMode.STRICT
}
```

In strict mode, dependencies without matching verification metadata can fail the build. This is desirable for strictly controlled builds, though the team must follow a process to update metadata when intentionally upgrading dependencies or adding plugins.

Verification metadata can cover artifact checksums and metadata like POMs/module metadata depending on configuration. Signatures require trusted keys; seeing a mathematically valid signature is insufficient unless the public key's identity is verified.

### 11.3. Maven Checksums and Signatures

Maven repository metadata typically provides checksums. Repository checksum policies can be configured to fail when checksums mismatch or are missing, depending on repository/tool configuration.

Example repository policy in a POM:

```xml
<repositories>
  <repository>
    <id>approved-releases</id>
    <url>https://repo.company.example/releases</url>
    <releases>
      <enabled>true</enabled>
      <checksumPolicy>fail</checksumPolicy>
    </releases>
    <snapshots>
      <enabled>false</enabled>
    </snapshots>
  </repository>
</repositories>
```

A checksum policy fails builds when checksums do not satisfy policy, but checksums served from the same source are not publisher signatures. For critical artifacts, verify digital signatures or use a repository manager with origin checks and quarantine workflows.

## 12. Repository Managers and Allowlists

In an organization, a repository manager such as Nexus Repository, Artifactory, or an internal Maven proxy can serve as a centralized control point.

A common architecture:

```mermaid
flowchart LR
    A[Gradle/Maven CI] --> B[Company repository manager]
    B --> C[Internal releases]
    B --> D[Approved public proxy]
    B --> E[Vendor repository proxy]
    B --> F[Quarantine / policy checks]
```

Benefits:

- CI only needs access to one or a few controlled endpoints.
- Public dependencies can be proxied and cached centrally.
- The organization can block unapproved groups/artifacts/versions.
- New artifacts can be quarantined before being allowed for use.
- Audit logs record who downloaded/published artifacts and from which upstream.
- Release and snapshot repositories can be governed separately.
- Retention, immutability, and cleanup policies can be enforced.

A repository manager does not automatically ensure security if configured to proxy arbitrary sources without limits or allow overwriting releases. Enable explicit policies, restrict publish permissions, and protect admin accounts.

## 13. Rules for Publishing Internal Artifacts

To prevent internal artifacts from being spoofed or having colliding coordinates:

- Use group namespaces owned and controlled by the organization.
- Allow only trusted release pipelines to publish to release repositories.
- Prevent developers or untrusted pull requests from overwriting release artifacts.
- Prohibit redeploying/rewriting the same release version.
- Use a separate snapshot repository and avoid snapshots in release builds where possible.
- Store checksums/signatures and build provenance.
- Bind artifacts to source commit, build number, and workflow identity.
- Review group/artifact/version changes in pull requests.
- Scope publish tokens by repository and least privilege.

If an artifact needs fixes after publishing, release a new version. Replacing the contents of `3.2.1` with a different JAR makes caches and historical builds difficult to reproduce.

## 14. Investigating the Actual Artifact Origin

When suspecting a build downloaded the wrong artifact, determine both the coordinates and the actual repository URL.

### 14.1. Gradle

Inspect the dependency graph and version selection reasons:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency payment-client --configuration runtimeClasspath
```

`dependencies` and `dependencyInsight` show the graph, version, and selection reason; they do not always show full repository origins in default output.

Run with verbose logging:

```bash
./gradlew build --info
```

Resolution logs can reveal which repository URLs were requested. If needed, use build scans or logging per organizational policy. Never include credentials or URLs containing tokens in shared reports.

Inspect repository configurations across settings, projects, plugin management, and buildscript scopes. Once the runtime JAR is identified, inspect its contents and checksum:

```bash
jar tf path/to/payment-client-3.2.1.jar
```

On PowerShell, compute SHA-256:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'path\to\payment-client-3.2.1.jar'
```

Compare against the checksum in verification metadata or an independent trusted source.

### 14.2. Maven

Inspect the dependency tree:

```bash
mvn dependency:tree -Dincludes=com.acme.billing:payment-client
```

Inspect effective configuration:

```bash
mvn help:effective-settings
mvn help:effective-pom
```

Inspect artifact download URLs using debug logs:

```bash
mvn -X -B dependency:resolve
```

Maven debug logs may include repository details and authentication context. Store/share only reviewed logs, avoiding exposing tokens, passwords, or sensitive infrastructure details.

### 14.3. Inspecting the Final Artifact

A build's dependency tree does not prove the final deployed artifact contains the exact expected JAR. Inspect:

- Contents of the JAR/WAR/EAR or fat JAR.
- Manifest and `BOOT-INF/lib`, `WEB-INF/lib`, or corresponding layout.
- Docker image layers and files copied into the image.
- Startup scripts, `-cp`, `-jar`, or module paths.
- Shared libraries of the application server/container.
- Checksum of the deployed artifact compared to the artifact just produced by CI.

If the runtime can load libraries from a custom classloader, use class-loading logs or `CodeSource` to verify which JAR is actually loaded.

## 15. Caches Do Not Replace Repository Policies

CI caches save time, but can obscure artifact origins if teams do not control cache lifecycles.

Principles:

- Key dependency caches on manifests/lockfiles and appropriate tool/environment details.
- Never cache secrets or entire user home directories containing authentication configs.
- Separate caches across trust boundaries between untrusted pull requests and release pipelines.
- Do not allow untrusted jobs to write caches read by trusted release jobs.
- Avoid overly broad cache keys that restore stale project outputs.
- Enable dependency verification to catch altered artifact contents.
- When cache poisoning is suspected, rotate to a new namespace or refresh the cache in a controlled way.
- Record cache hits/misses and artifact sources in CI logs.

If a cache restores an artifact previously downloaded from a wrong source, changing only the repository list may not suffice if the build tool keeps using cached state. Verify checksums/signatures, check metadata, and deliberately refresh the dependency cache after fixing repository policies.

## 16. Scenarios and Mitigations

| Scenario | Risk | Mitigation |
|---|---|---|
| Private group missing module; public repository has same coordinates | Dependency confusion | Gradle `exclusiveContent`; centralized Maven mirrors/allowlists. |
| Internal module found in Maven Central | Unprotected internal namespace | Enforce group ownership and block public fallback. |
| Internal plugin marker missing in private repo | Gradle may search the portal if policy allows | Configure separate plugin repositories and filter both marker and implementation. |
| Subproject adds an unfamiliar repository | Dependency source policy bypassed | Centralize repositories and use `FAIL_ON_PROJECT_REPOS`. |
| Maven POM/profile adds external repository | CI may download from unintended source | Check effective POM/settings, enforce mirror policies. |
| Same GAV has different JARs on two servers | Unreproducible builds | Ban release redeploys, verify checksums/signatures, enforce single owning source. |
| `mavenLocal()` holds stale version | Local differs from CI | Do not use in release/CI; use dedicated dev repos. |
| Dynamic version or SNAPSHOT changes over time | Build pulls unexpected version/content | Pin/lock versions, govern update policies. |
| CI cache holds wrongly downloaded artifact | Build keeps using stale data | Verification, controlled cache invalidation, and origin audit. |
| Fork PR writes to shared cache | Cache poisoning | Separate read/write permissions and trust boundaries. |

## 17. Safe Repository Policy Checklist

- [ ] Internal namespaces/group IDs have designated owners and source repositories.
- [ ] Private groups are exclusively restricted, with no fallback to public repositories when missing.
- [ ] Gradle dependency repositories are centralized or governed by project policy.
- [ ] Gradle plugin repositories and legacy buildscript repositories are managed separately.
- [ ] Both marker and implementation artifacts of internal plugins come from approved sources.
- [ ] Maven `<repositories>` and `<pluginRepositories>` are controlled via effective settings/mirrors.
- [ ] CI uses an approved repository manager or mirror/allowlist.
- [ ] Release versions are immutable; same coordinates/version are never redeployed with different contents.
- [ ] Dependency versions are pinned/locked appropriately; dynamic/SNAPSHOT dependencies have clear policies.
- [ ] Checksum/signature verification is enabled and metadata is reviewed.
- [ ] Caches contain no secrets and untrusted jobs cannot write caches used for releases.
- [ ] CI logs or audit trails can identify repository origins when investigating.
- [ ] Final artifacts have their checksums and origins verified prior to deployment.

## 18. Response Procedure When an Artifact Comes from an Unintended Source

1. **Halt release of the suspected artifact:** do not promote/deploy merely because the build passed.
2. **Preserve evidence:** coordinates, version, repository URL, checksum, build revision, job, and download timestamp.
3. **Determine scope:** direct or transitive dependency, plugin or runtime library, and which projects use it.
4. **Inspect policy:** repository lists, content filters, exclusive rules, Maven mirrors, active profiles, and init scripts.
5. **Compare contents:** checksums, signatures, metadata, and the artifact from the approved source.
6. **Isolate the source:** remove the unintended repository or restrict the namespace exclusively.
7. **Refresh caches in a controlled manner:** only after confirming exact cache paths and policies; do not blindly wipe the entire user home.
8. **Re-resolve and verify:** confirm URL/origin, version, checksum, and dependency graph.
9. **Run tests and inspect the deployable artifact:** ensure correct output and no duplicate classes.
10. **Record the incident/policy change:** update repository allowlists, ownership, and publishing workflows if needed.

If the artifact shows signs of malice, follow organizational security incident response procedures: preserve logs/evidence, revoke affected credentials, quarantine the artifact, and assess which builds/deployments used it.

## 19. Principles to Remember

- Dependency coordinates identify the requested module; they do not prove repository origin.
- Do not rely solely on repository ordering to protect internal namespaces.
- With Gradle, use content filters and `exclusiveContent` to map groups/modules to permitted repositories.
- Manage `pluginManagement.repositories`, project dependency repositories, and `buildscript.repositories` in their respective scopes.
- For multi-project builds, centralize repositories and use `FAIL_ON_PROJECT_REPOS` when preventing ad-hoc repositories.
- With Maven, use mirrors/repository managers and check both dependency and plugin repositories.
- Dependency mediation, BOMs, version catalogs, and lockfiles control versions; they do not verify origins on their own.
- Checksums require trusted reference sources; signatures require verified keys.
- Release artifacts must be immutable; never republish the same GAV/version with different contents.
- Caches are performance optimizations, not trust boundaries.
- Verify repository URLs, checksums, and final artifacts in CI and deployment.

Avoiding downloading the wrong artifact starts with defining which namespaces belong to your organization and which repositories are allowed to serve them. Gradle can use `exclusiveContent` to block public fallback for internal groups; Maven can route repository requests through controlled mirrors/repository managers. Version pinning and lockfiles stabilize builds, while checksum/signature verification detects altered contents. Combined with least-privilege publishing, clear cache trust boundaries, and deployment artifact verification, teams can reduce the risks of dependency confusion, typosquatting, and resolving unintended artifacts with matching names.
