# Configuring Resolvers, Repositories, and Cache with `ivysettings.xml`

Apache Ant can invoke Apache Ivy to resolve Java dependencies. Ivy needs to know where to fetch metadata and JAR files, which sources to try first, how to authenticate against private repositories, and where to store downloaded artifacts. These rules are configured in the `ivysettings.xml` file.

`ivysettings.xml` describes **how to locate and fetch dependencies**. The list of libraries required by a module is typically declared in `ivy.xml`. The two files have distinct roles: one describes the project's dependencies; the other describes the resolvers, repositories, and cache used to obtain those dependencies.

## 1. Distinguishing `ivy.xml` and `ivysettings.xml`

A project can use the following layout:

```text
inventory-app/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── src/
│   └── main/java/
└── build/
```

| File | Responsibility |
|---|---|
| `ivy.xml` | Declares the current module, its configurations, and required dependencies |
| `ivysettings.xml` | Declares resolvers, repositories, search order, cache, and private source access details |
| `build.xml` | Calls Ivy tasks such as `settings`, `resolve`, `cachepath`, or `retrieve`, then uses the results in other Ant tasks |

Example `ivy.xml` declaring that the application needs JSON and logging libraries:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivy-module version="2.0">
    <info organisation="com.example" module="inventory-app"/>

    <configurations>
        <conf name="compile" description="Dependencies needed to compile"/>
        <conf name="runtime" extends="compile" description="Runtime dependencies"/>
        <conf name="test" extends="runtime" description="Test dependencies"/>
    </configurations>

    <dependencies>
        <dependency org="com.fasterxml.jackson.core"
                    name="jackson-databind"
                    rev="2.17.2"
                    conf="compile->default"/>
        <dependency org="org.slf4j"
                    name="slf4j-api"
                    rev="2.0.16"
                    conf="runtime->default"/>
    </dependencies>
</ivy-module>
```

This file specifies the exact dependencies and versions required by the module. Ivy uses the resolver configuration in `ivysettings.xml` to locate the corresponding metadata and artifacts.

## 2. Key Concepts in `ivysettings.xml`

| Component | Role |
|---|---|
| Settings | Selects the default resolver and global options |
| Resolver | Rules for locating metadata and artifacts for a dependency |
| Repository | Storage holding metadata and binaries, such as a Maven repository or internal directory |
| Resolver chain | Tries multiple resolvers in the declared order |
| Cache | Stores metadata, resolution results, and downloaded artifacts locally or in a configured cache area |
| Credentials | Supplies authentication details when accessing repositories requiring login |
| Module routing | Selects a dedicated resolver for a specific organization or module |

A repository is where dependencies reside; a resolver is the mechanism Ivy uses to access and locate dependencies from that source. The cache is a local storage area that avoids unnecessary re-downloads in subsequent builds.

## 3. Minimal Settings File Using a Maven Repository

Ivy includes the `ibiblio` resolver to access Maven-compatible repositories. The example below uses Maven Central:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivysettings>
    <settings defaultResolver="central"/>

    <resolvers>
        <ibiblio name="central"
                 m2compatible="true"
                 root="https://repo.maven.apache.org/maven2/"/>
    </resolvers>

    <caches defaultCacheDir="${user.home}/.ivy2/cache"/>
</ivysettings>
```

Explanation:

- `<settings defaultResolver="central"/>` selects the resolver named `central` as the default resolver.
- `<resolvers>` holds the resolvers defined in the settings.
- `<ibiblio>` accesses a repository using Maven structure.
- `m2compatible="true"` instructs Ivy to use Maven path conventions, mapping group/artifact/version according to Maven repository layout.
- `root` is the repository's base URL.
- `<caches>` sets the default cache directory.

If no default resolver is specified, Ivy may fall back to an internal default resolver depending on configuration. For projects requiring strict control over download sources, declare `defaultResolver` explicitly so readers know where dependencies are resolved from.

## 4. Resolver for an Internal Maven Repository

Enterprises often maintain private repositories to host internal artifacts or proxy external repositories. You can declare another `ibiblio` resolver instead of Maven Central:

```xml
<ivysettings>
    <settings defaultResolver="company-repo"/>

    <resolvers>
        <ibiblio name="company-repo"
                 m2compatible="true"
                 root="https://artifacts.example.com/repository/maven-public/"/>
    </resolvers>

    <caches defaultCacheDir="${user.home}/.ivy2/cache"/>
</ivysettings>
```

Replace the example URL with the repository endpoint provided by your administrator. The endpoint may be a hosted, proxy, or group repository depending on your organization's artifact manager.

When using an internal repository, clarify:

- Whether the repository hosts internal artifacts, third-party artifacts, or both.
- Whether authentication is required.
- Whether the repository proxies Maven Central.
- Whether any policies block specific versions, artifacts, or licenses.
- Which endpoints are used for development versus official build environments.

Avoid configuring builds to depend on a personal repository or an endpoint reachable only from one developer's machine.

## 5. Resolver for a Filesystem Directory

In addition to HTTP repositories, Ivy can locate dependencies in a local directory or shared storage via the `filesystem` resolver:

```xml
<ivysettings>
    <settings defaultResolver="local-first"/>

    <resolvers>
        <filesystem name="local-libraries">
            <ivy pattern="${user.home}/.ivy2/local/[organisation]/[module]/[revision]/ivy.xml"/>
            <artifact pattern="${user.home}/.ivy2/local/[organisation]/[module]/[revision]/[artifact]-[revision].[ext]"/>
        </filesystem>

        <ibiblio name="central"
                 m2compatible="true"
                 root="https://repo.maven.apache.org/maven2/"/>

        <chain name="local-first" returnFirst="true">
            <resolver ref="local-libraries"/>
            <resolver ref="central"/>
        </chain>
    </resolvers>

    <caches defaultCacheDir="${user.home}/.ivy2/cache"/>
</ivysettings>
```

The `filesystem` resolver uses patterns to determine where to look for Ivy metadata and artifacts. Pattern tokens have the following meanings:

| Token | Meaning |
|---|---|
| `[organisation]` | Organization or group of the module |
| `[module]` | Module/artifact name |
| `[revision]` | Requested version |
| `[artifact]` | Specific artifact name |
| `[type]` | Artifact type according to Ivy metadata |
| `[ext]` | File extension, e.g. `jar` or `pom` |

Patterns must match the actual repository layout. If an internal repository does not store Ivy-format metadata, choose a resolver matching its layout or use a Maven-compatible repository.

## 6. Combining Multiple Sources with a Resolver Chain

A resolver chain lets Ivy try multiple sources in order. This is useful when a project has internal artifacts in a private repository and third-party libraries in Maven Central.

```xml
<ivysettings>
    <settings defaultResolver="main-chain"/>

    <resolvers>
        <chain name="main-chain" returnFirst="true">
            <ibiblio name="company"
                     m2compatible="true"
                     root="https://artifacts.example.com/repository/maven-public/"/>
            <ibiblio name="central"
                     m2compatible="true"
                     root="https://repo.maven.apache.org/maven2/"/>
        </chain>
    </resolvers>

    <caches defaultCacheDir="${user.home}/.ivy2/cache"/>
</ivysettings>
```

With `returnFirst="true"`, the chain stops as soon as the first resolver finds a matching dependency. If the first resolver does not contain the requested module, Ivy tries the next resolver.

Resolver order matters. If the internal repository is the authoritative source for company artifacts, place it ahead of public sources. Avoid letting an artifact with the same coordinates be fetched from an untrusted source before Ivy checks the internal source.

A resolver chain configures multiple sources, but it does not arbitrarily enforce version precedence across sources on its own. Outcomes also depend on requested revisions, metadata, and resolver strategy.

## 7. Selecting a Resolver per Module

Some projects need different resolvers for different groups of modules. For instance, internal modules must come from a company repository while third-party dependencies come from Maven Central.

Ivy supports the `<modules>` element to route by organization or module name:

```xml
<ivysettings>
    <settings defaultResolver="central"/>

    <resolvers>
        <ibiblio name="company"
                 m2compatible="true"
                 root="https://artifacts.example.com/repository/internal/"/>
        <ibiblio name="central"
                 m2compatible="true"
                 root="https://repo.maven.apache.org/maven2/"/>
    </resolvers>

    <modules>
        <module organisation="com.example.internal.*" resolver="company"/>
    </modules>

    <caches defaultCacheDir="${user.home}/.ivy2/cache"/>
</ivysettings>
```

In this example, modules whose organization matches `com.example.internal.*` are routed to the `company` resolver; remaining modules use the default `central` resolver.

Routing rules should be based on stable organizational namespaces. Avoid overly broad patterns that misroute third-party libraries to internal repositories or vice versa.

## 8. Understanding Ivy's Cache Structure

The cache is a local storage area where Ivy keeps resolved metadata and downloaded artifacts. When a dependency is requested in a subsequent build, Ivy can reuse cached data instead of re-downloading everything.

You can configure the default cache directory:

```xml
<ivysettings>
    <settings defaultResolver="central"/>
    <resolvers>
        <ibiblio name="central"
                 m2compatible="true"
                 root="https://repo.maven.apache.org/maven2/"/>
    </resolvers>
    <caches defaultCacheDir="${user.home}/.ivy2/cache"/>
</ivysettings>
```

Here `${user.home}` is the home directory of the user running Ant/Ivy. On different machines, the actual path may vary.

Do not confuse the cache with a repository:

| Component | Location | Role |
|---|---|---|
| Remote repository | Maven or Ivy server | Authoritative distribution source for metadata and artifacts |
| Filesystem repository | Directory managed by project or organization | Artifact source on disk |
| Ivy cache | Local directory on the build machine | Stores resolution results and downloaded artifacts |
| Project `lib/` | Project directory if using `retrieve` | Dependencies fetched according to a pattern for other tasks to use |

The cache should generally not be committed to Git. The cache contains data reproducible from repositories and may hold machine-specific state. Instead, commit `ivy.xml`, `ivysettings.xml`, and required configuration so every machine resolves the same dependencies.

## 9. Controlling the Cache and Dependency Updates

Ivy caches data to reduce repository access time. When dependencies are pinned to fixed revisions, subsequent resolves can usually reuse cached metadata and artifacts. When dynamic revisions such as `latest.integration` or `1.+` are used, Ivy must check fresh metadata to identify matching versions; this makes build results dependent on repository state and execution time.

For builds requiring reproducibility, prefer explicit revisions in `ivy.xml` and control when cache updates happen. Example:

```xml
<dependency org="org.slf4j"
            name="slf4j-api"
            rev="2.0.16"
            conf="compile->default"/>
```

When checking for newer versions is needed, treat it as an intentional dependency-update activity and record the selected revision in `ivy.xml`. Do not use dynamic revisions in release builds when the project requires stable outputs.

Ivy provides a `refresh` option on the resolve task to request re-checking dependency metadata. Example:

```xml
<ivy:resolve refresh="true"/>
```

`refresh` is helpful when a repository has just been updated or when re-evaluating dynamic revisions. It is not a command to wipe the entire cache. Cache deletion should be a targeted troubleshooting action, since wiping the entire cache forces the next build to re-download many dependencies and increases load on repositories.

## 10. Resolver for Custom URL Repositories

If a repository does not follow standard Maven or Ivy layouts, you can use a `url` resolver with explicit patterns:

```xml
<ivysettings>
    <settings defaultResolver="vendor-url"/>

    <resolvers>
        <url name="vendor-url">
            <ivy pattern="https://downloads.example.com/ivy/[organisation]/[module]/[revision]/ivy.xml"/>
            <artifact pattern="https://downloads.example.com/artifacts/[organisation]/[module]/[revision]/[artifact]-[revision].[ext]"/>
        </url>
    </resolvers>

    <caches defaultCacheDir="${user.home}/.ivy2/cache"/>
</ivysettings>
```

The `url` resolver lets you describe metadata and artifact locations using patterns. This fits vendors or organizations with custom storage layouts. Patterns must reflect the exact URL structure; otherwise, Ivy will fail to find files even when the repository is reachable.

If a source provides only artifacts without corresponding Ivy metadata, select a resolver and metadata configuration suited to the repository format. Do not assume any HTTP server hosting JARs automatically behaves like a Maven repository.

## 11. Authenticated Private Repositories

Internal repositories may require a username and password. Ivy supports declaring credentials in settings:

```xml
<ivysettings>
    <settings defaultResolver="company"/>

    <credentials host="artifacts.example.com"
                 realm="Company Artifact Repository"
                 username="${repo.user}"
                 passwd="${repo.password}"/>

    <resolvers>
        <ibiblio name="company"
                 m2compatible="true"
                 root="https://artifacts.example.com/repository/maven-public/"/>
    </resolvers>

    <caches defaultCacheDir="${user.home}/.ivy2/cache"/>
</ivysettings>
```

`host` must match the repository host; `realm` must match the realm requested by the server if applicable. `repo.user` and `repo.password` are placeholders only: supply them from your build environment's secret configuration mechanism or an uncommitted private file.

Never write real passwords into an `ivysettings.xml` stored in a repository. Avoid printing credentials to logs or passing them in command arguments that might be saved in shell history. On CI, use secret variables or the platform's secret store to inject credentials into the build process.

## 12. Integrating `ivysettings.xml` with Ant

To use Ivy tasks, the Ivy JAR must be on Ant's classpath. You can place the appropriate JAR into Ant's `lib` directory or launch Ant with `-lib` pointing to the Ivy JAR location. The Ivy version must be compatible with the Ant and JDK versions of your build environment.

A buildfile can declare Ivy's Antlib namespace:

```xml
<project name="ivy-ant-demo"
         default="resolve"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <target name="resolve">
        <ivy:settings file="ivysettings.xml"/>
        <ivy:resolve file="ivy.xml"/>
        <ivy:retrieve pattern="lib/[artifact]-[revision].[ext]"/>
    </target>

</project>
```

In this example:

- `<ivy:settings>` loads resolvers and cache settings from `ivysettings.xml`.
- `<ivy:resolve>` reads `ivy.xml`, looks up dependencies, and resolves versions.
- `<ivy:retrieve>` copies resolved artifacts into the project directory according to the pattern.

The pattern `lib/[artifact]-[revision].[ext]` builds filenames with artifact name and revision. If the project wants a Maven-like layout, use a pattern containing `[organisation]`, `[module]`, and `[revision]` to prevent name collisions across organizations.

## 13. Using cachepath to Create a Classpath for `javac`

Retrieving JARs into a `lib` directory is not always required. The `<ivy:cachepath>` task can create an Ant Path pointing directly to artifacts inside the cache:

```xml
<project name="ivy-compile-demo"
         default="compile"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>

    <target name="resolve-dependencies">
        <ivy:settings file="ivysettings.xml"/>
        <ivy:resolve file="ivy.xml" conf="compile"/>
        <ivy:cachepath pathid="compile.classpath" conf="compile"/>
    </target>

    <target name="compile" depends="resolve-dependencies">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>

</project>
```

`ivy:cachepath` creates a Path with an `id` that the `javac` task references. Setting `conf="compile"` instructs Ivy to pull dependencies belonging to the `compile` configuration declared in `ivy.xml`.

To run the application, a separate path can be created from the runtime configuration:

```xml
<target name="run" depends="compile">
    <ivy:cachepath pathid="runtime.classpath" conf="runtime"/>
    <java classname="com.example.Main" fork="true" failonerror="true">
        <classpath>
            <pathelement location="build/classes"/>
            <path refid="runtime.classpath"/>
        </classpath>
    </java>
</target>
```

If a project has different dependencies for compile and runtime, declare configurations in `ivy.xml` and construct the corresponding paths for each task.

## 14. Selecting Settings Files per Environment

An organization may maintain different repositories for development, testing, and release builds. Multiple settings files can be kept:

```text
config/
├── ivysettings-dev.xml
├── ivysettings-ci.xml
└── ivysettings-release.xml
```

Each file can define a resolver chain and cache suited to its environment. The buildfile accepts the settings path via a property:

```xml
<project name="environment-aware-build"
         default="resolve"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="ivy.settings.file" location="config/ivysettings-dev.xml"/>

    <target name="resolve">
        <ivy:settings file="${ivy.settings.file}"/>
        <ivy:resolve file="ivy.xml"/>
    </target>

</project>
```

You can pass a different settings file when running Ant via a command-line property, provided the buildfile does not set that property to an immutable value earlier:

```sh
ant -Divy.settings.file=config/ivysettings-ci.xml resolve
```

Ant properties passed with `-D` are set before the buildfile assigns defaults, so `<property>` in the buildfile does not overwrite the supplied value. Ensure each settings file uses the right repositories and credentials for its corresponding environment.

## 15. How to Inspect Resolver and Cache Configuration

When a dependency cannot be found, check in sequence:

1. Whether the buildfile loads the intended `ivysettings.xml`.
2. Whether `defaultResolver` points to a declared resolver.
3. Whether the resolver has the correct root URL or filesystem pattern.
4. Whether the repository contains metadata and artifacts for the exact coordinates and revision.
5. Whether the dependency is routed to a different resolver via `<modules>`.
6. Whether credentials match the host/realm and have access permissions.
7. Whether the cache holds stale metadata or inconsistent state.

You can enable verbose Ant/Ivy logging to see which resolvers were queried and where Ivy searched. Example:

```sh
ant -verbose resolve
```

If you suspect cached metadata is stale, use `refresh="true"` on `ivy:resolve` to force re-checking. Only delete specific cache directories after confirming the problem and understanding that Ivy will have to re-download the affected artifacts.

## 16. Common Issues and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Ivy reports no default resolver | `defaultResolver` does not match a resolver name or no resolver is declared | Check the name in `<settings>` and `<resolvers>` |
| Dependency not found in Maven repository | Wrong group/module/revision or wrong resolver root/layout | Check coordinates in `ivy.xml`, root URL, and `m2compatible` |
| Internal repository is not tried | Resolver omitted from chain or module routing points elsewhere | Check chain, resolver order, and `<modules>` |
| JAR downloaded but metadata not found | Repository layout or pattern does not match metadata path | Check repository structure and `[organisation]`, `[module]`, `[revision]` patterns |
| HTTP 401 or 403 | Missing credentials, wrong host/realm, or insufficient account permissions | Supply credentials from a secret store and verify access permissions |
| Resolves on one machine, fails on another | Relies on local cache or repository reachable only on one network | Check resolver settings and provide a stable shared repository |
| Repository changed yet Ivy uses stale info | Cached metadata not refreshed or dynamic revision used | Use targeted refresh and inspect relevant cache entries |
| Two dependency versions appear unexpectedly | Dynamic revision, conflict, or metadata across multiple resolvers | Pin revisions, inspect resolve logs, and check conflict strategy |
| Ant reports `ivy:` task unrecognized | Ivy JAR missing from Ant classpath or namespace undeclared | Install/configure Ivy JAR, verify version and `xmlns:ivy` |
| `javac` task does not receive resolved dependencies | Wrong Path ID or wrong resolved configuration | Check `pathid`, `conf`, and target order `resolve` before `compile` |

## 17. `ivysettings.xml` Configuration Checklist

- [ ] `ivy.xml` declares required dependencies and revisions.
- [ ] `ivysettings.xml` has `<settings>` and a valid `defaultResolver`.
- [ ] Resolvers are declared with the right type and repository root/layout.
- [ ] Resolver chains order internal and external artifact sources appropriately.
- [ ] Module routing applies only to the intended organizations/modules.
- [ ] Cache directory is configured appropriately for the build environment.
- [ ] Credentials are never hardcoded directly in committed files.
- [ ] Ivy JAR and Ant task namespace are configured properly.
- [ ] `ivy:resolve` runs before `ivy:cachepath` or `ivy:retrieve`.
- [ ] Compile/runtime configurations are mapped to the corresponding tasks.
- [ ] Dependency versions are pinned when builds must be reproducible.
- [ ] Logs have been inspected when a resolver fails to locate an artifact.

`ivysettings.xml` separates dependency access policies from the module's dependency list. When resolvers, repositories, search order, and caching are configured clearly, Ant can use Ivy to resolve and deliver libraries consistently across compilation, testing, and application execution.