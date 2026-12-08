# Managing Library Caches and Avoiding Re-Downloading Dependencies in Apache Ant

## 1. The Performance Problem: Why Ant Builds Often Re-Download the Same Libraries

In a Java project using **Apache Ant**, `build.xml` defines how compilation, testing, packaging, and deployment work. Ant is primarily a **task** orchestrator; Ant itself has no built-in Maven/Gradle-style dependency management model. Consequently, if a project fetches libraries using `<get>`, copies JARs manually, or invokes external tools, the build author must decide when to contact repositories and how to reuse downloaded copies.

Imagine a project requiring `commons-lang3-3.14.0.jar`. If every `ant compile` run downloads the file from the Internet, total build time becomes tied to network throughput and repository availability, even when the JAR has not changed. On CI runners starting fresh for every job, failing to persist caches across jobs repeats this penalty constantly.

Effective cache management aims at more than reducing download counts. A sound design needs to:

- **Locate already-downloaded libraries:** reuse existing artifacts matching the exact coordinates and version.
- **Resolve dependencies accurately:** track transitive dependencies whenever libraries declare them.
- **Separate caches from build outputs:** cleaning `build/` must not wipe the shared dependency store.
- **Establish refresh rules:** know when to query repositories or evict corrupted artifacts.
- **Support both developer workstations and CI:** place caches in explicit locations with clear save/restore behavior, without relying on unmanaged machine state.
- **Preserve correctness:** never trade integrity, version accuracy, or build reproducibility for speed.

In Ant, a standard solution is using **Apache Ivy** to resolve and cache dependencies. For small projects with only a few JARs and no transitive dependencies, `<get>` paired with file checks may suffice; the two approaches carry different scopes of responsibility.

## 2. Distinguishing Different Kinds of "Cache" in an Ant Workflow

Even though all store JARs or artifacts, their roles differ:

| Location or mechanism | What does it hold? | When is it used? | Should `clean` delete it? |
|---|---|---|---|
| **Ivy dependency cache** | Dependency resolution metadata and downloaded artifacts | Reused across multiple resolves, potentially across projects | No, if kept as a shared cache outside the build directory |
| **`build/lib` directory** | Copies of JARs prepared by `ivy:retrieve` for packaging or runtime | Assembled output files for a specific build | Yes, can be deleted and repopulated from cache |
| **`build/classes` directory** | Compiled `.class` files | Avoids recompilation when sources are unchanged | Yes; `clean` typically deletes it |
| **CI cache** | Archived Ivy cache persisted across jobs or runs | Bootstraps fresh CI runners faster | Governed by CI cache key and retention policies |
| **Internal repository / mirror** | Artifact copies served on a network close to CI | Cuts latency and public Internet exposure | Managed independently of `clean` |

**The Ivy cache is not the destination directory for `<javac>`.** Ivy fetches the right JARs; Ant still controls compilation and generated class files. A build with a fully populated dependency cache may still need to recompile if `build/classes` is deleted.

### 2.1. Dependency Coordinates and Downloaded Artifacts

A dependency is typically identified by organization/group, module name, revision/version, and sometimes artifact type or classifier:

```text
organisation : org.apache.commons
module       : commons-lang3
revision     : 3.14.0
artifact     : commons-lang3-3.14.0.jar
```

Ivy resolves metadata to determine required artifacts and stores the contents in its cache. A cache hit means **Ivy can reuse an existing artifact**; it does not mean every metadata or repository check disappears. For dynamic revisions or mutable releases, Ivy still evaluates refresh policies.

## 3. Using Apache Ivy to Cache Ant Dependencies

**Apache Ivy** is a dependency manager that integrates directly into Ant targets. Ivy reads dependency descriptors, resolves artifacts via configured resolvers, caches the results, and supplies classpaths to Ant.

Component roles:

```text
ivy.xml
   │ declares required dependencies
   ▼
ivysettings.xml
   │ configures repositories and cache location
   ▼
<ivy:resolve>
   │ reads metadata, uses cache or downloads missing artifacts
   ▼
Ivy cache (e.g. ~/.ivy2/cache)
   ├── metadata / resolution reports
   └── downloaded JARs
           │
           ├── <ivy:cachepath> ──► classpath for <javac>
           └── <ivy:retrieve>  ──► build/lib for packaging
```

Ivy is not necessarily bundled with an Ant installation. To use `ivy:*` tasks, supply the **Ivy JAR** to Ant—for example via `-lib` or a centrally managed installation. Pin the exact Ivy version used by the project and CI.

Illustrative launch command:

```bash
# Replace the path with the specific Ivy JAR version prepared for your project/CI.
ant -lib tools/ivy-2.x.y.jar compile
```

`2.x.y` is a placeholder, not a literal downloadable filename. Never write `build.xml` to silently fetch the "latest" Ivy release on every run, as that turns the dependency manager itself into an unstable input.

## 4. Complete Example: Declare Dependencies Once, Reuse Cache During Compilation

Suppose a Java project has this layout:

```text
ant-ivy-demo/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── tools/
│   └── ivy-<pinned-version>.jar
└── src/
    └── org/example/App.java
```

The `build/` directory is created during the build. `ivy.xml` and `ivysettings.xml` are source configuration files and should be version-controlled alongside source code.

### 4.1. `ivy.xml`: Declaring Pinned Library Versions

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivy-module version="2.0">
    <info organisation="org.example"
          module="ant-ivy-demo"
          revision="1.0"/>

    <configurations>
        <conf name="compile" visibility="public"/>
    </configurations>

    <dependencies>
        <dependency org="org.apache.commons"
                    name="commons-lang3"
                    rev="3.14.0"
                    conf="compile->default"/>
    </dependencies>
</ivy-module>
```

Here:

- `organisation` and `module` under `<info>` identify **the current module**.
- `<conf name="compile">` declares the configuration needed for compilation.
- `org`, `name`, and `rev` under `<dependency>` specify the target library.
- `conf="compile->default"` maps the project's `compile` configuration to the library's `default` configuration.
- `rev="3.14.0"` pins an exact version, avoiding daily shifts from resolving "latest".

Ivy can read transitive dependencies from appropriate artifact metadata such as Maven POMs. This makes Ivy much more practical than manually enumerating JAR URLs.

### 4.2. `ivysettings.xml`: Configuring Resolvers and Cache

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivysettings>
    <settings defaultResolver="central"/>

    <resolvers>
        <ibiblio name="central"
                 m2compatible="true"
                 usepoms="true"
                 root="https://repo.maven.apache.org/maven2/"/>
    </resolvers>

    <caches defaultCacheDir="${ivy.default.ivy.user.dir}/cache"/>
</ivysettings>
```

`<ibiblio>` is an Ivy resolver supporting Maven-compatible repository layouts. `usepoms="true"` enables Ivy to consult POM metadata when available to resolve transitive dependency graphs.

`ivy.default.ivy.user.dir` normally defaults to `.ivy2` in the user's home directory, giving familiar cache paths:

```text
Linux/macOS:  ~/.ivy2/cache
Windows:      %USERPROFILE%\.ivy2\cache
```

This is a **machine-local cache**; if CI provisions a brand-new environment for each job, the cache does not automatically carry over to subsequent jobs. The next section covers saving and restoring caches in CI.

You can point the resolver to an internal server by configuring the appropriate resolver settings. If company policy restricts builds to an internal mirror, never leave an unapproved fallback silently reaching the public Internet.

### 4.3. `build.xml`: Resolve Once, Use Classpath Directly

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-ivy-demo"
         default="compile"
         basedir="."
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="src.dir" location="src"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.lib.dir" location="${build.dir}/lib"/>

    <target name="resolve">
        <ivy:settings file="ivysettings.xml"/>
        <ivy:resolve file="ivy.xml" conf="compile"/>

        <!-- Reference cached Ivy artifacts directly. -->
        <ivy:cachepath pathid="dependencies.compile"
                       conf="compile"/>
    </target>

    <target name="compile" depends="resolve">
        <mkdir dir="${classes.dir}"/>

        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="dependencies.compile"/>
        </javac>
    </target>

    <!-- Copy JARs only when needed for packaging or distribution. -->
    <target name="stage-libs" depends="resolve">
        <mkdir dir="${dist.lib.dir}"/>

        <ivy:retrieve conf="compile"
                      pattern="${dist.lib.dir}/[organisation]/[module]/[artifact]-[revision].[ext]"
                      sync="true"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

</project>
```

Key takeaways:

1. `resolve` runs `<ivy:resolve>` before building the path. Existing valid artifacts are served from cache; missing ones are downloaded.
2. `<ivy:cachepath>` turns cached artifacts into an **Ant path**. `<javac>` references that path directly, eliminating the need to copy JARs into `build/lib` just to compile.
3. `stage-libs` runs only when a directory of JARs is genuinely needed for packaging or runtime. `<ivy:retrieve>` copies from Ivy's resolved cache; it does not necessarily re-download from the Internet.
4. The `[organisation]/[module]/...` pattern keeps libraries separated by directory, avoiding filename collisions across modules. If using classifiers or multiple artifacts with identical names, adjust the pattern to cover every artifact uniquely.
5. `sync="true"` prunes previously retrieved files that are no longer part of the resolved set. **Use this only when the destination directory is exclusively owned by this task**, because sync can delete unmatched files.
6. `clean` deletes only `build/`. The Ivy cache in the user's home directory survives, so the next compile can reuse downloaded JARs.

Within a **single Ant invocation**, `resolve` is a shared dependency and need not run multiple times just because both `compile` and `stage-libs` depend on it. Across two separate Ant commands, however, each invocation still performs resolution checks; caching avoids re-downloading artifact payloads.

### 4.4. First Run vs. Subsequent Runs

```bash
# First run: Ivy may fetch metadata and JARs from the repository.
ant -lib tools/ivy-2.x.y.jar compile

# Subsequent run: reuses cached contents wherever possible.
ant -lib tools/ivy-2.x.y.jar clean compile

# Stage libraries into a directory only when needed.
ant -lib tools/ivy-2.x.y.jar stage-libs
```

On the first run, the cache is a **cold cache**; required artifacts must be fetched. On subsequent runs, the cache is a **warm cache**; available artifacts normally skip re-downloading. Even then, Ivy may check metadata or repositories depending on settings and revision types.

Note that `ant clean compile` wipes compiled outputs while keeping the external cache intact. Placing the Ivy cache inside `build/` and letting `clean` wipe all of `build/` destroys the cache on every clean run.

## 5. Pinning Versions for Meaningful Caching and Stable Builds

A fast cache that serves non-deterministic contents is hazardous. Distinguish:

| Revision declaration | Behavior | Impact on cache/build |
|---|---|---|
| `3.14.0` | Requests a fixed version | Easier to share caches and compare build results |
| `latest.release`, `latest.integration` | Ivy picks versions based on repository state | May require frequent metadata lookups; outputs shift whenever new releases appear |
| Version ranges or dynamic patterns | Matching versions can expand over time | Requires update checks; reduces input reproducibility |
| `*-SNAPSHOT` / mutable artifacts under one revision | Contents of the "same version" can change | Demands explicit refresh policies; easily serves stale cache entries |

**Prefer explicit fixed versions and immutable published artifacts.** This cuts repository queries and prevents two builds from receiving different bytes under the same version label.

To upgrade a library, edit `ivy.xml` deliberately, re-resolve, verify the impact, and commit the change. Never treat wiping the entire cache before every build as a way to "guarantee freshness"; that slows down builds and still does not make dynamic versions reproducible.

### 5.1. Transitive Dependencies Can Alter the JAR Set

Suppose library A depends on B and C. Caching A alone is insufficient; Ivy must resolve the full dependency graph. If metadata or conflict-resolution rules change, the resulting JAR set can change even when direct dependencies stay identical.

For strict reproducibility, manage the entire resolved graph, reliable repositories, and version-control policies rather than pinning only a handful of direct dependencies.

### 5.2. Caching Is Not Provenance Verification

Having a JAR present in cache does not automatically prove it is safe or matches the expected artifact. When defining dependency policies, account for:

- Trusted repositories and HTTPS transport.
- Checksums, signatures, or appropriate artifact verification mechanisms.
- Immutability guarantees rather than overwriting existing revisions.
- Avoiding shared caches writable by untrusted jobs.
- Separating caches or access controls across environments with different trust levels.

Ivy supports checksum verification; effectiveness depends on resolver settings, repository metadata, and error-handling behavior. Never disable integrity checks merely to shave off build time.

## 6. Without Ivy: Using `<get>` with an Explicit Cache Policy

Some Ant builds need only a single simple JAR at a well-known URL. Ant offers `<get>` to fetch resources from a URL to a local file.

Example:

```xml
<project name="manual-library-download" default="prepare-libs">
    <property name="lib.dir" location="lib-cache"/>

    <target name="prepare-libs">
        <mkdir dir="${lib.dir}"/>

        <get src="https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar"
             dest="${lib.dir}/commons-lang3-3.14.0.jar"
             skipexisting="true"
             usetimestamp="false"/>
    </target>
</project>
```

With `skipexisting="true"`, if the target file already exists, Ant skips downloading it again. This works for immutable artifacts **when paired with checksum verification of cached files**.

Important limitations:

- `<get>` **does not resolve transitive dependencies** from POM metadata.
- Checking "file exists" does not confirm the file is uncorrupted or matches expected checksums.
- If someone replaces the cached file with a different JAR under the same filename, `skipexisting` keeps the wrong file.
- Managing raw URLs becomes unwieldy once a project grows to dozens of libraries and versions.

Setting `usetimestamp="true"` lets `<get>` perform conditional downloads using modification timestamps when supported by the server; this **is not proof that contents are valid or unchanged**. Never substitute timestamp checks for version pinning and checksum validation.

When transitive dependencies, version conflicts, or multiple configurations (compile/runtime/test) are involved, Ivy is generally far better suited than scattered `<get>` tasks.

## 7. Caching in CI: Persisting Artifacts Across Runs

On a developer machine, home directories persist, so `~/.ivy2/cache` is naturally reused. In CI, jobs often start in clean environments, requiring caches to be saved and restored via CI storage.

### 7.1. Cache Key Principles

A cache key typically includes:

- OS or platform whenever artifacts vary by platform.
- Toolchain versions that affect resolution/execution, such as JDK and Ivy.
- Dependency descriptors and resolver settings (`ivy.xml`, `ivysettings.xml`).
- Any other files influencing the project's dependency graph.

Example logical key:

```text
ivy-linux-jdk17-ivy2.5-<hash(ivy.xml, ivysettings.xml)>
```

When dependency descriptors change, the hash changes and CI writes a new cache entry. **Prefix-based restore keys** help reuse common data from earlier caches, while resolution still reconciles against current declarations. Never treat a restored cache as an immutable lockfile.

### 7.2. GitHub Actions Example

An illustrative workflow using `actions/cache` to persist the Ivy directory:

```yaml
name: Build with Ant

on:
  push:
  pull_request:

jobs:
  compile:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - uses: actions/cache@v4
        with:
          path: ~/.ivy2/cache
          key: ivy-${{ runner.os }}-jdk17-${{ hashFiles('ivy.xml', 'ivysettings.xml') }}
          restore-keys: |
            ivy-${{ runner.os }}-jdk17-

      - name: Compile
        run: ant -lib tools/ivy-2.x.y.jar clean compile
```

**Before running for real**, replace `tools/ivy-2.x.y.jar` with the path to a prepared, specific Ivy version. This example assumes Ant and the Ivy JAR are already present at that path; if not, install or provision them explicitly in the workflow.

Execution sequence:

1. Check out source code and install JDK.
2. CI attempts to restore `~/.ivy2/cache` using the cache key.
3. Ant/Ivy resolves dependencies, reusing cached files and fetching only missing items.
4. After the job, CI persists updated cache data according to platform rules.

Cache steps do not replace dependency resolution. Never rely on a cache archive as the sole source of truth for dependency contents. Pay attention to cache isolation policies on pull requests from untrusted forks and CI write/restore permissions to guard against cache poisoning.

### 7.3. Cache Ivy or Cache All of `build/`?

The two options serve different purposes:

- **Ivy cache:** focuses on dependency downloads, remaining relatively stable across branches and builds sharing the same libraries.
- **`build/classes` cache:** focuses on incremental compilation; doing it safely requires accurately tracking source changes, compiler versions, flags, and other inputs.

For **avoiding repeated dependency downloads**, prioritize caching Ivy first. Caching the entire `build/` directory without reliable freshness tracking risks reusing stale class files or outputs from another branch.

## 8. Running Offline: Is Having a Cache Enough?

Distinguish two states:

1. **Populated cache:** most JARs reside locally so Ivy may skip downloading payloads.
2. **Enforced offline build:** the build is barred from network access and fails clearly if inputs are missing.

These two are not equivalent. When resolvers point to remote repositories, Ivy may still reach out to check metadata or dynamic revisions even if artifacts exist in cache. Never label a build "offline-ready" merely because a second run succeeded.

If you require an environment **completely isolated from the network**, prepare a complete, verified set of JARs beforehand and configure Ant to compile directly against that directory. Example:

```text
offline-package/
├── build.xml
├── src/
│   └── org/example/App.java
└── vendor/
    └── lib/
        └── commons-lang3-3.14.0.jar
```

Minimal offline `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="offline-compile" default="compile-offline">

    <property name="source.dir" location="src"/>
    <property name="vendor.dir" location="vendor/lib"/>
    <property name="classes.dir" location="build/classes"/>

    <target name="compile-offline">
        <available file="${vendor.dir}/commons-lang3-3.14.0.jar"
                   property="commons.lang3.present"/>

        <fail unless="commons.lang3.present"
              message="Missing commons-lang3 JAR in vendor/lib"/>

        <mkdir dir="${classes.dir}"/>

        <javac srcdir="${source.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath>
                <fileset dir="${vendor.dir}" includes="**/*.jar"/>
            </classpath>
        </javac>
    </target>

</project>
```

Because neither `<get>` nor `<ivy:resolve>` appears here, this target itself makes no network requests. In production projects, ensure **every transitive dependency** is included, verify JAR checksums, and confirm no other compile or processing tasks make silent network calls.

Alternatively, configure Ivy to use an internal repository reachable on a private network or a local-only filesystem resolver. This requires matching repository layouts and metadata; simply setting an Ant property named `offline` does not automatically turn a remote resolver into an offline one.

## 9. Operating Caches: Refreshing, Cleaning, and Troubleshooting

### 9.1. When Should You Clear the Cache?

Do not wipe the entire cache before every build. Clear caches only with concrete justification—such as a corrupted artifact, metadata cache incompatible with repository changes, or diagnosing machine-to-machine discrepancies.

If the Ivy cache lives in the user's home directory and is shared across projects, deleting the whole folder forces **every project on the machine** to re-download its libraries. Prefer inspecting the specific artifact or testing with an isolated temporary cache directory before modifying the shared cache.

Keep two actions distinct:

```text
ant clean
    → deletes build/classes, build/lib, and build-owned outputs

Ivy cache clearing / invalidation
    → alters downloaded dependency data, potentially affecting multiple builds
```

These two operations should not be combined into a standard `clean` target.

### 9.2. When Must Dependencies Be Re-Resolved?

The required artifact set can change whenever:

- `ivy.xml` adds, removes, or updates a dependency version.
- `ivysettings.xml` changes repositories, resolvers, or metadata resolution rules.
- A transitive dependency appears or changes due to updated metadata.
- Dynamic revisions or mutable artifacts are used.
- The cache is missing, corrupted, or evicted by retention limits.

After dependency changes, let Ivy re-resolve under the updated configuration. Never reuse a stale `build/lib` directory while skipping resolution, as it may still hold superseded versions.

### 9.3. Why Builds Can Still Be Slow Even with a Cache

| Symptom | Possibilities to check | Resolution |
|---|---|---|
| Every build re-downloads the same JAR | Cache is inside a directory deleted by `clean`, or each CI job starts with a fresh home | Place cache outside `build/`; configure CI cache save/restore |
| No JARs download, yet resolve stays slow | Remote metadata checks, dynamic revisions, distant repositories, or connection errors | Pin revisions, inspect resolver config and network logs |
| One build runs resolve repeatedly | Duplicate target calls, multiple separate Ant invocations, or subprojects resolving independently | Consolidate dependency resolution; share paths within one invocation |
| Compilation remains slow | Missing `build/classes` or changed sources/task flags | Profile compilation separately; do not mistake it for dependency cache failure |
| `build/lib` contains stale JARs | Non-syncing retrieve or overlapping staging patterns | Dedicate staging directory and consider `sync="true"` |
| Cache hits, yet tests fail on CI | Different JDK/OS, dependency conflicts, missing artifacts, or invalid cache entries | Pin toolchain; audit resolved graph and artifacts |
| CI cache grows overly large | Accumulated versions/branches or overly broad save paths | Refine cache keys and lifecycle; prune periodically in a controlled way |

Ivy log lines show what is being resolved and which metadata or artifacts are fetched versus retrieved from cache. Compare logs between **cold-cache runs** and **warm-cache runs** to confirm where cost actually dropped.

## 10. Measuring Cache Benefits Properly

Do not declare "caching made it faster" from one casual observation. Run times also reflect network throughput, CPU load, source file count, and repository latency.

A straightforward measurement procedure:

1. Run against an empty isolated cache to observe **cold-cache** behavior.
2. Keep all inputs identical and run again to observe **warm-cache** behavior.
3. Separate `resolve` and `compile` timings to pinpoint remaining bottlenecks.
4. Compare the number of artifacts actually downloaded in logs, not just total elapsed time.
5. On CI, compare jobs with a restored cache against jobs without a cache using the same runner, toolchain, and dependency graph.

Example running Ant with detailed logs:

```bash
ant -lib tools/ivy-2.x.y.jar -verbose compile
```

`-verbose` logs can be lengthy; enable them only during investigation. With proper caching, subsequent runs cut artifact downloads, though compilation can still take time if `clean` removed `.class` files. Overall speed depends on library size, network speed, and cache effectiveness.

### 10.1. Why Correctness Must Also Be Observed

If a build is "fast" because it picked up the wrong stale JAR, that is not a performance win. With identical configurations and pinned dependencies, verify resolved artifact names, versions, and integrity whenever in doubt. Strictly reproducible builds also require controlling artifact sources, metadata, and toolchains.

Specifically, **packaging a cache snapshot as a final output** is no substitute for verifying the exact dependency set used in the current build.

## 11. Recommended Project Layout for Practical Ant Projects

A clean structure to adopt when setting up a project:

```text
project/
├── build.xml               # build targets and classpaths
├── ivy.xml                 # project dependencies and versions
├── ivysettings.xml         # resolvers and cache policy
├── tools/                  # version-pinned Ivy tool, if stored locally
├── src/
└── build/                  # disposable, regenerable build outputs
```

In this layout:

- All direct dependencies are declared in `ivy.xml` so changes are easy to review.
- A central `resolve` target provides `pathid`s for compile, test, and run configurations.
- `<ivy:cachepath>` is used whenever Ant needs JARs on a classpath; `<ivy:retrieve>` is used only when physical copies are needed for packaging.
- The Ivy cache lives in a location with a longer lifecycle than build outputs.
- CI persists and restores caches keyed by explicit inputs, never treating the cache as the source of truth for versions.
- Offline builds are engineered explicitly with verified local dependency sources rather than relying on an accidentally populated cache.
- Release builds use controlled repositories, pinned versions, checksums, and pinned toolchains.

Cache management in Ant therefore combines **accurate dependency resolution**, **appropriate storage separation**, and **controlled refresh policies**. Upholding these three principles eliminates redundant library downloads while keeping build inputs transparent, safe, and reproducible.
