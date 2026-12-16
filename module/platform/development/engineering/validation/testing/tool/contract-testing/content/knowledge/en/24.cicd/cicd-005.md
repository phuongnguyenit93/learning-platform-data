# Passing Configuration and System Properties to the Right Test JVM

## 1. Purpose and context

A Java/Spring project often involves multiple Java processes within a single build. Maven runs in one JVM and then Surefire may spawn a separate JVM to execute JUnit. Gradle runs a daemon and then creates test worker JVMs for the `Test` task. Therefore, a property present in the build process is not guaranteed to exist inside the JVM executing the contract tests.

This is a common root cause of errors:

- Tests call `System.getProperty` and receive `null` even though CI passed `-D` on the build command.
- Spring tests pick up the wrong profile or provider URL.
- Pact provider verification cannot find the Broker URL or credentials.
- Tests pass locally but fail in CI because environment variables do not reach the test worker.
- Heap size, timezone, or JVM options are applied to the Maven/Gradle daemon instead of the test process.

**Passing configuration to the right test JVM** means identifying which process runs the tests, distinguishing Java system properties from OS environment variables and Spring Environment, and configuring the test process directly. This is critical for contract testing because consumer/provider tests require consistent URLs, profiles, fixture data, Broker info, and verification modes.

This lesson belongs to the **CI/CD** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module practices automating contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, version management, data isolation, and CI/CD integration. This lesson focuses on Maven Surefire/Failsafe, Gradle Test, JVM forking, Spring configuration, and verifying that properties reached the exact process.

After this lesson, you will be able to:

1. Distinguish the Maven/Gradle JVM from the JVM running JUnit.
2. Distinguish system properties, environment variables, and Spring Environment properties.
3. Configure Maven Surefire/Failsafe to forward properties to the test JVM.
4. Configure Gradle `Test` to pass system properties, JVM arguments, and environment variables to workers.
5. Choose the right mechanism for Spring profiles, provider URLs, Pact Broker, and JVM options.
6. Verify directly inside the test process that configuration was received.
7. Diagnose errors involving wrong scope, forking, profiles, CI secrets, and parallel tests.

## 2. Identifying the exact Java processes

~~~text
Terminal / CI runner
       |
       v
Maven JVM or Gradle daemon
       |
       | task/plugin configuration
       v
Test worker JVM (Surefire / Gradle Test)
       |
       v
JUnit + Spring TestContext + Pact verifier
~~~

With Maven Surefire, tests typically run in a forked JVM depending on `forkCount`. With Gradle, the `Test` task runs in one or more worker JVMs separate from the Gradle daemon. Each process has its own system properties, JVM arguments, and classpath.

**A system property belongs to a specific JVM.** If you run:

~~~bash
mvn -Dcontract.provider.base-url=http://localhost:8080 test
~~~

Maven receives the property in the build process. To guarantee the test JVM receives the same value, forward it through Surefire/Failsafe configuration. Similarly, a Gradle property or daemon system property must not be assumed to appear automatically in the `Test` worker.

| Process/configuration | Example | Used for |
| --- | --- | --- |
| Maven JVM | `MAVEN_OPTS`, JVM of the `mvn` command | Running Maven and plugins. |
| Surefire/Failsafe JVM | `systemPropertyVariables`, `argLine`, `forkCount` | Running unit/integration tests. |
| Gradle daemon | `org.gradle.jvmargs`, `GRADLE_OPTS` | Running Gradle build logic. |
| Gradle Test worker | `Test.systemProperty`, `Test.jvmArgs`, `Test.environment` | Running JUnit inside the `Test` task. |
| OS environment | `CONTRACT_BROKER_TOKEN` | Supplying environment config and secrets to child processes. |
| Spring Environment | application properties, `@DynamicPropertySource` | Configuring Spring beans and test context. |

Do not mistake a property appearing in the build log for the test JVM having received it.

## 3. Three types of configuration in Java/Spring

### Java system properties

System properties are key/value pairs attached to a JVM:

~~~java
String baseUrl =
    System.getProperty("contract.provider.base-url");
~~~

They can be set via a JVM flag:

~~~text
-Dcontract.provider.base-url=http://localhost:8080
~~~

Or via API inside the same JVM:

~~~java
System.setProperty("contract.provider.base-url", "http://localhost:8080");
~~~

`System.setProperty` modifies only the current process. It does not send values back up to the Maven/Gradle parent or across to another test worker JVM.

### Environment variables

Environment variables belong to the process environment:

~~~java
String token = System.getenv("CONTRACT_BROKER_TOKEN");
~~~

They are passed from parent to child processes when spawning according to the configured environment. Do not read them with `System.getProperty` and do not set them with `-D`.

### Spring Environment

Spring Boot merges multiple property sources such as `application.properties`, YAML, system properties, environment variables, command-line arguments, and test property sources. Example:

~~~java
@Value("${contract.provider.base-url}")
String providerBaseUrl;
~~~

Or:

~~~java
@Autowired
Environment environment;

String providerBaseUrl =
    environment.getProperty("contract.provider.base-url");
~~~

Spring Environment can read values from system properties or environment variables per Spring Boot's property resolution rules. However, **a property appearing in Spring Environment does not mean it is a system property**. If code calls `System.getProperty`, ensure the JVM itself actually received that property.

| Access method | Source read | Example |
| --- | --- | --- |
| `System.getProperty` | JVM system properties | `contract.provider.base-url` |
| `System.getenv` | OS environment | `CONTRACT_BROKER_TOKEN` |
| `Environment.getProperty` | Spring property sources | `contract.provider.base-url` |
| `@Value` | Spring property sources | `spring.profiles.active` |

## 4. Classifying configuration before passing it

| Configuration | Appropriate type | Example |
| --- | --- | --- |
| Spring profile | Spring property or system property | `spring.profiles.active=contract-test` |
| Provider base URL | Spring property/system property | `contract.provider.base-url` |
| Pact Broker URL | Spring property/system property | `contract.broker.url` |
| Broker token/password | Secret via environment or secret provider | `CONTRACT_BROKER_TOKEN` |
| Heap size | JVM argument | `-Xmx1g` |
| GC option | JVM argument | `-XX:+UseG1GC` |
| Default Java timezone | JVM argument or Clock config | `-Duser.timezone=UTC` |
| Test feature toggle | Spring property or system property | `contract.verify-metadata=true` |

**Use `systemPropertyVariables`/`Test.systemProperty` for properties that tests read via `System.getProperty`. Use JVM arguments for JVM options. Use environment variables/secret stores for credentials.** Spring property sources are ideal when applications read settings via Spring Environment.

## 5. Maven Surefire: passing system properties to the test JVM

Maven Surefire runs unit tests. When tests are forked, configuration in the Maven JVM must be explicitly forwarded to the JVM running JUnit.

### Configuration in `pom.xml`

~~~xml
<properties>
    <contract.provider.base-url>http://localhost:8080</contract.provider.base-url>
    <contract.broker.url>https://pact-broker.example.test</contract.broker.url>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
            <configuration>
                <forkCount>1</forkCount>
                <reuseForks>true</reuseForks>
                <systemPropertyVariables>
                    <spring.profiles.active>contract-test</spring.profiles.active>
                    <contract.provider.base-url>${contract.provider.base-url}</contract.provider.base-url>
                    <contract.broker.url>${contract.broker.url}</contract.broker.url>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The example pins a specific Surefire version for deterministic build behavior; projects should pick a version compatible with their Maven/JDK versions. `systemPropertyVariables` passes values as system properties to the test process per plugin configuration.

### Overriding values from CI

~~~bash
mvn \
  -Dcontract.provider.base-url=http://inventory.test:8080 \
  -Dcontract.broker.url=https://pact-broker.example.test \
  test
~~~

Maven uses user properties from the command line to interpolate values in plugin configuration; Surefire then passes them to the test JVM via `systemPropertyVariables`. This makes the property path explicit and avoids relying on whether a system property on the Maven JVM is automatically inherited by forked JVMs.

### Verifying Surefire configuration

In build logs, check separately:

- Does the configured plugin have the right artifact/version?
- Do tests run in a forked JVM?
- Does `systemPropertyVariables` use the right keys?
- Do tests actually read the expected values?

Do not only check whether the Maven command contains `-D`. That proves Maven received the argument, not that the JUnit process received the property.

## 6. Maven Failsafe: configuration for integration tests

Failsafe typically runs integration tests across `integration-test` and `verify`. If contract provider verification sits in the integration-test suite, pass configuration to **Failsafe**; Surefire configuration does not automatically apply to another plugin.

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <systemPropertyVariables>
            <spring.profiles.active>contract-test</spring.profiles.active>
            <contract.provider.base-url>${contract.provider.base-url}</contract.provider.base-url>
            <contract.broker.url>${contract.broker.url}</contract.broker.url>
        </systemPropertyVariables>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Run:

~~~bash
mvn \
  -Dcontract.provider.base-url=http://inventory.test:8080 \
  -Dcontract.broker.url=https://pact-broker.example.test \
  verify
~~~

The `verify` phase aggregates integration test results and fails the build under Failsafe's workflow if tests fail. Calling only `integration-test` without `verify` can cause the pipeline to skip the result verification step.

| Plugin | Typical test group | Where configuration goes |
| --- | --- | --- |
| `maven-surefire-plugin` | Unit tests | Surefire `<configuration>` |
| `maven-failsafe-plugin` | Integration tests | Failsafe `<configuration>` |

If contract tests run in both groups, share configuration via Maven properties or parent plugin configuration appropriately, while still verifying each plugin actually receives the properties.

## 7. Maven JVM arguments vs test system properties

Surefire can use `argLine` to add JVM arguments for the forked test process:

~~~xml
<configuration>
    <argLine>-Xmx1g -Duser.timezone=UTC</argLine>
    <systemPropertyVariables>
        <contract.provider.base-url>${contract.provider.base-url}</contract.provider.base-url>
    </systemPropertyVariables>
</configuration>
~~~

- `-Xmx1g` configures the heap of the test JVM.
- `-Duser.timezone=UTC` sets the timezone system property for the test JVM.
- `systemPropertyVariables` passes explicitly named application/test properties.

**`argLine` only takes effect with a forked JVM.** When `forkCount=0` is configured, tests run inside the Maven JVM and `argLine` does not start a child JVM to apply to. In projects using JaCoCo or other agents, `argLine` may already be populated by another plugin; overwriting the entire value can strip the javaagent. Combine agent configuration per the plugin's documentation rather than blindly replacing it.

When `forkCount=0`, tests run inside the same JVM as Maven. System properties of the Maven process can be read directly by tests, but tests also share global state with plugin/build processes. You cannot rely on `argLine` to configure a forked process because there is no fork. Choose this mode deliberately and understand its isolation consequences.

## 8. Gradle `Test`: passing system properties to the worker JVM

Gradle `Test` creates a test worker process. Configuring the `Test` task directly is the explicit way to pass system properties to that JVM.

### Kotlin DSL in `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    systemProperty(
        "spring.profiles.active",
        "contract-test"
    )
    systemProperty(
        "contract.provider.base-url",
        providers.gradleProperty("contractProviderBaseUrl")
            .orElse("http://localhost:8080")
            .get()
    )
    systemProperty(
        "contract.broker.url",
        providers.gradleProperty("contractBrokerUrl")
            .orElse("https://pact-broker.example.test")
            .get()
    )
}
~~~

Run:

~~~bash
./gradlew test \
  -PcontractProviderBaseUrl=http://inventory.test:8080 \
  -PcontractBrokerUrl=https://pact-broker.example.test
~~~

Here:

- `-P` creates Gradle project properties.
- `providers.gradleProperty` reads those project properties in build logic.
- `Test.systemProperty` places the values into the JVM running tests.

~~~text
Gradle command -P...
       |
       v
Gradle project property
       |
       v
Test task systemProperty(...)
       |
       v
JUnit worker JVM: System.getProperty(...)
~~~

Do not confuse `-P` with `-D`: `-P` is a Gradle project property; `-D` sets a system property on the JVM receiving the argument. Passing values via project properties and mapping them into `Test.systemProperty` avoids confusing daemon settings with worker settings.

## 9. Gradle JVM arguments and `Test` worker environment

~~~kotlin
tasks.withType<Test>().configureEach {
    maxHeapSize = "1g"
    jvmArgs("-Duser.timezone=UTC")
}
~~~

- `maxHeapSize` configures the heap for the test worker.
- `jvmArgs` appends JVM arguments for the worker.
- `systemProperty` passes key/value pairs for tests to read via `System.getProperty`.

If tests need an environment variable:

~~~kotlin
tasks.withType<Test>().configureEach {
    environment("CONTRACT_TEST_MODE", "true")
}
~~~

Gradle workers typically inherit the parent process environment; configuring `environment` on the task allows setting or overriding specific values for the worker. Do not use `environment(...)` instead of `systemProperty(...)` if code calls `System.getProperty`.

### Gradle daemon options are not automatically test worker options

~~~properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
~~~

`org.gradle.jvmargs` configures the Gradle daemon JVM. It is not the appropriate place for every option needed by the JUnit worker. Place heap/arguments on the `Test` task when targeting the JVM running tests.

Similarly, `GRADLE_OPTS` primarily affects the Gradle launcher/daemon process depending on startup. Do not rely on it as a mechanism to forward properties to every test worker.

## 10. Configuring a dedicated task for contract tests

Not every unit test needs a Broker URL, provider base URL, or test profile. You can declare a dedicated task:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.register<Test>("contractTest") {
    description = "Runs contract verification tests"
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath
    useJUnitPlatform {
        includeTags("contract")
    }

    systemProperty("spring.profiles.active", "contract-test")
    systemProperty(
        "contract.provider.base-url",
        providers.gradleProperty("contractProviderBaseUrl")
            .orElse("http://localhost:8080")
            .get()
    )
}
~~~

The example assumes the project uses default `sourceSets` and JUnit tags. If `contractTest` shares outputs with the `test` task, beware that test classes may run twice; configure a separate source set or exclude tags in the unit test task if needed. The goal is isolating configuration scope without accidentally running tests twice.

## 11. Spring profiles and Spring test properties

There are multiple ways to configure `Spring TestContext`. Choose the one matching the required scope.

### Profile for the entire test JVM

Maven:

~~~xml
<systemPropertyVariables>
    <spring.profiles.active>contract-test</spring.profiles.active>
</systemPropertyVariables>
~~~

Gradle:

~~~kotlin
tasks.withType<Test>().configureEach {
    systemProperty("spring.profiles.active", "contract-test")
}
~~~

This sets the property on the JVM running tests, and Spring Boot can use it to select the profile.

### Properties specific to a test class

~~~java
@SpringBootTest(properties = {
    "contract.provider.base-url=http://localhost:8080"
})
class InventoryContractTest {
}
~~~

Or:

~~~java
@TestPropertySource(properties = {
    "contract.provider.base-url=http://localhost:8080"
})
class InventoryContractTest {
}
~~~

These approaches add properties to the `Spring TestContext`. They **do not automatically set `System.getProperty("contract.provider.base-url")`**.

### `@DynamicPropertySource` for dynamic test context values

~~~java
@SpringBootTest
class InventoryContractTest {

    @DynamicPropertySource
    static void contractProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "contract.provider.base-url",
            () -> "http://localhost:8080"
        );
    }
}
~~~

`DynamicPropertySource` is useful when a URL comes from Testcontainers or a server started inside the test. The value is added to the context's Spring Environment; it is not a global command passing a system property to the JVM.

**Selection rule:** if a library or piece of code reads a system property, configure the Maven/Gradle worker. If a Spring bean reads Spring Environment, use an appropriate property source. If the URL is only known after a container starts, use a dynamic property source for the Spring context.

## 12. Example reading configuration in a contract test

~~~java
@Configuration
public class ContractTestConfiguration {

    @Bean
    ContractEndpoints contractEndpoints(Environment environment) {
        String providerUrl = environment.getRequiredProperty(
            "contract.provider.base-url");
        String brokerUrl = environment.getRequiredProperty(
            "contract.broker.url");

        return new ContractEndpoints(providerUrl, brokerUrl);
    }
}
~~~

If a Pact library is configured via system properties, pass properties matching the exact API/property names of the Pact JVM version in use. The names `contract.provider.base-url` and `contract.broker.url` in this lesson are **application-defined properties**, not claimed to be standard Pact configuration keys.

Example test checking both scopes:

~~~java
@SpringBootTest
class ContractConfigurationTest {

    @Autowired
    Environment environment;

    @Test
    void systemPropertyReachedTestJvm() {
        assertEquals(
            "http://localhost:8080",
            System.getProperty("contract.provider.base-url")
        );
    }

    @Test
    void springEnvironmentHasProviderUrl() {
        assertEquals(
            "http://localhost:8080",
            environment.getProperty("contract.provider.base-url")
        );
    }
}
~~~

The first test checks the JVM system property. The second checks Spring Environment. Both assertions may pass yet come from different sources; when debugging, know which source the code reads.

## 13. Passing Broker config and secrets securely

Provider verification may need:

- Pact Broker URL.
- Username/password or token.
- Provider version and branch.
- Provider base URL or test target.
- Timeouts and verification result publish mode.

URLs and profiles are usually non-sensitive; tokens/passwords are sensitive data. Supply secrets through the CI secret store and environment variables:

~~~text
CONTRACT_BROKER_URL=https://pact-broker.example.test
CONTRACT_BROKER_TOKEN=<supplied by CI secret store>
~~~

In Java:

~~~java
String brokerToken =
    System.getenv("CONTRACT_BROKER_TOKEN");
if (brokerToken == null || brokerToken.isBlank()) {
    throw new IllegalStateException(
        "Missing CONTRACT_BROKER_TOKEN");
}
~~~

If a library requires a system property, you can read the secret from the environment and pass it into client configuration during test setup; no need to print the token or pass it on the command line.

**Avoid placing secrets in `-D` on the command line, `argLine`, or build logs.** Process arguments can show up in process listings, build logs, or diagnostic output. Never dump all system properties/environment variables into CI logs.

### Maven passing secrets via environment

Maven Surefire/Failsafe supports `environmentVariables` if variables need to be set/overridden for the test process. Example:

~~~xml
<configuration>
    <environmentVariables>
        <CONTRACT_TEST_MODE>true</CONTRACT_TEST_MODE>
    </environmentVariables>
</configuration>
~~~

Secrets are injected by CI into Maven's environment and passed down to the child test process environment. If explicit declaration in the plugin is needed, use `environmentVariables` syntax supported by the plugin version. Never write literal secrets into `pom.xml`.

### Gradle passing environment

~~~kotlin
tasks.withType<Test>().configureEach {
    environment("CONTRACT_TEST_MODE", "true")
}
~~~

For secrets supplied by CI, the test worker can inherit the environment; if variable names must be mapped, configure `environment` on the task. Never store tokens in a `gradle.properties` committed to the repository.

## 14. `MAVEN_OPTS`, `JAVA_TOOL_OPTIONS`, and commonly confused variables

| Configuration | Primary process affected | Should it configure the test JVM? |
| --- | --- | --- |
| `MAVEN_OPTS` | JVM running Maven | Not the clearest mechanism for a forked test JVM. |
| Surefire `systemPropertyVariables` | Surefire test JVM | Yes, for system properties. |
| Surefire `argLine` | Forked Surefire JVM | Yes, for JVM arguments. |
| `GRADLE_OPTS` | Gradle launcher/daemon per startup | Does not replace `Test` task configuration. |
| `org.gradle.jvmargs` | Gradle daemon | Does not replace `Test` worker options. |
| Gradle `Test.systemProperty` | Gradle test worker JVM | Yes, for system properties. |
| Gradle `Test.jvmArgs` | Gradle test worker JVM | Yes, for JVM arguments. |
| `JAVA_TOOL_OPTIONS` | Any JVM started with this variable | Broad scope; should not configure a single test task. |

`JAVA_TOOL_OPTIONS` is read automatically by JVMs at startup, so a property may sometimes appear in both Maven and test workers. However, its broad and implicit scope makes it prone to environment discrepancies. Use it only when the organization has clear governance reasons; for a specific test task, configuring Surefire/Gradle directly is easier to review.

## 15. Forking, reuse, and parallel tests

### Maven `forkCount` and `reuseForks`

- **`forkCount`** specifies how many forked test JVMs can run in parallel.
- **`reuseForks=true`** allows one forked JVM to execute multiple test classes.
- **`reuseForks=false`** creates a fresh fork per Surefire's class/test execution strategy.

When reusing forks, `System.setProperty` in one test can affect subsequent tests in the same JVM. Avoid global mutation as a per-test configuration mechanism. Initial configuration should come via the plugin; if one test needs its own Spring property, use test context property sources or context isolation.

### Gradle `maxParallelForks` and `forkEvery`

- **`maxParallelForks`** allows multiple test worker JVMs to run concurrently.
- **`forkEvery`** limits how many test classes a worker processes before being replaced.

Task system properties are passed to workers per task configuration. However, static state or `System.setProperty` inside tests can still leak between classes sharing a worker. Parallel tests can also collide on database fixtures even when JVMs are separate.

### Do not mutate global properties inside individual tests

~~~java
@BeforeEach
void setGlobalProperty() {
    System.setProperty("contract.mode", "consumer");
}
~~~

This creates shared mutable state. If tests run in parallel or one test fails to restore the value, another test may read the wrong value. Prefer configuring the worker before tests run, or using Spring TestContext dependency/configuration scopes.

## 16. Verifying which JVM is running tests

When configuration does not arrive, add a temporary diagnostic test or configuration assertion in the suite:

~~~java
import java.lang.management.ManagementFactory;
import org.junit.jupiter.api.Test;

class TestJvmDiagnostics {

    @Test
    void showTestProcessConfiguration() {
        System.out.println("java.home=" + System.getProperty("java.home"));
        System.out.println("user.dir=" + System.getProperty("user.dir"));
        System.out.println(
            "process=" + ManagementFactory.getRuntimeMXBean().getName()
        );
        System.out.println(
            "providerUrl=" +
            System.getProperty("contract.provider.base-url")
        );
        System.out.println(
            "profile=" + System.getProperty("spring.profiles.active")
        );
    }
}
~~~

Print only non-sensitive properties. Never print tokens, passwords, the entire environment, or all system properties. Process identifiers can distinguish the test worker from the Maven/Gradle process when diagnostics are visible for both.

### Fail-fast assertions are more useful than long logs

~~~java
@Test
void requiredContractConfigurationExists() {
    assertNotNull(
        System.getProperty("contract.provider.base-url"),
        "Provider URL must be configured in the test JVM"
    );
}
~~~

If a property is mandatory, fail early with a clear message. Avoid letting tests proceed to network calls only to report `connection refused` when the real root cause is a `null` URL or wrong profile.

## 17. Diagnosing by symptom

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| `System.getProperty` returns `null` | Property set only on build JVM | Surefire `systemPropertyVariables` or Gradle `Test.systemProperty`. |
| Spring Environment has value yet `System.getProperty` is `null` | Value comes from `application.yml` or test property source | Determine whether code needs a Spring property or a JVM property. |
| Maven `test` sees property, Failsafe does not | Configured only Surefire | Add matching configuration to Failsafe. |
| Gradle `test` sees it, `contractTest` does not | Configured only one `Test` task | Use `withType<Test>().configureEach` or configure the dedicated task. |
| Wrong Spring profile | Property set too late or context already initialized | Pass before test JVM/context starts. |
| URL right locally, wrong in CI | Hardcoded default or unmapped CI property | Check `-D`/`-P` and task/plugin config. |
| Broker authentication fails | Secret missing in test process | Check worker environment without printing tokens. |
| JVM heap unchanged | Set `MAVEN_OPTS`/`GRADLE_OPTS` while tests fork | Use `argLine` or `Test.maxHeapSize`/`jvmArgs`. |
| Order-dependent tests | `System.setProperty` or static state mutated | Configure before suite, avoid global mutation. |
| Only some workers miss properties | Inconsistent task/worker config or CI override | Inspect all `Test` tasks and fork configuration. |
| Tests unexpectedly run inside Maven JVM | `forkCount=0` | Confirm fork settings and plugin scope. |

### Short debugging procedure

1. Determine whether tests run via Surefire, Failsafe, or Gradle `Test`.
2. Determine whether forking is enabled and which test JVM executes.
3. Identify whether code reads `System.getProperty`, `System.getenv`, or Spring Environment.
4. Pass the value through the exact plugin/task mechanism.
5. Add a fail-fast assertion inside the test process.
6. Verify profile, URL, and JVM options without logging secrets.
7. Re-run the exact task/phase containing contract tests.

## 18. Complete example: provider verification in CI

Suppose `inventory-service` runs Pact provider verification. The test requires:

- Spring profile `contract-test`.
- Provider endpoint at a CI-provided URL.
- Pact Broker URL.
- Broker token from secret store.
- UTC timezone for the test JVM.

### Maven

In `pom.xml`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <systemPropertyVariables>
            <spring.profiles.active>contract-test</spring.profiles.active>
            <contract.provider.base-url>${contract.provider.base-url}</contract.provider.base-url>
            <contract.broker.url>${contract.broker.url}</contract.broker.url>
        </systemPropertyVariables>
        <argLine>-Duser.timezone=UTC</argLine>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

CI runs:

~~~bash
mvn \
  -Dcontract.provider.base-url=http://inventory.test:8080 \
  -Dcontract.broker.url=https://pact-broker.example.test \
  verify
~~~

CI injects `CONTRACT_BROKER_TOKEN` into the environment. Test code reads the token via `System.getenv`; non-sensitive URLs are passed via `systemPropertyVariables`.

### Gradle Kotlin DSL

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    systemProperty("spring.profiles.active", "contract-test")
    systemProperty(
        "contract.provider.base-url",
        providers.gradleProperty("contractProviderBaseUrl")
            .orElse("http://localhost:8080")
            .get()
    )
    systemProperty(
        "contract.broker.url",
        providers.gradleProperty("contractBrokerUrl")
            .orElse("https://pact-broker.example.test")
            .get()
    )
    jvmArgs("-Duser.timezone=UTC")
}
~~~

CI runs:

~~~bash
./gradlew contractTest \
  -PcontractProviderBaseUrl=http://inventory.test:8080 \
  -PcontractBrokerUrl=https://pact-broker.example.test
~~~

CI injects `CONTRACT_BROKER_TOKEN` into the Gradle process environment; the worker inherits it or is configured to receive it. Tests check the URL via `System.getProperty` and the token via `System.getenv`.

**These two examples illustrate the configuration delivery path, not specific Pact JVM authentication configuration.** Provider name, selectors, provider version, branch, and how verification results are published must still be configured according to the Pact JVM/Broker versions the project uses.

## 19. CI configuration must not depend on developer machines

A reliable pipeline must explicitly declare:

- JDK version.
- Maven/Gradle version.
- Surefire/Failsafe or Gradle `Test` configuration.
- Spring profile.
- Provider base URL/test target.
- Pact Broker URL.
- Consumer/provider version and branch.
- Secret references.
- JVM heap/timezone if needed.

Do not rely on `~/.m2/settings.xml`, `~/.gradle/gradle.properties`, or developer machine environment variables absent in CI. Default values should only serve safe local testing; CI should supply explicit settings and fail fast if missing.

~~~text
contract.provider.base-url  -> system property
contract.broker.url          -> system property
CONTRACT_BROKER_TOKEN        -> environment secret
spring.profiles.active       -> system property / Spring property
user.timezone                -> JVM argument (-D)
heap                         -> JVM argument (-Xmx)
~~~

Custom property names should stay consistent across Maven, Gradle, Spring, and test code. Avoid having one task use `contract.providerUrl` while tests read `contract.provider.base-url`.

## 20. Hands-on exercise

A contract provider test contains:

~~~java
String providerUrl =
    System.getProperty("contract.provider.base-url");
String brokerToken =
    System.getenv("CONTRACT_BROKER_TOKEN");
~~~

CI runs:

~~~bash
mvn \
  -Dcontract.provider.base-url=http://inventory.test:8080 \
  -DCONTRACT_BROKER_TOKEN=secret-value \
  test
~~~

Yet the test receives the right `providerUrl` and `null` for `brokerToken`.

### Task A — explain

`CONTRACT_BROKER_TOKEN` was passed as a system property, whereas the code reads an environment variable. These are two different namespaces.

### Task B — fix configuration

Place the token into the CI secret environment, such as environment variable `CONTRACT_BROKER_TOKEN`. Do not put secrets on the `-D` command line. Keep the provider URL as a system property and forward it to the Surefire test JVM via `systemPropertyVariables`.

### Task C — Spring context

A test uses `@DynamicPropertySource` to set the provider URL, yet code calling `System.getProperty` still receives `null`. Explain why: `DynamicPropertySource` places the value into Spring Environment, without automatically mutating JVM system properties.

### Task D — Gradle

A test worker fails to receive a property even though the command includes `-Dcontract.provider.base-url`. Switch to `-PcontractProviderBaseUrl` and map it via `Test.systemProperty`.

### Self-check questions

1. Do the Maven JVM and Surefire forked JVM share the same system properties by default?
2. Why should `systemPropertyVariables` be configured on both Surefire and Failsafe accordingly?
3. Which JVM does Gradle's `org.gradle.jvmargs` configure?
4. How do `System.getenv` and `System.getProperty` differ?
5. Does `@DynamicPropertySource` automatically set a system property?
6. Why should Broker tokens not be passed via `-D` on the CI command line?

**Answers:** (1) Do not assume so; configure forked JVMs explicitly. (2) Each plugin has its own test process/configuration. (3) The Gradle daemon. (4) One reads the process environment, while the other reads JVM system properties. (5) No, it adds a Spring TestContext property source. (6) They can leak through process arguments and logs.

## 21. Checklist before running contract tests in CI

- [ ] Know whether tests run via Surefire, Failsafe, or Gradle `Test`.
- [ ] Know whether tests fork a separate JVM or run inside the build JVM.
- [ ] Classified each setting as system property, environment variable, Spring property, or JVM argument.
- [ ] Maven Surefire has `systemPropertyVariables` with exact keys.
- [ ] Maven Failsafe has matching configuration if running integration tests.
- [ ] Gradle `Test` tasks have `systemProperty`/`environment`/`jvmArgs` in the right scope.
- [ ] Maven/Gradle daemon options are not confused with test worker options.
- [ ] Spring profile is passed before the context initializes.
- [ ] `DynamicPropertySource` is used only for Spring Environment needing dynamic values.
- [ ] Provider URL and Broker URL reach the exact test JVM.
- [ ] Secrets are supplied by CI via secret/environment mechanisms and are never logged.
- [ ] Heap/timezone/JVM agents are set on the exact forked process.
- [ ] Overriding `argLine` does not strip JaCoCo or other agents.
- [ ] Tests have fail-fast assertions for mandatory properties.
- [ ] Tests do not mutate global `System` properties across tests.
- [ ] Configuration is consistent between local and CI.
- [ ] Provider version/branch and Broker verification settings are attached to the exact build.
- [ ] Test logs display only safe properties, never printing credentials.

## 22. Summary

**Properties only affect tests when they reach the exact process and exact namespace that the code reads.** The Maven/Gradle build process, forked test JVM, OS environment, and Spring Environment are distinct scopes. Passing a value to the build tool does not guarantee the JUnit worker receives it.

~~~text
CI inputs / local command
        |
        v
Maven properties or Gradle project properties
        |
        v
Surefire/Failsafe systemPropertyVariables
or Gradle Test.systemProperty
        |
        v
Exact JVM running JUnit/contract verification
        |
        +--> System.getProperty(...)
        +--> Spring Environment

CI secret environment
        |
        v
Test process environment
        |
        v
System.getenv(...)
~~~

Three principles to remember:

1. **Configure the exact process:** use Surefire/Failsafe or Gradle `Test` to deliver properties to the test JVM; do not confuse with the Maven/Gradle daemon.
2. **Configure the exact namespace:** system properties, environment variables, and Spring property sources are read differently.
3. **Verify inside the test:** use fail-fast assertions for required URLs/profiles and never let secrets appear in logs.

When the configuration delivery path is managed explicitly, Java/Spring contract tests run consistently locally and in CI, reach the right provider/Broker, use the right profile, and generate verification evidence tied to the exact build version to be deployed.
