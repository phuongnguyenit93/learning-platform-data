# Maven Enforcer Plugin and Defining Acceptable Build Conditions

## 1. Why Does a Maven Project Need a Quality Gate from the Start?

A project may run fine on a laptop yet fail or produce a different artifact on CI because two developers use different Maven/JDK versions, a prohibited dependency appears in the dependency tree, a release profile was not enabled, or an essential policy file is missing. These discrepancies are often not detected by the Java compiler: the code still compiles, but the conditions required to **be eligible to build** have not been met.

The **Maven Enforcer Plugin** turns a set of conditions into **automated validation rules**. When an ERROR-level rule fails, Maven terminates the build with a failure status and reports the violated policy. For example:

- Accept only Maven **3.9.x**, without automatically accepting Maven 4 before it has been tested.
- Require the **JDK running Maven** to be Java 17 or newer.
- Accept only `quality.channel` values of `dev`, `ci`, or `release`.
- Require the file `policy/BUILD-POLICY.md` to exist in the repository.
- Disallow the artifact `commons-codec:commons-codec` in the demo's dependency tree (this is **an illustrative policy only**, not a claim that the library has vulnerabilities).
- When building an actual release version, you can add a condition **forbidding SNAPSHOTs**.

By binding the `enforcer:enforce` goal to the `validate` phase, these conditions are checked **before the compile, test, and package steps** in the standard Maven lifecycle.

However, it is important to understand a key limitation:

> **Enforcer decides acceptable build conditions according to the rules you have configured; Enforcer does not prove code correctness, does not replace tests/coverage/static analysis, does not scan CVEs on its own, and does not by itself certify that an artifact is safe to deploy.**

This lesson uses **Maven Enforcer Plugin 3.6.3**, Maven **3.9.x**, Java **17+**, Maven Compiler Plugin 3.13.0, Surefire Plugin 3.5.2, JAR Plugin 3.4.2, and JUnit Jupiter 5.11.4. The examples and rule limitations are verified against the official Enforcer 3.6.3 documentation.

### Learning Objectives

After this lesson, you will be able to:
1. Explain what the Enforcer Plugin checks and when it runs.
2. Write measurable **build acceptance criteria**, instead of a vague requirement like "the build must be clean."
3. Configure `requireMavenVersion`, `requireJavaVersion`, `requireProperty`, `requireFilesExist`, and `bannedDependencies`.
4. Understand Maven version ranges, property regexes, dependency coordinates, and transitive scope.
5. Distinguish `fail`, `failFast`, `level=WARN`, `skip`, and `failIfNoRules`.
6. Set up a complete Java 17/JUnit 5 project, run a passing baseline test, and intentionally trigger rule violations.
7. Evaluate `dependencyConvergence`, `requireUpperBoundDeps`, `requirePluginVersions`, `requireReleaseVersion`, and `requireReleaseDeps` within their proper scope.
8. Place policies in a parent/multi-module Maven Reactor without accidentally skipping checks in child modules.
9. Coordinate Enforcer with CI, Maven Wrapper, dependency analysis, tests, and the release workflow.
10. Troubleshoot rule failures, false "green" builds caused by skipping, or differences between local machines and CI.

## 2. A Quality Gate Is a Verifiable Contract

### 2.1. From Prose to Checkable Criteria

A vague requirement:

```text
The team must use an appropriate version of Maven and Java.
Bad dependencies must not be used.
CI configuration must be complete.
```

This cannot be evaluated automatically and accurately because it does not specify versions, library sets, or configuration variables. Replace it with a **build contract**:

| Acceptable Condition | How Enforcer Checks It | Violation Example |
| --- | --- | --- |
| Maven in the 3.9.x range | `requireMavenVersion` | Maven 3.8.8 or 4.0 |
| JDK used to run Maven is 17 or newer | `requireJavaVersion` | Maven running on JDK 11 |
| `quality.channel` is `dev/ci/release` | `requireProperty` with regex | `-Dquality.channel=nightly` |
| `policy/BUILD-POLICY.md` exists | `requireFilesExist` | File renamed or not checked out |
| Banned artifact does not appear | `bannedDependencies` | Adding `commons-codec:commons-codec` |
| Dependencies have consistent versions (if required by team) | `dependencyConvergence` | Two transitive paths require different versions |
| No SNAPSHOTs carried into a release | `requireReleaseDeps` and `requireReleaseVersion` | Release job receives `-SNAPSHOT` dependency/project |

This table is a **policy template**; Maven does not infer these rules automatically. You must declare them in the POM and ensure the execution actually runs in CI.

### 2.2. "Buildable" and "Releasable" Are Not the Same

This can be divided into three levels:

1. **Build eligibility:** The machine uses a valid Maven/JDK, required metadata exists, and dependency policies are not violated.
2. **Code quality:** Source compiles, unit/integration tests pass, and coverage and static checks meet published thresholds.
3. **Release readiness:** The artifact has the proper version, provenance, dependency/licensing/security status, approvals, and deployment checks.

Enforcer is very strong for **level 1** and a subset of constraints for **level 3** (for example, forbidding SNAPSHOTs, banning libraries). However, `mvn validate` alone only proves that the Enforcer rules in this phase PASS; it **does not run compile/tests/package**. To verify a deeper chain of controls, run a phase such as `mvn verify` along with the corresponding quality plugins.

## 3. How Does Enforcer Operate in the Maven Lifecycle?

### 3.1. The `enforcer:enforce` Goal

Primary goal:

```text
org.apache.maven.plugins:maven-enforcer-plugin:3.6.3:enforce
```

According to the plugin 3.6.3 metadata:
- The goal runs **once per module** on which it is executed.
- Its default binding phase is `validate`.
- It supports Maven parallel builds by goal design.
- It requires a Maven project to execute.
- It reads rule configurations under `<rules>`.

Typical lifecycle:

```text
validate              -> Enforcer checks policy
   |
generate-sources
   |
compile               -> Compiler Plugin
   |
test-compile
   |
test                  -> Surefire Plugin
   |
package               -> JAR/WAR Plugin
   |
verify                -> additional checks
   |
install / deploy      -> publish artifact when requested
```

Not every plugin is bound automatically by default. The fact that the Enforcer goal has a default phase of `validate` **does not mean Enforcer runs automatically if the POM lacks an appropriate plugin execution**.

### 3.2. Configuring an Execution

A `<build><plugins>` fragment:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>enforce-build-policy</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <rules>
            <requireMavenVersion>
                <version>[3.9.0,4.0.0)</version>
            </requireMavenVersion>
        </rules>
    </configuration>
</plugin>
```

This is only a fragment; it does not yet include `<project>`, groupId, or source files. `<phase>validate</phase>` makes the intent explicit, even though this goal already defaults to the `validate` phase. `<version>3.6.3</version>` pins the plugin version independently of the Maven runtime version checked by the rule.

Placing `<configuration>` at the **plugin level** in the example is advantageous because both the lifecycle execution and direct goal invocations can use the same policy. If you place the configuration only inside a single execution ID, invoking the goal directly will not necessarily pick up that execution's configuration; when you need to invoke a specific execution, you must understand `default-cli` or the corresponding `goal@execution` syntax.

### 3.3. Enforcer Can Stop Early, but Does Not Skip Project Model Construction

Enforcer runs during `validate`, yet Maven still has to read and build the effective POM, resolve the plugins needed to run the goal, and perform initialization steps before any rule is executed. If the POM XML is malformed, the parent cannot be resolved, a plugin cannot be downloaded, or Maven runs on a JDK **that fails to start**, an error may appear **before any Enforcer message**.

For example, `requireJavaVersion` requires JDK 17, but the Maven plugin/runtime may fail to start on an overly old JRE; Enforcer cannot "rescue" a failed bootstrap. Similarly, `bannedDependencies` may trigger dependency resolution and fail due to repository/network issues rather than a banned dependency.

**Never promise that every build failure will appear under an Enforcer label.** Distinguish between Maven initialization issues, rule violations, and compile/test/package phase failures.

## 4. Maven Version Ranges and Environment Rules

### 4.1. requireMavenVersion

`requireMavenVersion` uses **Enforcer version range** syntax. Some examples:

| Range | Meaning |
| --- | --- |
| `[3.9.0,)` | Maven 3.9.0 or newer |
| `[3.9.0,4.0.0)` | From 3.9.0 up to, but excluding, 4.0.0 |
| `[3.9.11]` | Only Maven 3.9.11 |
| `(,4.0.0)` | Any version strictly lower than 4.0.0 |
| `(3.9.0,)` | Greater than 3.9.0, excluding 3.9.0 |

Square brackets `[` or `]` denote **inclusive** bounds; parentheses `(` or `)` denote **exclusive** bounds. Enforcer syntax has a notable adjustment: a single bare value like `3.9.0` is interpreted as a **minimum version**, rather than "Maven prefers 3.9.0 as a recommended version" as in some other Maven version constraint contexts. When writing policies, use explicit brackets to avoid ambiguity.

Example:

```xml
<requireMavenVersion>
    <version>[3.9.0,4.0.0)</version>
    <message>Build nay chi duoc chay voi Maven 3.9.x.</message>
</requireMavenVersion>
```

Locking the Maven major version is a **project compatibility decision**, not a claim that Maven 4 is bad. Once CI has been tested on Maven 4, the range can be widened accordingly.

### 4.2. requireJavaVersion

```xml
<requireJavaVersion>
    <version>[17,)</version>
    <message>Can JDK 17 tro len de build.</message>
</requireJavaVersion>
```

This rule checks the **Java runtime actually running Maven**. It is not equivalent to:
- `maven.compiler.release=17`: instructs the compiler to emit code targeting Java 17 API/bytecode;
- a `java.version` property defined by a framework/parent: takes effect only when a plugin is configured to use it;
- a separate Java toolchain: can use a compiler JDK different from the JDK running Maven;
- the actual JVM in production: determined by the deployment environment.

For example, if `mvn -version` prints Java 21 and the Compiler Plugin has `<release>17</release>`: `requireJavaVersion [17,)` PASSes, and the source compiles to a Java 17 target. However, that **does not guarantee all selected dependency JARs are Java 17-compatible**, because a library could be compiled to newer bytecode. Enforcer 3.6.3 adds built-in rules related to bytecode versions; when applying them, read the rule documentation and verify at runtime.

### 4.3. requireJavaVendor, requireOS, and Portability

Enforcer also provides `requireJavaVendor`/`requireOS`. Apply them only if the product **genuinely** requires a specific vendor, OS family, or architecture. A pure Java library should generally not forbid Windows or Linux just because the development team happens to use one OS.

If you must build a native component on Linux x86_64, an OS rule can be a reasonable condition. Do not lock the OS unnecessarily for projects that do not need it, to avoid breaking local developer workflows. Document the rationale and scope in the policy README.

## 5. Checking Properties and Required Files

### 5.1. requireProperty and Regex

Enforcer `requireProperty` accepts these parameters:
- `property`: name of the Maven property to check.
- `message`: message when the property is missing.
- `regex`: Java regular expression to validate the value.
- `regexMessage`: message when the value does not match the pattern.

The regex is applied to the **entire value** (like a full match), not just a substring. Example:

```xml
<requireProperty>
    <property>quality.channel</property>
    <message>quality.channel phai duoc khai bao.</message>
    <regex>dev|ci|release</regex>
    <regexMessage>Chi chap nhan dev, ci hoac release.</regexMessage>
</requireProperty>
```

The value `ci` PASSes; `staging` FAILs; `ci-extra` FAILs. Here `^...$` anchors are optional because regex matching already checks the whole value, though you may add them if the team wants to make it explicit.

**Note:** A property used to describe a channel **does not by itself prove that the project meets release standards**. If `quality.channel=release` is just a variable, passing `-Dquality.channel=release` can satisfy the property rule without guaranteeing that tests, dependencies, Git tags, snapshot rules, or approvals pass. A real release policy needs additional checks in the POM/CI.

### 5.2. CLI Properties and POM Properties

If the POM has:

```xml
<properties>
    <quality.channel>dev</quality.channel>
</properties>
```

then by default `mvn validate` PASSes when the other rules pass. The command:

```bash
mvn -Dquality.channel=nightly validate
```

passes the Maven user property `quality.channel=nightly` into the session; against the regex above, Enforcer reports FAIL. The command:

```bash
mvn -Dquality.channel=ci validate
```

PASSes the property rule.

This provides a sensible default for local development while still allowing CI to pass a meaningful channel. Never put credentials in properties that get printed to Enforcer logs; sensitive values should be managed via secret stores/CI controls and excluded from example lessons.

### 5.3. requireFilesExist: Checking File Existence, Not File Quality

```xml
<requireFilesExist>
    <files>
        <file>${project.basedir}/policy/BUILD-POLICY.md</file>
    </files>
    <message>Thieu policy/BUILD-POLICY.md trong project.</message>
</requireFilesExist>
```

`requireFilesExist` checks whether the required file path exists. By default **every file** in the list must exist; the `satisfyAny=true` option allows accepting just one file when a policy requires "A or B."

**Do not use `requireFilesExist` in the `validate` phase to require a file that is only generated in the `package` phase** — that file does not exist yet during a clean build. The rule would be misconfigured even though the normal pipeline is completely valid. For generated files, place the check in a phase after the file is created or choose a different rule.

File existence **does not guarantee valid contents**. If you need to verify checksums, prescribed contents, or schemas, look at the built-in `requireFileChecksum`/`requireTextFileChecksum` rules and dedicated plugins; even an empty Markdown file can pass `requireFilesExist`.

### 5.4. Environment-Specific Values

Some policies should not place `requireProperty` on every build. For example, only a production deployment requires:
- deployment environment identifier;
- credentials supplied by a secret manager;
- internal artifact repository URL;
- release approval ID.

If you enforce these conditions on every local `mvn validate`, developers cannot run offline unit tests. Separate the **core build policy** from the **release/deploy policy** using Maven profiles, CI jobs, or rule levels, while ensuring that a release profile cannot be accidentally omitted on an official release job.

## 6. bannedDependencies: Excluding Artifacts from the Dependency Tree

### 6.1. Basic Configuration

```xml
<bannedDependencies>
    <searchTransitive>true</searchTransitive>
    <excludes>
        <exclude>commons-codec:commons-codec</exclude>
    </excludes>
    <message>Demo policy: commons-codec khong duoc phep.</message>
</bannedDependencies>
```

This rule inspects the dependency graph and FAILs if any artifact matches `excludes`. `searchTransitive=true` (the default) also checks dependencies pulled in indirectly by other dependencies. You can set it to `false` when you only want to check direct dependencies, but doing so will **miss a banned library if it enters via a transitive path**.

**The choice of `commons-codec:commons-codec` is strictly for demonstration.** Do not infer that this library currently has CVEs or must be banned in every project. In practice, an organization should define a denylist with documented rationale, scope, and approved alternatives, and maintain it alongside policy/SCA reviews.

### 6.2. Coordinates Used in bannedDependencies

The 3.6.3 documentation describes the format:

```text
groupId[:artifactId][:version][:type][:scope][:classifier]
```

Wildcards can be used in each segment. Example:

```xml
<excludes>
    <exclude>com.example:old-library</exclude>
    <exclude>org.example:legacy-*:[1.0,2.0)</exclude>
</excludes>
```

**Note the difference from Shade `artifactSet`:** In `bannedDependencies`, the third segment is **version**, not type/classifier as in Shade patterns. A mistyped rule format can fail to ban the intended artifact. Always check the documentation for **the exact rule** you are using.

For version patterns:
- `com.example:lib:1.2` in Enforcer `bannedDependencies` means banning version **1.2 and above** according to the rule's documented syntax, not simply that single exact version.
- `com.example:lib:[1.2]` is an example matching only **version 1.2**.
- `com.example:lib:[1.2,2.0)` can be used for a version interval.

Avoid vague policies like "block all old versions" without clear version bounds.

### 6.3. `includes` in bannedDependencies Is Not a Maven Dependency Whitelist

In the `bannedDependencies` rule:
- `excludes`: **the banned set**.
- `includes`: **exceptions to the banned set**.

If an artifact does not match any exclude, listing it in `includes` **does not require** it to be used or present. This differs from Shade Plugin's `artifactSet.includes` and certain other plugin filters.

Example:

```xml
<bannedDependencies>
    <excludes>
        <exclude>org.example:legacy-*</exclude>
    </excludes>
    <includes>
        <include>org.example:legacy-compat:[2.0]</include>
    </includes>
</bannedDependencies>
```

When a policy allows `legacy-compat:2.0` as an exception, document the reason, expiration date, and tests. Do not use overly broad wildcards or includes that inadvertently disable the entire exclude list.

### 6.4. The bannedDependencies Rule Is Not a Vulnerability Scanner

Enforcer checks **coordinates and versions against patterns you configure**. It does not fetch a CVE database, analyze licenses, verify provenance/SBOMs, or determine whether a library is exploitable. For supply-chain security, combine it with:
- appropriate dependency scanning / SCA;
- SBOM generation and vulnerability monitoring;
- license compliance;
- repository allowlists and checksum/signature verification;
- upgrade and dependency tree reviews.

Enforcer is a **policy enforcement** layer, not a threat intelligence system.

## 7. How Do dependencyConvergence and requireUpperBoundDeps Differ?

### 7.1. Dependency Convergence

Suppose the graph contains:

```text
your-app
  ├── library-A -> common-lib:1.0
  └── library-B -> common-lib:2.0
```

`dependencyConvergence` requires all dependency paths to agree on the same version of an artifact, rather than simply accepting whatever final version Maven selects while branches still disagree. If dependency mediation/management has not made the graph converge, the rule can fail.

Example configuration:

```xml
<dependencyConvergence/>
```

Add this rule when the team wants strict control over transitive version disagreements, and resolve mismatches through `dependencyManagement` or upgrading dependencies. Do not disable the rule with a giant ignore list just to keep the build green.

### 7.2. Upper Bound Dependencies

`requireUpperBoundDeps` checks that the resolved dependency version is **not lower than the highest version requested along any relevant transitive path**.

Example:
- Library A requires `common-lib` 1.0.
- Library B requires `common-lib` 2.0.
- Maven actually selects `common-lib` 1.0 because of nearest-wins.
- The upper-bound rule FAILs because the selected version is lower than 2.0.

If Maven selects `common-lib` 2.0, the upper-bound requirement can PASS **even when the declared paths still disagree**; a convergence policy may still require further alignment. That is the distinction between the two rules.

Configuration:

```xml
<requireUpperBoundDeps/>
```

The built-in rule documentation states that `excludedScopes` defaults to `test` and `provided`. If the team needs to check those scopes as well, configure them accordingly. Conversely, `dependencyConvergence` has different options; do not copy all excludes directly and assume they share identical semantics.

### 7.3. Which Rule Fits Best?

- **requireUpperBoundDeps:** appropriate when you want to prevent the resolved version from being **lower** than what another dependency requires.
- **dependencyConvergence:** appropriate when you want **all paths** to use the exact same version to reduce ambiguity and improve consistency.
- **bannedDependencies:** removes disallowed versions/artifacts per policy.
- **Maven `dependencyManagement`/BOM:** the mechanism that **controls version selection**; the rules primarily **verify** that decision.

Combine them with clear justification, especially in large graphs with multiple valid versions. When a rule fails, inspect all dependency paths in the report rather than blindly inserting an exclusion.

## 8. Other Useful Built-In Rules

| Rule | Condition Controlled | When to Use? |
| --- | --- | --- |
| `requirePluginVersions` | Plugins must have controlled versions | When reproducible builds across Maven runtimes are desired |
| `banDuplicatePomDependencyVersions` | Avoid duplicate dependency declarations in a POM | Prevent model maintenance mistakes |
| `requireReleaseVersion` | Project is not a SNAPSHOT | Release pipeline |
| `requireReleaseDeps` | Dependencies contain no SNAPSHOTs per options | Release pipeline |
| `requireSameVersions` | A group of dependencies/plugins share the same version | Align plugins from the same ecosystem |
| `requireNoRepositories` | Control repositories declared in POM | Enterprises using centralized settings/mirrors |
| `bannedRepositories` | Block disallowed repository URLs | Supply-chain policy |
| `requireProfileIdsExist` | Profiles specified on CLI actually exist | Prevent silent typos in profile names |
| `requireActiveProfile` | A required profile is active | Jobs relying on profile-based policies |
| `requireEnvironmentVariable` | Required environment variable exists | Deployment jobs requiring an environment flag |
| `reactorModuleConvergence` | Best practices for multi-module reactors | Monorepos with multiple parents/modules |
| `requireJavaVendor` | Valid JDK vendor | When a product is certified for a specific vendor |

### 8.1. requirePluginVersions Is Not the Same as Pinning the Maven Version

When using `requirePluginVersions`, it checks the versions of plugins in `<plugins>`, `<pluginManagement>`, and parent POMs, depending on configuration. By default `banMavenDefaults=true` can require you to declare **even lifecycle plugins** that Maven provides defaults for via the super POM/lifecycle. Consequently, on a simple sample project, enabling this rule with defaults may surface extra violations unrelated to the current lesson.

A lighter configuration:

```xml
<requirePluginVersions>
    <banLatest>true</banLatest>
    <banRelease>true</banRelease>
    <banSnapshots>true</banSnapshots>
    <banMavenDefaults>false</banMavenDefaults>
</requirePluginVersions>
```

This is an **optional supplemental fragment**, not part of the main runnable POM. `banMavenDefaults=false` permits certain default plugin versions from Maven/lifecycle; if an organization requires strict reproducibility, keep it `true` and declare all versions explicitly. Understand the difference between an explicit **plugin declaration** and a plugin selected indirectly via lifecycle mapping.

### 8.2. requireReleaseVersion and requireReleaseDeps

These two rules are not the same:

```xml
<requireReleaseVersion/>
<requireReleaseDeps>
    <searchTransitive>true</searchTransitive>
</requireReleaseDeps>
```

- `requireReleaseVersion`: the current project must not have a `*-SNAPSHOT` version; by default it can also check parent snapshots depending on options.
- `requireReleaseDeps`: the dependency graph must not contain SNAPSHOT dependencies; `searchTransitive` defaults to `true`. There is an `onlyWhenRelease` option to apply it only when the project version is a release.

**Important:** The demo project has version `1.0.0-SNAPSHOT`. If you add `requireReleaseVersion` to the core policy of the runnable POM, the baseline `mvn validate` will FAIL as designed. That is why the main section omits release-only checks; they belong in a separate release profile/job.

If an illustrative release profile is needed:

```xml
<profiles>
    <profile>
        <id>release-policy</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-enforcer-plugin</artifactId>
                    <version>3.6.3</version>
                    <executions>
                        <execution>
                            <id>enforce-release</id>
                            <phase>validate</phase>
                            <goals>
                                <goal>enforce</goal>
                            </goals>
                            <configuration>
                                <rules>
                                    <requireReleaseVersion/>
                                    <requireReleaseDeps>
                                        <searchTransitive>true</searchTransitive>
                                    </requireReleaseDeps>
                                </rules>
                            </configuration>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

This is an **additional snippet placed inside `<project>`**, not a complete POM. When adding it to the main POM, make sure execution IDs and plugin configurations do not merge in a way that accidentally runs the core rules twice. Inspect the effective POM to see the actual result. Running `mvn -Prelease-policy verify` on a SNAPSHOT project version **is expected to fail**, precisely because the version is not a release yet. Never change the version solely to pass and then call the artifact ready for release: CI must still check tests, artifacts, and release permissions.

### 8.3. EnforceBytecodeVersion: Checks Different from requireJavaVersion

Enforcer 3.6.3 includes rules to check the bytecode version of dependencies. This addresses a different risk class from `requireJavaVersion` (the JDK running Maven) and `maven.compiler.release` (the project's own compiled bytecode). When applying it, read the 3.6.3 documentation to configure the appropriate bytecode target and ignored artifacts.

In the simple Java 17/JUnit 5 example, the bytecode rule is omitted to avoid imposing implicit constraints on transitive dependency versions. When an application must run on JRE 17 while being built on a newer JDK, dependency bytecode checking is well worth considering.

## 9. Complete Maven 3.9 / Java 17 Example: Build Acceptance Policy

### 9.1. Directory Structure

```text
enforcer-policy-lab/
├── pom.xml
├── policy/
│   └── BUILD-POLICY.md
└── src/
    ├── main/
    │   └── java/com/example/quality/App.java
    └── test/
        └── java/com/example/quality/AppTest.java
```

The project is a plain Java JAR, requiring no Spring Boot, Docker, database, or external services. Tests use JUnit Jupiter. The policy file is a required input for the `requireFilesExist` rule; missing this file causes `validate` to FAIL.

### 9.2. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>enforcer-policy-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <quality.channel>dev</quality.channel>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>enforce-build-policy</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <fail>true</fail>
                    <failFast>false</failFast>
                    <failIfNoRules>true</failIfNoRules>
                    <rules>
                        <requireMavenVersion>
                            <version>[3.9.0,4.0.0)</version>
                            <message>Use Maven 3.9.x for this build.</message>
                        </requireMavenVersion>

                        <requireJavaVersion>
                            <version>[17,)</version>
                            <message>Use Java 17 or newer to run Maven.</message>
                        </requireJavaVersion>

                        <requireProperty>
                            <property>quality.channel</property>
                            <message>quality.channel must be configured.</message>
                            <regex>dev|ci|release</regex>
                            <regexMessage>Allowed: dev, ci, release.</regexMessage>
                        </requireProperty>

                        <requireFilesExist>
                            <files>
                                <file>${project.basedir}/policy/BUILD-POLICY.md</file>
                            </files>
                            <message>Missing policy/BUILD-POLICY.md.</message>
                        </requireFilesExist>

                        <bannedDependencies>
                            <searchTransitive>true</searchTransitive>
                            <excludes>
                                <exclude>commons-codec:commons-codec</exclude>
                            </excludes>
                            <message>Demo policy bans commons-codec.</message>
                        </bannedDependencies>
                    </rules>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why is this POM valid and runnable?**

1. `groupId/artifactId/version/packaging` are valid for a Maven JAR project.
2. `maven.compiler.release=17` tells the compiler to target Java 17; the JDK running Maven must be Java 17+ for the rule to PASS.
3. JUnit Jupiter is in `scope=test`, and the application code needs no production dependencies.
4. Maven Compiler, Surefire, and JAR plugins all have pinned versions.
5. Enforcer **3.6.3** has an execution binding `enforce` to the `validate` phase. Therefore `mvn validate`, `mvn test`, or `mvn verify` must all pass this gate.
6. `<fail>true</fail>` keeps rule violations at ERROR level, failing the Maven build.
7. `<failFast>false</failFast>` allows the plugin to collect multiple rule violations in a single run instead of stopping at the first failure.
8. `<failIfNoRules>true</failIfNoRules>` prevents false-green builds if all rules are accidentally removed from the execution.
9. `requireFilesExist` points to a file inside the project itself, independent of the shell's current working directory via relative paths.
10. The rule bans Commons Codec, while the only declared dependency is JUnit Jupiter; the project does not use Codec in code, so the baseline has no violation.
11. The configuration is placed at the plugin level so it can be reused when invoking the goal directly on the same Maven project.
12. `quality.channel=dev` is merely the lesson's default value, not evidence of passing real release controls.

### 9.3. `policy/BUILD-POLICY.md`

Create the file:

```markdown
# Build acceptance policy

The default build must satisfy these conditions:

- Maven runtime: 3.9.x.
- Java runtime used by Maven: 17 or newer.
- quality.channel: dev, ci, or release.
- Disallowed dependency in this example: commons-codec:commons-codec.
- Validation rules run before compilation.
- A successful release requires additional testing and approval gates.
```

This is a real file that must be created alongside the project, not just a name in the POM. In larger projects, build policy details can be kept in version-controlled documentation; changes to the file and the POM should be reviewed together because Enforcer only checks **existence**, and does not automatically compare the two lists.

If the file is deleted or renamed, `mvn validate` FAILs even when the Java source is unchanged.

### 9.4. `src/main/java/com/example/quality/App.java`

```java
package com.example.quality;

public final class App {
    private App() {
    }

    public static String greeting(String name) {
        if (name == null || name.isBlank()) {
            return "Hello, guest";
        }
        return "Hello, " + name.strip();
    }

    public static void main(String[] args) {
        System.out.println(greeting(" Maven "));
    }
}
```

The code uses `String.isBlank()` and `String.strip()`, which are available in Java 17. It has no filesystem, HTTP, clock, or environment variable dependencies, so stdout is deterministic. This is real application source code, independently compilable with Java 17; Enforcer only decides whether the build is permitted to reach the compiler.

### 9.5. `src/test/java/com/example/quality/AppTest.java`

```java
package com.example.quality;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class AppTest {
    @Test
    void normalizesWhitespace() {
        assertEquals("Hello, Maven", App.greeting(" Maven "));
    }

    @Test
    void returnsGuestForBlankInput() {
        assertEquals("Hello, guest", App.greeting("  "));
    }
}
```

Surefire Plugin 3.5.2 supports JUnit Jupiter; classes with the `Test` suffix are discovered by convention. Neither test method depends on network or external resources. They help distinguish the two gates:
- `validate` checks Enforcer conditions.
- `test` checks business logic.

Running `mvn validate` does not run these two tests; running `mvn test` or `mvn verify` runs them.

### 9.6. Baseline: Check the Environment Then Build

In the `enforcer-policy-lab` directory:

```bash
mvn -version
java -version
mvn validate
mvn clean verify
```

With Maven 3.9.x, Maven running on JDK 17+, the policy file present, `quality.channel=dev`, and no Commons Codec in the graph:
- Enforcer rules PASS at `validate`.
- Java code is compiled.
- Surefire runs **2 tests**, **0 failures/errors/skipped**.
- The JAR is created at `target/enforcer-policy-lab-1.0.0-SNAPSHOT.jar`.
- Maven finishes with `BUILD SUCCESS` when no other errors occur.

Expected summary shape (not the full Maven console output):

```text
Enforcer: all configured ERROR rules passed
Surefire: Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

The Enforcer line above is **paraphrased**, not guaranteed to be printed verbatim by Maven since goal formatting and logging can vary across environments. In real logs, inspect the execution ID `enforce-build-policy` and rule output.

### 9.7. Running the Code After Building

```bash
java -cp target/classes com.example.quality.App
```

**Exact stdout:**

```text
Hello, Maven
```

Do not use `java -jar target/enforcer-policy-lab-1.0.0-SNAPSHOT.jar` expecting to run an entry point: the POM does not declare a `Main-Class` manifest entry. Use `java -cp` as shown above. The output shows that the code runs correctly, **not by itself proving the Maven/Java policy**; that part was verified by Enforcer during the build.

### 9.8. Quick Test of Only the Quality Gate

```bash
mvn validate
```

This command executes fewer steps than `mvn verify`, making it useful for checking rules early before long build jobs. It may still need to resolve plugins/dependencies and will not necessarily run offline if the repository/cache is incomplete. A `mvn validate` PASS only means **the rules bound to `validate` passed**, not that Java code compiled or tests ran.

## 10. Four Violation Experiments and Proper Fixes

Each experiment below is **an intentional modification**, not part of the final clean POM. Perform each experiment individually, observe the failure, and **restore** the baseline state before moving on to the next one.

### 10.1. Wrong Property: quality.channel=nightly

```bash
mvn -Dquality.channel=nightly validate
```

Because the regex only accepts `dev|ci|release`, Enforcer `requireProperty` FAILs and Maven returns a nonzero exit code. A message such as this may appear:

```text
Allowed: dev, ci, release.
```

This is the `regexMessage` declared in the POM, not a guarantee that the entire log consists of that exact line. **The fix** is not to disable Enforcer, but to pass a valid channel:

```bash
mvn -Dquality.channel=ci validate
```

If real policy actually permits `nightly`, update the regex and policy documentation through code review, then verify that CI behavior for the other channels remains correct.

### 10.2. Missing Policy File

Temporarily rename or move `policy/BUILD-POLICY.md` out of the required path (be sure to restore it immediately after testing). Run:

```bash
mvn validate
```

`requireFilesExist` FAILs because the file no longer exists. The fix is to **restore the file to its proper path** or change the policy with approval; do not create an empty dummy file to bypass a requirement that actually expects real content.

If the file is genuinely generated only in a later phase, then requiring `requireFilesExist` during `validate` is a design mistake. Change the phase or how the file is generated; do not disable the entire quality gate.

### 10.3. Adding a Banned Dependency to the POM

Temporarily add to `<dependencies>`:

```xml
<dependency>
    <groupId>commons-codec</groupId>
    <artifactId>commons-codec</artifactId>
    <version>1.17.1</version>
</dependency>
```

Run:

```bash
mvn validate
```

`bannedDependencies` is expected to FAIL because the GAV matches `commons-codec:commons-codec`. If a network or repository error occurs beforehand, that is not evidence that Enforcer checked the rule; make sure dependency resolution succeeds before drawing conclusions.

**Fix for the demo:** remove the dependency you just added. For a real project, first verify why the artifact is needed, whether an approved alternative exists, and whether the denylist is overly broad. Do not spoof an `artifactId`, arbitrarily exclude transitive dependencies, or disable the rule just to turn the build green.

### 10.4. Maven or JDK Out of Range

If `mvn -version` shows Maven 3.8.8 or Maven 4, `requireMavenVersion [3.9.0,4.0.0)` rejects it. If Maven runs on JDK 11, `requireJavaVersion [17,)` rejects it.

**Do not spoof the real JDK with `-Djava.version=17`.** The rule checks the runtime Maven uses; overriding a project property does not change the running JVM. Fix this by:
- using a Maven Wrapper pointing to a supported Maven distribution, or installing a compatible Maven version;
- configuring `JAVA_HOME`/toolchain/CI image with the right JDK;
- running `mvn -version` again to verify.

Keep in mind that Maven/plugins may fail during bootstrap before Enforcer even runs if the runtime is too old. That is still a failed build, but diagnosis must inspect the root error.

## 11. fail, failFast, WARN, skip, and failIfNoRules

### 11.1. fail=true: ERROR Violations Fail the Build

```xml
<fail>true</fail>
```

This is the default in goal 3.6.3. When at least one ERROR-level rule fails, Enforcer reports an error and the Maven build FAILs. This is the right setting for **mandatory policies**.

You can pass:

```bash
mvn -Denforcer.fail=false validate
```

This parameter causes violations to be logged as warnings instead of failing the build according to plugin behavior. **This is a diagnostic override**, not something to default in release CI, because it prevents the policy from blocking artifacts.

### 11.2. failFast=false: Report Multiple Errors at Once

```xml
<failFast>false</failFast>
```

This option tells Enforcer to continue running remaining rules to collect multiple violations in a single execution, helping developers fix several issues at once. If `failFast=true`, the plugin stops after the first rule that does not PASS. Do not confuse Enforcer's `failFast` with the Maven Reactor option `--fail-fast`/`-ff`; the two parameters operate at different levels.

Example:

```bash
mvn -Denforcer.failFast=true validate
```

This can be useful for isolating issues, though it does not turn a bad rule into a good one.

### 11.3. level=WARN Applies Only to That Rule

Individual rules can set:

```xml
<requirePluginVersions>
    <level>WARN</level>
    <banMavenDefaults>false</banMavenDefaults>
</requirePluginVersions>
```

At WARN level, violating this rule logs a warning **without failing the build**, while other rules defaulting to ERROR still block the build. This enables phased rule rollout: measure violation volume first, then promote to ERROR once the team is ready.

**Do not confuse `level=WARN` with `fail=false`:** `WARN` adjusts the severity of a single rule, whereas `fail=false` alters the goal's behavior for violations across the plugin parameter.

### 11.4. skip and CI Protection Risks

```bash
mvn -Denforcer.skip=true verify
```

`enforcer.skip` controls skipping all Enforcer checks in the goal; the build can proceed to compile/test/package **without verifying policies**. In critical CI pipelines, control who can pass flags, inspect the command line, and never use skip as a permanent workaround.

```xml
<failIfNoRules>true</failIfNoRules>
```

This defaults to `true` since Enforcer 3.2.0: if no rules are selected/configured, the goal fails. This prevents mistakes during POM refactoring where Enforcer runs without checking anything. However, if `enforcer.skip=true` is passed, the policy can still be bypassed; `failIfNoRules` is not a defense against every bypass.

### 11.5. Selecting Rules by ID or Name

Enforcer 3.6.3 supports user properties `enforcer.rules` (`rulesToExecute`) and `enforcer.skipRules` (`rulesToSkip`), allowing rules to be filtered or excluded by matching names. Rules can define `ruleName` to distinguish configurations when needed. This is a helpful mechanism for debugging a specific rule, but **a release job should not arbitrarily skip mandatory policy groups**.

Do not use examples from very old Enforcer versions with a `rules` property while assuming identical behavior in 3.6.3: current docs favor `enforcer.rules`.

## 12. Multi-Module: Where Does Enforcer Run in the Maven Reactor?

### 12.1. Parent Plugin Config Can Be Inherited

Suppose we have:

```text
root (parent + aggregator, packaging=pom)
├── core-lib
├── api
└── app
```

Placing the Enforcer Plugin in `<build><plugins>` of the **parent POM** causes the plugin configuration and execution to be inherited by child modules via Maven inheritance (unless configured otherwise with `inherited=false` or different merge settings). According to the docs, the `enforcer:enforce` goal runs **per module** that has the execution. Thus, the parent can enforce JDK/Maven versions on every module, while dependency rules reflect each module's own graph.

However, `<pluginManagement>` alone **does not automatically activate the goal in every module**. It only manages versions/configuration when the plugin is used; there must be an explicit `<build><plugins>` entry or execution activation. Likewise, a root aggregator that is not the parent of the modules **does not automatically propagate rules** into child POMs.

### 12.2. requireFilesExist with project.basedir in Multi-Module Builds

A rule like:

```xml
<file>${project.basedir}/policy/BUILD-POLICY.md</file>
```

executed in module `api` resolves to `api/policy/BUILD-POLICY.md`, not the root policy file. If only the root has the policy file, child modules can FAIL even though the developer thought the path pointed to root.

There are three strategies:
1. Each module maintains its own `policy/BUILD-POLICY.md`, if the policy is genuinely per-module.
2. Use an explicit property/path pointing to the policy **at the aggregator root**, verified against your specific monorepo layout and Maven versions.
3. Run the file rule only at the root in a separate execution, while inheriting JDK/Maven/dependency rules into child modules (and ensure the root policy **actually runs** in CI).

Do not accidentally set `<inherited>false</inherited>` on **the entire Enforcer plugin** if you still want child dependencies checked. Also keep in mind that `mvn -pl :app verify` may not execute the lifecycle on the aggregator root; a quality gate **placed only on root** can be skipped during partial builds. When designing, test both the full reactor and `-pl`.

### 12.3. Per-Module Dependency Rules

`bannedDependencies` inspects the dependency graph of the module currently executing. If module `api` uses a banned library while module `app` does not depend on it directly, verify whether Enforcer executes on `api`. A command running only `-pl :app` does not inherently verify every module in the repository; modules excluded from the build have no chance to run their rules.

Therefore, a "policy PASS" result always has a **scope**: policy version, project, active modules, profiles, Maven command, and environment. In a monorepo CI setup, a full build or a module matrix makes coverage explicit.

## 13. CI: Designing Quality Gates Without False Greens

### 13.1. Three-Step Pipeline

A typical Maven pipeline can be split as:

```text
Step 1 - Policy
    mvn -B -ntp -Dquality.channel=ci validate
          |
          v
Step 2 - Code and tests
    mvn -B -ntp -Dquality.channel=ci clean verify
          |
          v
Step 3 - Artifact checks and release
    security/SBOM/license/deployment checks
    release approval, publish
```

Note that `clean verify` already includes the `validate` phase in the same invocation, so **Step 1 is optional fast feedback** if the team wants to catch policy failures early. Running both commands checks the policy twice; if latency matters, using just `clean verify` suffices.

- `-B` enables batch mode for CI.
- `-ntp` suppresses verbose download progress logs.
- `quality.channel=ci` distinguishes CI jobs from local builds.
- `mvn verify` runs through compilation/tests/package and any other configured plugins.

**Never infer release-readiness merely because `validate` PASSed.** You still need test coverage, security scanning, artifact provenance, publishing policy, and runtime verification.

### 13.2. Maven Wrapper and Enforcer Are Complementary Layers

The Maven Wrapper (`mvnw`/`mvnw.cmd`) pins the Maven distribution the repository intends to use; Enforcer `requireMavenVersion` verifies the Maven version **actually running**. They complement each other:
- The Wrapper helps developers and CI launch the configured Maven version for the project.
- Enforcer prevents builds on an unsupported Maven runtime, even if someone invokes `mvn` directly.

The Wrapper does not pin the JDK running Maven, so you still need JDK configuration/toolchains and `requireJavaVersion` where appropriate. Likewise, an Enforcer range does not automatically download or install Maven Wrapper or a JDK.

### 13.3. dev, CI, and release Profiles

One convention:
- Local dev defaults to `quality.channel=dev`, running core rules.
- CI test: `quality.channel=ci`, core rules + tests/coverage/analysis.
- CI release: `quality.channel=release`, core rules + release-only checks + security/deploy approvals.

However, **setting a channel property does not automatically activate a Maven profile** of the same name. To run release-only Enforcer rules, you must activate the profile (for example `-Prelease-policy`) or configure CI to invoke the explicit execution/goal. Do not confuse `-Dquality.channel=release` with `-Prelease-policy`.

### 13.4. Guarding Against Gate Skipping

A pipeline can be turned falsely "green" by passing:
- `-Denforcer.skip=true`;
- `-Denforcer.fail=false`;
- `<level>WARN</level>` on a mandatory rule;
- `-DskipTests` or `-Dmaven.test.skip=true` to bypass tests;
- `-pl` building only a subset of modules while claiming the whole repository PASSed;
- forgetting `-Prelease-policy`;
- reading stale snapshot JARs from a local cache.

A sound CI policy **restricts workflow edits, reviews POM changes, prevents publish jobs from bypassing required checks**, and records the exact command line, tool versions, test results, and build artifact metadata.

### 13.5. Enforcer Does Not Replace Other Quality Plugins

| Responsibility | Appropriate Component |
| --- | --- |
| Maven/JDK version, dependency denylist, required property/file | Enforcer |
| Unit/integration tests | Surefire/Failsafe |
| Coverage measurement and threshold checks | JaCoCo and CI policy |
| Formatting/style checks | Checkstyle/Spotless or equivalent |
| Static analysis | PMD/SpotBugs/Sonar or equivalent |
| Vulnerable dependency scanning | SCA/Dependency scanning and CVE data |
| SBOM generation and provenance checks | CycloneDX/SPDX tooling, signing/provenance workflows |
| Deployment/runtime testing | Integration/environment smoke tests |

Cramming all of these into a single "Enforcer check" creates a false sense of security. Treat Enforcer as **one policy layer** inside a multi-layered quality gate system.

## 14. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `mvn validate` does not run Enforcer | Missing execution, plugin only in `pluginManagement` | Put plugin in `build/plugins`, bind `enforce` |
| Enforcer says Maven version is wrong | Range excludes the running Maven version | Run `mvn -version`, use Wrapper, or review/update policy |
| Enforcer reports JDK is too old | Maven uses a different `JAVA_HOME` than expected | Check `mvn -version`, CI image/toolchain |
| `maven.compiler.release=17` but policy PASSes on JDK 21 | Expected: Maven runtime Java is >= 17 | Compiler target and runtime versions are separate checks |
| `requireProperty` FAILs even though property is in POM | CLI/profile override, full-match regex, typo in property name | Check effective POM/user properties, fix source |
| `quality.channel=nightly` FAILs | Does not match `dev|ci|release` | Pick valid channel or update policy via review |
| `requireFilesExist` FAILs in child module | `project.basedir` resolves to module, file is only at root | Fix path or per-module rule scope |
| File created in `package` is required in `validate` | Check runs too early | Change phase/check or how file is created |
| `bannedDependencies` FAILs due to transitive dep | `searchTransitive=true` | Inspect dependency tree and incoming path |
| Banned library still slips through | Wrong GAV/version/scope pattern or rule not running | Check rule docs and dependency tree |
| `includes` in banned rule doesn't enforce library presence | `includes` is only an exception to `excludes` | Use an appropriate rule instead of a pseudo-whitelist |
| `dependencyConvergence` FAILs | Two dependency paths request different versions | Use `dependencyManagement`/BOM/upgrade dependencies |
| `requireUpperBoundDeps` FAILs | Maven-resolved version is lower than transitive upper bound | Inspect dependency paths, fix version mediation |
| `requirePluginVersions` FAILs though project declares no plugins | Default lifecycle plugins unpinned, `banMavenDefaults` | Pin plugins or adjust policy intentionally |
| Enforcer runs once at root, not in modules | Plugin config not inherited or wrong activation | Check inheritance and effective POM per module |
| `mvn -pl :app verify` PASSes while another module violates | Other module outside active reactor selection | Build all required modules or use a matrix |
| Build continues despite rule reporting WARN | Rule set to `level=WARN` or `fail=false` | Switch to ERROR per quality policy |
| Build runs no rules yet passes green | Enforcer skipped, plugin unbound, or config error | Check execution logs and `failIfNoRules` |
| Direct goal invocation doesn't see rules | Config placed inside a specific execution only | Place config at plugin level or invoke the exact execution |
| `-Denforcer.skip=true` makes policy vanish | Skips all Enforcer rules | Remove flag, lock CI required checks |
| Maven fails downloading plugins before Enforcer runs | Repository/network/parent/bootstrap issue | Fix resolution before diagnosing rules |
| Build passes but tests did not run | Only `validate` ran or tests were skipped | Run `verify`, check Surefire/Failsafe reports |

### 14.1. Short Investigation Workflow

1. Run `mvn -version`; note both the Maven runtime and the JDK Maven uses.
2. Run `mvn validate`; verify whether `enforcer:enforce` executes.
3. Read the failed rule and the POM-configured message; avoid guessing from the generic `BUILD FAILURE` line.
4. Inspect `pom.xml`, the parent POM, and `help:effective-pom` to confirm effective rules, phases, and versions.
5. For properties, check whether the value comes from the POM, CLI `-D`, a Maven profile, or CI.
6. For files, verify the path resolved against `project.basedir` and the phase when the file is created.
7. For dependencies, run `dependency:tree`, trace direct/transitive paths, and adjust the graph or policy.
8. When you need to continue the build to investigate other errors, you may **temporarily** use Enforcer WARN/`fail=false` **outside the release pipeline**, clearly noting the build has not passed the gate.
9. After fixing, re-run `mvn clean verify` and verify actual tests and artifacts.
10. In multi-module projects, verify reactor scope and which modules carry the Enforcer execution.

### 14.2. Configuration Inspection Commands

```bash
mvn -version
mvn validate
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-enforcer-plugin:3.6.3" -Dgoal=enforce -Ddetail=true
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
mvn clean verify
```

`help:effective-pom` displays the POM after inheritance/profiles; `help:describe` shows goal metadata; `dependency:tree` helps diagnose artifacts. Note that when Enforcer is already FAILing at `validate`, **some commands may also trigger the policy or fail to reach later phases**, depending on how you invoke goals/lifecycle and your build environment. Do not assume every debug command bypasses Enforcer.

`mvn -X` can help inspect property resolution and the dependency graph, though debug logs may include paths, repository URLs, and credentials; redact sensitive details before sharing.

## 15. Common Misconceptions

**"Declaring the Enforcer Plugin version is enough for every build to check automatically."** False: you need a plugin goal execution in the lifecycle or a direct goal invocation.

**"Enforcer only runs when calling `mvn enforce`."** False: if `enforce` is bound to `validate`, every lifecycle command passing through `validate` triggers it.

**"requireJavaVersion verifies the bytecode emitted by the compiler."** False: it checks the JVM running Maven; bytecode target is handled by the Compiler Plugin, and dependency bytecode has a separate rule.

**"Having a build.policy file present means the build policy is properly enforced."** False: `requireFilesExist` only checks existence.

**"bannedDependencies automatically pulls CVE updates from the internet."** False: it checks configured artifact coordinates/version patterns.

**"includes in bannedDependencies is a whitelist requiring the dependency to be present."** False: `includes` only carves exceptions out of `excludes`.

**"`-Denforcer.skip=true` is how you fix a policy error."** False: that disables the check without fixing the root cause.

**"`level=WARN` still blocks releases."** False: WARN warns without failing the build from that rule.

**"`failFast=false` means the policy won't fail."** False: it only allows checking additional rules; if any ERROR exists, `fail=true` still fails the build.

**"`mvn validate` PASS means code and tests pass."** False: `validate` does not compile code or run tests by default.

**"Enforcer in the root POM always checks all modules regardless of `-pl`."** False: inheritance and reactor selection both matter.

**"requireReleaseVersion and requireReleaseDeps are the same thing."** False: one checks the project's own version, while the other checks SNAPSHOT dependencies.

## 16. Self-Check Exercises

**Exercise 1 — Environment gate.** Maven 3.8.8, JDK 17: do `requireMavenVersion [3.9.0,4.0.0)` and `requireJavaVersion [17,)` both PASS? **No**, Maven version FAILs even though JDK PASSes.

**Exercise 2 — Property regex.** With `quality.channel=dev|ci|release`, is `-Dquality.channel=staging` accepted? **No**.

**Exercise 3 — Maven 4.** POM requires `[3.9.0,4.0.0)`. Does Maven 4.0.0 PASS? **No**, the 4.0.0 bound is exclusive.

**Exercise 4 — Phase.** Why bind environment rules to `validate`? **Fail early** before compile/test/package, saving wasted build effort.

**Exercise 5 — File.** Does `requireFilesExist` checking `policy/BUILD-POLICY.md` prove the Markdown contains legally valid content? **No**, it only checks existence.

**Exercise 6 — Transitive.** The POM does not declare Commons Codec directly, but another dependency pulls it in. With `searchTransitive=true`, does `bannedDependencies` catch it? **Yes**, if the artifact resolves in the checked graph and matches the exclude pattern.

**Exercise 7 — Ignoring flags.** Does `mvn verify -Denforcer.skip=true` succeeding prove Enforcer PASSed? **No**, Enforcer was skipped.

**Exercise 8 — WARN.** A `level=WARN` rule fails while all ERROR rules PASS. Must the build FAIL? **No**, a warning does not fail the build.

**Exercise 9 — failFast.** Does `failFast=false` mean errors are ignored? **No**; it simply allows collecting more violations.

**Exercise 10 — Release.** Project version is `1.0.0-SNAPSHOT`, and `requireReleaseVersion` is enabled. Result? **FAIL** as required by policy; change to a release version and run remaining checks before publishing.

**Exercise 11 — Dependency conflict.** The graph requires `lib:1.0` and `lib:2.0`, and Maven picks `lib:1.0`. Which rule catches picking below the upper bound? **`requireUpperBoundDeps`**.

**Exercise 12 — Convergence.** If Maven selects `lib:2.0` while branches still declare different versions, must `requireUpperBoundDeps` and `dependencyConvergence` yield the same result? **No**.

**Exercise 13 — Multi-module.** The parent rule uses `${project.basedir}/policy/...`, while the file exists only at root. What happens when the rule is inherited by child modules? **The file path resolves inside each child module**, and can FAIL if missing there.

**Exercise 14 — Tests.** `mvn validate` PASSes, `mvn verify` FAILs at a JUnit test. Is this contradictory? **No**: they are two distinct quality gate layers.

**Exercise 15 — Maven initialization.** The parent POM fails to resolve so Enforcer never runs. Can this accurately be called an Enforcer rule failure? **Not accurately**; it is a model-building/resolution failure before Enforcer, even though the overall build status is FAILED.

## 17. Checklist for Adopting Maven Enforcer in a Real Project

- [ ] Defined each **acceptance condition** as a measurable/checkable requirement.
- [ ] Selected and pinned the Maven Enforcer Plugin version.
- [ ] Declared `<executions><execution><goal>enforce</goal>` inside `<build><plugins>`.
- [ ] Verified the goal runs in `validate` or a phase matching the data being checked.
- [ ] Separated Maven runtime, JDK runtime, and Java compiler release conditions.
- [ ] Used explicit version ranges without accidentally excluding supported Maven/JDK releases.
- [ ] Checked regex/property values from POMs, profiles, and CLI in CI.
- [ ] Verified `requireFilesExist` paths in each module and when files are generated.
- [ ] Defined dependency denylists with rationale and appropriate `searchTransitive` settings.
- [ ] Distinguished version graph convergence, upper-bound checks, and dependency mediation.
- [ ] Controlled `fail`, `failFast`, `failIfNoRules`, `level`, and disallowed skip flags in mandatory CI.
- [ ] When using a parent POM, verified inheritance and `pluginManagement` activation.
- [ ] When using `-pl`/multi-module builds, verified which modules are checked.
- [ ] Separated development policies from release-only policies.
- [ ] Ran `mvn clean verify` to verify code/tests rather than stopping at `validate`.
- [ ] Included SCA/security/license/SBOM and runtime tests when required by the system.
- [ ] Used Maven Wrapper/CI images appropriately rather than relying solely on Enforcer.
- [ ] Tested at least one PASS case and one FAIL case for the rules.
- [ ] Protected CI workflows against skipping rules or reporting false "green builds" when gates are bypassed.
- [ ] Planned maintenance for version ranges, denylists, and plugin versions when upgrading Maven/JDK.

**Conclusion:** The Maven Enforcer Plugin turns **environment, configuration, and dependency** requirements into a gate deciding whether a build may proceed. What matters is not the number of rules, but **clearly written conditions, the right lifecycle phase, actionable error messages, no CI bypasses**, and pairing it with other quality controls such as tests, coverage, security scanning, and release approvals. A passing `mvn validate` is an **initial entry gate**, not a certificate that the product is ready to ship.

### Official Documentation

- [Apache Maven Enforcer Plugin 3.6.3 — Usage](https://maven.apache.org/enforcer/maven-enforcer-plugin/usage.html)
- [Apache Maven Enforcer Plugin 3.6.3 — enforcer:enforce](https://maven.apache.org/enforcer/maven-enforcer-plugin/enforce-mojo.html)
- [Apache Maven Enforcer — Built-In Rules](https://maven.apache.org/enforcer/enforcer-rules/index.html)
- [Require Maven Version](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html)
- [Require Java Version](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html)
- [Enforcer Version Range Specification](https://maven.apache.org/enforcer/enforcer-rules/versionRanges.html)
- [Require Property](https://maven.apache.org/enforcer/enforcer-rules/requireProperty.html)
- [Require Files Exist](https://maven.apache.org/enforcer/enforcer-rules/requireFilesExist.html)
- [Banned Dependencies](https://maven.apache.org/enforcer/enforcer-rules/bannedDependencies.html)
- [Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html)
- [Require Upper Bound Dependencies](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html)
- [Require Plugin Versions](https://maven.apache.org/enforcer/enforcer-rules/requirePluginVersions.html)
- [Require Release Version](https://maven.apache.org/enforcer/enforcer-rules/requireReleaseVersion.html)
- [Require Release Dependencies](https://maven.apache.org/enforcer/enforcer-rules/requireReleaseDeps.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
