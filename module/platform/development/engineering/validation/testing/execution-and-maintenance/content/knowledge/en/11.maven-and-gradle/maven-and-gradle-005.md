# Isolating Test JVM Processes and Passing System Properties and JVM Arguments

Maven and Gradle orchestrate compilation, packaging, and test execution from a build process. However, test code can run either inside that same process or in a separate worker JVM spawned by the test plugin or task. This distinction determines which settings tests see, where JVM arguments apply, how resources are shared, and which parts of a pipeline failures can affect.

When passing configuration to tests, teams must identify the exact target process. A system property passed to the Maven JVM does not automatically mean every test worker receives the same value. Likewise, JVM arguments intended for the Gradle daemon do not configure the heap of the process running tests. Configuring the wrong layer can leave tests running with default values, using an unexpected JDK, or missing options such as heap size, encoding, or module access.

Within **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, isolating test processes and passing parameters at the right layer keeps test runs reproducible, limits blast radius between builds and tests, enables controlled concurrency, and records the exact JVM that executed the tests. This lesson focuses on Maven Surefire/Failsafe, Gradle Test workers, and verifying the actual JVM executing tests.

## 1. Distinguishing the Build Process and the Test Process

A process is a running program with its own memory, system properties, JVM options, threads, and resources. When Maven or Gradle runs tests, multiple JVMs may exist:

- **Build JVM:** runs Maven or Gradle, reads build configuration, executes tasks, and orchestrates plugins.
- **Test JVM/worker:** runs the test engine, test classes, and fixtures in an isolated JVM environment.
- **Dependent processes:** test applications, database containers, browser drivers, or services launched to support tests.

~~~mermaid
flowchart TD
    A["Terminal / CI job"] --> B["Maven or Gradle launcher"]
    B --> C["Build JVM / Gradle daemon"]
    C --> D{"Execution mode"}
    D -->|"Fork / worker"| E["Test JVM 1"]
    D -->|"Parallel"| F["Test JVM 2 ... N"]
    D -->|"In-process"| G["Tests inside Build JVM"]
    E --> H["Test engine and test classes"]
    F --> H
    G --> H
~~~

With Maven Surefire, the plugin can spawn forked JVMs to run unit tests. With Gradle, the `Test` task uses separate worker JVMs by default to run tests. When forking is disabled in Maven, tests run inside the Maven JVM. Do not infer the target process solely from running `mvn test` or `gradle test`; verify plugin/task configuration and runtime info from inside tests.

## 2. Why Isolate the Test JVM Process?

Isolating test processes provides operational benefits:

- **State isolation:** system properties, static fields, classloaders, and runtime changes in tests do not directly pollute the build JVM.
- **Failure containment:** a test that crashes the JVM or calls `System.exit` can terminate its worker without necessarily corrupting the build orchestrator process.
- **Resource tuning:** test workers have dedicated heap, stack, GC, and JVM options.
- **Concurrency control:** multiple workers can run simultaneously, each with its own process ID and memory space.
- **JDK selection:** test processes can use a toolchain suited to the test target.
- **Diagnostics:** Java version, `java.home`, PID, and selected JVM options can be recorded to identify the exact runtime.

JVM isolation does not automatically isolate external data. Workers can still share databases, accounts, directories, network ports, or endpoints. Process isolation must therefore be paired with data namespaces, dedicated accounts, distinct ports, and proper cleanup.

## 3. What Is a System Property?

A system property is a string key/value pair stored in the runtime environment of a JVM. Java code reads values with `System.getProperty` and can set values in the current JVM with `System.setProperty`.

~~~java
String environment = System.getProperty("test.env", "local");
String apiBaseUrl = System.getProperty("test.api.baseUrl");

if (apiBaseUrl == null || apiBaseUrl.isBlank()) {
    throw new IllegalStateException("Missing test.api.baseUrl");
}
~~~

A JVM can be started with system properties via the `-D` option:

~~~bash
java -Dtest.env=staging -Dtest.region=ap-southeast-1 -jar test-runner.jar
~~~

In this example, `test.env` and `test.region` are system properties of the test JVM. Default values in `System.getProperty(key, defaultValue)` should only be used for safe settings such as `local`; mandatory endpoints or accounts should be explicitly validated before tests begin.

A system property is scoped to a single JVM. If the Maven JVM launches a test worker JVM, `System.setProperty` inside Maven does not automatically change the worker's system properties. Values must be passed via plugin configuration, worker command lines, or another parameter-forwarding mechanism.

## 4. How Do JVM Arguments and System Properties Differ?

JVM arguments are options supplied when launching a JVM. Some options control memory, GC, assertions, or module access. The `-Dname=value` option is also a JVM startup option that simultaneously defines a system property.

| Category | Example | Effect |
|---|---|---|
| Heap | `-Xms256m`, `-Xmx1g` | Set initial heap and maximum heap limit |
| Stack | `-Xss1m` | Set thread stack limit |
| Garbage collector | `-XX:+UseG1GC` | Select or tune GC |
| Assertion | `-ea` | Enable Java assertions |
| Encoding | `-Dfile.encoding=UTF-8` | Set default encoding system property |
| Application | `-Dtest.env=staging` | Supply configuration to test code |
| Module access | `--add-opens=java.base/java.lang=ALL-UNNAMED` | Open packages for reflective access when truly needed |

Key distinctions to keep in mind:

- **System property:** configuration value read by tests or libraries via `System.getProperty`.
- **JVM argument:** setting required before JVM startup, such as heap, stack, GC, or module access.
- **Environment variable:** value that tools or applications are designed to read from the process environment.
- **Program argument:** value passed to `main(String[] args)` or the test runner command line.

Not every setting needs to be passed via `-D`. Choose the mechanism matching how the application reads configuration and record the value's source.

## 5. Parameter Passing Boundaries

A value can exist across multiple layers:

1. The shell or CI job has environment variables.
2. The Maven/Gradle launcher receives command-line arguments.
3. The Build JVM reads system properties or project properties.
4. The plugin/task creates the test worker.
5. The Test JVM receives JVM arguments, system properties, or environment variables.
6. Test code reads values from runtime.

~~~mermaid
flowchart TD
    A["CI variables / command line"] --> B["Build JVM"]
    B --> C["Maven plugin / Gradle Test task"]
    C --> D["Test worker JVM startup"]
    D --> E["System.getProperty / Runtime"]
    E --> F["Test code"]
~~~

When tests do not receive a value, inspect each boundary. A value present in the build JVM is not guaranteed to exist in the test JVM. Environment variables may be inherited by child processes, whereas a parent JVM's system properties are not automatically inherited as an independent copy.

A good operational rule is to define explicitly which layer owns each parameter and use an intentional forwarding mechanism. Do not rely on a personal machine having environment variables or global JVM options that CI lacks.

## 6. Maven Surefire: Running Tests in a Forked JVM

Maven Surefire is typically used to run unit tests in the `test` phase. When `forkCount` is greater than `0`, the plugin launches one or more separate JVMs for tests. Key parameters include:

- `forkCount`: maximum number of forked JVMs that can run in parallel.
- `reuseForks`: whether to reuse forked JVMs across multiple test classes.
- `argLine`: JVM arguments passed to the forked process.
- `systemPropertyVariables`: system properties passed to the test JVM.
- `workingDirectory`: working directory of the test process when custom configuration is needed.

Example Surefire configuration in `pom.xml`:

~~~xml
<properties>
    <maven-surefire-plugin.version>3.5.4</maven-surefire-plugin.version>
    <test.env>local</test.env>
    <test.api.baseUrl>http://127.0.0.1:8080</test.api.baseUrl>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven-surefire-plugin.version}</version>
            <configuration>
                <forkCount>1</forkCount>
                <reuseForks>true</reuseForks>
                <argLine>-Xms256m -Xmx1g -Dfile.encoding=UTF-8</argLine>
                <systemPropertyVariables>
                    <test.env>${test.env}</test.env>
                    <test.api.baseUrl>${test.api.baseUrl}</test.api.baseUrl>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The example pins the plugin version so configuration stays controlled in the repository. The version can be moved to a shared Maven property if the project already has a convention for managing plugin versions.

Running against staging:

~~~bash
mvn -Dtest.env=staging -Dtest.api.baseUrl=https://staging.example.test test
~~~

In the configuration above, Maven properties are mapped into `systemPropertyVariables` so the test JVM receives `test.env` and `test.api.baseUrl`. Some Surefire versions promote Maven user properties into test JVM system properties; this behavior depends on plugin version and configuration. Explicit mapping makes the parameter-passing contract clear to readers and avoids relying on uncontrolled defaults.

Do not pass real passwords or tokens via `-D` on the command line. Command-line parameters can appear in process lists, CI logs, or diagnostic reports.

## 7. Maven: Passing JVM Arguments with `argLine`

`argLine` is meant for JVM arguments of the forked process. This is the right place to configure heap, stack, assertions, GC, or module access for test workers.

~~~xml
<configuration>
    <forkCount>1</forkCount>
    <reuseForks>true</reuseForks>
    <argLine>-Xms256m -Xmx1536m -Xss1m -ea -Dfile.encoding=UTF-8</argLine>
</configuration>
~~~

In real `pom.xml` files, `argLine` values can be written on one line or formatted in XML as supported by the plugin. Verify the actual command line of the fork when investigating.

Some instrumentation libraries such as JaCoCo also need to inject a Java agent into `argLine`. If Surefire configuration overwrites the `argLine` generated by JaCoCo, the coverage agent may fail to load. Using Maven Surefire's late property evaluation, a common pattern is:

~~~xml
<properties>
    <argLine></argLine>
</properties>

<configuration>
    <argLine>@{argLine} -Xmx1g</argLine>
</configuration>
~~~

Only use `@{argLine}` when the project has another plugin or configuration updating that property. Inspect the effective POM and plugin logs to avoid dropping agent arguments or passing an unresolved placeholder.

`argLine` is not a substitute for all application configuration. For values like `test.env`, `tenant`, or `api.baseUrl`, prefer `systemPropertyVariables` to separate application settings from JVM tuning.

## 8. Maven: `forkCount`, `reuseForks`, and State Impact

`forkCount` and `reuseForks` directly govern the lifecycle of test JVMs:

| Setting | Behavior | Implications to Consider |
|---|---|---|
| `forkCount=0` | No forked JVM created; tests run inside the Maven JVM | `argLine` does not apply as fork config; test state can affect the build JVM |
| `forkCount=1, reuseForks=true` | One fork is reused across multiple test classes | Better speed, but static state and system properties can persist across classes |
| `forkCount=2, reuseForks=true` | Up to two forks run in parallel and are reused | Requires isolating data, ports, and accounts between forks |
| `reuseForks=false` | Spawns a fresh forked JVM per test class | Better process isolation at higher startup overhead |

`forkCount=0` is in-process mode. In this mode, changes to system properties, system state, or runtime settings inside tests can affect the Maven JVM and other plugins in the same process. This is generally a poor choice when tests can pollute the runtime or need dedicated JVM options.

`reuseForks=true` reuses workers to cut startup time. Consequently, tests must not assume every test class starts in a fresh JVM. If a test modifies system properties, locale, default timezone, or static singletons, it must restore state afterward.

Increasing `forkCount` can reduce duration while increasing CPU, RAM, and load on the environment. If each fork uses `-Xmx1g`, four forks yield a nominal max heap of roughly 4 GB, excluding the Maven JVM, native memory, metaspace, and dependent processes. Size concurrency to runner limits and test environment capacity.

## 9. Maven Surefire and Failsafe Have Separate Configurations

Surefire typically runs unit tests in the `test` phase. Failsafe typically runs integration tests via `integration-test` and `verify`. If a project uses both, configure JVM arguments and system properties for each plugin.

Failsafe example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <argLine>-Xmx2g -Dfile.encoding=UTF-8</argLine>
        <systemPropertyVariables>
            <test.env>${test.env}</test.env>
            <test.api.baseUrl>${test.api.baseUrl}</test.api.baseUrl>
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

Run integration tests through the lifecycle:

~~~bash
mvn -Dtest.env=staging -Dtest.api.baseUrl=https://staging.example.test verify
~~~

Do not assume settings configured in Surefire automatically apply to Failsafe. Keep both plugins aligned on required parameters or manage shared configuration using the project's standardized Maven mechanism.

## 10. Maven Properties, System Properties, and Environment Variables

These three value types are frequently confused:

| Type | How Passed | How Read |
|---|---|---|
| Maven user property | `mvn -Dtest.env=staging` | Maven interpolation in POM/plugins |
| Test JVM system property | Surefire `systemPropertyVariables` or JVM `-D` in `argLine` | `System.getProperty("test.env")` |
| Environment variable | `TEST_ENV=staging` in process environment | `System.getenv("TEST_ENV")` |

A Maven property can configure a plugin, yet whether the test JVM receives it as a system property depends on the Surefire/Failsafe version and configuration. When tests read `System.getProperty`, pass it explicitly via `systemPropertyVariables` or `argLine`.

Environment variables are typically inherited by child processes from the build process environment unless process configuration alters the environment. However, environment variables do not automatically become system properties. If test code calls `System.getProperty("test.env")`, `TEST_ENV` will not automatically appear under that key.

Do not use Maven's `-P` or Gradle's `-P` as though they were test JVM system properties. Those flags belong to the build tool's profile/project property mechanism; map them to the test process if test code needs to read them.

## 11. Gradle `Test` Task and Worker JVMs

Gradle runs tests via tasks of type `Test`. These tasks spawn separate worker JVMs to execute tests. Task configuration governs JVM arguments, system properties, environment variables, and worker count.

Common properties:

- `jvmArgs`: add JVM arguments for the test worker.
- `systemProperty`: set a system property for the test process.
- `environment`: add or override environment variables for the test process.
- `maxHeapSize`: set heap limit for the test worker.
- `maxParallelForks`: maximum number of worker JVMs running in parallel.
- `forkEvery`: number of test classes run before a worker restarts; `0` means no class-count restart threshold.
- `javaLauncher`: choose the Java launcher for the task when the project specifies a toolchain.

Gradle Kotlin DSL example:

~~~kotlin
import org.gradle.api.tasks.testing.Test

val testEnv = providers.gradleProperty("testEnv").orElse("local")
val apiBaseUrl = providers.gradleProperty("testApiBaseUrl")
    .orElse("http://127.0.0.1:8080")

tasks.withType<Test>().configureEach {
    systemProperty("test.env", testEnv.get())
    systemProperty("test.api.baseUrl", apiBaseUrl.get())

    jvmArgs("-Xms256m", "-Xss1m", "-ea")
    maxHeapSize = "1g"

    maxParallelForks = 2
    forkEvery = 0
}
~~~

Run tests with project properties:

~~~bash
./gradlew test -PtestEnv=staging -PtestApiBaseUrl=https://staging.example.test
~~~

In this configuration, `-PtestEnv` is a Gradle project property. The build script reads it and forwards it explicitly to the test worker via `systemProperty`. Test code reads it via `System.getProperty("test.env")`.

With Groovy DSL, the equivalent syntax can be written as `tasks.withType(Test).configureEach { ... }`. Keep one consistent DSL style matching the existing build script.

## 12. The Gradle Daemon JVM Is Not the Test Worker JVM

Gradle can use a daemon to keep a build JVM alive between invocations. Parameters in `org.gradle.jvmargs` configure the Gradle daemon JVM, not the test worker JVM arguments by default.

Example in `gradle.properties`:

~~~properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
~~~

This setting tunes the daemon. To tune test workers, use `Test` task settings such as `jvmArgs`, `maxHeapSize`, and `systemProperty`.

| Configuration Source | Typical Target Process | Example |
|---|---|---|
| `org.gradle.jvmargs` | Gradle daemon | Heap for the build |
| `GRADLE_OPTS` | Gradle client/launcher | JVM options for the Gradle launch process |
| `tasks.withType<Test>().jvmArgs(...)` | Test worker JVM | Heap tuning, assertions, module options |
| `Test.systemProperty(...)` | Test worker JVM | `test.env`, `test.region` |
| `Test.environment(...)` | Test worker process | `TEST_ENV`, approved config variables |

Do not increase `org.gradle.jvmargs` expecting to resolve an `OutOfMemoryError` inside a test worker. Identify which process ran out of memory from logs, PIDs, and JVM diagnostics, then tune the right layer.

## 13. Selecting the JDK for the Test Process

The JDK running the build and the JDK running tests can differ. Maven may be launched with one JDK while plugins or toolchains choose another JDK for forked tests. Gradle can likewise configure a Java toolchain or Java launcher for `Test` tasks.

With Gradle, a project-level toolchain can be declared:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

If a `Test` task needs a distinct launcher, `javaLauncher` can be configured via the Java toolchain provider. Exact syntax depends on build script structure and Gradle version.

With Maven, projects can use Maven Toolchains and configure test plugins to select the appropriate JDK. Verify that the plugin version supports toolchain selection and that the JDK is installed on the runner.

Do not simply log `java -version` in the terminal and conclude tests used the same JDK. Record `java.version` and `java.home` from inside the test worker.

## 14. Reading System Properties in Test Code

Tests should read properties through a centralized configuration class instead of scattering `System.getProperty` across tests. This enables mandatory validation, safe defaults, and clear error messages.

~~~java
public final class TestSettings {
    private TestSettings() {}

    public static String required(String name) {
        String value = System.getProperty(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Required test system property is missing: " + name
            );
        }
        return value;
    }

    public static String environment() {
        return System.getProperty("test.env", "local");
    }

    public static String apiBaseUrl() {
        return required("test.api.baseUrl");
    }
}
~~~

Usage in a test:

~~~java
@Test
void testEnvironmentIsConfigured() {
    assertEquals("staging", TestSettings.environment());
    assertTrue(TestSettings.apiBaseUrl().startsWith("https://"));
}
~~~

This example illustrates reading configuration. In real projects, validate URLs, hostname allowlists, TLS, and environment policies in a preflight step. Never put passwords or tokens into exception messages.

## 15. Verifying the Actual JVM Running Tests

When configuration fails to take effect, gather diagnostics from inside the test worker. Useful values include:

- `java.version`: runtime version.
- `java.home`: actual JDK/JRE directory.
- `user.dir`: working directory.
- `file.encoding`: default encoding.
- Process PID.
- Selected, sanitized JVM input arguments.
- Non-sensitive system properties that tests actually need.

~~~java
import java.lang.management.ManagementFactory;

public final class RuntimeDiagnostics {
    public static void logSafeRuntimeInfo() {
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.home=" + System.getProperty("java.home"));
        System.out.println("user.dir=" + System.getProperty("user.dir"));
        System.out.println("file.encoding=" + System.getProperty("file.encoding"));
        System.out.println("test.env=" + System.getProperty("test.env", "<missing>"));
        System.out.println("pid=" + ProcessHandle.current().pid());

        long inputArgumentCount =
            ManagementFactory.getRuntimeMXBean().getInputArguments().size();
        System.out.println("jvm.inputArgumentCount=" + inputArgumentCount);
    }
}
~~~

`ProcessHandle` was added in Java 9. On older Java runtimes, use a compatible way to obtain the PID. This example logs only the count of JVM arguments rather than printing the entire command line. JVM arguments can contain sensitive values if passed improperly.

To verify whether the process is forked, compare the build process PID and test worker PID using appropriate diagnostics, and inspect Surefire or Gradle worker logs. Do not rely solely on task names or build file configuration.

## 16. Passing Configuration Safely and Protecting Secrets

System properties and JVM arguments can surface in process lists, crash dumps, build logs, or diagnostic artifacts. Never pass real passwords, access tokens, private keys, or credentials via `-Dsecret=...` or `argLine`.

Principles:

1. Only pass non-sensitive configuration such as environment names, API base URLs, or feature flags via system properties.
2. Retrieve credentials from an organization-approved secret manager or secret injection mechanism.
3. Scope permissions by job and environment; prefer short-lived credentials.
4. Never dump all of `System.getProperties()` into logs.
5. Never print unfiltered JVM input arguments.
6. Redact `Authorization` headers, cookies, and sensitive fields in HTTP logs.
7. Never write secrets into test reports, screenshots, or assertion messages.
8. Revoke credentials if exposure occurs in commands, logs, or artifacts.

Environment variables must also comply with security policy. Using environment variables does not automatically make secrets safe; logs and child processes can still access those variables. Use secret providers with proper access controls, and avoid printing full environments during debugging.

## 17. Configuring Parallel Workers and Unique Identifiers

When Maven or Gradle runs multiple workers, each JVM has its own memory and system properties, yet workers can still collide on external resources. For instance, two workers binding port 8081, writing the same directory, or modifying the same account can cause flaky tests.

Maven Surefire provides the `surefire.forkNumber` placeholder to distinguish forks in configurations that support it. It can create unique namespaces or ports:

~~~xml
<systemPropertyVariables>
    <test.worker>${surefire.forkNumber}</test.worker>
</systemPropertyVariables>
~~~

Gradle provides the `org.gradle.test.worker` system property for test workers. Tests can use it to build dedicated directories or namespaces:

~~~java
String workerId = System.getProperty("org.gradle.test.worker", "1");
String namespace = "qa-" + workerId;
~~~

Do not use the worker ID as the sole unique identifier for all data when multiple tests run sequentially inside the same worker. Combine run ID, worker ID, and test ID to construct unique resource names.

Also cap `maxParallelForks` or `forkCount` according to actual resources. More workers do not always make tests faster if databases, APIs, or runners become overloaded.

## 18. System Properties Can Leak Between Tests in the Same Worker

When a worker is reused, a system property set or changed by one test can persist when subsequent tests execute. This is a common source of order-dependent failures.

Unsafe example:

~~~java
@Test
void testWithTemporaryRegion() {
    System.setProperty("test.region", "region-a");
    // Test finishes without restoring the previous value.
}
~~~

A safer pattern saves and restores the value:

~~~java
String previous = System.getProperty("test.region");

try {
    System.setProperty("test.region", "region-a");
    // Execute check requiring the temporary property.
} finally {
    if (previous == null) {
        System.clearProperty("test.region");
    } else {
        System.setProperty("test.region", previous);
    }
}
~~~

Better still, pass configuration via objects or fixtures when logic allows, instead of mutating global system properties. Reserve JVM startup properties for stable worker-wide settings; use scoped config objects for per-test variations.

## 19. When Do JVM Argument Changes Take Effect?

JVM arguments are processed at JVM startup. Calling `System.setProperty` after a JVM is already running cannot change the process heap size, active GC, stack size, or module access.

For example, calling `System.setProperty("java.io.tmpdir", "...")` is not equivalent to starting the JVM with `-Djava.io.tmpdir=...`; some libraries read and cache the value at startup. Likewise, `-Xmx` cannot be raised by mutating system properties after tests have started.

To change heap, GC, `--add-opens`, or assertions, update JVM startup configuration on the right task/plugin and launch a fresh worker. When workers are reused, new settings apply only once a new test process starts.

## 20. Troubleshooting When Parameters Do Not Reach the Test JVM

When a test reads a property locally yet fails to read it in CI, check in order:

1. **Source:** did the CI job, shell, or build command supply the parameter?
2. **Build JVM:** did Maven/Gradle read the expected value?
3. **Mapping:** did the plugin/task forward the property to the test worker?
4. **Fork:** are tests actually running in a forked JVM or in-process?
5. **Key name:** does code read the exact case-sensitive property name?
6. **Precedence:** did a default value or another configuration override the intended value?
7. **Runtime:** is the test worker using the right Java version, `java.home`, and working directory?
8. **Logs:** was the value masked, omitted from logs, or stripped by sanitization?

For Maven, inspect the effective POM and Surefire/Failsafe logs to verify final plugin configuration. For Gradle, inspect task logs and worker info to confirm the `Test` task received the system properties and JVM options.

Do not print all system properties or environment variables to debug. Log an allowlist of non-sensitive property names and presence/absence status. If values must be printed, print only approved values.

## 21. Common Configuration Mistakes

**Setting `MAVEN_OPTS` and expecting test workers to receive the same JVM arguments:** `MAVEN_OPTS` primarily configures the Maven JVM. Use `argLine` for Surefire/Failsafe forks.

**Setting `org.gradle.jvmargs` to increase test heap:** that configures the daemon. Use `maxHeapSize` or `jvmArgs` on the `Test` task.

**Passing Maven `-D` and tests not seeing the property:** Maven user properties and test JVM system properties are two different layers. Map explicitly via `systemPropertyVariables` or appropriate plugin configuration.

**Passing Gradle `-P` and calling `System.getProperty` directly:** project properties do not automatically become test system properties. Read with `providers.gradleProperty` and call `systemProperty`.

**Setting `argLine` when `forkCount=0`:** there is no forked JVM to receive startup arguments. Enable forking if dedicated JVM options are needed, or understand in-process mode implications.

**Configuring Surefire while forgetting Failsafe:** unit tests receive properties while integration tests do not. Configure the right plugin for each test suite.

**Overwriting `argLine` generated by JaCoCo:** the coverage agent fails to load. Combine arguments via late evaluation and verify plugin logs.

**Using `reuseForks=true` while leaving mutated system properties behind:** subsequent test classes inherit state from earlier ones. Restore global state or increase isolation as needed.

**Setting fork count too high:** runners run out of RAM or environments overload. Calculate total heap, native memory, and service load before increasing concurrency.

**Printing all JVM arguments for debugging:** can leak secrets passed improperly on the command line. Log only filtered runtime details.

**Assuming build JDK and test JDK are identical:** tests may run under a different toolchain. Record `java.version` and `java.home` from the worker.

**Using system properties for per-test mutable data:** global state can leak across tests. Use fixtures or narrowly scoped configuration objects.

## 22. Configuration and Verification Checklist

**Before Running**

- [ ] Determined whether the build JVM and test JVM are separated.
- [ ] Selected the right Surefire/Failsafe plugin or Gradle `Test` task.
- [ ] Selected the JDK/toolchain required by tests.
- [ ] Configured system properties via explicit forwarding mechanisms.
- [ ] Placed JVM arguments in the test process configuration.
- [ ] Verified `forkCount`, `reuseForks`, `maxParallelForks`, and `forkEvery`.
- [ ] Verified `argLine` is not overwritten by instrumentation plugins.
- [ ] Ensured no secrets are passed via `-D` or JVM arguments.

**During Execution**

- [ ] Recorded Java version, `java.home`, PID, and non-sensitive properties.
- [ ] Verified test workers received the intended configuration values.
- [ ] Monitored RAM, CPU, and active worker count.
- [ ] Used unique namespaces per worker and per mutable dataset.
- [ ] Restored system properties or global state after tests.
- [ ] Avoided logging full system properties, environments, or JVM arguments.

**After Running**

- [ ] Saved build command, plugin/task configuration, and test reports.
- [ ] Recorded JDK, relevant JVM options, and actual worker count.
- [ ] Checked for missing property errors or unexpected fallback values.
- [ ] Confirmed no stray test processes or temporary resources remain.
- [ ] Compared local and CI configurations when results diverge.
- [ ] Updated configuration documentation if parameter-passing contracts changed.

## 23. Operational Principles

Isolating test JVM processes and passing system properties and JVM arguments should follow these principles:

1. **Know the exact target process:** distinguish Maven/Gradle build JVMs from test worker JVMs.
2. **Pass the right parameter type:** system properties for application settings; JVM arguments for runtime startup settings; environment variables for apps reading from the environment.
3. **Configure the right plugin/task:** Surefire, Failsafe, and Gradle `Test` each have distinct mechanisms.
4. **Understand fork lifecycles:** `forkCount`, `reuseForks`, `maxParallelForks`, and `forkEvery` govern process counts and shared state.
5. **Verify actual runtime:** log Java version, `java.home`, PID, and needed properties from inside the test worker.
6. **Isolate parallel data:** give each worker suitable namespaces and resources.
7. **Prevent global state leaks:** restore system properties and mutable state after tests.
8. **Protect secrets:** keep credentials out of JVM arguments, system properties, logs, and artifacts.
9. **Size resources on evidence:** budget heap and concurrency against runner and environment limits.
10. **Keep configuration traceable:** link build, plugin/task, JDK, parameters, and test run.

When process boundaries are clear and parameters are passed at the right layer, teams control test JVMs consistently. Tests receive intended configuration, resources are allocated appropriately, parallel workers rarely collide, and runtime diagnostics explain local-versus-CI discrepancies.
