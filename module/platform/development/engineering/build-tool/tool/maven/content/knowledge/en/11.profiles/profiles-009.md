# Designing Profiles for Verification or Optional Tooling in Maven

## 1. Purpose: Keep the Default Build Stable, Enable Tools When Needed

A **Maven build profile** is a mechanism for applying a conditional set of configurations to the POM model being built. Profiles can add properties, dependencies, plugins, plugin executions, repositories, or certain build settings without maintaining multiple `pom.xml` files for the same project.

In practice, development teams often need two categories of activities:

- **Verification:** running additional quality rules or environment checks only during pull request reviews, specialized pipelines, tool upgrades, or release preparation.
- **Optional tooling:** generating coverage reports, analyzing code, inspecting dependencies, or producing auxiliary artifacts for investigation without slowing down every regular build.

Example using the same project:

~~~bash
mvn clean verify
mvn -Pquality-gate clean verify
mvn -Pcoverage-report clean verify
mvn -Pquality-gate,coverage-report clean verify
~~~

All four commands use the same POM and **default** lifecycle, while the last three activate additional plugin executions by **profile ID**. The design goal is **a reliable baseline build path**, while optional steps have clear names, outputs, and activation conditions.

**Quality safety note:** Do not hide **mandatory** checks behind a profile that CI might forget to enable. If tests, licenses, security, or release rules are required for every release, bind them in the baseline build configuration or force CI to execute a standard command that runs the checks. Profiles are a tool-orchestration mechanism, not a reason to skip quality.

## 2. At Which Step of Maven Do Profiles Operate?

Maven reads the POM, resolves inheritance and active profiles, and builds the **effective project model**. Only afterward do lifecycle phases such as **validate**, **compile**, **test**, and **verify** execute the bound plugin goals.

A profile declared in a POM typically looks like:

~~~xml
<profiles>
    <profile>
        <id>my-optional-tool</id>
        <build>
            <plugins>
                <!-- plugin added to the model only when this profile is active -->
            </plugins>
        </build>
    </profile>
</profiles>
~~~

This is only a **structural snippet**, not a complete POM. The ID **my-optional-tool** can be activated explicitly with **-Pmy-optional-tool**.

| Element | Role |
| --- | --- |
| **profiles/profile/id** | Profile name for enabling, disabling, and diagnostics. |
| **profiles/profile/activation** | Condition for automatic activation, if intentionally used by the project. |
| **profiles/profile/properties** | Values applied when the profile is active. |
| **profiles/profile/dependencies** | Additional dependencies for the build variant. |
| **profiles/profile/build/plugins** | Plugins and executions added/merged into the effective configuration. |
| **-Pprofile-id** | Instructs Maven to activate the profile with the matching ID. |
| **help:active-profiles** | Checks which profiles are currently activated. |
| **help:effective-pom** | Inspects the merged configuration after active profiles take effect. |

**A profile is not a new lifecycle.** Running **mvn -Pcoverage-report verify** still runs the standard lifecycle through the **verify** phase; the difference is adding JaCoCo goals at the appropriate phases.

**Declaring a plugin does not mean the plugin runs automatically.** A goal runs during the lifecycle only when bound by packaging/default lifecycle mappings, an execution with a phase, or an equivalent binding mechanism. For optional tooling, explicitly declare executions, goals, and phases so everyone knows when the tool runs.

## 3. Principles for Deciding What Goes into a Profile

A profile fits when configuration depends on **execution intent**, rather than because a project needs separate POM versions for every environment.

| What Needs to Happen | Where Does It Usually Belong? | Why |
| --- | --- | --- |
| Compile Java 17 | Baseline **build** configuration. | All developers/CI need compatible Java outputs. |
| Run basic unit tests in **test** | Surefire in baseline build or default binding with managed version. | Baseline tests should not be skipped accidentally. |
| Pin versions of critical plugins | **pluginManagement** or baseline plugins. | Keeps builds stable and reproducible. |
| Run extra duplicate dependency/JDK rules in dedicated pipelines | **quality-gate** profile if truly optional; or baseline build if mandatory. | Controls cost and execution purpose. |
| Collect unit-test coverage via an agent | **coverage-report** profile. | Not every build needs JVM instrumentation and report generation. |
| Run one-off **dependency:tree** | Invoke the goal directly when needed. | No need to add a profile just for a manual command. |
| Swap runtime database/credentials for dev/prod | Usually runtime application config / secret management. | Avoids baking secrets into JARs and hard-to-track artifact differences. |
| Enable a critical production library | Baseline dependency, never arbitrarily optional. | Missing dependencies break the build or application at runtime. |

A good profile has a **descriptive name**, **observable output**, **no unexpected auto-activation**, and **does not change product versions/logic beyond its intended scope**.

In this lesson, we use two independent profiles:

- **quality-gate**: Maven Enforcer checks Maven/JDK versions and duplicate declared dependencies in the **validate** phase.
- **coverage-report**: JaCoCo prepares the agent in **initialize**, collects data when tests run, and generates the report in **verify**.

Neither profile modifies Java code or runtime application dependencies, and both can be enabled together.

## 4. Complete Java 17 Sample Project

Requires JDK 17+, Maven 3.9+ (or a Maven version compatible with the chosen plugins), and connectivity to download plugins/dependencies from configured repositories. The versions below are **pinned specifically for the example**, without claiming to be the latest versions of every plugin.

Structure:

~~~text
optional-profile-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── vn/example/profile/NumberLabel.java
    └── test/
        └── java/
            └── vn/example/profile/NumberLabelTest.java
~~~

### 4.1. The pom.xml File

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>optional-profile-demo</artifactId>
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
            <version>5.10.2</version>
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
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>quality-gate</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-enforcer-plugin</artifactId>
                        <version>3.5.0</version>
                        <executions>
                            <execution>
                                <id>check-build-requirements</id>
                                <phase>validate</phase>
                                <goals>
                                    <goal>enforce</goal>
                                </goals>
                                <configuration>
                                    <rules>
                                        <requireMavenVersion>
                                            <version>[3.9,)</version>
                                        </requireMavenVersion>
                                        <requireJavaVersion>
                                            <version>[17,)</version>
                                        </requireJavaVersion>
                                        <banDuplicatePomDependencyVersions/>
                                    </rules>
                                </configuration>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>

        <profile>
            <id>coverage-report</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.jacoco</groupId>
                        <artifactId>jacoco-maven-plugin</artifactId>
                        <version>0.8.12</version>
                        <executions>
                            <execution>
                                <id>attach-coverage-agent</id>
                                <phase>initialize</phase>
                                <goals>
                                    <goal>prepare-agent</goal>
                                </goals>
                            </execution>
                            <execution>
                                <id>generate-coverage-report</id>
                                <phase>verify</phase>
                                <goals>
                                    <goal>report</goal>
                                </goals>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>
    </profiles>
</project>
~~~

**POM explanation:**

1. **build/plugins** outside profiles configures compiler, Surefire, and JAR Plugin for every build. JUnit Jupiter with **scope=test** serves testing only.
2. **quality-gate** has no **activation/activeByDefault**, so it does not turn on merely by reading the POM. When enabled, Enforcer runs **enforce** at **validate** and can fail the build if rules are violated.
3. **requireMavenVersion** requires Maven at least 3.9 via version range **[3.9,)**: **requireJavaVersion** requires Java at least 17 via range **[17,)**. When using Maven 4, verify compatibility of the selected Enforcer version in the actual environment.
4. **banDuplicatePomDependencyVersions** detects direct dependencies declared multiple times by Maven key. It does not replace transitive dependency conflict checks or source code checks.
5. **coverage-report** enables JaCoCo at **initialize** to prepare **argLine** with the Java agent for the test process. After tests run, the **report** goal at **verify** reads coverage data and generates reports.
6. JaCoCo **report** generates reports and **does not enforce a mandatory coverage threshold**. To fail the build below a threshold, configure the **jacoco:check** goal and appropriate rules, normally at **verify**.

The sample POM uses **maven-surefire-plugin** with a specific version and **does not set a custom argLine**, allowing JaCoCo to pass the agent via the **argLine** property to the test JVM. If your project already configures a custom Surefire **argLine**, see the troubleshooting section on preserving JaCoCo arguments.

### 4.2. File src/main/java/vn/example/profile/NumberLabel.java

~~~java
package vn.example.profile;

public final class NumberLabel {
    private NumberLabel() {
    }

    public static String label(int number) {
        if (number < 0) {
            return "âm";
        }
        return "không âm";
    }

    public static void main(String[] args) {
        System.out.println("Nhóm số: " + label(-2));
    }
}
~~~

This is a standalone Java class. The **label** method has two branches so tests and the coverage report have observable content. Java's main method does not require JUnit.

### 4.3. File src/test/java/vn/example/profile/NumberLabelTest.java

~~~java
package vn.example.profile;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class NumberLabelTest {
    @Test
    void handlesNegativeNumber() {
        assertEquals("âm", NumberLabel.label(-2));
    }

    @Test
    void handlesZero() {
        assertEquals("không âm", NumberLabel.label(0));
    }
}
~~~

The name **NumberLabelTest** matches the test pattern recognized by Surefire; Surefire 3.2.5 supports JUnit Platform/JUnit Jupiter. Two tests verify both branches of **label**; they print nothing to stdout and do not need to invoke NumberLabel's **main**.

### 4.4. Running and Observing Results

From the directory containing **pom.xml**:

~~~bash
mvn --version
mvn -B clean verify
java -cp target/classes vn.example.profile.NumberLabel
~~~

**mvn -B clean verify** runs normal build phases, compiles Java, and runs tests. **Exact stdout of just the third java command**:

~~~text
Nhóm số: âm
~~~

Because no profiles are enabled, the baseline build **does not invoke Enforcer quality-gate** and **does not generate the profile's JaCoCo report**. If a prior coverage run was performed without **clean**, old report files may linger; use **clean** when you want to observe an isolated run.

To enable verification alone:

~~~bash
mvn -B -Pquality-gate clean verify
~~~

Enforcer is invoked at **validate**. If Maven is 3.9+ on JDK 17+ and the POM has no duplicate dependencies, the rules in this example are expected to pass. **BUILD SUCCESS** still depends on other phases/plugins and artifact resolution.

To enable coverage tooling alone:

~~~bash
mvn -B -Pcoverage-report clean verify
~~~

Alongside the normal build/tests, JaCoCo configures the agent, writes execution data when the test JVM exits, and generates the report. With default settings and passing tests, outputs typically include:

~~~text
target/jacoco.exec
target/site/jacoco/index.html
target/site/jacoco/jacoco.xml
target/site/jacoco/jacoco.csv
~~~

**target/jacoco.exec** is raw coverage data; **index.html** is the browser-viewable report; XML/CSV can be consumed by aggregators if enabled. The exact list depends on JaCoCo/plugin versions and the test JVM actually running.

To enable both:

~~~bash
mvn -B -Pquality-gate,coverage-report clean verify
~~~

Enforcer checks at **validate**; the JaCoCo agent is prepared at **initialize**; Maven compiles/tests in the respective phases; JaCoCo report runs at **verify**. This demonstrates two independent profiles that **can be combined**.

## 5. Comparing the Four Build Modes

| Command | Enforcer at validate | JUnit Tests | JaCoCo Agent | Fresh Coverage Report |
| --- | --- | --- | --- | --- |
| **mvn clean verify** | No, unless configured elsewhere | Yes, via default Surefire | No | No |
| **mvn -Pquality-gate clean verify** | Yes | Yes | No | No |
| **mvn -Pcoverage-report clean verify** | No | Yes | Yes | Yes, when test data exists |
| **mvn -Pquality-gate,coverage-report clean verify** | Yes | Yes | Yes | Yes, when test data exists |

This table describes **this specific sample project**. In another project, a parent POM or settings might activate extra plugins or profiles; always check the **effective POM** and actual logs.

Important: **mvn -Pcoverage-report package** may prepare the agent and run tests, but **does not reach verify**, so JaCoCo's **report** execution at verify will not run. Invoke **verify** or the report goal separately as appropriate.

**mvn -Pcoverage-report verify -DskipTests** passes through the phases without running tests, leaving JaCoCo with no fresh data and skipping report generation. **Activating a profile** does not guarantee **the report exists**.

## 6. Verifying Which Profiles Enabled and Which Configurations Applied

Do not rely solely on profile names typed by a user. Maven can activate profiles from CLI, settings, or activation conditions.

### 6.1. help:active-profiles

~~~bash
mvn help:active-profiles
mvn -Pquality-gate help:active-profiles
mvn -Pquality-gate,coverage-report help:active-profiles
~~~

In the sample project with no other activations, the first command lists neither optional profile; the second lists **quality-gate**; the third lists both **quality-gate** and **coverage-report**. Log line formatting depends on the Help Plugin version, so look for the IDs rather than exact stdout text matching.

### 6.2. help:effective-pom

~~~bash
mvn help:effective-pom -Doutput=effective-base-pom.xml
mvn -Pcoverage-report help:effective-pom -Doutput=effective-coverage-pom.xml
mvn -Pquality-gate,coverage-report help:effective-pom -Doutput=effective-all-pom.xml
~~~

Compare **build/plugins** across the effective POMs; the coverage output must include the **jacoco-maven-plugin** config, while the combined output includes both Enforcer and JaCoCo. Effective POM files are **for diagnostics only**, not places to edit project settings. If plugins live in a parent or pluginManagement, Maven may merge configurations differently than expected at first glance; read them in the effective model context.

### 6.3. Actual Goal Logs

~~~bash
mvn -B -ntp -Pquality-gate,coverage-report clean verify
~~~

Look for log lines containing goals such as **maven-enforcer-plugin:enforce**, **jacoco-maven-plugin:prepare-agent**, **maven-surefire-plugin:test**, and **jacoco-maven-plugin:report**. For deeper investigation, run:

~~~bash
mvn -X -Pcoverage-report verify
~~~

**-X** produces debug logs containing extensive system details; never share raw logs if they contain internal paths, tokens, or sensitive data. Distinguish **a goal was invoked** from **a goal generated new files**: for example, JaCoCo report may be invoked yet skip due to missing data.

## 7. Enabling Profiles with -P and Deactivating When Needed

**-P** accepts a comma-separated list of IDs. Common forms:

~~~bash
mvn -Pquality-gate verify
mvn -Pcoverage-report verify
mvn -Pquality-gate,coverage-report verify
~~~

Do not put arbitrary spaces inside the ID list so the shell does not split arguments. IDs must be declared in the appropriate POM/settings; use stable names rather than arbitrary versions or developer names.

**Disabling an activated profile** (e.g., selected from settings or activation) can be done with minus syntax:

~~~bash
mvn -P=-coverage-report verify
~~~

Some shells handle **!** differently, so Maven docs recommend **-P=-profile-id** to avoid shell issues. There is no need to disable the example's optional profiles if they have no activation block and are not listed in **-P**.

**Maven 4** is stricter about nonexistent profile IDs: it may reject builds receiving unresolvable profiles. Maven 4 allows marking an ID optional with the **?** prefix when intentionally tolerating missing profiles in a multi-module reactor or shared command. Do not use this option to mask typos; for critical CI builds, require needed profiles to exist.

## 8. Automatic Activation: When Should You Use It?

Profiles can auto-activate based on **JDK**, **OS**, **properties**, **file presence/absence**, or newer conditions depending on Maven version. This is useful when a profile reflects **objective conditions**, though it easily creates build differences between local and CI.

### 8.1. Activating When a -D Property Is Present

Example **profile snippet in pom.xml** (do not replace the sample POM unless you want to change its activation method):

~~~xml
<profile>
    <id>quality-gate</id>
    <activation>
        <property>
            <name>run.quality</name>
            <value>true</value>
        </property>
    </activation>
    <!-- keep the profile's plugins/rules -->
</profile>
~~~

When setting **-Drun.quality=true**, Maven can activate this profile without passing **-Pquality-gate**:

~~~bash
mvn -Drun.quality=true clean verify
~~~

**-P** selects a profile by ID; **-D** sets a user property. These are two distinct mechanisms and can be combined. In project docs, pick **one standard activation method** so CI and developers do not mix them inconsistently.

### 8.2. activeByDefault Is a Common Trap

~~~xml
<profile>
    <id>local-default</id>
    <activation>
        <activeByDefault>true</activeByDefault>
    </activation>
    <properties>
        <build.mode>local</build.mode>
    </properties>
</profile>
~~~

This is an **illustrative standalone profile snippet**, not present in the sample POM. An **activeByDefault** profile in a POM will normally **turn off automatically when another profile in the same POM is activated**. If mandatory checks live in an activeByDefault profile and someone later runs **-Pcoverage-report**, those checks may quietly disappear.

Therefore **never use activeByDefault to guarantee a mandatory quality gate runs**. Put mandatory checks outside profiles or in explicit CI configuration.

### 8.3. File, JDK, and OS Conditions

Example profile enabling only when a marker file exists:

~~~xml
<profile>
    <id>local-extra-tools</id>
    <activation>
        <file>
            <exists>.enable-local-tools</exists>
        </file>
    </activation>
    <!-- optional plugin configuration -->
</profile>
~~~

File conditions fit optional tooling **on a personal machine**, but should not serve as a hidden condition causing CI to run undocumented steps. Maven evaluates activation very early; POM-defined values like **${project.build.directory}** are not always available to interpolate file conditions. Maven docs guarantee only eligible sources such as Java system properties and environment variables in file activation contexts.

**<jdk>[17,)</jdk>** can enable a profile based on the JDK running Maven; **<os>** can match the platform. Do not restrict a quality gate to a single OS if the goal is ensuring quality across all platforms.

**Recommended practice:** for optional tools **chosen by human intent**, prefer explicit **-Pprofile-id**. Use activation when an environmental condition is an intentional design choice and tested.

## 9. POM Profiles, Settings Profiles, and Inheritance

Maven has different places for declaring profiles:

- **POM profiles** in **pom.xml**: can configure plugin executions, dependencies, and model sections allowed in project context. Suitable for **quality-gate** and **coverage-report** because this configuration is version-controlled alongside source code.
- **Settings profiles** in **~/.m2/settings.xml** or global settings: support only a limited subset such as **repositories**, **pluginRepositories**, **properties**; **not a place for arbitrary custom build/plugins like POM profiles**.
- **Settings activeProfiles** can specify profile IDs to activate, including POM profiles when resolution applies, but private personal settings should not define team quality standards.

**Profiles are not inherited verbatim as a list of IDs that auto-activate across modules.** Maven processes profiles early inside the POM containing them; **effects of active profiles** (such as plugin configurations) can be inherited. Implicit activation applies only where the profile is declared and does not auto-activate a profile with the same ID in another module.

In multi-module projects, to get reactor-wide coverage, do not assume enabling a profile on the root POM instruments every module properly. Check where the plugin is inherited, each module's packaging, Surefire config, and the **jacoco:report-aggregate** goal for aggregated reports. **jacoco:report** in the example primarily generates per-module reports; multi-module aggregated reports need dedicated setup.

## 10. Separating pluginManagement from Goal Activation

**pluginManagement** is commonly used for centralized version/configuration management. An entry there **does not automatically execute all goals** of that plugin.

For instance, a parent POM might manage the JaCoCo version:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>0.8.12</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This snippet **only illustrates version management** and does not produce coverage reports by itself. The **coverage-report** profile still needs an effective plugin execution inside **build/plugins**. Once the version is managed in the parent, modules may omit repeating the plugin version when inheritance applies. Avoid creating two entries for the same plugin in one **plugins** list just to attach extra executions; merge them using Maven's mechanism.

If a project has a parent/BOM or multiple profiles editing the same config, Maven merges the model according to inheritance/profile rules. Property, execution ID, or configuration conflicts may arise. Use **help:effective-pom** to inspect the result instead of assuming a later profile always "overwrites the whole plugin" or an earlier profile always wins.

## 11. JaCoCo Report Is Not the Same as a Coverage Quality Gate

**JaCoCo prepare-agent** configures the test JVM to collect execution data. **JaCoCo report** reads that data and generates HTML/XML/CSV. Both goals differ from **JaCoCo check**, which can fail the build if coverage falls below a threshold.

If an organization wants **mandatory** coverage checks in the pipeline, you can design a separate profile like **coverage-gate**, or add **jacoco:check** to a coverage profile guaranteed to run in CI. This check config is an **illustrative execution snippet** placed inside the existing JaCoCo plugin:

~~~xml
<execution>
    <id>enforce-coverage-threshold</id>
    <phase>verify</phase>
    <goals>
        <goal>check</goal>
    </goals>
    <configuration>
        <rules>
            <rule>
                <element>BUNDLE</element>
                <limits>
                    <limit>
                        <counter>LINE</counter>
                        <value>COVEREDRATIO</value>
                        <minimum>0.80</minimum>
                    </limit>
                </limits>
            </rule>
        </rules>
    </configuration>
</execution>
~~~

**0.80** is an illustrative threshold, not a Maven/JaCoCo default. Setting thresholds must account for the project, module, test execution, generated code, and testing policy. For the small app in Section 4, both branches are tested; bytecode coverage still depends on instrumentation and actual test execution.

If you want reports without failing the build on coverage, **prepare-agent + report** as in the sample POM suffices. Conversely, to fail below a threshold, add **check** and verify CI does not skip tests.

## 12. Impact of Profiles on Build Reproducibility

Profiles are a source of differences across environments. Several key principles:

1. **Do not arbitrarily produce different application artifacts** just because local enables a profile and CI does not. If a profile alters dependencies, compiler version, or resource filtering, verify whether both outputs remain functionally equivalent.
2. **Pin versions of key plugins** in pluginManagement or build/plugins to avoid unintended changes from Super POM/Maven/plugin resolution.
3. **Keep credentials out of the POM.** Profiles are not a place to store tokens or passwords; settings/secret stores or CI environment variables are more appropriate.
4. **Keep profile names consistent** across developer docs, scripts, and pipelines; use Wrapper commands when the repository provides **mvnw/mvnw.cmd**.
5. **Test profile combinations** when combinations are supported—at minimum baseline, each profile individually, and the CI combination.
6. **Never use activeByDefault for mandatory checks** because the default profile can be disabled when another profile in the same POM activates.
7. **Ensure optional tooling can be omitted without breaking main runtime.** If the application only runs when a profile is enabled, it is no longer truly optional tooling.
8. **Consider CI speed.** Coverage instrumentation, static analysis, and report generation have overhead; run them only on jobs/cadences that actually need them.
9. **When upgrading Maven 3 to Maven 4**, verify profile syntax, missing IDs, plugin versions, and inheritance. Do not assume all legacy behaviors remain identical.
10. **Document outputs** such as **target/site/jacoco/index.html** so users know what the tool produces, not just whether the command printed BUILD SUCCESS.

## 13. Example of Intentional Profile Usage in CI

A simple CI workflow for a repository with Maven Wrapper can organize two paths:

**Fast check job** (job name and command syntax illustrated in POSIX shell):

~~~bash
./mvnw -B -ntp clean verify
~~~

**Deeper check job** (runs Enforcer and generates coverage):

~~~bash
./mvnw -B -ntp -Pquality-gate,coverage-report clean verify
~~~

On Windows PowerShell, use the corresponding script:

~~~powershell
.\mvnw.cmd -B -ntp -Pquality-gate,coverage-report clean verify
~~~

If the second job is required to merge, **CI must mark that job as required to pass**. Do not merely define a profile without wiring it into a required pipeline check. If CI runs with custom settings, remember active settings profiles can affect the model; inspect and stabilize the required environment.

When uploading coverage reports to CI, collect outputs from **target/site/jacoco/** after the coverage job; results are meaningful only when tests actually ran and JaCoCo captured data. Never treat a stale report left in cache as proof of a new build.

In release pipelines, mandatory verifications can be moved into the baseline build or attached to a centrally managed release step, decided by team policy rather than letting developers skip them arbitrarily.

## 14. When Errors Occur, How Should You Diagnose Them?

| Symptom | Common Cause | Check/Fix |
| --- | --- | --- |
| Running **-Pquality-gate** shows no Enforcer execution | Typo in ID, profile inactive on target module, phase did not reach validate, or different settings/reactor | Run **help:active-profiles**, inspect **effective-pom** and goal logs |
| Enforcer fails Maven/JDK version | Maven/JDK version violates rule | Run **mvn --version**; use matching Maven Wrapper/toolchain, do not silently drop the rule |
| Baseline build produces JaCoCo report without enabling coverage | Profile activated by settings/activation, JaCoCo exists in baseline build, or stale files remain | Check active profiles, effective POM, try **clean** |
| **target/jacoco.exec** does not exist | Tests skipped, forked test JVM did not run, agent not passed to Surefire, or plugin inactive | Check **prepare-agent** logs, Surefire, **argLine**, **skipTests** |
| JaCoCo report invoked yet no HTML exists | No execution data, did not reach verify, missing sources/classes, or report skipped | Run **-Pcoverage-report clean verify**, check **target/jacoco.exec** and logs |
| Custom Surefire **argLine** yields 0% coverage | Surefire config overwrites Java agent args | Combine JaCoCo property using Surefire late evaluation syntax like **@{argLine}** instead of overwriting |
| Tests do not run when profile enabled | **-DskipTests**, **-Dmaven.test.skip=true**, profile modifies Surefire, or test pattern mismatch | Read test logs, verify test names and active profiles |
| **-Pcoverage-report** disables "default profile" | Same-POM activeByDefault profile auto-disabled | Move mandatory config to baseline build; stop misusing activeByDefault |
| Two profiles modify the same property/plugin | Configuration merged/overridden unexpectedly | Diff effective POMs for each profile combination |
| Parent POM has profile yet child does not activate it | Profiles are not inherited as IDs; only effects of active profiles are inherited | Inspect declaring POM and effective POM of each module |
| Build differs from CI despite identical `-P` flag | Different Maven/JDK, settings, environment, repository, or profile activation | Sync Wrapper/JDK; inspect active profiles and effective settings |
| JaCoCo JVM fails when using **@{argLine}** outside profile | Late evaluation property undefined when agent is inactive | Define an empty default **argLine** property or configure Surefire for both modes |

**Note on @{argLine}:** in Surefire configuration, this is Surefire's own **late evaluation** syntax to pick up properties populated by JaCoCo after Maven initializes the plugin. If you add **<argLine>@{argLine} ...</argLine>** to the POM without enabling JaCoCo, declare an empty **argLine** property or supply an appropriate value so the JVM does not receive the literal placeholder text. The sample POM intentionally avoids custom argLine configuration and therefore avoids this issue.

## 15. Checklist for Designing a Profile for a New Tool

When planning to add a tool to Maven, answer each question in turn:

1. **Is the tool truly optional?** If it is a mandatory quality gate, baseline configuration or required CI may fit better.
2. **What value does the tool produce?** Detecting errors, generating reports, producing secondary artifacts, or temporary diagnostics? Where do outputs go?
3. **Which goals are needed and in which phases?** E.g., JaCoCo prepare-agent before test and report after test, while Enforcer can run at validate.
4. **Which sources/tests/dependencies does it need?** Does it alter the runtime classpath or main artifact? Can it safely run only when requested?
5. **Which plugin/JDK/Maven versions must be pinned?** Are they compatible with the project's Maven Wrapper?
6. **How is it toggled?** Does it have a clear ID and transparent **-P** command, avoiding unexpected auto-activation on user machines?
7. **How does it combine with other profiles?** Does it overwrite properties or plugin execution IDs? Inspect the effective POM.
8. **Is losing the profile dangerous?** If yes, that signals the check should live outside optional profiles or be enforced by CI.
9. **How is it verified?** Use **help:active-profiles**, effective POM, goal logs, artifacts/reports, and exit codes.
10. **Does it require separate secrets/settings?** Never hardcode tokens into POMs/profiles; use an appropriate secret store.
11. **Is the workflow documented for the team?** Document baseline commands, advanced commands, where to inspect outputs, and troubleshooting.

**In summary:** Maven profiles are well suited for **controlled additions** of plugin goals or build adjustments for specific cases. Good design keeps the build baseline stable, activates tools via intuitive IDs, binds goals to proper phases, produces verifiable outputs, and prevents mandatory checks from vanishing simply because another profile was activated.

### Official Documentation

- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — POM Reference: profiles](https://maven.apache.org/pom.html#profiles)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Help Plugin: active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Apache Maven Help Plugin: effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Maven Enforcer — Built-in Rules](https://maven.apache.org/enforcer/enforcer-rules/)
- [JaCoCo Maven Plugin — prepare-agent](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-mojo.html)
- [JaCoCo Maven Plugin — report](https://www.jacoco.org/jacoco/trunk/doc/report-mojo.html)
- [JaCoCo Maven Plugin — check](https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html)
