# Distinguishing Acceleration Caches from Deliverable Output Artifacts

In CI, both caches and artifacts can contain files produced during a build. Because of this, the two concepts are often used interchangeably. However, their purposes differ:

- **Caches** reduce repeated work. Builds can reuse downloaded dependencies or generated task outputs when conditions match.
- **Deliverable artifacts** are outputs that a job, stage, pipeline, or user needs to receive for next steps, testing, deployment, release, or archival.

For example, Gradle can cache the output of a compilation task so subsequent builds do not recompile. Yet the JAR file that needs to move from the build job to the integration test or release job must be packaged and uploaded as a pipeline artifact. The mere fact that a file appeared in a cache does not guarantee a downstream job can download that exact file.

In a reliable pipeline, caching is a performance optimization mechanism; artifacts are the mechanism for exchanging and handing off results.

## 1. Distinguishing by Purpose

Start with the question: why is this file being stored?

If the goal is avoiding repeated computation or dependency downloads, it is a cache. If the goal is transferring a specific result to another job, keeping a run's output for download, or releasing it to users, it is an artifact.

| Criterion | Acceleration Cache | Deliverable Artifact |
|---|---|---|
| Goal | Save time and resources | Transfer or retain specific outputs |
| Common data | Dependencies, reproducible task outputs, intermediate data | JAR, WAR, ZIP, installer, reports, packages, deployment files |
| Identification | Cache key/fingerprint from inputs and configuration | Artifact name, build/run ID, version, commit, or release |
| When absent | Recompute or re-download from source | Pipeline must build or fetch the artifact from storage |
| Lifecycle | Subject to eviction, expiration, or replacement | Follows pipeline/repository retention and archival policy |
| Downstream purpose | Speeds up output creation steps | Handed-off input for subsequent steps |
| Nature | Reproducible when needed | Needs clear version and provenance identification |
| Example | Gradle build cache, dependency cache, CI cache | JAR uploaded by the build job for the deploy job to download |

A file can be a task output and simultaneously stored in a cache. However, that does not turn a cache into an artifact handoff channel. For another job to consume a file intentionally, the pipeline needs an explicit upload, publish, or artifact exchange step.

## 2. Storage Layers Commonly Lumped Together as "Cache"

In CI using Gradle, at least three common caching mechanisms exist:

1. **Gradle dependency cache** stores metadata and resolved/downloaded dependency artifacts.
2. **Gradle build cache** stores outputs of cacheable tasks by cache key.
3. **CI cache** is a CI platform feature saving directories or data between job runs, commonly used for Gradle User Home or package manager caches.

Beyond those three lies **CI artifact storage**, which stores output files from a pipeline run for other jobs or users to download.

| Mechanism | Managed By | Example Data |
|---|---|---|
| Dependency cache | Gradle | JARs from Maven repositories, module metadata |
| Build cache | Gradle | Compile task outputs, generated files, archives if task is cacheable |
| CI cache | CI platform and workflow config | Gradle User Home, tool cache directories |
| CI artifact | CI platform and pipeline | JAR/WAR/ZIP, test reports, installers, release config files |

### Dependency Cache Is Not a Release Artifact

Suppose Gradle downloads a library:

~~~groovy
dependencies {
    implementation 'org.example:logging-client:3.1'
}
~~~

The `logging-client` JAR is a dependency consumed by the build. It is stored in the dependency cache so future resolutions can reuse it. It is neither an application JAR created by the project nor a release artifact of the application.

### Build Cache Is Not Release Storage

A project task may produce:

~~~text
app/build/libs/app-1.0.0.jar
~~~

If the corresponding task is cacheable, Gradle can store its output in the build cache. The cache entry is used when a task with a matching cache key needs to restore its output. To pass the JAR to a deploy job or provide it to users, the pipeline still needs to upload the artifact or publish it to an appropriate repository.

### CI Cache Is Not CI Artifact

One workflow may cache the Gradle directory to reduce dependency download times. Another workflow needs the JAR file from the build job. These two goals require two distinct storage steps: caching for speed, artifacts for handoff.

## 3. Data Flow in a Pipeline

A pipeline can be visualized as follows:

~~~text
                    CI pipeline
                         |
                         v
                   Build job
                         |
            +------------+-------------+
            |                          |
            v                          v
     Restore caches              Checkout source
            |                          |
            +-------------+------------+
                          |
                          v
                    Run Gradle
                          |
             +------------+------------+
             |                         |
             v                         v
       Cache task output          Create deliverables
       for reuse later            JAR / ZIP / reports
                                       |
                                       v
                               Upload CI artifacts
                                       |
                       +---------------+---------------+
                       |                               |
                       v                               v
                 Test job                         Deploy job
                 Download JAR                    Download JAR
                       |                               |
                       v                               v
                Run integration tests             Deploy exact build
                       |                               |
                       v                               v
                 Test reports                     Release record
~~~

Caches can be restored at the start of the build job and updated after the build. Artifacts are produced once tasks create deliverable files; downstream jobs download the exact artifact of the run or release they depend on.

If a test job only needs source code and rebuilds on its own, it can run Gradle independently and use caches. If the test job must test the exact JAR built in the prior job, it must download that JAR artifact. The two approaches carry different guarantees.

## 4. What Is an Artifact in a CI Context?

In CI, an **artifact** is typically a file or directory produced by a job and saved by the CI platform linked to a pipeline run, workflow run, or build number.

Examples:

- JAR/WAR produced by Gradle.
- ZIP/TAR containing a distribution.
- Native executable or installer.
- HTML/XML test reports.
- Coverage reports.
- SBOM or checksum files.
- Signed packages.
- Metadata files describing commit, version, and build.

Artifacts can be:

- Downloaded by another job in the same pipeline.
- Downloaded by developers or QA.
- Fed into a deploy step.
- Retained as release evidence.
- Attached to a release record.
- Handed off to another publishing or distribution system.

Artifacts are usually identified by name and run/build metadata. Example:

~~~text
artifact: app-package
run: 1842
commit: 8f31c2a
files:
  - app-1.0.0.jar
  - checksums.txt
  - build-info.json
~~~

This illustrative structure shows that an artifact has explicit provenance and a concrete file list. Artifact names and metadata should be designed so recipients know precisely which output they are downloading.

## 5. Producing Deliverable Outputs with Gradle

Gradle tasks producing project outputs usually write into the project's build directory. For example, the Java plugin creates JARs:

~~~groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'
~~~

Run:

~~~shell
./gradlew :app:jar
~~~

Outputs typically reside under:

~~~text
app/build/libs/
~~~

If using the Spring Boot plugin, the task creating an executable archive is usually `bootJar`. With the `application` plugin, there may be distribution ZIP/TAR tasks. Exact task names and outputs depend on plugins and actual configuration.

Common tasks:

| Task | Typical Output |
|---|---|
| `jar` | Library/application JAR |
| `war` | WAR |
| `bootJar` | Executable Spring Boot JAR |
| `distZip` | ZIP distribution |
| `distTar` | TAR distribution |
| `test` | Test results and reports |
| `jacocoTestReport` | Coverage report if JaCoCo is configured |
| `assemble` | Artifacts to assemble per plugins |
| `build` | Verification and assembly tasks per plugin lifecycle |

Do not assume every project produces identical filenames or uses identical tasks. Inspect the project's tasks and archive configurations.

### Producing Outputs with Stable Names/Versions

Example JAR configuration:

~~~groovy
tasks.named('jar', Jar) {
    archiveBaseName = 'orders-service'
    archiveVersion = project.version.toString()
    archiveClassifier = ''
}
~~~

With this configuration, the archive name derives from project version and archive properties. On release, the version should reflect the released version. Do not force deploy jobs to guess filenames from an ambiguous pattern if the build can create multiple archives.

### Two Different Handoff Boundaries

If one Gradle task needs another task's output, wire the output provider into the input. If a CI job needs a file after the build job finishes, use the CI platform's artifact upload/download.

- Within the same Gradle build: task input/output providers and the task graph.
- Between CI jobs/runs: CI artifact storage and job dependencies.

## 6. Uploading Artifacts After Building

Once Gradle creates outputs, the pipeline must specify which files are saved as artifacts.

Generic workflow structure example:

~~~yaml
jobs:
  build:
    steps:
      - checkout-source
      - restore-gradle-cache
      - run: ./gradlew :app:clean :app:assemble
      - upload-artifact:
          name: app-package
          path: app/build/libs/*.jar
          retention: 14 days
~~~

This is pseudocode describing the flow, not universal syntax across all CI providers. Action names, path syntax, retention, and access permissions depend on the CI platform.

The key point is that uploads must point to actual build outputs. If tasks write files elsewhere, patterns must match configuration. If a glob matches multiple files, intentionally verify which files are being handed off.

### Upload Only Files Needed by Next Steps

Uploading the entire `build` directory is rarely necessary. The `build` directory can contain:

- Class files and generated sources.
- Temporary files.
- Intermediate outputs.
- Caches/local state.
- Test results.
- Multiple archives or non-deliverable outputs.

Explicitly pick deliverables and reports to retain. Small, clearly named, metadata-tagged artifacts are easier to manage.

Example release artifact:

~~~text
release-package/
  orders-service-1.0.0.jar
  checksums.sha256
  build-info.json
~~~

A test evidence artifact can be separated:

~~~text
test-evidence/
  test-results/
  test-report/
  coverage/
~~~

Separating release packages from test evidence helps downstream jobs and reviewers understand each artifact's purpose.

## 7. Downloading and Using Artifacts in Downstream Jobs

A downstream job must declare a dependency on the artifact-producing job and download the corresponding artifact.

Generic flow example:

~~~yaml
jobs:
  build:
    steps:
      - run: ./gradlew :app:assemble
      - upload-artifact:
          name: app-package
          path: app/build/libs/app.jar

  integration-test:
    needs: build
    steps:
      - download-artifact:
          name: app-package
      - run: run-integration-tests-against-downloaded-app

  deploy:
    needs: integration-test
    steps:
      - download-artifact:
          name: app-package
      - run: deploy-downloaded-app
~~~

This is pseudocode; use exact syntax for your CI provider. Integration test and deploy jobs download the already-built artifact so they test and deploy the exact same binary.

### Why Deploy the Exact Tested Artifact?

If the integration test job rebuilds from source, it may create a binary differing from the build job's binary due to:

- Dynamic dependencies or changing versions.
- Different environment or build properties.
- Different toolchains.
- Different source checkout.
- Changed build scripts or generated inputs.
- Running at a different timestamp and embedding different metadata.

When testing and deployment use the exact same artifact, the pipeline can prove that the deployed binary is the exact binary verified by earlier checks.

This is the **artifact promotion** principle: build once, verify, then move the exact same artifact across environments.

## 8. Cache Keys and Artifact Identity Solve Two Different Problems

Caches need a key to determine reusable data. Artifacts need an identity so recipients know precisely which file is being handed off.

### Cache Keys

Cache keys typically reflect factors affecting cache contents:

- OS or architecture when outputs depend on the environment.
- Gradle Wrapper version.
- JDK/toolchain.
- Dependency lockfiles or version catalogs.
- Build logic/task implementations.
- Source/input fingerprints per build cache mechanisms.
- Options affecting outputs.

Example CI cache key used to keep a Gradle dependency cache might rely on OS and lockfiles:

~~~text
gradle-dependencies-linux-jdk21-lock-v3
~~~

This example only illustrates naming. Real keys depend on the cache action and cached data. Keys that are too broad risk incompatible contents; keys that are too narrow reduce cache hits.

### Artifact Identity

Artifacts should carry meaningful metadata for the build run:

~~~text
name: orders-service
version: 1.0.0
commit: 8f31c2a
build-run: 1842
platform: linux-x64
~~~

Never use a cache key as a release version. Cache keys can change for optimization reasons and may not uniquely represent a single release. Versions and build identities must follow artifact/release policy.

| Cache Key Answers | Artifact Identity Answers |
|---|---|
| Can this data be reused for the current task/inputs? | Which build/release produced this output? |
| Are inputs and configuration compatible? | Which commit, version, and pipeline run does this file belong to? |
| Is there a cache hit? | Is the recipient using the exact deliverable binary? |

## 9. Cache Misses Do Not Mean Lost Artifacts

Caches can be deleted, expired, or evicted. On a cache miss, Gradle or CI must recompute or re-download needed data. That may slow down the build, yet it should never lose released deliverables.

Artifact storage has its own retention. If an artifact expires without being published to a long-term repository, the pipeline may no longer be able to download it. Therefore, release artifacts must be stored in locations whose lifecycle fits distribution and audit policies.

### Lifecycle Comparison

| Event | Cache | Artifact |
|---|---|---|
| Expiration/eviction | Can be deleted and recreated | Can be deleted per retention |
| Rebuild | Can create a new cache entry | Can create a new artifact with new run/version |
| Reuse across jobs | Only when key/scope/permissions match | When jobs download the artifact for a specific run or release |
| Used as release evidence | Should not rely on caches | Suitable when properly retained and identified |
| Not found | Recompute or re-download dependencies | Must rebuild or fetch from another repository/archive |

A well-designed pipeline does not rely on cache survival to retain release files. Release artifacts must be published or stored in repositories with appropriate retention.

## 10. Caching Dependencies in CI

CI caches are often used to persist Gradle User Home across runs. For example, a workflow might cache:

~~~text
GRADLE_USER_HOME/
  caches/
  wrapper/
~~~

This can reduce time spent downloading Gradle distributions, dependency metadata, and JARs. However, not all contents inside Gradle User Home should be cached or shared under the same policy. Gradle manages internal caches and may handle locks, versions, or user-specific data.

### Choosing What to Cache

A workflow can cache Gradle dependency data and Wrapper distributions using appropriate cache keys. Avoid putting release outputs or the entire workspace into a shared cache key when the goal is handing off artifacts.

Caching the entire `build` directory can cause issues:

- Stale outputs are mistakenly reused.
- Environment-dependent generated files are improperly reused.
- Multiple jobs overwrite or collide.
- Caches grow too large.
- Hard to tell which commit produced which output.
- Bypasses Gradle's task graph or task input/output contracts.

Prefer Gradle's build cache for cacheable task outputs; use CI caches for dependency/tool data per platform guidelines; use CI artifacts to hand off deliverables.

### Cache Keys with Fallbacks

Some CI providers support restore keys/prefixes. This fetches the closest cache if the exact key does not exist. This helps dependency caches, provided you verify whether restored contents are safe to reuse.

For release artifacts, never use fallback caches to find "a similar JAR file." Releases must retrieve the exact artifact tied to an approved run/version.

## 11. Gradle Build Cache in CI

Gradle's build cache lets multiple CI runs reuse task outputs when cache keys match. Enable via:

~~~shell
./gradlew build --build-cache
~~~

Or:

~~~properties
org.gradle.caching=true
~~~

A remote build cache can be configured in settings:

~~~groovy
buildCache {
    remote(HttpBuildCache) {
        url = uri('https://cache.example.internal/')
        push = false
    }
}
~~~

In this example, builds can read from the remote cache service without pushing entries. Trusted CI jobs can be granted push access per organizational policy.

### Can the Build Cache Store Archive Task Outputs?

An archive task can be cached if its task type and configuration permit it, outputs derive strictly from declared inputs, and cache policy allows it. Yet even when an archive output resides in the build cache, the release job still needs to obtain the exact archive and upload/publish it as a deliverable.

The build cache answers: "Can an equivalent output for this task be restored?" Artifact handoff answers: "Which exact file is delivered to the next job or recipient?"

### Never Rely on Caches to Locate Release Paths

If a deploy job needs a JAR file, it should receive it via artifact download or a repository. It should never dig inside the Gradle cache directory, as that is an internal cache implementation detail rather than a release contract.

## 12. Publishing to a Repository vs. Uploading CI Artifacts

There are two common handoff patterns:

1. **CI artifact upload:** saves files attached to a pipeline run for other jobs or users to download.
2. **Repository publish:** publishes packages to a Maven/Ivy repository, container registry, package registry, or distribution store.

With the Gradle Maven Publish plugin:

~~~groovy
plugins {
    id 'maven-publish'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            groupId = 'com.example'
            artifactId = 'orders-service'
            version = project.version.toString()
        }
    }

    repositories {
        maven {
            url = uri(layout.buildDirectory.dir('repo'))
        }
    }
}
~~~

This example publishes to a local repository under the build directory to illustrate structure. In real environments, target repositories and credentials must be configured per release policy.

Publish tasks have side effects on repositories and should not be treated as ordinary cacheable tasks. A cache hit cannot substitute for pushing a package to the target repository.

### Choosing Storage by Lifecycle

| Need | Suitable Location |
|---|---|
| Another job in the same workflow needs files | CI artifact storage |
| QA needs to download files from a run | CI artifact storage |
| Retaining test reports for later review | CI artifact storage or report store |
| Distributing libraries to other projects | Maven/Ivy/package repository |
| Releasing container images | Container registry |
| Long-term storage of binary releases | Release repository or artifact repository |
| Speeding up compiles across builds | Gradle remote build cache |

Do not use CI artifact storage as a long-term package repository if platform retention does not meet requirements. Conversely, do not publish temporary build files into release repositories.

## 13. Handing Off Multiple Output Types

A build often produces multiple files. Separate deliverables from evidence:

~~~text
app/build/
  libs/
    app-1.0.0.jar
  reports/
    tests/
      test/
        index.html
  test-results/
    test/
      TEST-*.xml
  distributions/
    app-1.0.0.zip
~~~

A pipeline might create two artifacts:

- **app-package:** JAR/ZIP needed for deployment.
- **test-evidence:** test reports and coverage reports needed for QA/audits.

Avoid uploading the entire build directory by default. Determine which files downstream actually needs, which are strictly diagnostic, and which need not be kept.

### Naming Artifacts Clearly

Artifact names should describe their contents and distinguish platforms/variants when needed:

~~~text
orders-service-linux-x64
orders-service-windows-x64
test-evidence-unit
test-evidence-integration
release-manifest
~~~

If a pipeline builds multiple variants, artifact names must not be vague like `output` or `build`. Include version/commit/run ID in metadata or artifact names per the CI provider's capabilities.

## 14. Creating Manifests and Checksums for Artifacts

Artifacts need identification and verification. Metadata files can contain:

- Product/module name.
- Version.
- Commit SHA.
- Pipeline run/build number.
- Build timestamp if policy permits.
- Java/Gradle version.
- Platform/architecture.
- File list.
- Checksum of each file.
- Test status or report links.

Example `build-info` JSON:

~~~json
{
  "name": "orders-service",
  "version": "1.0.0",
  "commit": "8f31c2a",
  "buildRun": "1842",
  "gradleVersion": "8.10.2",
  "javaVersion": "21",
  "artifacts": [
    "orders-service-1.0.0.jar"
  ]
}
~~~

This is an illustrative structure. Data must be generated from actual build sources; never hardcode assumed versions or commits.

Checksums can be generated:

~~~shell
sha256sum orders-service-1.0.0.jar > checksums.sha256
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\orders-service-1.0.0.jar -Algorithm SHA256
~~~

Checksums confirm that downloaded files have identical contents to the created files. They do not alone prove trusted origin if both checksum and artifact could be replaced together; for stronger assurance, use digital signatures, attestations, or provenance generated by the release system.

## 15. Artifact Promotion: Build Once, Test, Then Deploy

A reliable release workflow generally builds an artifact once and moves that artifact across stages.

~~~text
Source commit
     |
     v
Build once
     |
     v
Create release artifact
     |
     v
Upload artifact + metadata
     |
     v
Unit / integration verification
     |
     v
Approve release
     |
     v
Deploy same artifact to staging
     |
     v
Promote same artifact to production
~~~

In this model, deployment environments can change runtime configurations, secrets, or endpoints, while the deployed binary remains the exact same artifact.

### Why Not Rebuild per Environment?

Rebuilding separately for staging and production can yield different binaries across environments. Even from the same commit, builds can diverge due to dynamic dependencies, toolchains, build properties, or generated metadata.

Building once and promoting artifacts helps:

- Test the exact binary that will be deployed.
- Preserve traceability between commits and releases.
- Compare checksums across environments.
- Investigate incidents accurately.
- Reduce chances of inconsistent builds.

If artifacts need environment-specific settings, prefer supplying deployment configs at runtime or packaging separate configuration, matching application architecture. Avoid rebuilding binaries solely to swap secrets or endpoints when runtime configuration suffices.

## 16. Artifact Retention and Retention Policies

CI artifacts usually have retention limits. Retention periods can be configured by workflow, project, or organizational policy.

Distinguish between:

- Temporary pull request artifacts.
- QA artifacts.
- Nightly build artifacts.
- Release candidate artifacts.
- Official release artifacts.
- Test reports/evidence kept for audits.

Example policy:

| Type | Illustrative Retention | Purpose |
|---|---:|---|
| PR test report | 7 days | Debugging and review |
| Nightly package | 14 days | Periodic verification |
| Release candidate | 30–90 days | Testing and approval |
| Official release | Per product policy | Distribution and traceability |
| Cache | Per cache eviction/retention | Performance optimization |

These numbers are strictly illustrative. Follow your organization's and CI provider's actual policies. Release artifacts may need longer retention than CI artifact limits permit; in such cases, publish to an artifact repository or release storage.

### Never Let Cache Retention Dictate Release Retention

Caches can be evicted at any time per eviction policy. Release artifacts must be kept per distribution commitments, audits, and rollback needs. These two lifecycles must be managed independently.

## 17. Security and Trust When Using Caches and Artifacts

Both caches and artifacts can contain code or data consumed by builds in later steps. Control who can write and who can download.

### Remote Cache

If untrusted jobs have permission to write to the remote build cache, they can inject outputs that trusted builds later restore. Therefore:

- Allow only trusted sources to push to shared caches.
- Restrict write permissions by branch/repository.
- Allow pull requests read-only cache access if appropriate.
- Protect credentials and endpoints.
- Partition caches across differing trust boundaries.
- Never include secrets in cacheable task inputs/outputs.

### Artifacts

Artifacts also require controls:

- Who is allowed to upload.
- Which jobs can download.
- Whether artifacts match the exact run/commit.
- Whether they are signed or checksum-verified.
- Whether artifacts contain secrets, internal configs, or personal data.
- Whether retention and download permissions are appropriate.
- Whether artifacts are published only from authorized branches/tags.

Do not upload the entire workspace, as it may accidentally include `.env` files, credentials, local configurations, debug dumps, or temporary files.

### Never Trust an Artifact Based Solely on Its Name

A filename like `release.zip` does not prove the file belongs to the right release. Verify build/run ID, commit, version, checksum, and upload origin. For high-assurance releases, use signatures and provenance/attestations.

## 18. Caches and Artifacts in Multi-Job Builds

Some pipelines split builds across matrices or multiple modules:

~~~text
                  Pipeline
                     |
          +----------+----------+
          |                     |
          v                     v
      Build Linux           Build Windows
          |                     |
          v                     v
   linux package          windows package
          |                     |
          +----------+----------+
                     |
                     v
                Aggregate job
                     |
                     v
             Release bundle
~~~

Matrix jobs can share caches if keys and outputs are compatible. However, each job builds its own platform-specific artifact. An aggregate job downloads specific artifacts and combines them into a release bundle.

### Never Use Caches to Aggregate Matrix Results

Caches are key-based reuse stores that can be overwritten or exhibit varying restore semantics. To collect a file from each matrix leg, use artifact upload/download or the CI provider's artifact aggregation mechanism.

Artifact names should include platform/variant to avoid overwrites:

~~~text
app-linux-x64
app-windows-x64
app-macos-arm64
~~~

The aggregate job must know exactly which artifacts are mandatory and handle cases where a matrix leg fails.

## 19. Reports Are Also Useful Artifacts

Test reports and coverage reports are not acceleration caches. They are evidence of a specific test run.

Example:

~~~text
app/build/reports/tests/test/index.html
app/build/test-results/test/TEST-*.xml
app/build/reports/jacoco/test/html/index.html
~~~

CI can upload these reports even when tests fail, depending on pipeline policy. That lets reviewers inspect results and investigate failures after the job finishes.

### Retaining Reports When Jobs Fail

Some CI platforms let you configure artifact uploads even when an earlier step fails. Exact syntax varies by provider. Intentionally configure uploads so reports are preserved on test failures, without letting upload success mask a failed test task.

Separate the statuses:

- Test job status: pass/fail.
- Report artifact upload: success/failure.
- Build package artifact: created/not created.
- Release gate: approved/blocked.

A successfully uploaded report does not mean tests passed.

## 20. Common Errors When Using Caches Instead of Artifacts

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Deploy job cannot find JAR | Only cached Gradle, forgot to upload artifact | Upload JAR and declare job dependency |
| Downstream job grabs stale JAR | Vague cache key/pattern or leftover file from old workspace | Download artifact by run/build identity |
| Fast local build yet CI lacks output | Output exists only in local workspace or local cache | Build output in CI and upload artifact |
| Cache hit yet release file missing | Build cache is not artifact handoff | Run archive task and upload file |
| Downstream job has to rebuild | No artifact was handed off | Upload/download artifacts between jobs |
| Release cannot trace back to commit | Artifact lacks metadata | Attach commit, version, run ID, and checksum |
| Artifact expires before rollback needed | Retention too short | Publish releases to long-term repositories |
| Matrix jobs overwrite files | Identical artifact names | Name by OS/architecture/variant |
| Cache restore causes tests to use stale data | Improper cache scope/key | Cache only reproducible data keyed by inputs |
| Deployed file differs from tested file | Each stage rebuilds independently | Promote the exact same artifact across stages |

## 21. Workflow for Designing Caches and Artifacts for a Gradle Pipeline

When designing a pipeline, follow these steps:

1. **List produced data:** dependencies, intermediate outputs, JAR/WAR/ZIP, reports, checksums, and metadata.
2. **Classify each item:** cache for speed, artifact for handoff, or package for long-term publishing.
3. **Identify producers:** which Gradle task/job generates each file.
4. **Identify consumers:** which job, stage, developer, or repository needs each file.
5. **Design cache keys:** reflect inputs and environments affecting cached data.
6. **Design artifact identity:** name, version, commit, run ID, platform, and checksum.
7. **Configure upload/download:** use artifact storage for files transferred between jobs.
8. **Enforce job dependencies:** downstream jobs run only after artifact producers succeed and satisfy gates.
9. **Set retention:** caches per performance goals, artifacts per test/release/audit needs.
10. **Protect access:** restrict permissions to push caches and upload artifacts.
11. **Promote the same binary:** test, staging, and production receive the exact same artifact if policy requires build-once.
12. **Verify via metadata/checksums:** confirm downstream files match original outputs.

### Sample Design Checklist

| Question | Decision Required |
|---|---|
| Where are Gradle dependencies reused? | Gradle dependency cache/CI cache |
| Which task outputs are reusable? | Gradle build cache |
| Which JAR needs deploying? | Artifact name, path, version |
| Which job produces the JAR? | Build job and Gradle task |
| Which jobs receive the JAR? | Test/deploy/release jobs |
| How to identify the exact build? | Commit SHA, run ID, version |
| How to verify files did not change? | SHA-256 or signature |
| How long are files retained? | CI retention or artifact repository policy |
| Who is allowed to write caches/artifacts? | Branch/job permissions and credential policy |

## 22. Complete Conceptual Pipeline Example

A pipeline might execute as follows:

~~~text
1. Checkout source
2. Restore dependency/tool cache
3. Run Gradle build
      ./gradlew clean :app:check :app:assemble
4. Create metadata and checksums
5. Upload package artifact
      app/build/libs/app-1.0.0.jar
      build-info.json
      checksums.sha256
6. Upload test evidence
      test reports
      coverage report
7. Integration-test job downloads package artifact
8. Run integration tests against that package
9. Release gate checks test result and approval
10. Publish/promote the same package
11. Record release identity and provenance
~~~

Here:

- Restoring caches speeds up the build step.
- Gradle build cache reuses task outputs when cache keys match.
- The JAR is uploaded to become a deliverable artifact.
- Test reports are uploaded as evidence.
- Integration tests consume the exact built JAR.
- Publish/promote places the artifact into long-term distribution.

If the pipeline only caches Gradle User Home without uploading the JAR, the deploy job lacks an explicit contract to receive the binary. If the pipeline only uploads the JAR without caching dependencies or task outputs, builds may still be correct yet take longer. Both mechanisms coexist and serve distinct purposes.

## 23. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Caches and artifacts are both files so they are interchangeable | Caches optimize reuse; artifacts hand off specific results |
| Gradle dependency cache stores the application JAR | It primarily stores dependencies consumed by the build |
| A build cache hit means the artifact was uploaded | A cache hit only restores task outputs inside a build |
| CI caches reliably preserve files for releases | Caches can expire/evict and are not release repositories |
| Uploading the entire `build` folder is enough | Explicitly select deliverables, reports, and metadata to hand off |
| Deploy jobs can grab the JAR from Gradle cache | Deploy must receive artifacts via CI storage or a repository |
| An artifact name alone identifies a release | Requires run/commit/version and checksum or provenance |
| Rebuilding in production equals promoting an artifact | Rebuilding can yield a different binary; promotion keeps the same binary |
| Successful test report upload means tests passed | Upload status and test status are separate outcomes |
| Remote build cache is an artifact repository | Build caches store outputs by task key; repositories publish packages by coordinates/version |
| A cache miss loses a release | Cache misses trigger recomputation; releases require dedicated artifact storage |
| Matrix jobs can share one cache key to bundle packages | Use separate artifacts per platform/variant and aggregate them |

## 24. Principles for Reliable Handoffs

When building in CI, treat caches and artifacts as two complementary pieces:

- Caches reduce time by reusing reproducible data.
- Artifacts identify and hand off the concrete output of a build run.
- Release repositories store packages by version and distribution lifecycle.
- Metadata, checksums, signatures, and provenance let recipients verify origin and integrity.

A good pipeline can wipe all caches and still recreate the product from valid source and dependencies. Meanwhile, once a build completes, test/deploy/release jobs must receive the exact artifact produced by the build job, without relying on a cache entry happening to still exist.

Use caches to speed up repeatable work; use artifacts to hand off what needs to be tested, deployed, released, or preserved.
