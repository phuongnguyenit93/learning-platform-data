# Designing Dependency Caching and Cache-Invalidation Recovery in CI/CD with Apache Ant

## 1. Goal: Faster Builds Without Blindly Trusting Dependencies

In an **Apache Ant CI/CD** pipeline, re-downloading dozens or hundreds of Java libraries on every run wastes substantial time and bandwidth. Dependency caching lets subsequent builds reuse local copies of previously downloaded artifacts. However, caches can be missing, expired, out of date, corrupted, or populated with dependencies that no longer match the current configuration.

A well-designed workflow answers three questions at once:

1. **What to cache?** Store the exact libraries and metadata that the dependency resolver can reuse.
2. **When is reuse safe?** Define the cache key and validate restored contents.
3. **What if the cache is wrong?** Purge or isolate the problematic cache directory, re-fetch cleanly from a trusted source, re-verify, and then proceed or fail clearly.

Key point: **a cache is a speed optimization, never the source of truth for dependencies**. The source of truth consists of dependency descriptors, versions pinned per project policy, trusted artifact repositories, and content verification data (when available).

Ideal flow:

```text
Check out exact commit
       |
       v
Read dependency + toolchain configuration
       |
       v
Compute cache key ----> Restore if matching snapshot exists
       |                         |
       +------------+------------+
                    |
                    v
          Resolve + verify artifacts
                    |
           +--------+--------+
           |                 |
         Valid            Invalid
           |                 |
           |         Purge broken cache
           |                 |
           |          Clean re-resolve
           |                 |
           |              Verify
           |                 |
           +--------+--------+
                    |
                    v
                 Build/test
                    |
                    v
         Save new cache when eligible
```

A **cache hit** only means the system found a snapshot matching the key. It does not by itself prove that JARs inside the snapshot are intact or that every dependency matches the required version.

## 2. Distinguishing Ant, Ivy, and Build Outputs

Apache Ant orchestrates targets and tasks. **Core Ant does not provide a centralized dependency downloader and cache manager like dedicated dependency managers.** Depending on the project, libraries may be obtained via:

- **Apache Ivy:** a common Ant extension reading `ivy.xml` and resolvers in `ivysettings.xml`, caching downloaded artifacts and metadata (by default under `~/.ivy2/cache`, configurable).
- **Maven Ant Tasks or custom scripts:** download mechanisms and cache paths depend on the integrated tool. Never assume Maven Ant Tasks caches work identically to Ivy caches.
- **Controlled JARs in `lib/`:** if JARs are committed directly to the repository, checking out the repo already provides them; adding a separate CI cache for the same JARs rarely helps.
- **Custom downloads via `<get>` or `<exec>`:** you must define destination paths, filenames, verification, and reuse rules yourself. Simply checking that a file “exists” does not prove its contents are valid.

**Distinguishing three data categories:**

| Data | Examples | Should Cache? | Reason |
| --- | --- | --- | --- |
| **External dependencies** | `~/.ivy2/cache`, resolved JARs from artifact repositories | Yes, if isolated and verifiable | Saves downloads; reproducible from upstream sources. |
| **Intermediate outputs** | `build/classes`, generated sources | Separate decision requiring full input analysis | Risks stale artifacts; not a dependency cache. |
| **Release products** | `dist/app.jar`, deployment ZIPs | Store as job/release artifacts, not dependency caches | Must stay tied to the commit and build's verification verdict. |

This lesson uses **Ant with Apache Ivy** as its primary example. If your project uses another tool, swap in its cache paths and resolve commands while keeping the same principles for keys, verification, and recovery.

### Cache Differs from Artifact Storage

- **Cache:** may be evicted by the CI system at any time; builds must still succeed with no cache. Restored contents are trustworthy only after verification.
- **Build artifact:** a specific job's `dist/` output, archived for testing or release and tied to a commit/build ID.
- **Artifact repository:** a system publishing or distributing versioned dependencies/JARs. It feeds the cache, rather than serving as one runner's local cache.

Avoid including `dist/` in Ivy cache keys or restoring an output JAR from an old job without checking the source revision.

## 3. Example Ant Project Using Ivy

Assume this project layout:

```text
ant-cache-demo/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── tools/
│   └── ivy.jar                 # Version-controlled Apache Ivy JAR
├── src/
│   └── example/
│       └── Main.java
├── ci/
│   └── dependencies.sha256    # Approved checksum manifest
├── lib/                        # Created by Ivy retrieve during build
├── build/                      # Compilation outputs
└── dist/                       # Release artifacts
```

**Assumption:** `tools/ivy.jar` comes from a trusted Apache Ivy release, is version-controlled in the project, and had its checksum verified before being added to the repository. This is an architectural example; the Ivy JAR does not appear automatically just by referencing it in XML.

### 3.1. Declaring Dependencies with `ivy.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivy-module version="2.0">
    <info organisation="example" module="ant-cache-demo"/>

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

`rev="3.14.0"` is a fixed version. For reproducible builds, avoid dynamic versions like `latest.release` or `1.+` unless you record and enforce the full resolved version set.

Pinning direct versions alone still does not guarantee every transitive dependency is immutable. Repository metadata, resolver policies, server-side artifact changes, and Ivy version differences still require control. For strong guarantees, record the **complete resolved dependency tree and content checksums**.

### 3.2. Defining Resolvers with `ivysettings.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivysettings>
    <settings defaultResolver="central"/>

    <resolvers>
        <ibiblio name="central"
                 m2compatible="true"
                 root="https://repo.maven.apache.org/maven2/"/>
    </resolvers>
</ivysettings>
```

Resolvers determine where dependencies are fetched from. Enterprise setups can point to internal repositories with authentication/authorization rules and immutable artifacts; never embed tokens in a publicly committed `ivysettings.xml`.

### 3.3. Defining Resolve and Build Targets in `build.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-cache-demo"
         default="dist"
         basedir="."
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="src.dir" location="src"/>
    <property name="build.dir" location="build"/>
    <property name="lib.dir" location="lib"/>
    <property name="dist.dir" location="dist"/>

    <taskdef uri="antlib:org.apache.ivy.ant"
             resource="org/apache/ivy/ant/antlib.xml"
             classpath="tools/ivy.jar"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
        <delete dir="${lib.dir}"/>
    </target>

    <target name="resolve">
        <ivy:settings file="ivysettings.xml"/>
        <ivy:resolve file="ivy.xml" conf="compile"/>
        <ivy:retrieve conf="compile"
                      pattern="${lib.dir}/[organisation]/[module]/[artifact]-[revision](-[classifier]).[ext]"
                      sync="true"/>
    </target>

    <target name="compile" depends="resolve">
        <mkdir dir="${build.dir}/classes"/>
        <javac srcdir="${src.dir}"
               destdir="${build.dir}/classes"
               encoding="UTF-8"
               release="17"
               includeantruntime="false">
            <classpath>
                <fileset dir="${lib.dir}">
                    <include name="**/*.jar"/>
                </fileset>
            </classpath>
        </javac>
    </target>

    <target name="dist" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/app.jar"
             basedir="${build.dir}/classes">
            <manifest>
                <attribute name="Main-Class" value="example.Main"/>
            </manifest>
        </jar>
    </target>
</project>
```

The example requires JDK 17 or newer and an Ant version supporting the `release` attribute of `javac`. Assume `src/example/Main.java` is a valid Java class with a `main` method.

When running:

```bash
ant clean resolve
ant dist
```

Ivy resolves `ivy.xml` according to `ivysettings.xml`, uses the cache, and copies libraries into `lib/`. Ant then compiles and packages. `<ivy:retrieve sync="true">` cleans previously retrieved files that are no longer part of the current library set; use `sync` only with a **dedicated `lib/` directory for generated files**, since it deletes any unmatching files inside the destination directory.

**Two storage locations to keep separate:**

- **Ivy cache:** `~/.ivy2/cache` by default. Stores downloaded artifacts and metadata to avoid re-fetching.
- **Project `lib/`:** the JARs used for compilation, populated by resolve/retrieve. `clean` wipes this directory and recreates it while the Ivy cache remains reusable.

If two runners share the same `ivy.xml` yet one has a corrupted cache, Ivy can fail to resolve or retrieve incorrect artifacts. Therefore, verify after restoring rather than trusting `ant resolve`'s exit code alone.

## 4. Designing Cache Keys: Defining Valid Reuse Conditions

A cache key is an identifier used to look up a snapshot. Keys must reflect everything **that could make cached data incompatible or wrong**.

Example structure:

```text
ivy-v3-linux-jdk17-ant1.10-<hash-of-dependency-descriptors-and-config>
 |    |     |       |       |
 |    |     |       |       +-- fingerprint of relevant inputs
 |    |     |       +---------- Ant version family
 |    |     +------------------ JDK/toolchain
 |    +------------------------ platform
 +----------------------------- cache namespace/schema
```

Components to consider:

| Component | When to Include in Key | Why |
| --- | --- | --- |
| Namespace `ivy-v3` | Always | Lets you invalidate all old caches when policies change or untrusted data is found. |
| OS / architecture | When native artifacts, differing metadata/tools, or CI policies apply | Prevents sharing incompatible caches; pure Java does not always need OS separation. |
| JDK and Ant/Ivy versions | When they affect resolution or cache format | Reduces risk of consuming metadata/caches created by another tool version. |
| `ivy.xml` | Almost always | Changes to names, versions, configurations, or dependencies must generate a new key. |
| `ivysettings.xml` | When it defines resolvers, cache config, and policies | Repository or resolution policy changes alter results. |
| Lock/resolution/checksum manifest | If the project uses one | Updating pinned contents must invalidate old caches. |
| Ivy JAR or toolchain manifest | If managed in the repo | Keeps tool version aligned with the key. |

**Do not include all Java source files in the dependency cache key by default.** Modifying `Main.java` while dependencies and resolvers stay unchanged should still reuse the dependency cache; it is not a compilation output cache.

However, if Ant determines dependencies from source files, environment properties, or files outside `ivy.xml`, those inputs must participate in the key or be verified independently.

### What Makes a Key Too Broad or Too Narrow?

- **Too little specificity:** using a static key like `ivy-cache` even when `ivy.xml` or resolvers change; incompatible snapshots get restored.
- **Too much input scope:** hashing the entire repository for the dependency cache; editing a comment in Java triggers a cache miss, losing cache benefits.
- **Overly permissive fallback restores:** matching a “close enough” cache via an `ivy-` prefix despite differing toolchains/resolvers. If using fallbacks, run full resolution and verification; never assume a fallback cache is valid.

A key is a **candidate filter**, not proof that files inside the cache have valid contents.

## 5. Validity Policy: When Can a Cache Be Used?

Treat cache state as a state machine:

| State | Signal | Action |
| --- | --- | --- |
| **MISS** | No snapshot found for key | Resolve from canonical repository; save cache only after success. |
| **HIT_UNVERIFIED** | Snapshot restored successfully | Run resolve/retrieve and inspect dependencies. |
| **VALID** | Required artifact set and checksums match | Proceed to compile/test/package. |
| **STALE** | Descriptors, settings, or versions changed | Compute new key and resolve cleanly. |
| **CORRUPT** | Unreadable JAR, wrong digest, malformed metadata, or missing file | Purge dedicated cache, re-download cleanly, re-verify. |
| **UNAVAILABLE** | Upstream repository unreachable when re-fetch needed | Fail or follow controlled offline procedures; never blindly trust a suspect cache. |

Causes of cache invalidation:

1. **Dependency upgraded:** the key must change with the descriptor.
2. **Repository/mirror changed:** cache holds artifacts from an old source; refresh per policy and verify contents.
3. **Corrupted cache upload/download:** JAR or metadata file truncated or unreadable.
4. **Upstream artifact replaced:** same coordinates yet different digest; this is a supply-source incident, not just a cache speed issue.
5. **Stale metadata:** especially with `SNAPSHOT` or dynamic versions; resolvers may serve cached metadata for a TTL window.
6. **Concurrent jobs sharing one directory:** overwrites, mid-run deletions, or race conditions.
7. **Tooling changes:** a different Ivy version alters metadata layout or resolution behavior.
8. **Untrusted cache:** data came from an untrusted source/job or holds unverified artifacts.

### A Cache Hit Is Not Proof of Validity

This is the core design distinction:

```text
RESTORE HIT
  |
  v
Files in cache? -- no --> re-resolve
  |
 yes
  v
Exact dependency set? -- no --> handle miss/stale
  |
 yes
  v
Checksums/artifacts valid? -- no --> purge cache + re-fetch
  |
 yes
  v
Allow build
```

Running resolve may be necessary to determine the exact dependency set and catch transitive versions. For high-assurance CI, resolution must rely on pinned dependencies, trusted repositories, and guard against unexpected version shifts.

## 6. Verifying Artifacts: Checksums, Counts, and Origins

Checking only that a file exists or has size > 0 is not enough. Verify against approved SHA-256 digests.

Example `ci/dependencies.sha256`:

```text
<64-approved-SHA256-hex-chars>  lib/org.apache.commons/commons-lang3/commons-lang3-3.14.0.jar
```

The line above is a **format template**; it cannot be executed directly until the placeholder is replaced with the real approved SHA-256 checksum of the artifact. Never compute digests from a suspect cache to overwrite the manifest and call it “verification”, because that blindly trusts the unverified bytes.

On a Linux runner with `sha256sum`:

```bash
sha256sum -c ci/dependencies.sha256
```

The tool returns a non-zero exit code if any listed file is missing or has a mismatched checksum. With multiple dependencies, the manifest must cover **every required artifact**, including transitive dependencies and classifiers actually used by the build.

**Note:** `sha256sum -c` verifies files **that are listed**, but does not detect extra JARs sitting outside the manifest. For strict pipelines, also compare **the retrieved artifact paths** against the approved catalog and reject unexpected files. Ivy resolution reports or a project-managed manifest can define that catalog.

Verification options:

| Method | Detects | Does Not Guarantee |
| --- | --- | --- |
| `-f`/`available` | File exists | Correct or trustworthy contents |
| File size | Empty/truncated files in some cases | Unmodified contents |
| `jar tf ...` | Archive is structurally readable | Published by right vendor or matching digest |
| SHA-256 vs independent manifest | Bytes differ from approved artifact | Whether manifest is trusted or extra files exist |
| Artifact catalog + SHA-256 + origin info | Exact artifact set and controlled contents | Complete runtime behavior of the application |

When artifact signatures or origin-verifying repositories are available, add verification checks matching project policy. SHA-256 proves **content against an expected value**, not who published the artifact.

## 7. Recovery Flow When a Cache Is Invalid

Define a clear recovery sequence so pipelines never get stuck on a broken snapshot:

1. **Restore:** the CI platform restores a cache for the current key if one exists.
2. **Resolve and retrieve:** run the Ivy target with managed settings; never assume cached files alone suffice.
3. **Verify:** check downloaded/retrieved artifacts against the checksum manifest and expected catalog.
4. **Detect failure:** if resolve or verify fails, log the exact file/reason and treat the cache as suspect.
5. **Purge dependency cache:** delete only the designated Ivy cache directory, plus generated `lib/` if needed; avoid wiping the workspace or user directories.
6. **Clean re-fetch:** run resolve/retrieve against approved repositories and re-verify under the exact same rules.
7. **Proceed or fail:** if it passes, compile/test/package; if it still fails, **halt the pipeline** with the cause rather than using unverified JARs.
8. **Handle corrupted remote snapshots:** if remote CI caches are immutable by key, bump the namespace/key or purge via authorized admin controls so future jobs stop restoring the bad entry.

Limiting automatic recovery to **one clean re-fetch** is sensible for cache issues. If the repository is unreachable, credentials expired, or descriptors are broken, infinite cache purging will not fix it and can worsen outages.

### State Transition Diagram

```text
            +------------------+
            |    Start job     |
            +---------+--------+
                      |
                      v
              Restore cache key
                      |
                      v
              Resolve + Verify
                  /         \
               PASS         FAIL
                |             |
                |     Purge local Ivy cache
                |             |
                |      Re-resolve once
                |             |
                |       Verify again
                |         /    \
                |      PASS    FAIL
                |        |       |
                +--------+       v
                     |        Stop CI
                     v
               Compile + Test
                     |
                     v
            Save cache if allowed
```

**Deletion scope:** delete only reproducible cache directories dedicated to the project/runner. On shared runners, protect other jobs' caches using per-pipeline cache directories or namespaces; never blindly delete all of `~/.m2`, `~/.ivy2`, or `$HOME`.

## 8. GitHub Actions Pipeline Example: Restore → Verify → Recover → Save

The example below targets an **ephemeral Ubuntu runner** with Internet access, a repository containing the Ant/Ivy files from Section 3, and a `ci/dependencies.sha256` file populated with real checksums. This is a template to adapt to your project; tool versions must match your managed runtime.

Create `.github/workflows/ant-build.yml`:

```yaml
name: Ant CI with verified Ivy cache

on:
  push:
  pull_request:

jobs:
  build:
    runs-on: ubuntu-24.04

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant
          ant -version
          java -version

      - name: Restore Ivy dependency cache
        id: ivy-cache
        uses: actions/cache/restore@v4
        with:
          path: ~/.ivy2/cache
          key: ivy-v1-${{ runner.os }}-jdk17-ant1.10-${{ hashFiles('tools/ivy.jar', 'ivy.xml', 'ivysettings.xml', 'ci/dependencies.sha256') }}

      - name: Resolve, verify and recover if needed
        shell: bash
        run: |
          set -euo pipefail

          resolve_and_verify() {
            ant -noinput clean resolve || return 1
            sha256sum -c ci/dependencies.sha256 || return 1
          }

          if resolve_and_verify; then
            echo "Dependency verified on first attempt."
          else
            echo "Dependency cache/resolve failed; retrying once with clean Ivy cache."
            rm -rf -- "$HOME/.ivy2/cache"
            resolve_and_verify
            echo "Dependency verified after clean resolve."
          fi

      - name: Build artifact
        run: ant -noinput dist

      - name: Save valid Ivy cache
        if: ${{ success() && steps.ivy-cache.outputs.cache-hit != 'true' }}
        uses: actions/cache/save@v4
        with:
          path: ~/.ivy2/cache
          key: ${{ steps.ivy-cache.outputs.cache-primary-key }}
```

### Explaining the Pipeline Design

**1. The cache key includes descriptors, settings, and checksum manifest.** If any of these change, the hash changes. The prefix `ivy-v1` versions the cache policy. `ant1.10` is illustrative; in production pipelines, pin exact Ant/Ivy versions or replace that token with exact managed toolchain metadata.

**2. Avoid overly broad `restore-keys`.** Here, caches restore only on an exact key match. If fallback caches are used, treat them as unverified and resolve + verify everything.

**3. `clean` and the Ivy cache have separate scopes.** `ant clean resolve` wipes `build/`, `dist/`, and `lib/` per the example target, leaving `~/.ivy2/cache` intact. This lets us attempt cache reuse and still run a clean resolve if it fails.

**4. The check function has reliable exit codes.** Every command inside `resolve_and_verify` uses `|| return 1`. Thus, if Ant fails, the script does not accidentally keep running and report PASS because an old check succeeded.

**5. Retry runs only once.** After purging the Ivy cache directory, if re-downloading or checksum verification still fails, the CI step stops. Never treat compile/test errors as “cache corruption”, because recovery wraps only resolve and verify.

**6. Save only after the build succeeds.** `actions/cache/save` runs only if the job succeeded and there was no exact hit. If the build fails, nothing is saved. Depending on the project, you may save a verified cache before tests run, provided dependency validity is kept distinct from application test success.

**7. Immutable keys cannot overwrite corrupted remote caches.** Many CI cache backends, including GitHub Actions cache, treat an entry created under a key as immutable. If a key stores a broken snapshot, the current job can recover locally yet **cannot overwrite the snapshot stored under that same key**. You must bump `ivy-v1` to `ivy-v2` or purge the broken cache via authorized admin tools so future runs stop restoring it.

**8. Untrusted caches still require verification.** Never put tokens, secrets, auth configs, or sensitive files in the cache. Jobs from external pull requests may run under different permission models; never use caches as a channel to pass secrets or unapproved artifacts across branches.

**9. Tools must actually exist.** The example installs Ant via `apt-get` on Ubuntu; package repository versions can drift. For strict reproducibility, use pinned images or tools with package checksum verification. `tools/ivy.jar` must also exist as assumed by the project.

### Why Not Auto-Update Checksums on Failure?

If checksum verification fails and a script runs:

```bash
# NEVER do this automatically after a cache failure:
sha256sum lib/**/*.jar > ci/dependencies.sha256
```

the pipeline turns **untrusted bytes** into the new “approved input”. The right approach is keeping the approved manifest fixed, re-fetching from the official source, and **failing** if bytes still differ. Updating checksum manifests belongs to reviewed dependency upgrades, not cache self-healing.

## 9. When the Remote Cache Is Corrupted: Key Rotation and Lifecycle Control

Suppose `ivy-v1-linux-...` is corrupted. The pipeline behaves like this:

```text
Job N:
  RESTORE ivy-v1-... -> HIT but broken JAR
  Purge local ~/.ivy2/cache
  Re-resolve -> PASS
  Build -> PASS
  Cache save same key -> cannot overwrite existing entry

Job N+1:
  RESTORE ivy-v1-... -> hits broken cache again
  Forced to recover locally again
```

Durable fixes:

- **Bump the namespace:** change `ivy-v1` to `ivy-v2` in the workflow; new jobs get a fresh key, re-download, and save a healthy snapshot.
- **Delete the corrupted cache via authorized admin access:** use the CI provider's UI/API intentionally if immediate removal is needed.
- **Investigate root cause:** determine whether a JAR was truncated during save, a resolver served bad data, the key omitted an input, or another job polluted the cache.
- **Prevent recurrence:** add checksums, pin versions, partition caches, or tighten save policies.

Log **cache key, cache hit/miss, resolve duration, verification checksums, and whether recovery ran** in build logs. Never log credentials, URLs with secrets, or private data.

### TTL and CI Provider Eviction

Caches can be evicted due to size quotas or retention policies. Pipelines must treat eviction as a **normal MISS**, re-download dependencies, and proceed. Never design logic that assumes “the job must always have a warm cache”.

If dependencies use `SNAPSHOT` or time-varying versions, a key hashed only from `ivy.xml` remains unchanged even when upstream artifacts change. Options include switching to immutable releases, recording full resolved versions/digests, or implementing time-bounded refresh/invalidation policies. Dynamic snapshot caches should not be treated as a basis for reproducible builds.

## 10. Isolating Caches by Trust Boundary and Compatibility

Caches store files fed into the compilation classpath and parsed/extracted by build tools. Cache design therefore directly affects integrity and access control.

### Isolation Boundaries

- **OS and architecture** when native dependencies or platform-specific layouts are involved.
- **Ivy/toolchain versions** when metadata or resolver behavior changes significantly.
- **Project/module or dependency group** when multiple projects share runners and should not read each other's data.
- **Trust boundaries** (main branch, fork pull requests, release jobs) per CI policy. Never elevate trust simply because two runs share a cache key.

On self-hosted runners, avoid letting concurrent jobs write into the exact same `~/.ivy2/cache` directory while resolving. Assign **per-job cache directories** or synchronize access explicitly when sharing is genuinely required; never rely on luck in job scheduling.

### Secrets and Caching

Never cache files containing repository tokens, credential XMLs, plaintext passwords in `settings.xml`, or dumped environment variables. Cache only required artifacts and metadata. Repository credentials should be injected at runtime via CI secrets and excluded from cached paths.

If a team needs high throughput across many runners, consider an internal **artifact proxy/repository manager** with retention and provenance policies. This shared service layer differs from per-job local caches.

## 11. Observing Cache Effectiveness Without Hiding Failures

Healthy caching requires **metrics**. Beyond PASS/FAIL, track:

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| Cache hit rate | Share of jobs restoring a snapshot | High hits do not guarantee high validity. |
| Cache validation pass rate | Share of restored caches passing checks | Reflects actual cache health. |
| Resolve/download duration | Time spent resolving dependencies | Valid caches typically cut download time. |
| Retry/recovery count | Jobs forced to purge cache and re-fetch | Spikes indicate cache, key, or repository issues. |
| Cache size | Snapshot footprint | Oversized caches take longer to restore than fresh fetches. |
| Dependency checksum mismatch | Artifacts differing from expected digests | Investigate immediately; may indicate upstream changes. |
| Offline/repository failures | Jobs unable to fetch fresh dependencies | Separates network outages from cache corruption. |

Useful structured log example:

```text
CACHE_KEY=ivy-v2-linux-jdk17-...
CACHE_RESTORE=HIT
DEPENDENCY_RESOLVE=SUCCESS
DEPENDENCY_VERIFY=FAIL (commons-lang3-3.14.0.jar)
RECOVERY_ATTEMPT=1
LOCAL_CACHE_PURGE=SUCCESS
DEPENDENCY_RESOLVE_AFTER_PURGE=SUCCESS
DEPENDENCY_VERIFY_AFTER_PURGE=SUCCESS
BUILD_RESULT=SUCCESS
REMOTE_CACHE_ACTION=INVALIDATE_KEY_REQUIRED
```

This is an **illustrative log format**, not verbatim Ivy output. In real deployments, scripts can standardize these fields.

For jobs failing even after retry, save resolution logs and reports **without secrets**. Only save corrupted JARs as evidence if security policy permits; often artifact names, expected/actual hashes, and download logs suffice for diagnosis.

## 12. Common Failure Scenarios

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cache MISS on every job despite unchanged dependencies | Key hashes changing Java sources/commits, wrong cache path, missing save step | Hash only dependency-related inputs; verify `~/.ivy2/cache` path and save condition. |
| Cache HIT yet `ivy:resolve` re-downloads many files | Missing metadata in cache, changed resolver config, TTL refresh, mismatched Ivy cache path | Check settings, resolver logs, and actual cache path. |
| Cache HIT, `jar tf` fails | Corrupted/truncated JAR | Purge dedicated Ivy cache, clean resolve, verify digest. |
| Checksum mismatch even after cache purge | Upstream artifact changed, outdated manifest, proxy serving wrong bytes | Fail; inspect upstream source and independent manifest; do not auto-update checksums. |
| `ivy:retrieve` leaves old JAR versions in `lib/` | Retrieve target uncleaned or multiple targets write there | Clean properly and use `sync="true"` on a dedicated generated folder. |
| Compiles fail only on another runner | Incompatible cache/toolchain/OS, native dependency, or unpinned inputs | Separate keys by environment and verify dependencies/toolchain. |
| Cache corruption repeats every job despite recovery passing | Immutable remote snapshot under the same key keeps restoring | Bump cache namespace or delete bad entry with admin privileges. |
| Pipeline fails when dependency repo is down and cache misses | Caches are not guaranteed available; missing files cannot be fetched | Bounded network retries, monitor repository; never bypass validity checks. |
| Build gets slower after enabling cache | Oversized cache; restore/upload overhead exceeds savings | Narrow scope; avoid caching `build/` and unnecessary outputs. |
| Secrets appear in cache | Wrong directory scope cached | Move credentials to secrets; purge exposed snapshots per incident policy. |
| Two jobs write local cache concurrently and corrupt files | Contention on shared directory | Isolate cache per job or synchronize access deliberately. |

## 13. Lab Exercises: Triggering Cache Misses and Recovery

### Exercise A — Measuring Valid Cache Benefit

1. Prepare `ivy.xml` with pinned dependency versions and a verified `ci/dependencies.sha256`.
2. Run `ant clean resolve` with an empty cache and record elapsed time.
3. Re-run with the populated cache and identical inputs; record resolution time.
4. Compare artifact checksums across both runs and check whether any files were re-downloaded.

**Expected:** dependency outputs must match; speedups depend on network, metadata policies, and disk speed. Never treat faster execution as proof of content integrity.

### Exercise B — Changing Versions and Checking Keys

1. Update the dependency version in `ivy.xml` to another real release.
2. Update the checksum manifest after reviewing the new artifact.
3. Observe the key changing so the old cache is not restored by exact key.
4. Run resolve and compile; verify `lib/` holds the exact requested version.

**Expected:** dependency changes invalidate old snapshots at the key level.

### Exercise C — Corrupting the Cache in a Test Sandbox

On a runner/sandbox **dedicated to this exercise**, after one successful dependency fetch, back up and intentionally corrupt a JAR inside the cache directory solely for testing. Never modify shared team caches or production snapshots.

1. Run the restore/resolve/verify workflow.
2. Observe the checksum, JAR-read, or retrieve failure.
3. Verify cleanup deletes only the dedicated Ivy cache directory.
4. Observe a clean resolve running **once**.
5. Confirm re-fetched artifacts match the manifest; otherwise the pipeline stops.

**Expected:** a corrupted cache is never treated as valid simply because restore reported HIT.

### Exercise D — Simulating an Unavailable Source Repository

Point a test project's resolver to a temporarily unreachable mock repository. Start with an empty cache to observe the build fail, then restore connectivity. Never substitute unverified JARs just to make the job pass.

**Expected:** logs distinguish **cache miss**, **corrupted cache**, and **unavailable upstream source**.

### Exercise E — Immutable Cache Keys

In a test pipeline, seed a broken cache snapshot and run a job whose clean retry succeeds. Observe that saving cannot overwrite the existing key. Then bump the namespace from `ivy-v1` to `ivy-v2` and verify the job saves the healthy snapshot.

**Expected:** understand why local recovery and remote cache invalidation are distinct operations.

## 14. Decisions to Finalize Before Production Rollout

Before adopting this design across a team, agree on:

1. **Dependency mechanism:** does the project use Ivy or another tool? Which files are the dependency source of truth?
2. **Cache scope:** which cache directory may be purged and uploaded? Is it isolated from source, secrets, and build outputs?
3. **Key inputs:** tool versions, OS, descriptors, resolvers, checksum manifest, and cache policy version.
4. **Immutability policy:** are dependencies fully pinned or using `SNAPSHOT`/dynamic versions? Can the repository overwrite files at existing coordinates?
5. **Verification policy:** verify SHA-256, artifact catalog, and provenance using approved data.
6. **Recovery mechanism:** at most one local cache purge and re-resolve; repeated failures halt CI.
7. **Remote cache remediation:** immutable keys are bumped by namespace or purged via authorized controls.
8. **Trust boundaries:** runners, branches, fork PRs, native artifacts, credentials, and caches that could be tampered with.
9. **Observability:** log keys, hit/miss, checksum mismatches, recovery counts, and resolution durations.

### Self-Check Questions

- Why is an `actions/cache` HIT insufficient to trust dependencies for compilation?
- How does `~/.ivy2/cache` differ from the `lib/` directory populated by `ivy:retrieve`?
- Should the cache key change when `ivysettings.xml` or the Ivy version changes?
- Why does recomputing checksums from newly restored files defeat verification?
- If a clean re-fetch still fails checksum verification, should the build stop or continue?
- Why doesn't purging the local cache necessarily remove a broken snapshot stored on the CI service?
- When is offline cache usage acceptable, and what evidence of dependency contents is required?

## 15. Conclusion

Designing dependency caching for Apache Ant in CI/CD must prioritize **correct dependencies and reliable recovery** first. Ivy caches speed up resolution yet do not by themselves guarantee contents or versions. A trustworthy pipeline locks inputs, computes informative keys, restores conditionally, resolves and verifies checksums, builds only from validated artifacts, and provides a path to **purge a bad cache and re-fetch once** before failing clearly. When a remote cache under an immutable key is corrupted, invalidate the old key so failures do not repeat across future jobs.
