# Passing Environment Configuration to Integration Tests in Maven

## 1. Goal: test the right environment, without hardcoding or leaking secrets

**Integration testing** verifies how multiple components of a system work together: the application with HTTP APIs, databases, queues, filesystems, mocked services, or the CI environment. Unlike a unit test that checks a pure function, an integration test often needs **endpoints, database URLs, profiles/environments, timeouts, feature flags, and sometimes credentials**.

In Maven, this configuration can come from several places: `pom.xml`, parent POMs, Maven profiles, CLI `-D` flags, shell/CI environment variables, settings/secret managers, and the **Maven Failsafe Plugin** configuration. Without distinguishing these channels, the same test can pass on a laptop yet fail in CI or connect to the wrong environment.

This lesson answers:

1. **In which phase does Failsafe run integration tests and why use `mvn verify`?**
2. **How do Maven properties, Java system properties, and OS environment variables differ?**
3. When should you use `<systemPropertyVariables>` vs. `<environmentVariables>`?
4. How do you map CLI `-D` flags, Maven profiles, and CI environments into the test JVM without hardcoding?
5. When the test JVM is forked, which values actually get passed in?
6. How do you prevent tokens from leaking into POMs, logs, and test reports?
7. How do you verify configuration passing from Maven into the test process using a **runnable Java 17 + JUnit 5 project with expected stdout**?
8. When tests need a real database/service, how do you manage startup/cleanup, ports, and isolation?

**Core principle:** tests must receive **verifiable configuration**, scoped appropriately, with safe defaults when reasonable, and **fail explicitly** when mandatory inputs are missing. A green build is never enough if tests were skipped or hit the wrong system.

## 2. Distinguishing unit tests and integration tests in Maven

Two familiar plugins:

| Plugin | Typical purpose | Corresponding phase |
| --- | --- | --- |
| **Maven Surefire Plugin** | Unit tests, test classes matching naming conventions like `AppConfigTest` | `test` |
| **Maven Failsafe Plugin** | Integration tests, usually named `AppConfigIT`, `ITDatabase`, or `DatabaseITCase` | `integration-test` and `verify` |

In `jar` packaging, Surefire usually already has a default binding for `test`; **Failsafe usually needs an explicit execution declaration** with the two goals `integration-test` and `verify`. Failsafe's default filenames include classes starting with `IT`, ending with `IT`, or ending with `ITCase`. You do not have to create a separate test source folder just because a test is an integration test.

Example project layout:

~~~text
it-environment-demo/
├── pom.xml
└── src/
    ├── main/java/com/example/it/AppConfig.java
    └── test/java/com/example/it/
        ├── AppConfigTest.java
        └── AppConfigIT.java
~~~

- `AppConfigTest` is a **unit test** discovered by Surefire.
- `AppConfigIT` is an **integration test** discovered by Failsafe.
- Both live under `src/test/java` and are compiled in `test-compile`.
- Default classification comes primarily from **naming conventions and plugin configuration**, not a special Java class type.

**The `*IT` name does not make the test run automatically** if the POM has not bound Failsafe goals, the plugin is skipped, or the lifecycle has not reached the corresponding phase.

## 3. Why is `mvn verify` more important than calling `integration-test` alone?

The Maven lifecycle orders the relevant phases as:

~~~text
validate
   -> compile
   -> test-compile
   -> test
   -> package
   -> pre-integration-test
   -> integration-test
   -> post-integration-test
   -> verify
   -> install
   -> deploy
~~~

This is an abbreviated diagram omitting intermediate phases. Meaning of the final phases:

- **pre-integration-test:** can prepare servers, databases, containers, or resources needed by integration tests.
- **integration-test:** Failsafe executes tests and records results/summary.
- **post-integration-test:** can stop services, release resources, and clean up the environment.
- **verify:** Failsafe inspects the integration test results, and Maven marks the build failed if tests fail.

Failsafe is designed to **defer concluding test assertion failures** until `failsafe:verify`, giving the lifecycle a chance to run `post-integration-test` to clean up started resources. Therefore **do not use `mvn integration-test` as a complete CI pass/fail criterion**, because you can skip cleanup and verification.

Standard command:

~~~bash
mvn -B clean verify
~~~

If the build has `pre-integration-test` starting a server or container, this command also ensures the lifecycle **passes through `post-integration-test`**. Note: not every earlier infrastructure failure permits full cleanup; for expensive resources, you also need cleanup mechanisms in CI or external provisioning systems outside Maven.

**Do not run `mvn integration-test` to prove integration tests all passed.** Check Failsafe reports and the outcome of `verify`.

## 4. Three configuration channels: Maven property, Java system property, OS environment

### 4.1. Maven property

A property in the POM:

~~~xml
<properties>
    <it.stage>local</it.stage>
    <it.serviceUrl>http://127.0.0.1:18080</it.serviceUrl>
    <it.timeoutMillis>2500</it.timeoutMillis>
</properties>
~~~

Maven uses these values to interpolate plugin parameters via `${it.stage}`, `${it.serviceUrl}`, `${it.timeoutMillis}`. CLI can set/override a Maven user property:

~~~bash
mvn -Dit.stage=ci -Dit.timeoutMillis=4000 verify
~~~

Passing `-D` **does not automatically create an OS environment variable**. Some plugins also have mechanisms to promote Maven user properties into Java system properties inside the test JVM; however, that is a **test-plugin-specific policy**, not a general rule for every process spawned by Maven.

### 4.2. Java system property

In a Java test or application:

~~~java
String url = System.getProperty("it.serviceUrl");
~~~

A Java system property can be supplied via the JVM flag `-Dit.serviceUrl=...`, or injected into the test JVM by Surefire/Failsafe from the POM. This is the **Java process properties** namespace, distinct from the OS environment.

### 4.3. OS environment variable

In Java:

~~~java
String stage = System.getenv("IT_STAGE");
~~~

Values can come from the shell/CI or Failsafe's `<environmentVariables>`. Java's `System.getenv` and `System.getProperty` are two separate APIs; **do not expect `System.getenv("IT_STAGE")` to receive `-Dit.stage=ci` without a mapping step**.

### 4.4. Comparison table

| Source | How declared/passed | Read inside test JVM | Notes |
| --- | --- | --- | --- |
| Maven property | `<it.stage>local</it.stage>` | Does not automatically become an env var | Used to interpolate POM and plugin configs |
| Maven CLI property | `mvn -Dit.stage=ci verify` | Can be promoted by Failsafe to a JVM system property | Depends on plugin/version and property precedence |
| Failsafe `systemPropertyVariables` | `<it.serviceUrl>...</it.serviceUrl>` | `System.getProperty("it.serviceUrl")` | Value passed into the test provider/JVM |
| Failsafe `environmentVariables` | `<IT_STAGE>...</IT_STAGE>` | `System.getenv("IT_STAGE")` | Takes effect on the forked test process |
| CI environment | `IT_API_TOKEN` | `System.getenv("IT_API_TOKEN")` if inherited | Do not hardcode/expose value |
| Failsafe `argLine` | `-Xmx512m`, JVM `-D...` | JVM process options/system props | Does not replace env variables |
| Test method parameter | `@ValueSource` or JUnit parameters | Value supplied by test provider | Not Maven/OS environment |

**Explicitly trace the path from source to consumer** before saying "pass an environment variable". If the program uses `System.getenv`, supply an environment value; if it uses `System.getProperty`, supply a Java property.

## 5. Failsafe configuration: systemPropertyVariables and environmentVariables

A basic configuration snippet:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>1</forkCount>
        <environmentVariables>
            <IT_STAGE>${it.stage}</IT_STAGE>
        </environmentVariables>
        <systemPropertyVariables>
            <it.serviceUrl>${it.serviceUrl}</it.serviceUrl>
            <it.timeoutMillis>${it.timeoutMillis}</it.timeoutMillis>
            <it.expectedStage>${it.stage}</it.expectedStage>
        </systemPropertyVariables>
    </configuration>
    <executions>
        <execution>
            <id>run-integration-tests</id>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

**This is a plugin snippet** to place inside `<build><plugins>` of a valid POM. The hands-on section below provides a complete POM.

How it works:

1. Maven builds the effective POM and resolves `it.stage`, `it.serviceUrl`, and `it.timeoutMillis`.
2. Failsafe prepares the test provider and a **forked JVM** for tests.
3. `IT_STAGE` is placed into the **environment** of the test JVM.
4. `it.serviceUrl`, `it.timeoutMillis`, and `it.expectedStage` are placed into **Java system properties** of the test JVM.
5. The test reads them via `System.getenv` and `System.getProperty`.
6. `failsafe:integration-test` writes results; `failsafe:verify` verifies results after the cleanup phase.

### 5.1. When to use systemPropertyVariables?

Use when the application or framework API reads `System.getProperty`, such as **non-sensitive** endpoint names, timeouts, or feature flags. Java properties can be read by framework configuration, though not every framework uses the same precedence order.

### 5.2. When to use environmentVariables?

Use when code reads `System.getenv` or the framework requires an env var. Examples include `IT_STAGE=local`, `DB_HOST`, `SERVICE_URL`, or documented names.

If CI already has `IT_STAGE=ci` yet the POM says:

~~~xml
<environmentVariables>
    <IT_STAGE>${it.stage}</IT_STAGE>
</environmentVariables>
~~~

then the value set by Failsafe **can overwrite the env inherited by the child**. If the `it.stage` property is still `local`, the test sees `local`, not `ci`. To change it, pass `-Dit.stage=ci` or design the POM to read the CI env via `${env.IT_STAGE}` with proper validation/defaults.

### 5.3. Forked JVM is an important prerequisite

`<environmentVariables>` sets the **environment for the forked test process**, without altering the global environment of the Maven JVM. With:

~~~xml
<forkCount>1</forkCount>
<reuseForks>true</reuseForks>
~~~

Failsafe normally uses one forked JVM and can reuse it across multiple test classes. Do not set `<forkCount>0</forkCount>` and expect Failsafe to mutate the Maven JVM's OS environment into new values for tests: running in-process has different constraints and does not provide the same isolation.

The forked JVM also has its own system properties, working directory, and memory limits. If integration tests need native libraries or Java module flags, configure the **test JVM** properly, typically via `argLine`/toolchains and plugin parameters.

## 6. Precedence policy: `-D` can beat POM systemPropertyVariables

Failsafe 3.x merges Java system properties from multiple sources, including `argLine`, legacy system property configs, `systemPropertiesFile`, `systemPropertyVariables`, and Maven session user properties.

In Failsafe versions supporting `promoteUserPropertiesToSystemProperties` (introduced in 3.4.0, defaulting to `true` in current docs), Maven user properties usually passed via CLI `-D` can **be added to the test provider's Java system properties with high precedence**.

This creates a subtle trap:

~~~xml
<systemPropertyVariables>
    <it.timeoutMillis>2500</it.timeoutMillis>
</systemPropertyVariables>
~~~

Yet when running:

~~~bash
mvn -Dit.timeoutMillis=4000 verify
~~~

the test process can receive **4000** because user properties are promoted and take higher precedence. That is intended behavior used for CI overrides, not always a bug.

**Do not assume `argLine -D...` always beats `systemPropertyVariables` or CLI user properties.** Check the merge order for your exact Failsafe version. Some special JVM properties like `file.encoding` must be set before the JVM starts (via `argLine`/startup args), because the JVM may cache them at startup.

To reduce surprises:

- Use consistent property names, such as `it.serviceUrl`, rather than simultaneously maintaining `service.url`, `serviceUrl`, and `it.service_url`.
- Put defaults in `<properties>`.
- Map explicitly into Failsafe.
- Document allowed override sources (CLI, profile, CI).
- Use a small configuration test to confirm **actual values inside the test JVM**.
- Prevent scripts from accidentally passing `-D` flags that collide with critical configuration names.

## 7. Do not confuse Failsafe configuration with Surefire

Surefire and Failsafe share many similar options, yet **each plugin has its own configuration**. If you only configure:

~~~xml
<plugin>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <environmentVariables>
            <IT_STAGE>ci</IT_STAGE>
        </environmentVariables>
    </configuration>
</plugin>
~~~

that configuration serves **Surefire tests**, and is not automatically passed to tests run by **Failsafe**. Likewise, setting a property in Failsafe does not guarantee unit tests in the `test` phase see it.

Projects wanting both unit and integration tests to receive the same config can configure it in parent/`pluginManagement` or declare it explicitly for both plugins. However, **good unit tests rarely need real endpoints or credentials**; passing integration environments into all unit tests can undermine isolation and slow down runs.

### Test names determine which plugin runs

- `AppConfigTest.java`: normally run by Surefire by default.
- `AppConfigIT.java`: normally run by Failsafe by default.
- `ITDatabase.java`: normally matches Failsafe's pattern.
- `DatabaseITCase.java`: normally matches Failsafe's pattern.

If `AppConfigIT` is renamed to `AppConfigTest`, it can run in `test` **before the Failsafe environment is supplied**, causing errors. Do not rely on JUnit's `@Test` to infer which plugin is running; check reports and plugin goals.

### Unit vs. integration environment separation

A manageable organization:

- Unit tests use only inputs/mocks and fixed Java properties inside tests or test fixtures.
- Integration tests use Failsafe with endpoints, stage, and timeouts mapped from Maven/CI.
- Tests needing a real service have explicit readiness checks, isolation, and cleanup.
- Release CI accepts only a passing `verify`, never "tests skipped yet build green".

## 8. Profiles: local, CI, staging, and distinction from runtime profiles

Maven profiles can change properties used for integration tests. For example, this POM snippet can be added **outside `<build>`**:

~~~xml
<profiles>
    <profile>
        <id>it-ci</id>
        <properties>
            <it.stage>ci</it.stage>
            <it.serviceUrl>http://127.0.0.1:18080</it.serviceUrl>
            <it.timeoutMillis>4000</it.timeoutMillis>
        </properties>
    </profile>
    <profile>
        <id>it-staging</id>
        <properties>
            <it.stage>staging</it.stage>
            <it.serviceUrl>https://staging.example.invalid</it.serviceUrl>
            <it.timeoutMillis>6000</it.timeoutMillis>
        </properties>
    </profile>
</profiles>
~~~

Activate:

~~~bash
mvn -Pit-ci clean verify
mvn -Pit-staging clean verify
~~~

`staging.example.invalid` is an illustrative domain, **not a real service**. The demo project makes no network connections to the endpoint, so this profile can be used to verify configuration passing; a real integration test requires a provisioned and reachable endpoint.

**A Maven profile is not identical to an application runtime profile.** For instance, `-Pit-ci` only activates a Maven profile. It can produce properties or env vars for tests via plugin configuration, but does not automatically enable `spring.profiles.active=ci` or `QUARKUS_PROFILE=ci` unless you map the exact names/mechanisms the framework uses.

### CI should prioritize explicit and safe configuration

A pipeline can run:

~~~bash
mvn -B -Pit-ci -Dit.serviceUrl=http://127.0.0.1:18080 clean verify
~~~

Non-sensitive values such as stage/endpoints can live in POM/profiles. **Do not commit passwords, API tokens, private keys, or connection secrets in POMs/profiles.**

For configurations containing secrets, see the security section below; do not pass `-Dsecret=...` on the command line if it can leak via process lists, job logs, or Maven reports.

## 9. Complete Java 17 practice project

This example tests **configuration propagation: Maven → Failsafe → forked JVM → Java code**. It uses a placeholder endpoint so it does not depend on external databases or services. This is an **integration smoke test of configuration and the JVM boundary**, not a real network/database test yet. Section 14 shows how to extend it to service integration with provisioning/cleanup.

### 9.1. Directory structure

~~~text
it-environment-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/com/example/it/AppConfig.java
    └── test/
        └── java/com/example/it/
            ├── AppConfigTest.java
            └── AppConfigIT.java
~~~

A single Maven `packaging=jar` project, **no parent needed**. Requires Maven 3.9+, JDK 17+, and a repository for plugins and JUnit 5.

### 9.2. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>it-environment-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>

        <it.stage>local</it.stage>
        <it.serviceUrl>http://127.0.0.1:18080</it.serviceUrl>
        <it.timeoutMillis>2500</it.timeoutMillis>
    </properties>

    <dependencies>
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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>

                    <environmentVariables>
                        <IT_STAGE>${it.stage}</IT_STAGE>
                    </environmentVariables>

                    <systemPropertyVariables>
                        <it.serviceUrl>${it.serviceUrl}</it.serviceUrl>
                        <it.timeoutMillis>${it.timeoutMillis}</it.timeoutMillis>
                        <it.expectedStage>${it.stage}</it.expectedStage>
                    </systemPropertyVariables>
                </configuration>
                <executions>
                    <execution>
                        <id>run-integration-tests</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Essential points:**

- `maven.compiler.release=17`: demo bytecode/Java APIs target Java 17.
- JUnit Jupiter is a **test-scoped dependency**.
- Surefire 3.5.2 runs the `AppConfigTest` unit test.
- Failsafe 3.5.2 has goals `integration-test` and `verify`; the goals have matching default phases, so in this example **no manual `<phase>` is needed**.
- Failsafe uses **`forkCount=1`** so environment values apply to a dedicated test JVM.
- Child env `IT_STAGE` comes from Maven property `it.stage`.
- Java properties `it.serviceUrl`, `it.timeoutMillis`, and `it.expectedStage` are passed by Failsafe to the test JVM.
- `it.expectedStage` is a control value: the integration test can verify the actual environment in `System.getenv` matches the stage Maven expects.
- No real URLs or secrets; the loopback endpoint is solely configuration data, and the demo **makes no network requests**.
- Invoke only `mvn verify`, without adding Failsafe goals directly on the CLI once bound in the lifecycle.

### 9.3. AppConfig.java: consuming configuration via two Java APIs

Create `src/main/java/com/example/it/AppConfig.java`:

~~~java
package com.example.it;

import java.net.URI;
import java.util.Set;

public final class AppConfig {
    private static final Set<String> ALLOWED_STAGES =
            Set.of("local", "ci", "staging");

    private AppConfig() {
    }

    public static String stage() {
        String value = System.getenv("IT_STAGE");
        if (value == null || !ALLOWED_STAGES.contains(value)) {
            throw new IllegalStateException(
                    "IT_STAGE must be local, ci or staging");
        }
        return value;
    }

    public static URI serviceUrl() {
        String raw = System.getProperty("it.serviceUrl");

        if (raw == null || raw.isBlank()) {
            throw new IllegalStateException(
                    "Missing Java property it.serviceUrl");
        }

        URI uri;
        try {
            uri = URI.create(raw);
        } catch (IllegalArgumentException ex) {
            throw new IllegalStateException(
                    "Invalid it.serviceUrl", ex);
        }

        String scheme = uri.getScheme();
        if (uri.getHost() == null
                || scheme == null
                || !(scheme.equals("http") || scheme.equals("https"))) {
            throw new IllegalStateException(
                    "it.serviceUrl must be HTTP(S) URL with host");
        }

        return uri;
    }

    public static int parseTimeoutMillis(String raw) {
        final int timeout;
        try {
            timeout = Integer.parseInt(raw);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "it.timeoutMillis must be integer", ex);
        }

        if (timeout < 1 || timeout > 60000) {
            throw new IllegalArgumentException(
                    "it.timeoutMillis must be from 1 to 60000");
        }

        return timeout;
    }

    public static int timeoutMillis() {
        return parseTimeoutMillis(
                System.getProperty("it.timeoutMillis"));
    }

    public static String summary() {
        return "stage=" + stage()
                + ";url=" + serviceUrl()
                + ";timeoutMs=" + timeoutMillis();
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
~~~

**How the class works:**

1. `System.getenv("IT_STAGE")` reads the OS environment of the **process running `AppConfig`**, not the Maven POM.
2. `System.getProperty("it.serviceUrl")` reads the Java property of the process.
3. `URI.create(...)` parses the URL; the code accepts only `http` or `https` with a non-empty host.
4. `parseTimeoutMillis` accepts integers between 1 and 60000, rejecting invalid/negative/oversized values.
5. `summary()` combines stage, URL, and timeout for integration test verification.
6. `main` supports standalone execution with explicit configuration.
7. No secrets in output; **do not apply this direct-logging pattern to passwords/tokens**.

No Java global static cache for configuration is declared in the example, so `System.getProperty` and `System.getenv` are read each time the method is called. In real applications, some frameworks read and cache config at startup; changing properties after bootstrap may then have no effect.

### 9.4. AppConfigTest.java: unit test independent of environment

Create `src/test/java/com/example/it/AppConfigTest.java`:

~~~java
package com.example.it;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AppConfigTest {

    @Test
    void parsesValidTimeout() {
        assertEquals(2500, AppConfig.parseTimeoutMillis("2500"));
    }

    @Test
    void rejectsInvalidTimeout() {
        assertThrows(IllegalArgumentException.class,
                () -> AppConfig.parseTimeoutMillis("0"));
        assertThrows(IllegalArgumentException.class,
                () -> AppConfig.parseTimeoutMillis("abc"));
    }
}
~~~

The unit test **does not access `IT_STAGE` or the service URL**. It can run standalone via Surefire in the `test` phase without the Failsafe environment.

### 9.5. AppConfigIT.java: verifying values passed into the forked JVM

Create `src/test/java/com/example/it/AppConfigIT.java`:

~~~java
package com.example.it;

import java.net.URI;
import java.util.Set;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AppConfigIT {

    @Test
    void receivesConfigurationFromMavenFailsafe() {
        String expectedStage =
                System.getProperty("it.expectedStage");

        assertTrue(expectedStage != null
                && Set.of("local", "ci", "staging")
                        .contains(expectedStage));

        assertEquals(expectedStage, AppConfig.stage());

        URI expectedUri = URI.create(
                System.getProperty("it.serviceUrl"));

        assertEquals(expectedUri, AppConfig.serviceUrl());

        int expectedTimeout = Integer.parseInt(
                System.getProperty("it.timeoutMillis"));

        assertEquals(expectedTimeout, AppConfig.timeoutMillis());
        assertTrue(AppConfig.timeoutMillis() > 0);

        System.out.println("IT_CONFIG " + AppConfig.summary());
    }
}
~~~

This test does not open HTTP connections. It verifies **the configuration path into the forked JVM** and the application's config-reading logic.

When default properties are used, the stdout line printed by the test is:

~~~text
IT_CONFIG stage=local;url=http://127.0.0.1:18080;timeoutMs=2500
~~~

Depending on Failsafe's report/output routing, this line may appear in the terminal or in report files; the terminal is not guaranteed to print only that single line.

Because the class is named `AppConfigIT`, Failsafe selects it by default. If a developer renames it to `AppConfigTest`, Surefire can run the class in `test` **before Failsafe's environment is supplied**, leading to errors. Do not disregard naming conventions.

### 9.6. Running the build and verifying reports

In the directory containing `pom.xml`:

~~~bash
mvn -version
mvn -B clean verify
~~~

Expected with compatible JDK/Maven/dependencies:

- Surefire runs **2 unit tests** in `AppConfigTest`.
- Failsafe runs **1 integration test** in `AppConfigIT`.
- `failsafe:verify` inspects the integration test results.
- Maven ends with **BUILD SUCCESS** if all checks pass.
- Reports appear in `target/surefire-reports/` and `target/failsafe-reports/`.

Typical report filenames:

~~~text
target/
├── surefire-reports/
│   └── com.example.it.AppConfigTest.txt
└── failsafe-reports/
    ├── com.example.it.AppConfigIT.txt
    └── failsafe-summary.xml
~~~

These are **representative report paths**, not an exhaustive list of every generated XML/log file.

To test the Java process independently of Maven/Failsafe, in Bash:

~~~bash
IT_STAGE=local java -Dit.serviceUrl=http://127.0.0.1:18080 -Dit.timeoutMillis=2500 -cp target/classes com.example.it.AppConfig
~~~

Once the project is compiled, the **exact stdout** of this command is:

~~~text
stage=local;url=http://127.0.0.1:18080;timeoutMs=2500
~~~

On Windows PowerShell, set `IT_STAGE` in the current shell then run:

~~~powershell
$env:IT_STAGE = "local"
java -Dit.serviceUrl=http://127.0.0.1:18080 -Dit.timeoutMillis=2500 -cp target/classes com.example.it.AppConfig
~~~

Note that assigning `$env:IT_STAGE` mutates the **PowerShell session's** environment for subsequent commands; restore the prior value if sharing the terminal. Unlike Failsafe's `environmentVariables`, this PowerShell action is not scoped to a single forked test.

### 9.7. Overriding via CLI for CI mode

~~~bash
mvn -B -Dit.stage=ci -Dit.timeoutMillis=4000 clean verify
~~~

The plugin interpolates:

~~~text
Maven user property it.stage=ci
     |
     +-- Failsafe environmentVariables
     |       -> IT_STAGE=ci
     |
     +-- Failsafe systemPropertyVariables
             -> it.expectedStage=ci

Maven user property it.timeoutMillis=4000
     |
     +-- Failsafe systemPropertyVariables
             -> it.timeoutMillis=4000
~~~

The integration test prints:

~~~text
IT_CONFIG stage=ci;url=http://127.0.0.1:18080;timeoutMs=4000
~~~

Key property: overriding **requires no Java code edits**, no committing a new `pom.xml`, and no manual environment changes on the entire Maven JVM.

If the CLI passes `-Dit.serviceUrl=https://...`, Failsafe receives the new URL per property interpolation/precedence rules. Since the demo makes no HTTP requests, changing the URL tests configuration propagation only, not endpoint availability.

### 9.8. Testing intentional failures

Test an unaccepted stage configuration:

~~~bash
mvn -B -Dit.stage=production clean verify
~~~

`AppConfigIT` requires the stage to be in `local`, `ci`, `staging`, so the test fails. **`failsafe:integration-test` records the failure; `failsafe:verify` fails the build.** Do not use `mvn integration-test` alone to judge, because it does not complete `verify`.

Test an invalid timeout:

~~~bash
mvn -B -Dit.timeoutMillis=0 clean verify
~~~

`AppConfig.parseTimeoutMillis` rejects `0`. The test cannot pass when config-reading logic executes properly.

**Do not use `-DtestFailureIgnore=true` or skip flags to turn configuration errors into a green build** in a release pipeline.

## 10. Why might tests not receive a variable even when CI set it?

Common causes:

1. **CI set an OS env var with a different name** (e.g., `APP_ENV`, while the test reads `IT_STAGE`).
2. POM `environmentVariables` sets `IT_STAGE=${it.stage}` with `it.stage=local`, overwriting the inherited `IT_STAGE=ci` env var.
3. The test ran under **Surefire** instead of Failsafe because of a `*Test` name.
4. Failsafe has `forkCount=0`, lacking the forked environment expected by the configuration.
5. The test ran directly from an IDE using the JUnit runner, **without the Failsafe plugin** injecting configuration.
6. Test code reads **`System.getProperty`** while the value was set in the **environment**, or vice versa.
7. A property from `-D` was not mapped to the name the test actually reads.
8. The wrong Maven profile is active, or the profile was overridden by parent/settings/CLI.
9. OS case sensitivity: on Linux `IT_STAGE` differs from `it_stage`; avoid ambiguous names.
10. The forked process was reused and the framework already cached config at bootstrap.
11. A CI wrapper or container did not forward the environment as expected.
12. Parallel jobs share ports/files or a service is still running from another job.

Approach: print **key names, configuration sources, and non-sensitive values** to verify the path, yet **never print secrets**. Use a small smoke test like `AppConfigIT` to fail fast before hitting real databases or APIs.

## 11. `argLine`, forked test process, and Java options

Failsafe can configure JVM args, for instance:

~~~xml
<configuration>
    <forkCount>1</forkCount>
    <argLine>-Xmx512m -Dapp.feature=it</argLine>
</configuration>
~~~

Here:

- `-Xmx512m`: heap limit of the **forked test JVM**.
- `-Dapp.feature=it`: Java system property set **when the forked JVM starts**.
- This is not an OS environment variable; `System.getenv("app.feature")` cannot read it.
- If `forkCount=0`, `argLine` settings meant for a forked JVM do not take the same effect.
- For certain Java system properties read very early by the JVM (such as encoding), configuring them at fork startup differs from calling `System.setProperty` later.

**You do not need `argLine` for ordinary configuration values.** When special JVM flags are not required, `systemPropertyVariables` is clearer and easier to review. When using JaCoCo, `argLine` may hold agent options prepared by another plugin; merge properly so instrumentation is not accidentally dropped.

Pay special attention: Maven `${argLine}` and Surefire/Failsafe late property evaluation have specific syntax; do not copy changes from another tutorial without checking your project's actual JaCoCo setup.

## 12. Secrets and credentials: distinct from ordinary configuration data

A real integration test may need a DB username/password, API key, or JWT. These values **must not be treated like `it.stage` or `it.timeoutMillis`**.

### What not to do

~~~xml
<properties>
    <db.password>my-production-password</db.password>
</properties>
~~~

Do not commit secrets in POMs, test sources, test fixtures, or packaged resources. Do not let pipelines expose secrets via:

~~~bash
mvn -Ddb.password=my-production-password verify
~~~

CLI arguments can be captured in process listings, build logs, job histories, test reports, or diagnostic tools. Interpolating `${env.DB_PASSWORD}` into plugin configuration can also leak it if the effective POM/config/logs are recorded in full.

### Safer approach

- Use a **CI secret manager** or a narrowly scoped secret injection mechanism.
- Provision dedicated credentials for the **test environment**, never production secrets.
- If tests must read from the environment, let the forked JVM **inherit** the exact variable from CI; do not store the value in the POM.
- Restrict network permissions, database schemas, and token scopes.
- Clean up resources/test data after tests, even when tests fail.
- Limit config dumps, debug outputs, and test reports containing system properties.
- Never call `System.out.println(System.getenv("IT_API_TOKEN"))`.
- Never embed secrets in generated artifacts, screenshots, or test attachments.
- Revoke/rotate secrets if exposed.

Example in a test (code snippet, not a standalone Java program):

~~~java
String token = System.getenv("IT_API_TOKEN");
if (token == null || token.isBlank()) {
    throw new IllegalStateException(
            "Missing IT_API_TOKEN in integration-test environment");
}
// Use the token via a safely configured client; never log the token.
~~~

If Failsafe runs a forked JVM and the OS env contains `IT_API_TOKEN`, the token can be inherited. Only put it in `environmentVariables` when overriding is required, and avoid approaches that expose secrets in effective POMs or build logs.

**When a mandatory secret is missing, fail the test clearly or split suites that do not need credentials.** Do not default to skipping all integration tests and declaring the build verified against a real backend.

## 13. CI matrix and multiple environments

There are multiple ways to supply non-secret configuration:

| Environment | Stage | Service URL | Recommendation |
| --- | --- | --- | --- |
| Local test | `local` | `http://127.0.0.1:18080` | Mock service or local container |
| Ephemeral CI | `ci` | CI-provisioned service URL | Provisioned in CI, cleaned up after job |
| Shared staging | `staging` | Approved staging URL | Avoid overwriting shared data |
| Production | Should not be targeted by default integration suite | Live system | Requires separate policy if restricted smoke tests exist |

Example CI script **containing no secrets**:

~~~bash
mvn -B -Pit-ci \
  -Dit.stage=ci \
  -Dit.serviceUrl=http://127.0.0.1:18080 \
  -Dit.timeoutMillis=4000 \
  clean verify
~~~

Trailing backslashes here are **POSIX shell syntax**. On Windows PowerShell, write the same command on one line or use its continuation syntax; do not copy multi-line shell syntax from another OS and treat it as a Maven error.

If CI uses multiple parallel jobs (Java 17/21, Linux/Windows OS, DB versions...), each job must have its own environment values and backend instance. Never let two jobs mutate a shared `integration_test` schema or write to the same fixed temp file.

### Do not hardcode a staging endpoint just "to give tests somewhere to run"

If tests send real requests, a wrong URL or missing permissions can make the suite accidentally affect a non-test system. With a real backend:
1. Allow only allow-listed hosts/URLs.
2. Issue read-only or appropriately test-scoped credentials.
3. Use a unique namespace/dataset per CI run.
4. Fail if the endpoint is not ready; never fall back to a production URL.
5. Enforce timeouts and cleanup capable of running independently when a job fails.

## 14. Extending into real HTTP/database integration tests

The demo in section 9 only confirms **configuration wiring**. A true service integration test must genuinely test interaction. For example, an HTTP test can:

1. Read `it.serviceUrl` and `it.timeoutMillis`.
2. Build a Java 17 `HttpClient` with timeouts.
3. Send a request to a provisioned **test endpoint**.
4. Assert HTTP status/body against the test contract.
5. Clean up created data and release resources.

An illustrative Java 17 snippet (works only when an HTTP test service is running, **not a full runnable test of the demo**):

~~~java
java.net.http.HttpClient client =
        java.net.http.HttpClient.newBuilder()
                .connectTimeout(java.time.Duration.ofMillis(
                        AppConfig.timeoutMillis()))
                .build();

java.net.http.HttpRequest request =
        java.net.http.HttpRequest.newBuilder(
                AppConfig.serviceUrl().resolve("/health"))
                .timeout(java.time.Duration.ofMillis(
                        AppConfig.timeoutMillis()))
                .GET()
                .build();

java.net.http.HttpResponse<String> response =
        client.send(request,
                java.net.http.HttpResponse.BodyHandlers.ofString());
~~~

This snippet must sit inside a method handling `IOException` and `InterruptedException`, add assertions on response status, and target a **test endpoint exposing `/health`**. It is not called in the demo project to avoid network dependencies.

For databases:
- Create a separate database/schema per suite or job.
- Run migrations/fixtures before tests.
- Pass JDBC URL and credentials through appropriate configuration channels.
- Prevent tests from accidentally hitting production.
- Roll back/clean up data; do not share state across parallel tests.
- Never log connection strings containing secrets.

Depending on the project, **Testcontainers**, Docker Compose, a Maven server-start plugin, or CI scripts can manage infrastructure. If resources start in `pre-integration-test`, configure cleanup in `post-integration-test` plus a fallback mechanism if the build is interrupted before cleanup.

## 15. Profiles, settings.xml, and multi-module configuration

Maven properties can come from:

- The module's `pom.xml`.
- Parent POM, `dependencyManagement`, and inherited plugin configuration.
- Active Maven profiles in the POM or settings.
- Maven CLI `-D...`.
- Environment variables referenced via `${env.NAME}`.
- Maven properties injected by CI/tooling.

**`settings.xml` is primarily for repositories, mirrors, servers, and profiles**, not the default place to store all application configurations. Server credentials in Maven settings serve repository authentication; they do not automatically become credentials for integration tests connecting to another application.

In a multi-module build, each module can have different Failsafe plugins and test suites. If a parent puts a Failsafe execution in `<build><plugins>`, children can **inherit and run tests** even without declaring an execution themselves. If you only want to manage plugin version/config, use `pluginManagement` intentionally; to run ITs in a specific module, declare the plugin in that module.

A profile active in the parent can alter `it.stage` for many modules. Do not assume a single global property name fits every service; prefer module-specific names when endpoints differ.

## 16. Reports and how to verify tests actually ran

After `mvn clean verify`, check:

~~~text
target/surefire-reports/
target/failsafe-reports/
target/failsafe-reports/failsafe-summary.xml
~~~

Failsafe reports record test counts, failures, errors, skips, and captured stdout/stderr. When QA-ing a pipeline:

1. Confirm the **Failsafe `integration-test` goal** ran.
2. Confirm the number of integration tests matches expectations.
3. Confirm the **`verify` goal** ran and succeeded.
4. Check whether the suite was skipped.
5. Check that no hidden test failures were bypassed by ignore flags.
6. Inspect reports of the specific module, not only the overall reactor log.
7. For real tests, verify endpoints/data/fixtures belong to the right environment.

**`BUILD SUCCESS` does not prove ITs ran** if the POM did not bind Failsafe or the pipeline skipped them. Automatically verifying test counts and report status provides stronger assurance than glancing at a green line at the end of a log.

### The report directory is not a place to store secrets

JUnit XML reports and test diagnostics can capture Java system properties or stdout/stderr depending on configuration. Never print tokens/passwords to them; restrict access to report artifacts and apply redaction per organizational policy.

## 17. Skip flags: distinguishing temporary skipping from full verification

Common commands:

~~~bash
mvn -DskipITs clean verify
mvn -Dmaven.test.skip=true clean package
~~~

- `-DskipITs`: supported by Failsafe to skip integration tests and corresponding verification; **not suitable as a full CI release criterion**.
- `-Dmaven.test.skip=true`: skips tests across Maven test plugins and can skip test compilation too; easily hides broken Java tests.
- `-DskipTests`: typically supported by Surefire to skip unit tests, while Failsafe has its own semantics/parameter binding across versions; do not use it in place of `skipITs` when targeting ITs specifically.
- `-DtestFailureIgnore=true` or `-Dmaven.test.failure.ignore=true`: can keep pipelines from failing as expected; avoid at release gates.

**Never automatically mark integration testing as PASS when using skip flags.** Reports must distinguish PASS, SKIPPED, and NOT_RUN.

### Running a test on demand

When selecting a single IT for debugging, Failsafe supports the `it.test` property in modern versions. For example:

~~~bash
mvn -B -Dit.test=AppConfigIT clean verify
~~~

However, naming, wildcards, inclusions/exclusions, and provider behavior still depend on the plugin/JUnit version. Do not change default suite selection in release CI unless the goal is explicit.

## 18. Failure modes when configuring environments

| Symptom | Possible cause | How to diagnose |
| --- | --- | --- |
| Unit tests pass, IT reports `IT_STAGE missing` | Only Surefire configured or IT ran outside Failsafe | Check Failsafe execution, `forkCount`, and env |
| IT receives `local` instead of `ci` | POM `<environmentVariables>` overwrites inherited env | Pass `-Dit.stage=ci` or fix mapping |
| `System.getenv` returns null despite `-D` being passed | Confused Maven property with OS env | Map Failsafe `environmentVariables` |
| `System.getProperty` returns null | Only supplied OS env var, not Java property | Use appropriate `systemPropertyVariables`/`argLine` |
| `mvn test` does not run ITs | `test` phase runs Surefire only under normal config | Use `mvn verify` |
| `mvn integration-test` exits 0 even though test failed | Failsafe `verify` has not run | Use `mvn verify` |
| IT is empty, zero tests | Test name does not match pattern or plugin unbound | Check `AppConfigIT`, Failsafe reports |
| CI is green yet backend was never tested | ITs skipped or only a config smoke test ran | Check test counts and assertion types |
| With `forkCount=0`, env does not apply | Tests run in-process | Use `forkCount` > 0 for env injection |
| `-Dit.timeoutMillis=foo` breaks tests | Input fails parse/validation | Keep fail-fast; fix CI config |
| One test mutates System properties causing another to fail | Shared JVM state with `reuseForks` | Avoid mutation or isolate/restart forks |
| Fails only on Windows | Case sensitivity, path/quoting, shell differences | Write OS-neutral config, inspect logs |
| Parent profile causes child module to hit wrong endpoint | Global property inherited/overridden | Use distinct property names, inspect effective POM |
| Shared staging data gets wiped | IT lacks namespace/cleanup isolation | Use isolated fixtures/least privilege |
| Token appears in report | Test logged secret or provider captured props | Trim logs/rotate token, enforce secret policy |
| IT test timeout behaves unexpectedly | Wrong units, blank value, library override | Check system properties and client config |
| Test accidentally hits production | Unsafe default URL | Host allow-list, explicit stage, fail on production |
| Test passes only in IDE | IDE injects env, Maven CLI does not | Compare IntelliJ run configuration with Failsafe |
| Stale Failsafe report misleads investigation | Ran without `clean`, stale reports/artifacts | Run `clean verify` and inspect fresh reports |
| `-DskipTests` does not skip as expected | Surefire/Failsafe skip semantics differ | Use `skipITs` when genuinely needed, inspect logs |

## 19. Structured debugging procedure

**Step 1 — Confirm Maven/JDK and plugin versions**

~~~bash
mvn -version
java -version
~~~

Confirm the Java running Maven and the test JVM/toolchain if different. Do not assume `maven.compiler.release` alone guarantees the test JVM runtime version.

**Step 2 — Inspect effective POM and active profiles**

~~~bash
mvn help:effective-pom
mvn help:active-profiles
~~~

Look for `maven-failsafe-plugin`, `forkCount`, `environmentVariables`, `systemPropertyVariables`, `argLine`, plugin executions, and `it.*` properties. In multi-module builds, inspect the specific module.

**Step 3 — Run clean verify and read reports**

~~~bash
mvn -B clean verify
~~~

Inspect `target/failsafe-reports`. Read test case names, counts of tests/failures/errors/skips, and messages—not just grepping `BUILD SUCCESS`.

**Step 4 — Print non-sensitive values from the test**

Use `AppConfigIT` to display stage, placeholder URL, and timeout. Do not print usernames/passwords/tokens. If the test reports an expected stage differing from the actual stage, trace the override source.

**Step 5 — Isolate each layer**

- Is the Maven property right?
- Did the plugin XML interpolate properly?
- Is the test JVM forked?
- Does the test read `getenv` or `getProperty`?
- Which plugin actually ran the test?
- Did the framework cache/override configuration?
- Is the real endpoint provisioned?

**Step 6 — Test an intentional override**

~~~bash
mvn -B -Dit.stage=ci -Dit.timeoutMillis=4000 clean verify
~~~

If the config smoke test passes while HTTP/DB tests still fail, inspect DNS, ports, firewalls, credentials, schemas, fixtures, TLS, and external service readiness.

**Step 7 — Restore the environment**

Clean up resources in `post-integration-test` or CI `finally`/`after` steps. Do not re-run tests with side effects against shared/prod systems before verifying scope and permissions.

## 20. Self-check exercises

**Question 1.** Does passing `mvn -Dit.stage=ci verify` automatically make `System.getenv("IT_STAGE") == "ci"`?

**Answer:** No. You need mapping in Failsafe `environmentVariables` or another OS env channel. In the demo POM, that mapping is present.

**Question 2.** Do `systemPropertyVariables` and `environmentVariables` feed the same target API?

**Answer:** No. One supplies Java system properties, and the other supplies OS environment variables to the forked test process.

**Question 3.** Is a unit test named `AppConfigTest` run by Failsafe alongside `AppConfigIT` by default?

**Answer:** Normally no. Surefire selects unit tests; Failsafe selects IT naming patterns. This can change if `includes/excludes` are customized.

**Question 4.** Why use `mvn verify` instead of only `mvn integration-test`?

**Answer:** `verify` proceeds through cleanup and `failsafe:verify`, where test failures are inspected to decide whether to fail the build.

**Question 5.** CI has `IT_STAGE=ci`, yet the test sees `local`—why?

**Answer:** Failsafe `environmentVariables` can overwrite the inherited env with Maven property `it.stage=local`. Adjust the mapping or override the property explicitly.

**Question 6.** Is `forkCount=0` appropriate if you want to inject a new OS env var only into the test JVM?

**Answer:** No. A forked process is needed to build a separate environment; use `forkCount > 0`.

**Question 7.** Does `-DskipITs` prove the integration suite passed?

**Answer:** No. It skips ITs; status must be reported as `SKIPPED`/`NOT_RUN`, never `PASS`.

**Question 8.** Should a test DB password be committed into `<properties>` if it is only staging?

**Answer:** No. Use secret management with least privilege and keep it out of logs/reports.

**Question 9.** Failsafe ran yet zero tests executed—what should you inspect first?

**Answer:** Naming conventions/`includes`, plugin executions, active profiles, skip flags, reports, and compiled test classes.

**Question 10.** Is an integration test that only verifies `IT_STAGE` and the passed URL enough to test a live database?

**Answer:** No. That is a config-wiring smoke test; to test a database, actually connect, manipulate/assert data, and clean up in a test environment.

**Question 11.** When `AppConfig.summary()` prints a URL, should it print a raw JDBC URL containing username/password?

**Answer:** No. Never log secrets; separate/redact sensitive information.

**Question 12.** If source and POM are unchanged yet CI uses a different profile, can IT results change?

**Answer:** Yes. Profiles/env/CLI properties and external services are part of the inputs to integration testing.

## 21. CI implementation checklist

1. Clearly designate **Surefire for unit** and **Failsafe for integration**, without relying on `@Test` alone.
2. Pin tested Maven Compiler/Surefire/Failsafe/JUnit versions.
3. Bind both `integration-test` and `verify` for Failsafe.
4. Use `mvn clean verify` as the IT quality gate.
5. Follow the proper test naming pattern, such as `AppConfigIT`.
6. Distinguish Maven properties, Java system properties, and OS environment variables.
7. Pass `System.getProperty` values via `systemPropertyVariables`/appropriate JVM args.
8. Pass `System.getenv` values via OS env or Failsafe `environmentVariables`.
9. Keep `forkCount > 0` when a dedicated environment is needed inside the test JVM.
10. Understand precedence when CLI `-D` flags and profiles are combined.
11. Prevent the POM from unintentionally overwriting CI env vars.
12. Never hardcode credentials or pass secrets via CLI/diagnostics.
13. Use per-job backends/schemas/namespaces with restricted permissions.
14. Implement startup, readiness, teardown, and fallback cleanup for external services.
15. Use timeouts with explicit units and avoid blind retries on side-effecting operations.
16. Verify reports, actual executed test counts, and `SKIPPED` status.
17. Do not bypass failures with `skipITs` or `testFailureIgnore` in release gates.
18. Inspect multi-module inheritance and active profiles.
19. Avoid tests mutating shared system properties/env vars in reusable forks.
20. Run configuration smoke tests before heavy backend suites.
21. Enforce endpoint allow-lists and block tests from hitting production.
22. Include non-sensitive configuration needed for reproducibility in release reports, never secrets.

## Official references

- [Apache Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Apache Maven Failsafe Plugin — integration-test goal parameters](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Apache Maven Failsafe Plugin — verify goal parameters](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Apache Maven Failsafe Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Failsafe Plugin — System Properties](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/system-properties.html)
- [Apache Maven Failsafe Plugin — Fork Options and Parallel Execution](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/fork-options-and-parallel-execution.html)
- [Apache Maven Surefire Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [JUnit 5 — User Guide](https://docs.junit.org/5.11.4/user-guide/)
