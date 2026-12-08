# Orchestrating Multi-Project Systems with `ant` or `subant`

In a Java system containing multiple applications, libraries, and services, each project may own its own `build.xml`. Each project compiles, tests, packages, and manages resources according to its own requirements; at the same time, the development team still wants **a single common command** to verify or build a system-wide distribution. Apache Ant provides two very useful tasks for this scenario: `<ant>` to invoke **a single subproject**, and `<subant>` to invoke **a group of subprojects**.

Multi-project orchestration is not merely running a batch of XML files. The top-level build must decide which projects are selected, which ordering matters, which properties are passed down, which errors must halt the entire workflow, and which artifacts are produced. This exercise walks from a small workspace to a system with inter-module dependencies, along with reading logs and organizing commands for CI.

## 1. Real-World Scenario: Multiple Projects, Multiple Buildfiles

Suppose a system consists of three Java modules:

```text
workspace/
├── build.xml                    # System-level orchestration
├── modules/
│   ├── common/
│   │   ├── build.xml
│   │   └── src/main/java/
│   ├── service/
│   │   ├── build.xml
│   │   └── src/main/java/
│   └── admin/
│       ├── build.xml
│       └── src/main/java/
└── README.md
```

Desired goals:

- A developer can run `modules/service/build.xml` individually when editing only `service`.
- A pipeline can ask all three modules to run the `verify` target.
- `common` can be ordered to run before `service` when `service` actually consumes `common`'s artifact.
- If any module fails, the orchestration command returns an error so CI catches it.
- Paths, parameters, and logs clearly indicate which project is currently being processed.

There is no need to merge every target into one massive buildfile. Each module can keep its internal configuration; `workspace/build.xml` solely handles orchestration.

## 2. Distinguishing `ant`, `subant`, and `antcall`

These three tasks look similar yet serve different purposes:

| Task | Primary Effect | When to Use |
| --- | --- | --- |
| `<ant>` | Runs a target in **another Ant buildfile/project** | Calling a specific module, controlling order and per-module parameters |
| `<subant>` | Runs the same target across **multiple buildfiles or project directories** | Scanning a set of modules sharing a uniform build interface, e.g., `verify` for every module |
| `<antcall>` | Re-invokes a target in **the same buildfile** via a nested Ant call | Reusing an internal target for a specific reason; not the primary tool for multi-buildfile orchestration |

With `<ant>` and `<subant>`, each invocation initializes a child Ant project context. This differs from a target using `depends` to execute targets within the same project. Normal sub-invocations execute as Ant tasks inside the running Ant JVM; do not assume each `<ant>` call automatically spawns an independent Java OS process.

Syntax examples:

```xml
<!-- Run a single subproject. -->
<ant dir="modules/common"
     antfile="build.xml"
     target="verify"/>
```

```xml
<!-- Run the verify target across a group of buildfiles. -->
<subant target="verify">
    <fileset dir="modules" includes="*/build.xml"/>
</subant>
```

`<subant>` cannot infer business dependencies among `common`, `service`, and `admin` from directory names alone. When one project needs an artifact produced by another, model that dependency explicitly and choose an ordered orchestration approach.

## 3. Preparing a Consistent Target Interface for Each Module

Before using `<subant>`, standardize the meaning of targets that the top-level build will invoke. For example:

| Module Target | Responsibility |
| --- | --- |
| `clean` | Removes outputs produced by the module itself, within managed scope |
| `compile` | Compiles main source code |
| `test` | Runs tests supported by that module |
| `package` | Builds the module's artifact |
| `verify` | Runs the required verification steps for the module |

Not every module must be identical internally. A library module may produce a JAR, a web module a WAR, and a resource module a ZIP. What matters is that **targets called by the top-level build have sufficiently consistent semantics**. If `<subant target="verify">` is used, every selected module must declare a `verify` target.

Minimal illustrative buildfile for the `common` module:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="common" default="verify" basedir=".">
    <property name="src.dir" location="src/main/java"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="dist"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="validate">
        <available file="${src.dir}"
                   type="dir"
                   property="source.exists"/>
        <fail unless="source.exists"
              message="Expected src/main/java in this module"/>
    </target>

    <target name="compile" depends="validate">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/common.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="verify" depends="package">
        <available file="${dist.dir}/common.jar"
                   type="file"
                   property="artifact.exists"/>
        <fail unless="artifact.exists"
              message="common.jar was not created"/>
    </target>
</project>
```

In this example, `verify` checks that the artifact was created. It **does not run unit tests yet**; in a real project, add a `test` target and make `verify` depend on tests whenever testing is mandatory.

The `service` and `admin` modules can follow the same design, updating `project name`, JAR names, and source/library settings as needed. In the orchestration examples below, all three modules are assumed to declare `verify` and `clean` and have the required source directories.

Run `common` individually to see how it works:

```bash
ant -f modules/common/build.xml verify
```

This command assumes the terminal is in `workspace`. Ant reads `modules/common/build.xml`; because each buildfile specifies `basedir="."`, relative paths inside a subproject resolve relative to the base directory Ant assigns to that project. For consistent orchestration, the next examples specify `dir` explicitly for each sub-invocation.

## 4. Invoking a Single Subproject with `<ant>`

Create `workspace/build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="workspace" default="verify-common" basedir=".">
    <target name="verify-common">
        <ant dir="modules/common"
             antfile="build.xml"
             target="verify"
             inheritAll="false"
             inheritRefs="false"/>
    </target>
</project>
```

Invoke:

```bash
ant -f build.xml verify-common
```

In the `<ant>` call:

- `dir="modules/common"` specifies the directory in which the subproject executes.
- `antfile="build.xml"` specifies the subproject's Ant file, relative to `dir` in this example.
- `target="verify"` specifies the target the child Ant execution will run.
- `inheritAll="false"` prevents standard properties from automatically leaking from parent to child.
- `inheritRefs="false"` avoids automatically passing parent references to the subproject.

If `target` is omitted, the child Ant execution runs the default target of the child buildfile. For orchestration, specifying `target` explicitly is clearer because the parent relies on a specific contract, e.g., "every module must support `verify`."

### Do Not Confuse Working Directory with Buildfile Location

A common mistake is specifying `antfile` relative to the repository root while `dir` already points to the module:

```xml
<!-- Easy to confuse path scope. -->
<ant dir="modules/common"
     antfile="modules/common/build.xml"
     target="verify"/>
```

Use the pair `dir="modules/common"` and `antfile="build.xml"` as shown above to state the subproject buildfile location cleanly. When troubleshooting path issues, run `ant -verbose` to inspect which buildfiles are loaded and how paths resolve.

### How Does a Child `<ant>` Call Affect the Parent Build?

Ant runs the requested target inside a child project context. Tasks such as `<mkdir>`, `<javac>`, and `<jar>` in the module still write outputs to the shared filesystem. Thus, having separate project contexts **does not automatically isolate filesystem outputs**.

Each module should write outputs inside its own tree (`modules/common/build`, `modules/service/build`, ...). If every module wrote into `workspace/build/classes` without separation, tasks could overwrite or accidentally consume another module's files.

## 5. Orchestrating Multiple Projects in Deterministic Order with Multiple `<ant>` Calls

Suppose `service` uses the JAR produced by `common`. The top-level build can then execute `common` first, followed by `service`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="workspace" default="verify-all" basedir=".">

    <target name="verify-common">
        <ant dir="modules/common"
             antfile="build.xml"
             target="verify"
             inheritAll="false"/>
    </target>

    <target name="verify-service" depends="verify-common">
        <ant dir="modules/service"
             antfile="build.xml"
             target="verify"
             inheritAll="false"/>
    </target>

    <target name="verify-admin" depends="verify-service">
        <ant dir="modules/admin"
             antfile="build.xml"
             target="verify"
             inheritAll="false"/>
    </target>

    <target name="verify-all" depends="verify-admin">
        <echo message="All requested modules completed"/>
    </target>
</project>
```

Intentional execution order:

```text
verify-all
    |
    v
verify-admin
    |
    v
verify-service
    |
    v
verify-common

Actual execution order:
common → service → admin → verify-all
```

Run:

```bash
ant -f build.xml verify-all
```

Ant resolves parent `depends` relationships before invoking child targets. If `verify-common` fails, `verify-service`, `verify-admin`, and `verify-all` normally do not proceed because the failure propagates upward.

**Key point:** `depends="verify-common"` in the parent build only defines orchestration order. It does not automatically add `common.jar` to `service`'s classpath. The `service` module must still declare a dependency on that JAR or a published artifact.

Example inside `modules/service/build.xml` when referencing a JAR built in another module:

```xml
<path id="compile.classpath">
    <pathelement location="../common/dist/common.jar"/>
</path>

<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

The snippet above illustrates a service target, not a complete `build.xml`. `../common/dist/common.jar` resolves relative to `service`'s base directory; in large repositories, decoupling modules via an artifact repository or explicitly declared properties is cleaner than implicit cross-directory paths.

A long-lived multi-module system eventually needs JAR versioning, transitive dependency management, and artifact reuse. `<ant>` only orchestrates execution; it does not provide full artifact dependency management like Maven or Gradle.

## 6. Running the Same Target Across Multiple Projects with `<subant>`

When independent modules all expose a `verify` target, three repetitive `<ant>` elements can be replaced by one `<subant>`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="workspace" default="verify-modules" basedir=".">
    <target name="verify-modules">
        <subant target="verify"
                inheritAll="false"
                inheritRefs="false"
                failonerror="true">
            <fileset dir="modules"
                     includes="*/build.xml"/>
        </subant>
    </target>
</project>
```

Run:

```bash
ant -f build.xml verify-modules
```

`<subant>` gathers buildfiles matching `*/build.xml` inside `modules` and runs the `verify` target on each project. Adding a qualifying `modules/reporting/build.xml` automatically includes it without adding another `<ant>` block.

Key prerequisites for using this pattern:

1. Selected modules must have valid buildfiles.
2. Every module must provide the requested target (`verify`).
3. The FileSet scope must not accidentally include the parent buildfile or example directories not meant to run.
4. Never rely on `fileset` iteration order to satisfy inter-module dependencies.
5. Each module manages its own outputs and ensures required environment settings are present.

`<subant>` suits "same operation, many projects" tasks such as checking configurations or testing **independent** modules. When one module consumes another module's artifact, establish explicit dependency ordering instead of assuming listing buildfiles implies build order.

### Comparing Both Approaches

| Criterion | Multiple `<ant>` Calls | Single `<subant>` |
| --- | --- | --- |
| Module count | Small, fixed selection or custom per-module steps | Many modules sharing a uniform target interface |
| Ordering control | Explicit via task order or `depends` | Never rely on FileSet order to express dependencies |
| Per-module configuration | Easy to pass distinct properties per call | Primarily shares common config across the module set |
| Adding a module | Usually requires adding a call/target | Automatically picked up if matching the FileSet pattern |
| Catching missing targets | Clear which module was invoked | Fails when encountering a buildfile lacking the target |
| Best suited for | Systems with dependencies and specialized steps | Systems with many equivalent, independent modules |

## 7. Selecting the Right Modules: Avoid Scanning Too Broadly

The following example is dangerously broad in scope:

```xml
<subant target="verify">
    <fileset dir="." includes="**/build.xml"/>
</subant>
```

It could pick up the root orchestrator buildfile itself, sample buildfiles inside documentation, or excluded modules. Selecting the parent buildfile can trigger recursive invocation loops when the parent calls `subant` again—distinct from static circular target dependencies within one project, and harder to diagnose.

Restrict the scope:

```xml
<subant target="verify" failonerror="true">
    <fileset dir="modules" includes="*/build.xml">
        <exclude name="sandbox/**"/>
        <exclude name="examples/**"/>
    </fileset>
</subant>
```

In this layout, `*/build.xml` targets only buildfiles one directory level beneath `modules`. If a project nests modules deeper, adjust patterns to match repository conventions; never blindly widen to `**/build.xml` without knowing what other buildfiles exist.

If modules follow a fixed list, orchestrate them via ordered `<ant>` calls. In large systems, distinguish **the official list of buildable modules** from "every folder that happens to contain a `build.xml`."

## 8. Passing Configuration from Parent Build to Modules

Multi-project builds frequently share parameters such as release versions, runtime profiles, or artifact repository paths. `<ant>` supports nested `<property>` elements to pass parameters intentionally:

```xml
<target name="package-service">
    <ant dir="modules/service"
         antfile="build.xml"
         target="package"
         inheritAll="false">
        <property name="build.profile" value="ci"/>
        <property name="release.version" value="2.3.0"/>
    </ant>
</target>
```

The child buildfile can read them:

```xml
<target name="show-configuration">
    <echo message="Profile: ${build.profile}"/>
    <echo message="Release: ${release.version}"/>
</target>
```

To let CI control the version, declare the property in the parent build:

```xml
<project name="workspace" default="verify-service" basedir=".">
    <property name="release.version" value="0.0.0-SNAPSHOT"/>

    <target name="verify-service">
        <ant dir="modules/service"
             antfile="build.xml"
             target="verify"
             inheritAll="false">
            <property name="release.version"
                      value="${release.version}"/>
        </ant>
    </target>
</project>
```

Run:

```bash
ant -f build.xml -Drelease.version=2.3.0 verify-service
```

Ant properties are normally set once. Command-line properties (`-D`) have special status and still propagate into child Ant invocations even when `inheritAll="false"`. Thus, `inheritAll="false"` **reduces unintended inheritance of parent properties**, rather than completely isolating child builds from user-supplied command-line properties.

If a module receives deletion/output paths or release parameters, the module itself should validate final resolved values before acting. Never treat a parent default property as immutable against command-line overrides.

### Passing Shared Properties to `subant`

`subant` also accepts shared properties for child invocations:

```xml
<target name="verify-modules">
    <subant target="verify"
            inheritAll="false"
            failonerror="true">
        <property name="build.profile" value="ci"/>
        <fileset dir="modules" includes="*/build.xml"/>
    </subant>
</target>
```

Every selected module receives `build.profile` according to Ant child rules. If one module needs highly specialized configuration (such as a unique test endpoint), calling it via a dedicated `<ant>` element is usually clearer than overcomplicating a shared `subant`.

## 9. `inheritAll` and `inheritRefs`: Controlled Inheritance

These two attributes are often confused:

| Attribute | Controls | When to Consider |
| --- | --- | --- |
| `inheritAll` | Inheritance of regular properties from parent to child project | Set `false` to stop modules from accidentally relying on orchestrator properties |
| `inheritRefs` | Inheritance of `id`-named references from parent | Set `false` when each module defines its own paths and filesets |

Ant references can be `path`, `fileset`, or other data types with an `id`:

```xml
<path id="parent.classpath">
    <pathelement location="tools/tool.jar"/>
</path>
```

If a child module depends on `parent.classpath` and the parent does not pass that reference, the child build fails. Conversely, inheriting all references risks ID collisions or behavior differing from standalone module builds.

A maintainable design keeps **each sub-module self-contained with its own configuration**, passing only select properties describing environment or version. If sharing a reference is truly necessary, document its exact name, role, and standalone build behavior.

Never use inheritance to paper over missing library declarations in a module. If building from the parent succeeds while building the module directly fails, the module has an implicit dependency that needs fixing.

## 10. Error Handling: Module Failures Must Be Visible

In CI, if any module fails to compile or fails tests, the entire job should fail. `<ant>` and `<subant>` support `failonerror` to control failure propagation from child calls.

Example:

```xml
<target name="verify-all">
    <subant target="verify"
            failonerror="true"
            inheritAll="false">
        <fileset dir="modules" includes="*/build.xml"/>
    </subant>
</target>
```

When a child call fails, `failonerror="true"` fails the orchestrating task and prevents normal continuation. This is the desired behavior for quality-check builds.

You can set `failonerror="false"` when wanting to attempt remaining modules to gather diagnostics, but **never use it casually in pipelines that require every module to pass**. If failures are ignored and the summary target completes cleanly, CI may report green even though part of the system failed.

Avoid patterns like:

```xml
<!-- Hides failures if the overall result is treated as success. -->
<subant target="verify" failonerror="false">
    <fileset dir="modules" includes="*/build.xml"/>
</subant>
```

If you need an aggregated failure report across multiple modules, design explicit status collection and fail at the end. Setting `false` alone does not aggregate failures into a reliable CI failure signal.

## 11. Distinguishing Parent Build Errors from Sub-Module Errors

When running `ant -f build.xml verify-all`, logs can span multiple layers:

```text
Buildfile: .../workspace/build.xml

verify-common:
    [ant] Entering .../modules/common/build.xml
    ...

verify-service:
    [ant] Entering .../modules/service/build.xml
    ...
BUILD FAILED
.../modules/service/build.xml:...: ...
```

This is an illustrative log: exact formatting depends on Ant version, tasks, and logging mode. To find the root cause:

1. Identify **the first failing module**.
2. Locate the actual error message inside the child buildfile, before the outer `BUILD FAILED` summary.
3. Check `dir`, `antfile`, target name, and properties passed by the parent call.
4. Run the equivalent command directly inside the child module to isolate the issue.
5. Once the child module builds standalone, return to the orchestrator command to verify ordering and passed settings.

For example, when `service` fails:

```bash
ant -f modules/service/build.xml -verbose verify
```

If the parent build passed `build.profile=ci`, include the corresponding flag when reproducing standalone:

```bash
ant -f modules/service/build.xml -Dbuild.profile=ci -verbose verify
```

Common multi-buildfile failures include a missing target in one module, wrong relative paths, an unbuilt upstream module JAR, missing classpath libraries, unset properties, or outputs overwritten across modules.

## 12. Same Target Name, Different Roles: Designing a Sub-Build "Contract"

A project could declare:

```xml
<target name="verify">
    <echo message="Everything is fine"/>
</target>
```

Even though `<subant target="verify">` succeeds, that does not mean the module compiled or ran tests. A shared contract should define:

- What `verify` checks: compilation, unit tests, integration tests, static analysis, artifact verification?
- What conditions cause the target to fail?
- Where are results written?
- Are modules allowed to skip tests, and under what flags?
- Does it create or delete any files outside the module?

Having multiple modules expose `verify` is only valuable when their targets share equivalent commitments, not merely identical names. This is especially crucial when `subant` automatically discovers new modules via a FileSet pattern.

Set the `description` attribute on public targets so users can inspect them with `ant -projecthelp`:

```xml
<target name="verify" description="Build and verify this module">
    <!-- compile / test / package per module policy -->
</target>
```

Running `ant -f modules/common/build.xml -projecthelp` displays targets with descriptions. Note that the concise `-projecthelp` listing may omit internal targets lacking `description`.

## 13. Cleaning Multiple Module Outputs with `subant`

Assume each module's `clean` target deletes **only** its own output directories. You can add a workspace-wide clean target:

```xml
<target name="clean-modules">
    <subant target="clean"
            inheritAll="false"
            failonerror="true">
        <fileset dir="modules" includes="*/build.xml"/>
    </subant>
</target>
```

Command:

```bash
ant -f build.xml clean-modules
```

Because this affects the filesystem across multiple modules, verify that the module selection is exact and every module's `clean` has a safe scope. `subant` only orchestrates; it does not verify whether a child target deletes outside its boundaries.

**Avoid** configurations like:

```xml
<target name="clean-modules">
    <subant target="delete-all">
        <fileset dir="." includes="**/build.xml"/>
    </subant>
</target>
```

With an overly broad pattern, the parent build could invoke unintended buildfiles, especially if some project defines `delete-all` with a different meaning. Safer design uses a standardized `clean` contract, narrow FileSet selection, and avoids embedding destructive cleans inside normal build targets by default.

## 14. Applying Orchestration to Systems with Inter-Module Dependencies

Consider this relationship:

```text
common
  |
  v
service
  |
  v
admin
```

Arrows show artifacts flowing from provider to consumer: `service` needs `common`'s output, and `admin` needs `service`'s output. The logical build order is `common → service → admin`.

For this dependency chain, three explicitly ordered `<ant>` targets are straightforward to control:

```xml
<project name="workspace" default="all" basedir=".">
    <target name="build-common">
        <ant dir="modules/common"
             antfile="build.xml"
             target="package"
             inheritAll="false"/>
    </target>

    <target name="build-service" depends="build-common">
        <ant dir="modules/service"
             antfile="build.xml"
             target="package"
             inheritAll="false"/>
    </target>

    <target name="build-admin" depends="build-service">
        <ant dir="modules/admin"
             antfile="build.xml"
             target="package"
             inheritAll="false"/>
    </target>

    <target name="all" depends="build-admin"/>
</project>
```

In real projects, build order is only half of dependency management. `service` must reference the exact `common` JAR, version, and path; `admin` must do the same for `service`. In larger projects, connecting through an artifact repository with versioned dependency declarations is far more maintainable than implicitly copying JARs between sibling directories.

Never run `<subant>` over an auto-discovered list expecting it to magically sort module dependencies. Even if one run happens to succeed in order, it does not reliably model build dependencies.

### Grouping: Dependent Core First, Independent Features Afterward

A system may have a few core modules needing strict order alongside independent feature modules:

```text
core-api
   |
   v
core-impl
   |
   +-- feature-a
   +-- feature-b
   +-- feature-c
```

You can use `<ant>` to build the core, then `<subant>` to run `verify` across the feature modules:

```xml
<project name="workspace" default="all" basedir=".">
    <target name="build-core-api">
        <ant dir="modules/core-api" target="package"
             inheritAll="false"/>
    </target>

    <target name="build-core-impl" depends="build-core-api">
        <ant dir="modules/core-impl" target="package"
             inheritAll="false"/>
    </target>

    <target name="verify-features" depends="build-core-impl">
        <subant target="verify"
                inheritAll="false"
                failonerror="true">
            <fileset dir="modules"
                     includes="feature-*/build.xml"/>
        </subant>
    </target>

    <target name="all" depends="verify-features"/>
</project>
```

This illustrates **two-tier orchestration**: core modules follow explicit ordering, while feature modules use a pattern because all follow the same `verify` contract. To include a new feature in the build, ensure it matches the FileSet pattern and properly declares dependencies on core artifacts.

## 15. Running the Top-Level Build in CI and Locally

Common commands at the repository root:

```bash
ant -f build.xml -projecthelp
ant -f build.xml verify-all
ant -f build.xml -Dbuild.profile=ci verify-all
ant -f build.xml -verbose verify-all
```

CLI conventions should remain consistent between developer machines and CI. The same `build.xml` can run across Windows, Linux, and macOS, provided Java/Ant versions, file paths, external executables, encoding, and permissions are controlled. Those belong to the execution environment and are not automatically normalized by `subant`.

A typical pipeline:

```text
Checkout repository
        |
        v
Set up JDK + Ant
        |
        v
ant -f build.xml verify-all
        |
        +--> module common: compile / test / package
        |
        +--> module service: compile / test / package
        |
        +--> module admin: compile / test / package
        |
        v
Collect artifacts / reports
```

If modules require credentials or external endpoints, CI should manage secrets and permissions separately. Never store passwords in `build.xml` or leak credentials into `-verbose` logs. Simply orchestrating via `<ant>` does not mean every module should access another module's sensitive resources.

Build orchestration and **release publishing** should remain distinct. `verify-all` can run routinely, whereas a `publish-all` target requires explicit approvals, versioning, permissions, and destination checks before modifying repositories or live environments.

## 16. Assembling a Combined Distribution Bundle

Once individual modules have built their artifacts, a parent target can gather them into a staging folder:

```xml
<project name="workspace" default="bundle-all" basedir=".">
    <target name="build-common">
        <ant dir="modules/common" target="package"
             inheritAll="false"/>
    </target>

    <target name="build-service" depends="build-common">
        <ant dir="modules/service" target="package"
             inheritAll="false"/>
    </target>

    <target name="bundle-all" depends="build-service">
        <mkdir dir="build/distribution/lib"/>

        <copy file="modules/common/dist/common.jar"
              todir="build/distribution/lib"/>
        <copy file="modules/service/dist/service.jar"
              todir="build/distribution/lib"/>

        <zip destfile="build/system-distribution.zip"
             basedir="build/distribution"/>
    </target>
</project>
```

This shows bundling two modules; `service.jar` must be created by `service`'s `package` target. The parent build manages `build/distribution`, while each module continues managing its own `dist` directory. Run:

```bash
ant -f build.xml bundle-all
```

In real systems, decide whether to clean staging before assembling artifacts so ZIPs do not retain stale files. Also verify that input artifacts exist, carry the right version, and are not mixed from prior builds. A successful `<copy>` only confirms files were copied as configured—not that the artifacts match the current commit or passed all tests.

## 17. When Should You Call Module-Specific Targets?

A system may combine a shared `verify` target with specialized targets:

```xml
<target name="verify-service">
    <ant dir="modules/service" target="integration-test"
         inheritAll="false"/>
</target>

<target name="docs-admin">
    <ant dir="modules/admin" target="generate-docs"
         inheritAll="false"/>
</target>
```

There is no reason to force every module to implement `integration-test` when only `service` needs it. In this case, `<ant>` clarifies intent and avoids over-generalizing `<subant>`.

Conversely, a set of modules all supporting `lint`, `compile`, or `verify` with a uniform interface fits `subant` well. Combining both tasks keeps top-level builds explicit for critical steps while concise for repetitive ones.

## 18. Common Multi-Project Orchestration Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Target "verify" does not exist` | A selected module lacks a `verify` target | Inspect module buildfiles and shared target contract |
| `Basedir ... does not exist` | Wrong `dir` or module moved | Fix relative path from parent build |
| `Buildfile ... does not exist` | Confused `antfile` when `dir` is already set | Use `dir="modules/x" antfile="build.xml"` |
| Child module works standalone, fails from parent | Differing properties, references, basedir, or environment | Check `inheritAll`/`inheritRefs` and passed properties |
| Service reports missing `common` classes | Build order enforced without classpath/artifact declaration | Add `common`'s artifact to `service`'s dependencies |
| Infinite recursive build loop | `subant` FileSet accidentally matched the orchestrator | Narrow directory and FileSet patterns |
| CI reports green despite module failure | `failonerror="false"` or error swallowed | Ensure errors propagate and CI receives non-zero exit code |
| Distribution contains stale JARs | Reused outputs/staging from a prior run | Clean managed staging and validate source artifacts |
| Two modules overwrite the same file | Shared output directory or duplicate destination filename | Separate per-module outputs; aggregate intentionally in parent |
| Order-dependent modules grouped in shared FileSet | Module dependencies not modeled | Use `<ant>` with `depends` or a dedicated dependency model |

Another common issue is running `ant -f build.xml clean verify-all` causing cleanup and builds in an unexpected sequence when nested targets are complex. Keep naming and dependencies consistent, separate `clean-modules` from regular build targets, and check deletion scope in every child buildfile.

### Quick Log-Reading Tips

When a top-level build fails, do not start by editing every module. Find **the first module with an actual error**, inspect the pointed task and file, and reproduce locally:

```bash
ant -f modules/service/build.xml -verbose verify
```

Once the module succeeds standalone, re-run from the parent:

```bash
ant -f build.xml -verbose verify-all
```

Comparing the two outputs quickly reveals hidden dependencies on build order or orchestrator-passed properties.

## 19. Hands-On Practice: From Three Independent Modules to a Dependent System

### Part A — Running Each Module Independently

Create three modules (`common`, `service`, `admin`) with their own `build.xml`. Each module has a `verify` target building or checking its own artifact. Run each module separately to establish clear boundaries:

```bash
ant -f modules/common/build.xml verify
ant -f modules/service/build.xml verify
ant -f modules/admin/build.xml verify
```

If all commands succeed, each module has a working standalone entry point. If any module requires machine-specific manual files to pass, move that setup into the build or declare the dependency explicitly.

### Part B — Orchestrating with `subant`

Write the parent target:

```xml
<target name="verify-all-independent">
    <subant target="verify"
            inheritAll="false"
            failonerror="true">
        <fileset dir="modules" includes="*/build.xml"/>
    </subant>
</target>
```

Run:

```bash
ant -f build.xml verify-all-independent
```

Add another module with a `build.xml` and `verify` target inside `modules`. When the FileSet pattern covers it, the parent target automatically picks it up. Temporarily rename the target in one module to observe Ant catching the missing contract, then restore the proper target name.

### Part C — Adding a `common` → `service` Dependency

Update `service` to consume `common.jar` and declare the exact classpath in `service`'s buildfile. Switch the top-level build to ordered invocations:

```xml
<target name="verify-common">
    <ant dir="modules/common" target="verify"
         inheritAll="false"/>
</target>
<target name="verify-service" depends="verify-common">
    <ant dir="modules/service" target="verify"
         inheritAll="false"/>
</target>
```

Running `verify-service` from the parent processes `common` first, while `service` consumes `common`'s artifact through its own dependency config. Do not treat running `subant` across all modules as an ordering mechanism when such dependencies exist.

### Part D — Controlling Errors and Outputs

In a test module, introduce a recoverable compilation error to observe the parent build failing. Fix the error, re-run, and confirm each module places its artifacts in its own directory. When bundling artifacts, never collect files using an overly broad pattern across the entire repository.

For real cleanup or publishing operations, test only on sandbox projects and explicitly specified paths; learning failure behavior never requires deleting files outside the build scope.

## 20. Scaling Multi-Project Designs

As module counts grow, orchestration requires additional operational discipline:

1. **Clear module boundaries:** each module owns its buildfile, sources, dependencies, and outputs.
2. **Public target contracts:** targets such as `verify`, `package`, and `clean` have documented semantics.
3. **Explicit module dependencies:** ordered modules use a clear DAG rather than filesystem discovery order.
4. **Bounded, validated properties:** pass only required parameters; avoid uncontrolled inheritance from developer environments.
5. **Strict FileSet scoping:** `subant` selects only authorized modules.
6. **Errors propagate to CI:** one failing module fails the system pipeline when policy requires it.
7. **Separated outputs:** module artifacts reside in known locations; distribution assembly happens at the parent layer.
8. **Controlled publishing:** daily build/verify runs stay separate from pushing artifacts or deploying to environments.

Ant handles small-to-medium multi-project systems well via `<ant>` and `<subant>`. Once dependency graphs span dozens of modules, needs like version resolution, caching, and incremental builds may make Maven reactor or Gradle multi-project builds a better fit. Base tool choices on system requirements rather than the sheer number of `build.xml` files.

## Conclusion

To orchestrate a multi-project system with Apache Ant, use **`<ant>` when invoking a specific module with explicit ordering or parameters**, and use **`<subant>` when running the same target across a set of buildfiles sharing a uniform contract**. Either way, each module must still declare its own dependencies and manage its outputs; the parent build selects modules, orders prerequisites, passes intentional configuration, and fails accurately whenever any part of the system fails.

With this structure, developers can build individual modules quickly for fixes, while CI gains a single entry point to verify or assemble the entire system without turning the top-level buildfile into a dumping ground for every subproject's internal logic.
