# Preventing Accidental Downloads of Same-Named Libraries from Unintended Repositories in Maven

A Java project may depend on both public libraries from Maven Central and internal libraries published by the company itself. Risk arises when an **artifact coordinate** is found by Maven in **a repository not authorized to provide that artifact**—for example, the same `groupId:artifactId:version` appears in both an internal repository and a public repository. Maven can download an artifact from an unintended source if repository configurations, mirrors, caches, or the repository manager do not properly control origin.

This problem is commonly called **dependency confusion**, **repository confusion**, or **artifact source confusion**. A typical scenario: a project wants `dev.training.internal:billing-api:1.2.3` from a private repository, yet when that version is missing from the internal repository, the resolution path allows falling back to a public proxy containing an artifact with identical coordinates. A pinned version alone is not enough to guarantee the received bytes are the internal build.

**The defensive goal is "the right library, the right coordinates, from the right authorized source"**, not merely "`mvn` build succeeded".

> **Important principle:** Do not rely solely on repository order, highest version, artifact name, or `<mirrorOf>*</mirrorOf>` to claim the risk is eliminated. Use Maven settings and **a repository manager with namespace/coordinate routing policies** that never fall back from a private namespace to a public proxy, combined with provenance, publishing controls, and actual CI verification.

This lesson accurately explains how Maven Resolver selects sources, the difference between a GAV and a "same-named library", how Maven applies `settings.xml`/`pom.xml`/`<repositories>`/`<pluginRepositories>`/`<mirrors>`, measures to block HTTP repositories, secure repository manager design, dependency graph auditing, and a **runnable Java 17 + Maven lab** illustrating a trusted-source policy **without downloading any suspicious artifacts to simulate an attack**.

## 1. Library name differs from artifact identity

In Maven, a basic dependency has:

- **`groupId`:** namespace, such as `dev.training.internal`.
- **`artifactId`:** artifact name, such as `billing-api`.
- **`version`:** version, such as `1.2.3`.
- In addition, **type/extension** and **classifier** identify specific files, such as `sources` or `tests`.

A POM dependency:

```xml
<dependency>
    <groupId>dev.training.internal</groupId>
    <artifactId>billing-api</artifactId>
    <version>1.2.3</version>
</dependency>
```

**Never compare only the name `billing-api`.** These two artifacts share the same `artifactId` but have different `groupId` values, so they are **not the same GAV**:

```text
dev.training.internal:billing-api:1.2.3
org.example.public:billing-api:1.2.3
```

Source-confusion risk is far more serious when they share **the exact same coordinates**, for example two repositories both return:

```text
dev.training.internal:billing-api:1.2.3
```

yet one repository holds the approved internal JAR/POM while the other holds unapproved bytes and metadata. Maven has no built-in rule like "`groupId` starting with internal can only be downloaded from a private repo". That is **a policy the organization must configure**.

### 1.1. Same GAV from a different source is a provenance failure

A typical Maven repository layout:

```text
dev/training/internal/billing-api/1.2.3/
    billing-api-1.2.3.pom
    billing-api-1.2.3.jar
```

If two remote repositories expose the same path, a consumer using the exact right dependency XML still has not proved which file was downloaded. You need to know:
1. The invocation's effective remote repository set.
2. Which mirror replaces each repository.
3. Which hosted/private or proxy/public source the repository manager behind the mirror uses.
4. Whether the local repository is serving a cached artifact or one previously installed via `mvn install`.
5. Whether the GAV/POM/checksum/signature matches the approved release.

### 1.2. A higher version is not the sole selection rule

In some ecosystems, dependency confusion is often summarized as "the public registry has a higher version so it wins". **Do not treat that as a universal Maven rule.**

When a POM specifies a **fixed version `1.2.3`**, Maven does not automatically pick `99.0.0` merely because the number is larger. However, it can still receive the wrong bytes for **the same GAV `1.2.3`** if repository sources are untrusted.

If **version ranges, SNAPSHOTs, dynamic metadata, or unpinned dependency/plugin versions** are used, version selection introduces additional resolution/metadata steps that widen the risk surface. Even then, repository **ordering and scoping** still matter; never claim "Maven always picks the highest version across all repositories" for every case.

## 2. Attack model and consequences

Architectural example:

```text
                         +---------------------+
Java application ------> | Maven Resolver      |
depends on               | GAV billing-api     |
private GAV              +----------+----------+
                                    |
                         effective repositories
                                    |
                   +----------------+----------------+
                   |                                 |
          Internal hosted repo               Public proxy repo
          approved billing-api               same GAV? suspicious
                   |                                 |
                   +---------------+-----------------+
                                   |
                    Wrong source if routing permits
```

Scenarios to recognize:

**Scenario A — Private repo lacks the version.** A team changes `1.2.2` to `1.2.3` before publishing `1.2.3` internally. If the repository group permits falling back to public for a private namespace, the build can still succeed using an artifact from an unapproved source. **Safe expectation:** fail resolution for missing private coordinates; never fall back to public.

**Scenario B — Reusing a public GAV for internal code.** A project copies an external `groupId/artifactId` and stores an internally modified build under the exact same GAV. Consumers may resolve different bytes depending on repository, cache, and environment. **Safe expectation:** change coordinates to a dedicated internal namespace and publish versions with clear provenance.

**Scenario C — Transitive POM declares an additional repository.** A dependency can carry `<repositories>` inside its own POM; Maven evaluates repositories along the dependency path according to context. A developer reading only the root `pom.xml` may miss all sources actually queried. **Safe expectation:** centralize through an approved repository manager/mirror, and inspect effective settings and resolution logs.

**Scenario D — Untrusted build plugin or extension.** Maven plugins can execute code **during the build itself**, without the application ever running. Downloading a Maven plugin, parent POM, or build extension from the wrong source can have consequences before unit tests even begin. **Safe expectation:** control repositories for plugins and build extensions too, not only application dependencies.

**Scenario E — Cache from another environment.** A developer previously downloaded an artifact under the same coordinates from a different repository; the local cache still holds that file. An offline or cache-hit build may not reflect a newly tightened remote configuration. **Safe expectation:** verify provenance and run CI with controlled settings and local repositories, never treating cached bytes as proof of a trusted source.

### 2.1. Why is this a supply-chain risk?

A dependency JAR can contain:
- Bytecode executed at runtime.
- Static initializers or code invoked by the application.
- Annotation processors or runtime reflection hooks.
- Configuration data or resources capable of altering behavior.
- A POM declaring unexpected transitive dependencies.

Maven **plugins and build extensions** can also run inside the build environment with access to the workspace, CI environment, and certain credentials. Therefore, controlling dependency sources is part of **software supply-chain security**, not merely fixing an "Artifact not found" error.

## 3. In what context does Maven select repositories?

Apache Maven provides official documentation in [Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html). For artifact resolution, repositories can come from:

1. **Effective settings** (global/user `settings.xml`, active profiles).
2. **Effective build POM** (project POM, parent POM, Super POM).
3. **POMs along the dependency path** to the target artifact.

Maven applies mirror mapping **before contacting a repository**. Within each tier, precedence rules govern active profiles and entries. The official guide describes the ordering and notes that **repository IDs** play a key role in metadata and local caching.

**Avoid oversimplifying this to "the first repository in the root POM always wins".** Effective settings, parent POMs, the Super POM, dependency POMs, and mirrors can all influence selection. With version ranges and metadata, resolution also follows dedicated version logic. You must inspect the **effective repository context and actual logs** of the invocation.

### 3.1. Maven Central is included via the Super POM

In standard Maven 3, **Maven Central** is a repository provided by the Super POM (along with the corresponding plugin repository). A project does not need to declare Central in `pom.xml` to use public dependencies.

For example, a root POM containing only:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
```

does not mean Maven cannot use Central. A corporate `settings.xml` with `mirrorOf=*` can replace Central with an internal repository manager. Nor does it mean every repository Maven queries is directly visible in the project POM.

### 3.2. `<repositories>` differs from `<pluginRepositories>`

In a POM, two separate lists may appear:

```xml
<repositories>
    <repository>
        <id>private-dependencies</id>
        <url>https://repo.example.invalid/repository/private/</url>
    </repository>
</repositories>

<pluginRepositories>
    <pluginRepository>
        <id>approved-plugins</id>
        <url>https://repo.example.invalid/repository/plugins/</url>
    </pluginRepository>
</pluginRepositories>
```

This is an **architectural snippet** using the non-functional `example.invalid` domain. Do not copy these URLs verbatim into a real project.

- `repositories` serves dependency artifact resolution.
- `pluginRepositories` serves Maven plugin artifact resolution.
- `distributionManagement` serves **deployment** and does not define a source for resolving dependencies.
- `dependencyManagement` pins versions/scopes, **not origin policy**.

A properly configured Maven mirror can apply to repository requests on both resolution paths; do not check only dependencies and overlook plugins.

### 3.3. Repositories added by transitive POMs

The Apache Maven 3.8.1 release notes explain CVE-2021-26291: Maven can consider repositories declared in **a dependency's POM** within the repository context. If an older POM points to an HTTP repository or an abandoned domain, it creates a risk of downloading from an unintended source. Maven 3.8.1 blocks **external HTTP repositories** by default via a mirror blocker.

**Upgrading Maven and blocking HTTP is important, but it does not solve dependency confusion over HTTPS.** An HTTPS endpoint with a valid certificate can still be an **unauthorized** repository for private coordinates.

Source: [Maven 3.8.1 release notes](https://maven.apache.org/docs/3.8.1/release-notes.html).

## 4. Mirrors: funneling download traffic through one control point

### 4.1. `mirrorOf=central` only replaces Central

A `settings.xml` file may declare:

```xml
<mirrors>
    <mirror>
        <id>company-central-proxy</id>
        <mirrorOf>central</mirrorOf>
        <url>https://repo.example.invalid/repository/approved-central/</url>
    </mirror>
</mirrors>
```

This is a **settings excerpt**, not a complete file. It replaces the **repository with ID `central`**, not necessarily every repository introduced by a transitive POM or the project itself. If the goal is to force all dependency and plugin downloads through the company, mirroring only `central` may be insufficient.

### 4.2. `mirrorOf=*` applies to all repository IDs

A common governance strategy: **one approved Maven repository manager** fronts all remote repository requests.

Example `ci/settings.xml` file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>company-approved</id>
            <name>Company Approved Maven Repository Manager</name>
            <url>https://repo.example.invalid/repository/maven-approved/</url>
            <mirrorOf>*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
```

**This is a sample configuration**; `repo.example.invalid` is intentionally non-functional. To use it in practice, substitute the company-managed approved HTTPS endpoint and verify server policies.

- `mirrorOf=*` causes Maven to replace eligible repository entries with the declared mirror, including repositories from dependency POMs.
- This can also affect file-based/localhost repositories used for tests; special workspaces require governed, reviewed exemptions.
- A mirror entry **does not combine multiple upstream repositories into one repo**. It simply forwards requests to a single endpoint; the **repository manager** at that endpoint performs aggregation/routing.
- `mirrorOf=*` does not automatically distinguish private coordinates from public coordinates. If the `maven-approved` group endpoint still falls back to public for an internal namespace, risk remains.
- Mirror mapping applies to downloading dependencies/plugins and **does not alter `distributionManagement`** for publishing releases.

### 4.3. `external:*` and `external:http:*`

According to the [Maven Mirror Settings Guide](https://maven.apache.org/guides/mini/guide-mirror-settings.html):

| Pattern | Typical match scope |
| --- | --- |
| `*` | All repository IDs considered by Maven for mirroring |
| `central` | Repository ID `central` |
| `external:*` | External repositories, excluding local/file-based/localhost |
| `external:http:*` | External HTTP repositories; used for the blocker starting in Maven 3.8.x |
| `*,!trusted-local` | All repositories except ID `trusted-local` |
| `repoA,repoB` | Specified list of IDs |

A Maven blocker example:

```xml
<mirror>
    <id>maven-default-http-blocker</id>
    <mirrorOf>external:http:*</mirrorOf>
    <url>http://0.0.0.0/</url>
    <blocked>true</blocked>
</mirror>
```

This is an **illustrative configuration** from newer Maven distributions, not a mirror used to download resources. `<blocked>true</blocked>` makes Maven refuse to access matching repositories. Do not remove the blocker just to make a "build pass" when hitting an old POM pointing to HTTP; locate a valid replacement artifact/repository over HTTPS or through an approved repository manager.

**A note on precedence:** Maven checks for a mirror whose `mirrorOf` exactly matches the repository ID first; if none exists, it selects the first matching mirror per rules. With multiple wildcard mirrors, **declaration order can matter**. Do not configure three mirrors all with `mirrorOf=*` expecting Maven to alternate or aggregate them.

### 4.4. What does a mirror *not* solve?

| Misconception | Reality |
| --- | --- |
| "`mirrorOf=*` guarantees no dependency confusion." | If the group server allows public fallback for private coordinates, the wrong artifact can still be fetched |
| "If it's HTTPS, it's trustworthy." | HTTPS protects the channel, not GAV ownership under business policy |
| "Putting the private repository before the public proxy is enough." | When private lacks a version, the group may still search the next upstream |
| "One mirror can list multiple mirror URLs for Maven to pick safely." | Maven selects one mirror mapping; a repository manager is needed to manage upstreams |
| "Mirrors only apply to dependencies, not plugins." | Maven repository mirror mapping applies to both types of retrieval |
| "Mirrors prevent `mvn deploy` from uploading to another repository." | Deployment targets come from `distributionManagement`/deploy config, not mirrors |

## 5. The most critical policy: namespace-based routing

Suppose an organization configures:
- Private GAVs: `dev.training.internal:*:*`.
- Public dependencies: approved GAVs from Maven Central.
- Private releases: repository `private-releases`.
- Public proxy: `approved-public-proxy`.
- Build clients: access the repository manager exclusively via `maven-approved`.

**Safety rules:**

1. If `groupId` equals `dev.training.internal` or starts with `dev.training.internal.`, serve artifacts **only from `private-releases`**.
2. If `private-releases` does not have the requested GAV/version, **fail closed**: report not found, and **never** fall back to the public proxy.
3. If it is a public GAV on the allowlist, fetch only from the approved public proxy enforcing malware/vulnerability/license policies.
4. Reject all other repositories or domains.
5. Never allow the public proxy to serve private GAVs even if someone publishes that exact version to Central.
6. Never allow local developers or CI to bypass the policy with alternate settings for production/release builds.

Implementation mechanisms include **routing rules/content selectors** or repository-manager policies appropriate to your product and version, paired with separated repository endpoints and ACLs. Do not assume every Nexus/Artifactory version shares identical features or syntax. **Always test the "missing private version" case** to confirm the group does not fall back to public.

### 5.1. Why is repository order insufficient?

Dangerous configuration:

```text
Repository group: maven-all
  1. hosted-private
  2. proxy-central
```

If `hosted-private` has `dev.training.internal:billing-api:1.2.2` but not `1.2.3`, a group without routing restrictions can query `proxy-central` next. Therefore, merely placing "private at position 1" does not fully prevent receiving an internal GAV from public.

Expected behavior:

```text
GAV = dev.training.internal:billing-api:1.2.3
       |
       v
private namespace?
       |
      YES ---> hosted-private only
                   |
               version missing
                   |
             FAIL CLOSED (do not query Central)
```

**Policies must match on `groupId/GAV` or an accurate path prefix**, never on `artifactId` alone. The Maven path for `dev.training.internal` starts with `dev/training/internal/`, and overly broad prefixes that collide with other namespaces must be avoided.

### 5.2. Do not publish internal code under public library coordinates

If a company forks `org.example:useful-lib:1.0.0` and modifies its bytes for internal use while keeping the same GAV, a consumer could resolve the public build in another environment. The proper approach is:
- Use a dedicated internal namespace/`groupId` and version.
- Or use repository policies/documented relocation when publishing a migration.
- Pin sources and verify checksums for approved forks.
- Never treat a public GAV as a "private name" for a modified binary.

### 5.3. Registry namespace verification does not replace internal routing

Maven Central enforces rules on publisher namespace ownership. However, that does not mean an organization **automatically protects every private GAV across every repository or unregistered namespace**. Even with namespace ownership, a misconfigured custom proxy/group repository can still leak resolution. **Never rely solely on a `groupId` looking like an internal domain.**

### 5.4. Parent POMs, BOMs, plugins, and extensions

Private-source policies must cover:
- Direct and transitive dependencies.
- Inherited parent POMs.
- Imported BOM POMs in `dependencyManagement`.
- Maven plugins via `pluginRepositories`.
- Build/core extensions and code generators.
- Test dependencies and annotation processors.
- Plugin dependencies if declared by the project.

Checking only production JARs in `mvn dependency:tree` does not mean the entire **build-time execution graph** is safe.

## 6. What does version pinning help with, and what does it not?

Good POMs specify exact versions:

```xml
<dependency>
    <groupId>dev.training.internal</groupId>
    <artifactId>billing-api</artifactId>
    <version>1.2.3</version>
</dependency>
```

This prevents Maven from automatically choosing `99.0.0` just because it appears higher in a metadata listing, **yet the same `1.2.3` in two repositories can still have different bytes**.

To govern the whole graph:
- Use `dependencyManagement` or BOMs for consistent version management.
- Avoid SNAPSHOT/dynamic versions in releases without an approved exception.
- Pin Maven build-plugin versions.
- Update dependencies via reviewed pull requests rather than automatically accepting unverified versions.
- Inspect transitive dependencies and exclusions as needed.
- Store SBOMs/hashes/provenance, and sign releases where policy requires.
- Enforce source repository allowlists and **server-side** namespace routing.

### 6.1. Enforcer and dependency convergence do not resolve source trust

Maven Enforcer can check `dependencyConvergence`, `requireUpperBoundDeps`, `bannedDependencies`, and `banDynamicVersions`. These rules help:
- Detect version conflicts.
- Prevent banned GAVs.
- Avoid overly dynamic dependencies.

**However, Enforcer does not inherently distinguish whether the same GAV came from a private or public repository.** A POM passing convergence checks can still download a JAR from the wrong source if repository configuration is flawed. **Artifact provenance/routing is a separate control.**

### 6.2. Checksums and signatures require a trusted anchor

Checksums detect whether a file differs from a pinned hash. Yet if an attacker also serves `.sha1` or `.sha256` alongside the artifact from the same repository, merely fetching the sidecar checksum **is not independent proof that the artifact is trustworthy**.

Stronger assurance comes from comparing SHA-256/signatures against:
- An approved release manifest/hash stored outside the source repository.
- Verified signing keys and identities.
- Attestation/provenance from a trusted build pipeline.
- A hash allowlist for especially critical artifacts.

Never turn disabling checksum policies or TLS verification into a "build fix".

## 7. Local repository and origin cache

The Maven local repository typically resides at `~/.m2/repository`, though it can be overridden via `settings.xml` or `-Dmaven.repo.local`. It holds both **downloaded/cached** artifacts and artifacts locally installed via `mvn install`.

Resolver includes an Enhanced Local Repository Manager that tracks **the remote repository origin** of cached artifacts. Resolver documentation notes that an artifact downloaded from repository R1 is not necessarily considered available to a build declaring only R2, even when the same GAV and file exist in the local cache.

**Still, do not treat cache metadata as a security attestation.** Repository IDs can be reused or configurations altered; local files can also be installed manually. Different Resolver versions/variants handle origin tracking differently. CI must build with trusted settings, vetted cached artifacts, and provenance verification where critical.

### 7.1. Reading cache metadata in proper perspective

In a Maven 3 local repository, you may see files like:

```text
~/.m2/repository/dev/training/internal/billing-api/1.2.3/
    billing-api-1.2.3.jar
    billing-api-1.2.3.pom
    _remote.repositories
```

`_remote.repositories` contains resolver/cache tracking data that **can assist investigations** into which repository ID an artifact was previously associated with. It **does not prove** the artifact was approved or untampered: cache files may be stale, manually installed, or associated with a repository ID whose URL changed.

### 7.2. Should CI use an isolated local repo?

In a test environment:

```bash
mvn -B -ntp -Dmaven.repo.local=/path/to/isolated-m2 verify
```

This is illustrative syntax for Linux/macOS; **replace the path with a dedicated writable directory**. On Windows, use a corresponding path appropriate for PowerShell.

A dedicated local repo makes it easier to correlate logs and artifacts for **a single build**, **but is not enough to prevent dependency confusion** if the download endpoint still points to an unintended repository. A clean cache is an investigative step, not a source-trust policy.

### 7.3. Maven versions and credential origins

Newer Maven releases strengthen security controls binding credentials to repository origins. Per the [Maven Settings Reference](https://maven.apache.org/settings.html), Maven 3.10.0 and Maven 4.0.0 support binding credentials to repository/mirror scheme/host/port and `repositoryOrigins`, reducing the risk of sending credentials to another host merely due to a **matching server ID**.

On Maven 3.9.x or older releases, **do not assume this newer origin-binding protection exists**. Avoid reusing server IDs across untrusted URLs, and upgrade Maven/toolchains per security policy. Never put tokens in POMs or logs, and avoid `-X` when there is a risk of printing sensitive credentials/headers into CI artifacts.

## 8. Auditing: which repositories does Maven actually see?

Reading only the root `pom.xml` is insufficient. Inspect:

```bash
mvn -version
mvn -B -ntp help:effective-settings
mvn -B -ntp help:effective-pom -Dverbose
mvn -B -ntp dependency:tree
```

Meaning:
- `help:effective-settings` reveals merged settings with active profiles/mirrors; Maven Help Plugin **masks passwords by default**. **Never use `-DshowPasswords=true`** in CI or shared logs.
- `help:effective-pom -Dverbose` displays the effective POM, inheritance, and configuration origins; useful for spotting `repositories`/`pluginRepositories`.
- `dependency:tree` displays the resolved graph/versions; it **does not prove artifacts came from a trusted host**.
- Build logs in controlled environments reveal the remote IDs/URLs used during downloads. Diagnostic verbosity can be raised when genuinely needed, after ensuring secrets are excluded.

For dedicated audit builds, pin the Help/Dependency plugin versions in build tooling; the short commands above illustrate plugin-prefix usage.

### 8.1. Caution with `settings.xml` in CI

A pipeline may run:

```bash
mvn -B -ntp -s ci/settings.xml clean verify
```

This command is **only valid when `ci/settings.xml` points to a real, policy-compliant repository manager**. Never use the `example.invalid` template above for production builds. Use a secret manager for private mirror tokens when needed; avoid publishing effective settings or debug logs as public artifacts.

If CI has multiple jobs (test, package, security, release), **all** jobs resolving dependencies or plugins must use consistently governed settings. A security job using the trusted repo while the deploy job downloads through default Central is a process gap.

### 8.2. Interpreting Maven logs

Signs to check:

```text
Downloading from company-approved: https://repo.company.example/repository/maven-approved/...
Downloaded from company-approved: ...
```

These two lines are **illustrative log patterns only**, not output from a live system. The repo ID indicates Maven connected to the mirror, **not whether the repository manager behind it served the artifact from `hosted-private` or the public proxy**. Audit upstream sources using repository-manager logs and policies.

**Do not infer "all artifacts are private" from a `company-approved` log line**, because that endpoint may be a group containing a public proxy.

### 8.3. What to do when an unexpected repository appears?

- Determine whether it came from effective settings, the project POM, a parent POM, or a dependency POM.
- Inspect mirror mappings and repository IDs.
- Trace the actual download URL in Maven logs.
- Check repository-manager request/audit logs to identify the upstream.
- If a private GAV was served from a public proxy, pause the build/release to investigate.
- Compare SHA-256 digests against an approved manifest or trusted signatures.
- Identify which CI runners/hosts have cached the artifact.
- Fix the routing rule rather than merely tweaking versions or clearing local caches.
- Rebuild using controlled settings and quarantine suspect artifacts if needed.

## 9. Java 17 lab: which source policies are permitted

This lab creates a **pure-JDK Java policy model** without downloading artifacts over the Internet and **without hooking directly into Maven Resolver**. It demonstrates:
- Coordinate `dev.training.internal:billing-api:1.2.3` is **allowed only** from the private repository.
- A public GAV `org.apache.commons:commons-lang3:3.14.0` is allowed only from the approved public proxy.
- A private GAV coming from the public proxy is rejected.
- An unapproved URL is rejected.
- Namespace prefix matching must respect dot boundaries: `dev.training.internalfake` is **not** `dev.training.internal.*`.

**Important:** this Java class is a **policy-modeling exercise**, not a Maven plugin/hook blocking downloads. If application code runs after Maven has already resolved dependencies, that code **cannot undo downloads that already occurred**. Real enforcement belongs in `settings.xml` + repository-manager routing and CI source attestation.

### 9.1. Lab file tree

```text
maven-repo-origin-lab/
├── pom.xml
└── src/
    ├── main/java/dev/training/security/
    │   ├── RepositoryOriginPolicy.java
    │   └── PolicyDemo.java
    └── test/java/dev/training/security/
        └── RepositoryOriginPolicyTest.java
```

Requires JDK 17+, Maven 3.9.x or a Maven version compatible with the pinned plugins. The lab project **has no external production dependencies**; JUnit is a test dependency, and Maven compiler/test plugins are still downloaded according to active Maven settings. Therefore, only run the Maven build in an environment with approved repository sources.

Linux/macOS:

```bash
mkdir -p maven-repo-origin-lab/src/main/java/dev/training/security
mkdir -p maven-repo-origin-lab/src/test/java/dev/training/security
cd maven-repo-origin-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "maven-repo-origin-lab/src/main/java/dev/training/security" | Out-Null
New-Item -ItemType Directory -Force -Path "maven-repo-origin-lab/src/test/java/dev/training/security" | Out-Null
Set-Location maven-repo-origin-lab
```

### 9.2. Complete POM

File `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.security</groupId>
    <artifactId>maven-repo-origin-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

No `<repositories>` or `<pluginRepositories>` appear in the lab POM, leaving download sources governed by the environment/settings. **This does not prove the lab is automatically safe in every environment**: Maven's Super POM still includes Central, so a project's sources are only truly controlled when the Maven/CI environment enforces an approved mirror and repository manager.

### 9.3. `RepositoryOriginPolicy.java`

File `src/main/java/dev/training/security/RepositoryOriginPolicy.java`:

```java
package dev.training.security;

import java.net.URI;
import java.util.Objects;

/**
 * Demonstrates source policy for Maven coordinates; makes no network calls.
 */
public final class RepositoryOriginPolicy {

    public static final URI PRIVATE_REPOSITORY = URI.create(
        "https://repo.example.invalid/repository/private-releases/");

    public static final URI APPROVED_PUBLIC_PROXY = URI.create(
        "https://repo.example.invalid/repository/approved-public-proxy/");

    private RepositoryOriginPolicy() {
    }

    /**
     * A simple GAV coordinate requiring three non-blank fields.
     */
    public record Coordinate(
        String groupId,
        String artifactId,
        String version
    ) {
        public Coordinate {
            if (groupId == null || groupId.isBlank()
                    || artifactId == null || artifactId.isBlank()
                    || version == null || version.isBlank()) {
                throw new IllegalArgumentException(
                    "groupId, artifactId and version are required");
            }
        }

        @Override
        public String toString() {
            return groupId + ":" + artifactId + ":" + version;
        }
    }

    /**
     * Matches the private namespace on dot boundaries to avoid lookalike prefixes.
     */
    public static boolean isPrivateGroup(String groupId) {
        Objects.requireNonNull(groupId, "groupId");
        return groupId.equals("dev.training.internal")
            || groupId.startsWith("dev.training.internal.");
    }

    /**
     * Returns false when the download source violates GAV policy.
     *
     * Simulation only: Maven Resolver does not invoke this method.
     */
    public static boolean allowed(Coordinate coordinate, URI origin) {
        Objects.requireNonNull(coordinate, "coordinate");
        Objects.requireNonNull(origin, "origin");
        return isPrivateGroup(coordinate.groupId())
            ? PRIVATE_REPOSITORY.equals(origin)
            : APPROVED_PUBLIC_PROXY.equals(origin);
    }
}
```

Explanation:
- `Coordinate` is a Java 17 `record`; its constructor rejects blank inputs.
- `isPrivateGroup` checks exact match **or a prefix with a trailing dot**. Using `startsWith("dev.training.internal")` alone would falsely match a namespace like `dev.training.internalfake` as private.
- `URI` comparison operates on **fixed sample endpoints**. A production policy needs URL canonicalization, DNS/TLS verification, approved certificates, redirect handling, repository-manager routing, and auditing; do not treat this method as a security interceptor.
- `example.invalid` is a **non-functional** domain used to simulate source identity; the program makes no network connections.
- Falling back from a private coordinate to `approved-public-proxy` simply because the GAV is absent from private is disallowed.

### 9.4. `PolicyDemo.java`

File `src/main/java/dev/training/security/PolicyDemo.java`:

```java
package dev.training.security;

import java.net.URI;

import static dev.training.security.RepositoryOriginPolicy.allowed;

public final class PolicyDemo {

    private PolicyDemo() {
    }

    public static void main(String[] args) {
        var privateArtifact =
            new RepositoryOriginPolicy.Coordinate(
                "dev.training.internal", "billing-api", "1.2.3");

        var publicArtifact =
            new RepositoryOriginPolicy.Coordinate(
                "org.apache.commons", "commons-lang3", "3.14.0");

        System.out.println("private/private=" + allowed(
            privateArtifact, RepositoryOriginPolicy.PRIVATE_REPOSITORY));

        System.out.println("private/public=" + allowed(
            privateArtifact, RepositoryOriginPolicy.APPROVED_PUBLIC_PROXY));

        System.out.println("public/public=" + allowed(
            publicArtifact, RepositoryOriginPolicy.APPROVED_PUBLIC_PROXY));

        System.out.println("public/unapproved=" + allowed(
            publicArtifact,
            URI.create("https://unknown.example.invalid/repository/")));
    }
}
```

**Exact Java stdout:**

```text
private/private=true
private/public=false
public/public=true
public/unapproved=false
```

`true` means the sample policy permits the specified source; `false` means it denies it. These strings are **not Maven download logs** and **do not represent results of HTTP requests**.

### 9.5. `RepositoryOriginPolicyTest.java`

File `src/test/java/dev/training/security/RepositoryOriginPolicyTest.java`:

```java
package dev.training.security;

import java.net.URI;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RepositoryOriginPolicyTest {

    private final RepositoryOriginPolicy.Coordinate internal =
        new RepositoryOriginPolicy.Coordinate(
            "dev.training.internal", "billing-api", "1.2.3");

    private final RepositoryOriginPolicy.Coordinate external =
        new RepositoryOriginPolicy.Coordinate(
            "org.apache.commons", "commons-lang3", "3.14.0");

    @Test
    void privateCoordinateFromPrivateRepositoryIsAllowed() {
        assertTrue(RepositoryOriginPolicy.allowed(
            internal, RepositoryOriginPolicy.PRIVATE_REPOSITORY));
    }

    @Test
    void privateCoordinateFromPublicProxyIsRejected() {
        assertFalse(RepositoryOriginPolicy.allowed(
            internal, RepositoryOriginPolicy.APPROVED_PUBLIC_PROXY));
    }

    @Test
    void publicCoordinateFromApprovedProxyIsAllowed() {
        assertTrue(RepositoryOriginPolicy.allowed(
            external, RepositoryOriginPolicy.APPROVED_PUBLIC_PROXY));
    }

    @Test
    void unknownRepositoryIsRejected() {
        assertFalse(RepositoryOriginPolicy.allowed(
            external,
            URI.create("https://unknown.example.invalid/repository/")));
    }

    @Test
    void namespaceBoundaryIsRespected() {
        assertTrue(RepositoryOriginPolicy.isPrivateGroup(
            "dev.training.internal.services"));
        assertFalse(RepositoryOriginPolicy.isPrivateGroup(
            "dev.training.internalfake"));
    }

    @Test
    void emptyCoordinatesAreInvalid() {
        assertThrows(IllegalArgumentException.class,
            () -> new RepositoryOriginPolicy.Coordinate(
                " ", "billing-api", "1.2.3"));
    }
}
```

**There are 6 JUnit Jupiter tests**, testing allow/deny policy, namespace boundaries, and invalid input. The test class ends in `Test`, so Maven Surefire picks it up by convention.

### 9.6. Running the Maven lab

In the `maven-repo-origin-lab` directory:

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes dev.training.security.PolicyDemo
```

To adhere to real repository trust policies, run Maven with corporate settings **whose URLs have been replaced and verified**; do not use `example.invalid`. If you only want to verify the Java logic **without downloading plugins/JUnit**, compile directly with the JDK:

```bash
mkdir -p out
javac -d out src/main/java/dev/training/security/RepositoryOriginPolicy.java src/main/java/dev/training/security/PolicyDemo.java
java -cp out dev.training.security.PolicyDemo
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "out" | Out-Null
javac -d out "src/main/java/dev/training/security/RepositoryOriginPolicy.java" "src/main/java/dev/training/security/PolicyDemo.java"
java -cp out dev.training.security.PolicyDemo
```

**The `java` output in both approaches is the four stdout lines** shown earlier. When running Maven, the expected Surefire summary is:

```text
Tests run: 6, Failures: 0, Errors: 0, Skipped: 0
```

This is the **expected test count summary**, not the full Maven console output. If Maven fails to download dependencies/plugins from an approved repository, the build fails due to the environment, not because the Java policy is wrong.

**Do not use this demo to try uploading a colliding GAV to Maven Central/Nexus**; the URLs in code are purely simulated and the Java code makes no HTTP calls.

### 9.7. Lab limitation: Java policy does not replace Maven Resolver

An application method running after `mvn compile` cannot influence the source decisions for downloading plugins/dependencies **that happened earlier**. The lab teaches policy logic and test writing. In production:
- The repository manager must route private GAVs exclusively to `hosted-private`.
- Maven CI settings must force clients through the manager.
- Audit upstream origins/checksums and save release manifests.
- Reject the build if policy is violated.

For CI enforcement, an additional step can read repository-manager audits/attestations from a trusted service, **but never assume `dependency:tree` proves origin**.

## 10. Configuring the repository manager with a fail-closed mindset

Define a clear namespace and routing policy model:

```text
Namespaces:
  dev.training.internal.*  -> private hosted repository ONLY
  org.apache.*             -> approved public proxy if allowlisted
  org.junit.*              -> approved public proxy if allowlisted
  anything else            -> review/deny by organizational policy

Client:
  Maven settings mirrorOf=*
       |
Company repository manager (HTTPS, audited)
       |
       +-- private namespace -> hosted-private, NO public fallback
       |
       +-- allowlisted public namespace -> scanned public proxy
       |
       +-- unapproved namespace/source -> reject
```

This is a **policy design blueprint**, not copy-pasteable Nexus/Artifactory configuration syntax. Translate it into the specific routing rules/content selectors of your product and test in a sandbox.

### 10.1. QA matrix for repository routing

| Requested GAV | Private hosted | Public proxy | Expected result |
| --- | --- | --- | --- |
| Private `billing-api:1.2.3` | Approved build present | Irrelevant | Download private |
| Private `billing-api:1.2.4` | Absent | Same coordinates present | **FAIL CLOSED**, do not download public |
| Public `commons-lang3:3.14.0` | Absent | Approved build present | Download via approved proxy |
| Unapproved public version | Absent | File present | Per policy: reject/require approval |
| Plugin with unfamiliar `groupId` | Absent | Present | Review before allowing execution |
| POM points to external HTTP | No exception | HTTP URL | Blocked by Maven/repo policy |
| POM points to unknown HTTPS | No exception | Serves file | Mirror/group policy prevents bypass |

**The second row is the most important test case.** If a group merely prioritizes private ahead of public yet still returns public when private is missing, the anti-dependency-confusion policy is incomplete.

### 10.2. Testing fail-closed without publishing dangerous artifacts

There is no need to download suspicious artifacts or claim namespaces on a public registry. You can:
1. In a sandbox repository manager, create a dummy private artifact GAV that exists only in `hosted-private`.
2. Verify it resolves through the approved manager.
3. Request a version **that does not exist in private**; confirm the manager **does not query the public upstream** for the private namespace.
4. Inspect logs and routing decisions.
5. Test a valid approved public artifact to confirm the public proxy still functions.
6. Test snapshot/range metadata and plugin repository resolution in an isolated environment.

This validates the control plane without building a "malicious package" or uploading anything to real Maven Central.

## 11. Commonly misunderstood defenses

### 11.1. "Putting the private repo first in the list is enough"

Insufficient when private lacks a GAV/version and the group queries public next. You must **deny public fallback for private namespaces**.

### 11.2. "Pinning version 1.2.3 makes confusion impossible"

Pinning reduces dynamic-version confusion, **but the same GAV version can still appear in multiple repositories**. You must control **source/provenance**.

### 11.3. "If the JAR comes over HTTPS, the source is authenticated"

HTTPS authenticates the channel to the domain via TLS trust; it **does not confirm the artifact is the right internal build**. A proxy with valid TLS can still route to the wrong upstream.

### 11.4. "Just setting `mirrorOf=*` is enough"

It forces client requests through one endpoint, which is very useful, **but that endpoint must enforce proper routing rules**. If the group server mixes public/private without blocking namespace collisions, the risk persists.

### 11.5. "Just using Maven Enforcer `dependencyConvergence`"

Convergence checks versions within the graph, not download sources. Enforcer can serve as a second layer; source-based enforcement must remain independent.

### 11.6. "`dependency:tree` shows the download URL"

`dependency:tree` primarily displays **the resolved dependency graph**. Download sources require logs, resolver metadata, and repository-manager audits. Never guess a URL from an artifact name.

### 11.7. "Clearing `~/.m2` permanently solves it"

Clearing the cache helps investigate current resolution, yet Maven can download from the wrong source again on the very next build if routing is unchanged. Never delete a shared local repository without planning and approval.

### 11.8. "Only production runtime deliverables matter"

Maven plugins, test fixtures, annotation processors, build extensions, and parent POMs can affect the **build environment** before runtime. Control build-time dependencies and plugin repositories as well.

### 11.9. "Maven 3.8.1 blocks all unfamiliar repositories"

Maven 3.8.1 blocks external **HTTP** repositories by default; unauthorized HTTPS endpoints must still be blocked by mirror/source policies. Do not treat the HTTP blocker as the sole supply-chain gate.

### 11.10. "A single server ID can point back and forth to different hosts safely"

Server IDs tie into settings/repository identity, affecting credentials and local metadata. Newer Maven versions strengthen origin binding. Never reuse IDs across different URLs, especially with untrusted POMs or CI jobs holding secrets.

## 12. Troubleshooting when Maven downloads from an unexpected source

| Symptom | Possible cause | Verification method |
| --- | --- | --- |
| Maven downloads private GAV from Central proxy | Repository group allows public fallback | Check routing policy for private namespace |
| `mirrorOf=central` still requests unfamiliar repo | Mirror only matches repository ID `central` | Inspect effective settings/POM/transitive POMs |
| Build passes locally, fails in CI | Different local cache/installed artifact | Use controlled local repo and identical settings |
| Plugin downloaded from another host | `pluginRepositories` or different mirror | Inspect plugin repo mapping and logs |
| POM adds blocked HTTP repo | Maven 3.8.1+ external HTTP blocker | Upgrade artifact/POM; use approved HTTPS route |
| Correct HTTPS URL, wrong bytes | Misconfigured proxy/server group routing or tampered artifact | Compare approved hash/attestation and audit upstream |
| Duplicate repo IDs | Effective settings/POM ID conflict/override | Check unique IDs and inheritance |
| Credentials sent to unfamiliar host | Weak server ID/origin scoping or older Maven | Isolate token; check Maven version/origin policy |
| Transitive dependency brings its own repo | Maven dependency-POM context | Examine POM chain and approved mirror |
| Unexpectedly high version selected | Range/SNAPSHOT/dynamic metadata or mediation | Pin version; inspect dependency tree/metadata |
| Same GAV yields different bytes across machines | Cache/mirror/source divergence | Check hashes and build provenance; quarantine suspect |
| CI `-s` differs from developer | Settings/profiles out of sync | Pin CI settings and review effective settings |
| Tests pass yet dependency remains untrusted | Tests do not verify repository origin | Routing + attestation + SCA/security review |

### 12.1. Safe investigation sequence

1. **Halt the release** if there are signs a private GAV was fetched from a public repository.
2. Record the GAV, version, classifier, project commit, and Maven/JDK versions.
3. Inspect effective settings/mirrors, active profiles, and the effective POM.
4. Check remote repository IDs/URLs in logs that contain no secrets.
5. Inspect the repository manager's upstream request logs.
6. Compare SHA-256 digests and provenance against the approved artifact manifest.
7. Check local caches and any other CI runs that may have used the artifact.
8. If tampering is suspected, quarantine caches/artifacts and rotate credentials if leaked.
9. Fix namespace routing/server policies before letting builds resume.
10. Re-run tests from a trusted source with a controlled local repository, and update incident/release records.

Never conclude a library is "safe" merely because an antivirus/scanner reported no issues: downloading from the wrong source is already a policy violation even when the code contains no malicious behavior.

## 13. Implementation checklist for preventing dependency confusion

- [ ] Clearly define private GAV namespaces and never reuse public GAVs.
- [ ] Publish all internal artifacts to a private hosted repository with appropriate permissions.
- [ ] Private namespaces **never fall back** to a public proxy when an artifact/version is missing.
- [ ] Public dependencies come only from approved upstreams via a managed proxy.
- [ ] The repository manager enforces routing/allowlist/deny rules server-side.
- [ ] Maven/CI traffic routes through the approved repository manager using deliberate mirror mappings.
- [ ] Do not mirror only Central while ignoring other repositories from POMs/plugin POMs.
- [ ] Reviewed `<pluginRepositories>`, parent POMs, BOMs, annotation processors, and build extensions.
- [ ] Supported Maven version blocking external HTTP repositories.
- [ ] Use HTTPS/TLS with origin verification; never disable certificate verification.
- [ ] No credentials in POMs, shell history, or logs.
- [ ] Never reuse repository server IDs across unfamiliar hosts.
- [ ] Maven dependencies and plugins pin appropriate versions.
- [ ] No unapproved dynamic/SNAPSHOT dependencies in releases.
- [ ] Hashes/signatures/provenance verified against trusted references.
- [ ] CI retains manifests and audits upstream origins for critical artifacts.
- [ ] Tested the **missing private version** case and confirmed fail-closed behavior.
- [ ] Local caches managed/isolated during investigations.
- [ ] Never test attacks by publishing fake GAVs on public registries.
- [ ] If source confusion is detected: block release, assess impact, fix policy, then proceed.

## 14. Exercises and review questions

**Exercise 1.** Do two libraries sharing `artifactId=billing-api` with different `groupId` values share the same Maven identity?

**Answer:** No. A GAV consists of `groupId:artifactId:version`. However, two different repositories can serve **the same GAV**, creating source-confusion risk.

**Exercise 2.** A POM pins `dev.training.internal:billing-api:1.2.3`. The private repo lacks that version, but the public proxy has it. What is the safe outcome?

**Answer:** **Resolution must fail**, without falling back to public for a private namespace.

**Exercise 3.** Does `mirrorOf=central` replace all repositories?

**Answer:** No. It only replaces repository ID `central`; other repository IDs may remain active.

**Exercise 4.** Is `mirrorOf=*` enough on its own?

**Answer:** No. The repository manager must still block private groupIds from going through the public proxy. A mirror only routes requests to one endpoint.

**Exercise 5.** Why doesn't the highest version in public always "win" in Maven?

**Answer:** Dependencies with fixed versions do not automatically pick higher numbers; repository precedence/context and version-resolution strategies differ. Risk still exists for **the same GAV** from the wrong source.

**Exercise 6.** Does `dependency:tree` prove which host an artifact was downloaded from?

**Answer:** Not directly. Logs/resolver metadata and repository-manager upstream audits are needed.

**Exercise 7.** How does `<repositories>` differ from `<pluginRepositories>`?

**Answer:** One list serves application dependencies; the other serves Maven plugin artifacts.

**Exercise 8.** Which repository risk does Maven 3.8.1 address?

**Answer:** Blocking external HTTP repositories by default via `external:http:*`; it does not block unauthorized HTTPS repositories.

**Exercise 9.** Why doesn't HTTPS prove an internal artifact source?

**Answer:** TLS protects the connection to the host; it does not prove the repository manager served the right private artifact instead of hitting a public proxy.

**Exercise 10.** What does the Java lab print?

**Answer:**

```text
private/private=true
private/public=false
public/public=true
public/unapproved=false
```

**Exercise 11.** How many JUnit Jupiter tests does the lab have?

**Answer:** **6** tests.

**Exercise 12.** Does `dev.training.internalfake` belong to the `dev.training.internal.*` private namespace?

**Answer:** No. You must match exact `dev.training.internal` or strings starting with `dev.training.internal.`.

**Exercise 13.** Does the Java policy class block Maven from downloading a plugin from an untrusted host?

**Answer:** No. It is a logic simulation running in the JVM; Maven Resolver ran earlier. Settings and repository-manager source policies are required.

**Exercise 14.** If the root POM has no `<repositories>`, does Maven skip Central?

**Answer:** False. Maven's Super POM includes Central by default unless effective settings/mirrors redirect resolution.

**Exercise 15.** A dependency POM transitively declares its own repository. Should you care?

**Answer:** Yes. Maven evaluates repository contexts along the dependency path; use trusted mirrors and audit sources.

**Exercise 16.** Does Enforcer `dependencyConvergence` prove repository origin?

**Answer:** No. It checks version consistency, not source repositories.

**Exercise 17.** Is `_remote.repositories` a digital signature or official audit proof?

**Answer:** No. It is resolver metadata—helpful for investigations, but not a substitute for checksums from trusted sources or server audits.

**Exercise 18.** Does clearing `~/.m2` alone eliminate the risk?

**Answer:** No. If routing remains wrong, Maven can download from the wrong source again on the next build.

**Exercise 19.** A repository manager group lists private before public—so is it guaranteed safe?

**Answer:** No. When private lacks a version, the group can query public; blocking by private namespace is mandatory.

**Exercise 20.** What must CI verify beyond the `BUILD SUCCESS` exit code?

**Answer:** Effective settings, trusted mirrors, manager source policies, resolved GAVs, upstream audits, and provenance/hashes of critical artifacts.

## 15. Official references

- [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html): repository ordering, effective settings/POMs, repositories in dependency paths.
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf` patterns, multiple mirror precedence, repository managers.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): mirrors, servers, active profiles, and credential-origin rules for newer Maven.
- [Apache Maven — Maven 3.8.1 Release Notes](https://maven.apache.org/docs/3.8.1/release-notes.html): CVE-2021-26291, external HTTP blocker, and custom repositories in dependency POMs.
- [Apache Maven — Security](https://maven.apache.org/security): Maven's trust model for POMs, plugins, dependencies, and repositories.
- [Apache Maven — Repository Management](https://maven.apache.org/repository-management.html): repository managers as governance points for proxies, repositories, and builds.
- [Apache Maven Resolver — Local Repository](https://maven.apache.org/resolver/local-repository.html): cached/installed artifacts and enhanced local repository origin handling.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repositories and artifact resolution.
- [Apache Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html): viewing merged settings with passwords masked by default.
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): GAV, transitive dependencies, version mediation.
- [Apache Maven POM Reference](https://maven.apache.org/pom.html): repositories, pluginRepositories, dependencyManagement, build.
- [Apache Maven Enforcer Rules](https://maven.apache.org/enforcer/enforcer-rules/index.html): `banDynamicVersions`, `bannedDependencies`, and complementary rules.
