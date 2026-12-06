# Caching Dependencies and Distinguishing Them from Build Outputs

This lesson belongs to the **Building Java Applications** chapter of module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

Java projects often download many libraries and plugins during a build. Maven stores downloaded components in a local repository; Gradle maintains its dependency cache and Gradle Wrapper distributions in Gradle User Home. If every job starts with an empty directory, the pipeline repeatedly downloads the same dependencies.

GitLab CI/CD caching allows dependency data to be reused across runs. However, a dependency cache serves a different purpose from build outputs such as JAR files, WAR files, compiled classes, or test reports. Outputs that must be handed off between jobs must be saved as artifacts. Understanding this boundary keeps Java pipelines fast, reproducible, and reliable when handing build products to testing or release steps.

After this lesson, you will be able to:

- Identify the dependency cache directories for Maven and Gradle.
- Place cache directories inside the workspace so GitLab Runner can save and restore them.
- Choose cache keys based on manifests, lockfiles, or tool versions.
- Apply proper cache policies between cache-populating jobs and consumer jobs.
- Distinguish dependency cache, Gradle build cache, build output directories, and GitLab artifacts.
- Pass JAR/WAR files or reports to downstream jobs using `artifacts` and `needs`.
- Diagnose cache misses, stale caches, unshared caches, and write permission errors.

## 1. Dependency Caches and Build Outputs Serve Two Different Purposes

A Java pipeline produces several kinds of data. Not every kind should be stored with the same mechanism.

| Data | Examples | Appropriate Mechanism | Reason |
|---|---|---|---|
| Downloaded dependencies | Maven libraries in `.m2/repository`, Gradle modules in `caches/modules-2` | cache | Re-downloadable from repositories; reusing saves time. |
| Downloaded build tools | Gradle Wrapper distributions in `wrapper/dists` | cache | Avoids re-downloading the same Gradle distribution. |
| Build outputs | `target/app.jar`, `build/libs/app.jar` | artifacts | Deliverables meant for handoff or download. |
| Compiled classes | `target/classes`, `build/classes` | Usually not cached like dependencies; rebuild or package as artifacts if specifically needed | Outputs depend on source code, compiler, configuration, and build environment. |
| Test reports | JUnit XML, coverage reports | `artifacts:reports` and/or `artifacts:paths` | Results must be retained for GitLab display or downstream use. |
| Credentials | `settings.xml`, `gradle.properties` containing tokens | Secret/CI/CD variables | Never place credentials inside caches or artifacts. |

**Cache is a performance optimization.** A cache may not exist, may be evicted, may not be shared between Runners, or may be incompatible with the current run. Jobs must still succeed on a cache miss by downloading dependencies or regenerating needed data.

**Artifacts are saved outputs meant for post-build use.** Artifacts are bound to jobs and pipelines and can be downloaded or passed to subsequent jobs. When a test job needs a JAR produced by a build job, use artifacts.

~~~mermaid
flowchart TD
    A[Java job starts] --> B[Restore dependency cache]
    B --> C{Matching cache exists?}
    C -->|Yes| D[Reuse downloaded dependencies]
    C -->|No| E[Download dependencies from repository]
    D --> F[Maven or Gradle build]
    E --> F
    F --> G[Generate JAR/WAR and reports]
    G --> H[Upload GitLab artifacts]
    H --> I[Downstream job downloads artifact to test or release]
~~~

Do not use cache in place of artifacts when passing build products between jobs. Caching does not guarantee a downstream job receives the exact file created by the previous job.

## 2. Maven: Caching the Local Repository

Maven downloads dependencies, plugins, and related metadata into a local repository. By default, the local repository lives in `.m2/repository` under the home directory of the account running Maven.

In GitLab CI, the default home directory of a container or Runner user may be outside the project workspace. GitLab cache only archives relative paths inside the project workspace. Therefore, configure Maven to use a local repository inside `CI_PROJECT_DIR`.

Example:

~~~yaml
stages:
  - build

maven_package:
  stage: build
  image: maven:3.9.9-eclipse-temurin-21
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" package
  artifacts:
    paths:
      - target/*.jar
    expire_in: 1 week
~~~

In this example:

- `mvn` runs with its local repository placed at `.m2/repository/` inside the workspace.
- GitLab restores and saves `.m2/repository/` according to the cache key.
- `pom.xml` drives the cache key based on the project's declared dependencies and plugins.
- Maven produces the JAR under `target/`; the JAR file is uploaded as an artifact.

Maven still resolves and validates dependencies according to the POM. The cache only lets it reuse already-downloaded files; it does not replace dependency declarations or Maven's verification rules.

### Choosing a Cache Key for Maven

Two common approaches:

**Key by branch:**

~~~yaml
cache:
  key: "maven-$CI_COMMIT_REF_SLUG"
  paths:
    - .m2/repository/
  policy: pull-push
~~~

Each branch has its own cache. This reduces the chance of branches overwriting one another's cache, though new branches may re-download dependencies.

**Key by POM content:**

~~~yaml
cache:
  key:
    prefix: maven
    files:
      - pom.xml
  paths:
    - .m2/repository/
  policy: pull-push
~~~

GitLab generates a key from the contents of the specified files. When the POM changes, the key changes and the stale cache is no longer used as the primary cache. Branches sharing an identical POM can reuse the same cache if they have access to it.

For multi-module Maven projects, account for child module POMs and related dependency management files. If only the root POM is hashed while a child POM changes, the key may not update as expected. Use an appropriate file pattern in `cache:key:files` (up to two files or patterns), or choose a branch-based key if the manifest layout cannot fully represent the dependency graph.

### Maven Snapshots and Mutable Dependencies

Maven may use `SNAPSHOT` versions, version ranges, or repository metadata that change over time. A cached local repository might hold a previously downloaded copy. Manage versions and dependency update policies explicitly; when you need to check for fresh snapshots, deliberately pass Maven flags such as `-U`. Do not wipe the entire cache after every build failure.

Do not cache `settings.xml` files containing server credentials. If Maven needs to authenticate against a private repository, generate the config file from CI/CD variables or a secret provider during job execution and keep it out of caches and artifacts.

## 3. Gradle: Caching Dependencies and Gradle Wrapper

Gradle stores downloaded dependencies in Gradle User Home, typically `.gradle` under the user's home directory. Gradle Wrapper also downloads Gradle distributions into `wrapper/dists`.

So GitLab can cache these directories, place `GRADLE_USER_HOME` inside the project workspace:

~~~yaml
gradle_build:
  stage: build
  image: gradle:8.10.2-jdk21
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      prefix: gradle
      files:
        - "**/*.lockfile"
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/caches/modules-2/
      - .gradle/wrapper/dists/
    policy: pull-push
  script:
    - ./gradlew --no-daemon clean build
  artifacts:
    paths:
      - build/libs/*.jar
    expire_in: 1 week
~~~

Cached paths in the example:

- `.gradle/caches/modules-2/`: dependency metadata and artifacts downloaded by Gradle.
- `.gradle/wrapper/dists/`: downloaded Gradle Wrapper distributions.

`GRADLE_USER_HOME` is moved into the workspace so these paths fall within the scope GitLab Runner can cache. `gradle-wrapper.properties` identifies the Gradle Wrapper version; lockfiles ensure the key changes when locked dependencies change. If the project does not use dependency locking, choose the actual build scripts and settings files that govern the dependency graph.

The `**/*.lockfile` pattern is useful when lockfiles exist across multiple modules. Adjust patterns to match your repository structure and check cache key logs to confirm the right files are included in the key.

### Avoid Caching the Entire `build` Directory by Default

Gradle writes task outputs into each project or module's `build/` directory. For example:

- `build/classes/`: compiled classes.
- `build/resources/`: processed resources.
- `build/libs/`: JAR or WAR files.
- `build/reports/`: test or analysis reports.

These are build outputs. If a downstream job needs the JAR file, upload `build/libs/*.jar` as an artifact. Do not add all of `build/` to the dependency cache just to expose products to later jobs.

Gradle also has its own **build cache** to reuse task outputs. This feature differs from the dependency cache:

- The dependency cache retains libraries and metadata downloaded from repositories.
- The Gradle build cache retains reusable task outputs when task inputs match.
- GitLab artifacts store a job's output files for downstream jobs or users to download.

When `--build-cache` is enabled, Gradle can use a local or remote build cache depending on configuration. Manage this cache intentionally and keep it separate from dependency cache paths if your goal is only to reuse downloaded libraries.

## 4. Comparing Dependency Cache, Gradle Build Cache, and GitLab Artifacts

These three mechanisms are often confused because all of them can save time or preserve files.

| Mechanism | What It Stores | Scope | Can It Replace Deliverable Artifacts? |
|---|---|---|---|
| GitLab dependency cache | Maven/Gradle libraries, Wrapper distributions, reproducible data | Across jobs/pipelines sharing the same key and cache backend | No |
| Gradle build cache | Task outputs Gradle determines are reusable | Across Gradle runs via local/remote build cache | No |
| GitLab artifacts | JAR/WAR files, reports, deliverable files | Bound to a job/pipeline, downloaded by downstream jobs or users | Yes, for file handoff |

For example, a Maven job creates `target/app.jar`. This file is a build product; use `artifacts:paths` to save it. Downloaded libraries reside in `.m2/repository/`; use `cache:paths` to reuse them. The two directories have different lifecycles and purposes.

With Gradle, do not confuse `build/` with `.gradle/caches/`. `build/` normally holds project outputs; `.gradle/caches/modules-2/` holds downloaded dependencies. If Gradle build caching is enabled, it uses its own storage inside Gradle User Home or a remote cache.

## 5. Using Artifacts to Pass JARs to the Next Job

Example of Maven building a JAR and passing it to a smoke test job:

~~~yaml
stages:
  - build
  - test

maven_package:
  stage: build
  image: maven:3.9.9-eclipse-temurin-21
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" package
  artifacts:
    name: "java-app-$CI_COMMIT_SHORT_SHA"
    paths:
      - target/app.jar
    expire_in: 1 week

smoke_test:
  stage: test
  image: eclipse-temurin:21-jre
  needs:
    - job: maven_package
      artifacts: true
  script:
    - test -f target/app.jar
    - java -jar target/app.jar --smoke-test
~~~

In this example, `maven_package` uploads the JAR as an artifact. `smoke_test` uses `needs` with `artifacts: true` to download the build job's artifact before running its script. Artifact paths are relative to the project directory; update `target/app.jar` and smoke test arguments to match your application's actual filename and startup flags.

With Gradle, the handoff looks similar:

~~~yaml
gradle_package:
  stage: build
  image: gradle:8.10.2-jdk21
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      prefix: gradle
      files:
        - "**/*.lockfile"
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/caches/modules-2/
      - .gradle/wrapper/dists/
    policy: pull-push
  script:
    - ./gradlew --no-daemon clean build
  artifacts:
    paths:
      - build/libs/*.jar
    expire_in: 1 week
~~~

The downstream job can declare `needs` to fetch the artifact from `gradle_package`. You do not need to cache `build/libs/` to pass JARs between jobs.

### Artifacts Have an Expiration Time

Set `expire_in` according to how long the deliverable needs to be kept. Artifacts can expire and be deleted per GitLab's retention policy. If a file needs long-term distribution, publish it to a package registry or an appropriate release store; do not rely on caches or temporary artifacts as permanent release storage.

## 6. Cache Policy: Which Jobs Write and Which Only Read?

GitLab supports three common values for `cache:policy`:

| Policy | When Job Starts | When Job Finishes |
|---|---|---|
| `pull-push` | Restores cache if found | Uploads cache under the job's key |
| `pull` | Restores cache if found | Does not upload |
| `push` | Does not restore cache | Uploads cache |

The default is `pull-push`. If multiple jobs share the same key and all upload, they can overwrite each other's archives. A safer pattern is to have one job populate or update the cache while consumer jobs only pull it:

~~~yaml
prepare_maven_cache:
  stage: build
  image: maven:3.9.9-eclipse-temurin-21
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" dependency:go-offline

maven_tests:
  stage: test
  image: maven:3.9.9-eclipse-temurin-21
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull
  script:
    - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" test
~~~

The preparation job downloads dependencies first and uploads the cache. The test job only restores the cache without re-uploading the archive. `dependency:go-offline` pre-downloads dependencies and plugins that may be needed; Maven may still need to fetch components triggered by specific profiles or plugins during the actual build.

This is an illustrative pattern. In smaller projects, it is often simpler to combine this into a single `mvn package` job that both fetches dependencies and produces the artifact. Avoid adding a dedicated cache-prep job if coordination overhead outweighs the benefit.

## 7. Cache Keys Must Reflect Dependencies and Toolchain

The cache key determines which archive gets restored. A key that is too broad can cause a job to use incompatible data; a key that is too granular can cause frequent cache misses and lower reuse.

Factors that can affect the dependency cache:

- Dependency manifest files: `pom.xml`, `build.gradle`, `build.gradle.kts`.
- Lockfiles: Maven lacks a standard default lockfile like Gradle; Gradle dependency lockfiles pin resolved versions.
- Tool versions: Maven/Gradle Wrapper, JDK, or build plugins when they affect cache contents.
- Operating system and architecture: important for native dependencies or platform-specific binaries.
- Repositories/profiles: repository configuration can change dependency sources and sets.

Example cache key with a runtime prefix:

~~~yaml
cache:
  key:
    prefix: "gradle-jdk21"
    files:
      - "**/*.lockfile"
      - gradle/wrapper/gradle-wrapper.properties
  paths:
    - .gradle/caches/modules-2/
    - .gradle/wrapper/dists/
~~~

When the Wrapper version or lockfiles change, the key changes as well. This separates caches by matching dependency/toolchain sets.

If you do not use lockfiles, ensure the key reflects the build scripts that actually determine dependencies. For example, a simple project can hash `build.gradle.kts` and `settings.gradle.kts`. In multi-project builds, account for build scripts in submodules. `cache:key:files` supports up to two files or patterns; for more complex layouts, use a different key strategy or maintain a clear representative manifest/lockfile.

Do not place tokens or passwords in cache keys. Keys often appear in logs and are not a secret-protection mechanism.

## 8. A Cache Miss Must Not Break the Build

Caches may be evicted, Runners may switch machines, or the cache backend may not have an archive yet. In those cases, Maven/Gradle must download dependencies on their own and complete the build.

A Maven job can use:

~~~yaml
script:
  - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" package
~~~

A Gradle job can use:

~~~yaml
variables:
  GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
script:
  - ./gradlew --no-daemon build
~~~

Do not pass `--offline` if the job might run on a cache miss. Maven `-o` or Gradle `--offline` requires dependencies to be present locally and will fail on a fresh Runner without a cache. Only enable offline mode in jobs where you have guaranteed dependencies are fully staged with a reliable fallback.

If the log prints `cache not found`, that may just be a normal cache miss. If the log shows failure connecting to the cache server, downloading the archive, or extracting it, investigate the cache backend, access permissions, and Runner configuration.

## 9. Avoid Caching Inappropriate or Sensitive Data

Only cache directories that are reproducible and worth reusing. Never cache the entire home directory or the entire project workspace.

Pay special attention:

- Do not cache `.m2/settings.xml` or Maven config files containing credentials.
- Do not cache `gradle.properties` if it contains tokens, passwords, or sensitive repository details.
- Do not cache `.env` files, private keys, `kubeconfig`, or deployment credentials.
- Do not share a cache between jobs running untrusted code and jobs with access to production secrets.
- Do not use cache as the sole source for release JAR/WAR files.

GitLab can isolate protected and non-protected caches according to project policy. Keep this boundary intact when caches hold data produced by pipelines with different trust levels. Do not disable cache separation just to raise the cache hit rate.

## 10. Troubleshooting Cache Issues in Java Projects

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| Maven re-downloads all dependencies every run. | Local repository is outside the workspace or cache path is wrong. | Set `maven.repo.local` to `CI_PROJECT_DIR/.m2/repository` and cache that exact folder. |
| Gradle re-downloads the Wrapper every run. | `GRADLE_USER_HOME` is outside the workspace or `wrapper/dists` is missing. | Set `GRADLE_USER_HOME` inside the project and include `.gradle/wrapper/dists/`. |
| Gradle re-downloads libraries even though Wrapper is cached. | Cached only wrapper distribution, missing `caches/modules-2`. | Add the proper dependency cache directory. |
| Cache key changes unexpectedly. | Hashed manifest/lockfile changed or key file does not exist. | Verify files listed in `cache:key:files` and inspect the generated key in logs. |
| New dependencies are not picked up after editing POM/build script. | Key does not reflect dependency manifest or cache key is too broad. | Include relevant manifests or scope key by branch/toolchain. |
| Job fails when cache is absent. | Build runs in offline mode or script assumes dependencies exist. | Remove offline mode in jobs that may miss cache; let Maven/Gradle download dependencies. |
| JAR is missing in a downstream job. | JAR only existed in the prior job's workspace without an artifact upload. | Declare `artifacts:paths` and `needs:artifacts` on the receiving job. |
| Cache upload is overwritten by another job. | Multiple jobs with the same key use `pull-push`. | Designate one writer; have consumers use `policy: pull`. |
| `Permission denied` when writing cache. | Account running Maven/Gradle lacks write permission to workspace or cache path. | Check user, ownership, and directory permissions; grant minimal required permissions. |
| Cache contains credentials. | Cache path is too broad or accidentally includes config files. | Narrow `paths` and move secrets to CI/CD variables or a secret provider. |

When reviewing logs, separate three phases: cache restoration, Maven/Gradle execution, and cache/artifact upload. If the job downloaded dependencies successfully but failed uploading the cache, the root cause is in the storage step rather than Maven or Gradle.

## 11. Workflow for Designing a Java Pipeline with Cache and Artifacts

When designing a Maven or Gradle pipeline:

1. **Identify tools:** check Maven Wrapper/Gradle Wrapper and the required JDK version.
2. **Identify dependency directories:** Maven local repository or Gradle dependency cache and Wrapper distributions.
3. **Move cache into workspace:** configure `maven.repo.local` or `GRADLE_USER_HOME` inside `CI_PROJECT_DIR`.
4. **Choose keys:** use manifests/lockfiles and appropriate toolchain prefixes; ensure dependency changes rotate the key when needed.
5. **Keep paths narrow:** cache only reusable dependency and tool directories; do not cache all of `target/` or `build/`.
6. **Choose policies:** cache-populating/updating jobs use `pull-push`; consumer jobs use `pull` where appropriate.
7. **Produce build outputs:** run `mvn package` or `./gradlew build`.
8. **Upload artifacts:** save JAR/WAR files, reports, or deliverables with `artifacts:paths` and `artifacts:reports`.
9. **Connect jobs:** use `needs` with `artifacts: true` so test or release jobs receive the exact outputs.
10. **Test a cache miss:** run with a fresh key to confirm the build still downloads dependencies and succeeds.
11. **Verify security and retention:** never cache secrets; set `expire_in` for artifacts and follow retention policies.

## 12. Self-Check

**Scenario 1:** Maven downloads dependencies into `~/.m2/repository`, but GitLab Runner does not upload the cache. What needs to change?

Answer: place the local repository inside the project workspace, e.g. `-Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository"`, then declare `.m2/repository/` in `cache:paths`.

**Scenario 2:** Gradle Wrapper is re-downloaded on every pipeline while dependencies are already cached. Which directory might be missing?

Answer: `.gradle/wrapper/dists/`. That is where Gradle Wrapper stores downloaded Gradle distributions.

**Scenario 3:** One job produces `build/libs/app.jar`, and a deploy job in a later stage needs that file. Should you use cache or artifacts?

Answer: artifacts. The JAR is a build output that must be handed off between jobs. Declare `artifacts:paths` on the build job and `needs:artifacts` on the deploy job.

**Scenario 4:** Why should you avoid caching all of `target/` or `build/` as a dependency cache?

Answer: those directories hold outputs that depend on source code and build configuration, which may be stale or incompatible with the current run. Use artifacts to store deliverables meant for handoff; let Maven/Gradle regenerate build outputs as needed.

**Scenario 5:** A Gradle job uses `--offline` and fails on a brand-new Runner with no cache. How should you fix this?

Answer: remove offline mode from jobs that can encounter cache misses so Gradle can download dependencies. Use offline mode only when dependencies are fully staged and guaranteed to be present.

**Scenario 6:** Two Maven jobs run in parallel with the same cache key and both upload caches. What is the risk?

Answer: the two jobs can overwrite each other's cache archives. Choose one job as the writer with `pull-push` and set the other job to `pull` if it only needs to read the cache.

Dependency caching prevents Maven and Gradle from re-downloading libraries, while artifacts preserve build products for downstream testing or release. With proper directories, keys, policies, and security boundaries, a Java pipeline can reuse dependencies efficiently while reliably producing and handing off JAR/WAR files.

## References

- [GitLab CI/CD caching](https://docs.gitlab.com/ci/caching/)
- [GitLab CI/CD artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [Maven Local Repository](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Gradle Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html)
- [Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle User Home](https://docs.gradle.org/current/userguide/gradle_directories.html)
