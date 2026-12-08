# Repository Access Order and Diagnosing Missing Artifacts in Maven

## 1. The problem: why does Maven report an artifact not found even when "the file is on the repo"?

When running `mvn clean package`, you may encounter messages such as:

```text
Could not resolve dependencies for project ...
Could not find artifact org.example:client-lib:jar:2.0.0
```

or:

```text
... was not found in ... during a previous attempt.
This failure was cached in the local repository ...
```

The cause can be **wrong coordinates, an unconfigured repository, a mirror blocking or redirecting requests, the repository disallowing that artifact kind, an expired token, network/TLS errors, or Maven using a cached not-found result**. There are also cases where the repository is right, yet the artifact lacks a POM, lacks a JAR, has a different classifier, or resides in a snapshot repository rather than a release repository.

To diagnose effectively, answer **three questions in order**:

1. **Which artifact is Maven looking for?** Identify the exact `groupId:artifactId:version`, `type`, `classifier`, whether it is a dependency/plugin/parent/BOM, and release vs. snapshot policy.
2. **Which repositories is Maven actually checking?** Account for the local repository, effective settings, POM/parent/Super POM, active profiles, and mirrors.
3. **When accessing the repository, what happened?** Genuine not found (404), unauthorized (401/403), DNS/TLS/timeout, Maven HTTP blocker, cached failure, or offline mode.

**Core principle:** read **the error message + artifact coordinates + effective repository ID/URL**, rather than seeing "artifact not found" and deleting the entire `~/.m2` directory.

## 2. Which layers make up a dependency resolution?

Simplified mental model:

```text
pom.xml + parent POM + active profiles + settings.xml
              |
              v
         Artifact request
      G:A:V:type:classifier
              |
              v
       Local repository manager
      (cache + locally installed)
              |
       not yet satisfied?
              v
       List of remote repositories
       per effective configuration
              |
              v
       Apply mirror selection
       before each remote request
              |
              v
       Metadata / POM / JAR / checksum
              |
           succeeded?
        /              \
      yes               no
       |                 |
       v                 v
  update cache    appropriate error / cache result
       |
       v
  dependency graph / classpath / plugin execution
```

This diagram is a mental model, not a fixed internal implementation chart for every Maven/Resolver version. Maven's local repository manager can store **remote origin** information for artifacts; a file already on disk is not always considered valid for a different build's repository set.

Four commonly confused artifact types:

| Type to resolve | Example | Key configuration location |
| --- | --- | --- |
| **Project dependency** | `org.apache.commons:commons-lang3:3.14.0` | `<dependencies>`, `<repositories>`, dependency management |
| **Build plugin** | `org.apache.maven.plugins:maven-compiler-plugin:3.13.0` | `<build><plugins>`, `<pluginRepositories>` |
| **Parent POM** | `dev.company:company-parent:pom:1.0.0` | `<parent>`, `relativePath`, repositories |
| **Imported BOM POM** | `dev.company:company-bom:pom:1.0.0` | `<dependencyManagement>` with `type=pom`, `scope=import` |

A plugin resolution failure is not necessarily fixed by adding a project `<repository>`; Maven uses **`pluginRepositories`** configuration when looking up plugins.

## 3. Local repository: checked first, yet "file exists" does not guarantee use

Common local repository locations:

- Linux/macOS: `~/.m2/repository`.
- Windows: `%USERPROFILE%\.m2\repository`.
- Can be changed via settings or `-Dmaven.repo.local=/path/to/repository`.

For artifact `org.apache.commons:commons-lang3:3.14.0`:

```text
~/.m2/repository/
└── org/apache/commons/commons-lang3/3.14.0/
    ├── commons-lang3-3.14.0.pom
    └── commons-lang3-3.14.0.jar
```

The local repository holds **artifacts downloaded from remotes** and **artifacts installed via `mvn install`**. When valid artifacts are already present and satisfy the resolution context, Maven typically skips re-downloading every file on each build.

However, Maven Resolver with its **enhanced local repository manager** can store metadata about the source repository, such as `_remote.repositories`. For instance, an artifact previously downloaded from repository A might not be treated as eligible by a new build permitting only repository B, even though the same coordinates and file sit on disk. Do not treat seeing a `.jar` in `~/.m2` as proof Maven will definitely use it.

Common situations:

- **Complete cache, valid origin:** Maven can use the local artifact.
- **Local `.pom` present yet `.jar` missing:** insufficient for a JAR dependency.
- **Dependency's parent/ancestors cannot resolve:** the artifact JAR may exist while the dependency's model cannot be built.
- **Conflicting origin metadata or cache state:** Maven needs to check the corresponding remote.
- **Artifact installed via `mvn install`:** typically recognized as a local install artifact, distinct from remote downloads.
- **Running `-o` offline:** Maven cannot reach remotes; if anything required is missing locally, the build fails.

Do not manually edit `_remote.repositories` or wipe cache randomly to trick Maven into accepting an artifact. Identify which repository must actually supply the artifact.

## 4. Order of remote repositories Maven considers

Per Apache Maven's **Setting up Multiple Repositories** guide, when fetching artifacts from remotes, Maven considers repository addresses in configuration precedence order (after processing the project model and active profiles):

1. **Effective settings**: configuration from global `settings.xml` and user `settings.xml`.
2. **Local effective build POM**: the `pom.xml` being built, parent POMs up the inheritance chain, then **Super POM**.
3. **Effective POMs along the dependency path** leading to the artifact being resolved.

Within each configuration source, **repositories in active profiles** are evaluated according to Maven's profile ordering rules. Configurations sharing an ID are merged/overridden under effective model rules, so do not simply assume Maven concatenates every XML list verbatim and queries them all.

**Before sending a download request to a repository, Maven applies mirror configuration**. Therefore, the logical configuration order and the actual HTTP(S) URLs called **can differ**.

Example:

```text
Effective repository candidate list:
  private-releases
  central

Mirrors in settings:
  mirrorOf="*" → corporate-group

Actual remote endpoint for both candidates:
  https://repo.example.invalid/repository/maven-group/
```

In this situation, editing `central`'s `<url>` in the POM while ignoring `mirrorOf="*"` may not change the URL Maven actually uses for downloads.

### 4.1. Super POM and Maven Central

If a project declares no extra repositories and no mirror overrides it, Maven uses the default repository from the **Super POM**, typically identified by ID `central` and the Maven Central URL. Yet an enterprise may configure a mirror routing all requests through an internal proxy.

**Do not conclude "Maven is connecting directly to Maven Central" merely because errors/logs mention repository ID `central`.** Check mirror selection and the actual URL. In modern Maven, HTTPS is the proper default; never reconfigure to insecure HTTP to work around TLS errors.

### 4.2. How do repositories in settings differ from repositories in a POM?

In a POM, a project might declare:

```xml
<repositories>
    <repository>
        <id>team-releases</id>
        <url>https://repo.example.invalid/repository/team-releases/</url>
    </repository>
</repositories>
```

This is an **illustrative POM snippet**, not a live address. In `settings.xml`, repositories can appear **inside a profile**:

```xml
<profiles>
    <profile>
        <id>internal-repositories</id>
        <repositories>
            <repository>
                <id>team-releases</id>
                <url>https://repo.example.invalid/repository/team-releases/</url>
            </repository>
        </repositories>
    </profile>
</profiles>
<activeProfiles>
    <activeProfile>internal-repositories</activeProfile>
</activeProfiles>
```

This is a **snippet inside `<settings>`**. An **inactive** profile can prevent a repository visible in the settings file from participating in resolution.

Maven uses **repository ID** to identify repositories in metadata/configuration; each ID should be managed consistently. If POM and settings share an ID, effective settings may override the POM's repository per Maven precedence rules. Inspect **effective settings/POM** instead of reading only raw XML sources.

### 4.3. Commands to inspect configuration sources

```bash
mvn help:active-profiles
mvn help:effective-settings
mvn help:effective-pom -Dverbose
```

- `help:active-profiles`: which profiles are currently active.
- `help:effective-settings`: merged Maven settings configuration, including mirrors, profiles, servers, and related repositories.
- `help:effective-pom -Dverbose`: effective POM, potentially adding source annotations for model sections depending on Help Plugin version.

**Security note:** effective settings and debug logs can expose sensitive configuration; plugins/versions may mask passwords differently. Never post raw output to tickets/public chats without redacting credentials/tokens/URLs containing auth details.

## 5. Mirrors: the most common source of surprises

Mirrors are configured **in settings**, not inside a library's POM:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>corporate-group</id>
            <url>https://repo.example.invalid/repository/maven-group/</url>
            <mirrorOf>*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
```

**This is only an illustrative sample settings file**: the `repo.example.invalid` domain does not work. If used verbatim, all requests redirect to the fake URL and real builds will fail. Replace it with an actual repository manager governed by your organization.

Meaning:

- `id`: ID of the actual **mirror endpoint**.
- `url`: where Maven sends requests after applying the mirror.
- `mirrorOf=*`: mirrors all eligible repository IDs.
- `mirrorOf=central`: mirrors only the repository with ID `central`.
- `mirrorOf=external:*`: catches repositories that are neither localhost nor file-based.
- `mirrorOf=*,!internal-staging`: catches all repositories except `internal-staging`.

**One** mirror is assigned to a repository during a resolution pass, not "if mirror A fails, try mirror B like two normal remotes". If you want to combine multiple sources, use a **repository manager group/proxy** properly configured upstream.

### 5.1. When multiple mirrors match

Maven searches for a **mirror whose `mirrorOf` exactly matches the repository ID** first. If there is no exact match, it selects the **first mirror** matching by wildcard/list rules, so **declaration order of mirrors in settings matters**.

Example:

```xml
<mirrors>
    <mirror>
        <id>all-proxy</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.invalid/repository/group/</url>
    </mirror>
    <mirror>
        <id>central-proxy</id>
        <mirrorOf>central</mirrorOf>
        <url>https://repo.example.invalid/repository/central-proxy/</url>
    </mirror>
</mirrors>
```

This is an illustrative settings snippet. For repository ID `central`, the exact-match mirror `central-proxy` takes precedence over wildcard `all-proxy` even though it appears afterward.

### 5.2. Credentials must match the actual endpoint ID

If Maven uses mirror `corporate-group` and that repository requires authentication, credentials in `settings.xml` usually must be configured under `<servers><server><id>corporate-group</id>`. Configuring only the server ID of the original repository may be insufficient once mirrored.

```xml
<servers>
    <server>
        <id>corporate-group</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_PASSWORD}</password>
    </server>
</servers>
```

This is a **settings snippet**; environment variables must actually be supplied by CI/terminal. Never commit plaintext tokens/passwords to POMs, scripts, or Git repositories. Distinguish 401 (unauthenticated/wrong credentials) from 403 (typically insufficient permissions/policy) together with server ID and token scopes.

### 5.3. Maven 3.8.1+ and the HTTP blocker

Maven 3.8.1+ distributions typically include default configuration blocking external (insecure) HTTP repositories, causing logs to mention `maven-default-http-blocker`/`Blocked mirror for repositories`. This is not proof the artifact does not exist. **Fix the repository URL to HTTPS or configure a secure proxy**; never disable TLS verification or the HTTP blocker just to get a build passing.

## 6. Dependency repositories, plugin repositories, and deploy targets are three distinct concepts

| Configuration | Used for | Do not confuse with |
| --- | --- | --- |
| `<repositories>` | Finding project dependencies and relevant metadata | Plugin repositories |
| `<pluginRepositories>` | Finding Maven build plugins and plugin metadata | Dependency repositories |
| `<distributionManagement>` | Specifying where to **upload/deploy** artifacts on publish | Where Maven automatically downloads dependencies |

Example of a project needing both dependencies from a private repo and an internal plugin:

```xml
<repositories>
    <repository>
        <id>company-libs</id>
        <url>https://repo.example.invalid/repository/maven-libs/</url>
    </repository>
</repositories>

<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.invalid/repository/maven-plugins/</url>
    </pluginRepository>
</pluginRepositories>
```

These are **two illustrative POM fragments**, meant to live inside a complete POM. On `PluginResolutionException` for compiler or another plugin, inspect `pluginRepositories`, mirrors, and plugin versions—not only `repositories`.

**`distributionManagement` does not add a dependency download repository.** A POM declaring a publish URL only tells Deploy Plugin where to publish; it does not make Maven search that URL during builds.

### "No plugin found for prefix ..." error

Besides resolving the plugin artifact, shorthand syntax `mvn myplugin:goal` can require **plugin prefix metadata** and plugin group configuration. For internally deployed plugins, check `pluginGroups` in settings, plugin repositories, and metadata, or invoke the goal with **full coordinates**:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

Writing out full `groupId:artifactId:version:goal` avoids **prefix lookup** errors, yet Maven still must resolve the plugin version and its plugin dependencies.

## 7. POM, JAR, and metadata: which files does Maven download?

Maven artifact coordinates are used to derive paths by convention. For example:

```text
GAV:
  groupId    = org.apache.commons
  artifactId = commons-lang3
  version    = 3.14.0

Repository relative path:
  org/apache/commons/commons-lang3/3.14.0/

Expected artifacts:
  commons-lang3-3.14.0.pom
  commons-lang3-3.14.0.jar
```

`.pom` describes the project and dependencies; `.jar` contains bytecode/resources. A `type=pom` dependency requires the POM artifact and does not necessarily have a corresponding JAR. If an artifact uses a `classifier` like `tests` or `sources`, Maven needs the file with that classifier; **a JAR without a classifier does not substitute for a missing classified artifact**.

### 7.1. What is metadata used for?

Files such as `maven-metadata.xml` help Maven or repository resolvers find version/snapshot information, timestamped snapshot builds, etc. For a fixed release version, Maven can usually build the direct path to the POM/JAR. For `1.2.0-SNAPSHOT`, however, remote metadata determines the concrete snapshot build.

Snapshots are normally published as timestamped artifacts on remote repos, conceptual example:

```text
1.2.0-SNAPSHOT/
  maven-metadata.xml
  sample-lib-1.2.0-20261015.091122-3.pom
  sample-lib-1.2.0-20261015.091122-3.jar
```

These are illustrative names only. Never hand-edit metadata believing Maven now has a new snapshot version. Use proper publishing workflows and inspect metadata on the repository manager.

### 7.2. Release and snapshot policies

Repositories can configure separate release, snapshot, and update policies. Example:

```xml
<repositories>
    <repository>
        <id>company-snapshots</id>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
    </repository>
</repositories>
```

This is an **explanatory POM snippet only**; the URL must be replaced. With this config, the repository allows only snapshots, not normal releases. If you declare `<version>2.0.0</version>` while enabling only a snapshot repo, Maven may fail to find it even though the server is up.

Common `updatePolicy` values: `always`, `daily` (usually the default), `interval:X` (minutes), `never`. They control when Maven re-checks metadata/artifacts per rules; **they do not guarantee the server has a new version** or bypass network/permission errors.

## 8. Negative cache: why does Maven report "previous attempt" even when the repo has the file?

When Maven previously tried downloading an artifact/metadata and received **not found**, Maven Resolver can record the failure state in the local repository, often via suffix files:

```text
commons-lang3-3.14.0.jar.lastUpdated
commons-lang3-3.14.0.pom.lastUpdated
maven-metadata-<repoId>.xml.lastUpdated
```

Exact metadata names and layout vary by artifact type and Resolver version. `.lastUpdated` markers can store request/error info and re-check timestamps. While the failure is cached, a later build may skip hitting the network until the update interval elapses or updates are forced.

Example message:

```text
... was not found in https://repo.example.invalid/... during a previous attempt.
This failure was cached in the local repository and resolution is not reattempted
until the update interval ... has elapsed or updates are forced
```

Distinguish at least two root causes:

1. **The artifact genuinely does not exist** (wrong coordinates/version/classifier or never published) — retrying any number of times will not create the artifact.
2. **A stale "not found" result** — the artifact was published after the previous attempt, yet Maven has not re-checked due to caching.

Per Maven Resolver documentation, Maven 3 caches *not found* failures in the local repository, whereas transfer/auth/timeout errors belong to a different class and are not by default handled identically to negative caching. Exact policy can vary by Maven/Resolver version.

### What does `-U` do?

```bash
mvn -U clean package
```

`-U` tells Maven to force checking for snapshot updates and missing releases per Maven CLI version behavior; it is often helpful right after you publish an artifact while Maven still holds a stale not-found cache.

**`-U` is not a magic wand:**

- It does not fix wrong GAV coordinates.
- It does not unlock expired tokens or 401/403 errors.
- It does not bypass TLS/certificates.
- It does not fix a mirror pointing to the wrong URL.
- It does not create an unpublished artifact.
- It does not replace a validly cached release JAR with different release content: **immutable releases must not be overwritten**.

If `-U` still fails, move on to repository IDs/URLs, policies, metadata, permissions, and logs instead of running `-U` repeatedly.

### `-o` and offline mode

```bash
mvn -o clean package
```

`-o` means **offline**: Maven will not use the network to download missing artifacts/plugins/metadata. If the local repo lacks required dependencies or plugins, failure in offline mode is expected. Do not diagnose "Maven Central is broken" from a command run with `-o`.

### Do not hastily delete all of `~/.m2/repository`

Wiping the entire local repository discards gigabytes of cache, wipes internal artifacts installed solely with `mvn install`, and forces every build to re-download. To test with a clean cache and isolate an error, prefer a **dedicated local repo for the test command** or target only the specific GAV through authorized workflows.

## 9. Java 17 hands-on: resolving a real dependency from Maven Central

This example uses a stable public artifact so you can inspect caching, POM/JAR, the dependency graph, and how Maven downloads files.

**Requirements:** JDK 17+, Maven 3.6.3+ (compatible with Compiler Plugin below), Internet access or a repository manager proxying Maven Central; if direct Internet is blocked, a valid mirror must be configured. The example uses `org.apache.commons:commons-lang3:3.14.0`.

### 9.1. Create the project

```text
repo-lookup-demo/
├── pom.xml
└── src/main/java/demo/App.java
```

File `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning</groupId>
    <artifactId>repo-lookup-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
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

No extra `<repositories>` declared: in standard Maven configuration, the Super POM supplies Maven Central; if your machine configures a corporate mirror, Maven will use that mirror endpoint.

File `src/main/java/demo/App.java`:

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Repo lookup OK: " +
                StringUtils.capitalize("artifact resolved"));
    }
}
```

### 9.2. Build and inspect the dependency tree

From `repo-lookup-demo/`:

```bash
mvn -version
mvn -B -ntp -U clean package
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

Option explanations:

- `-B`: batch mode, non-interactive.
- `-ntp`: suppresses transfer progress bars, keeping logs readable.
- `-U`: forces update checks per Maven rules, useful in a cache-observation exercise.
- `clean package`: cleans build outputs then compiles/packages; does not deploy artifacts.
- `dependency:tree`: inspects dependencies actually resolved in the project.

In the dependency tree, look for `org.apache.commons:commons-lang3:jar:3.14.0:compile`. Maven also resolves **build plugins** (compiler, jar, resources, etc.) to produce the JAR, so logs may show requests for many artifacts beyond the application's dependencies.

### 9.3. Run the application with the proper classpath

To avoid relying on `~/.m2` paths on individual machines, use Maven Dependency Plugin to copy dependencies to `target/dependency`:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
```

Then on Linux/macOS (Bash):

```bash
java -cp "target/classes:target/dependency/*" demo.App
```

On Windows PowerShell:

```powershell
java -cp "target\classes;target\dependency\*" demo.App
```

**Exact stdout from `App.main`:**

```text
Repo lookup OK: Artifact resolved
```

This proves Maven resolved `commons-lang3` and the JVM has `StringUtils` on the runtime classpath. The default app JAR is not a fat JAR; running `java -jar target/repo-lookup-demo-1.0.0.jar` without manifest/classpath setup causes a separate error unrelated to repositories.

### 9.4. Verify the artifact in the local repository

With the default local repository, you typically see:

```text
~/.m2/repository/org/apache/commons/commons-lang3/3.14.0/
  commons-lang3-3.14.0.pom
  commons-lang3-3.14.0.jar
```

You can inspect the JAR to confirm it holds real classes:

```bash
jar tf target/dependency/commons-lang3-3.14.0.jar
```

Look for entry `org/apache/commons/lang3/StringUtils.class`. This separates "an artifact JAR actually containing the API" from cases where a build downloaded only POM metadata without the expected bytecode.

### 9.5. Reproduce resolution with an isolated local repo (optional)

To separate stale cache issues from remote issues, create a **dedicated test local repository** instead of deleting `~/.m2/repository`. From `repo-lookup-demo/`:

```bash
mvn -B -ntp -U -Dmaven.repo.local=./sandbox-m2 clean package
```

`sandbox-m2` is a **relative** path; Maven uses it as the local repository for this invocation. Since it has no cache yet, resolution depends on the actual remote network/mirror, including build plugins. This directory is not standard Maven build output, so add `sandbox-m2/` to `.gitignore` in the test project and remove it per cleanup rules when no longer needed. Avoid this check on disk-constrained CI runners unless necessary.

**Interpreting results:**

- Old repo builds, isolated repo fails: remote/mirror/auth/network likely has an issue masked by the old cache.
- Isolated repo builds, old repo fails: investigate cache/origin tracking or artifact state inside the old local repo.
- Both fail identically: check GAV, mirrors, permissions, TLS, and the actual repository.

This is a diagnostic technique, not automatic proof the bug is 100% in the cache.

## 10. Ordered diagnostics: from easiest checks to deeper ones

### Step 1 — copy the exact failing artifact coordinates

Logs might say:

```text
Failed to read artifact descriptor for
dev.company:private-client:jar:2.5.0
```

This hints that the dependency's POM/artifact descriptor/parent has an issue, **not necessarily only a missing main JAR**.

Verify:

- Is `groupId` right (e.g., `com.acme` vs. `org.acme`)?
- Is there a typo or rename in `artifactId`?
- Has `version` actually been released?
- Did `-SNAPSHOT` mistakenly hit a release repository?
- `type=pom` or `jar`? Is there a `tests`/`sources` classifier?
- Is an unresolved property like `${revision}`, profile, or BOM managing the version?
- Did the error come from a project dependency, Maven plugin, parent POM, or imported BOM?

**Test a specific artifact** with Dependency Plugin when plugins can resolve:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get -Dartifact=org.apache.commons:commons-lang3:3.14.0 -Dtransitive=false
```

`-Dtransitive=false` requests only the target artifact rather than testing the application's entire dependency graph. For parent/BOM POMs, specify type `pom` in the artifact coordinate (per plugin docs). If this goal fails because **Maven Dependency Plugin itself cannot download**, fix `pluginRepositories` first.

### Step 2 — verify the exact project and profiles

```bash
mvn -version
mvn help:active-profiles
mvn help:effective-settings
mvn help:effective-pom -Dverbose
```

When standing at a multi-module repository root, pass `mvn -f path/to/pom.xml ...` to inspect the **right** effective POM. In particular, a settings profile might be active only on CI and not in a local IDE; the two environments then see two different repository lists.

Verify which `user.home` and `settings.xml` Maven is using. Inside containers/CI, `HOME`, working directory, Maven Wrapper, and `-s /path/to/settings.xml` can differ from a laptop.

### Step 3 — inspect mirrors before blaming POM repositories

If effective settings have `<mirrors>`, determine the **final ID/URL** requests are routed to. A `*` mirror can capture both `central` and private repositories; if that mirror lacks the needed upstream proxy, both public and private artifacts can return 404.

Do not pile `<repository>` entries into the POM when requests are already captured by a catch-all mirror. Fix the **repository manager group/mirror configuration** through proper channels, or define an intentional `mirrorOf` exclusion.

### Step 4 — inspect release/snapshot policies and permissions

A release artifact `2.0.0` is not expected in a snapshot-only repo; `2.0.1-SNAPSHOT` needs an appropriate snapshot repository/metadata.

If a repository requires auth, verify the server ID matches the **post-mirror** endpoint, the token is not expired, and read scopes cover the artifact. Never print tokens into logs "for quick debugging".

### Step 5 — distinguish HTTP statuses and network issues

| Sign in logs | Typical situation | Next step |
| --- | --- | --- |
| `Could not find artifact` / HTTP 404 | Wrong coordinates, unreleased version, wrong repo path/policy | Open repository manager to check exact GAV/type/classifier and metadata |
| `previous attempt ... cached` | Negative cache from prior lookup | Run `-U` once, then inspect root cause |
| HTTP 401 | Missing/wrong credentials or expired token | Check `settings.xml` server ID and secret scope |
| HTTP 403 | Permission/policy denial; sometimes repo hides 404 | Check read permissions/namespace/proxy config |
| `Unknown host`/DNS | DNS, proxy, VPN, or typo in URL | Check resolver and network of the execution environment |
| `Connection timed out/refused` | Endpoint unreachable or service not listening | Check routing/firewall/proxy/endpoint |
| `PKIX path building failed` | JVM does not trust CA/certificate chain (often corporate proxy) | Fix truststore/CA properly; never disable TLS validation |
| `Blocked mirror for repositories` | External HTTP blocked by Maven policy | Switch to HTTPS or valid HTTPS mirror |
| `Checksum validation failed` | Corrupted download, wrong remote checksum/proxy | Check repository integrity, proxy/cache, and artifact source |
| `PluginResolutionException` | Plugin or plugin dependency failed to download | Check `pluginRepositories`, mirrors, and plugin version |
| `Non-resolvable parent POM` | Wrong parent `relativePath` or remote missing POM | Check parent GAV, `relativePath`/repositories |

Depending on the repository manager, a 403 may be returned intentionally to avoid leaking artifact existence; do not treat HTTP status mappings as uniform across all vendors.

### Step 6 — enable just enough diagnostic logging while protecting sensitive info

```bash
mvn -B -ntp -e clean package
```

`-e` gives cleaner stack traces when analyzing errors. When Resolver details are truly needed:

```bash
mvn -B -ntp -X clean package
```

**`-X` can print extensive details**, including URLs, paths, system properties, configuration, and data that should not be shared publicly. Use only in authorized environments, avoid shell `set -x` around secrets, and always redact sensitive data before sharing logs.

In logs, search for phrases:

```text
Using mirror ...
Downloading from ...
Downloaded from ...
Could not transfer artifact ...
Could not find artifact ...
Resolution is not reattempted ...
```

The goal is not reading every log line, but correlating **artifact GAV + repository ID + URL + outcome**.

### Step 7 — controlled retry

If a previously missing artifact was just published:

```bash
mvn -B -ntp -U clean verify
```

To test offline cache completeness (meaningful only after dependencies/plugins have been downloaded):

```bash
mvn -B -ntp -o verify
```

To isolate the local cache, use `-Dmaven.repo.local=...` as in the practice section. Do not overuse `-U` or wipe the entire local repository for every failure.

## 11. Case: "the main artifact is in the repo, yet dependency resolution still fails"

A library may publish:

```text
private-client-2.5.0.jar
private-client-2.5.0.pom
```

Yet that POM declares a dependency:

```xml
<dependencies>
    <dependency>
        <groupId>dev.company</groupId>
        <artifactId>internal-core</artifactId>
        <version>4.0.0</version>
    </dependency>
</dependencies>
```

If `internal-core:4.0.0` does not exist in any effective remote repo, **the consumer still cannot resolve the full dependency graph** even though `private-client:2.5.0` has a valid JAR and POM.

Similarly:

- The parent POM of `private-client` was not published.
- A BOM imported by the library cannot resolve.
- A dependency with a special classifier was not published.
- A transitive dependency resides in a repository the consumer has not configured or cannot access.
- The artifact model uses properties/profiles yielding a different final version than expected.

Read **the first "Caused by" chain naming the actually missing artifact**, rather than stopping at the direct artifact seen in your POM. `mvn dependency:tree` inspects the graph if the project resolves far enough; when model building fails earlier, inspect the artifact's POM and parent/BOM in the repository manager.

## 12. CI, Docker, and Maven Wrapper: same POM, different results

Common causes of divergence:

- Docker image runs as a different user, so `~/.m2/settings.xml` and local repo differ.
- Runner was not passed `-s` or secret environment variables for Maven.
- CI activates a profile via `-Pci`, while the laptop does not.
- Internal mirrors are reachable only via VPN/proxy.
- Maven Wrapper pins the repo's Maven version, while global `mvn` on a runner is a different version.
- A job caches `~/.m2/repository` from another branch/environment with different repository origin/tracking.
- Snapshot metadata and `updatePolicy` cause CI to check a different snapshot.
- Newer Maven blocks insecure HTTP repositories while older Maven did not.

Safe environment comparison steps:

```bash
mvn -version
mvn help:active-profiles
mvn help:effective-pom -Dverbose
```

For settings, run `mvn help:effective-settings` in an authorized environment and treat logs as potentially sensitive. Never attach settings files containing secrets as CI artifacts.

When caching local repos across runners, prefer isolated caches by project/policy and a reliable repository manager; never blindly share one `.m2` directory concurrently writable by multiple processes. Maven Resolver has its own local repository locking; shared filesystems are not guaranteed safe just because Maven ran normally once.

### Publishing a new artifact and checking the path

When a team just deployed `dev.company:private-client:2.5.0`, verify:

1. Was the artifact completely published to the **right repository type** (release/snapshot)?
2. Do group/artifact/version match including case and classifier?
3. Does the repository manager group used by CI **include** the hosted repository where it was published?
4. Does CI's mirror point to that right group/proxy?
5. Has the artifact-read token been granted access permissions?
6. Is Maven holding a negative cache from before publication? Try `-U`.
7. Can the artifact's parents/BOMs/transitives resolve from the same context?

If the repo manager group excludes the hosted repo, **Maven Central cannot answer for an unpublished internal artifact either**. Fix repository routing rather than randomly changing dependency versions.

## 13. Decision table: picking the right action

| If you see... | Do this first | Avoid doing |
| --- | --- | --- |
| `Could not find artifact G:A:V` | Verify GAV/type/classifier and which repo actually holds the artifact | Wiping all of `.m2` |
| `... cached in local repository` | Verify the artifact is published, try `-U` | Retrying infinitely without checking the repo |
| URL differs from POM | Check effective settings and `mirrorOf` | Adding duplicate repos to POM |
| Plugin fails to resolve | Check plugin repos and plugin version | Editing only `repositories` |
| Parent POM fails to resolve | Check `relativePath`/parent GAV/repositories | Removing parent recklessly |
| Snapshot does not update | Check snapshot repo, metadata, `updatePolicy` | Overwriting immutable releases |
| 401/403 | Check `servers.server.id` after mirror, secrets, and scopes | Printing tokens to logs |
| TLS/PKIX | Fix CA, truststore, proxy/TLS endpoint | Disabling SSL verification |
| CI fails, local passes | Compare settings/profiles/Maven version/cache/mirrors | Assuming the POM differs |
| GAV right yet class missing | Check JAR/classifier, transitive graph, runtime classpath | Immediately blaming Maven Central |

## 14. Self-check questions

**Question 1.** The project declared an internal repo in the POM, yet Maven always reports downloading from `corporate-group`. Why?

**Answer:** `settings.xml` likely has a mirror with `mirrorOf=*` or a matching pattern; mirrors apply before download requests. Check effective settings and `Using mirror` logs.

**Question 2.** The JAR is already in the local repo, yet Maven still tries to download it again. Is this always a bug?

**Answer:** No. The local repository tracks artifact origins, metadata, and resolution state; a physical file being present does not guarantee it is valid for the current repository context.

**Question 3.** An internal library has version `2.1.0-SNAPSHOT`, yet only a release repository is declared. Does this make sense?

**Answer:** No if that repository disables snapshots and no other snapshot source exists. Declare an appropriate source, and check profiles/mirrors/metadata and permissions.

**Question 4.** Can `-U` fix a 401 error?

**Answer:** No. `-U` forces eligible update checks; 401 requires fixing credentials/auth and server IDs.

**Question 5.** Maven reports `PluginResolutionException`; is adding only a dependency repository enough?

**Answer:** Not necessarily. Maven plugins normally resolve from plugin repositories; verify `pluginRepositories`, mirrors, versions, and plugin metadata.

**Question 6.** If `mvn dependency:get ... -Dtransitive=false` succeeds, does that prove `mvn verify` will succeed?

**Answer:** No. It checks only the requested resolution target and the plugin needed to run that command; a full build still needs parents, dependencies, plugins, tests, and more configuration.

## 15. Incident checklist

- [ ] Identified exact **GAV/type/classifier** of the missing artifact.
- [ ] Distinguished project dependency, parent, imported BOM, or Maven plugin.
- [ ] Confirmed the physical repo contains POM/JAR/metadata at the exact path, right release/snapshot type.
- [ ] Checked the local repository **and** origin/cached resolution info, not only the `.jar` file.
- [ ] Inspected active profiles, effective settings, and effective POM of the **right project/module**.
- [ ] Accounted for remote repository order and mirrors applied before requests.
- [ ] Checked `repositories` or `pluginRepositories` matching the artifact type.
- [ ] Checked post-mirror server ID, credentials, DNS/proxy/TLS, and access permissions.
- [ ] Distinguished negative cache from an actually nonexistent artifact.
- [ ] Used `-U` only to re-check when appropriate; did not wipe the entire local repo without cause.
- [ ] If the error is transitive, traced parent/BOM/dependency descriptors.
- [ ] Compared Maven versions, settings, profiles, and caches between local and CI.
- [ ] Kept diagnostic logs safe, without printing secrets.

**Conclusion:** Maven does not simply "read repository URLs written in the POM sequentially". It combines **local repository + effective settings + effective POM/parent/Super POM + repository profiles**, applies **mirrors** before remote access, and uses **metadata/caches** by artifact type, version, and update policy. When an artifact is not found, trace from **coordinates → actual URL → HTTP/metadata status → local cache**, then verify with a controlled command. That fixes the root cause without destroying caches or tying builds to one personal machine configuration.

## Official documentation

- [Apache Maven — Setting up Multiple Repositories (Repository Order)](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven Resolver — Local Repository and Error Caching](https://maven.apache.org/resolver/local-repository.html)
- [Apache Maven Dependency Plugin — dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
