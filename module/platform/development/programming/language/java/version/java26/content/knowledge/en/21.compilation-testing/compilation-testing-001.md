# Clean Builds with Pinned JDK and Dependencies

A clean build must regenerate outputs from the current source without relying on stale compiled files left behind in the build directory. A reproducible build also requires pinning the JDK, build tool, plugins, transitive dependencies, and environmental factors that affect the resulting artifact. Running `clean` alone is not enough to guarantee that two machines produce the same output.

For a Java 26 project, pin the JDK toolchain to release 26, set the compiler `--release 26` flag, use the Maven Wrapper or Gradle Wrapper, lock dependency versions, and verify the contents of downloaded artifacts. On JDK 27, you can run an additional compatibility test pass while keeping `--release 26` for the target bytecode and API. The examples below use stable APIs and build mechanisms; do not enable preview features for standard release builds.

## 1. Clean Builds, Stable Inputs, and Reproducible Builds

These three concepts are related but distinct:

| Concept | Meaning | How to Control |
| --- | --- | --- |
| Clean build | Delete old outputs and rebuild from source | `mvnw clean verify`, `gradlew clean build` |
| Stable build inputs | Builds use the same JDK, build tool, plugins, dependencies, and configuration | Wrapper, toolchain, version pinning, dependency lock |
| Reproducible build | Identical source and inputs produce byte-for-byte identical artifacts | Additionally control timestamps, archive entry ordering, encoding, OS, and environment |

For example, `gradlew clean build` deletes the project's `build/` directory and reruns the required tasks. This command does not clear the Gradle dependency cache, automatically pin the JDK, lock library versions, or guarantee that archives have the same timestamps as the previous build.

A reliable build pipeline must control all three layers. This is especially important when CI builds artifacts for signing, releasing, or deploying across multiple environments.

## 2. Distinguishing the Build JDK from the Compiler JDK

A Java build pipeline can involve multiple JDKs:

- **Build JVM:** The JVM running Maven or Gradle.
- **Compiler toolchain:** The JDK providing `javac` used to compile source code.
- **Test launcher:** The JDK running unit tests and integration tests.
- **Target runtime:** The JDK on which the application will run after release.

In a simple project, all four can be JDK 26. However, when testing compatibility on JDK 27, you can run the build tool on JDK 27, compile using toolchain 26, and run an additional test pass on JDK 27.

Check the environment before building:

```bash
java -version
javac -version
```

With the Maven Wrapper:

```bash
./mvnw --version
```

With the Gradle Wrapper:

```bash
./gradlew --version
```

On Windows, use `mvnw.cmd` and `gradlew.bat`. These commands show the JVM running the build tool. If the project configures a separate toolchain, inspect the build logs to confirm that compiler and test tasks actually select the intended JDK.

For high reproducibility, beyond major version 26, you should also align the vendor, patch release, OS, and CPU architecture. Gradle/Maven toolchains typically select based on JDK attributes such as major version and vendor; if you need the exact same patch build, pin the specific JDK distribution in a CI image/container or a provisioning mechanism with an exact version.

## 3. Using `--release` to Pin Language, API, and Bytecode

`javac --release 26` simultaneously controls:

1. The accepted Java language rules.
2. The Java SE/JDK API surface that source code is allowed to reference.
3. The class file version generated to run on Java 26.

Direct compilation example:

```bash
javac --release 26 -encoding UTF-8 -d out src/com/example/App.java
```

`--release` is the right choice when you want to build on a newer JDK while preserving compatibility with the target release. Setting only `-source 26 -target 26` does not restrict the API surface to Java 26; code could accidentally call APIs available only in the compiler JDK. On JDK 9+, prefer `--release` instead of manually combining `-source`/`-target` with a boot classpath.

If you build Java 26 source using JDK 27, still set `--release 26` so the compiler rejects APIs introduced only in Java 27. When running tests on JDK 27, this serves as an additional runtime compatibility check while the artifact still targets Java 26.

Preview features are an intentional exception: preview must be enabled at both compile time and runtime on the same JDK release. For example, preview code compiled with JDK 26 must run on JDK 26 with `--enable-preview`; do not use JDK 27 to run JDK 26 preview class files. Stable release builds should not enable preview unless the project explicitly accepts that dependency.

## 4. Gradle: Pinning the Wrapper and Java Toolchain

The Gradle Wrapper ensures every developer and CI runner uses the exact Gradle version declared in the repository. Instead of invoking a globally installed `gradle build`, invoke `./gradlew` or `gradlew.bat`.

Example `gradle/wrapper/gradle-wrapper.properties`:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.2-bin.zip
distributionSha256Sum=<sha256-from-official-checksum-page>
```

Replace the placeholder value with the SHA-256 checksum from the official checksum page for that exact distribution. Commit the Wrapper scripts, Wrapper JAR, and properties file according to repository policy. Do not use `latest` URLs or dynamic versions for the Wrapper.

Regarding compatibility, Gradle 9.4.0 and later support Java 26 for running Gradle and toolchains; Gradle 9.8.0 and later support Java 27. The Gradle 9.9.2 example above satisfies both. Always check the compatibility matrix for your exact Gradle version before upgrading the JDK.

### Configuring Toolchain and Release in `build.gradle.kts`

```kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test

plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(26)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(26)
    options.encoding = "UTF-8"
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}

dependencyLocking {
    lockAllConfigurations()
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

`toolchain` selects JDK 26 for toolchain-aware tasks. `options.release` restricts the target API/source/bytecode to Java 26. These two settings complement each other: the toolchain determines the compiler JDK, while `release` determines the target platform.

If CI uses JDK 27 to check runtime compatibility, you can switch the test toolchain in a separate job to JDK 27 while keeping `options.release.set(26)` for compilation. Do not let the toolchain vary implicitly based on each machine's `JAVA_HOME`.

### Dependency Locking and Dependency Verification

Gradle provides two separate mechanisms:

- **Dependency locking:** Locks resolved module versions, including transitive dependencies.
- **Dependency verification:** Verifies the checksum or signature of downloaded artifacts.

Generate/update lock state after reviewing dependencies:

```bash
./gradlew build --write-locks
```

Generate SHA-256 verification metadata:

```bash
./gradlew --write-verification-metadata sha256 build
```

The second command creates or updates `gradle/verification-metadata.xml` for the artifacts resolved during that run. Review checksums from trusted sources before committing the metadata. Do not treat self-generating checksums from an unvetted dependency as proof that the dependency is safe; bootstrapping must occur in a trusted environment with release source verification.

Version locking does not replace artifact verification: the same coordinates/version still need their downloaded content verified. Conversely, a valid checksum does not stop a newer version from being resolved if the build declares dynamic dependencies. You need both.

## 5. Gradle: Running Clean Builds and Inspecting Dependencies

Clean build including unit tests and verification tasks:

```bash
./gradlew clean build
```

`build` depends on `check` and `assemble`; `check` runs the project's configured tests and verification tasks. If you only want to run verification/tests:

```bash
./gradlew clean check
```

Inspect the dependency tree:

```bash
./gradlew dependencies
```

Find out why a specific dependency was selected:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

`--offline` forces Gradle to use only artifacts already present in the cache; it is useful for testing offline environments but does not replace locking/verification. `--refresh-dependencies` tells Gradle to re-check dependency state from repositories; do not enable it by default in CI because it ties the build to repository and network state.

When investigating stale outputs or interfering caches, you can run `./gradlew clean build --no-build-cache`. This is a diagnostic step; a properly configured build cache can still be used safely to speed up builds and does not replace pinning build inputs.

## 6. Maven: Pinning the Wrapper, Compiler, and Test Plugins

The Maven Wrapper (`mvnw`, `mvnw.cmd`) downloads and uses the Maven release declared in `.mvn/wrapper/maven-wrapper.properties`. Commit the Wrapper files so developers and CI do not depend on a locally installed Maven. At the time of this update, Maven 3.10.2 is the stable release recommended by Apache; Maven 4.0.0-rc-7 is still a release candidate and not yet the default production choice.

Configuration example:

```properties
distributionUrl=https\://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.10.2/apache-maven-3.10.2-bin.zip
distributionSha256Sum=<sha256-of-maven-distribution>
wrapperSha256Sum=<sha256-of-maven-wrapper-jar-if-using-wrapper-jar>
```

Checksums must come from official release sources; never fill in guessed values. `distributionSha256Sum` verifies the Maven distribution; `wrapperSha256Sum` verifies the Wrapper JAR if the project's Wrapper type uses one. With the `only-script` type, the Wrapper structure differs and there is no Wrapper JAR to verify.

### Declaring Release and Plugin Versions in `pom.xml`

Example configuration covering compilation, testing, and reproducible archives:

```xml
<properties>
    <maven.compiler.release>26</maven.compiler.release>
    <project.build.outputTimestamp>2026-11-27T00:00:00Z</project.build.outputTimestamp>
</properties>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                    <encoding>UTF-8</encoding>
                    <proc>full</proc>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
            </plugin>
        </plugins>
    </pluginManagement>

    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <executions>
                <execution>
                    <id>enforce-dependency-convergence</id>
                    <goals>
                        <goal>enforce</goal>
                    </goals>
                    <configuration>
                        <rules>
                            <dependencyConvergence/>
                        </rules>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Plugins in `pluginManagement` have centrally managed versions and configurations. Failsafe is declared in `plugins` to bind its two integration test goals to the lifecycle; Enforcer is enabled to check dependency convergence. Surefire runs unit tests in the `test` phase; Failsafe runs integration tests in `integration-test` and checks results in `verify`.

The example sets `<proc>full</proc>` when the project declares annotation processors. If the project does not use annotation processing, choose `<proc>none</proc>`. With newer JDKs, explicitly configure the annotation processing mode and declare processor dependencies instead of relying on automatic processor discovery on the classpath. Annotation processors are code executed during the build, so their dependencies also need to be pinned and verified.

`project.build.outputTimestamp` provides a fixed timestamp for plugins that support reproducible archives. The example value is a fixed UTC timestamp; a release pipeline can update it based on the commit timestamp or an agreed release rule.

## 7. Maven: Selecting a Dedicated JDK Toolchain

Maven can run on one JDK while compiler and test plugins use another JDK via Maven Toolchains. This decouples the JVM running Maven from the JDK performing compilation and testing.

In `~/.m2/toolchains.xml` on the build machine:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>[26,27)</version>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/jdk-26</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

The path `/opt/jdks/jdk-26` is an example; replace it with the JDK 26 directory provisioned on the machine. The range `[26,27)` selects a JDK with major version 26 and allows patch updates within that major release. If you need to lock an exact patch/vendor, use matching criteria in toolchains and pin the distribution in the CI image.

Declare the Maven Toolchains Plugin in `pom.xml` to select the toolchain:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.2.0</version>
    <executions>
        <execution>
            <goals>
                <goal>toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>[26,27)</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

Compiler, Surefire, and Failsafe are toolchain-aware plugins. Check the Maven log to confirm which toolchain was selected. `mvnw --version` only reports the JVM running Maven; it does not prove the compiler plugin used the same JDK.

If no toolchain is configured, the compiler defaults to the `javac` of the JDK running Maven. In that case, pin `JAVA_HOME`/JDK on the build agent and check `mvnw --version`.

## 8. Maven: Running Clean Verify and Inspecting Dependencies

A clean build includes compiling, unit testing, packaging, and configured verification goals:

```bash
./mvnw --batch-mode --no-transfer-progress clean verify
```

On Windows:

```powershell
./mvnw.cmd --batch-mode --no-transfer-progress clean verify
```

`verify` traverses the preceding phases of the Maven lifecycle and runs Failsafe `verify` if the plugin is configured. Use `install` when you need to install the artifact into the local repository for another project; use `deploy` when intentionally publishing to a remote repository. Standard CI checks should stop at `verify`.

Inspect the dependency tree:

```bash
./mvnw dependency:tree
```

Inspect the POM after applying parent, profiles, and plugin management:

```bash
./mvnw help:effective-pom
```

Run offline when the repository cache already holds all required artifacts:

```bash
./mvnw --offline --batch-mode clean verify
```

Offline mode helps detect whether the build still relies on downloading new dependencies; it does not prove artifacts are verified or dependencies are pinned. Do not use `-U` in regular clean builds because it forces Maven to re-check snapshot/release metadata from repositories.

## 9. Locking Dependency and Plugin Versions

Dependencies are part of the build inputs. Pinning direct dependencies while allowing transitive dependencies to float can still yield different results.

| Build Tool | How to Control |
| --- | --- |
| Gradle | Version catalog or explicit versions, dependency locking, dependency verification |
| Maven | Explicit versions, pinned `dependencyManagement`/BOM, Enforcer rules, and repository policy |
| Both | Pin plugins/build extensions, avoid version ranges, `latest.release`, `1.+`, and `SNAPSHOT` for release builds |

With Maven, use a fixed-version BOM to manage groups of related dependencies. Inspect `dependency:tree` to find overridden transitive dependencies or multiple versions coexisting. Enforcer `dependencyConvergence` can fail the build when the dependency graph does not converge according to project rules.

With Gradle, dependency locking preserves resolved versions; dependency verification preserves approved checksums/signatures. When upgrading a dependency, update the lock and verification metadata in a reviewed change, then run the full test suite.

Never use a version range or `SNAPSHOT` in a released artifact if reproducibility is a goal. For internal dependencies, the repository needs an immutable version policy: never overwrite an already published artifact under the same coordinates/version.

## 10. Reproducible Archives and Build Environment

Even when source code and dependencies are identical, archives can differ byte-for-byte due to timestamps, entry ordering, encoding, or the build environment.

With Gradle, the `AbstractArchiveTask` configuration shown earlier sets:

- `isPreserveFileTimestamps = false`: strips source file timestamps from the archive.
- `isReproducibleFileOrder = true`: writes archive entries in a deterministic order.

With Maven, `project.build.outputTimestamp` provides a fixed timestamp for plugins that support reproducible output. You must use plugin versions that support this feature; Maven reproducibility is a plugin-level capability, and not every plugin produces identical output automatically.

Environmental factors that should be pinned or recorded:

- JDK vendor, version/patch, OS, and CPU architecture.
- Maven/Gradle Wrapper version and distribution checksum.
- Plugins, build extensions, annotation processors, and transitive dependencies.
- Locale, timezone, encoding, line endings, and environment variables affecting output.
- Release timestamp, source commit, and working tree status.
- Repositories/mirrors used to resolve artifacts.

Maven can perform basic reproducibility checks by building/installing, rebuilding, and comparing artifacts:

```bash
./mvnw clean install
./mvnw clean verify artifact:compare
```

Comparing on the same machine only catches certain causes of non-reproducibility. For stronger verification, rebuild the same commit in an independent environment and compare artifacts by checksum or a tool like `diffoscope`.

## 11. Testing Java 26 and Java 27 Compatibility

If an artifact is released for Java 26, compile with `--release 26` on JDK 26. You can add a CI matrix running tests on both JDK 26 and JDK 27:

| Job | Build JDK/Toolchain | Compiler Release | Runtime Test | Goal |
| --- | --- | --- | --- | --- |
| Release baseline | JDK 26 | 26 | JDK 26 | Confirm primary target runtime |
| Forward compatibility | JDK 27 | 26 | JDK 27 | Detect runtime changes or new warnings |

When testing on JDK 27, do not raise `--release` to 27 unless the product intentionally changes its baseline. Keeping the release target at 26 catches accidental use of APIs introduced only in JDK 27.

With Gradle, you can use two CI jobs and swap the toolchain/test launcher per job while keeping `options.release.set(26)`. With Maven, configure Maven Toolchains on each agent or provide both toolchains and select via profile/CI property. Do not allow toolchains to be picked arbitrarily from whatever JDKs happen to be installed on a developer machine.

If a project uses Java 26 preview features, create a separate job with `--enable-preview` for the compiler and test JVM, and run it on JDK 26. Do not mix preview class files into stable artifacts or run them on JDK 27.

## 12. Recommended CI Workflow

A Java 26 build pipeline can follow this flow:

```text
Checkout source commit
        |
        v
Verify Wrapper + JDK/toolchain version
        |
        v
Resolve locked dependencies
        |
        v
Clean compile with --release 26
        |
        v
Unit tests
        |
        v
Integration tests
        |
        v
Package + reproducibility checks
        |
        v
Archive artifact + checksums + build metadata
```

Corresponding build commands:

```bash
# Gradle
./gradlew clean build

# Maven
./mvnw --batch-mode --no-transfer-progress clean verify
```

After building, archive the source commit, JDK vendor/version, build tool version, dependency lock/verification state, test reports, and artifact checksums. If the release pipeline includes JAR signing, sign the exact built and verified artifact; never rebuild or modify the archive after signing.

## 13. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Build succeeds on machine A but fails on machine B | Different JDK/build tool or unlocked dependencies | Use Wrapper, toolchain, lock state, and verify input versions |
| `invalid source release: 26` | Selected compiler JDK is too old | Check toolchain/compiler JDK and upgrade to JDK 26 |
| Compiled on JDK 27, fails on Java 26 with `NoSuchMethodError` | Code references an API available only in JDK 27 | Use `--release 26` when compiling for target Java 26 |
| Gradle reports unsupported JVM 26/27 | Gradle Wrapper is too old | Use Gradle 9.4.0+ for JDK 26 or 9.8.0+ for JDK 27 |
| Maven runs on JDK 27 despite JDK 26 toolchain | Confusing the JVM running Maven with the compiler toolchain | Check `mvnw --version`, configure Toolchains, and read compiler logs |
| Build downloads a different version next time | Dynamic versions, ranges, SNAPSHOTs, or unlocked transitive dependencies | Pin versions, update lock state, and use BOM/`dependencyManagement` |
| Gradle dependency verification fails | Checksum/signature mismatch or stale metadata | Verify the artifact from a trusted source before updating verification metadata |
| Clean build still produces JARs with different checksums | Timestamps, entry order, JDK patch, or environment differences | Enable reproducible archives, pin environment, and compare with `diffoscope` |
| Unit tests run but integration tests do not | Failsafe execution not declared or wrong phase invoked | Bind `integration-test` and `verify`; run `mvn verify` |
| Annotation processors do not run or run unexpectedly | Ambiguous `proc` mode or processor path | Choose `full` or `none` and declare processor dependencies explicitly |
| Offline build fails | Cache lacks required plugins/dependencies | Run an online build in a trusted environment, then verify offline |

## 14. Checklist Before Accepting a Clean Build

- [ ] Use Maven Wrapper or Gradle Wrapper with a pinned version.
- [ ] Verify checksums of the Wrapper distribution and Wrapper JAR if applicable.
- [ ] Pin the JDK toolchain; record vendor, patch, OS, and architecture.
- [ ] Set `--release 26` for artifacts targeting Java 26.
- [ ] Pin plugins, build extensions, annotation processors, and direct/transitive dependencies.
- [ ] Enable Gradle dependency locking/verification or Maven dependency management/Enforcer as appropriate.
- [ ] Use an immutable repository; never republish a dependency under an existing version.
- [ ] Run `clean build` or `clean verify` to remove stale outputs and run all verifications.
- [ ] Wire both unit tests and integration tests into the lifecycle.
- [ ] Use deterministic timestamps and archive ordering when bit-for-bit reproducible artifacts are required.
- [ ] Record source commit, build metadata, test reports, and artifact checksums.
- [ ] Add testing on JDK 27 for forward compatibility while keeping `--release 26`.

## Key Takeaways

- `clean` deletes old outputs; it does not pin the JDK, plugins, dependencies, or environment.
- `--release 26` locks the language, API, and target bytecode to Java 26; `-source`/`-target` alone are insufficient to lock the API surface.
- Toolchains select the compile/test JDK; the JVM running Maven/Gradle is a separate setting.
- Gradle 9.4.0+ supports running/toolchains on JDK 26; 9.8.0+ supports JDK 27.
- Use the Wrapper and verify distribution checksums; do not rely on a globally installed build tool as the version source of truth.
- Dependency locking pins versions; dependency verification checks artifact contents. The two mechanisms complement each other.
- Maven uses `maven.compiler.release`, toolchains, explicit plugin versions, and `clean verify`.
- Unit tests run in Surefire; integration tests run in Failsafe and are verified in the `verify` phase.
- Reproducible builds require controlling timestamps, archive order, JDK patch, OS, encoding, and artifact-producing plugins.
- When testing on JDK 27 while releasing for Java 26, keep `--release 26`.
- Preview features require matching compile and runtime JDK releases and should be kept separate from stable release builds.

## References

- [The `javac` Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html) — `--release`, classpath/module path, annotation processing, and compile target.
- [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — Supported JDKs for running Gradle and toolchains per release.
- [Gradle Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — Selecting compile/test JDKs independently from the JVM running Gradle.
- [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — Pinning the Gradle distribution and verifying SHA-256 checksums.
- [Gradle Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html) — Locking transitive dependency versions.
- [Gradle Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html) — Verifying dependency checksums and signatures.
- [Maven Compiler Plugin — compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — Configuring `release`, encoding, annotation processing, and output timestamp.
- [Maven Toolchains Guide](https://maven.apache.org/guides/mini/guide-using-toolchains.html) — Separating the JDK running Maven from the JDK used by compiler/test plugins.
- [Maven Wrapper](https://maven.apache.org/tools/wrapper/) — Pinning the Maven distribution and verifying Wrapper/distribution checksums.
- [Maven Wrapper Plugin](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html) — `distributionSha256Sum` and `wrapperSha256Sum`.
- [Apache Maven Downloads and Release History](https://maven.apache.org/download.cgi) — Distinguishing stable Maven 3.10.2 from the Maven 4 release candidate at the time of update.
- [Maven Surefire/Failsafe](https://maven.apache.org/surefire/) — Unit tests, integration tests, and lifecycle phases.
- [Configuring for Reproducible Builds — Maven](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — `project.build.outputTimestamp`, comparing, and diagnosing artifact differences.
