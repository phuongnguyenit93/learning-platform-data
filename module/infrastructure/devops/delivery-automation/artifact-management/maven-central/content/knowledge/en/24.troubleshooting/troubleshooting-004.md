# Fixing Missing Sources, Javadoc, or Signatures by Component Type

## 1. Why Are Files Missing from a Release Bundle?

A Maven Central release does not consist of only the main JAR. For projects with packaging other than `pom`, the publisher must provide corresponding source JAR and Javadoc JAR files. Every published file also requires an OpenPGP `.asc` signature. If the build only produces the main JAR, signs only one file, or the plugin omits secondary artifacts from the publication, the Central Publisher Portal may reject the deployment during validation.

Failures usually occur at one of four stages:

1. **Artifact generation:** the sources/Javadoc plugin does not run, is skipped, or cannot find the source root.
2. **Attaching to publication:** the file was generated in the build directory but was not attached to the Maven project or Gradle publication.
3. **Artifact signing:** the signing goal does not run, the key is not loaded, or only the main JAR is signed.
4. **Packaging and upload:** the staging bundle is missing files, has the wrong classifier, a plugin excludes artifacts, or the pipeline uploads the wrong directory.

Within the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson guides component-type troubleshooting to pinpoint which file is missing and at which step the failure occurred. The goal is to fix the artifact creation/attachment/signing configuration accurately, then re-verify the bundle before submitting to the Portal.

After this lesson, you will be able to:

- Read the list of required files by GAV and classifier.
- Distinguish an ungenerated file from a generated file that was not attached or uploaded.
- Configure Maven Source Plugin, Javadoc Plugin, and GPG Plugin.
- Configure Gradle Java, Maven Publish, and Signing Plugins.
- Verify `.asc` signatures, checksums, and JAR contents.
- Diagnose issues by module, packaging, profile, lifecycle, and publication.
- Inspect the final bundle before re-uploading.

## 2. Identifying Which Files Must Be Present

Suppose the project releases:

```text
groupId:    com.example.platform
artifactId: report-core
version:    1.4.0
packaging:  jar
```

With `jar` packaging, the main files required are:

| Component | Filename |
| --- | --- |
| POM | `report-core-1.4.0.pom` |
| Main JAR | `report-core-1.4.0.jar` |
| Sources | `report-core-1.4.0-sources.jar` |
| Javadoc | `report-core-1.4.0-javadoc.jar` |

Each payload file requires a corresponding signature:

```text
report-core-1.4.0.pom.asc
report-core-1.4.0.jar.asc
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar.asc
```

Every published file requires valid checksums. Per current Sonatype requirements, `.md5` and `.sha1` are required; `.sha256` and `.sha512` are supported but optional. `.asc` files do not need checksums; checksum files also do not need `.asc` signature files.

Example Maven Repository Layout directory structure:

```text
com/example/platform/report-core/1.4.0/
├── report-core-1.4.0.pom
├── report-core-1.4.0.pom.asc
├── report-core-1.4.0.pom.md5
├── report-core-1.4.0.pom.sha1
├── report-core-1.4.0.jar
├── report-core-1.4.0.jar.asc
├── report-core-1.4.0.jar.md5
├── report-core-1.4.0.jar.sha1
├── report-core-1.4.0-sources.jar
├── report-core-1.4.0-sources.jar.asc
├── report-core-1.4.0-sources.jar.md5
├── report-core-1.4.0-sources.jar.sha1
├── report-core-1.4.0-javadoc.jar
├── report-core-1.4.0-javadoc.jar.asc
├── report-core-1.4.0-javadoc.jar.md5
└── report-core-1.4.0-javadoc.jar.sha1
```

Filenames must match the exact GAV and classifier. For example, `report-core-1.4.0-test-sources.jar` is test sources and does not substitute for `report-core-1.4.0-sources.jar`.

### 2.1. Exception for POM-only Components
If a project genuinely cannot distribute source code or documentation, Sonatype allows using placeholder JARs to pass validation. Place a `README.md` inside the JAR explaining why the content is not provided and directing consumers to where alternative information is available. Only use this approach when there is a clear reason; do not create empty JARs to mask plugin or source root errors.

Sonatype requires sources and Javadoc JARs for projects with packaging other than `pom`. A parent POM or BOM that publishes only a POM has no main JAR for generating corresponding sources/Javadoc. However, the POM is still a published file and must still have signatures and checksums per requirements.

If a module has `pom` packaging yet actually publishes additional classified JARs or separate artifacts, evaluate those payload files against the corresponding requirements; do not assume every file in a POM-only deployment is exempt from signing.

### 2.2. Quick Matrix to Locate Errors

| Missing file | Where to check first | Common errors |
| --- | --- | --- |
| `*-sources.jar` | Source Plugin or `withSourcesJar()` | Plugin did not run, `skipSource`, source root not declared |
| `*-javadoc.jar` | Javadoc Plugin or `withJavadocJar()` | Plugin only in `reporting`, Javadoc task did not run or failed |
| `*.pom.asc` | GPG/Signing Plugin and POM publication | POM not signed or signing applied only to JAR |
| `*.jar.asc` | Signing goal/publication | Key missing, signing profile not active |
| `*-sources.jar.asc` | Order of generation/attaching and signing | Sources generated after signing step or not attached |
| `*-javadoc.jar.asc` | Order of generation/attaching and signing | Javadoc generated after signing step or not attached |
| `.md5` / `.sha1` | Bundle/staging and publisher plugin | Checksums not generated or sidecars omitted from upload |

## 3. First Step: Inspect the Bundle, Do Not Guess from Configuration

Before changing the POM or build script, determine where the file is present:

1. Module output directory (`target/` for Maven or `build/libs/` for Gradle).
2. List of attached artifacts or created publications.
3. Staging/bundle directory prepared by the publishing plugin.
4. File list inside the Portal deployment.

If the file does not exist in output, investigate the artifact generation step. If the file is in output but not in staging, investigate attachment/publication or exclusion rules. If the file is in staging but not on the Portal, check bundle upload, ZIP structure, and file list. If the file is on the Portal but lacks `.asc`, investigate signing and bundle assembly.

Do not inspect only filenames. Open the JARs to confirm their contents:

```bash
jar tf target/report-core-1.4.0-sources.jar
jar tf target/report-core-1.4.0-javadoc.jar
```

For a Javadoc JAR, you should typically see HTML pages and documentation resources. For a sources JAR, you should see source files and related resources, not an empty JAR or mistakenly included test sources.

## 4. Fixing Missing Sources with Maven

### 4.1. Binding Maven Source Plugin to the Lifecycle

Maven Source Plugin creates a JAR from the project's source files. The `jar-no-fork` goal is suitable for binding to the lifecycle; the default classifier is `sources`. The following example places the plugin inside a release profile:

```xml
<profile>
    <id>release-artifacts</id>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</profile>
```

The `jar-no-fork` goal binds by default to the `package` phase. When running the lifecycle to `verify` or `deploy`, Maven passes through `package`, creating and attaching the sources JAR before the signing step in `verify`.

Run:

```bash
mvn -Prelease-artifacts clean verify
```

### 4.2. Verifying Whether the Plugin Actually Attaches the File

Common reasons sources do not appear:

- The profile containing the Source Plugin was not activated in the release command.
- `maven.source.skip=true` or `<skipSource>true</skipSource>` configuration.
- `<attach>false</attach>` causes the file to be generated without attaching it to the project artifact set.
- Classifier was changed from `sources`.
- Source files lie outside source roots known to Maven Source Plugin.
- The module only has Kotlin/Scala/generated sources and the source root was not configured for the plugin.
- The pipeline runs an individual deploy-file goal instead of the project lifecycle.

Check the effective POM and logs:

```bash
mvn -Prelease-artifacts help:effective-pom
mvn -Prelease-artifacts -DskipTests package
```

In the effective POM, confirm the plugin is in an active profile, the `jar-no-fork` goal is declared, and no skip property is set. In the output, look for the `maven-source-plugin` execution line and the `*-sources.jar` file.

### 4.3. Checking Source Roots and Languages

Source Plugin reads sources by default from configured Maven project directories. For standard Java projects, main sources are usually in `src/main/java`. For Kotlin, Scala, or generated sources, ensure the build plugin registers source roots before Source Plugin runs or configure the directories to include in the archive.

Do not use `source:test-jar` to replace main library sources. `test-jar` creates a test source artifact with a different classifier; Central requires the source JAR corresponding to the main artifact.

### 4.4. Multi-Module Maven

In a multi-module reactor, every module publishing a JAR needs a corresponding source JAR. If the plugin is only run on the aggregator POM without an execution applying to child modules, some modules may not get sources attached as intended.

Check each module with `jar` packaging, active profiles, and plugin executions. Only use the aggregate goal when intentionally creating a combined artifact; do not confuse aggregate sources with each GAV's individual source JAR.

## 5. Fixing Missing Javadoc with Maven

### 5.1. Using Javadoc Plugin to Create and Attach the JAR

`maven-javadoc-plugin` has the `javadoc:jar` goal, which generates documentation from main Java code and packages it into a JAR with default classifier `javadoc`. This goal binds by default to the `package` phase.

Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.12.0</version>
    <executions>
        <execution>
            <id>attach-javadocs</id>
            <goals>
                <goal>jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Place the plugin under `<build><plugins>`. Configuring the plugin only under `<reporting>` can generate site reports when running `mvn site`, but it does not automatically attach `*-javadoc.jar` to the project's publication.

### 5.2. Handling Javadoc Generation Failures

If the Javadoc JAR is not generated, inspect the `javadoc:jar` goal logs:

- JDK/Javadoc tool is incompatible with the source level or API in use.
- Source code has Javadoc or doclint errors.
- Compile classpath lacks dependencies or module path is incorrect.
- Package/module is not exported or source root is not recognized by the plugin.
- Release profile does not enable the plugin.
- Plugin is configured to skip or classifier/output directory was altered.

You can invoke the goal directly to isolate errors:

```bash
mvn -Prelease-artifacts javadoc:jar
```

If this command fails, fix the Javadoc errors before rerunning the full release. Do not set `failOnError=false` just to let the pipeline continue when Javadoc is not generated; that can hide a missing file or incomplete documentation.

### 5.3. Distinguishing Javadoc JARs from Site Reports

These two outputs are different:

| Output | Purpose | Satisfies Javadoc JAR for Central? |
| --- | --- | --- |
| `target/reports/apidocs/` or site HTML | View documentation in build/site | Not yet, unless packaged and attached as a JAR |
| `*-javadoc.jar` | Distribute documentation alongside artifact | Yes |
| `*-test-javadoc.jar` | API docs of test sources | Does not substitute for main Javadoc JAR |
| Aggregate Javadoc JAR | Combined docs across multiple modules | Only appropriate if that is an explicitly declared published artifact |

With multi-module Maven, verify each module publishing a JAR has its own `javadoc:jar`. The `javadoc:aggregate-jar` goal is for combined documentation; it does not automatically replace each module's individual Javadoc JAR.

## 6. Fixing Missing Signatures with Maven GPG Plugin

### 6.1. Signing the Project Artifact, POM, and Attached Artifacts

Maven GPG Plugin goal `gpg:sign` signs the project artifact, POM, and attached artifacts. Bind the goal to the `verify` phase so signing runs after sources and Javadoc are created in `package`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.8</version>
    <executions>
        <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals>
                <goal>sign</goal>
            </goals>
            <configuration>
                <bestPractices>true</bestPractices>
            </configuration>
        </execution>
    </executions>
</plugin>
```

Place the GPG Plugin in the same release profile or in an always-enabled build configuration. If the plugin is only inside a profile and the release command does not activate that profile, the bundle will lack signatures.

### 6.2. Supplying the Private Key and Passphrase

GPG needs the publisher's corresponding private key. On development machines, `gpg-agent` can be used. In batch CI, Maven GPG Plugin recommends passing the passphrase via the `MAVEN_GPG_PASSPHRASE` environment variable or using a properly prepared agent.

Do not hardcode the passphrase in the POM, do not pass `-Dgpg.passphrase=...`, and do not commit private keys to the source repository. Starting with plugin 3.2.0, enable `bestPractices=true` so the plugin rejects insecure secret handling.

Check the keyring:

```bash
gpg --list-secret-keys --keyid-format LONG
gpg --list-keys --keyid-format LONG
```

Compare the public key fingerprint with the fingerprint published by the publisher. Having a private key on the runner is not enough; ensure it is the exact signing key registered/published for the artifact.

### 6.3. Why Does Only the Main JAR Have a Signature?

Common causes:

- Sources/Javadoc are generated after the signing phase.
- Sources/Javadoc are generated but not attached to the Maven project.
- GPG Plugin signs only the JAR file via a manual command rather than signing the publication.
- `deploy:deploy-file` was used instead of the lifecycle so attach/sign plugins did not run.
- Signing profile is not active or plugin is skipped.
- Multi-module build where GPG Plugin does not apply to the published module.

In a normal lifecycle, `mvn deploy` runs through `verify`, so the GPG Plugin bound to `verify` runs before deploy. If using a standalone deploy-file command, you must generate and sign every file explicitly or switch back to a project lifecycle with configured plugins.

### 6.4. Verifying Signatures

Once signature files exist, verify each payload:

```bash
gpg --verify report-core-1.4.0.pom.asc report-core-1.4.0.pom
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
gpg --verify report-core-1.4.0-sources.jar.asc report-core-1.4.0-sources.jar
gpg --verify report-core-1.4.0-javadoc.jar.asc report-core-1.4.0-javadoc.jar
```

Verification commands must check the exact pair of signature and data file. The mere existence of an `.asc` file does not prove the signature is valid or created by the right publisher key.

## 7. Fixing Missing Sources, Javadoc, or Signatures with Gradle

### 7.1. Generating Source and Javadoc JARs

With the Java Library Plugin, enable both documentation variants using `withSourcesJar()` and `withJavadocJar()`. When Maven Publish Plugin publishes `components["java"]`, those classifier artifacts are included in the publication:

```kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "com.example.platform"
version = "1.4.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "report-core"
        }
    }
}
```

Gradle creates the `sourcesJar` and `javadocJar` tasks. If those tasks do not appear in `./gradlew tasks --all`, verify that the Java/JVM plugin is applied and the `java` component exists.

### 7.2. Signing the Entire Publication

The Signing Plugin needs to sign the publication, not just the JAR task:

```kotlin
signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

In CI, supply `ORG_GRADLE_PROJECT_signingKey` and `ORG_GRADLE_PROJECT_signingPassword` from your secret store. Do not write keys or passphrases into committed `gradle.properties`. The Signing Plugin creates signing tasks for the publication's artifacts and metadata, and wires publish tasks to depend on sign tasks.

If the project has multiple publications, sign every published publication. Signing only `tasks["jar"]` or an individual archive file can leave the POM and classifier artifacts unsigned.

### 7.3. Checking the Publication and Task Graph

Run tasks to inspect:

```bash
./gradlew tasks --all
./gradlew assemble
./gradlew publishToMavenLocal
```

Check that `build/libs/` contains:

```text
report-core-1.4.0.jar
report-core-1.4.0-sources.jar
report-core-1.4.0-javadoc.jar
```

Inspect the publication in Maven local or a test file repository to confirm the POM, classifiers, and `.asc` files were generated. `publishToMavenLocal` is a local publication check; do not infer from this task's output that Central Portal has received or validated the bundle.

### 7.4. Diagnosing Gradle Not Publishing Secondary Artifacts

| Symptom | What to check |
| --- | --- |
| Missing `sourcesJar` | `java-library`/Java plugin not applied or `withSourcesJar()` not called |
| Missing `javadocJar` | `withJavadocJar()` not called, Javadoc task failed, or Java component does not exist |
| Files exist in `build/libs` but not published | Publication does not use `from(components["java"])`, or variant is `skip()`ped |
| Only JAR has `.asc` | Signing configured for an individual task/file instead of the Maven publication |
| POM lacks `.asc` | Publication not signed or POM lies outside the signed publication |
| Secret not picked up | Wrong Gradle property name or CI did not inject `ORG_GRADLE_PROJECT_...` |

## 8. Central Publishing Maven Plugin Does Not Auto-Generate All Components
The plugin coordinates are `org.sonatype.central:central-publishing-maven-plugin`.

Central Publishing Maven Plugin creates the bundle and checksums for files inside the bundle per configuration. The plugin does not auto-generate all prerequisites of a valid bundle: the publisher must still configure generation of sources JAR, Javadoc JAR, and GPG/PGP signature files. Therefore, adding the Central plugin to the POM does not automatically fix missing `sources`, `javadoc`, or `.asc` errors.

Check options that can alter which files are included in the bundle:

- `excludeArtifacts`: excludes artifacts from the bundle per configuration.
- `stagingDirectory` / `outputDirectory`: location where the bundle is created.
- `skipPublishing` / `skipUpload`: skips the publish or upload step.
- Maven profiles: may contain Source/Javadoc/GPG Plugins yet not be active.

After building, open the bundle ZIP or staging directory and inspect the file list. Do not look only at `target/` or `build/libs/`, because a file present in build output is not guaranteed to have been packaged into the bundle by the publisher.

## 9. Diagnosing by Validation Message

| Message or symptom | Possible cause | Fix |
| --- | --- | --- |
| Missing `*-sources.jar` | Source Plugin did not run or file not attached | Enable profile, remove skip, check source root and classifier |
| Missing `*-javadoc.jar` | Javadoc Plugin only generated site report or goal failed | Put `javadoc:jar` into build lifecycle, fix Javadoc errors |
| Missing `*.pom.asc` | POM not signed | Sign Maven publication/project artifact and POM |
| Missing `*-sources.jar.asc` | Sources absent before signing step or not attached | Generate in `package`, sign in `verify`, check attachment |
| Missing `*-javadoc.jar.asc` | Javadoc absent before signing step or not attached | Generate in `package`, sign publication afterward |
| Signature invalid | File modified after signing or wrong payload signed | Re-sign exact final file, verify with public key |
| Signature does not match publisher | Wrong key/fingerprint used | Load right private key and verify fingerprint |
| Checksum missing/invalid | Sidecar missing or generated before file changed | Generate checksums from exact final file and check hex content |
| Bundle missing files even though output has all | File excluded or stale staging | Check bundle output, exclusions, and clean staging |
| One module complete, another missing | Plugin/profile not applied to whole reactor | Check effective POM and execution of each module |

## 10. Controlled Remediation Workflow

Follow in order so root causes are not masked:

1. Record the deployment ID, module GAV, and specific validation message.
2. Download or open the staging bundle to list actual files.
3. Compare against the expected list: POM, main JAR, sources, Javadoc, signatures, and checksums.
4. If a payload is missing, fix the artifact-generating plugin or source root.
5. If a payload exists but is not published, fix attachment/publication/exclusions.
6. If a payload exists but lacks `.asc`, fix the GPG/Signing Plugin and task ordering.
7. If `.asc` exists yet is invalid, re-sign after payload is finalized and verify with the public key.
8. Create a new bundle from clean staging; do not reuse an old ZIP after replacing artifacts.
9. Verify file list and signatures before re-uploading.
10. Upload a new deployment and monitor validation; do not publish until the deployment reaches the appropriate status.

Do not modify or replace files of an already published release on Maven Central. If a missing artifact is discovered after public release, publish a new version according to your project's versioning policy.

## 11. Pre-Upload Checklist

For a JAR module:

- [ ] GAV and version match the tag/release.
- [ ] POM has right coordinates and required metadata.
- [ ] Main JAR opens cleanly and contains expected classes/resources.
- [ ] Sources JAR has `sources` classifier and contains main sources.
- [ ] Javadoc JAR has `javadoc` classifier and contains HTML/API docs.
- [ ] POM, JAR, sources, and Javadoc all have `.asc`.
- [ ] Signatures verify successfully with expected public key/fingerprint.
- [ ] Each payload has valid `.md5` and `.sha1` checksums.
- [ ] Final bundle has all files, with no stale staging or duplicate classifiers.
- [ ] Release profile and task graph match the build command executed.

For a module with `pom` packaging, skip sources/Javadoc checks when there is no JAR payload; still check the POM, signature, and checksums.

## 12. Self-Check Exercises

1. Why can `mvn site` produce Javadoc HTML while the deployment still lacks `*-javadoc.jar`?
2. Which phase does `maven-source-plugin:jar-no-fork` bind to by default, and what is the default classifier?
3. Why should sources/Javadoc be generated before the signing phase?
4. Which component types does Maven GPG Plugin `gpg:sign` sign?
5. Why can `deploy:deploy-file` bypass Source/Javadoc/GPG Plugins declared in the lifecycle?
6. What configuration does Gradle need to generate `sourcesJar` and `javadocJar`?
7. Why does `sign(publishing.publications["mavenJava"])` cover a publication better than signing only the `jar` task?
8. Does Central Publishing Maven Plugin automatically generate sources, Javadoc, and signatures?
9. Do `.asc` files need `.md5`/`.sha1`, and do checksum files need `.asc`?
10. If a file exists in `target/` yet is absent from the Portal bundle, which layer should you inspect?
11. Why does a `pom`-packaged module not need source/Javadoc JARs yet still need a POM signature?
12. If a release is already published and you discover sources are missing, how should you handle it?

**Answer hints:** (1) `site` generates report documentation and does not necessarily attach a Javadoc JAR to the publication. (2) `package`, classifier `sources`. (3) So the GPG Plugin can sign all attached artifacts. (4) Project artifact, POM, and attached artifacts. (5) The standalone deploy-file goal does not run the project lifecycle and its plugin executions. (6) `java { withSourcesJar(); withJavadocJar() }`. (7) It signs all artifacts and metadata belonging to the publication, including the POM and classifiers. (8) No; the plugin creates the bundle/checksums, while sources, Javadoc, and signatures must be produced by the build. (9) No. (10) Attachment, publication, exclusion rules, and staging bundle. (11) There is no main JAR for matching sources/Javadoc, yet the POM is still a published file. (12) Release a new version; published artifacts cannot be replaced.

## 13. Official References

- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): sources, Javadoc, checksums, and GPG/PGP signatures requirements.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): responsibilities of Central Publishing Maven Plugin and bundle prerequisites.
- [Apache Maven Source Plugin — Usage](https://maven.apache.org/plugins/maven-source-plugin/usage.html): generating and attaching sources JAR with `jar-no-fork`.
- [Apache Maven Source Plugin — jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html): classifier, attachment, and default phase.
- [Apache Maven Javadoc Plugin — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html): generating Javadoc JAR with `javadoc:jar`.
- [Apache Maven Javadoc Plugin — javadoc:jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html): `javadoc` classifier and default phase.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): signing project artifacts and attached artifacts.
- [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): signatures for artifacts, POM, and attached artifacts; secure passphrase handling.
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): generating and publishing `sourcesJar`/`javadocJar`.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): signing artifacts and publications with OpenPGP.

When troubleshooting a bundle missing files, trace each component through four checkpoints: generated, attached, signed, and included in the bundle. Sources/Javadoc must exist before signing runs; signing must cover the POM along with every attached artifact. Inspecting the final bundle is what confirms a release candidate has all the files Central requires.
