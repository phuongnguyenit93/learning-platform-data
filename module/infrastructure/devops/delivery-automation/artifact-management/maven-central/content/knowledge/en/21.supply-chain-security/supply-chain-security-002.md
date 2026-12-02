# Restricting Repositories and groupId Scope to Reduce Dependency Source Confusion Risks

A Maven dependency is identified by GAV coordinates, yet GAV alone does not tell the build which source is trusted to supply the artifact. If a project declares both internal and public repositories without restricting scope, the build can download a package with the same name from an unintended source. This is a form of **dependency confusion** or **repository shadowing**: an attacker exploits ambiguity between internal packages and public packages to inject unwanted code into the build process.

The key safeguard is to turn repositories into an explicit policy-enforced trust boundary: use only controlled repositories, bind each namespace/groupId to the sources permitted to serve it, and force Maven/Gradle to follow centralized configuration. Repository order or a checksum fetched from the same source is not sufficient to prove the artifact came from the right publisher.

This lesson belongs to the **Supply Chain Security** chapter of the service for managing and publishing JVM libraries to Maven Central. It focuses on how to restrict repositories and groupId scope to reduce dependency source confusion risks in Maven, Gradle, and CI/CD.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain dependency confusion, namespace confusion, and repository shadowing.
2. Distinguish GAV identity from the repository source serving an artifact.
3. Design separate groupId namespaces for internal components and public components.
4. Configure a Maven mirror to route all repository requests through an internal repository manager.
5. Use routing rules or hosted/proxy policies to prevent public proxies from serving internal namespaces.
6. Use Gradle content filters and exclusiveContent to bind a groupId to a single repository.
7. Centralize repository declarations in Gradle settings and control plugin repositories separately.
8. Combine version pinning, dependency locking, checksums, and signature verification.
9. Audit dependency sources in CI and respond when an artifact arrives from a non-compliant repository.

## 2. GAV Identifies the Artifact, Repository Determines the Download Source

A Maven dependency typically has coordinates:

```text
groupId:    com.acme.platform
artifactId: telemetry-core
version:    1.4.0
```

GAV answers the question **which component is being requested**. The repository URL and resolution policy answer the question **where the build retrieves that component from**.

The same coordinates can exist in multiple repositories. For instance, a team has an internal component `com.acme.internal:release-helper:2.3.0`, while a public repository contains a component with the same coordinates published externally. If the build is allowed to query both sources without namespace constraints, the unintended source may supply the artifact first or act as a fallback when the internal repository lacks the component.

| Component | Function | Security question |
| --- | --- | --- |
| GAV | Identifies component and version | Are the groupId/artifactId/version the ones the team expects? |
| Repository | Stores and serves artifacts | Is this source permitted to provide that GAV? |
| Mirror/proxy | Alternate or intermediary access point | Do upstream policies prevent internal namespaces from leaking to public sources? |
| Content filter | Limits coordinates a repository is allowed to serve | Should this repository even be queried for that groupId? |
| Checksum/signature | Verifies bytes and signatures | Does the artifact have the right content and a signature from a trusted key? |

A dependency with the right GAV can still come from the wrong source. Conversely, downloading over HTTPS only secures the connection to the endpoint; HTTPS does not verify that the package was published by the rightful owner of the namespace.

## 3. How Does Dependency Confusion Happen?

Suppose an organization has an internal library:

```text
com.acme.internal:release-helper:1.2.0
```

The build is configured with both an internal repository and Maven Central. The internal repository temporarily lacks the artifact due to misconfiguration, cleared cache, or an unpublished module. An outsider who knows the package name can publish a component with matching coordinates or create a same-named variant in a public namespace that the build searches. If the resolution policy permits fetching packages from the public repository, the build can download unintended code.

```mermaid
flowchart TD
    A["Build requests com.acme.internal:release-helper:1.2.0"] --> B["Internal repository"]
    B --> C{"Internal artifact available?"}
    C -->|"Yes"| D["Download internal artifact"]
    C -->|"No / error"| E["Build queries public repository"]
    E --> F["Same-named package or alternate source"]
    F --> G["Unintended artifact enters the build"]
    G --> H["Untrusted code runs in compile/test/plugin/CI"]
```

The risk is not limited to direct dependencies. A library's POM can declare transitive dependencies; build plugins also have their own dependencies; build scripts can download plugins or artifacts before compilation. Therefore, inspecting only the list of direct dependencies is insufficient.

Common forms of source confusion:

- **Dependency confusion:** a public package is created to collide or compete with an internal package.
- **Repository shadowing:** a less-trusted repository supplies coordinates the team expects to come from a more-trusted repository.
- **Typosquatting:** a groupId or artifactId closely resembles a real name, such as `com.acrne` instead of `com.acme`.
- **Namespace leakage:** the build sends internal package names to public repositories while probing for artifacts, exposing internal module or project names.
- **Plugin repository confusion:** a plugin or plugin marker is downloaded from an out-of-policy source and executes code during the build.

Gradle describes declared repositories as trust statements: a repository can supply artifacts or metadata that the build will use. OWASP also recommends forcing clients to use vetted internal repositories and binding private packages to the organization's namespaces. [OWASP — CI/CD Security Risks: Dependency Chain Abuse](https://owasp.github.io/www-project-top-10-ci-cd-security-risks/CICD-SEC-03-Dependency-Chain-Abuse/) and [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html).

## 4. Designing groupId as an Ownership Boundary

A groupId should reflect a namespace the organization actually controls. For public libraries, use a namespace whose ownership can be proven under Maven Central's verification process. For internal-only components, choose a dedicated, consistent groupId branch and do not reuse it arbitrarily.

Example convention:

| Scope | Example groupId | Permitted source |
| --- | --- | --- |
| Public libraries | `com.acme.platform` | Maven Central release repository |
| Internal libraries | `com.acme.internal` | Internal hosted repository |
| Internal build plugins | `com.acme.build` | Internal hosted repository |
| Open-source dependencies | `org.slf4j`, `com.fasterxml.jackson` | Vetted proxy to Maven Central |

The groupId convention must be documented as organizational policy. Naming it `com.acme.internal` alone is not enough if any public repository is still allowed to supply that group.

Principles:

1. Use domains or namespaces controlled by the organization; avoid generic groupIds like `internal`, `company`, or `test`.
2. Separate groupIds for internal packages from groupIds used for public releases whenever possible.
3. Register/verify public namespaces under Central's process so others cannot claim publishing rights to those namespaces.
4. Never publish internal packages to a public repository merely to work around a temporary resolution failure.
5. Do not let internal packages use coordinates that an unrelated party could register on a public registry.
6. Document the groupId owner, source repository, and authorized publishing teams.
7. Apply the rules to dependencies, plugins, parent POMs, and BOMs alike.

If an organization shares one groupId for both public and internal artifacts, the repository manager must enforce exact routing policies by GAV or groupId. Separating namespaces simplifies policies and reduces the chance of misconfiguration.

## 5. Maven: Routing Repositories Through an Internal Mirror

Maven allows configuring mirrors in `settings.xml`. A mirror replaces specified repository IDs with a mirror endpoint. A common enterprise approach is to route all remote repository requests through a repository manager such as Nexus Repository or Artifactory.

Example `settings.xml`:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>acme-maven</id>
      <name>Acme approved Maven repositories</name>
      <url>https://repo.acme.example/repository/maven-all/</url>
      <mirrorOf>*</mirrorOf>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>acme-maven</id>
      <username>ACME_REPOSITORY_USER</username>
      <password>ACME_REPOSITORY_PASSWORD</password>
    </server>
  </servers>
</settings>
```

In this example:

- `mirrorOf` set to `*` routes remote repositories encountered by Maven through this mirror.
- The URL points to a group/virtual endpoint provided by the repository manager.
- `server.id` must match `mirror.id` so Maven selects the right credentials.
- The repository manager decides which artifacts come from the internal hosted repository and which are proxied from public repositories.
- Credentials grant read-only access for build jobs; publishing privileges are reserved for release jobs.

A mirror only replaces the access endpoint. It does not automatically create a policy distinguishing internal groupIds from public ones. That policy must be enforced at the repository manager.

### 5.1. Why mirrorOf=* Must Be Paired with Routing Rules

Suppose the `maven-all` endpoint is a group repository consisting of:

- Hosted repository `maven-internal` containing internal components.
- Proxy repository `maven-central-proxy` fetching dependencies from Maven Central.
- Group repository `maven-all` serving as the single access point for builds.

If the public proxy is allowed to query Maven Central for `com/acme/internal/**`, the internal namespace can still leak or be shadowed. Configure routing rules/content selectors on the public proxy to **block** internal groupId paths, while allowing only the hosted internal repository to serve those groupIds.

```mermaid
flowchart TD
    A["Maven build"] --> B["mirrorOf=*"]
    B --> C["Repository manager: maven-all"]
    C --> D{"GroupId in internal namespace?"}
    D -->|"Yes"| E["Hosted internal repository"]
    D -->|"No"| F["Approved public proxy"]
    E --> G["Internal artifact"]
    F --> H["Policy-checked public artifact"]
```

Routing rules should apply across all proxies able to reach public sources, not just a single primary proxy. For groupId `com.acme.internal`, the corresponding Maven path starts with `com/acme/internal/`. Blocking the namespace at the proxy ensures internal packages are never queried on public upstreams.

If a project needs only internal dependencies, a hosted/internal-only endpoint with no public upstream can be used. This is simpler and stricter than a virtual repository blending multiple sources.

Sonatype recommends using routing rules to restrict requests to external repositories and block internal component namespaces to reduce dependency confusion. [Sonatype — Repository Manager Concepts: Routing Rules](https://help.sonatype.com/en/repository-manager-concepts.html).

### 5.2. mirrorOf Is Not a groupId Filter

`mirrorOf` matches repositories by repository ID or mirror expression, not by groupId/artifactId. Examples:

| Expression | Meaning |
| --- | --- |
| `central` | Mirrors only the repository with ID `central` |
| `*` | Matches all repository IDs |
| `external:*` | Matches external repositories, excluding localhost and file-based ones |
| `repo1,repo2` | Matches the two listed repository IDs |
| `*,!repo1` | Matches all repositories except `repo1` |

Maven selects one matching mirror for a repository; mirrors do not merge multiple mirrors into a list of sources. If you want one endpoint representing multiple upstreams, use a repository manager group/virtual repository.

Do not confuse `mirrorOf=*` with a groupId policy. If the mirror endpoint allows every groupId to be searched across all upstreams, dependency confusion risk remains. [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings).

### 5.3. Controlling Repositories Declared in POMs

A POM or transitive POM can declare additional `<repositories>` and `<pluginRepositories>`. Mirrors in `settings.xml` help Maven apply mirror policies when resolving those repositories. Therefore, inspect:

- `<repositories>` for dependencies.
- `<pluginRepositories>` for Maven plugins.
- `<distributionManagement>` for publish destinations.
- Active profiles in `settings.xml`.
- Applied mirrors in effective settings.

`distributionManagement` is the deploy target, not a dependency resolution source. Do not let publish credential configurations appear in shared POMs; keep credentials in `settings.xml` or the CI secret store.

Maven 3.10.0 and Maven 4 add mechanisms binding server credentials to repository origins known from settings/mirrors. This reduces the risk of a POM declaring another repository with a matching server ID to capture credentials. Even so, you must still control endpoints and never grant credentials to untrusted repositories. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html).

## 6. Maven Repository Policies: Release, Snapshot, and Checksum

Each repository declared in Maven can enable or disable releases and snapshots independently. An uncontrolled snapshot repository should not serve release dependencies or vice versa.

Example internal repository declaration in a profile:

```xml
<profiles>
  <profile>
    <id>acme-internal</id>
    <repositories>
      <repository>
        <id>acme-internal-releases</id>
        <url>https://repo.acme.example/repository/maven-releases/</url>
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
  <activeProfile>acme-internal</activeProfile>
</activeProfiles>
```

`checksumPolicy=fail` instructs Maven to fail if the checksum provided by the repository does not match the downloaded artifact. This detects transmission errors or inconsistent content. If an attacker controls both the artifact and checksum on the same repository, that checksum does not prove provenance. For critical artifacts, independently verified checksums or signatures bound to trusted keys are required.

Additional principles:

- Do not use `LATEST`, `RELEASE`, version ranges, or dynamic versions for critical dependencies in release builds.
- Pin explicit versions and manage them centrally via parent/BOM.
- Pin Maven plugin versions in `pluginManagement`.
- Control `pluginRepositories` like dependency repositories because plugins can execute code in the build.
- Do not enable snapshots in release repositories without a clear requirement.
- Use HTTPS and verify endpoint certificates; do not disable TLS validation to bypass configuration errors.
- Do not grant deploy permissions to tokens used in dependency-resolution-only jobs.

## 7. Gradle: Centralizing Repository Declarations in Settings

Gradle can declare repositories in individual `build.gradle(.kts)` files, but this makes it easy for subprojects to add out-of-policy download sources. For builds requiring centralized control, declare repositories in `settings.gradle.kts` and set `repositoriesMode` explicitly.

Example:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}
```

Modes:

| Mode | Behavior |
| --- | --- |
| `PREFER_PROJECT` | Default; project-level repositories can override repositories in settings |
| `PREFER_SETTINGS` | Repositories in settings take precedence; project declarations are ignored with a warning |
| `FAIL_ON_PROJECT_REPOS` | Build fails if a project declares its own repositories |

For sensitive builds, `FAIL_ON_PROJECT_REPOS` ensures subprojects cannot add dependency repositories on their own. It does not replace policy for plugin repositories; plugins are configured separately in `pluginManagement.repositories`.

### 7.1. Restricting groupId with Content Filters

If an internal repository is only permitted to serve the organization's groupId, use a content filter:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "acmeInternal"
            url = uri("https://repo.acme.example/repository/maven-internal/")

            credentials {
                username = providers.environmentVariable("ACME_REPO_USER").orNull
                password = providers.environmentVariable("ACME_REPO_PASSWORD").orNull
            }

            content {
                includeGroupAndSubgroups("com.acme.internal")
            }
        }

        mavenCentral {
            content {
                excludeGroupAndSubgroups("com.acme.internal")
            }
        }
    }
}
```

`includeGroupAndSubgroups("com.acme.internal")` allows the main group and subgroups like `com.acme.internal.build`, but does not match `com.acme.internalized`. This respects dot-separated groupId boundaries, rather than arbitrary string prefix matching.

Content filters exclude a repository from queries for out-of-scope coordinates. This reduces both the chance of downloading the wrong artifact and the risk of public repositories seeing internal package names.

### 7.2. Using exclusiveContent When a groupId Must Come From Exactly One Source

Regular content filters are not exclusive. If repository A includes group `com.acme.internal`, repository B can still be queried for that same group if B also permits it or has no filter. When a namespace must come from only one repository, use `exclusiveContent`:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "acmeInternal"
                    url = uri("https://repo.acme.example/repository/maven-internal/")

                    credentials {
                        username = providers.environmentVariable("ACME_REPO_USER").orNull
                        password = providers.environmentVariable("ACME_REPO_PASSWORD").orNull
                    }
                }
            }

            filter {
                includeGroupAndSubgroups("com.acme.internal")
            }
        }

        mavenCentral()
    }
}
```

With this configuration, the `com.acme.internal` group is resolved only from the `acmeInternal` repository. Gradle will not query Maven Central for those coordinates, even if the artifact does not exist in the internal repository. This is the core difference between regular include filters and exclusive content.

`includeGroupAndSubgroups` was introduced in Gradle 8.1. On older versions, list exact groups with `includeGroup(...)` or use tested regex patterns. Do not use overly broad prefix regexes, which can accidentally match adjacent groupIds. [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html).

## 8. Plugin Repositories Must Also Be Restricted

Application dependencies and build plugins are resolved through different configurations. In Gradle, `pluginManagement.repositories` resides in `settings.gradle(.kts)` and is independent of `dependencyResolutionManagement.repositories`.

Example:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = "acmePluginRepository"
            url = uri("https://repo.acme.example/repository/gradle-plugins/")

            content {
                includeGroupAndSubgroups("com.acme.build")
            }
        }
    }
}
```

Internal plugins should have their own groupId, such as `com.acme.build`, and resolve only from the internal repository. Public plugins are fetched from the Gradle Plugin Portal or a public repository approved by the organization.

If using `exclusiveContent` in `pluginManagement`, Gradle also controls project additions to `buildscript.repositories`; declare all plugin repositories in settings or choose appropriate content filters. Do not overlook the `buildscript` classpath during audits: an older plugin declared in `buildscript.dependencies` can also execute code during the build.

## 9. Locking Versions and Verifying Artifacts After Restricting Sources

Repository policies determine which sources are allowed to supply coordinates. They should be combined with version and content controls.

### 9.1. Pinning Explicit Versions

Use fixed versions in Maven/Gradle and BOMs. Avoid dynamic versions, ranges, `LATEST`, or `RELEASE` in release builds. An explicit version does not by itself guarantee the right source, but it reduces the risk of builds automatically switching to a new version due to repository metadata changes.

### 9.2. Gradle Dependency Locking

Dependency locking records resolved versions so subsequent builds use the same versions for locked configurations:

```kotlin
allprojects {
    dependencyLocking {
        lockAllConfigurations()
    }
}
```

Create or update lock state intentionally:

```bash
./gradlew dependencies --write-locks
```

Commit lockfiles to version control and review changes when upgrading dependencies. Locking locks versions; it does not replace repository content filters and does not by itself prove an artifact was downloaded from the right source.

### 9.3. Gradle Dependency Verification

Gradle supports verifying artifact checksums and signatures via `gradle/verification-metadata.xml`. Example metadata initialization:

```bash
./gradlew --write-verification-metadata sha256,pgp build
```

After generating the file, review every checksum and public key before trusting them. The bootstrap command records data for currently resolved artifacts; if the build already downloaded the wrong package, bootstrapping can inadvertently record that wrong package. For critical dependencies, cross-check checksums from official websites or verify signature fingerprints through an independent channel before committing metadata.

Checksums confirm bytes have not changed relative to the recorded value. Signatures indicate which key signed the artifact; reviewers must still verify that the key belongs to the right publisher. Use both whenever possible. [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html).

### 9.4. Maven Checksums and Signatures

Maven can require checksum mismatches to fail the build via `checksumPolicy=fail`. For signatures, `.asc` files can be verified using GnuPG and checked publisher fingerprints. Do not treat checksums downloaded from the same endpoint as independent proof of the publisher.

Maven dependency resolution does not have the same default verification metadata format as Gradle. Organizations can add checks through the repository manager, CI policies, signature/checksum verification scripts, or SCA tools. Crucially, policies must cover both transitive dependencies and plugins, not just direct dependencies.

## 10. Inspecting Dependency Trees and Repository Sources in CI

A pipeline should verify at least four things:

1. Do repository declarations match the approved list?
2. Are internal groupIds ever queried against public repositories?
3. Are versions pinned and dependency verification/lock states reviewed?
4. Do plugins, parent POMs, and transitive dependencies follow the same policies?

Useful commands:

```bash
# Maven: view the project's dependency tree
mvn -B dependency:tree

# Maven: view effective POM to inspect repositories and pluginRepositories
mvn help:effective-pom

# Maven: view mirrors and profiles in effective settings
mvn help:effective-settings

# Gradle: view the dependency graph
./gradlew dependencies

# Gradle: see why a module/version was selected
./gradlew dependencyInsight --dependency telemetry-core --configuration runtimeClasspath

# Gradle: run build with strict dependency verification (default)
./gradlew --dependency-verification strict build
```

`dependency:tree` and `dependencies` display the dependency graph, not necessarily full proof of the repository origin for every downloaded byte. Combine them with repository manager logs/audits, build scans, or controlled resolution logs to verify actual sources.

Do not enable verbose debug logging indiscriminately in CI if it could expose credentials or internal details. If investigation is required, redact secrets before storing or sharing logs.

### 10.1. Reviewing Repository Declarations in Pull Requests

- Block changes that add new repositories without review by the build platform team.
- Inspect `repositories`, `pluginRepositories`, `pluginManagement`, and `buildscript.repositories`.
- Inspect `settings.gradle(.kts)` and any init scripts applied by CI.
- Inspect Maven `settings.xml`, mirrors, and active runner profiles.
- Do not allow pull requests from forks to receive publishing tokens or repository read credentials beyond necessary scope.
- Use read-only tokens for dependency resolution; publishing tokens should appear only in trusted release jobs.

## 11. Repository Manager: Centralized Policy Enforcement

A repository manager is not just a cache. It is where an organization can:

- Store internal components in hosted repositories.
- Proxy Maven Central and approved upstreams.
- Combine multiple hosted/proxy repositories into group or virtual endpoints.
- Use routing rules to block internal groupIds from public proxies.
- Block problematic components according to security/license policies.
- Retain request logs to investigate dependency origins.
- Restrict deploy permissions by repository and service account.

Typical model:

| Repository | Role | Policy |
| --- | --- | --- |
| `maven-internal` | Hosted internal artifacts | Only CI/release identities can publish; developers/other CI jobs read only |
| `maven-central-proxy` | Maven Central proxy | Proxy only approved upstreams; block internal namespaces |
| `maven-approved` | Group/virtual endpoint | The single URL clients are allowed to use |
| `maven-staging` | Internal staging or testing if needed by the organization | Must not be automatically treated as a public release |

Do not let developers configure arbitrary endpoints in every project. Establish standard URLs, routing rules, and permissions on the repository manager; build clients only need to know one organization-managed endpoint.

## 12. Responding When a Dependency Comes From the Wrong Source

If a build detects an internal-namespace artifact appearing in a public proxy or a checksum/signature mismatch, treat it as a supply chain incident:

1. Stop release jobs and prevent the suspicious artifact from entering release packages.
2. Save the GAV, version, repository URL, timestamp, checksum, dependency path, and repository manager logs.
3. Determine which builds downloaded the artifact and whether it was included in outputs.
4. Temporarily block the groupId/GAV at the proxy or virtual repository; ensure the hosted internal repo is the sole source.
5. Clear or quarantine tainted caches according to repository manager procedures after preserving evidence.
6. Verify the legitimate artifact from independent sources, checksums, and publisher signatures.
7. Check whether transitive dependencies, plugins, and build scripts share the same wrong source.
8. Rotate credentials if logs or builds may have exposed secrets.
9. Rebuild from a clean environment after fixing repository policies.
10. Document the root cause and update rules/CI gates to prevent recurrence.

Do not simply clear the local cache and rerun. If the repository manager still routes incorrectly, the next build may download the same artifact again.

## 13. Lab Exercise: Isolating an Internal Namespace From Maven Central

**Scenario:** Acme has two sets of components:

```text
com.acme.internal:release-helper:2.3.0
com.acme.internal:build-conventions:1.7.0

org.slf4j:slf4j-api:2.0.17
com.fasterxml.jackson.core:jackson-databind:2.19.0
```

The first two groups are internal packages; the latter two are public dependencies. Both a Maven project and a Gradle project use these components.

### Part A — Maven

1. Create a hosted repository for `com.acme.internal`.
2. Create a public proxy to Maven Central and configure a routing rule blocking `com/acme/internal/**`.
3. Create a group endpoint combining hosted internal and public proxy.
4. Configure a Maven mirror `mirrorOf=*` pointing to the group endpoint.
5. Ensure `server.id` matches `mirror.id` and credentials have read-only access.
6. Run `mvn help:effective-settings`, `mvn help:effective-pom`, and `mvn dependency:tree`.
7. Inspect repository manager logs: the internal group is served only from hosted internal; public dependencies are fetched from the proxy.

### Part B — Gradle

1. Put repository declarations into `settings.gradle.kts`.
2. Set `RepositoriesMode.FAIL_ON_PROJECT_REPOS`.
3. Use `exclusiveContent` so `com.acme.internal` resolves only from hosted internal.
4. Declare Maven Central for public dependencies.
5. Put plugin repositories into `pluginManagement.repositories` and restrict internal plugins.
6. Enable dependency locking and dependency verification.
7. Run `dependencyInsight` for `release-helper` and check repository logs.

### Part C — Testing Attack Scenarios

1. Simulate `release-helper:2.3.0` missing from hosted internal.
2. Confirm the Maven proxy does not query Maven Central for the `com/acme/internal` path.
3. Confirm Gradle does not query Maven Central for the `com.acme.internal` group.
4. Add a new repository inside a Gradle subproject and confirm the build fails due to `FAIL_ON_PROJECT_REPOS`.
5. Modify the checksum of a test artifact and confirm dependency verification fails.
6. Record logs, GAV, repository origin, and remediation steps.

### Assessment Questions

1. Why is a correct GAV not enough to prove a dependency is trustworthy?
2. What ambiguity between private and public repositories does dependency confusion exploit?
3. Does `mirrorOf=*` automatically restrict groupIds?
4. Why does Maven need routing rules at the repository manager?
5. How do content filters and `exclusiveContent` differ in Gradle?
6. Why is `FAIL_ON_PROJECT_REPOS` useful in multi-subproject builds?
7. Does `pluginManagement.repositories` reside in the same configuration block as `dependencyResolutionManagement.repositories`?
8. Does dependency locking verify repository origin?
9. Is a checksum fetched from the same repository sufficient to prove the publisher?
10. Why must metadata generated by Gradle bootstrap be reviewed?
11. If a private artifact is missing from the hosted repo, why must the public proxy not be allowed as a fallback?
12. If an artifact from the wrong source was downloaded, why is clearing only the local cache insufficient?

**Suggested Answers:**

| Question | Answer |
| --- | --- |
| 1 | GAV only identifies the component; repository origin and verification show whether the source and content are trustworthy. |
| 2 | A build may query both private and public repositories; a public package with the same name or a higher version may be selected. |
| 3 | No. `mirrorOf=*` selects by repository ID; groupId routing must be enforced at the repository manager. |
| 4 | So public proxies do not query upstreams for internal namespaces and only the hosted internal repo is allowed to serve that group. |
| 5 | Content filters limit which repositories are queried without exclusivity; `exclusiveContent` guarantees coordinates resolve only from the specified repository. |
| 6 | It prevents subprojects from adding repositories outside the centralized list. |
| 7 | No. Plugin repositories are declared separately in `pluginManagement`. |
| 8 | No. Locking fixes versions; it does not prove repository origin. |
| 9 | No. Both artifact and checksum from the same source can be replaced together. |
| 10 | Because bootstrapping records whatever is currently resolved; if the source is compromised, the metadata may record the wrong artifact. |
| 11 | So the build fails explicitly instead of silently accepting a same-named public package. |
| 12 | The repository manager or build configuration could still serve the wrong artifact again on the next build. |

## 14. Checklist for Restricting Repositories and groupId Scope

**Namespace and GAV**

- [ ] Internal groupIds belong to namespaces controlled by the organization.
- [ ] Public groupIds are registered/verified through the publisher process.
- [ ] Unclear shared namespaces are not used between internal and public packages.
- [ ] Dependencies, plugins, parent POMs, and BOMs all follow groupId conventions.

**Maven**

- [ ] Internal mirror is configured in `settings.xml`.
- [ ] Mirror ID matches the server ID used for credentials.
- [ ] Repository manager has hosted internal and approved public proxies.
- [ ] Routing rules block internal namespaces from all public proxies.
- [ ] `repositories` and `pluginRepositories` do not open out-of-policy sources.
- [ ] Dependency and plugin versions are explicitly pinned.
- [ ] Checksum mismatches fail the build; signatures are verified against trusted fingerprints.

**Gradle**

- [ ] Repository declarations are centralized in `settings.gradle(.kts)`.
- [ ] `repositoriesMode` is set explicitly, preferring `FAIL_ON_PROJECT_REPOS`.
- [ ] Internal groupIds are bound with `exclusiveContent`.
- [ ] Content filters do not use overly broad prefix regexes.
- [ ] `pluginManagement.repositories` is controlled separately.
- [ ] Dependency locking and dependency verification are committed/reviewed.

**CI/CD and Operations**

- [ ] Build jobs use read-only repository credentials.
- [ ] Publishing credentials are granted only to trusted release jobs.
- [ ] Untrusted pull requests do not receive secrets.
- [ ] Repository manager logs are available to investigate origins.
- [ ] A quarantine/block and clean-environment rebuild procedure exists when source confusion is detected.
- [ ] An owner is responsible for approving repository policy changes.

## 15. Official References

- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings): mirrorOf, mirror selection, and routing repositories through one endpoint.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): servers, mirrors, profiles, pluginRepositories, and repository origins.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): trusted repositories, centralization, content filters, and exclusive content.
- [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html): includeGroup, includeGroupAndSubgroups, exclusiveContent, and repository-specific filters.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums, PGP signatures, trusted keys, and verification metadata.
- [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): proxy repositories and routing rules to block internal namespaces.
- [OWASP — CI/CD Security Risks: Dependency Chain Abuse](https://owasp.github.io/www-project-top-10-ci-cd-security-risks/CICD-SEC-03-Dependency-Chain-Abuse): dependency confusion, package scope, repository enforcement, and dependency verification.
- [ENISA — Technical Advisory for Secure Use of Package Managers](https://www.enisa.europa.eu/sites/default/files/2026-03/ENISA%20Technical%20Advisory%20-%20Package_Managers_Final.pdf): namespace/dependency confusion and package manager safeguards.

The groupIds, repository URLs, and credential names in this lesson are examples. When deploying in production, replace them with namespaces and endpoints managed by your organization, inspect effective Maven settings/Gradle settings along with repository manager logs, and verify the internal groupId blocking policy before enabling CI releases.
