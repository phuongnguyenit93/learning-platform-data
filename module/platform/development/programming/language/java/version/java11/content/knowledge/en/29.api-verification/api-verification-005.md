# Running Tests on the Exact JDK Intended for Deployment (Java 11+)

## 1. Why doesn't successful compilation prove an API runs in production?

In **API Verification**, there is a very common mistake: a developer uses **JDK 24** for development, compiles code at Java 11 level, runs all unit tests on **JDK 24**, and then concludes the application has been "tested on Java 11". That conclusion is wrong: JVM 11 has never executed the program, and newer JDK APIs, dependencies, modules, truststores, native libraries, or flags may differ from the real environment.

**Core rule:** you must verify both the **compile-time API contract** and **behavior on the runtime where the product will actually be deployed**.

| What to prove | Concrete evidence | Why it cannot be skipped |
| --- | --- | --- |
| Source/public APIs fit Java 11 | `javac --release 11` or equivalent Maven/Gradle config | Blocks calling newer JDK APIs, not just lowering bytecode |
| Classfiles target Java 11 | `javap -verbose` reports **major version 55** | JVM 11 cannot load Java 17+ classfiles |
| **JVM running tests** is the target JDK | `Runtime.version().feature()` **inside the test process**, combined with the Java executable's version/vendor/build | `java -version` in the shell or `mvn -version` is not necessarily the JDK used by test forks |
| Package/runtime image is right | Run the exact artifact inside the deployment image | Catches missing modules, JNI, native deps, file permissions, and config |
| API works with dependent services | Integration/contract tests with DB, TLS, HTTP, filesystem, and message brokers | Compile/constructor smoke does not exercise all operations |
| Stability and SLOs | Load/soak tests, GC logs, p99 latency, CPU/RSS | Two JDKs/vendors can differ in performance and behavior |

If **only JDK 11 is deployed**, real tests on **JDK 11** are mandatory. If the artifact targets Java 11 yet **deploys on JDK 21**, at a minimum you must test runtime 21; and if the product **promises support starting at Java 11**, a runtime 11 test job is also required. **API target** and **deployment target** are not the same concept.

## 2. Three versions to distinguish: compiler, classfile, running JVM

```text
Java source code
    |
    v
[javac JDK 24 --release 11]
    |
    |  Checks syntax + APIs per Java 11
    v
[Classfile major 55]
    |
    +---------------------+
    |                     |
    v                     v
[JVM JDK 11]          [JVM JDK 24]
    |                     |
    v                     v
Real unit/integration tests on each runtime
    |
    v
Deployment readiness per committed version
```

When running on a newer JDK, an application can inadvertently depend on environment behavior that an older JVM lacks. Lowering `target` does not automatically substitute **system APIs** when compiling with a newer compiler. Additionally, a JAR contains many different classes; the main class having major 55 while a dependency has major 61 can still fail when JVM 11 loads that dependency.

| Java version | Classfile major | Likelihood of running on JVM 11 |
| --- | --- | --- |
| 8 | 52 | Possibly, if APIs/dependencies are compatible |
| **11** | **55** | Possibly; tests must still be run |
| 17 | 61 | JVM 11 cannot load |
| 21 | 65 | JVM 11 cannot load |
| 24 | 68 | JVM 11 cannot load |
| 25 | 69 | JVM 11 cannot load |

**"Possibly" is not "guaranteed":** runtime APIs, dependency versions, module images, and production environments still need verification. On `UnsupportedClassVersionError`, inspect **each class/dependency actually loaded**, not just `Main.class`.

## 3. How does `--release 11` differ from `-source 11 -target 11`?

```bash
javac --release 11 App.java
```

`--release 11` does three things: uses **Java 11 language rules**, emits **major 55**, and restricts referencing **public APIs documented for Java 11**. This is the proper configuration when a project must maintain Java 11 API/bytecode compatibility while building with a newer JDK compiler.

Meanwhile:

```bash
javac -source 11 -target 11 App.java
```

mainly restricts language and bytecode, **without automatically applying the Java 11 system APIs**. On JDK 24, the compiler can see newer methods from JDK 24's own system libraries.

### Negative API test to see the difference clearly

Create **`NewApiTrap.java`**:

```java
public class NewApiTrap {
    public static void main(String[] args) {
        System.out.println("value=%s".formatted("ok"));
    }
}
```

`String.formatted` appeared **after Java 11** (JDK 15). When run on JDK 24:

```bash
javac --release 11 NewApiTrap.java
```

**Expectation:** compilation **FAILS** with an error that method `formatted` cannot be found. This is an **intentional negative test**, not a runnable Java 11 program.

On **JDK 24**, the command:

```bash
javac -source 11 -target 11 NewApiTrap.java
```

was tested to **compile with exit code 0** (with a warning that system modules are not set for the target). Bytecode can carry major 55 while still calling a method absent from JVM 11; executing that code path on JDK 11 will fail with a linkage error like `NoSuchMethodError`.

**What to do:** use `--release 11`, fix code relying on post-Java 11 APIs, or transparently raise the minimum JDK contract. Do not "make CI green" by removing `--release`, disabling tests, or calling `jdk.internal.*` via `--add-exports` without understanding and accepting the risks.

**Limits of `--release`:** it does not automatically scan all third-party classes/JARs, reflection, dynamic loading, JNI/native libraries, operating system specifics, or modules packaged in a runtime image. Therefore, compiler PASS is only one layer in the verification chain.

## 4. Identifying the exact JDK running in CI, IDEs, Maven, Gradle, and containers

A machine can have JDK 11, 17, 21, 24, and 25 installed side by side. The shell, IDE, Gradle daemon, Maven process, test forks, and runtime containers **can use completely different Java binaries**.

On Linux/macOS:

```bash
command -v java
command -v javac
java -version
javac -version
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
```

On Windows PowerShell:

```powershell
Get-Command java
Get-Command javac
java -version
javac -version
$env:JAVA_HOME
```

In Java 11, you can read the runtime identity directly:

```java
int feature = Runtime.version().feature();
String patch = System.getProperty("java.runtime.version");
String vendor = System.getProperty("java.vendor");
String vm = System.getProperty("java.vm.name");
String home = System.getProperty("java.home");
String os = System.getProperty("os.name");
String arch = System.getProperty("os.arch");
```

This is an **illustrative snippet** to place inside a Java method. `feature` is the major version (11, 17, 21...), while `java.runtime.version`/`java.vendor` help distinguish patch and vendor. When verifying an **exact approved JDK build**, checking only `feature` **is not enough**: add version/build/vendor/image digest per deployment policy.

**Do not trust `JAVA_HOME` alone:** a script may invoke `java` from `PATH` before `JAVA_HOME/bin/java`; a build tool may select its own toolchain; a container image may contain a completely different Java binary than the build agent.

Especially for Kubernetes/containers: record the **image digest**, OS/architecture, CPU quota, memory/cgroup limits, JVM args, truststore, timezone, locale, native libraries, and modules inside the image. A vendor A JDK 11 test on Linux x64 does not prove another binary on ARM64/Windows behaves identically.

## 5. Complete example: Java 11 API smoke test + fail-fast runtime gate

The following program **uses only Java 11 APIs**, makes no Internet calls, and needs no JUnit or third-party libraries. It:

1. Accepts the **expected JDK major** via argument.
2. Reads the **actual running JVM major** via `Runtime.version().feature()`.
3. **Fails fast** if tests run on the wrong JDK.
4. Exercises several Java 11 APIs: `String.isBlank`, `String.repeat`, `Optional.isEmpty`, `Files.writeString`/`readString`, and `HttpClient`.
5. Writes/reads a UTF-8 file in the temporary directory and deletes it.
6. Makes no external endpoint connections and prints no random paths or timestamps.

Save as **`DeploymentJdkSmokeTest.java`**:

```java
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

public final class DeploymentJdkSmokeTest {
    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: DeploymentJdkSmokeTest <expectedFeature>");
        }

        int expected = Integer.parseInt(args[0]);
        int actual = Runtime.version().feature();

        System.out.println("runtimeFeature=" + actual);
        System.out.println("expectedFeature=" + expected);
        require(actual == expected,
                "Wrong runtime JDK: expected " + expected
                + ", got " + actual
                + " (" + System.getProperty("java.runtime.version") + ")");
        System.out.println("featureMatch=true");

        require("  ".isBlank(), "String.isBlank unavailable/wrong");
        require("ab".repeat(2).equals("abab"), "String.repeat wrong");
        require(Optional.empty().isEmpty(), "Optional.isEmpty wrong");
        System.out.println("stringApisPassed=true");

        Path p = Files.createTempFile("jdk-api-smoke-", ".txt");
        boolean roundtrip;
        try {
            Files.writeString(p, "Java 11: kiem thu", StandardCharsets.UTF_8);
            roundtrip = Files.readString(p, StandardCharsets.UTF_8)
                    .equals("Java 11: kiem thu");
        } finally {
            Files.deleteIfExists(p);
        }
        require(roundtrip, "Files write/read failed");
        System.out.println("fileRoundtrip=true");

        require(HttpClient.newHttpClient() != null, "HTTP client unavailable");
        System.out.println("httpClientAvailable=true");
    }
}
```

Compile and inspect the class file:

```bash
javac --release 11 DeploymentJdkSmokeTest.java
javap -verbose DeploymentJdkSmokeTest
```

Look for **`major version: 55`** in `javap` output. This step shows the compiler produced a Java 11-compatible class file; **it does not prove it ran on JVM 11**.

### Running on a real JDK 11

Ensure `JAVA_HOME` points to the deployment JDK 11 directory, then invoke:

```bash
"$JAVA_HOME/bin/java" DeploymentJdkSmokeTest 11
```

**Expected stdout** when using JDK 11 with standard modules and temp-directory write permissions:

```text
runtimeFeature=11
expectedFeature=11
featureMatch=true
stringApisPassed=true
fileRoundtrip=true
httpClientAvailable=true
```

Regardless of which compiler built it, a real JVM 11 will print `runtimeFeature=11`. If production runs JDK 21/25, substitute the corresponding runtime binary and expected major argument.

### Test performed on OpenJDK 24

The exact code above was **compiled with `javac --release 11` and run successfully on OpenJDK 24.0.2**:

```bash
javac --release 11 DeploymentJdkSmokeTest.java
java DeploymentJdkSmokeTest 24
```

**Exact observed stdout:**

```text
runtimeFeature=24
expectedFeature=24
featureMatch=true
stringApisPassed=true
fileRoundtrip=true
httpClientAvailable=true
```

`javap` confirmed `major version: 55`. This proves the **API contract was verified for Java 11 by the JDK 24 compiler** and the smoke test **ran on JDK 24**. **Do not report "JDK 11 runtime tested"** from this result: to make that claim, run it on a real JDK 11.

### Negative test: wrong JDK must turn CI red

On JDK 24, when intentionally running:

```bash
java DeploymentJdkSmokeTest 11
```

the first two lines are:

```text
runtimeFeature=24
expectedFeature=11
```

Then the program throws an `AssertionError` for runtime mismatch and exits with **exit code 1** in the test run. This is the **right behavior**, not an issue to hide. In CI mandating Java 11, never change expected to 24 just to make the job green.

### Limitations of this smoke test

- `HttpClient.newHttpClient()` sends no request; it does **not** prove TLS/truststore, proxy, DNS, or HTTP/2 interoperability in production.
- It does not test database drivers, frameworks, serialization, JNI, service loaders, or optional modules in custom runtimes.
- `Runtime.version().feature()` only verifies the **major** version, not exact patch, vendor, image, or security policy.
- The program runs once; it is not a performance/GC/soak test.
- It helps catch the **wrong runtime**; additional integration tests covering real business APIs are still required.

## 6. Locking the JDK in Maven: compiler differs from Surefire's JVM

Maven runs inside one JVM, while Maven Compiler and Surefire/Failsafe can use **other JDK toolchains**. `mvn -version` only reflects the JVM running Maven, not necessarily the JDK of forked tests.

Example **configuration fragment** inside an existing `pom.xml`:

```xml
<properties>
    <maven.compiler.release>11</maven.compiler.release>
</properties>
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.15.0</version>
      <configuration>
        <release>11</release>
      </configuration>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.6.0</version>
      <configuration>
        <jdkToolchain>
          <version>11</version>
        </jdkToolchain>
      </configuration>
    </plugin>
  </plugins>
</build>
```

This is **not a standalone POM**; it must sit inside a `<project>` with valid model/dependencies/test framework. Plugin versions are examples; use versions verified in your project.

**Meaning of each part:**

- `maven.compiler.release=11` and `<release>11</release>` restrict source/API/classfiles when the compiler supports them; they do not automatically run all tests on JDK 11.
- `maven-surefire-plugin` `<jdkToolchain><version>11` selects a matching **test JVM** via Maven Toolchains. JDK 11 must be **actually discovered/declared** (e.g., `~/.m2/toolchains.xml`).
- If no valid JDK 11 toolchain exists, CI should **fail with a clear reason**, not silently run tests on another JDK version.
- For integration tests run by **Failsafe**, configure the corresponding test JDK and verify the actual runtime. Some plugins or build scripts may execute code directly inside the Maven process, so keep execution contexts distinct.

Minimal **`~/.m2/toolchains.xml`** example on Unix systems (substitute the real JDK path):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
  <toolchain>
    <type>jdk</type>
    <provides>
      <version>11</version>
    </provides>
    <configuration>
      <jdkHome>/opt/jdks/temurin-11</jdkHome>
    </configuration>
  </toolchain>
</toolchains>
```

This is a **machine/CI configuration file**, not a file Maven automatically downloads to that sample path. Maven Toolchains Plugin can be used to discover/select matching JDKs depending on plugin version; always verify actual selection.

### Assertion inside a JUnit unit test (illustrative code)

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DeploymentRuntimeTest {
    @Test
    void testJvmIsTheDeployJdk() {
        assertEquals(11, Runtime.version().feature(),
                     "Tests are not running on JDK 11");
    }
}
```

This is **not a standalone Java SE example**: it requires JUnit Jupiter/test engine dependencies **that still support JDK 11** and a properly configured test runner. When running a JDK 11/21/25 matrix, read the expected major from job/config rather than hardcoding 11 for every job.

**Real testing:** run `mvn test` and confirm the Surefire fork uses the JDK 11 executable/toolchain and the major assertion equals 11. Do not look only at "BUILD SUCCESS" if the test plugin had `skipTests` or misconfigured test discovery.

## 7. Locking the Java compiler and test launcher in Gradle

Gradle provides **Java toolchains**, separating the JVM running the build tool from the JVM used for compilation and test tasks.

Example **`build.gradle.kts`** (Kotlin DSL, requires a full Java/Gradle project setup):

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(11)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(11)
}

tasks.withType<Test>().configureEach {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(11)
    })
}
```

- **Toolchain languageVersion 11** selects the Java 11 compiler/launcher when available/provisioned.
- **`options.release.set(11)`** prevents using APIs newer than Java 11.
- **`Test.javaLauncher`** selects the JVM actually running test workers. If using custom `JavaExec` tasks, specify the corresponding launcher as well.
- Gradle toolchains do not prove the deployment container has the same runtime; an image smoke step is still needed.
- Toolchain resolution must be a CI requirement: if JDK 11 is unavailable, **fail** instead of silently dropping the requirement.

**A detail still applicable in Gradle 9:** the Gradle daemon must run on **JDK 17+**, while Java toolchains **still use JDK 11 to compile and run tests**. Do not try to force the Gradle 9 daemon onto JDK 11 to prove Java 11 app compatibility — those are two separate JVMs.

Run:

```bash
./gradlew --info test
```

On Windows, use `gradlew.bat --info test`. Inspect logs/selected launcher and add a `Runtime.version().feature()==11` assertion **inside the test process**.

### Additional testing on another JDK

If a library claims support for Java 11 and Java 21, you can define a separate task to test the same artifact under JDK 21 (illustrative code):

```kotlin
tasks.register<Test>("testOn21") {
    description = "Runs the test suite on JDK 21"
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    })
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath
}
```

The task requires test framework/dependencies and a JDK 21 toolchain to be available. **Do not remove `test` running on JDK 11** just because the Java 21 task is green: the library still promises Java 11 as its minimum.

## 8. Running the real artifact in the deployment Docker/container image

Unit tests may pass on local JDK 11 while the production container lacks modules, native libraries, root CAs, writable directories, or network permissions. Therefore, testing should include a **container smoke/integration job** on the **exact runtime image**.

Simple **Dockerfile** example:

```dockerfile
FROM eclipse-temurin:11-jre
WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

This example requires an actual `app.jar`. The image tag must be verified for provenance, security updates, and vendor support; **production should pin the image digest**, record the tested digest, and deploy that exact digest. Never assume an image tag remains unchanged weeks later.

Example **verification commands**:

```bash
docker run --rm --entrypoint java your-app-image:tested -version
docker run --rm your-app-image:tested
```

These are illustrative commands: substitute your image name and use startup/health checks appropriate for the real service. If the app is a long-running server, the second command will not exit on its own; use a readiness check instead of waiting indefinitely.

**Further checks:** OS architecture (`amd64`/`arm64`), timezone, locale, default charset, cgroup CPU/memory, DNS, proxy, JVM args, file permissions, truststore, `-D` properties, environment, and TLS/HTTP behavior. Passing on a Windows laptop does not prove `.so` JNI inside a Linux container works.

### Custom `jlink` images

An application **compiled with `--release 11`** using `java.net.http.HttpClient` can fail on a `jlink` runtime that **excluded the `java.net.http` module**. It may likewise lack `java.sql`, `java.naming`, `jdk.jfr`, or security providers depending on needs.

Use `jdeps` to analyze static module dependencies and assemble an image with sufficient modules, yet **still run startup and integration tests using the final image**. Reflection, `ServiceLoader`, JNI, config class names, and frameworks can introduce dependencies invisible to static analysis. `jlink` succeeding **is not** a runtime API PASS verdict.

## 9. Verifying dependencies and multi-release JARs

A JAR compiled targeting Java 11 can still depend on a library that only supports Java 17. Check **transitive dependencies, test frameworks, build plugins, agents, and optional modules**.

Common failure cases:

| Error | Typical cause |
| --- | --- |
| `UnsupportedClassVersionError` | A class in main/dependency has a major version newer than the target JVM |
| `NoSuchMethodError`, `NoSuchFieldError` | API method/field does not exist at runtime or library version conflict |
| `ClassNotFoundException` | Missing JAR, module, classpath, or reflection target |
| `NoClassDefFoundError` | Class cannot be loaded/initialized due to missing dependency or earlier linkage failure |
| `InaccessibleObjectException` | Reflection into JDK internals blocked by the module system |
| `ServiceConfigurationError` | Invalid `ServiceLoader` provider/module metadata or missing dependency |
| `UnsatisfiedLinkError` | JNI/native library mismatched to OS/CPU/ABI or missing |
| TLS/SSL handshake/cert errors | Different truststore, provider, ciphers/proxy, or network |
| Non-zero runtime exit on passed JVM flags | Obsolete/unsupported flag in the target JDK |

**Multi-release JARs** can contain implementations under `META-INF/versions/*` selected by the JVM based on version. The same JAR running on Java 11 and Java 24 **can load different class variants**. Thus testing on Java 24 does not cover the class branch that Java 11 actually loads.

Supporting tools:

```bash
jdeps --multi-release 11 --print-module-deps app.jar
jdeps --jdk-internals app.jar
```

These are sample commands on an actual JAR. `jdeps` helps inspect dependencies and internal API references, yet **cannot guarantee catching all reflection, JNI, or ServiceLoader usage**. If a dependency uses Java 17 APIs via reflection on a rarely executed code path, corresponding integration tests are required.

## 10. Mandatory test groups depending on the application

**API compile smoke** checks whether methods/classes match the release. **Runtime tests** must also exercise code paths actually sensitive to the JDK:

- **HTTP/TLS:** TLS version, truststore/root CAs, proxy, hostname verification, cipher suites, HTTP/2 negotiation; never disable certificate validation just to pass tests.
- **Database/JDBC:** driver still supports Java 11, network auth, pool behavior, TLS settings, and accurate DB schema.
- **Reflection/JPMS:** required module opens/exports, mapping/serialization frameworks, dynamic proxies, and annotation processing.
- **Files/OS:** UTF-8 and default encoding, permissions, paths/case-sensitivity, temp directories, file watchers, symlinks, and filesystem limits.
- **Native/JNI:** architecture, ABI, shared libraries, and native transports inside the runtime image.
- **Concurrency/time:** scheduling, virtual-time tests, time zones/DST, clocks, executor/thread behavior; avoid asserting exact wall-clock timings where JVM scheduling varies.
- **Observability:** JFR/GC events, logging flags, metrics, and exit/status behavior per deployed JDK.
- **Security:** JDK patch updates, providers, truststores/certificates, licenses/policies, and access permissions.
- **Performance:** p95/p99 latency, GC pauses, CPU, RSS/heap, throughput, memory pressure, and stability under load.

**Do not pull in legacy flags/code to "rescue" tests.** For example, CMS `UseConcMarkSweepGC` was removed in modern JDKs; finalizers, private JDK internals, and module hacks are not recommended modern approaches. Only include APIs/flags currently applicable in the version in use in real configurations.

## 11. CI matrix: testing minimum JDK and deployment JDK

A good test matrix follows the **support contract**, not whichever JDKs happen to sit on a machine.

| Scenario | Mandatory test | Additional test |
| --- | --- | --- |
| App deploys **only JDK 11** | `--release 11` + full tests on exact JDK 11 image/vendor/patch | Preview compatibility on newer JDK before upgrading |
| Library claims **Java 11+** support | Compile target 11, test JVM 11 | JVM 17/21/25 and versions used by customers |
| App compiles target 11 yet deploys **JDK 21** | Real tests on JDK 21 deployment image | Test JVM 11 if minimum 11 runtime is still promised |
| App supports **JDK 21+** only | Compile target 21 and run JDK 21 tests | Test newer JDKs per support policy |

Sample pipeline (pseudo-workflow, not specific CI system syntax):

```text
1. source/API gate:
   javac --release 11
   verify major version 55 and dependency compatibility

2. minimum-runtime gate:
   run unit/integration tests on JDK 11
   assert Runtime.version().feature() == 11

3. deployed-runtime gate:
   start packaged artifact in the actual deployment image
   run health/API/TLS/DB/permission tests

4. compatibility matrix:
   test the same artifact on other promised JDK versions

5. release:
   report exact artifact checksum, JDK vendor/patch/build/image digest
   fail if a mandatory gate is missing or FAIL
```

**"NOT TESTED" is not PASS.** If CI only has JDK 24, accurately report "Java 11 source/API target PASS; runtime JDK 24 PASS; runtime JDK 11 NOT TESTED". Never turn that status into "Java 11 runtime PASS" until a JVM 11 job actually runs and succeeds.

If testing on a patch level different from deployment runtime, consider adding smoke tests for the new binary/image digest, especially when updating root CAs, security providers, OS libraries, or container images. Matching major versions do not guarantee identical patch-level behavior.

## 12. Reading test results with accurate semantics

Suppose there are three runs:

```text
A. JDK24 javac --release 11:   PASS
B. JDK24 java app smoke:       PASS
C. JDK11 java app smoke:       NOT RUN
```

**Accurate conclusion:** Java 11 API/bytecode verified at compilation, JDK 24 runtime smoke verified; **insufficient evidence to deploy JDK 11**.

Suppose run C executes and succeeds:

```text
A. Java11 source/API:       PASS
B. Classfile major55:       PASS
C. Unit JVM11:              PASS
D. Integration JVM11 image: PASS
E. Release dependencies:    PASS
```

Only then is there a sound basis for concluding Java 11 deployment readiness within the **tested scope**. Still do not extrapolate to "zero bugs on every workload" or "all JDK 11 updates behave identically".

If the runtime target is JDK 21, swap runtime checks to JDK 21; keep minimum-compatibility tests separately if the product still promises JVM 11 support.

## 13. Common mistakes and fixes

| Mistake | Why insufficient / wrong | Fix |
| --- | --- | --- |
| Compile `--release 11` then conclude "JDK 11 tested" | JVM 11 never ran | Run real JVM 11 unit/integration tests |
| Only set `sourceCompatibility/targetCompatibility=11` | Does not lock Java 11 APIs | Use `--release 11` |
| `mvn -version` reports Java 11 so assume Surefire uses Java 11 | Surefire forks may use another toolchain | Assert feature inside test JVM |
| `java -version` on laptop used to infer production | Container/IDE/CI uses different Java binary | Record exact runtime path and version |
| `Main.class` is major 55 so trust all dependencies are major 55 | Transitive deps may be newer | Inspect dependency graph/JAR packaging |
| Test library on JVM 24 and announce Java 11 support | Multi-release JARs and newer APIs may differ | Test JVM 11 minimum |
| Gradle 9 requires JDK 17+, so conclude Java 11 cannot be tested | Daemon JVM differs from toolchain JVM | Use Gradle toolchain 11 for tests |
| Test instantiating `HttpClient` then declare TLS/HTTP2 passed | No request was sent | Write integration test with real endpoint/certs |
| Test only on host, skip container | OS/native/image/modules may differ | Test deployment image |
| Silence invalid JDK flags with `IgnoreUnrecognizedVMOptions` | Hides invalid deploy config | Fail fast, fix flags |
| Use internal JDK APIs/reflection hacks to compile | No stability contract | Use public documented APIs and maintained deps |
| Unit tests skipped yet pipeline stays green | No runtime proof | Check test discovery/counts, fail on missing tests |
| Tests rely on default timezone/locale/charset | JDK/OS image may differ | Configure explicitly and test real environment |
| Enable smoke test checking patch via major version only | Major is insufficient for vendor/patch verification | Also assert version/vendor if needed |
| Assume upgraded image tag never changes | Tag may point to a new digest | Pin digest and run regression smoke |

## 14. Release checklist

```text
[ ] Define Java API level, minimum JDK, and intended deployment JDK
[ ] Record exact JDK version/vendor/build/VM, OS/arch, image digest
[ ] Compile with appropriate --release
[ ] Verify classfile major versions and dependencies
[ ] Run unit tests using the corresponding Java toolchain
[ ] Assert Runtime.version().feature() from inside the test process
[ ] Run integration tests with DB/HTTP/TLS/native/runtime modules
[ ] Run artifact inside an image matching deployment JDK/flags/permissions
[ ] Verify ServiceLoader, JPMS, reflection, and multi-release JARs
[ ] Run test matrix across minimum supported and actual deployed JDKs
[ ] Measure performance/GC where needed and retain logs, metrics
[ ] Never mark NOT TESTED or skipped jobs as PASS
[ ] Save artifact checksum, toolchain info, test results, and rollback plan
```

**"DONE" criteria for a Java 11 runtime:** target 11 compilation succeeds, mandatory tests actually run on the target JDK 11 image, dependency/module/OS integration checks pass, and the report specifies the exact tested binary/version. Never infer this from a single `major version: 55` line.

## 15. Self-check questions

**Q1:** Does `javac --release 11` succeeding prove tests ran on JVM 11?

**A:** No. It checks Java 11 source/API/classfiles. Runtime 11 must execute tests.

**Q2:** Why might `-source 11 -target 11` still allow calling `String.formatted` on JDK 24?

**A:** Those two options do not automatically restrict system APIs to JDK 11; `--release 11` blocks APIs added after Java 11.

**Q3:** Which Java version corresponds to classfile major 55?

**A:** Java 11; it still does not prove all transitive JARs/APIs are compatible.

**Q4:** Is checking Surefire's JDK with `mvn -version` sufficient?

**A:** No. Check the test fork/toolchain, ideally asserting `Runtime.version().feature()` inside a running test.

**Q5:** Gradle 9 needs JDK 17+ to run its daemon; can it still compile/test a Java 11 app?

**A:** Yes. Run the Gradle daemon on JDK 17+ and select JDK 11 via Java toolchains for compiler/test tasks.

**Q6:** Does `HttpClient.newHttpClient() != null` prove production TLS works?

**A:** No. You must test real endpoints, truststores, proxy/DNS, TLS settings, and network policies.

**Q7:** Why should a multi-release JAR be tested on both JVM 11 and JVM 21 if the library supports both?

**A:** The JVM can select different class variants by runtime version, causing different API/behavioral paths.

**Q8:** Both JDK 24 runtime smoke and `--release 11` compilation PASS. Can we report "runtime JDK 11 PASS"?

**A:** No. Report "API Java 11 PASS, runtime JDK 24 PASS, runtime JDK 11 NOT TESTED" until actually run on 11.

**Q9:** If an app deploys only JDK 21 yet compiles targeting Java 11, which runtime must be tested?

**A:** Actual deployment JDK 21. Add JDK 11 if backward compatibility to Java 11 is still promised.

**Q10:** Why is testing on the right major JDK still not always enough for a production upgrade?

**A:** Vendor, patch, OS/architecture, container image, truststores/providers, and JVM flags also change; verify the exact image/version and run risk-based smoke/regression tests.

**Takeaway:** Java 11+ API verification has **two separate locks**: `--release 11` for **syntax/API/classfiles** and **actual JDK runtimes** for **unit/integration tests**. Maven Compiler `release`, Surefire `jdkToolchain`, Gradle `Test.javaLauncher`, container runtime images, and tests must be configured/verified independently. Do not equate the JDK running the build tool with the JDK running tests; do not conclude "JDK 11 tested" merely from compiling target 11 and running on JDK 24. Cross-check minimum supported JDK, deployed JDK, and actual dependency versions.

**Applicable official documentation:** [Oracle Java SE 11 — javac](https://docs.oracle.com/en/java/javase/11/tools/javac.html); [Oracle Java SE 26 — javac --release](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html); [Maven Compiler Plugin — Setting the --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html); [Maven Surefire — Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains.html); [Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains); [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html); [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html); [Oracle Java SE 11 — java tool](https://docs.oracle.com/en/java/javase/11/tools/java.html).
