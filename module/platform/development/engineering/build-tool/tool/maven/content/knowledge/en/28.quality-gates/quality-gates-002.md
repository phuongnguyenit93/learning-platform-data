# Checking Maven Version, Java, and Environment Requirements

## 1. The Problem: Same Source, Different Build Results

A Java project may build cleanly on a laptop yet fail on CI not because the source code is wrong. Common causes include Maven being too old, the wrong Java runtime launching Maven, a missing or misselected compiler JDK, a required profile not being activated, a missing environment variable, a missing configuration file, an unreachable proxy/repository, or an integration test service not yet being ready.

An **environment quality gate** is a set of mandatory conditions that must be satisfied before a build is considered valid. It must report clear errors early and cause the Maven process to exit with a non-zero exit code when unmet.

In this lesson, the example conditions are:

- Maven **3.9.x** (from 3.9.0 up to, but excluding, 4.0.0).
- The JVM running Maven must be **Java 17 or newer**.
- Java source is compiled with `--release 17`.
- When the `ci-gates` profile is enabled: environment variable `DEMO_CI_READY=yes`, Maven property `deploy.target` equal to `test` or `staging`, and file `ci/quality-gate.txt` must all be present.
- JUnit Jupiter unit tests must actually run and pass.
- No skip flags or reactor policies that mask failures to make CI falsely green.

The central tool is **Maven Enforcer Plugin 3.6.3**. The examples also use Maven Compiler Plugin 3.14.1, Surefire 3.5.4, JAR Plugin 3.4.2, and JUnit Jupiter 5.11.4. These versions are pinned for learning and reproducibility, not promised to remain the latest indefinitely.

### Learning Outcomes

After this lesson, you will know how to check Maven/Java from the terminal, distinguish the JVM running Maven from the compiler JDK and target bytecode, apply Enforcer rules for Maven/Java/env/property/file checks, configure a CI profile, write runnable POM/Java/JUnit code, diagnose validate/compile/test failures, inspect exit codes in Bash/PowerShell/CMD, use Maven Wrapper and Toolchains in their proper roles, and implement gates across a multi-module reactor.

---

## 2. Separating Easily Confused Components

| Layer | Check | How to Verify |
| --- | --- | --- |
| Maven runtime | Which Maven version is launched? | `mvn -version` |
| JVM running Maven | Java version of the Maven process itself | Java line in `mvn -version`; `requireJavaVersion` |
| JDK compiler | Does a compiler exist and support Java 17? | `javac -version`, Compiler Plugin, Toolchains |
| Bytecode/API target | Which release level do compiled classes target? | `maven.compiler.release`; inspect bytecode if needed |
| Test JVM | Which Java runs the unit tests? | Surefire/JUnit and a `Runtime.version()` test |
| OS/CPU | Linux, Windows, macOS, x64, ARM64? | `mvn -version`, CI runner, `requireOS` |
| Maven property | Is a configuration value supplied and valid? | `requireProperty` |
| Environment variable | Does a variable exist and match regex? | `requireEnvironmentVariable` |
| Required file | Is a file at the expected path before build? | `requireFilesExist` |
| External service | Are DB, API, or registry ready? | Health/smoke/integration tests |
| Network/credentials | Are repository, proxy, TLS, and token valid? | Resolution/connection checks |
| System resources | Are disk, RAM, and permissions sufficient? | Separate CI/OS preflight |

**Maven Enforcer does not automatically verify everything in this table.** It expresses built-in rules. Operational conditions like database connectivity or valid credentials must be verified separately.

### 2.1. Three Different Java Checks

~~~bash
mvn -version
java -version
javac -version
~~~

`mvn -version` reports the Java runtime Maven is currently using. `java -version` shows the Java launcher on `PATH`, which may differ from the Java chosen by `JAVA_HOME` or an IDE Maven runner. `javac -version` shows the compiler on `PATH`, which may differ from the compiler chosen by Toolchains or the Compiler Plugin.

Logical example:

~~~text
Maven process:  Java 21
PATH javac:     Java 17
Compiler target: --release 17
~~~

This is not necessarily a misconfiguration. The JVM running Maven, the compiler JDK, and the target release are three independent concepts.

### 2.2. Source Target Does Not Select the JDK

In the POM:

~~~xml
<maven.compiler.release>17</maven.compiler.release>
~~~

instructs the compiler to use release 17 when supported. It does not download JDK 17, does not ensure Maven runs on JDK 17, and does not confirm that production runs Java 17. If the compiler is too old, compilation may fail with `release version 17 not supported`.

---

## 3. Placing the Gate in the `validate` Phase

Abbreviated default Maven lifecycle order:

~~~text
validate
  |
  v
compile
  |
  v
test-compile
  |
  v
test
  |
  v
package
  |
  v
verify
  |
  v
install
  |
  v
deploy
~~~

When binding `enforcer:enforce` to `validate`, tool/environment requirements are checked **before compile/test/package**. This is fail-fast behavior, giving developers clear root-cause messages early.

Snippet:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>enforce-tool-versions</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireMavenVersion>
                        <version>[3.9.0,4.0.0)</version>
                    </requireMavenVersion>
                    <requireJavaVersion>
                        <version>[17,)</version>
                    </requireJavaVersion>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **plugin snippet**, not a standalone POM. The `enforcer:enforce` goal runs the rules in its configuration; merely invoking `mvn validate` without binding the goal will not guess or check these conditions automatically.

Keep in mind: Maven may still need to download the Enforcer Plugin or dependencies from a repository before the rules execute. "Fail early" does not mean zero network access occurs beforehand.

---

## 4. The `requireMavenVersion` Rule

~~~xml
<requireMavenVersion>
    <version>[3.9.0,4.0.0)</version>
    <message>Use Maven 3.9.x.</message>
</requireMavenVersion>
~~~

Version range meanings:

| Range | Condition |
| --- | --- |
| `[3.9.0,4.0.0)` | From 3.9.0 (inclusive) up to before 4.0.0 |
| `[3.9.0,)` | Minimum 3.9.0 |
| `[3.9.6]` | Only 3.9.6 |
| `(,4.0.0)` | Lower than 4.0.0 |

`[`/`]` are inclusive bounds; `(`/`)` are exclusive bounds. Enforcer has its own convention when a single bare version is specified, generally treating it as a minimum; using explicit bracketed ranges is easier to review.

This example locks Maven 3.9.x, **which does not mean Maven 4 is permanently unsuitable**. Once the team tests Maven 4, the range can be expanded per real policy.

### 4.1. Enforcer Differs from `prerequisites`

A POM can contain `<prerequisites><maven>...`, but that element should not be treated as a general quality gate for library/application Maven projects. Use Enforcer to check Maven versions and other environmental requirements explicitly.

---

## 5. The `requireJavaVersion` Rule

~~~xml
<requireJavaVersion>
    <version>[17,)</version>
    <message>Maven must run on Java 17 or newer.</message>
</requireJavaVersion>
~~~

This rule checks the **Java VM running Maven**, not the newest JDK installed on the host or a compiler toolchain selected separately.

| Maven JVM | With `[17,)` |
| --- | --- |
| Java 11 | FAIL |
| Java 17 | PASS |
| Java 21 | PASS |

To require the Maven JVM to stay strictly within the 17 family, use:

~~~xml
<requireJavaVersion>
    <version>[17,18)</version>
</requireJavaVersion>
~~~

This rejects Maven running on JDK 21, even though JDK 21 can compile Java 17-compatible code with `--release 17`. Therefore, choose the range based on actual requirements rather than guessing.

### 5.1. Java Version Does Not Prove `javac` Exists

A Java 17 runtime environment may lack the `javac` compiler tool. The Java version rule can pass even though building source will fail at the Compiler Plugin. To verify, run:

~~~bash
javac -version
mvn clean compile
~~~

With Toolchains, the compiler selected by the plugin may differ from `javac` in the terminal; inspect toolchain logs and configuration in that case.

### 5.2. Java Version Normalization

The Enforcer rule normalizes certain Java version strings before comparison. When encountering unusual vendor build strings, consult the `requireJavaVersion` documentation and check the JVM printed by `mvn -version`. Do not write custom scripts doing lexicographic string comparisons between `17.0.10` and `17.0.9`.

---

## 6. The `requireEnvironmentVariable` Rule

~~~xml
<requireEnvironmentVariable>
    <variableName>DEMO_CI_READY</variableName>
    <regex>yes</regex>
    <regexMessage>Set DEMO_CI_READY=yes.</regexMessage>
</requireEnvironmentVariable>
~~~

Checks that the environment variable exists and its full value matches the regex `yes`. Setting `DEMO_CI_READY=no` will FAIL, even though the variable is defined.

This is an **illustrative marker containing no secrets**. The variable's existence does not prove a container has started, a database is healthy, or a cloud account is valid.

If a project needs sensitive credentials, use a CI secret manager and avoid printing tokens to terminal/logs. Never instruct users to store secrets in POMs or READMEs.

---

## 7. The `requireProperty` Rule

~~~xml
<requireProperty>
    <property>deploy.target</property>
    <regex>^(test|staging)$</regex>
    <regexMessage>Use test or staging target.</regexMessage>
</requireProperty>
~~~

This rule requires Maven property `deploy.target` to equal `test` or `staging`. It can be passed as:

~~~bash
mvn "-Ddeploy.target=test" validate
~~~

Note that properties can come from the CLI, POM, parent, profiles, or Maven property resolution. `requireProperty` **does not verify** that an operator explicitly typed a CLI flag; it validates the resolved value.

The name `deploy.target` does not trigger deployment by itself. `mvn verify` does not publish artifacts merely because a property contains the word `deploy`.

---

## 8. The `requireFilesExist` and `requireOS` Rules

### 8.1. Checking Required Files

~~~xml
<requireFilesExist>
    <files>
        <file>${project.basedir}/ci/quality-gate.txt</file>
    </files>
    <message>Missing required CI marker file.</message>
</requireFilesExist>
~~~

The file must exist when the rule runs. If the rule runs in `validate`, do not check a file that is only created in the `package` phase. The rule does not parse the file, verify checksums, or check database/service readiness.

### 8.2. Checking the Operating System

In a project with native tools that only run on Unix, you can use:

~~~xml
<requireOS>
    <family>unix</family>
</requireOS>
~~~

`requireOS` supports `family`, `name`, `arch`, and `version`. This is an **illustrative snippet**, excluded from the runnable POM because the demo Java project works across Windows, macOS, and Linux.

Do not add overly narrow OS gates to portable Java libraries. Distinguish the developer's OS from the CI OS and production runtime OS.

---

## 9. Complete Java 17 / JUnit 5 Project

Create the structure:

~~~text
environment-gate-demo/
├── pom.xml
├── ci/
│   └── quality-gate.txt
└── src/
    ├── main/java/vn/example/gates/EnvironmentApp.java
    └── test/java/vn/example/gates/EnvironmentAppTest.java
~~~

There are **4 files** to create. The project uses a two-tier gate:

1. **Baseline:** always checks Maven/Java versions, then compiles and runs unit tests.
2. **CI profile:** when `-Pci-gates` is active, additionally checks env var/property/marker file in `validate`.

### 9.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>environment-gate-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>enforce-tool-versions</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9.0,4.0.0)</version>
                                    <message>Use Maven 3.9.x.</message>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                    <message>Run Maven on Java 17 or newer.</message>
                                </requireJavaVersion>
                            </rules>
                            <fail>true</fail>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.gates.EnvironmentApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>ci-gates</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-enforcer-plugin</artifactId>
                        <version>3.6.3</version>
                        <executions>
                            <execution>
                                <id>enforce-ci-prerequisites</id>
                                <phase>validate</phase>
                                <goals>
                                    <goal>enforce</goal>
                                </goals>
                                <configuration>
                                    <rules>
                                        <requireEnvironmentVariable>
                                            <variableName>DEMO_CI_READY</variableName>
                                            <regex>yes</regex>
                                            <regexMessage>Set DEMO_CI_READY=yes.</regexMessage>
                                        </requireEnvironmentVariable>
                                        <requireProperty>
                                            <property>deploy.target</property>
                                            <regex>^(test|staging)$</regex>
                                            <regexMessage>Use test or staging target.</regexMessage>
                                        </requireProperty>
                                        <requireFilesExist>
                                            <files>
                                                <file>${project.basedir}/ci/quality-gate.txt</file>
                                            </files>
                                            <message>Missing ci/quality-gate.txt.</message>
                                        </requireFilesExist>
                                    </rules>
                                    <fail>true</fail>
                                </configuration>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>
    </profiles>
</project>
~~~

This is a **complete POM**, not a snippet. When the `ci-gates` profile is enabled, the two executions of the same Enforcer Plugin have distinct IDs so both participate in the `validate` phase. Run `mvn help:effective-pom -Pci-gates` to inspect the final configuration after Maven profile merging.

### 9.2. `EnvironmentApp.java`

File `src/main/java/vn/example/gates/EnvironmentApp.java`:

~~~java
package vn.example.gates;

public final class EnvironmentApp {
    private EnvironmentApp() {
    }

    public static String banner() {
        return "ENVIRONMENT READY";
    }

    public static void main(String[] args) {
        System.out.println(banner());
    }
}
~~~

`main` prints exactly:

~~~text
ENVIRONMENT READY
~~~

This line is **the program's stdout when invoked with Java**, not output generated automatically during `mvn verify`.

### 9.3. `EnvironmentAppTest.java`

File `src/test/java/vn/example/gates/EnvironmentAppTest.java`:

~~~java
package vn.example.gates;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EnvironmentAppTest {
    @Test
    void bannerIsStable() {
        assertEquals("ENVIRONMENT READY", EnvironmentApp.banner());
    }

    @Test
    void testRuntimeIsAtLeastJava17() {
        assertTrue(
                Runtime.version().feature() >= 17,
                "Tests must execute on Java 17 or newer"
        );
    }
}
~~~

Surefire 3.5.4 discovers JUnit Jupiter tests via the `EnvironmentAppTest` name. Expect **2 tests PASS**, 0 failures/errors when the test JVM is Java 17 or newer.

The second test checks the **test JVM**, which does not necessarily match the JVM running Maven if the project later configures a different Surefire fork/Toolchain.

### 9.4. `quality-gate.txt` File

File `ci/quality-gate.txt` contains a single line:

~~~text
CI_PREREQUISITES_CONFIRMED
~~~

This is purely a marker file to exercise `requireFilesExist`. The rule proves the file exists, **not** that its content is correct, credentials are valid, or external systems are ready.

---

## 10. Running the Baseline and Verifying Output

From the root of `environment-gate-demo`:

~~~bash
mvn -version
javac -version
mvn clean verify
~~~

If Maven 3.9.x, JDK 17+, and dependencies/plugins are available, the expected flow is:

~~~text
validate  -> Enforcer Maven/Java checks PASS
compile   -> Compiler Plugin --release 17
test      -> Surefire runs 2 JUnit tests PASS
package   -> creates environment-gate-demo-1.0.0.jar
verify    -> BUILD SUCCESS
~~~

This is a summary, not verbatim Maven logs. After building:

~~~bash
java -cp target/classes vn.example.gates.EnvironmentApp
~~~

Exact stdout:

~~~text
ENVIRONMENT READY
~~~

Since Maven JAR Plugin declares `Main-Class`:

~~~bash
java -jar target/environment-gate-demo-1.0.0.jar
~~~

Also prints exactly `ENVIRONMENT READY`. The example has no runtime dependencies outside the JDK, so the binary JAR runs standalone.

**Note:** `mvn validate` only checks version rules (when the CI profile is off); it **does not compile or run JUnit**. A `validate` pass is not proof of release readiness.

---

## 11. Enabling the CI Profile on Bash/Linux/macOS

~~~bash
DEMO_CI_READY=yes mvn -Pci-gates "-Ddeploy.target=test" clean verify
~~~

This command satisfies:

- `requireEnvironmentVariable`: `DEMO_CI_READY=yes` is set.
- `requireProperty`: `deploy.target=test` matches the regex.
- `requireFilesExist`: `ci/quality-gate.txt` exists.
- `requireMavenVersion` and `requireJavaVersion`: must still pass.
- Java compiler/tests: run after `validate` once rules pass.

You can also use `staging`:

~~~bash
export DEMO_CI_READY=yes
mvn -Pci-gates "-Ddeploy.target=staging" clean verify
~~~

Expect both Enforcer executions to pass, followed by 2 passing JUnit tests; Maven exit code `0`.

---

## 12. Enabling the CI Profile on PowerShell and CMD

### PowerShell

~~~powershell
$env:DEMO_CI_READY = "yes"
mvn -Pci-gates "-Ddeploy.target=test" clean verify
$code = $LASTEXITCODE
Write-Output "exit_code=$code"
~~~

When the build passes, stdout of the final line is:

~~~text
exit_code=0
~~~

### Windows CMD

~~~bat
set "DEMO_CI_READY=yes"
mvn -Pci-gates "-Ddeploy.target=test" clean verify
echo exit_code=%ERRORLEVEL%
~~~

When the build passes:

~~~text
exit_code=0
~~~

Syntax for setting environment variables differs across Bash, PowerShell, and CMD. Variables set in one terminal **do not automatically carry over** into an IDE Maven runner or another CI process unless it inherits that environment.

---

## 13. Testing Failure: Wrong Environment Variable

~~~bash
DEMO_CI_READY=no mvn -Pci-gates "-Ddeploy.target=test" clean verify
~~~

The rule requires regex `yes`, so the build **FAILs at validate**. Maven normally returns a **nonzero** exit code. Compiler and Surefire **did not run in that invocation**; do not report "2 tests PASS."

In PowerShell:

~~~powershell
$env:DEMO_CI_READY = "no"
mvn -Pci-gates "-Ddeploy.target=test" clean verify
$LASTEXITCODE
~~~

Expect a nonzero value. Restore `yes` before trying other steps.

---

## 14. Testing Failure: Missing or Wrong Property

Wrong value:

~~~bash
DEMO_CI_READY=yes mvn -Pci-gates "-Ddeploy.target=production" clean verify
~~~

`requireProperty` only permits `test` or `staging`, so `production` fails to match. The build fails. The property name does not deploy the app on its own: `mvn verify` is not `mvn deploy`.

Missing property:

~~~bash
DEMO_CI_READY=yes mvn -Pci-gates clean verify
~~~

Because the POM defines no default `deploy.target`, the rule also fails. In real projects, a property might come from a parent, profile, or settings file; inspect the **effective POM** instead of assuming only the CLI sets it.

---

## 15. Testing Failure: Missing Marker File

In a **copy of the project**, temporarily rename `ci/quality-gate.txt`, then enable the CI profile. `requireFilesExist` looks for `${project.basedir}/ci/quality-gate.txt`; when missing, the build fails at `validate`.

Restore the file name after testing. Never delete real project/CI files just to induce a failure. An empty file can still pass an existence check; if contents, schemas, or checksums must be validated, add **another rule or test**.

---

## 16. Testing Maven/Java Version Mismatches

With the two ranges in the POM:

| Maven | Maven JVM | Expected Result |
| --- | --- | --- |
| 3.9.x | Java 17 | PASS version rules |
| 3.9.x | Java 21 | PASS version rules |
| 3.8.x | Java 17 | FAIL `requireMavenVersion` |
| 4.x | Java 17 | FAIL `requireMavenVersion` |
| 3.9.x | Java 11 | FAIL `requireJavaVersion` |

This table assumes the Enforcer Plugin has been resolved and can start. If the plugin or launcher is incompatible with an older environment, an error may occur **before** the rule returns a range mismatch message.

To investigate, run `mvn -version` from the exact same terminal/process as the build command. Do not downgrade a real JDK in a production environment just to test; use a sandbox or container where permitted.

---

## 17. Maven Wrapper Standardizes Maven, Not the JDK

A project with Maven Wrapper typically includes:

~~~text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
~~~

When a project already includes the wrapper:

~~~bash
./mvnw -version
./mvnw clean verify
~~~

Windows:

~~~bat
mvnw.cmd -version
mvnw.cmd clean verify
~~~

The wrapper selects the Maven distribution configured by the repository, reducing version drift between developers and CI. However, the wrapper **does not install a JDK** and may need network access on first run to download the Maven distribution. Enforcer remains useful for preventing someone from invoking `mvn` directly with an unsupported version.

**The four files of the runnable project do not include Maven Wrapper.** The commands above only work after you add the wrapper per separate documentation, and are not required to complete the demo.

---

## 18. Maven Toolchains and Verifying the Execution JDK

The Maven Toolchains Plugin allows **toolchain-aware** plugins to select a JDK/tool independently of the JVM running Maven. For instance:

~~~text
JVM running Maven: Java 21
Compiler JDK:      Java 17
Bytecode target:   Java 17
Test JVM:          depends on Surefire/Toolchain configuration
~~~

Enforcer `requireJavaVersion [17,)` checks Maven's Java 21 and PASSes; it **does not by itself prove the compiler must be JDK 17**. Read Toolchains/Compiler logs and inspect which JDK was selected.

Maven Toolchains Plugin 3.2.0 introduced JDK discovery, with goals such as:

~~~text
toolchains:select-jdk-toolchain
toolchains:display-discovered-jdk-toolchains
~~~

The traditional `~/.m2/toolchains.xml` mechanism remains available. Only configure toolchains when you genuinely need to decouple the Maven JVM from the build JDK; do not confuse `maven.compiler.release=17` with "JDK 17 has been located."

---

## 19. Conditions That Cannot Be Verified by Enforcer Rules Alone

Even when Maven/Java/env/property/file checks pass, a build can still fail because:

- Maven repositories, mirrors, proxies, DNS, or TLS are unreachable.
- Credentials are invalid, revoked, or lack permissions.
- Compilers, annotation processors, or plugins are incompatible.
- Docker daemon, database, or HTTP services are not ready.
- Disk/RAM is insufficient, file permissions are wrong, or native libraries are missing.
- Locale, timezone, encoding, or OS architecture differ from the test environment.
- Cached artifacts are corrupted or a dependency version was never published.

Commands to isolate failures:

~~~bash
mvn -version
mvn -B -ntp clean verify
mvn -o validate
~~~

`-B` enables batch mode; `-ntp` reduces transfer progress noise; `-o` runs offline mode. If the offline command PASSes, that only proves the needed plugins/dependencies are cached locally, **not that the remote repository network works**.

Do not blindly wipe `~/.m2/repository` on a resolution failure. Identify the specific failing artifact or metadata and handle it per policy.

### 19.1. Variable Presence Does Not Equal a Healthy External Service

`DB_HOST=localhost` can be properly set while the database is not running. A presence check cannot replace a health check with a timeout. For integration tests, test connectivity against a sandbox service, verify schema/migrations and credential permissions, and clean up resources per lifecycle.

### 19.2. Do Not Print Secrets for Debugging

Never place API keys, database passwords, or tokens in POMs, READMEs, or logs. When checking sensitive environment variables, prefer secret managers/CI injection and verify permitted actions rather than echoing values. The lesson's marker file contains no secrets.

---

## 20. Preserving Exit Codes Properly for CI

If an Enforcer rule FAILs at `validate` with `fail=true`, the Maven module/build typically FAILs with a **non-zero** exit code. However, shell scripts can accidentally swallow that code.

### Bash

~~~bash
mvn clean verify
status=$?
printf 'maven_exit=%s\n' "$status"
exit "$status"
~~~

It is a bug to insert `echo` between Maven and `status=$?`; then `$?` captures the exit code of `echo`.

If piping through `tee`:

~~~bash
set -o pipefail
mvn clean verify | tee build.log
status=$?
exit "$status"
~~~

`pipefail` ensures the Bash pipeline returns nonzero when Maven fails. When using `set -e` and wanting to collect reports before exiting, capture the status in an `if` block:

~~~bash
if mvn -fae clean verify; then
    status=0
else
    status=$?
fi
# Collect reports if CI has appropriate tools.
exit "$status"
~~~

### PowerShell

~~~powershell
mvn clean verify
$code = $LASTEXITCODE
Write-Output "Maven exit=$code"
exit $code
~~~

### CMD

~~~bat
mvn clean verify
echo Maven exit=%ERRORLEVEL%
~~~

In CMD scripts using parenthesized blocks, `%ERRORLEVEL%` may be expanded before commands inside the block execute; use delayed expansion or an appropriate structure when needed.

---

## 21. Ways Gates Get Disabled and Their Risks

### 21.1. Enforcer Skip

~~~bash
mvn -Denforcer.skip=true clean verify
~~~

Enforcer exposes the `enforcer.skip` property. This command bypasses version/env constraints; succeeding after skipping **is not proof** that environment conditions were met. Never use skip flags on release/merge gates when rules are mandatory.

### 21.2. Enforcer `fail=false`

Enforcer provides `fail`/`enforcer.fail`. When false, rule violations may be logged merely as warnings instead of failing the build. That is fundamentally different from "conditions passed." CI must inspect effective configuration and prevent unintended bypasses.

### 21.3. Reactor Fail-Never

~~~bash
mvn -fn clean verify
~~~

`-fn` can return `0` even when one or more modules FAIL in the Maven Reactor. If CI only inspects the process exit code, it can show a false green. For multi-module reactors where you want to gather more diagnostics while still failing on errors, prefer:

~~~bash
mvn -fae clean verify
~~~

`-fae` continues unaffected modules and preserves a nonzero exit code when failures occur. `-ff` is the default, stopping early.

### 21.4. Enforcer `failFast` Is Not Reactor `-ff`

Enforcer's `failFast` stops evaluating **rules** after the first rule failure. Reactor `-ff` stops building **modules** after a project failure. Do not conflate these two levels of control.

### 21.5. Skipping Tests Is Not Passing Tests

`-DskipTests` skips test execution even if Enforcer PASSes. A build with skipped tests does not prove the code was tested. In CI, check Surefire XML/test counts rather than looking only at `BUILD SUCCESS`.

---

## 22. Parent POMs and Multi-Module Reactors

If a parent declares an Enforcer execution in `build/plugins` and children declare the parent relationship, the execution can be **inherited** and run for each module at `validate`. This makes sense for shared Maven/Java version rules.

However, a rule like:

~~~xml
<requireFilesExist>
    <files>
        <file>${project.basedir}/ci/quality-gate.txt</file>
    </files>
</requireFilesExist>
~~~

uses the `project.basedir` of **the current module**. If the file exists only at the root, child modules lacking their own copy can FAIL.

Solutions:

- Place file/env gates only in the module or profile that owns the requirement.
- For root-only rules, consider `<inherited>false</inherited>` on the appropriate execution.
- Parent `pluginManagement` only manages versions/config when a plugin is used; it does not automatically trigger every execution in every child.
- Inspect the effective POM of the specific child module, not only the root POM.
- When using `-pl`/`-am`, remember that modules outside the invocation are not verified.

Do not claim "all modules passed" from a single-module `mvn -pl :one-module verify` run.

---

## 23. Commands to Inspect Effective POM, Profiles, and Reports

~~~bash
mvn help:effective-pom
mvn help:active-profiles
mvn -Pci-gates help:active-profiles
mvn help:effective-pom -Pci-gates
mvn clean verify
~~~

Verify:

- Enforcer 3.6.3 has execution `enforce-tool-versions`.
- When `ci-gates` is enabled, execution `enforce-ci-prerequisites` is also active.
- Compiler 3.14.1 uses release 17.
- Surefire 3.5.4 runs `EnvironmentAppTest` with 2 tests.
- JAR Plugin 3.4.2 produces the binary JAR with the expected coordinates.

Test reports are typically located at:

~~~text
target/surefire-reports/
  TEST-vn.example.gates.EnvironmentAppTest.xml
~~~

In a passing build, expect **2 tests run, 0 failures/errors**. If Enforcer FAILs at `validate`, never treat a stale report from a previous build as the test result of the failed invocation.

Inspect the archive and run it:

~~~bash
jar tf target/environment-gate-demo-1.0.0.jar
java -jar target/environment-gate-demo-1.0.0.jar
~~~

Program stdout:

~~~text
ENVIRONMENT READY
~~~

---

## 24. Symptom-Based Troubleshooting

| Symptom | Typical Cause | Resolution |
| --- | --- | --- |
| Maven version rule FAIL | Maven outside range `[3.9,4)` | Check Maven executable/Wrapper |
| Java version rule FAIL | JVM running Maven below Java 17 | Check `JAVA_HOME`, Maven runner JDK |
| Maven Java 17 but compiler fails | Compiler JDK missing or mismatched | Check Toolchains and Compiler Plugin |
| Java on PATH differs from Maven Java | Different launch environment | Trust `mvn -version` for Maven JVM |
| Env var rule FAIL | `DEMO_CI_READY=yes` not set | Pass variable into the exact Maven process |
| Property rule FAIL | `deploy.target` missing or invalid | Use `test`/`staging` per policy |
| Files rule FAIL | `ci/quality-gate.txt` missing | Check basedir and source file |
| CI profile did not run | `-Pci-gates` not passed | Check `active-profiles` |
| Compiler says `release 17 unsupported` | Compiler JDK too old | Pick newer JDK, do not drop target 17 |
| Plugin resolution FAIL | Repository/proxy/certificate/cache | Diagnose Maven repository connectivity |
| Enforcer PASSes but database fails | Env rules do not check service health | Add integration readiness tests |
| CI reports green despite rule failure | Enforcer skip/`fail=false` or Reactor `-fn` | Fix policy, preserve nonzero exit code |
| Test count is 0 | Tests skipped or discovery mismatch | Check Surefire reports and naming |
| Child module reports missing root file | `project.basedir` points to child | Adjust rule owner/path |
| Local build PASSes, CI FAILs | Different JDK/OS/env/secrets/network | Compare tool and runtime versions |
| Artifact fails to run despite build PASS | Packaging/launcher/runtime mismatch | Smoke test on target Java runtime |

---

## 25. Practical Exercises

### Exercise A — Three Java Versions

`mvn -version` reports Java 21, `javac -version` reports 17, and the POM has `maven.compiler.release=17`. Which value does Enforcer check? Which compiler does the Compiler Plugin actually use if Toolchains is enabled?

### Exercise B — Baseline

Create the 4 files from Section 9. Run:

~~~bash
mvn clean verify
java -jar target/environment-gate-demo-1.0.0.jar
~~~

Verify 2 unit tests PASS and stdout is `ENVIRONMENT READY`.

### Exercise C — Enable the CI Profile

~~~bash
DEMO_CI_READY=yes mvn -Pci-gates "-Ddeploy.target=test" clean verify
~~~

Identify the 2 executions in `validate` and what each rule checks.

### Exercise D — Wrong Environment Variable

~~~bash
DEMO_CI_READY=no mvn -Pci-gates "-Ddeploy.target=test" clean verify
~~~

Why does the build fail before the compiler? Is it valid to report that tests passed when they never ran?

### Exercise E — Wrong Property

~~~bash
DEMO_CI_READY=yes mvn -Pci-gates "-Ddeploy.target=production" clean verify
~~~

Explain the regex and why this command does not deploy to production.

### Exercise F — Missing File

In a copy of the project, rename `ci/quality-gate.txt`. Which rule fails? If the file exists with wrong contents, does the rule catch it?

### Exercise G — Maven/Java Ranges

Compare `[17,)` and `[17,18)`. Why can Maven running on JDK 21 compile Java 17 bytecode with `--release 17` yet fail the second rule?

### Exercise H — Maven Wrapper

When adding the Wrapper to another project, compare `mvn -version` with `./mvnw -version`. Does the Wrapper install a JDK automatically?

### Exercise I — Toolchains

Maven runs on JDK 21, Compiler Plugin selects JDK 17. What logs/configuration prove the real compiler and release target are right?

### Exercise J — Multi-Module

Parent has `requireFilesExist` using `project.basedir`, but the file exists only at root. Why doesn't the child see the root file? Propose the proper profile/module owner.

### Exercise K — Bypassing Enforcer

Run `-Denforcer.skip=true` in a practice copy. Why does a successful build not mean the gate passed?

### Exercise L — CI Exit Code

Write a Bash script capturing `$?` right after Maven and then `exit "$status"`. What happens if you put `echo` before `$?` or pipe to `tee` without `pipefail`?

### Exercise M — Extra Requirements

A DB host variable is set, but the database is not running. Design a health check with a timeout and an integration test to distinguish presence from readiness.

### Exercise N — Restoring the Build

Set env to `yes`, property to `staging`, marker file properly, and run `mvn -Pci-gates ... clean verify`. Confirm exit 0, Enforcer PASS, and 2 tests PASS.

---

## 26. Practical Adoption Checklist

- [ ] Published supported Maven/JDK version ranges.
- [ ] Used `mvn -version` to verify the Java running Maven rather than guessing from `PATH`.
- [ ] Checked compiler JDK and target release separately.
- [ ] Pinned Enforcer Plugin version and bound `enforce` to `validate`.
- [ ] Defined explicit Maven/Java version ranges with actionable error messages.
- [ ] Scoped env/property/file rules appropriately by profile/module.
- [ ] Checked OS/arch when the app uses native tools.
- [ ] Avoided treating env var presence as proof of service readiness.
- [ ] Kept secrets out of POMs, source code, and logs.
- [ ] Adopted Maven Wrapper if the team needs a standardized Maven distribution.
- [ ] Verified Toolchains when compiler/test JVMs differ from the Maven JVM.
- [ ] Executed tests in CI rather than stopping at `validate`.
- [ ] Disallowed bypasses via `enforcer.skip`/`fail=false`, `skipTests`, or `-fn` against policy.
- [ ] Verified test reports/counts and preserved the numeric Maven exit code.
- [ ] Checked reactor module coverage and `project.basedir` usage.
- [ ] Refused to publish an artifact merely because a `jar` exists if quality gates failed.

**Conclusion:** Properly checking Maven, Java/JDK, and environment requirements is the first step of a quality gate. The Maven Enforcer Plugin enables failing early at `validate`; Compiler/Toolchains, unit/integration tests, and CI health checks cover the remaining checks. Consider a build passing only when **the environment is right, tests actually run, required modules are checked, and the exit code accurately reflects success or failure**.

## 27. Official Documentation

- [Apache Maven Enforcer Plugin — Usage](https://maven.apache.org/enforcer/maven-enforcer-plugin/usage.html): binding `enforce`, `fail`, `skip`, `failFast`.
- [Enforcer Goal — enforcer:enforce](https://maven.apache.org/enforcer/maven-enforcer-plugin/enforce-mojo.html): default phase `validate`.
- [Maven Enforcer Built-in Rules](https://maven.apache.org/enforcer/enforcer-rules/index.html).
- [Require Maven Version](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html).
- [Require Java Version](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html).
- [Version Range Specification](https://maven.apache.org/enforcer/enforcer-rules/versionRanges.html).
- [Require Environment Variable](https://maven.apache.org/enforcer/enforcer-rules/requireEnvironmentVariable.html).
- [Require Property](https://maven.apache.org/enforcer/enforcer-rules/requireProperty.html).
- [Require Files Exist](https://maven.apache.org/enforcer/enforcer-rules/requireFilesExist.html).
- [Require OS](https://maven.apache.org/enforcer/enforcer-rules/requireOS.html).
- [Apache Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html).
- [Maven Compiler Plugin — Set Release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html).
- [Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/).
- [Maven Wrapper](https://maven.apache.org/tools/wrapper/).
- [Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html).
