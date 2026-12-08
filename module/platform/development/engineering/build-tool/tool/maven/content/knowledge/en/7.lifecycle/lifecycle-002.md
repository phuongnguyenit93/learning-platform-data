# The Three Lifecycles `clean`, `default`, and `site` in Maven

## 1. Overview: Maven Has Three Standard Lifecycles

Maven organizes a project's activities into **lifecycles**, **phases**, and **plugin goals** (specific tasks performed by plugins). The three built-in standard lifecycles are:

- **`clean`**: cleans outputs from the previous build, typically the `target/` directory.
- **`default`**: validates configuration, processes resources, compiles, tests, packages, verifies, installs into the local repository, or deploys the artifact.
- **`site`**: generates the project's documentation/reporting website and, if configured, publishes that website to a server.

The three lifecycles are **independent in their phase lists**, but they can be invoked sequentially in **a single Maven command**. When typing `mvn clean package`, you request running the `clean` phase of the *clean lifecycle*, and then running up to the `package` phase of the *default lifecycle*. That command **does not automatically run the site lifecycle**.

An easy-to-remember model:

~~~text
mvn clean package
    │       │
    │       └── default lifecycle: validate → ... → compile → test → package
    └────────── clean lifecycle: pre-clean → clean

mvn site
    └────────── site lifecycle: pre-site → site

mvn verify
    └────────── default lifecycle: validate → ... → package → ... → verify
~~~

The ellipsis `...` represents intermediate phases, not that those phases are skipped. Important detail: Maven **traverses** each phase in order; a phase only actually executes work if a plugin goal is bound to that phase.

## 2. Distinguishing Lifecycle, Phase, and Plugin Goal

The three concepts have distinct roles:

| Concept | Nature | Example |
| --- | --- | --- |
| **Lifecycle** | An ordered sequence of phases serving a broad purpose. | `clean`, `default`, `site`. |
| **Phase** | A milestone in a lifecycle. When invoking a phase, Maven runs the phases preceding it in the same lifecycle. | `compile`, `test`, `package`, `verify`; `clean`; `site`. |
| **Plugin goal** | An actual task provided by a Maven plugin, which can be bound to a phase or invoked directly. | `compiler:compile`, `surefire:test`, `jar:jar`, `clean:clean`, `site:site`. |

For instance, `mvn package` is a **phase** invocation. For a project with `<packaging>jar</packaging>`, Maven uses default bindings or user-configured bindings to run the appropriate goals on the way to `package`. Typically it invokes goals for resource processing, Java compilation, testing, and JAR packaging.

Conversely, `mvn compiler:compile` is a **direct goal** invocation of the Compiler Plugin. Do not treat it as completely equivalent to `mvn compile`: invoking a goal directly does not mean Maven automatically runs all preceding phases of the default lifecycle. Similarly, `mvn clean:clean` invokes a plugin goal, whereas `mvn clean` asks Maven to process the `clean` phase along with its preceding phases in the clean lifecycle.

**There is no `mvn default` command to execute the entire default lifecycle.** `default` is a *lifecycle name*, not a phase name to invoke. Choose a stopping phase according to your goal, such as `mvn compile`, `mvn package`, or `mvn verify`.

## 3. Clean Lifecycle: Cleaning Build Outputs

The clean lifecycle consists of three phases in order:

| Phase | Meaning |
| --- | --- |
| `pre-clean` | Hook for cleanup preparation work, if goals are configured. |
| `clean` | Stage for cleaning build results; with standard configuration, Maven Clean Plugin deletes the `target/` output directory. |
| `post-clean` | Hook for post-cleanup work, if goals are configured. |

With a simple Maven JAR project:

~~~bash
mvn clean
~~~

The command traverses `pre-clean` and `clean`; it **does not automatically run `post-clean`**, because you requested to stop at the `clean` phase. In most projects there is no goal bound to `pre-clean`, so the most observable action is deleting `target/`.

### What Does `clean` Delete?

Typically, Maven Clean Plugin cleans the build output directory such as `target/`; if the project changes `project.build.directory` or configures the plugin separately, the cleaned locations may differ. `mvn clean` **does not delete source code** in `src/`, `pom.xml`, the Git repository, or the entire dependency cache `~/.m2/repository`.

Example:

~~~text
lifecycle-demo/
├── pom.xml
├── src/
│   └── main/java/com/example/App.java
└── target/
    ├── classes/com/example/App.class
    └── lifecycle-demo-1.0-SNAPSHOT.jar
~~~

After `mvn clean`, the `target/` directory is deleted under default configuration. `pom.xml` and `src/main/java/com/example/App.java` remain. If you immediately run `java -cp target/classes com.example.App` after cleaning without rebuilding, `App.class` may no longer exist for the JVM to load.

### Clean Is Not Automatically Executed by Maven Before Every Build

~~~bash
mvn package
~~~

The command above only runs the default lifecycle up to `package`; it **does not start the clean lifecycle**. Maven may reuse appropriate outputs and state from the previous run. To request a build after cleaning old outputs:

~~~bash
mvn clean package
~~~

Although `clean package` is commonly used, do not think of `clean` as a phase of the default lifecycle. They belong to **two different lifecycles** and are invoked sequentially.

## 4. Default Lifecycle: Journey from Project to Artifact

The default lifecycle has many phases, serving as hooks from configuration validation through artifact distribution. The list in standard order is:

~~~text
validate
initialize
generate-sources
process-sources
generate-resources
process-resources
compile
process-classes
generate-test-sources
process-test-sources
generate-test-resources
process-test-resources
test-compile
process-test-classes
test
prepare-package
package
pre-integration-test
integration-test
post-integration-test
verify
install
deploy
~~~

You do not need to memorize the entire list immediately. Recognize the milestones with direct meaning:

| Phase | Common Meaning for a Java Project |
| --- | --- |
| `validate` | Check the project and basic model/configuration before building. |
| `process-resources` | Copy/process `src/main/resources` into the output classes directory, usually `target/classes`. |
| `compile` | Compile main source code `src/main/java`. |
| `process-test-resources` | Prepare resources from `src/test/resources` for tests. |
| `test-compile` | Compile test source code in `src/test/java`. |
| `test` | Run unit tests according to the project's test plugin/configuration. |
| `package` | Package according to `jar`, `war`, or the chosen packaging type. |
| `integration-test` | Hook for integration tests and environment coordination, if configured. |
| `verify` | Verify build/test results and configured quality conditions. |
| `install` | Install the artifact and POM into the **local** Maven repository so other projects in the same environment can use it. |
| `deploy` | Push the artifact to a **remote** repository according to the configured Maven deploy workflow. |

Phases such as `generate-sources`, `process-sources`, `initialize`, and `prepare-package` are **extension points**: if no goal is bound to them, Maven passes through without necessarily producing work log lines or a new output file. Do not assume every phase executes a plugin.

### When Running `mvn test`, `mvn package`, or `mvn verify`

- `mvn test`: runs from `validate` through `test`, thus typically processing resources, compiling main code, compiling test code, and running tests. It **does not automatically run `package`**.
- `mvn package`: runs all phases before `package` and then `package`. With `jar` packaging, it typically creates a JAR in `target/`.
- `mvn verify`: continues through `pre-integration-test`, `integration-test`, `post-integration-test`, and `verify`. If an integration test plugin such as Maven Failsafe Plugin is configured, this is the appropriate stopping point to run and check integration results.
- `mvn install`: runs phases up to `install`, including the steps of `verify`; the result is placed into the local repository.
- `mvn deploy`: passes through `install` and reaches `deploy`; this can affect a remote repository, so use it only when authorized and with a real publishing configuration.

**Note on integration testing:** just because a phase is named `integration-test` does not mean every project automatically has integration tests. The corresponding plugin/goals must be declared. For many projects using Failsafe Plugin, running `mvn integration-test` directly may stop before `post-integration-test` (which is the cleanup hook) and `verify` (where results are evaluated). When wanting to run integration tests completely, prefer `mvn verify` according to the project configuration.

## 5. Site Lifecycle: Generating the Project Documentation Website

The site lifecycle has four phases:

| Phase | Role |
| --- | --- |
| `pre-site` | Preparation before generating documentation/site; only runs goals if bound. |
| `site` | Generate the project website via Maven Site Plugin and configured related reports. |
| `post-site` | Step after building the site, if goals are bound. |
| `site-deploy` | Push the generated website to the documentation publishing location according to site deployment configuration. |

Example:

~~~bash
mvn site
~~~

The command invokes the **`site` phase** and the phases preceding it in the site lifecycle, typically creating website files at:

~~~text
target/site/
└── index.html
~~~

A project can contain documentation sources in `src/site/` and report configurations using Maven Reporting Plugins. Site Plugin typically generates HTML, CSS/theme resources, and report pages depending on configuration. The site output is not an application JAR.

**`mvn site` is not synonymous with `mvn package`.** The site lifecycle has its own purpose and does not automatically run the compilation/packaging phases of the default lifecycle beforehand. If site reports require build, test, or Javadoc results, the project workflow must ensure those inputs are ready.

### Do Not Confuse `deploy` and `site-deploy`

- `mvn deploy` runs up to the `deploy` phase belonging to the **default lifecycle**, typically uploading JAR/POM artifacts to a Maven artifact repository using the configured deployment mechanism.
- `mvn site-deploy` runs up to the `site-deploy` phase belonging to the **site lifecycle**, typically uploading the **documentation website** to the declared site destination, for example `distributionManagement.site`.

The two upload destinations and two sets of authentication permissions can be completely different. The `site-deploy` command only makes sense when site deployment is fully configured, which may require a compatible protocol, Maven Wagon/provider, or credentials suitable for the environment. Do not test-run it with a fake URL.

## 6. Practice: Create a Java 17 Project Demonstrating All Three Lifecycles

Let's create a small Java project to observe **the same POM** participating in multiple lifecycles. Directory tree:

~~~text
lifecycle-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── example/
    │               └── App.java
    └── site/
        └── markdown/
            └── index.md
~~~

Here:

- `pom.xml` describes the JAR project and selects plugin versions for build/site.
- `src/main/java/com/example/App.java` is standalone Java code.
- `src/site/markdown/index.md` is a **site page content source**, not a Java source or classpath resource.
- `target/classes/` and `target/site/` are created during build/site generation; they are not source directories to be committed.

### 6.1. The `pom.xml` File

Create `lifecycle-demo/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>lifecycle-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Lifecycle Demo</name>
    <description>Vi du ve clean, default va site trong Maven.</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-site-plugin</artifactId>
                <version>3.12.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

These plugin versions are **explicitly declared to make the example easy to cross-reference**, not meaning they are the latest versions. The POM is for Maven 3.x with JDK 17+; another Maven environment may have its own plugin compatibility requirements. The first run requires network access if the plugins are not yet in the Maven cache. Java release 17 is the compiler target, while the Java version **running Maven** is confirmed with `mvn --version`.

The POM does not declare test dependencies, so this lesson has no learner-written unit tests. The `test` phase is still traversed by Maven when building to `package`, though there are no test cases provided by the example.

### 6.2. Runnable Java Code

Create `src/main/java/com/example/App.java`:

~~~java
package com.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from Maven lifecycles!");
    }
}
~~~

The `App` class has a valid `main` method and requires no libraries outside the JDK. When run successfully, the exact stdout is:

~~~text
Hello from Maven lifecycles!
~~~

### 6.3. Documentation Source for the Site

Create `src/site/markdown/index.md`:

~~~markdown
# Lifecycle Demo

Day la trang tai lieu duoc tao boi Maven Site Plugin.

- Clean: don dau ra cu.
- Default: bien dich va dong goi Java.
- Site: tao website tai lieu.
~~~

The content intentionally uses ASCII text to reduce dependence on charset configurations of Markdown processors across different environments. You can write accented Vietnamese if the file is saved as UTF-8 and the Doxia/Site Plugin pipeline is configured to handle charsets consistently.

The `index.md` file serves to generate an HTML page; it **is not automatically packaged into the Java JAR** because `src/site/` is not `src/main/resources/`.

## 7. Try Running Each Lifecycle and Observe Outputs

Open a terminal in the `lifecycle-demo` directory, where `pom.xml` resides. Check first:

~~~bash
mvn --version
java -version
javac -version
~~~

### Step A — Default Lifecycle up to `package`

~~~bash
mvn package
~~~

Maven traverses the default lifecycle phases up to `package`, creating the key outputs:

~~~text
target/
├── classes/
│   └── com/
│       └── example/
│           └── App.class
└── lifecycle-demo-1.0-SNAPSHOT.jar
~~~

This is a simplified tree: Maven may create additional metadata/plugin directories in `target`.

Run the Java class from the JAR:

~~~bash
java -cp target/lifecycle-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact stdout:**

~~~text
Hello from Maven lifecycles!
~~~

The command runs with `-cp` because the POM has not configured `Main-Class` in the manifest. `java -jar target/lifecycle-demo-1.0-SNAPSHOT.jar` is not a guaranteed way to run this example.

### Step B — Clean Lifecycle

~~~bash
mvn clean
~~~

Observe `target/` being deleted under default configuration. This is direct evidence of the clean lifecycle, **not a build error**. The source files `App.java` and `src/site/markdown/index.md` remain.

After `clean`, rebuild if you want to run the Java class:

~~~bash
mvn clean package
java -cp target/lifecycle-demo-1.0-SNAPSHOT.jar com.example.App
~~~

The `mvn clean package` command runs two lifecycles in order, while the `java` command simply verifies the resulting artifact.

### Step C — Site Lifecycle

~~~bash
mvn site
~~~

The project has the `src/site/markdown/index.md` source and has declared Maven Site Plugin. After the command succeeds, inspect `target/site/index.html` and open the HTML file in a browser to view the documentation page. CSS, images, or site metadata resources may sit alongside the HTML page in `target/site`.

The site is generated based on `src/site/` content and Maven Site Plugin's report configuration; it is not an artifact run by `java -cp`. On the other hand, generating the site does not require moving Markdown sources into `src/main/java` or `src/main/resources`.

### Step D — Run Build and Site in One Command

~~~bash
mvn clean package site
~~~

The order is significant: clean `target`, execute the default lifecycle up to `package`, then execute the site lifecycle up to `site`. After all three parts succeed, you can see:

~~~text
target/
├── classes/com/example/App.class
├── lifecycle-demo-1.0-SNAPSHOT.jar
└── site/index.html
~~~

Because `target` contains both the JAR and the site, this command helps keep both sets of outputs produced from the same corresponding source state.

**Do not reverse the command to `mvn package clean` if the goal is to keep the artifact.** Maven processes tasks in the requested order: after building the JAR, the `clean` phase can delete the very `target` directory containing that JAR. Order in a multi-phase command has practical impact.

## 8. Binding: Which Phase Runs Which Plugin Goal?

**The lifecycle determines order; bindings determine work.** Typical examples for `<packaging>jar</packaging>`:

| Lifecycle/Phase | Commonly Bound Goal | Effect |
| --- | --- | --- |
| Clean / `clean` | `maven-clean-plugin:clean` | Deletes the configured build output directory. |
| Default / `process-resources` | `maven-resources-plugin:resources` | Copies/processes main resources. |
| Default / `compile` | `maven-compiler-plugin:compile` | Compiles main Java code. |
| Default / `process-test-resources` | `maven-resources-plugin:testResources` | Copies/processes test resources. |
| Default / `test-compile` | `maven-compiler-plugin:testCompile` | Compiles test code. |
| Default / `test` | `maven-surefire-plugin:test` | Runs unit tests. |
| Default / `package` | `maven-jar-plugin:jar` | Creates JAR for `jar` packaging. |
| Default / `install` | `maven-install-plugin:install` | Installs artifact into local repository. |
| Default / `deploy` | `maven-deploy-plugin:deploy` | Uploads artifact to remote repository. |
| Site / `site` | `maven-site-plugin:site` | Generates the project website. |
| Site / `site-deploy` | `maven-site-plugin:deploy` | Deploys the generated website. |

The table describes **common bindings**, not a guarantee that all projects share identical configurations. Additional plugins or overrides can bind multiple goals to a single phase. For example, when switching packaging from `jar` to `war`, the default packaging goal typically belongs to Maven WAR Plugin instead of Maven JAR Plugin. With `pom` packaging (common in parent/aggregator POMs), the `package` phase does not automatically create a Java JAR.

Placing a plugin in `<build><plugins>` **does not automatically make every goal of that plugin run in every lifecycle**. A goal runs when it belongs to a default binding, has a default phase declared in the plugin descriptor in an appropriate invocation context, has a specific execution/phase configured, or is invoked directly.

### Example of Binding a Goal to a Phase

The XML snippet below is only a **configuration fragment** to illustrate an execution: insert the `<executions>` configuration inside the corresponding plugin declaration in `<build><plugins>`. If the goal is already bound by default by packaging, check for duplicate execution before adding it.

~~~xml
<executions>
    <execution>
        <id>run-at-verify</id>
        <phase>verify</phase>
        <goals>
            <goal>check</goal>
        </goals>
    </execution>
</executions>
~~~

Here `<phase>verify</phase>` and `<goal>check</goal>` only show the **syntactic shape**. To actually run, the XML fragment must be placed under **a plugin that has a goal named `check`**, along with the configuration and inputs required by that goal. Do not paste this fragment into a plugin lacking a `check` goal and assume the POM will build.

For a specific plugin, you can read that plugin's own documentation to learn its goals, default phases, inputs, and side effects rather than guessing from the goal name.

## 9. Comparing Easily Confused Maven Commands

| Command | Lifecycle/Processing Target | Result to Understand |
| --- | --- | --- |
| `mvn clean` | Clean → `clean` | Cleans old outputs, does not repackage. |
| `mvn compile` | Default → `compile` | Produces compiled Java classes, not yet a JAR. |
| `mvn test` | Default → `test` | Runs the phase sequence up to test, not yet packaged. |
| `mvn package` | Default → `package` | Packages according to the POM's packaging. |
| `mvn clean package` | Clean → `clean`, then Default → `package` | Cleans and creates a new package build. |
| `mvn verify` | Default → `verify` | Performs additional verification phases after package (if goals are bound). |
| `mvn install` | Default → `install` | Places the artifact into the local Maven repository. |
| `mvn deploy` | Default → `deploy` | May upload the artifact to a remote repository. |
| `mvn site` | Site → `site` | Generates website documentation in `target/site`. |
| `mvn clean site` | Clean → `clean`, then Site → `site` | Deletes old outputs, builds site; **does not automatically build JAR**. |
| `mvn site-deploy` | Site → `site-deploy` | Builds/deploys site per site publishing config, has remote effects. |
| `mvn clean verify site` | Clean, Default → `verify`, then Site → `site` | Cleans, builds/verifies, and generates site. |

Remember that **`site` is not a phase following `deploy` in the default lifecycle**. It belongs to a different lifecycle. And `site-deploy` is not a variant of `deploy` used to publish JAR libraries.

## 10. Seeing What Maven Is Doing in the Log

To understand why a plugin runs, try:

~~~bash
mvn clean package
~~~

Log sections typically include info about the executing plugin/goal and end with the status:

~~~text
[INFO] BUILD SUCCESS
~~~

For example, in the log you may see goals `clean`, `resources`, `compile`, `testResources`, `testCompile`, `test`, and `jar`. Plugin names, versions, and the order of additional goals depend on POM/packaging, profiles, and configured plugins, so do not treat this as a fixed transcript for all projects.

You can increase detail when investigating:

~~~bash
mvn -X package
~~~

`-X` enables debug logging, helping observe plugin execution mechanisms and related configurations. Debug logs can be long and contain environment paths or system info; filter out what is unnecessary before sharing with others. Before concluding that a goal ran, inspect the log **for the exact invocation and exact module**.

A command to check the effective POM is:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

`effective-pom` combines the POM configuration, parent, and applicable profiles, aiding analysis of plugin/execution configurations. However, it **should not be treated as a complete record of every goal that actually ran**: bindings by packaging, profile activation, and execution conditions must be checked alongside the log. This command may need to download the Maven Help Plugin on the first run.

## 11. Site Publishing and Deployment Safety

Maven Site Plugin can generate HTML locally with `mvn site` without you having a web server. If you want to **publish** the site, you typically need to specify the site destination in the POM, along with appropriate transport/credentials.

An illustrative `project`-level configuration form is:

~~~xml
<distributionManagement>
    <site>
        <id>documentation-server</id>
        <name>Documentation Server</name>
        <url>scp://docs.example.org/var/www/html/lifecycle-demo</url>
    </site>
</distributionManagement>
~~~

This is a **fake** URL to show metadata structure. That configuration is **not enough to guarantee deployment works**: the `scp` protocol may need a compatible Maven Wagon/provider, a real server, write permissions, and login credentials kept separate from the POM. `settings.xml` can hold server configuration by `id`, while secret credentials should be supplied securely by the environment/CI.

When publishing **JAR artifacts**, traditional Maven deploy typically looks at `distributionManagement.repository` / `snapshotRepository`; when publishing a **site website**, the plugin uses `distributionManagement.site`. Modern publishing workflows may use different plugins or services, so always check against the publishing system in use.

Do not place tokens or passwords in `pom.xml`, do not use production targets during practice exercises, and do not run `mvn deploy`/`mvn site-deploy` without proper permissions and exact configuration.

## 12. Common Errors and Misconceptions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| After running `mvn clean`, no JAR is found | Clean only removes outputs. | Run `mvn package` or `mvn clean package` to recreate the artifact. |
| `mvn package` runs but an old JAR still appears in `target` | Clean was not called, or artifact name/version changed. | Check the exact file and run `mvn clean package` when a clean build is needed. |
| `mvn test` succeeds but there is no JAR | `test` precedes `package`. | Use `mvn package` when packaging is needed. |
| `mvn verify` does not run expected integration tests | Integration test plugin/goals are not configured. | Check Maven Failsafe Plugin or the integration test tool in use and its phase bindings. |
| `mvn integration-test` leaves the test environment running | Stopped before `post-integration-test`/`verify`. | Use `mvn verify` per project workflow for cleanup/verification when goals are properly bound. |
| `mvn site` does not create a JAR | Site lifecycle is for documentation. | Run `mvn package` separately or `mvn package site` in the right order. |
| `target/site/index.html` not found | Site goal failed, site source/plugin config has an issue, or directory was cleaned afterward. | Check `mvn site` log, `src/site` path, plugin version, and command order. |
| After `mvn clean package site`, site has no test reports | Site Plugin does not auto-generate every report type; reporting plugins may be unconfigured. | Check reporting config and required test/build data. |
| Maven says “Unknown lifecycle phase” or “Unknown lifecycle phase default” | Misspelled phase name or used lifecycle name as a phase. | Use valid phase names like `compile`, `package`, `verify`, `site`. |
| Changing packaging to `pom` and `package` creates no JAR | Bindings for `pom` packaging differ from `jar`. | Check `<packaging>` and necessary packaging plugins. |
| `mvn deploy` reports missing repository or 401/403 | Destination, credentials, or permissions not properly configured. | Check distribution config, server ID, and publishing permissions. |
| `mvn site-deploy` transport/path error | Site destination, protocol, or website publishing permissions incomplete. | Check site publishing separately; do not rely on artifact deploy config to infer site deploy. |
| Phases appear to be “skipped” in the log | No plugin goal bound to the phase, or the goal has nothing to do for current inputs. | Distinguish phase from goal; inspect POM, packaging, and plugin execution info. |

Diagnose in order: **which phase did the command invoke → which lifecycle does the phase belong to → what is the POM's packaging → which goals are actually bound → goal logs and actual outputs**. Looking clearly along this path usually catches mistakes much faster than randomly changing plugin versions.

## 13. Self-Verification Exercises

1. Create the three files `pom.xml`, `src/main/java/com/example/App.java`, and `src/site/markdown/index.md` exactly as instructed.
2. Run `mvn package`. Confirm the JAR `target/lifecycle-demo-1.0-SNAPSHOT.jar` appears, run `com.example.App`, and verify the exact single line of stdout.
3. Run `mvn clean`. Observe the `target` output being deleted while `src/main/java` and `src/site` remain intact.
4. Run `mvn site` on the freshly cleaned project. Observe `target/site/index.html` being created, but **no default `target/classes/App.class` or JAR** because the default lifecycle was not run.
5. Run `mvn clean package site`. Observe the JAR, `target/classes`, and site simultaneously in `target`.
6. Check the log and match goal names to the phases in the binding table: which goal creates `App.class`, which goal creates the JAR, and which goal creates `index.html`?
7. Explain why `mvn package clean` can cause the newly packaged artifact to disappear and why `mvn verify` is more suitable than `mvn integration-test` for workflows with bound integration tests/cleanup.
8. Try `mvn compile` after clean; confirm bytecode is generated without asking Maven to reach the `package` phase.

**Self-assessment questions:** Does `clean` belong to the default lifecycle? Does `mvn test` pass through `compile`? What happens to a phase with no goals? Can `mvn site` run independently of `mvn package`? How do `deploy` and `site-deploy` differ in output product and publishing destination?

When you can answer using your project's own outputs and logs, you will have mastered how Maven organizes work: **clean removes outputs, default creates and verifies artifacts, site creates documentation; phases determine order, plugin goals perform actions**.
