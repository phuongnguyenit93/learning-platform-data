# Choosing the Right JDK and CI Image for Your Project

This lesson is part of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module provides hands-on guidance for designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

A stable Java pipeline starts with choosing the right JDK and CI environment. If an image uses a JDK incompatible with the project, Maven/Gradle or its plugins may fail to run; if it only includes a JRE, the job may lack the compiler and development tools; and if the image uses a different operating system or architecture than the target environment, the build may fail or produce a package that cannot run when deployed.

Choosing an image is not just about the Java version number. You need to cross-check the Java version required by the source code, the JDK version used to run the build tool, the target bytecode/API version, the Maven/Gradle version, native libraries, operating system, CPU architecture, and runner security requirements.

After this lesson, you will be able to identify the appropriate JDK version from project configuration, distinguish between a JDK and a JRE, select an image for Maven or Gradle, configure a GitLab job based on the executor, and make the build environment reproducible between developer machines and CI.

## 1. Start from the Project's Java Requirements

Before choosing an image, determine which Java version the project requires and which part of the process that requirement applies to. A project may use a newer JDK to run Maven/Gradle while still compiling source code down to an older Java version for compatibility with a legacy runtime environment.

Common places where version information is declared:

| Where Declared | What to Check | Meaning |
| --- | --- | --- |
| `pom.xml` | `maven.compiler.release`, `maven.compiler.source`, `maven.compiler.target`, or `maven-compiler-plugin` configuration | Target language, API, and bytecode version of the Maven build |
| `build.gradle` / `build.gradle.kts` | Java toolchain, `sourceCompatibility`, `targetCompatibility` | JDK used to compile/test and output compatibility level |
| `gradle/wrapper/gradle-wrapper.properties` | `distributionUrl` | Gradle Wrapper version downloaded and used by the pipeline |
| `mvnw`, `.mvn/wrapper/` | Maven Wrapper configuration | Standardized Maven version used by the project |
| `.java-version`, `.tool-versions`, or equivalent config file | JDK version agreed upon by the team | Hint for development and CI environments |
| Dockerfile or deployment manifest | Runtime base image | Java version the application actually needs at runtime |

Not every project has all of the files above. Treat the build configuration actively used by the project as the authoritative source, then verify it against the target runtime and the compatibility documentation of the build tool and plugins.

### Distinguish Three Java Versions

When reading configuration, separate three concepts:

1. **Build-execution JDK:** the JDK installed in the CI image and used to run the compiler, Maven/Gradle, plugins, and tests.
2. **Compile target version:** the Java version for which the compiler generates bytecode and restricts usable APIs.
3. **Runtime JDK/JRE:** the Java version on the host or image running the application after deployment.

For example, a project can run its build on JDK 21 while compiling with `--release 17`, and then deploy onto a Java 17 runtime. This is a valid setup if Maven/Gradle and plugins support JDK 21, the source code does not use APIs newer than Java 17, and dependencies are compatible with the target runtime.

If you only set `source` and `target`, the compiler may still allow access to newer APIs present in the active JDK. With Maven, `maven.compiler.release` is usually the clearer choice because it jointly enforces syntax, bytecode, and APIs for the target version.

## 2. How Do JDK and JRE Differ?

**JDK (Java Development Kit)** contains the runtime along with development tools such as `javac`, `javadoc`, `jlink`, and tools required to compile, package, or analyze an application. **JRE (Java Runtime Environment)** focuses on running Java applications; minimal runtime images may omit the compiler and build tools.

| CI Requirement | Suitable Environment | Reason |
| --- | --- | --- |
| Compiling Java source code | JDK | Requires `javac` and development libraries |
| Running Maven/Gradle builds and tests | JDK compatible with the build tool | Plugins may require the compiler, toolchain, and JDK tools |
| Running an already-packaged application | JRE or runtime image with a Java runtime | Compiler is not needed in the application runtime environment |
| Creating a minimal runtime with `jlink` | JDK at the build step, runtime image at the run step | `jlink` is a JDK tool; the final image can include only the required runtime modules |

For standard build/test jobs, start with a JDK image. Using a JRE image for a compile job typically fails due to missing `javac` or development tools. For jobs that only inspect or run an already-built binary, a runtime image can be lighter if it includes the necessary tools.

## 3. Choosing a Compatible JDK Version

Choose the version based on the compatibility of the entire toolchain, not just whether the source code compiles on a personal machine.

### Check Compatibility

Before upgrading the JDK, check:

- Whether the source code and libraries support the target Java version.
- Whether the Maven/Gradle Wrapper version can run on that JDK.
- Whether compiler, test, coverage, packaging, and static analysis plugins are compatible.
- Whether frameworks or annotation processors support that JDK.
- Whether the production runtime is recent enough to run the generated bytecode and APIs.
- Whether native libraries or JNI have binaries matching the image's OS and architecture.

Java versions widely used in enterprise projects include 8, 11, 17, 21, and newer LTS releases. Legacy projects may require an older JDK; newer projects should pick a version that is still supported by the organization and compatible with their frameworks and build tools. Do not upgrade the JDK in a pipeline simply by changing the image tag without checking the affected plugins and runtime.

### Verify the JDK in the Job

At the start of the pipeline, print non-sensitive version details:

```yaml
inspect-java:
  image: eclipse-temurin:21-jdk
  script:
    - java -version
    - javac -version
    - echo "JAVA_HOME=$JAVA_HOME"
```

`java -version` shows the runtime being invoked; `javac -version` confirms the compiler is present. `JAVA_HOME` should point to the JDK matching the image. If `java` and `javac` come from two different installations in `PATH`, the build may use inconsistent versions.

## 4. Choosing an Image for Maven or Gradle

GitLab CI/CD uses the `image` keyword to choose a container image for a job when the executor supports containers. There are two common approaches:

- Use an image with Maven/Gradle and the appropriate JDK preinstalled.
- Use a general JDK image, then run the Maven Wrapper or Gradle Wrapper committed to the repository.

### Maven Image with Maven Preinstalled

A Maven image is convenient when you want the Maven and JDK versions specified directly in the tag:

```yaml
maven-verify:
  image: maven:3.9-eclipse-temurin-21
  stage: test
  script:
    - java -version
    - mvn -version
    - mvn -B -ntp clean verify
```

The tag in the example illustrates a Maven 3.9 image running on JDK 21. Choose a specific tag that is still supported by the vendor and compatible with your project; do not rely on `latest`, as tag contents can change over time.

### JDK Image and Maven Wrapper

If the repository has Maven Wrapper committed, use a JDK image and let the wrapper select the Maven version:

```yaml
maven-verify:
  image: eclipse-temurin:21-jdk
  stage: test
  script:
    - java -version
    - ./mvnw --version
    - ./mvnw -B -ntp clean verify
```

Maven Wrapper helps the team standardize the Maven version across developer machines and CI. The repository must include `mvnw`, `.mvn/wrapper/`, and a valid wrapper configuration; on Linux, `mvnw` must have execute permission. The wrapper may download the Maven distribution on first run, so the runner needs access to the download source or a managed mirror/cache.

### Gradle Image or Gradle Wrapper

If using a preinstalled Gradle image:

```yaml
gradle-test:
  image: gradle:8-jdk21
  stage: test
  script:
    - java -version
    - gradle --version
    - gradle clean test
```

If the repository includes Gradle Wrapper, a JDK image is sufficient:

```yaml
gradle-test:
  image: eclipse-temurin:21-jdk
  stage: test
  script:
    - java -version
    - ./gradlew --version
    - ./gradlew --no-daemon clean test
```

Gradle Wrapper reads the Gradle version from `gradle-wrapper.properties`. This is generally the right way to ensure every environment uses the same build tool version. Verify whether the Gradle version supports the build-execution JDK; some older Gradle versions cannot run on a newer JDK even when the project compiles against an older target.

The Maven/Gradle tags above are examples of image selection structure. Before using them, verify the exact tag on the vendor registry, its support lifecycle, and published architectures.

## 5. Use Java Toolchains to Separate Build JDK and Compile JDK

A build can run on a newer JDK while requiring compilation with a different JDK. Maven/Gradle Java toolchains let you explicitly declare the compiler/test JDK instead of relying entirely on `JAVA_HOME`.

### Maven Compiler Release

Example `pom.xml`:

```xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

The build can run on JDK 21 while the compiler produces bytecode and restricts APIs to Java 17 if Maven Compiler Plugin is compatible and properly configured. Setting `release` explicitly helps prevent accidentally using APIs only available in newer JDKs.

If the project requires a separate compiler JDK, Maven Toolchains Plugin can select a toolchain declared on the runner. In that case, the image must have the required JDK installed and provide the proper toolchain configuration; merely declaring a version in `pom.xml` does not create a missing JDK.

### Gradle Java Toolchain

Example `build.gradle`:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Gradle uses a Java 17 toolchain for the appropriate tasks, while the Gradle daemon can run on a different JDK if that Gradle version supports it. The toolchain JDK must already be available or provisioned by Gradle according to your organization's configuration and network policy. Do not assume a JDK 21 image automatically includes JDK 17.

### JDK Selection Matrix

| Build JDK | Compile Target | Production Runtime | Assessment |
| --- | --- | --- | --- |
| 17 | 17 | 17 | Straightforward setup, easy to keep consistent |
| 21 | 17 | 17 | Valid if build tool/plugins support JDK 21 and compiler uses `release 17` |
| 17 | 21 | 21 | Cannot normally compile target 21 with JDK 17; upgrade the build JDK |
| 21 | 21 | 17 | Incompatible if the app requires Java 21 APIs/bytecode while runtime is only Java 17 |

Make sure the runtime can execute the bytecode and APIs used by the application. Setting a lower compile target does not automatically guarantee that all third-party dependencies are compatible; check dependencies and test on the target runtime.

## 6. Choosing Image Variants by OS and Architecture

Two images with the same JDK version can still differ in base operating system, C library, package manager, certificate store, shell, and CPU architecture. These differences affect plugins, native libraries, and CI script commands.

| Variant | Characteristics | When Suitable |
| --- | --- | --- |
| Debian/Ubuntu-based | Typically uses glibc, has common packages and broad tool compatibility | General Java builds, native plugins, or varied system tools |
| Alpine-based | Compact image, typically uses musl libc and BusyBox | Projects that have verified dependency/native tool compatibility with Alpine |
| Slim/minimal | Fewer system packages, smaller image footprint | Jobs needing a lean environment where required tools are known |
| Windows-based | Windows tools and filesystem | Projects requiring Windows APIs, Windows tools, or specialized builds |

### Alpine and musl

Alpine can reduce image size, but uses musl instead of glibc. Some native libraries, monitoring agents, testing tools, or binaries compiled for glibc may not run directly. If your project uses JNI, JavaFX native components, or dependencies with native classifiers, test thoroughly before choosing Alpine.

Do not pick an image solely because it is small. Total pipeline duration also depends on image pulls, package installation, caching, compatibility, and time spent debugging environment issues.

### CPU Architecture

Runners may run on `amd64`/`x86_64` or `arm64`/`aarch64`. The image must support the runner's architecture. For pure Java applications, bytecode is typically portable across architectures if the runtime and dependencies are compatible; however, native libraries, JNI, browser drivers, and packaging tools can depend on CPU architecture.

If the pipeline runs across multiple runner types, check the architecture in a job:

```yaml
inspect-platform:
  image: eclipse-temurin:21-jdk
  script:
    - uname -m
    - cat /etc/os-release
    - java -XshowSettings:properties -version 2>&1 | grep -E 'os.arch|java.version|java.vendor'
```

On Windows runners or minimal images without `uname`, `cat`, or `grep`, use equivalent commands or a suitable diagnostic image. Avoid depending on tools available in only one image variant if the job must run across multiple operating systems.

## 7. Build Image and Runtime Image Can Differ

A build image needs a JDK, Maven/Gradle, compiler, and testing tools. A runtime image usually only needs the Java runtime and the application artifact. Using the same large image for both build and production increases image size, package count, and the runtime environment's attack surface.

Example multi-stage Dockerfile:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -ntp clean package -DskipTests

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/app.jar ./app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The `build` stage uses JDK and Maven to produce the JAR; the runtime stage uses a JRE image to run the application. The example assumes the artifact is built at `target/app.jar` and the Java 21 runtime is compatible with the bytecode. In a real pipeline, do not skip tests just to speed up the build; run tests in a dedicated CI job and package according to release policy.

If the application uses native libraries or needs specific certificates, locales, or timezones, the runtime image must include them. Test the actual application on the final runtime image, not only on the build image.

## 8. Configuring `image` in GitLab CI by Executor

The `image` keyword behaves differently depending on the executor:

- **Docker executor:** The runner creates a container from the image declared in the job or `default:image`.
- **Kubernetes executor:** The image is used for the build container in the pod according to Runner configuration; service/helper containers are configured separately.
- **Shell executor:** Commands execute directly on the host machine. The `image` keyword does not create a container and does not change the JDK installed on the host.
- **SSH executor:** Jobs run on a remote host over SSH; the JDK/build tools must be installed on the target machine per Runner configuration.

Example declaring a default image and overriding it for a specific job:

```yaml
default:
  image: eclipse-temurin:21-jdk

stages:
  - test
  - package

unit-test:
  stage: test
  script:
    - java -version
    - ./mvnw -B -ntp test

package-app:
  stage: package
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn -B -ntp package -DskipTests
  artifacts:
    paths:
      - target/*.jar
```

The `unit-test` job uses the JDK image and Maven Wrapper; `package-app` overrides the image with one that has Maven preinstalled. Both jobs may use the same JDK, but the Maven version, configuration, and dependencies must stay aligned for consistent output. If the build tool version is not controlled, use the Wrapper in both jobs or the same pinned Maven image.

With the Shell executor, install the right JDK on the host and verify `JAVA_HOME`, `PATH`, `java -version`, and `javac -version`. Do not expect changing `image:` in YAML to alter a Shell runner's environment.

## 9. Pin Images and Make Build Environments Reproducible

Tags like `21-jdk` or `latest` can be updated over time. If a tag's contents change, two pipelines running the same commit at different times can end up using different images. To improve reproducibility:

1. Choose a specific JDK version instead of `latest`.
2. Choose an image tag with a well-defined OS and architecture.
3. When strict immutability is required, pin the image using a verified `sha256` digest.
4. Use Maven Wrapper or Gradle Wrapper to lock the build tool version.
5. Declare the Java toolchain or compile release in the build configuration.
6. Lock dependencies with Maven/Gradle locking or an appropriate dependency verification mechanism.
7. Pull images from trusted registries; update in a controlled manner and scan for vulnerabilities per policy.
8. Record the JDK, build tool, commit SHA, and image digest in build metadata.

Example referencing an image by digest:

```yaml
build-java:
  image: eclipse-temurin:21-jdk@sha256:<verified-image-digest>
  script:
    - java -version
    - ./mvnw -B -ntp clean verify
```

`<verified-image-digest>` is a placeholder; replace it with an actual digest obtained and verified from a registry trusted by your organization. Do not copy an unverified digest just to make the config look pinned. When updating an image, review the change as part of a toolchain update.

### Certificates, Timezone, and Locale

Some CI failures are unrelated to the Java version and instead happen because the image lacks CA certificates, timezone data, or locales. If Maven/Gradle downloads dependencies over HTTPS, the image's trust store must trust the endpoint's CA. If tests depend on timezone or encoding, set the timezone/locale explicitly and verify the image includes the necessary data.

Do not disable TLS verification or import untrusted certificates just to make dependency downloads pass. For internal CAs, obtain certificates from a trusted source and manage them according to your organization's security process.

## 10. Example Java Pipeline with Version Checks and Artifacts

The example below uses a JDK 21 image, Maven Wrapper, caches the local repository, and saves the JAR and test reports:

```yaml
image: eclipse-temurin:21-jdk

stages:
  - verify
  - package

variables:
  MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"

cache:
  key:
    files:
      - pom.xml
  paths:
    - .m2/repository/
  policy: pull-push

verify-java:
  stage: verify
  script:
    - java -version
    - javac -version
    - ./mvnw --version
    - ./mvnw -B -ntp clean verify
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/*.jar
    expire_in: 1 week

package-java:
  stage: package
  needs:
    - job: verify-java
      artifacts: true
  script:
    - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"
    - sha256sum target/*.jar
```

This example illustrates a Maven flow; adjust it to match your module structure and actual JAR names. In multi-module projects, artifacts may live in subdirectories such as `module-a/target/`. The root `pom.xml` may not cover dependency changes in child modules; the cache key may need to include the relevant POMs or use another suitable key. If JUnit reports are not generated because the build fails early, GitLab may report missing report files; inspect the logs and actual paths.

If using Gradle, replace the Wrapper command and report paths:

```yaml
verify-gradle:
  image: eclipse-temurin:21-jdk
  stage: verify
  script:
    - java -version
    - ./gradlew --version
    - ./gradlew --no-daemon clean test build
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/**/TEST-*.xml
    paths:
      - build/libs/*.jar
    expire_in: 1 week
```

Report and JAR paths depend on the project's Gradle configuration. Verify which tasks produce reports before declaring artifacts.

## 11. Troubleshooting When JDK or Image Is Mismatched

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `java: command not found` | Image lacks Java, `PATH` is wrong, or Shell runner has no JDK installed | Check executor, `PATH`, `JAVA_HOME`, and `java -version` |
| `javac: command not found` | Using a JRE/runtime image instead of a JDK | Switch to a JDK image for compile jobs |
| Maven/Gradle fails to run on current JDK | Build tool or plugin is too old for the JDK | Check Wrapper version and tool/plugin compatibility matrix |
| `Unsupported class file major version` | Runtime or analysis tool cannot read bytecode produced by a newer JDK | Compare build JDK, compile target, and bytecode-reading runtime/tool |
| App works in CI but fails in production | Production runtime is older than target or lacks native dependencies/config | Check runtime image, target Java APIs, OS/architecture, and native libraries |
| Native library error on Alpine | Binary requires glibc while image uses musl or lacks packages | Try a glibc-based image or build Alpine-compatible dependencies |
| Wrapper fails to download distribution | Runner cannot reach URL, or proxy/certificate/mirror is misconfigured | Check network, CA trust, and wrapper distribution URL |
| Pipeline behaves differently across runners | Mutable image tag, different architecture/OS, or different host JDK | Pin tag/digest and print environment metadata in the job |
| `JAVA_HOME` does not match `java` | Multiple JDKs in image/host or `PATH` prioritizes another installation | Print `which java`, `java -version`, `javac -version`, and `JAVA_HOME` |

Short inspection workflow:

1. Confirm the runner executor and whether the `image` setting actually applies.
2. Print `java -version`, `javac -version`, Maven/Gradle version, and `JAVA_HOME`.
3. Read the project's compiler/toolchain configuration and target runtime.
4. Check OS, architecture, libc, CA certificates, and native dependencies.
5. Verify the image tag/digest, Wrapper distribution, and dependency locks.
6. Re-run the job on a pinned image and compare logs and build metadata.

## 12. Key Takeaways for Choosing JDK and Images

- Choose the JDK based on source code, build tool, plugins, and target runtime requirements—not simply the newest Java release.
- Use a JDK for compiling and testing; use a JRE or minimal runtime image for running the application if compatible.
- Separate the build-execution JDK from the compile target using `maven.compiler.release` or Java toolchains when needed.
- Use Maven/Gradle Wrapper to lock the build tool version inside the repository.
- Pick an image suitable for the executor; `image:` does not create a container on a Shell executor.
- Check OS, glibc/musl, CPU architecture, certificates, timezone, and native libraries.
- Avoid `latest`; pin a specific version or a verified digest.
- Record JDK, build tool, commit, and image metadata for build traceability.

The right CI image is one that matches the toolchain and is reproducible, not necessarily the largest or newest one. When the JDK, build tool, compile target, and runtime are chosen consistently, Java pipelines suffer fewer environment issues and produce artifacts that are testable, traceable, and reliable to deploy.
