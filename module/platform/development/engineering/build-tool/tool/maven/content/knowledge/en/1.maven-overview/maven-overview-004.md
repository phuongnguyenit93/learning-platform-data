# Role of Maven Compared to JDK, IDE, Git, and CI Systems

## 1. The Big Picture

When building a Java application, **JDK, Maven, IDE, Git, and CI** solve different problems while collaborating within the same workflow:

| Component | Primary responsibility | Common examples of tasks |
| --- | --- | --- |
| **JDK (Java Development Kit)** | Provides tools and platform to compile, run, and inspect Java applications. | `javac` compiles source code; `java` runs bytecode. |
| **Maven** | Automates the build process from project configuration: manages dependencies, invokes the compiler, runs plugins, and creates artifacts. | `mvn test`, `mvn package`, `mvn verify`. |
| **IDE** (IntelliJ IDEA, Eclipse, VS Code with Java extensions...) | Interactive workspace: writing code, autocomplete, navigation, refactoring, debugging, and running tasks. | Editing `App.java`, setting breakpoints, importing a Maven project. |
| **Git** | Manages versions and change history of source code and configuration. | `git status`, `git commit`, `git push`. |
| **CI** (Continuous Integration) | System that automatically runs build/verification workflows on events such as push or pull request. | GitHub Actions/Jenkins running `mvn verify` on a CI runner. |

**Core relationship:** the JDK provides the ability to compile/run Java; Maven **orchestrates** tools and plugins according to a build specification; the IDE helps developers work interactively; Git stores and exchanges versions; CI re-invokes those build/verification steps in an automated environment. Maven is **not** the Java language, JDK, code editor, version control system, or CI server.

A typical flow:

~~~text
Developer uses IDE to edit Java and pom.xml
             |
             v
      JDK + Maven build/test locally
             |
             v
       Git commit and push changes
             |
             v
      CI checks out the exact Git revision
             |
             v
  CI sets up JDK and invokes Maven verify
             |
             v
   Verification results and artifacts (if configured)
~~~

In this flow, **Git triggers or supplies the input** to CI; **CI orchestrates the run on the server**; **Maven executes the build**; **the JDK and plugins perform the specific Java work**.

## 2. Maven and JDK: Who Compiles, Who Orchestrates?

The JDK contains tools like `javac` and `java`. A very small Java project can be compiled directly with `javac`. When a project needs multiple libraries, multiple modules, test rules, packaging, reporting, and artifact publishing, maintaining manual command chains easily drifts out of sync. Maven provides a unified model to coordinate those steps.

Maven reads **`pom.xml` (Project Object Model)**, determining project structure, artifact coordinates, dependencies, plugins, and lifecycle. For the `compile` phase, Maven invokes a compiler plugin (typically the Maven Compiler Plugin); that plugin uses a Java compiler matching the configuration and available JDK/toolchain. Maven itself **does not replace `javac`**.

Important boundaries:

- `java -version` shows the Java runtime used by the current `java` command. `javac -version` shows the compiler version on `PATH`; these may differ from the Java Maven is using.
- `mvn -version` shows the Maven version and the **Java runtime running Maven**. When troubleshooting JDK/plugin incompatibility errors, this is the first diagnostic command.
- `<maven.compiler.release>17</maven.compiler.release>` instructs the compiler to target Java 17 APIs and bytecode; it **does not install JDK 17**. The JDK used for compilation must support that release level (or be selected properly via Maven Toolchains).
- Maven can use Maven Toolchains to choose a compilation JDK different from the JDK running Maven if configured by the project and machine. Never assume the IDE, terminal, and CI share the same JDK by default.
- Both JDK and Maven must be installed/configured appropriately if the project does not provide a pre-packaged build environment. The initial build typically needs access to dependency/plugin repositories to fetch required components.

**Distinguishing example:** `javac App.java` mainly compiles the specified file; `mvn package` executes the required phases preceding `package` per the lifecycle, invokes plugins bound to those phases, and creates an artifact according to the project's packaging type. Whether tests actually run depends on plugin configuration and existing tests.

## 3. Maven and IDE: Same Project, Two Ways to Interact

An IDE provides an editor UI, autocomplete, debugger, and program launcher. Maven provides a **build description shareable across machines and tools**, primarily via `pom.xml`.

When opening a Maven project, the IDE typically reads `pom.xml` to recognize conventional source roots (`src/main/java`, `src/test/java`), dependencies, modules, and part of the build configuration. The IDE may offer UI buttons to run Maven goals/phases. However, the IDE's **Build Project** button does not necessarily invoke the full Maven lifecycle; an IDE may use its own compiler and incremental builder to speed up development.

Practical consequences:

1. Code may **run in the IDE while `mvn verify` fails** because the IDE uses a different JDK, environment, or skips plugin/test steps.
2. **Maven CLI may succeed while the IDE reports errors** because the Maven project hasn't been reloaded, dependencies haven't synced, or the IDE's Project SDK is misconfigured.
3. To verify what is expected to run on CI, run **Maven commands in a terminal** with the proper JDK rather than relying solely on the IDE Run button.

Recommended workflow: import the project from `pom.xml`; align the Java version in the build; re-sync Maven after editing dependencies; use the IDE for coding/debugging, and use `mvn verify` or the equivalent CI command to validate before pushing changes.

## 4. Maven and Git: Building vs. Version Control

**Git answers "which version, who changed what, when?"** Maven answers **"from this source and config, how do we build and verify?"** Git does not manage Maven dependencies or guarantee a commit compiles; Maven does not record commit history, merge branches, or replace Git.

Files typically **committed**: `pom.xml`, source code in `src/`, tests, CI configs, and the Maven Wrapper (`mvnw`, `mvnw.cmd`, `.mvn/wrapper/`) if the team uses it. Files **typically not committed**: build outputs in `target/`, generated `*.class` files, and machine-specific IDE metadata (per team convention). Maven cache directories such as `~/.m2/repository` normally live outside the Git repository.

Minimal `.gitignore` example:

~~~gitignore
# Maven build outputs
target/

# Manually compiled class files
*.class

# Machine-specific IDE configuration (per team policy)
.idea/
~~~

`git add` and `git commit` record selected changes; `git push` sends commits to the remote. A successful commit **does not prove** the build/tests pass. Checking with Maven before pushing and on CI catches errors earlier.

Maven can integrate Git metadata via dedicated plugins, but **Maven does not automatically commit/push** simply from running `package` or `verify`.

## 5. Maven and CI: Maven as the Build Tool Inside a Pipeline

CI systems like GitHub Actions, GitLab CI, or Jenkins provide runners, source access, trigger schedules, secrets, logs, and job status. A pipeline typically:

1. Receives a push/pull request event.
2. Checks out a specific Git commit.
3. Sets up the JDK and environment (environment variables, caches, credentials if needed).
4. Runs the Maven command matching the team's agreed workflow.
5. Reports pass/fail status; depending on configuration, archives test reports and artifacts or proceeds to release steps.

Maven handles phases like `validate`, `compile`, `test`, `package`, `verify`; CI handles **when, where, with what permissions, and how results are handled**. `mvn verify` runs through preceding phases of the default lifecycle and executes bound plugin goals. It **does not automatically guarantee** integration tests, security scans, deployment, or releases unless the corresponding steps/plugins are configured.

Example GitHub Actions workflow at `.github/workflows/java-ci.yml`:

~~~yaml
name: Java CI
on:
  push:
  pull_request:

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Build and verify
        run: mvn -B -ntp clean verify
~~~

Explanation: `checkout` fetches source code; `setup-java` installs JDK 17; Maven runs build/tests per the POM. `-B` selects batch mode suited for CI; `-ntp` hides download progress bars from logs. If the project uses **Maven Wrapper**, CI can call `./mvnw -B -ntp clean verify` after ensuring the script has execute permissions; the wrapper selects the project's pinned Maven version. CI must still supply a compatible JDK.

Never put passwords or tokens directly into `pom.xml` or committed workflows. When private repository access or artifact publishing is needed, use CI secrets and appropriate Maven configuration. Dependency caching speeds up builds, but **does not replace** declaring exact dependency versions.

## 6. Runnable Java 17 Example: JDK Executes, Maven Packages, Git Tracks, CI Verifies

Suppose a project has this layout:

~~~text
maven-role-demo/
├── pom.xml
├── .gitignore
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
~~~

Contents of `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>maven-role-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Contents of `src/main/java/org/example/App.java`:

~~~java
package org.example;

public final class App {
    public static void main(String[] args) {
        System.out.println("Xin chào từ Maven!");
    }
}
~~~

**Option A — using the JDK directly** (run in the project root directory):

~~~bash
javac -encoding UTF-8 -d out src/main/java/org/example/App.java
java -cp out org.example.App
~~~

Output of the `java` command:

~~~text
Xin chào từ Maven!
~~~

Here `javac` produces `out/org/example/App.class`; `java` runs that class. Maven is not involved. On a project with external libraries, this approach would require manually managing the classpath and many other tasks.

**Option B — using Maven** (requires Maven and a compatible JDK; the first run may download plugins):

~~~bash
mvn -version
mvn -B -ntp clean package
java -cp target/maven-role-demo-1.0.0.jar org.example.App
~~~

Output of running the class:

~~~text
Xin chào từ Maven!
~~~

Maven reads the POM, executes default lifecycle steps, and creates `target/maven-role-demo-1.0.0.jar` when the build succeeds. This JAR **does not declare `Main-Class` in its manifest**, so the right way to run this example is `java -cp ... org.example.App`; do not assume `java -jar ...` will work.

**Option C — bringing the same project into a team workflow:** commit `pom.xml`, `src/`, `.gitignore`, and the CI workflow (if present); push to remote. CI checks out that commit, sets up the JDK, and runs `mvn -B -ntp clean verify`. Because this example has no test code yet, the test phase will not provide evidence of behavior verification; in real projects, add tests and appropriate configuration.

## 7. Distinguishing Commonly Confused Commands

| Command / action | Actor | Practical meaning |
| --- | --- | --- |
| `javac ...` | JDK | Compiles Java source code with specified sources/classpath. |
| `java ...` | Java runtime from the Java toolset | Runs a class or properly packaged program. |
| `mvn compile` | Maven + compiler plugin/JDK | Runs lifecycle up to the `compile` phase. |
| `mvn test` | Maven + plugin/test framework | Runs up to the `test` phase; only checks tests that actually exist and are configured. |
| `mvn package` | Maven + plugins | Runs up to `package`, building the artifact per project configuration. |
| `mvn verify` | Maven + plugins | Runs up to `verify`, including checks bound to the lifecycle. |
| Run/Debug button in IDE | IDE (may use JDK/Maven) | Runs/debugs from the UI; does not automatically match the full CI Maven workflow. |
| `git commit` | Git | Records a version snapshot into local Git history. |
| CI job calling `mvn verify` | CI orchestrates; Maven executes | Builds/verifies a commit on a runner per the pipeline. |

Note: Maven has separate lifecycles such as `clean`, `default`, and `site`. `mvn clean verify` requests `clean` and then runs the lifecycle up to `verify`; do not think of `clean` as a phase immediately preceding `compile` inside the same lifecycle.

## 8. Common Errors and Identifying the Responsible Tool

- **"Works in the IDE, but CI reports `invalid target release`."** Check the actual JDK via `mvn -version` on the runner, Java release configuration, and toolchains. The IDE may be using a newer JDK.
- **"Maven cannot find a library or plugin."** Check dependency coordinates, repositories, network/proxy connectivity, `settings.xml` configuration, and repository permissions. A Git commit does not carry over the entire dependency cache.
- **"Just edited `pom.xml`, yet the IDE still shows import errors."** Reload/reimport the Maven project; check the Maven JVM, Project SDK, and dependency download status.
- **"`git push` succeeded, yet the pipeline is red."** Git did its job of pushing the commit; inspect the job log to see whether the failure is in JDK setup, dependency resolution, compilation, tests, or a plugin.
- **"`mvn package` succeeded, so the app definitely runs."** Packaging success only confirms executed build/plugin steps; runtime settings, main manifest, tests, or integration checks might still be missing.
- **"Builds on machine A, fails on machine B / CI."** Compare JDKs, Maven/Wrapper, profiles, settings, environment variables, dependency/plugin versions, and external services. To improve reproducibility, align toolchain versions and explicitly pin critical plugin/dependency versions.

## 9. Summary and Self-Check

When picking a tool, ask yourself: **Do I need to compile/run Java?** → JDK. **Do I need to build, manage dependencies, and package from a shared config?** → Maven. **Do I need to write/debug code comfortably?** → IDE. **Do I need to track history, branches, and exchange changes?** → Git. **Do I need automated verification whenever the team pushes code?** → CI coordinating Git, JDK, and Maven.

Three scenarios for self-assessment:

1. Committed changes but forgot to run tests: **Git does not replace Maven or CI**; add `mvn verify` to your verification workflow.
2. IDE shows green, pipeline fails: compare **JDK/Maven and actual build commands** across IDE, terminal, and CI.
3. Want every teammate to build the same way: commit **POM, sources, tests**, consider **Maven Wrapper**, standardize the JDK, and run the same Maven command locally and on CI.

**Conclusion:** Maven is the common ground for describing and executing a Java project's build process. The JDK supplies Java tooling; the IDE optimizes development ergonomics; Git manages version history; CI automates re-running that workflow. Understanding the boundaries clearly helps you target the right tool when debugging, build reliable pipelines, and avoid "it only works on my machine."