# Documenting Public Targets, Inputs, Outputs, and Execution Conditions

In a project using **Apache Ant**, `build.xml` is where automation tasks are declared, and it also serves as an interface for developers, CI/CD, and other tools to invoke builds. A command like `ant package` looks simple, yet callers need to know: which targets it depends on, what files and tools must be present, where outputs are written, whether data gets overwritten, what conditions cause it to run or skip, and how failures should be handled.

As a project grows, targets may be split into other files, gain `depends`, add `if`/`unless` attributes, change output directories, or invoke external tools via `<exec>`. If documentation is not updated, target names stay the same while behavior changes. This raises maintenance costs and easily causes operational errors, especially for targets with side effects such as `clean`, `publish`, or `deploy`.

The goal of this **Maintenance** lesson is to turn Ant targets supported for direct invocation into **explicit build contracts**: documenting public commands, inputs, outputs, execution conditions, failure modes, and side effects; keeping concise notes right in `build.xml` and explaining full details in project documentation.

## 1. Public Targets Are the Build's User Interface

A project may contain dozens of targets, but users typically rely on a small set of stable commands:

~~~bash
ant -projecthelp
ant compile
ant test
ant package
ant clean
~~~

We can distinguish:

| Target kind | Role | Examples |
|---|---|---|
| **Public** | Users, pipelines, or automation are instructed to call them directly | `help`, `compile`, `test`, `package`, `clean` |
| **Internal** | Implementation steps reused by other targets | `internal.validate-inputs`, `internal.prepare-dirs`, `internal.resolve-classpath` |
| **With external side effects** | Require additional permission rules and run conditions | `publish`, `deploy`, `db-migrate` |

Ant does not enforce a Java-style `public/private` access system for targets. Omitting `description` only keeps a target out of the promoted command list printed by `ant -projecthelp`; an internal target like `internal.prepare-dirs` can still be invoked if a user knows its name. Therefore you need a **supported API convention**, rather than treating a hidden description as a security boundary.

A public target should have a predictable name, consistent purpose, and documentation that accurately reflects its behavior. If external scripts already invoke `ant package`, changing its name or semantics can be a breaking change even when `build.xml` remains valid.

### Minimum Contract to Publish

Each target supported for direct invocation should answer:

1. **Purpose:** what work does the target solve, and when should it be used?
2. **Invocation:** what are the CLI command, target name, and supported parameters?
3. **Inputs:** what files, directories, properties, environment variables, dependencies, tools, or services are required?
4. **Outputs:** where are artifacts, reports, logs, or remote state created?
5. **Execution conditions:** what does the target depend on; when does it run, skip, or fail before executing?
6. **Side effects:** does it overwrite/delete files, modify caches, make network calls, update databases, or upload artifacts?
7. **Results and failures:** what are the signs of success, possible errors, and rerun behavior?

Writing merely "`package`: builds JAR" forces users to open `build.xml` to deduce everything else.

## 2. Declaring the Command List with `description`

Ant provides a `description` attribute on `<target>`, as well as a description element for the project. Running `ant -projecthelp` (or `ant -p`) helps newcomers discover described targets.

~~~xml
<project name="sample-app" default="help" basedir=".">
    <description>
        Ant build for Sample App.
        See docs/BUILDING.md for inputs, outputs, and usage.
    </description>

    <target name="help"
            description="Show build instructions and documentation">
        <echo message="Run: ant -projecthelp"/>
        <echo message="Docs: docs/BUILDING.md"/>
    </target>

    <target name="compile"
            description="Compile Java sources into build/classes">
        <!-- Actual compilation details declared in the real build. -->
    </target>

    <target name="package"
            description="Create JAR at build/dist/sample-app.jar">
        <!-- Actual packaging details declared in the real build. -->
    </target>

    <target name="clean"
            description="Remove generated outputs under build/">
        <!-- Actual clean details declared in the real build. -->
    </target>

    <target name="internal.prepare-dirs">
        <!-- Helper step, not part of the committed CLI interface. -->
    </target>
</project>
~~~

Usage:

~~~bash
ant -projecthelp
~~~

Targets with `description` appear in the project help output formatted by the Ant version in use. Keep `description` concise: **verb + main result + output path**, for example "Package build/dist/sample-app.jar" is more helpful than "Build artifact".

You can set the default target to `help` so running bare `ant` does not unexpectedly alter files. Other projects may pick `verify` or `build` as the default if that is the approved public contract. Avoid making targets that affect external systems, such as `publish` or `deploy`, the default.

### Where Does Documentation Live?

| Location | Information type | Purpose |
|---|---|---|
| Project `<description>` | Build purpose and where to read full guide | Quick introduction |
| Target `description` | Command name and brief effect | Displayed via `ant -p` |
| XML comments near targets | Why a special dependency or condition exists | Build maintainers |
| `docs/BUILDING.md` / README | Full contract, CLI examples, and troubleshooting | Target callers |
| CI/CD configuration | Tool versions, target invocation, pipeline outputs | Automation operators |

Do not cram full instructions into an XML attribute. The short description layer and detailed documentation layer should link clearly and be updated in the same change.

## 3. Creating an Overview Table of Supported Targets

An interface table helps users pick the right command:

| Target | Purpose | Main inputs | Main outputs | Condition notes |
|---|---|---|---|---|
| `help` | List commands | `build.xml` | Console | Does not modify artifacts |
| `compile` | Compile Java | `src/main/java`, JDK, classpath | `build/classes/` | Fails if sources are missing or compiler errors |
| `unit-test` | Test Java code | Classes, test data, test libraries | `build/reports/tests/` | Fails on test failure according to policy |
| `package` | Package | Classes and resources | `build/dist/app.jar` | Depends on `compile` |
| `clean` | Clean outputs | Project generated directories | Deletes `build/` | Has file-deletion side effect |
| `publish` | Publish artifact | Artifact, repository, credentials | Remote artifact | Runs only when authorized and release conditions pass |

This is an illustrative table: a real project should document only targets that actually exist in `build.xml` and outputs actually produced. If `test` does not produce XML reports or `package` does not compile sources, do not copy the table verbatim.

Important targets should have dedicated sections following a template:

~~~markdown
### package

**Purpose:** Create a JAR from compiled sources.

**Invocation:** ./scripts/antw.sh package

**Inputs:** src/main/java/**, build.xml, build.properties,
JDK, and pinned compile dependency JARs.

**Dependencies:** compile and any targets compile depends on.

**Outputs:** build/dist/app.jar; build/classes/** are intermediate outputs.

**Execution conditions:** Valid Java sources and a supported JDK are required.

**Side effects:** Creates or overwrites files inside build/.

**Success:** Compilation succeeds and the JAR is created.

**Failure:** Missing inputs, compiler error, or unable to write output.

**Rerun:** Safe to rerun on the same checkout; define rules for
cleaning stale outputs when configuration changes.

**Example:** ./scripts/antw.sh clean package
~~~

A template helps maintainers state precisely what a target does without turning documentation into a line-by-line duplicate of the XML.

## 4. Documenting Target Inputs Completely

In Ant, "inputs" are not limited to source files:

| Input kind | Examples | What to document |
|---|---|---|
| Sources/resources | `src/main/java/**`, `src/test/resources/**` | Project-relative paths, required vs optional |
| Configuration | `build.properties`, `settings.xml` | Owner, defaults, when required |
| Ant properties | `java.release`, `with.integration.tests`, `artifact.name` | Value type, default, and how `-D` is passed |
| Environment variables | `JAVA_HOME`, `CI`, `HTTP_PROXY` | Whether read, fallback, supported platforms |
| Tools | Ant, JDK, compiler, `protoc`, `node` | Specific version or manifest/version lock source |
| Libraries | Compile classpath, Ant task JARs, test libraries | Pinned versions, paths, download source |
| Services | Test database, artifact repository | Availability requirements, access permissions, external impact |
| Secrets | Tokens, signing keys, publish credentials | Document only names and provisioning method, never values |

### Documenting Property Policy

Example options table:

| Property | Default | Valid values | Invocation example |
|---|---|---|---|
| `java.release` | `17` | Compiler releases supported by the project | `ant -Djava.release=17 compile` |
| `with.integration.tests` | `false` | `true` or `false` | `ant -Dwith.integration.tests=true integration-test` |
| `artifact.name` | `sample-app.jar` | Valid filename per project rules | `ant -Dartifact.name=sample-app.jar package` |

These are sample properties; if `build.xml` does not actually use a property, do not publish it as a supported API.

**Ant properties usually follow "first value set wins" semantics.** For example:

~~~xml
<property file="build.properties"/>
<property name="java.release" value="17"/>
~~~

If `build.properties` or `-Djava.release=21` has already assigned a value, the second line is not an enforcement mechanism for version 17. Maintenance documentation must clearly state property sources and override behavior. If CI requires a mandatory version, add actual validation rather than merely declaring a default.

Distinguish between:

- **User-edited inputs:** sources and user-editable configuration files.
- **System-provided inputs:** pinned toolchains and dependencies, CI environment variables.
- **Generated inputs from other targets:** classes, generated sources, metadata.
- **Sensitive inputs:** credentials and secrets, provisioned only by an appropriate environment.

When a directory is both an output of `compile` and an input of `package`, document both relationships so users do not edit generated files only to have them overwritten on the next run.

## 5. Recording Outputs and Side Effects Accurately

For each public target, classify:

1. **Primary artifact:** what callers expect, e.g., `build/dist/sample-app.jar`.
2. **Intermediate outputs:** classes, generated sources, test reports, caches, or temporary files.
3. **Side effects:** deleting data, overwriting files, changing databases, uploading artifacts, or calling remote services.

Example:

| Target | Reads | Creates/writes | Deletes/other effects |
|---|---|---|---|
| `compile` | Sources and compile classpath | `build/classes/**` | May overwrite classes |
| `unit-test` | Test classes/data, libraries, test services | `build/reports/tests/**` | May update test DB if the suite has side effects |
| `package` | Classes/resources | `build/dist/sample-app.jar` | Overwrites existing JAR |
| `clean` | No prior build classes needed | No final artifact | Deletes `build/**` |
| `publish` | Verified JAR, credentials | Artifact in repository | Writes data to remote system |

When paths are configurable via properties, documentation must state the default, how to override it, and the impact on `clean`. When outputs include timestamps or versions in filenames, provide concrete examples and filename rules.

**A target that produces no JAR can still cause side effects.** `<exec>` tasks can modify files, push data to servers, or start background processes; test targets can create test schemas/databases. Describe *observable behavior*, not just the names of the internal Ant tasks.

### Documenting the Deletion Scope of `clean`

Example target deleting only project outputs:

~~~xml
<target name="clean"
        description="Delete only outputs under build/">
    <delete dir="build" quiet="true"/>
</target>
~~~

Here `build` is resolved relative to the project's `basedir`. If replaced with `<delete dir="${build.dir}">` where `build.dir` can be overridden via `-Dbuild.dir=...`, **validate the path before deleting**. An argument accidentally pointing to a source directory or shared folder can cause data loss. The target contract must state which paths are permitted for deletion and must never advertise a destructive target as "safe in all cases" without explicit bounds checks.

## 6. Ant Execution Conditions: `depends`, `if`, `unless`

### Dependencies Are Not Skip Conditions

Suppose:

~~~xml
<target name="internal.prepare">
    <mkdir dir="build/classes"/>
</target>

<target name="compile" depends="internal.prepare">
    <!-- Actual compiler -->
</target>

<target name="package" depends="compile">
    <!-- Create JAR -->
</target>
~~~

Invoking `ant package` causes Ant to process `internal.prepare` and `compile` before the body of `package`. In a normal invocation, Ant executes targets according to the dependency graph, rather than re-running a target every time another dependency branch references it.

Common point of confusion: evaluating target `compile` **does not mean** `<javac>` necessarily recompiles all sources. Tasks may skip work based on timestamps/inputs. Documentation should separate **which target is invoked** from **the actual work performed inside**.

### `if` / `unless` Check Property Existence

With basic syntax:

- `if="flag"`: runs the target body when property `flag` **is defined**.
- `unless="flag"`: runs the target body when property `flag` **is not defined**.

Ant does not treat the string `"false"` as an undefined property:

~~~xml
<property name="skip.tests" value="false"/>

<target name="test" unless="skip.tests">
    <!-- Target body does NOT run because skip.tests ALREADY EXISTS. -->
</target>
~~~

If users want a boolean option, derive a conditional property from an actual comparison:

~~~xml
<property name="with.integration.tests" value="false"/>

<condition property="integration.tests.enabled">
    <equals arg1="${with.integration.tests}"
            arg2="true"
            casesensitive="false"
            trim="true"/>
</condition>

<target name="integration-test"
        if="integration.tests.enabled"
        description="Run integration tests if enabled">
    <echo message="Integration tests enabled."/>
    <!-- Call real test runner here. -->
</target>
~~~

When running:

~~~bash
ant integration-test
ant -Dwith.integration.tests=true integration-test
~~~

The first command skips the body, while the second enables execution unless the conditional property was already set differently beforehand. For production builds, validate input values explicitly; a typo like `tru` should not silently cause tests to be skipped.

### Dependencies Can Run Even When a Target Is Skipped

This is an important detail to document if dependent targets have side effects:

~~~xml
<target name="prepare-test-service">
    <echo message="Running test service preparation step"/>
</target>

<target name="integration-test"
        depends="prepare-test-service"
        if="integration.tests.enabled">
    <echo message="Running integration tests"/>
</target>
~~~

Ant evaluates dependencies before deciding whether to run the **body** of `integration-test` based on `if`/`unless`. Thus `prepare-test-service` may still execute even when tests are skipped. If a prepare target actually starts services or alters a database, move the condition to the preparation step as well or redesign the dependency graph.

This changes what documentation must say: do not claim "`integration-test` does not touch the database when the flag is false" if a dependency already interacts with the database beforehand.

### Fail Early When Required Preconditions Are Missing

Example:

~~~xml
<target name="internal.validate-inputs">
    <available file="src/main/java"
               type="dir"
               property="source.exists"/>
    <fail unless="source.exists"
          message="Missing required source directory: src/main/java"/>
</target>
~~~

For required files, environments, or tools, errors should clearly state **the input name and expected value**. If misconfiguration causes a target to skip or continue silently, users may pick up incomplete artifacts and assume the build succeeded.

## 7. Self-Documenting `build.xml` Example for a Small Java Project

Here is a minimal configuration with four public targets and two internal targets. It assumes Java sources exist in `src/main/java`, a compatible JDK/Ant installation is available, and there are no external dependencies outside the JDK.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="sample-app" default="help" basedir=".">
    <description>
        Java build with Apache Ant.
        Public targets: help, compile, package, clean.
        Detailed contract: docs/BUILDING.md.
    </description>

    <property file="build.properties"/>
    <property name="java.release" value="17"/>

    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="build/dist"/>

    <target name="help"
            description="Show build instructions and documentation">
        <echo message="Run: ant -projecthelp"/>
        <echo message="Docs: docs/BUILDING.md"/>
    </target>

    <target name="internal.validate-inputs">
        <available file="${src.dir}"
                   type="dir"
                   property="source.dir.exists"/>
        <fail unless="source.dir.exists"
              message="Missing source directory src/main/java"/>
    </target>

    <target name="internal.prepare-dirs"
            depends="internal.validate-inputs">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile"
            depends="internal.prepare-dirs"
            description="Compile Java into build/classes">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="${java.release}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package"
            depends="compile"
            description="Create JAR build/dist/sample-app.jar">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/sample-app.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="clean"
            description="Delete outputs under build/">
        <delete dir="build" quiet="true"/>
    </target>
</project>
~~~

Invocation examples:

~~~bash
ant -projecthelp
ant compile
ant package
ant clean
ant clean package
~~~

**Actual contract of the example:**

| Target | Inputs | Outputs | Execution conditions | Side effects |
|---|---|---|---|---|
| `help` | `build.xml` | Console | Default, no class dependencies | Prints guidance |
| `compile` | `src/main/java`, JDK, `java.release` | `build/classes/**` | Validates source directory; compiler supports release | Creates/overwrites classes |
| `package` | Compile inputs, classes | `build/dist/sample-app.jar` | Depends on compile | Creates/overwrites JAR |
| `clean` | Project root | Produces no artifact | No dependencies | Deletes `build/**` |

This configuration has no test runner and no `classpathref` for external libraries. Projects with libraries or tests must add them to both the build and the documented contract. Likewise, if overriding path properties `src.dir`/`classes.dir`/`dist.dir` via CLI or config files is permitted, update the output description and `clean` policy accordingly.

Target names beginning with `internal.` are not private at the engine level: it is a naming convention so maintainers know not to build automation directly against those targets.

## 8. `docs/BUILDING.md` Documentation Template for Newcomers

Alongside `ant -p`, public command documentation should include copy-pasteable commands, environment prerequisites, outputs, and troubleshooting steps.

~~~markdown
# Building with Apache Ant

## Environment Requirements
- Apache Ant and JDK versions approved by the project.
- Run from the project root or via the repository wrapper script.
- Java sources present in src/main/java/.

## List Supported Commands
./scripts/antw.sh -projecthelp

## Compile
./scripts/antw.sh compile

Inputs: src/main/java/** and compile classpath.
Outputs: build/classes/.
Failures: missing sources or compiler failure.

## Package
./scripts/antw.sh clean package

Inputs: sources, dependencies, build config.
Outputs: build/dist/sample-app.jar.
Does not upload artifacts to external systems.

## Clean
./scripts/antw.sh clean

Deletes: build/ within the project.
Preserves: sources, configuration, and dependency caches.

## Java Release (if supported by project)
./scripts/antw.sh -Djava.release=17 package

## Troubleshooting
- Missing src/main/java/: check your checkout or project directory.
- Compiler does not support release: verify installed JDK.
- Cannot write JAR: check write permissions on build/dist.
~~~

In a real project, only provide wrapper commands if that script actually exists; document commands for Linux/macOS/Windows if multiple operating systems are supported. Documentation should also distinguish **clean builds** (`clean package`) from **incremental builds** (`package`) when tasks produce different outcomes due to prior outputs.

When the same target is called by CI and developers with different options, document separate examples for both contexts: toolchain versions, test services, properties, and permissions may differ.

## 9. Explicitly Publishing Conditions for Targets with External Impact

Targets such as `publish`, `deploy`, `sign`, `db-migrate`, or `upload-docs` require a more detailed contract because they affect repositories, servers, databases, or other external systems.

| Field to describe | Example |
|---|---|
| Authorized callers | Release pipeline or authorized operations role |
| Preconditions | Artifact built and tested; valid version/tag; permitted endpoint |
| Inputs | Artifact file, SHA-256, version, destination URL, credentials |
| Outputs | Artifact in repository or modified deployment environment |
| Side effects | Upload, overwrite, remote state update, service restart |
| Failures and recovery | Stop rules, avoiding partial publish, rollback/retry |
| Rerunnability | Can the same version be pushed a second time? |
| Evidence | Commit, toolchain version, artifact digest, publish log |

Example property-existence check:

~~~xml
<target name="internal.validate-publish">
    <fail unless="release.version"
          message="Missing release.version"/>
    <fail unless="publish.repository"
          message="Missing publish.repository"/>
</target>

<target name="publish"
        depends="internal.validate-publish,package"
        description="Publish artifact when preconditions are met">
    <!-- Invoke actual publisher here. -->
</target>
~~~

This illustrates **preliminary validation** only; `<fail unless="...">` checks that properties exist, not that values are valid or that publish authorization exists. Credentials must be provisioned through secure CI or environment mechanisms, never treating a user-supplied `-Dpublish.allowed=true` as proof of authorization. Real access control belongs in the CI system and target repository.

In the example, `depends="internal.validate-publish,package"` is ordered to fail on missing properties before running `package`. If `package` has side effects or takes significant time, dependency order has operational impact and must be documented accurately.

## 10. Skip, Up-to-Date, and Rerun Behavior

Ant invoking a target does not mean every task inside it reprocessed all inputs:

- `<javac>` may skip sources whose corresponding classes are considered newer by timestamp.
- `<uptodate>` can set a property indicating an output is considered current relative to declared sources.
- `if`/`unless` can skip a target's body even though earlier dependencies ran.
- `<antcall>` creates a separate target invocation context; property lifecycles and re-execution behavior must be understood when used instead of `depends`.
- Running `ant package` a second time is a new invocation, distinct from a target appearing multiple times in the dependency graph of a single invocation.

Example up-to-date check:

~~~xml
<target name="internal.check-report">
    <uptodate property="report.current"
              targetfile="build/reports/summary.txt">
        <srcfiles dir="src/report-data" includes="**/*.csv"/>
    </uptodate>
</target>

<target name="generate-report"
        depends="internal.check-report"
        unless="report.current"
        description="Generate report when inputs change">
    <!-- Project's actual generator producing summary.txt. -->
</target>
~~~

This snippet assumes `src/report-data` and the generator exist. Deleted inputs, generator version upgrades, or configuration changes outside the listed source files must be handled separately. **Timestamps do not guarantee identical output bytes** when tools, dependencies, or configurations change.

When documenting rerunnability, state:

1. Can the target be invoked multiple times on the same checkout?
2. Does it overwrite outputs or fail if outputs already exist?
3. If interrupted mid-run, can it leave temporary files or partial outputs behind?
4. Is `clean` or a clean workspace required before a release build?
5. Does it produce irreversible remote side effects?

For instance, a `package` target may be safely rerunnable for its own output paths; that alone does not prove two JARs share the same SHA-256 if timestamps or entry ordering vary. A `publish` target may need safeguards against re-publishing the same version.

## 11. Recording Failures and Completion Evidence for Operators

Documentation should help distinguish four states:

| State | Indicator |
|---|---|
| **Succeeded** | Ant exits successfully; expected outputs exist at published paths |
| **Conditionally skipped** | `if`/`unless` property or up-to-date check bypassed the target body |
| **Failed before running** | Missing required files, tools, configuration, permissions, or services |
| **Failed during execution** | Compiler/test/generator/CLI error or unable to write output |

A clear error message includes the input name and context:

~~~xml
<fail unless="source.dir.exists"
      message="Missing directory src/main/java (project root)."/>
~~~

If a target runs an executable via `<exec>`, define the exit status policy, such as `failonerror="true"` or inspecting the result property. A build should not proceed to produce a release artifact from a failing CLI step without explicit error handling.

For test targets, document whether test failures fail the job, where reports are written, and whether finding zero tests is treated as success. For publish targets, state whether failed uploads can leave partial remote artifacts and what steps are required on retry.

## 12. Using Target Diagrams to Show Data Flow

A short dependency diagram helps when public targets traverse multiple layers:

~~~mermaid
flowchart LR
    A["package"] --> B["compile"]
    B --> C["internal.prepare-dirs"]
    C --> D["internal.validate-inputs"]
    D --> E["Validate sources"]
    C --> F["Create build/classes"]
    B --> G["Generate classes"]
    A --> H["Create build/dist/sample-app.jar"]
    X["clean"] --> Y["Delete build/"]
    Z["help"] --> W["Display instructions"]
~~~

Arrows from a target to its dependency express **dependency requirements**, while at execution time the dependency must finish before the dependent target's body runs. For targets involving network calls, databases, or file deletion, annotate side effects on the corresponding nodes so reviewers do not mistake a "build-only" target that actually triggers external side effects.

Diagrams stay valuable when updated alongside `depends`. Do not substitute a pretty diagram for the input/output contract users need to look up.

## 13. Maintaining Contracts During Build Refactoring

Changes that look internal can break how others use targets:

- Renaming `jar` to `package` breaks legacy CI scripts.
- Moving output from `dist/app.jar` to `build/dist/app.jar` causes upload steps to miss the file.
- Adding `depends="prepare-db"` introduces a new side effect to a test target.
- Changing a property default or switching `if` to `unless` alters skip behavior.
- Changing `clean` to delete additional caches or generated sources outside its published scope.

When modifying a public target, update together in the same change:

1. **Callers:** commands in README, scripts, CI/CD workflows, and dependent targets.
2. **Syntax:** target names, properties, default values, overrides, working directory.
3. **Conditions:** dependencies, `if`/`unless`, validation, and skip behavior.
4. **Inputs/outputs:** paths, artifact names, report formats, side effects.
5. **Near-code descriptions:** project/target `description` attributes and key comments.
6. **Long-form docs:** contract tables, CLI examples, and troubleshooting.
7. **Compatibility:** whether a temporary alias is needed for the old target name.
8. **Verification:** run appropriate builds/tests and observe outputs and exit codes across the change scope.

Example of keeping the old name during a transition:

~~~xml
<target name="package"
        depends="compile"
        description="Create main artifact">
    <!-- Packaging logic here. -->
</target>

<target name="jar"
        depends="package"
        description="Temporary alias; migrate to package">
    <echo message="Target jar will be replaced by package."/>
</target>
~~~

With this setup, callers running `ant jar` still execute `package` before seeing the notice. If the project plans a removal date for the alias, document that milestone clearly. Renaming public commands should be treated like changing an API with external consumers.

If the build is split into subfiles via `<import>` or `<include>`, documentation should describe the public target set of the **overall project**. Do not force users to assemble target lists manually from multiple XML files.

## 14. Contract Template for Adding New Targets

You can use the following template for each supported target:

~~~markdown
## <target name>

**Purpose:** <Action and outcome received by caller>

**Callers:** <Developer / CI / Release operator>

**Invocation:** ant <target name> [supported properties]

**Preconditions:**
- <Required Ant, JDK, toolchain, files, and services>
- <Required permissions and configuration>

**Properties and environment:**
| Name | Required | Default | Valid values |
|---|---|---|---|
| <property> | Yes/No | <value> | <rules> |

**Dependencies:** <Dependent targets and their side effects>

**Inputs:** <Sources, config, JARs, executables, and services>

**Outputs:** <Artifacts, reports, logs, remote state>

**Run/skip conditions:** <if/unless, up-to-date, CI policy>

**Side effects:** <Creates, overwrites, deletes, uploads, DB changes>

**Success:** <Observable signs>

**Failure:** <Conditions and output state on error>

**Rerun:** <Idempotence, clean, retry, overwrite>

**Examples:** <Actual project CLI commands>

**References:** <Additional files or operational docs>
~~~

This is strictly a **presentation template**, not a default contract automatically satisfied by every Ant project. For a small target like `help`, a short paragraph suffices; for `publish`, every permission check, artifact detail, and retry behavior must be spelled out.

## 15. Desired Maintenance Outcome

Suppose a teammate just cloned the repository and needs to "build a JAR for testing." When the build contract is well documented, they can check the toolchain guide, run `ant -projecthelp`, pick `package`, see which sources/JDK are required, run the exact example command, retrieve the JAR at the documented path, and know that the command does not upload anything to a server.

When the command fails, they can match errors like "missing source", "compiler does not support release", or "unable to write output" against the troubleshooting section; when it succeeds, they can verify the artifact and know which files `clean` will remove on the next run.

**Core principle:** every public Ant target needs an easy-to-find, verifiable contract covering **invocation, inputs, outputs, execution conditions, dependencies, side effects, failure modes, and rerunnability**. Keeping XML `description` attributes synchronized with build documentation turns Ant commands into a stable interface as code, pipelines, and teams evolve.
