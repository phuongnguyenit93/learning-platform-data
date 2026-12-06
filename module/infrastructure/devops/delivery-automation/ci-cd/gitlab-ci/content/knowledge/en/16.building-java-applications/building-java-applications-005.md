# Exporting JAR or WAR as a Traceable Artifact

After compiling and testing a Java application, the pipeline needs to package the result into a JAR or WAR file so a downstream job can deploy it or users can download it. A successfully built file is only an output; to make it traceable, the team also needs to know which commit, version, pipeline, and job produced it, which JDK and build tool were used, and how to verify the file has not been altered.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners design pipelines using **.gitlab-ci.yml** to automate building, testing, packaging, and deployment. This lesson covers building JAR/WAR files with Maven or Gradle, storing them in GitLab Job Artifacts, attaching metadata and checksums, and passing the exact package to the deployment job.

## 1. Distinguishing JAR and WAR

JAR (Java ARchive) and WAR (Web Application Archive) are both ZIP-based archive formats, but serve different purposes.

| Format | Typical Contents | Usage |
| --- | --- | --- |
| **JAR** | Java classes, resources, libraries, or metadata in `META-INF` | Packages Java libraries or Java applications. A JAR is runnable via `java -jar` only when the manifest and app layout provide a proper entry point. |
| **WAR** | Classes, resources, web content, and libraries under `WEB-INF` | Packages web applications for deployment onto a servlet container or application server such as Tomcat. |

With Maven, the package type is declared in the POM:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>storefront</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>
</project>
~~~

If the web application requires a WAR, change packaging to:

~~~xml
<packaging>war</packaging>
~~~

Maven defaults to JAR if `packaging` is omitted. When reaching the `package` phase, Maven invokes the goal matching the chosen format. For JAR, the default output lives in `target`; for WAR, Maven WAR Plugin also creates the WAR file in `target`.

With Gradle, plugins determine the archive type:

~~~groovy
// build.gradle: JAR
plugins {
    id 'java'
}
~~~

~~~groovy
// build.gradle: WAR
plugins {
    id 'war'
}
~~~

The Java plugin creates the `jar` task. The War plugin extends the Java plugin and adds the `war` task. Choose the format based on how the application is deployed, not by manually renaming filenames or extensions.

## 2. Building JAR or WAR with Maven

Maven uses the default lifecycle phases to run `validate`, `compile`, `test`, and `package`. Running a phase executes all preceding phases as well.

Common commands:

| Command | Result |
| --- | --- |
| `mvn clean package` | Removes old outputs, compiles, runs unit tests, and creates the JAR/WAR. |
| `mvn clean verify` | Executes phases up through `verify`, including `package` and checks bound to the lifecycle. |
| `mvn clean install` | Executes `verify` then installs the artifact into the local Maven repository. |
| `mvn clean deploy` | Executes preceding phases and publishes the artifact to a configured remote Maven repository. |

In CI, Maven Wrapper is typically used so the project controls the Maven version:

~~~bash
./mvnw -B -ntp clean verify
~~~

- **Maven Wrapper** uses the Maven version declared in the repository.
- **-B** runs in batch mode, suited for automated environments.
- **-ntp** disables artifact transfer progress logs for cleaner output.
- **clean verify** creates the package and runs checks configured in the lifecycle.

On Windows Runners using PowerShell or Command Prompt, call the matching wrapper such as `mvnw.cmd`. The CI examples in this lesson use Linux Runners with Bash.

In repositories targeting Linux Runners, `mvnw` must have execute permissions and all Maven Wrapper files must be committed. If the Runner reports `Permission denied`, check the wrapper script's executable bit in Git.

### Controlling Maven Output Filenames

Maven normally generates filenames from the POM's `artifactId` and `version`, for example:

~~~text
target/
└── storefront-1.4.0.jar
~~~

You can configure `finalName` in the POM to standardize the output filename:

~~~xml
<build>
  <finalName>storefront</finalName>
</build>
~~~

With this setting, a JAR project produces `target/storefront.jar`; a WAR project produces `target/storefront.war`. The version is still managed by the POM even when omitted from the filename. The pipeline can rename a copy inside `dist` to include the ref or commit without modifying the POM.

In multi-module projects, each module has its own `target` directory. Identify the exact module that builds the deployable application; avoid overly broad wildcards that might accidentally pick up library JARs or test JARs instead of the main application.

## 3. Building JAR or WAR with Gradle

Gradle Wrapper ensures every build machine uses the exact Gradle version declared in the repository.

For a Java project:

~~~bash
./gradlew --no-daemon clean test jar
~~~

The Java plugin provides these tasks:

- **compileJava** compiles main source code.
- **test** runs tests.
- **jar** builds a JAR from the main source set's classes and resources.
- **build** is a lifecycle task depending on `check` and `assemble`; `assemble` builds the project's archives.

For a web project using the WAR plugin:

~~~bash
./gradlew --no-daemon clean test war
~~~

The War plugin provides the `war` task, packaging classes, web content, and runtime libraries into a WAR. The `assemble` task depends on `war`.

Default Gradle output typically lives in:

~~~text
build/
└── libs/
    └── storefront-1.4.0.jar
~~~

WAR files normally appear under `build/libs` with the `.war` extension. The filename depends on the task's archive base name, version, classifier, and extension. If the pipeline expects a fixed path, configure the archive name in `build.gradle` instead of guessing with wildcards.

Example JAR and manifest configuration in Gradle Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

version = '1.4.0'

tasks.named('jar') {
    archiveFileName = 'storefront.jar'

    manifest {
        attributes(
            'Implementation-Title': 'Storefront',
            'Implementation-Version': project.version,
            'Build-Commit': System.getenv('CI_COMMIT_SHA') ?: 'local',
            'Build-Pipeline-ID': System.getenv('CI_PIPELINE_ID') ?: 'local'
        )
    }
}
~~~

For a WAR, apply the War plugin and configure the `war` task similarly:

~~~groovy
plugins {
    id 'war'
}

version = '1.4.0'

tasks.named('war') {
    archiveFileName = 'storefront.war'

    manifest {
        attributes(
            'Implementation-Title': 'Storefront',
            'Implementation-Version': project.version,
            'Build-Commit': System.getenv('CI_COMMIT_SHA') ?: 'local',
            'Build-Pipeline-ID': System.getenv('CI_PIPELINE_ID') ?: 'local'
        )
    }
}
~~~

The manifest is written inside the archive. For a JAR, inspect contents with `jar tf` and check `META-INF/MANIFEST.MF`. For a WAR, the manifest is also at `META-INF/MANIFEST.MF` from the root of the archive.

## 4. Artifact Identifiers and Source Refs

An artifact can be built from a branch, tag, or merge request. Filenames need to distinguish build runs, especially when multiple pipelines execute concurrently.

You can use a naming convention:

- **Release tag:** combine `CI_COMMIT_REF_SLUG` and `CI_COMMIT_SHORT_SHA` for a safe filename; preserve the exact tag name in metadata.
- **Branch build:** use the same `CI_COMMIT_REF_SLUG` and `CI_COMMIT_SHORT_SHA` convention to distinguish builds.
- **Merge request build:** include the merge request IID in the name if you need to distinguish it from branch pipelines.

Do not use `CI_COMMIT_REF_NAME` directly in filenames when branches contain slashes, such as `feature/payment`. Use `CI_COMMIT_REF_SLUG` to get a string suitable for filenames and archive names.

In Bash, you can construct an artifact label:

~~~bash
ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
~~~

Example results:

| Ref | Artifact Label |
| --- | --- |
| Tag `v1.4.0`, commit `a1b2c3d4` | `v1-4-0-a1b2c3d4` |
| Branch `main`, commit `a1b2c3d4` | `main-a1b2c3d4` |
| Branch `feature/payment`, commit `a1b2c3d4` | `feature-payment-a1b2c3d4` |

The ref-derived label identifies the build in CI. The application version should still come from the POM or Gradle project. For releases, the team should enforce a convention so the tag and the version in the build file match; otherwise, a file tagged `v1.4.0` might report `1.3.9` in its internal application metadata.

Do not automatically rewrite the version in POM or `build.gradle` on every branch just to match the artifact name. Agree on a release workflow: update the version in source control before creating the release tag, or use the Maven/Gradle versioning mechanism designed for the project.

## 5. What Information Makes an Artifact Traceable?

Traceability is the ability to link a binary file back to the source and process that produced it. When handed a JAR or WAR, an operator should be able to answer:

- Which project does the file belong to?
- What is the application version?
- Which commit SHA was it built from?
- Which branch or tag did that commit belong to?
- Which pipeline and job created the file?
- Which JDK, Maven/Gradle, and image were used for the build?
- Has the file been modified since it was built?

Combine multiple pieces of information:

| Component | Role |
| --- | --- |
| GitLab archive name | Helps distinguish project, ref, and commit when downloading artifacts. |
| Application version | Links the binary to the version managed in POM or Gradle. |
| Manifest inside JAR/WAR | Embeds core metadata directly inside the binary. |
| `build-info.properties` | Sidecar holding pipeline, job, commit, and toolchain details. |
| SHA-256 checksum | Verifies whether the downloaded file still matches the exact bytes produced. |
| Pipeline/job URL | Traces directly back to logs and configuration of that build run. |
| Release tag | Marks a commit according to the team's release convention. |

Never put tokens, passwords, private keys, or secret values into manifests, `build-info.properties`, filenames, or logs. Metadata should contain only non-sensitive identifying details.

## 6. Writing Metadata into a JAR or WAR

There are two common approaches:

1. **Manifest:** embed a few attributes directly inside the archive, suitable for concise details such as version, commit, and pipeline ID.
2. **Sidecar file:** generate `build-info.properties` alongside the JAR/WAR inside the GitLab artifact archive. This is more flexible and can include URLs, image names, or toolchain details.

### Manifest with Maven

Maven JAR Plugin and WAR Plugin use the `archive` configuration to populate the manifest. Example for JAR:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-jar-plugin</artifactId>
  <configuration>
    <archive>
      <manifestEntries>
        <Implementation-Title>Storefront</Implementation-Title>
        <Implementation-Version>${project.version}</Implementation-Version>
        <Build-Commit>${env.CI_COMMIT_SHA}</Build-Commit>
        <Build-Pipeline-ID>${env.CI_PIPELINE_ID}</Build-Pipeline-ID>
      </manifestEntries>
    </archive>
  </configuration>
</plugin>
~~~

For WARs, Maven WAR Plugin also supports `archive` configuration; you can add similar manifest entries to that plugin's configuration. Check the actual plugin version and POM of your project before adding this block.

`Implementation-Version` and `Build-Commit` let operators inspect metadata without unpacking the entire archive. When building outside GitLab, CI variables may be unset; provide default values or add entries only when those variables are defined.

### Manifest with Gradle

In the earlier Gradle examples, the `jar` or `war` task added `Implementation-Version`, `Build-Commit`, and `Build-Pipeline-ID`. Values are pulled from the project and CI environment. When running locally, the default `local` value keeps the manifest valid.

### Sidecar `build-info.properties`

A pipeline can generate a metadata file after the build:

~~~properties
service=apps/storefront
application_version=1.4.0
artifact_label=v1-4-0-a1b2c3d4
commit_sha=0123456789abcdef
ref_name=v1.4.0
pipeline_id=4821
job_id=19544
pipeline_url=https://gitlab.example.com/apps/storefront/-/pipelines/4821
job_url=https://gitlab.example.com/apps/storefront/-/jobs/19544
commit_timestamp=2026-12-01T08:30:00Z
java_version=OpenJDK 21
build_tool=Maven Wrapper
~~~

The values above merely illustrate structure. The pipeline must write real values from predefined variables and toolchain inspection commands. Do not write sensitive information into this file.

The sidecar is not embedded inside the JAR/WAR, but is packaged alongside it in the GitLab Job Artifact. When publishing binaries outside GitLab, distribute the sidecar and checksum with them or embed metadata in the manifest so recipients retain traceability.

## 7. Generating and Verifying SHA-256 Checksums

A checksum is a digest computed from file contents. If a single byte of the JAR/WAR changes, SHA-256 produces a different digest.

Generate a checksum on a Linux Runner:

~~~bash
cd dist
sha256sum storefront-v1-4-0-a1b2c3d4.jar > SHA256SUMS
~~~

Verify it:

~~~bash
cd dist
sha256sum -c SHA256SUMS
~~~

If the file matches, the command returns `OK`. If the file was modified or is missing, verification fails.

With multiple packages, generate checksums for each file:

~~~bash
cd dist
sha256sum *.jar *.war > SHA256SUMS
~~~

Use globs only for extensions actually present in the directory; if no file matches a glob, some shells pass the literal pattern to `sha256sum` and fail.

Checksums detect unintended changes during transfer or storage. However, a checksum alone does not prove who created the artifact or whether the build source was trusted. If stronger origin guarantees are needed, the team needs artifact signing or verifiable build provenance with separate key management.

## 8. Declaring GitLab Job Artifacts

GitLab stores files specified via the `artifacts` keyword in `.gitlab-ci.yml`. The `paths` keyword specifies files and directories included in the downloadable archive.

Paths in `artifacts:paths` are relative to the project directory, `CI_PROJECT_DIR`. You cannot directly reference paths outside the project workspace.

Example:

~~~yaml
package_jar:
  stage: package
  script:
    - ./mvnw -B -ntp clean verify
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - target/storefront.jar
    expire_in: 30 days
~~~

In this example, GitLab creates an archive containing `target/storefront.jar`. The JAR file inside remains a JAR; the archive downloaded from GitLab is a ZIP bundle containing the declared paths.

Important keywords:

| Keyword | Meaning |
| --- | --- |
| `artifacts:paths` | List of files/directories to upload. |
| `artifacts:name` | Name of the Job Artifacts archive when downloaded. Supports CI/CD variables. |
| `artifacts:expire_in` | How long GitLab retains the artifact before expiration. |
| `artifacts:when` | Upload condition; defaults to `on_success`. |
| `artifacts:access` | Restricts which roles can download the artifact via GitLab UI/API. |
| `artifacts:exclude` | Excludes unwanted files from the archive. |

If branch names contain slashes, use `CI_COMMIT_REF_SLUG` in `artifacts:name` instead of `CI_COMMIT_REF_NAME`. GitLab expands variables in artifact settings via the Runner mechanism; this is not shell execution.

### Retention Period

Example:

~~~yaml
artifacts:
  paths:
    - dist/
  expire_in: 30 days
~~~

If `expire_in` is omitted, GitLab uses the instance-level default setting. Artifacts may be kept longer than normal if the policy to keep the latest artifact per ref is enabled. If a downstream job runs after the retention period, it may fail to download an expired artifact.

Set retention based on how long pipelines need to reuse the file. Temporary test artifacts may only need a few days; release artifacts need longer retention or should be published to a package registry or release assets.

## 9. Example Maven Pipeline Producing a Traceable JAR

Suppose the POM has this configuration:

~~~xml
<groupId>com.example</groupId>
<artifactId>storefront</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
<build>
  <finalName>storefront</finalName>
</build>
~~~

The job below uses Maven Wrapper, runs `verify`, copies the JAR into `dist`, writes metadata and a checksum, and uploads the entire directory as a GitLab Job Artifact:

~~~yaml
stages:
  - package
  - deploy

build_jar:
  image: maven:3.9-eclipse-temurin-21
  stage: package
  script:
    - ./mvnw -B -ntp clean verify
    - test -f target/storefront.jar
    - mkdir -p dist
    - ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    - cp target/storefront.jar "dist/storefront-$ARTIFACT_LABEL.jar"
    - JAVA_VERSION="$(java -version 2>&1 | head -n 1)"
    - |
      cat > dist/build-info.properties <<EOF
      project=$CI_PROJECT_PATH
      application_version=1.4.0
      artifact_label=$ARTIFACT_LABEL
      commit_sha=$CI_COMMIT_SHA
      ref_name=$CI_COMMIT_REF_NAME
      pipeline_id=$CI_PIPELINE_ID
      pipeline_url=$CI_PIPELINE_URL
      job_id=$CI_JOB_ID
      job_url=$CI_JOB_URL
      commit_timestamp=$CI_COMMIT_TIMESTAMP
      java_version=$JAVA_VERSION
      build_tool=Maven Wrapper
      EOF
    - (cd dist && sha256sum "storefront-$ARTIFACT_LABEL.jar" > SHA256SUMS)
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - dist/
    expire_in: 30 days

deploy_package:
  image: eclipse-temurin:21-jdk
  stage: deploy
  needs:
    - job: build_jar
      artifacts: true
  script:
    - (cd dist && sha256sum -c SHA256SUMS)
    - PACKAGE_FILE="$(find dist -maxdepth 1 -type f -name 'storefront-*.jar' -print -quit)"
    - test -n "$PACKAGE_FILE"
    - ./scripts/deploy.sh "$PACKAGE_FILE"
~~~

Explanation:

- Maven runs `clean verify` so the package is produced after compile, test, and configured checks complete.
- `test -f` confirms the JAR file actually exists before upload.
- Filenames use the ref slug and short commit SHA; metadata keeps the original branch or tag name for exact traceability.
- `build-info.properties` records project, commit, pipeline, job, and JDK.
- `SHA256SUMS` lets the deploy job verify integrity before deployment.
- `artifacts:paths` uploads the `dist` directory.
- `artifacts:name` names the archive using project, ref, commit, and pipeline IID so even retries of the same commit remain distinguishable.
- `deploy_package` declares `needs` with `artifacts: true` to download artifacts from `build_jar`.

In the example, `application_version` is written as `1.4.0` to illustrate a POM with that version. In real projects, keep this value synchronized with the POM-managed version or generate metadata directly from the build tool; avoid hardcoding a frequently changing version in multiple places.

## 10. Maven Variant Producing a WAR

For a web application, the POM uses `war` packaging and `finalName` `storefront`:

~~~xml
<packaging>war</packaging>
<build>
  <finalName>storefront</finalName>
</build>
~~~

Maven WAR Plugin creates `target/storefront.war` during the `package` phase. The job script can be updated to:

~~~yaml
build_war:
  image: maven:3.9-eclipse-temurin-21
  stage: package
  script:
    - ./mvnw -B -ntp clean verify
    - test -f target/storefront.war
    - mkdir -p dist
    - ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    - cp target/storefront.war "dist/storefront-$ARTIFACT_LABEL.war"
    - (cd dist && sha256sum "storefront-$ARTIFACT_LABEL.war" > SHA256SUMS)
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - dist/
    expire_in: 30 days
~~~

You can add `build-info.properties` as in the JAR example so the WAR has sidecar metadata. If you want metadata inside the WAR, configure the archive manifest on Maven WAR Plugin.

WAR files are typically deployed to a servlet container or application server. Do not assume every WAR can be launched via `java -jar`; use that launch mode only when the application and plugin package the WAR as an executable archive.

## 11. Gradle Variant Producing a JAR or WAR

With Gradle, the job runs the Wrapper and copies the file from `build/libs` into `dist`. JAR example:

~~~yaml
build_gradle_jar:
  image: gradle:8-jdk21
  stage: package
  script:
    - ./gradlew --no-daemon clean test jar
    - test -f build/libs/storefront.jar
    - mkdir -p dist
    - ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    - cp build/libs/storefront.jar "dist/storefront-$ARTIFACT_LABEL.jar"
    - (cd dist && sha256sum "storefront-$ARTIFACT_LABEL.jar" > SHA256SUMS)
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - dist/
    expire_in: 30 days
~~~

For a WAR, the build script runs the `war` task and copies `build/libs/storefront.war`:

~~~yaml
build_gradle_war:
  image: gradle:8-jdk21
  stage: package
  script:
    - ./gradlew --no-daemon clean test war
    - test -f build/libs/storefront.war
    - mkdir -p dist
    - ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    - cp build/libs/storefront.war "dist/storefront-$ARTIFACT_LABEL.war"
    - (cd dist && sha256sum "storefront-$ARTIFACT_LABEL.war" > SHA256SUMS)
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - dist/
    expire_in: 30 days
~~~

These examples assume `build.gradle` configures `archiveFileName` accordingly. If Gradle outputs filenames containing a version or classifier, adjust the copy path to match the actual task configuration. Use a JDK/Gradle image aligned with your project's wrapper and toolchain; do not change JDK versions arbitrarily between release pipelines.

## 12. Verifying Artifacts Before Deployment

A package job should confirm that the archive exists and has a valid structure before marking the job successful.

For JAR:

~~~bash
test -s dist/storefront-v1-4-0-a1b2c3d4.jar
jar tf dist/storefront-v1-4-0-a1b2c3d4.jar | head -n 30
unzip -t dist/storefront-v1-4-0-a1b2c3d4.jar
~~~

For WAR:

~~~bash
test -s dist/storefront-v1-4-0-a1b2c3d4.war
jar tf dist/storefront-v1-4-0-a1b2c3d4.war | grep -E 'WEB-INF/(classes|lib)/'
unzip -t dist/storefront-v1-4-0-a1b2c3d4.war
~~~

You can inspect the manifest if the build embedded metadata:

~~~bash
unzip -p dist/storefront-v1-4-0-a1b2c3d4.jar META-INF/MANIFEST.MF
~~~

For WARs, the manifest path is still `META-INF/MANIFEST.MF`. If the manifest lacks build attributes, inspect the `build-info.properties` sidecar.

`unzip -t` and `unzip -p` require the `unzip` utility in the Runner image. If a minimal image lacks this utility, install it in a controlled build image or use JDK tools like `jar tf` to inspect archive entries.

Before deploying, verify the checksum:

~~~bash
(cd dist && sha256sum -c SHA256SUMS)
~~~

If the checksum does not match, halt deployment and investigate the file source. Never ignore verification failures just to keep the pipeline moving.

## 13. Short-Term Artifact Storage vs. Long-Term Releases

GitLab Job Artifacts are suitable for:

- Passing files between jobs within the same pipeline.
- Letting reviewers download the binary for a commit or merge request.
- Inspecting build and test outputs.
- Temporarily staging a package prior to deployment.

Job Artifacts have retention limits and can be deleted under GitLab policies. They should not serve as the sole storage for release binaries that may need to be retrieved months or years later.

For packages requiring long-term reuse, consider:

- **Maven Package Registry:** stores packages by `groupId`, `artifactId`, and `version` coordinates.
- **Generic Package Registry:** stores JAR/WAR files alongside version and checksums.
- **GitLab Release assets:** attaches binaries to a release tag for versioned downloads.
- **Container Registry:** suited when the JAR/WAR is further packaged into a container image.

Never use a mutable name like `latest` as the sole identifier for a release. Always keep versions immutable and linked to the source commit or tag.

## 14. Ensuring Reproducibility and Build Trustworthiness

Traceability reveals where a binary came from; reproducible builds verify whether rebuilding the same source in the same environment produces equivalent output.

Key practices:

- **Use Wrappers:** commit Maven Wrapper or Gradle Wrapper to control build tool versions.
- **Lock the JDK:** use the same major version and toolchain settings across local, CI, and release environments.
- **Lock images:** use specific versioned image tags or verified digests; avoid `latest`.
- **Manage dependencies:** use explicit versions, dependency locking, or proper dependency management.
- **Stabilize archives:** configure timestamps and file ordering if the project requires reproducible archives.
- **Preserve logs and metadata:** store commit SHA, pipeline ID, job URL, build tool, and JDK.
- **Verify checksums:** check files before promoting to deploy environments.

Checksums only verify integrity against the generated checksum. If you need to prove the artifact came from a trusted pipeline, add digital signatures or verifiable provenance and protect the signing keys.

Never put secrets into manifests or build metadata. If the build signs artifacts, private keys must be supplied via a secret manager or proper protection mechanism accessible only to release jobs.

## 15. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Maven reports build success but JAR is missing | POM uses `war` packaging, a different `finalName`, or module output sits in a subdirectory | Check `packaging`, `build/finalName`, and the right module. |
| Gradle produces no file in `build/libs` | `jar`/`war` task did not run or plugin is not applied | Check `java`/`war` plugins and the Wrapper command. |
| Job reports `No files to upload` | `artifacts:paths` is wrong or file was not copied into `dist` | Verify the file exists before job exit and paths are relative to project root. |
| Artifact archive names are hard to distinguish | `artifacts:name` omitted or branch name contains slashes | Use `CI_PROJECT_PATH_SLUG`, `CI_COMMIT_REF_SLUG`, and `CI_COMMIT_SHORT_SHA`. |
| Deploy job cannot find JAR/WAR | Job did not download artifacts or filename differs from deploy script | Declare `needs` with `artifacts: true` and use the exact path inside `dist`. |
| `SHA256SUMS` reports `FAILED` | File was modified, wrong file downloaded, or checksum generated for another name | Confirm exact archive, recompute checksum from a trusted build, and investigate discrepancies. |
| Manifest lacks `Build-Commit` | Archive plugin not configured or CI variables unset during build | Check Maven/Gradle manifest configuration and job environment. |
| Artifact expires before deployment | `expire_in` is too short or pipeline waited too long | Increase retention or publish packages to a registry with suitable lifecycle. |
| Release tag and binary version mismatch | Tag does not match version in POM/Gradle | Add a release version check before publishing and enforce versioning conventions. |
| JAR fails to run with `java -jar` | JAR is a library or manifest lacks `Main-Class`/boot loader | Check JAR purpose; configure executable archive only if the app runs standalone. |

## 16. Checklist Before Exporting a JAR/WAR

- [ ] Choose the right package format for deployment: JAR or WAR.
- [ ] Verify `packaging` and `version` in POM or plugins in Gradle.
- [ ] Use Maven Wrapper or Gradle Wrapper.
- [ ] Use the JDK and build image matching the project's version.
- [ ] Run `clean verify` with Maven or `clean test jar`/`war` with Gradle.
- [ ] Verify the output file exists and is non-empty.
- [ ] Copy the right package into `dist`.
- [ ] Name the artifact to distinguish project, ref/tag, and commit.
- [ ] Write `build-info.properties` or manifest metadata with version, commit, pipeline, and job.
- [ ] Generate SHA-256 checksums for the JAR/WAR.
- [ ] Declare `artifacts:paths` and `artifacts:name` in `.gitlab-ci.yml`.
- [ ] Choose an `expire_in` duration matching how long the pipeline needs it.
- [ ] Use `needs:artifacts` or `dependencies` so downstream jobs fetch the right package.
- [ ] Verify archive structure and checksums prior to deployment.
- [ ] Publish long-lived binaries to a package registry or release assets.
- [ ] Never write secrets into binary metadata, artifacts, or job logs.

## 17. References

- [GitLab Job Artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) — declaring paths, archive names, retention periods, upload conditions, and downloading artifacts.
- [GitLab CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — `artifacts` syntax and paths relative to the project directory.
- [Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — `package` and `verify` phases and JAR/WAR packaging.
- [Apache Maven WAR Plugin](https://maven.apache.org/plugins/maven-war-plugin/) — building WARs in the `package` phase and configuring web application archives.
- [Gradle Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — `jar`, `test`, `assemble`, and `build` tasks.
- [Gradle War Plugin](https://docs.gradle.org/current/userguide/war_plugin.html) — `war` task, WAR structure, and manifest configuration.
- [Gradle Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html) — configuring manifests and archives in Gradle.
