# Using an Independent Consumer Project to Verify APIs and Transitive Dependencies

## 1. Objective of consumer verification

A library that builds successfully in its own repository is not guaranteed to be usable after release. Inside the source project, code may see classes from other modules, artifacts may have just been installed into the local Maven repository, or dependencies may already sit in cache. Those conditions can hide packaging errors and metadata bugs.

An **independent consumer project** is a small project created outside the library's source repository and build reactor. The project declares only the released GAV coordinates, downloads artifacts from Maven Central, and then compiles and executes code calling the public API.

This test answers three questions:

1. **Resolve:** can the consumer download the right GAV and POM from the public repository?
2. **API:** does consumer source code compile and invoke the APIs exposed by the release?
3. **Dependencies:** are transitive dependencies declared, resolved with the right scopes, and present at runtime?

~~~mermaid
flowchart LR
    A["Release project"] --> B["Build / test / package"]
    B --> C["Publish GAV to Maven Central"]
    C --> D["Independent consumer project"]
    D --> E["Resolve POM + JAR"]
    E --> F["Compile API smoke test"]
    F --> G["Resolve transitive dependencies"]
    G --> H["Run integration test"]
    H --> I{"Pass?"}
    I -->|Yes| J["Record release evidence"]
    I -->|No| K["Investigate POM / API / artifact"]
~~~

Consumer tests must run like an external user. The test project must not sit inside the same Maven multi-module reactor, must not reference the library's `target/classes` directory, and must not run `mvn install` to install a local build and accidentally test the wrong artifact.

## 2. Preparing the release information to verify

| Information | Example | Purpose |
| --- | --- | --- |
| `groupId` | `com.example.libs` | Identify namespace |
| `artifactId` | `slugify-core` | Identify library |
| `version` | `1.2.0` | Lock exact release |
| GAV | `com.example.libs:slugify-core:1.2.0` | Dependency the consumer will declare |
| Supported JDKs | 17 and 21 | Choose JDKs to compile/run consumer |
| API to test | `Slugifier.slugify(String)` | Confirm public API |
| Key transitive dependency | ICU4J | Verify dependency from POM |

The coordinates above are illustrative examples. Replace them with the actual published GAV. Obtain information from the published POM and release record rather than guessing versions from tag names or the source tree.

### 2.1. Confirming the artifact is on Maven Central

After the Portal reports the deployment `PUBLISHED`, check the repository path directly:

~~~text
https://repo.maven.apache.org/maven2/com/example/libs/slugify-core/1.2.0/
~~~

Check the POM and JAR:

~~~bash
curl --fail --silent --show-error --head https://repo.maven.apache.org/maven2/com/example/libs/slugify-core/1.2.0/slugify-core-1.2.0.pom
curl --fail --silent --show-error --head https://repo.maven.apache.org/maven2/com/example/libs/slugify-core/1.2.0/slugify-core-1.2.0.jar
~~~

HTTP success indicates files are reachable at the repository path. If not visible right after publishing, wait for repository synchronization and retry. The Central search index may update later than the repository; direct URLs and consumer resolution are more useful than Search results during this stage.

## 3. Creating a separate Maven consumer project

### 3.1. Directory structure

Create a new directory outside the library's repository:

~~~text
slugify-consumer/
├── pom.xml
└── src/
    └── test/
        └── java/
            └── consumer/
                └── PublishedLibraryTest.java
~~~

The project depends solely on public coordinates. Do not add the library's source folders, declare module paths to build outputs, or use `systemPath` dependencies.

### 3.2. Declaring the dependency in the POM

Example `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example.consumer</groupId>
  <artifactId>slugify-consumer</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <junit.version>5.11.4</junit.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>com.example.libs</groupId>
      <artifactId>slugify-core</artifactId>
      <version>1.2.0</version>
    </dependency>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.4</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

In this example, `slugify-core` is the dependency under test; JUnit only serves the consumer test. The consumer does not declare ICU4J directly. If the library's implementation needs ICU4J, that dependency must resolve from the published POM.

Do not add repositories pointing to local build directories. Maven defaults to Maven Central for public release dependencies. If the company configures a mirror in `settings.xml`, be aware of whether that mirror replaces Central.

### 3.3. Writing an API smoke test

Suppose the release exposes the following public method:

~~~text
com.example.libs.Slugifier.slugify(String): String
~~~

The consumer test imports only the public API:

~~~java
package consumer;

import com.example.libs.Slugifier;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PublishedLibraryTest {
    @Test
    void publicApiCanBeCompiledAndInvoked() {
        assertEquals("munchen", Slugifier.slugify("München"));
    }
}
~~~

The implementation in the library example is illustrative only. In a real consumer project, do not copy the `Slugifier` class into the source tree; only import the class from the downloaded dependency.

This test verifies whether public classes reside in the JAR, whether methods and types match the published API, whether the compiler places the JAR on the classpath, and whether the JVM loads the library along with its dependencies.

If the API changed package names, method signatures, or classes were not packaged, consumer compilation will fail. If a runtime dependency is missing, tests may compile yet fail at runtime, such as with `NoClassDefFoundError` or `ClassNotFoundException`.

## 4. Running the Maven consumer with a clean local repository

### 4.1. Isolating the cache

Maven stores downloaded artifacts in the local repository, typically `~/.m2/repository`. If an old release or local artifact already exists, builds can succeed without downloading files from Central.

Specify a fresh local repository dedicated to the consumer test:

~~~bash
mvn --batch-mode --no-transfer-progress -U -Dmaven.repo.local=.m2-consumer-repository clean verify
~~~

The `.m2-consumer-repository` directory sits beside `pom.xml`, not inside `target/`, so `mvn clean` does not delete the test cache between phases. Add this directory to `.gitignore`.

For a completely clean check, delete that dedicated consumer cache and rerun:

~~~bash
rm -rf .m2-consumer-repository
mvn --batch-mode --no-transfer-progress -U -Dmaven.repo.local=.m2-consumer-repository clean verify
~~~

Delete only the consumer project's dedicated cache; there is no need to delete the entire `~/.m2/repository` on a developer machine.

On PowerShell:

~~~powershell
Remove-Item -Recurse -Force .\.m2-consumer-repository -ErrorAction SilentlyContinue
mvn --batch-mode --no-transfer-progress -U -Dmaven.repo.local=.m2-consumer-repository clean verify
~~~

### 4.2. Checking Maven settings and mirrors

Maven can download dependencies via a company repository mirror. When the goal is to verify downloading from public Maven Central, inspect effective settings:

~~~bash
mvn help:effective-settings -Doutput=effective-settings.xml
~~~

Check the `mirrors` section in the output file. If an internal mirror is configured, the consumer test may prove the library is in that mirror without necessarily proving artifacts download directly from Central.

In environments needing independent Central verification, use test settings/global settings without internal mirrors or run on a CI runner where corporate mirrors are not applied. Never put internal repository credentials into consumer projects.

### 4.3. Confirming tests actually executed

~~~bash
mvn --batch-mode --no-transfer-progress -Dmaven.repo.local=.m2-consumer-repository clean verify
~~~

Verify that Maven downloaded the POM/JAR, test compilation succeeded, Surefire executed the tests, and no runtime dependency loading errors occurred.

`BUILD SUCCESS` is only meaningful when tests are actually discovered and run. If Surefire reports `Tests run: 0`, the test setup has not proven the API works; check class names, source locations, and test providers.

## 5. Checking transitive dependencies with Maven

### 5.1. Viewing the dependency tree

A library can declare dependencies that consumers do not need to add directly. Maven reads the published POM and resolves transitive dependencies automatically.

For example, `slugify-core` uses ICU4J internally. The consumer declares only `slugify-core`, yet the expected dependency tree can show:

~~~text
org.example.consumer:slugify-consumer:jar:1.0.0
\- com.example.libs:slugify-core:jar:1.2.0:compile
   \- com.ibm.icu:icu4j:jar:<version-from-published-pom>:compile
~~~

Run and filter dependencies:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=com.ibm.icu:icu4j
mvn dependency:tree -Dverbose
~~~

If transitive dependencies do not appear, check the published POM, scopes, `optional` flags, and exclusions. Do not add dependencies directly to the consumer just to make tests pass before determining whether the library's POM declared them properly.

### 5.2. Understanding scopes

| Scope in library POM | Consumer compile | Consumer runtime | Transitive? |
| --- | --- | --- | --- |
| `compile` | Yes | Yes | Yes |
| `runtime` | Not needed for consumer compile | Yes | Yes |
| `provided` | Present during compile of declaring project | Typically excluded from consumer runtime | Not transitive as a regular runtime dependency |
| `test` | No | No | No |
| `system` | Depends on local path, unsuitable for public release | Unreliable | Should not be used for Central libraries |

A common mistake is a library using a dependency's classes in its public API while declaring that dependency with `runtime` or `provided` scope. Consumers can download the JAR yet fail to compile when referencing that public type.

If a dependency is only used inside the implementation, `runtime` may be appropriate; consumers still need the dependency present at runtime. If a dependency appears in a public method signature, generic type, superclass, or annotation that consumers must access, verify it appears on the compile classpath properly.

### 5.3. Checking version conflicts

Consumers often have multiple dependencies requiring different versions of the same library. Maven applies dependency mediation to pick the final version.

~~~bash
mvn dependency:tree -Dverbose
~~~

Look for `omitted for conflict` lines or excluded dependencies. Check the actual selected version and determine whether it is compatible with `slugify-core`.

If the library requires a specific dependency version to function, the published POM must declare an appropriate dependency/version. If the consumer intentionally overrides the version via `dependencyManagement`, document that as a separate scenario.

### 5.4. Checking the effective POM

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Use this file to inspect actual dependencies, scopes, and plugins. When investigating a published library's POM, download the POM from Central and compare it against metadata in the source repository. The published POM is the actual data Maven consumers receive.

## 6. Checking the runtime classpath

Successful compilation does not prove the library works at runtime. Some dependencies are only needed at runtime; some failures only appear when classes are loaded or methods are invoked.

Retrieve the runtime classpath using the Maven Dependency Plugin:

~~~bash
mvn dependency:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt -Dmdep.includeScope=runtime
~~~

Verify that the classpath file contains expected transitive dependencies. When tests run with Surefire, Maven builds the test classpath from dependency scopes; the API smoke test above also exercises actual runtime behavior.

| Error | Possible meaning | Check |
| --- | --- | --- |
| `NoClassDefFoundError` | Class needed at runtime is missing from classpath or failed initialization | Dependency tree, scopes, and exclusions |
| `ClassNotFoundException` | Classloader could not find class | Runtime classpath and artifact dependencies |
| `NoSuchMethodError` | Resolved version lacks the expected method | Dependency mediation and version conflicts |
| `NoSuchFieldError` | Binary references a field absent in the loaded class | Actual versions and compatibility |
| `NoSuchMethodException` | Reflection looking up a nonexistent method | API/version and method name |
| `UnsupportedClassVersionError` | Bytecode targets a higher Java version than runtime | Compiler release, build JDK, and runtime JDK |

When tests fail, record the dependency tree and Java runtime version. A stack trace without the actual classpath is rarely enough to determine whether the error comes from the release or a consumer dependency override.

## 7. Creating an independent Gradle consumer project

### 7.1. Structure and configuration

Create a new directory outside any Gradle composite build or multi-project build of the library:

~~~text
slugify-gradle-consumer/
├── settings.gradle.kts
├── build.gradle.kts
└── src/test/java/consumer/PublishedLibraryTest.java
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "slugify-gradle-consumer"
~~~

`build.gradle.kts`:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Do not declare `mavenLocal()` in consumer verification. If internal repositories exist in init scripts or settings plugins, check them before concluding the dependency was downloaded directly from Central.

### 7.2. Testing the API and running the build

`PublishedLibraryTest.java` can use the same API contract:

~~~java
package consumer;

import com.example.libs.Slugifier;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PublishedLibraryTest {
    @Test
    void releasedApiWorksForConsumer() {
        assertEquals("munchen", Slugifier.slugify("München"));
    }
}
~~~

On Linux/macOS, use a dedicated Gradle user home:

~~~bash
GRADLE_USER_HOME="$PWD/.gradle-consumer-home" ./gradlew --no-daemon --no-build-cache --refresh-dependencies clean test
~~~

On Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = "$PWD/.gradle-consumer-home"
.\gradlew.bat --no-daemon --no-build-cache --refresh-dependencies clean test
~~~

A fresh Gradle user home avoids reusing stale dependency caches and regular user-profile init scripts. The Wrapper may download the distribution into this directory on the first run. Add `.gradle-consumer-home/` to `.gitignore`.

### 7.3. Viewing the dependency graph

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency icu4j --configuration runtimeClasspath
~~~

These tasks show where dependencies originate, which versions were selected, and whether conflict resolution occurred. If transitive dependencies are missing, inspect the published POM, Gradle module metadata if released, exclusions, and dependency configurations.

## 8. Checking API and implementation dependencies in Gradle

For libraries built with the Gradle Java Library Plugin, how dependencies are declared affects the metadata consumers see:

| Library configuration | Meaning for consumers |
| --- | --- |
| `api` | Dependency sits on the consumer's compile classpath and is propagated as an API dependency |
| `implementation` | Dependency needed for implementation; not exposed as an API compile dependency but present at runtime |
| `runtimeOnly` | Needed only at runtime; absent from compile classpath |
| `compileOnly` | Present when compiling the library but not automatically propagated to consumer runtime |

If the library's public API returns Jackson's `JsonNode` type, the dependency providing that type must be exposed appropriately for the API. If the library only uses Jackson internally and the public API never mentions Jackson types, an `implementation` dependency may be more appropriate.

Consumer tests detect metadata that fails to reflect actual needs:

- Compilation fails when a public signature needs a dependency that is missing from the compile classpath.
- Runtime fails when the implementation needs a dependency that is missing from the runtime classpath.
- Consumers must manually declare dependencies that the library should have propagated via POM/module metadata.

Do not fix a consumer by arbitrarily adding all transitive dependencies. First check whether the library published the right dependencies in its POM/Gradle Module Metadata.

## 9. Testing multiple JDKs and API compatibility

The consumer project should run on the minimum JDK the library claims to support and at least one newer JDK in the test matrix.

| Consumer JDK | What to confirm |
| --- | --- |
| JDK 17 | Artifact does not use newer bytecode, API runs on baseline |
| JDK 21 | No runtime errors from JVM or dependency changes |
| Latest JDK supported by the project | Catch compatibility issues with current consumer environments |

Set `maven.compiler.release` corresponding to the target JDK. With Gradle, configure toolchain and `options.release` to build the consumer with the selected Java level.

Consumer source compilation catches many API errors such as missing classes/methods or changed signatures. However, new source tests do not detect every binary incompatibility with consumers already compiled against a prior release.

If the library commits to preserving binary compatibility, add a consumer fixture compiled against the prior version and run that fixture against the new release. Dedicated API/binary compatibility checking tools should also run in the library's pipeline; consumer tests are an additional validation layer from the user's side.

## 10. Avoiding sources of false positives

| Interference source | Why it breaks test independence | How to handle |
| --- | --- | --- |
| Same Maven reactor | Consumer may resolve the local building module instead of the published release | Place consumer in a separate repository/directory |
| `mvn install` | Local Maven repository may hold unpublished artifacts | Use release GAV and a clean local repository |
| `mavenLocal()` | Gradle may pull local artifacts instead of Central | Do not declare `mavenLocal()` |
| Stale cache | Old artifacts mask publish failures or wrong versions | Dedicated Maven repo, dedicated Gradle user home |
| Internal Maven mirror | Build may download from mirror instead of Central | Inspect effective settings or use settings without mirrors |
| `SNAPSHOT` version | Snapshot metadata and caching differ from immutable releases | Verify exact release version |
| `systemPath` | Consumer depends on a local machine file instead of public artifacts | Use GAV dependencies |
| Internal repo in Gradle init script | Resolution may route through another source | Inspect init scripts and repository configuration |
| Dependencies declared directly in consumer | May hide missing dependencies in the library POM | Declare only the library under test and test framework dependencies |

In particular, never run `mvn install` for the library prior to consumer testing. The goal is to prove Maven Central can provide the right artifacts and metadata.

## 11. Reading results and troubleshooting

| Result | Possible cause | Investigation path |
| --- | --- | --- |
| `Could not find artifact` | Wrong GAV, version not yet synced, or release not published | Check Portal state, repository path, POM URL |
| POM downloads yet JAR is missing | Published bundle lacked artifact or wrong classifier | Check component list and repository directory |
| Consumer compile cannot find class | JAR missing class or API package changed | Check `jar tf`, public API, and version |
| Consumer compile cannot find dependency type | POM scope/API metadata fails to propagate needed dependency | Dependency tree, POM, and Gradle `api`/`implementation` |
| Test compiles yet fails at runtime | Missing runtime dependency or version conflict | Runtime tree/classpath and exclusions |
| Wrong version resolved | Dependency mediation or another constraint overrode it | Maven `dependency:tree -Dverbose` / Gradle `dependencyInsight` |
| JDK reports unsupported class version | Artifact built with newer Java than baseline | Check bytecode target and JDK matrix |
| Only CI fails, local passes | Different cache, mirror settings, JDK, or init scripts | Save effective settings, Gradle info, and toolchain |
| Missing in Search yet direct URL downloads | Search index has not updated | Try resolving GAV directly and wait for index |
| Checksum/signature downloads yet consumer fails | File may be intact yet API/dependency metadata is wrong | Run compile/runtime smoke test and inspect POM |

When investigating, retain the GAV, repository URL, JDK/Maven/Gradle versions, cache paths, dependency tree/graph, effective POM or POM downloaded from Central, compile/test output, and runtime stack traces.

## 12. Release verification checklist

### Consumer project
- [ ] Consumer project resides outside the library's repository and build reactor.
- [ ] Dependency uses only the published release GAV.
- [ ] `mvn install`, `mavenLocal()`, and `systemPath` are not used.
- [ ] Maven/Gradle caches are isolated or cleaned.
- [ ] Actual repositories/mirrors have been verified.

### API
- [ ] Consumer compiles against the public API.
- [ ] Tests invoke published methods/constructors/extensions.
- [ ] Tests actually execute, not `Tests run: 0`.
- [ ] Runtime has no `NoClassDefFoundError`, `NoSuchMethodError`, or class-loading errors.
- [ ] Executed on the baseline JDK and required supported JDKs.

### Dependencies
- [ ] Dependency tree/graph includes all transitive dependencies.
- [ ] Scopes/configurations match compile and runtime needs.
- [ ] No unintended version conflicts.
- [ ] Consumer does not have to manually declare dependencies that the library should expose.
- [ ] POM/Gradle metadata downloaded from Central is inspected when in doubt.

### Release evidence
- [ ] Record GAV, deployment ID, and test timestamp.
- [ ] Record repository URL and toolchain versions.
- [ ] Archive compile/test logs and dependency tree.
- [ ] Clearly state `PASS`/`FAIL` result and any remaining issues.
- [ ] Confirm consumer-ready only after both API and runtime dependencies are verified.

## 13. Practical exercises

1. Create a Maven consumer project in a separate directory/repository and declare a published GAV dependency.
2. Delete the consumer's dedicated local repository and run `mvn clean verify`. Record which repository the POM/JAR was downloaded from.
3. Write a test calling a public method. Introduce a typo in the method name in the test and observe the compiler error.
4. Run Maven `dependency:tree` and identify a transitive dependency that the consumer did not declare directly.
5. Try changing a dependency's scope in a test experiment from `compile` to `runtime`; explain the difference between compile classpath and runtime classpath.
6. Create a Gradle consumer using `mavenCentral()`, run with a dedicated Gradle user home, and inspect `runtimeClasspath`.
7. Add a direct dependency to the consumer to make tests pass when the library POM lacks a transitive dependency; remove that dependency and explain why the initial result was a false positive.
8. Run consumer tests on two supported JDKs and record differences.
9. Create an intentional dependency conflict and use Maven `dependency:tree -Dverbose` or Gradle `dependencyInsight` to explain the selected version.
10. Write a release verification record including GAV, repository URL, cache strategy, JDK, API test, dependency graph, and final result.

## 14. Self-check questions

1. Why must the consumer project sit outside the library's Maven reactor?
2. How can `mvn install` skew release verification results?
3. How do you prove the consumer is resolving artifacts from Maven Central rather than a mirror or local cache?
4. What kinds of API bugs do consumer compile tests detect?
5. Why can compilation pass while runtime still hits `NoClassDefFoundError`?
6. How does `dependency:tree` help detect metadata bugs and dependency conflicts?
7. How do `compile`, `runtime`, `provided`, and `test` scopes affect consumers?
8. In the Gradle Java Library Plugin, how does `api` differ from `implementation`?
9. Why should you not manually add transitive dependencies to the consumer just to make tests pass?
10. Which consumer checks does a `PUBLISHED` release need before concluding it can be used reliably?

## References

- Apache Maven — [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency scopes, transitivity, and dependency mediation.
- Apache Maven — [Maven Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): viewing and filtering the dependency tree.
- Apache Maven — [Settings Reference](https://maven.apache.org/settings.html): local repositories, mirrors, and settings configuration.
- Apache Maven — [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): configuring target release/JDK for consumer compilation.
- Apache Maven — [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): executing tests in the Maven lifecycle.
- Gradle — [Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): declaring Maven Central and repository order.
- Gradle — [Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependency reports and `dependencyInsight`.
- Gradle — [The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` differences and library metadata.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): artifact and metadata requirements before consumer download.
