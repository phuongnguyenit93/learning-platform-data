# Synchronizing Compile JDK, Test JDK, and Runtime JDK in the Pipeline

> **Chapter:** Build and Deployment
>
> **Scope:** Building a pipeline for Java 25 applications, controlling the JDK used for compilation, running tests, and production deployment. This lesson focuses on Java toolchains, --release 25, Maven/Gradle, CI images, runtime verification, and additional flags when an application intentionally uses preview or incubator APIs.

## 1. Why synchronize the JDK across all three stages?

A Java pipeline has at least three execution environments:

1. **Compile JDK:** provides javac, annotation processors, and the APIs visible at compile time.
2. **Test JDK:** the JVM that runs unit tests, integration tests, test frameworks, agents, and child processes.
3. **Runtime JDK:** the JVM that runs the artifact on a server, container, or custom runtime image.

Beyond these three environments, Maven or Gradle also runs on its own JVM. The build tool/daemon JVM may differ from the compile and test toolchains if the project explicitly configures it.

If the stages are not controlled, errors may only surface after deployment:

- Compilation succeeds because the newer compiler sees a new API, but the production runtime does not have that API.
- Unit tests run on JDK 25, while integration tests or containers use a different JVM.
- A dependency contains class files newer than the production runtime.
- Preview APIs are compiled, but the runtime lacks --enable-preview.
- An incubator module is present on the developer machine, but missing from the runtime image.
- Different vendors, patches, or architectures alter TLS, security, GC, or native integration.

For a Java 25 module, you need to identify the target JDK, enforce the build tool to pick the right compiler/test launcher, and then verify that the deployment image actually contains the tested runtime.

## 2. Distinguishing --release, toolchain, and runtime

Three configurations are often mistaken for one another:

| Mechanism | What does it control? | What does it NOT control? |
| --- | --- | --- |
| javac --release 25 | Language rules, target class file format, and the Java/JDK API set of release 25 | Does not select which installed JDK runs the compiler; does not select the test or production JVM |
| Java toolchain 25 | Selects the JDK providing the compiler, test launcher, or Javadoc tool | Does not automatically pin the deployed runtime image; does not replace API checking via --release |
| Runtime image JDK 25 | The actual JVM running the application | Does not prove the artifact was compiled/tested with the same JDK |

--release is the current standard option for cross-compiling to a specific Java release. It checks against the APIs of the target release, preventing accidental calls to newer APIs only available in the currently installed JDK. Do not combine --release with --source or --target in the same command.

The toolchain determines which JDK binaries are used. The runtime image is an independent deployment input. To stay synchronized, all three must be declared.

~~~text
Pinned JDK distribution/build
             |
             v
       Build tool / daemon
             |
             v
   Compiler toolchain JDK 25
       javac --release 25
             |
             v
      Artifact + metadata
             |
             v
       Test launcher JDK 25
      unit + integration test
             |
             v
       Runtime image JDK 25
          smoke test / deploy
~~~

## 3. Choosing a reproducible target JDK

Do not simply write "use Java 25." Specify:

- Major version: 25.
- Vendor/distribution: e.g., Eclipse Temurin, Oracle JDK, Amazon Corretto, or an organization-approved OpenJDK build.
- Patch/build: the specific tested update version.
- Architecture: x64 or AArch64 matching the deployment environment.
- Operating system and libc if there are native dependencies.
- Build image and runtime image pinned by digest.

Example internal release metadata:

~~~text
JAVA_MAJOR=25
JAVA_VENDOR=Eclipse Adoptium
JAVA_BUILD=<exact-tested-build>
JAVA_ARCH=x64
BUILD_IMAGE=registry.example.com/build/jdk25@sha256:<digest>
RUNTIME_IMAGE=registry.example.com/runtime/jre25@sha256:<digest>
~~~

The `<...>` values are placeholders for the actual build and digest. Do not use floating tags like latest as proof that build and production use the same JDK.

### 3.1. Pinning major version vs. pinning patch version

Toolchains typically select by language version and may additionally filter by vendor/implementation. Requesting 25 does not necessarily lock the exact patch build. The resolver may pick another update if multiple JDKs satisfy the condition.

For exact reproducibility:

1. Select an approved vendor and JDK update.
2. Pin the build agent/container by image digest or an immutable internal artifact.
3. Record the java --version output in pipeline logs.
4. Update the build image and runtime image together in the same tested change.
5. Do not let a developer machine's PATH pick a different JDK automatically.

## 4. Checking which JDK is actually being used

The following commands help inspect the environment:

~~~bash
java --version
javac --version
java -XshowSettings:properties -version
~~~

java --version shows the default JVM launcher. javac --version shows the compiler on PATH. -XshowSettings:properties displays properties such as java.home, java.vendor, java.version, os.arch, and os.name.

If using Maven:

~~~bash
./mvnw --version
~~~

If using Gradle:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
~~~

Version commands show the JVM running Maven/Gradle and the build tool version. They **do not by themselves prove** that the compiler/test fork used the right toolchain. Inspect the toolchain selection logs and the test runner's JVM fork logs.

## 5. Configuring Maven to use JDK 25

Maven can run on one JVM and request a different toolchain for build plugins. The Maven Toolchains Plugin selects a JDK from the agent configuration and provides it to toolchain-aware plugins.

### 5.1. Declaring toolchain and release in pom.xml

~~~xml
<properties>
  <maven.compiler.release>25</maven.compiler.release>
</properties>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-toolchains-plugin</artifactId>
      <version>3.3.0</version>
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
            <version>25</version>
          </jdk>
        </toolchains>
      </configuration>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.16.0</version>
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
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

The toolchain goal runs in the validate phase when bound as shown above. If no matching JDK is found, the build should fail early rather than silently falling back to another compiler.

maven.compiler.release restricts the target language, bytecode, and APIs. The toolchain selects the actual JDK used for the compiler. Both are needed for reproducible builds and to prevent accidental use of APIs outside release 25.

### 5.2. Declaring JDKs on the build agent

The Toolchains Plugin reads the JDKs installed on the agent from ~/.m2/toolchains.xml. Example on Linux:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
  <toolchain>
    <type>jdk</type>
    <provides>
      <version>25</version>
    </provides>
    <configuration>
      <jdkHome>/opt/jdks/jdk-25</jdkHome>
    </configuration>
  </toolchain>
</toolchains>
~~~

The path must point to the actual JDK on the agent. Do not commit personal machine paths to the repository; CI should generate this file from the JDK installed in the build image or use an approved discovery mechanism.

If vendor constraints are needed, add a vendor token under provides and a matching requirement in pom.xml. The vendor value must match the metadata in the toolchains file; Maven does not verify that the jdkHome path actually contains the declared vendor/version.

### 5.3. Synchronizing the test JVM

Surefire runs unit tests and Failsafe runs integration tests. Once the Maven Toolchains Plugin has selected the primary JDK, toolchain-aware versions of Surefire/Failsafe use that toolchain as the test JVM by default.

If an execution needs a different JDK, a dedicated jdkToolchain can be configured on the plugin. Only do this when you have an intentional test matrix, such as testing compatibility across JDK 25 and JDK 27.

mvn --version only describes the JVM launching Maven. Inspect the toolchain logs and Surefire/Failsafe JVM fork logs to confirm the test launcher.

## 6. Configuring Gradle to use JDK 25

Gradle separates the JVM running the Gradle daemon from the Java toolchain used for the project. The project toolchain ensures compile, test, and Javadoc tasks use the selected JDK.

Example build.gradle.kts:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.jvm.toolchain.JavaLanguageVersion
import org.gradle.jvm.toolchain.JvmVendorSpec

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 25
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(25)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

JvmVendorSpec.ADOPTIUM is an example for an organization choosing Temurin. If using another vendor, choose the corresponding vendor or omit the vendor constraint if policy permits. Pinning the build image is still necessary if you want to lock a specific patch/build.

options.release = 25 prevents the compiler from using APIs newer than Java 25. The toolchain selects JDK 25 to provide the compiler and launcher. If you only set options.release without setting a toolchain, Gradle may still use a compiler from a different JDK.

### 6.1. The Gradle daemon JVM is a separate choice

The Gradle daemon is launched by the build environment, typically via JAVA_HOME or the daemon JVM configuration. This is not the project's JavaCompiler or JavaLauncher.

For a stable pipeline:

- Use Gradle Wrapper to lock the Gradle version.
- Choose a daemon JVM supported by that Gradle version.
- Configure the project toolchain to JDK 25.
- Choose the same JDK vendor for compile/test if that is a release requirement.
- Pin the container/build agent to lock the patch and architecture.

Gradle Daemon JVM criteria can be stored in the repository to select the JVM running the daemon. Do not confuse those criteria with the project toolchain.

### 6.2. Avoiding silent fallbacks

Gradle can auto-detect JDKs and, if configured with a repository resolver, automatically download missing toolchains. This is convenient for developers, but release CI needs to know the exact JDK being used.

- Explicitly declare language version and vendor.
- Only configure organization-approved download repositories.
- Log the javaToolchains output.
- Fail the build if no matching toolchain is found.
- Do not rely solely on JAVA_HOME or the IDE's JVM configuration.

## 7. --release 25 does not automatically select the JDK 25 runtime

--release 25 produces class files for Java 25 and restricts APIs to Java 25. It does not bundle a JVM into the JAR and does not force the production machine to have JDK 25 installed.

Example:

~~~bash
javac --release 25 -d out src/main/java/example/App.java
java -jar app.jar
~~~

The second command uses the first java on PATH. If PATH points to an older runtime, the application may fail at startup or when loading classes with incompatible bytecode/APIs.

The runtime must be declared separately in the deployment manifest/container image. A successful build is not proof of a successful deployment.

### 7.1. Verifying class files

You can inspect the class file major version using javap:

~~~bash
javap -verbose -classpath target/classes example.App
~~~

Java 25 uses class file major version 69. This check helps detect bytecode generated for another release, though it does not prove that runtime dependencies, native libraries, preview flags, or APIs are all compatible.

## 8. Running tests on the exact target runtime

A Java 25 pipeline should run at least:

| Stage | Required JVM | Purpose |
| --- | --- | --- |
| Unit test | JDK 25 | Verify logic and libraries in the target runtime environment |
| Integration test | JDK 25 | Verify database, HTTP client, serialization, TLS, and native integration |
| Packaging smoke test | Runtime image to be deployed | Verify the application starts from the packaged artifact |
| Production readiness test | Pinned runtime image | Confirm readiness, configuration, and dependencies at runtime |

Do not just run tests on the Gradle/Maven daemon JVM. Test tasks must use the selected launcher. Integration tests also need to verify the JVM of the application process launched by the test harness.

If production uses a minimal runtime image, run smoke tests directly inside that image. Testing on a full JDK installation can mask missing modules or filesystem files.

## 9. Preview APIs and incubator modules require synchronized extra flags

Java 25 has features in different states. Not every feature uses the same flag:

| Feature type | How to enable | Where it must be configured |
| --- | --- | --- |
| Finalized feature/API in JDK 25 | No separate preview flag needed | Compile/test/runtime as usual |
| Preview feature of JDK 25 | --enable-preview | Compiler, test JVM, and production JVM |
| Incubator module such as Vector API | --add-modules jdk.incubator.vector | Compiler, test JVM, and runtime launcher; named modules declare requires |

If using a preview API:

~~~bash
javac --release 25 --enable-preview -d out src/main/java/example/PreviewApp.java
java --enable-preview -cp out example.PreviewApp
~~~

Preview class files are tied to the exact release that produced them. Preview code compiled with JDK 25 must run on JDK 25 with preview enabled; do not carry preview artifacts over to JDK 26/27 and assume compatibility.

If using the Vector API:

~~~bash
javac --release 25 --add-modules jdk.incubator.vector -d out src/main/java/example/VectorApp.java
java --add-modules jdk.incubator.vector -cp out example.VectorApp
~~~

Incubator modules may change between JDKs. Compile, test, and run on the exact target JDK; when upgrading to a new JDK, recompile and check API/module flags.

### 9.1. Passing flags into Maven and Gradle

In Maven, configure compiler arguments for javac and JVM arguments for test forks. Example with the Vector API:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <release>25</release>
    <compilerArgs>
      <arg>--add-modules</arg>
      <arg>jdk.incubator.vector</arg>
    </compilerArgs>
  </configuration>
</plugin>

<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.6.1</version>
  <configuration>
    <argLine>--add-modules jdk.incubator.vector</argLine>
  </configuration>
</plugin>

<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>3.6.1</version>
  <configuration>
    <argLine>--add-modules jdk.incubator.vector</argLine>
  </configuration>
</plugin>
~~~

With Gradle Kotlin DSL:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf("--add-modules", "jdk.incubator.vector")
    )
}

tasks.withType<Test>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}
~~~

If the application also uses a Java 25 preview feature, add --enable-preview to the compiler and every JVM running tests or the application. Example:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}
~~~

In the production launcher, pass the corresponding flags on the command line or in the service configuration. In Maven, if another plugin also manages argLine (such as a coverage agent), merge the arguments rather than overwriting the other plugin's configuration.

Do not add --enable-preview or --add-modules by default for every application. Only enable the flag corresponding to the feature actually used, and pass the same flags to all relevant JVMs.

## 10. Synchronizing runtime image and container

A production container should pin an image containing the exact tested runtime:

~~~dockerfile
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY target/app.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The illustrative tag above only locks the major line, not the patch. A release pipeline should replace it with a specific patch tag and approved digest:

~~~dockerfile
FROM registry.example.com/runtime/temurin-25-jre@sha256:<approved-digest>
WORKDIR /app
COPY target/app.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The build image and runtime image can use different base images (full JDK vs. JRE), but should share the same vendor, major version, patch/build, and architecture if the goal is to test the exact deployment environment.

If the runtime image uses a different vendor/build, treat it as a new runtime configuration and run a separate test matrix.

## 11. Using jlink when a custom runtime image is needed

jlink creates a runtime image containing only the required set of modules rather than bundling the entire JDK. This can reduce image size and limit the deployed components.

Workflow:

1. Build the artifact with the pinned JDK 25.
2. Analyze module dependencies using jdeps.
3. Check modules loaded dynamically via reflection, service loaders, or plugins.
4. Create the runtime image with jlink from the exact target JDK vendor/build.
5. Run smoke tests and integration tests inside the newly created runtime image.

Example dependency analysis:

~~~bash
jdeps --multi-release 25 --print-module-deps target/app.jar
~~~

After confirming the required module list:

~~~bash
jlink \
  --add-modules java.base,java.logging,java.sql \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output build/runtime
~~~

The module list in the example is illustrative only. Replace it with actual dependencies and add dynamically loaded modules. If using the Vector API or other JDK modules, include those modules in the runtime image.

Do not run jlink from a JDK different from the target runtime and assume the image behaves the same. Create and verify the runtime image with the exact JDK chosen for the release.

## 12. Test matrix when supporting multiple JDKs

If the application only supports JDK 25, the pipeline enforces build/test/runtime on JDK 25. If the application declares support for multiple JDKs, expand into a matrix:

| Artifact | Test JDK | Runtime JDK | Meaning |
| --- | --- | --- | --- |
| Compile with --release 25 | 25 | 25 | Mandatory baseline |
| Compile with --release 25 | 25 | 26 | Check newer runtime |
| Compile with --release 25 | 25 | 27 | Check newer runtime within supported scope |
| Recompile/test against new release | 26 or 27 | Same release | Check when intentionally raising the target |

For finalized Java SE APIs, release 25 bytecode can generally run on newer runtimes if dependencies are compatible. This is not guaranteed for preview APIs, incubator APIs, JDK internal APIs, native libraries, or changed behaviors.

If using JDK 25 preview/incubator features, do not use a newer-runtime matrix to replace testing on JDK 25. Maintain separate artifacts for each preview/incubator JDK the application supports.

## 13. Controlling CI to prevent environment drift

A release pipeline can be organized into stages:

~~~text
1. Resolve pinned build image
2. Print java --version, javac --version, and build-tool version
3. Verify selected toolchain
4. Compile with --release 25
5. Run unit tests with JDK 25 test launcher
6. Run integration tests with JDK 25
7. Package JAR and store build metadata
8. Create pinned JDK 25 runtime image
9. Run smoke tests inside the runtime image
10. Publish the exact tested artifact/image
~~~

Operational principles:

- Use Maven Wrapper or Gradle Wrapper to lock the build tool version.
- Lock the JDK build image by digest or immutable internal artifact.
- Declare toolchains in the project rather than relying on an arbitrary PATH.
- Log java --version, javac --version, Maven/Gradle version, and toolchain path.
- Store artifact and container image checksums to ensure the tested artifact is the deployed artifact.
- Do not rebuild the artifact in the deploy stage without reason; promote the tested artifact.
- Update JDK patches through a reviewed change and re-run tests.

## 14. Diagnosing compile/test/runtime mismatches

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| UnsupportedClassVersionError | Runtime is older than bytecode target | Check class file major version and java --version inside runtime image |
| NoSuchMethodError or NoClassDefFoundError | Compile/test/runtime used different dependencies or JDK APIs | Check dependency tree, runtime JDK, and classpath/module path |
| Compiler cannot find Java 25 APIs | Compiler toolchain is too old or --release is set too low | Confirm JDK 25 compiler and target release |
| Tests pass locally but fail in CI | Local IDE/JAVA_HOME differs from CI toolchain | Print toolchain metadata and use a pinned build image |
| mvn --version shows JDK 25 but tests run on another JDK | Maven JVM differs from Surefire/Failsafe toolchain | Check toolchain selection and forked test JVM |
| Gradle daemon uses a different JDK than toolchain | JVM running Gradle daemon is separate from project toolchain | Check daemon JVM criteria and javaToolchains |
| Preview API fails at runtime | Missing --enable-preview or running wrong JDK release | Synchronize compile/test/runtime flags and JDK release |
| Incubator module not found at runtime | Runtime image lacks module or launcher did not add module | Add module to jlink image and --add-modules when needed |
| App runs on full JDK but fails in JRE image | Minimal runtime image is missing modules or native dependencies | Check jdeps, dynamically loaded modules, and smoke test inside the image |
| Same major 25 but different behavior | Different vendor, patch/build, or OS/architecture | Record full metadata and reproduce on the exact image |

## 15. Hands-on exercises

### Exercise A — Verify the three JDKs

Set up JDK 25 on a developer machine or CI. Record java --version, javac --version, mvn --version or gradle --version, along with the toolchain path.

**Pass criteria:** distinguish between the JVM running the build tool, the compiler toolchain, and the test launcher.

### Exercise B — Configure compiler release

Configure Maven or Gradle to use the JDK 25 toolchain and --release 25.

**Pass criteria:** the compiler uses JDK 25, the bytecode target is Java 25, and the compiler rejects APIs outside release 25.

### Exercise C — Run tests with the right launcher

Configure unit and integration tests to use JDK 25. Print java.version and java.vendor in the test process.

**Pass criteria:** test logs show the exact approved vendor/version.

### Exercise D — Verify the runtime image

Package the application in a runtime container or custom runtime image. Run java --version and smoke tests from that exact image.

**Pass criteria:** the runtime image uses the exact tested JDK; the application starts and readiness tests succeed.

### Exercise E — Expand the runtime matrix

If the product declares support for newer JDKs, run the same artifact on each supported runtime.

**Pass criteria:** produce a report clearly stating version, vendor, build, OS/architecture, and test results for each runtime.

## 16. Pre-release checklist

- [ ] JDK major, vendor, patch/build, and architecture selected for the release.
- [ ] Build image pinned by specific tag and immutable digest.
- [ ] Maven Wrapper or Gradle Wrapper version locked.
- [ ] Compiler toolchain uses the exact target JDK.
- [ ] Compiler sets --release 25.
- [ ] Unit tests and integration tests use the right test launcher.
- [ ] JVM running Maven/Gradle is distinguished from JVM running compiler/test.
- [ ] Preview/incubator flags are explicitly declared if the application actually uses them.
- [ ] Runtime image uses the same tested JDK vendor/build.
- [ ] Runtime image has all required modules and native dependencies.
- [ ] Smoke tests run inside the image to be deployed.
- [ ] Artifact is promoted intact from build/test to deployment.
- [ ] Build metadata stores JDK, vendor, build, toolchain, dependencies, and image digest.
- [ ] Pipeline is re-run on every JDK patch/vendor update.

## 17. References

1. [Oracle Java 25 — javac command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): meaning of --release, --source, --target, and APIs used during compilation.
2. [Oracle Java 25 — java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): launcher, JVM settings, and viewing runtime properties.
3. [Oracle Java 25 — Preparing for Migration](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html): recommendation to use --release instead of separate -source/-target configurations.
4. [Gradle — Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html): selecting compiler, test launcher, vendor, and toolchain download.
5. [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): JVM running the Gradle daemon and daemon JVM criteria.
6. [Gradle — Building Java & JVM projects](https://docs.gradle.org/current/userguide/building_java_projects.html): combining Java toolchains and --release.
7. [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains): selecting a JDK toolchain for Maven plugins.
8. [Apache Maven — Toolchains Plugin usage](https://maven.apache.org/plugins/maven-toolchains-plugin/usage.html): configuring toolchain requirements and handling missing matching JDKs.
9. [Apache Maven Compiler Plugin — Setting --release](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html): configuring maven.compiler.release.
10. [Maven Surefire — Using Maven Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains): selecting the unit test JVM using toolchains.
11. [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): integration-test and verify lifecycle.
12. [Maven Plugin Directory](https://maven.apache.org/plugins/): checking current versions of Maven Compiler, Surefire, and Failsafe plugins.
13. [Oracle Java 25 — Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/25/jpackage/image-and-runtime-modifications.html): creating custom runtimes with jlink and packaging with jpackage.

**Remember:** --release 25 locks language, API, and bytecode; toolchain locks the JDK running compiler/tests; runtime image locks the production JVM. These three layers must be configured and verified separately. For preview or incubator APIs, you must also synchronize the exact JDK release and compile/runtime flags. Only release artifacts that have been tested inside the runtime image that will be deployed.
