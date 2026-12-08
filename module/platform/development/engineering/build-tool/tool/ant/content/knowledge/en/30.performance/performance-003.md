# Avoiding Unnecessary `antcall` or Sub-Builds to Improve Apache Ant Performance

> **Topic:** Build Tool Ant  
> **Knowledge Area:** Performance  
> **Focus:** Identifying costly repeated target/buildfile invocations, switching to dependency graphs or task reuse mechanisms where appropriate, and keeping sub-builds only at boundaries where they are genuinely needed.

In an Apache Ant project, slow builds do not always stem from `javac`, test execution, or JAR packaging. An easily overlooked source of overhead is how targets invoke one another. Using `<antcall>` to "call functions" within the same buildfile or repeatedly invoking child buildfiles can cause Ant to **instantiate multiple Project objects, reload configuration, and re-execute dependency chains**.

This lesson explains the exact mechanism, the warning signs to spot, and how to restructure builds to eliminate redundant work while preserving exact outputs.

## 1. Three Concepts to Distinguish

Ant organizes work using **tasks**, **targets**, and **Projects**:

- **Task:** a concrete operation, such as `<javac>`, `<copy>`, `<jar>`, or a custom task.
- **Target:** a named group of tasks that can depend on other targets via the `depends` attribute.
- **Project:** the execution context holding targets, properties, references, listeners, and the record of targets already executed. Typically, running one buildfile creates one main Project.

Several mechanisms look similar but carry very different costs:

| Mechanism | What does Ant do? | Appropriate use case |
|---|---|---|
| `depends="prepare,compile"` | Orders execution within the **same Project**; shared targets run only once per execution | Coordinating work within the same buildfile |
| `<antcall target="compile"/>` | Invokes a target via a **new Project** created from the current buildfile; requires new initialization/context | Rare cases needing a target run with different properties or an isolated Project |
| `<ant antfile="child/build.xml" .../>` | Executes a buildfile in a **separate Project** | True sub-projects with independent buildfiles and configurations |
| `<subant>` | Coordinates multiple Ant sub-builds, typically across multiple buildfiles/modules | Independent modules that need to be invoked as separate builds |
| `<macrodef>` | Defines a parameterized task, reusing logic **within the current Project** | Repeating a sequence of tasks with different parameters |
| `<import>` / `<include>` | Merges target definitions from another XML file into the same Project | Splitting configuration files while sharing a single build lifecycle |

**Important distinction:** `antcall`, `ant`, and `subant` do not by default launch a new JVM for each call. Typically, they create a new Ant Project **inside the running JVM**. Even so, parsing/processing the buildfile, building the context, and re-running dependencies still consume time. Invoking `ant` via `<exec>` is what adds external process/JVM startup overhead.

## 2. Why `antcall` Can Slow Down a Build

Ant executes `depends` as a dependency graph: if both `test` and `package` depend on `compile`, then within **one Project**, Ant executes `compile` only once before the targets that require it.

By contrast, each `<antcall>` gets its own Project and its own target-execution history. Ant **does not share** the knowledge that "target `compile` has already run" across those Projects.

### Graph Example

Suppose:

```xml
<target name="prepare">...</target>
<target name="compile" depends="prepare">...</target>
<target name="test" depends="compile">...</target>
<target name="package" depends="compile">...</target>

<target name="release">
    <antcall target="test"/>
    <antcall target="package"/>
</target>
```

In the new Project for `test`, Ant walks `prepare → compile → test`. In the new Project for `package`, Ant walks `prepare → compile → package` all over again.

```mermaid
flowchart TD
    R["release (Main Project)"] --> C1["antcall test → Project A"]
    R --> C2["antcall package → Project B"]
    C1 --> P1["prepare"]
    P1 --> J1["compile"]
    J1 --> T["test"]
    C2 --> P2["prepare again"]
    P2 --> J2["compile again"]
    J2 --> G["package"]
```

The second `<javac>` step may detect that class files are up to date and skip recompilation. However, the `compile` target still *executes*: Ant must initialize another Project, process targets, and run up-to-date checks. If there are generators that do not check inputs, tasks that delete or overwrite files, network calls, or resource processing, the duplicated work becomes much larger.

When refactored to `depends`, all paths share a single Project, so shared dependencies execute exactly once:

```xml
<target name="release" depends="test,package"/>
```

```mermaid
flowchart TD
    R["release (single Project)"] --> T["test"]
    R --> G["package"]
    P["prepare"] --> J["compile only once"]
    J --> T
    J --> G
```

The diagram illustrates dependency relationships. Ant executes targets in a valid topological order, **not in parallel by default**.

## 3. Refactoring from `antcall` to `depends`

This change usually delivers the clearest benefit when targets reside in **the same buildfile** and do not require distinct parameters per invocation.

### 3.1. Initial Design: Child Targets Invoked via `antcall`

Suppose a project has Java source code in `src/main/java`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="example" default="release" basedir=".">
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"/>
    </target>

    <target name="test" depends="compile">
        <!-- Replace with the project's actual test suite. -->
        <echo message="Run unit tests"/>
    </target>

    <target name="package" depends="compile">
        <jar destfile="${build.dir}/example.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="release">
        <antcall target="test"/>
        <antcall target="package"/>
    </target>
</project>
```

Running `ant release` initializes two child Projects. Both `prepare` and `compile` are invoked through both branches.

### 3.2. Optimized Design: Declaring Dependency Relationships

Keep `prepare`, `compile`, `test`, and `package` unchanged; update only the orchestrating target:

```xml
<target name="release" depends="test,package">
    <echo message="Release targets completed"/>
</target>
```

Now:

1. Ant enters `test`, executing `prepare` and `compile` before running tests.
2. Ant enters `package`, sees that `compile` has already run in the current Project, and does not run it again.
3. The `release` target executes its body after its dependencies complete.
4. If a dependency fails, normal execution stops and `release` does not succeed.

Use this pattern when targets participate in a single build pipeline and can share Project properties and references.

### 3.3. Avoid "Wrapper Targets Calling Other Targets" Just for Organization

The following pattern is also often redundant:

```xml
<target name="compile-wrapper">
    <antcall target="compile"/>
</target>

<target name="run" depends="compile-wrapper"/>
```

If the wrapper adds no behavior of its own, simplify it to:

```xml
<target name="run" depends="compile"/>
```

If additional steps must run after `compile`, place them directly in a target that depends on `compile`:

```xml
<target name="instrument" depends="compile">
    <!-- Run instrumentation once compile has finished. -->
</target>
```

**Guiding rule:** dependencies express "what must finish beforehand", while the target body expresses "what to do at this step". You do not need `antcall` for sequential chaining between targets in the same context.

## 4. Reusing Parameterized Logic: Use `macrodef` Instead of `antcall`

A common reason people reach for `antcall` is to reuse a "target like a function" and pass values via `<param>`.

### 4.1. Using `antcall` Per File

```xml
<target name="copy-one">
    <copy file="${source}"
          tofile="${destination}"/>
</target>

<target name="assemble">
    <antcall target="copy-one">
        <param name="source" value="src/config/app.properties"/>
        <param name="destination" value="build/config/app.properties"/>
    </antcall>
    <antcall target="copy-one">
        <param name="source" value="src/config/logging.properties"/>
        <param name="destination" value="build/config/logging.properties"/>
    </antcall>
</target>
```

Two file copies create two child Projects. Repeated dozens of times, the number of Project initializations scales with the number of operations, even though the real work is simply copying files.

### 4.2. Using a `macrodef` in the Current Project

```xml
<project name="assets" default="assemble">
    <macrodef name="copy-config">
        <attribute name="source"/>
        <attribute name="destination"/>
        <sequential>
            <copy file="@{source}"
                  tofile="@{destination}"/>
        </sequential>
    </macrodef>

    <target name="assemble">
        <mkdir dir="build/config"/>
        <copy-config source="src/config/app.properties"
                     destination="build/config/app.properties"/>
        <copy-config source="src/config/logging.properties"
                     destination="build/config/logging.properties"/>
    </target>
</project>
```

`<macrodef>` defines a reusable task. The `@{source}` syntax refers to a **macro attribute**, distinct from `${source}`, which refers to an **Ant property**.

Benefits:

- No new Project is created per macro invocation.
- No global properties are used to represent parameters that vary between calls.
- Shared logic lives in a single maintainable definition.
- Tasks run directly in the current context, sharing the same properties and references.

**Functional note:** `macrodef` fits when repeating a **parameterized sequence of tasks**. It does not replace dependency orchestration across high-level targets; that role belongs to `depends`.

### 4.3. For Many Files, Prefer One Task Operating on the Full Collection

If the goal is simply copying a whole directory, even two `copy-config` calls are unnecessary:

```xml
<target name="copy-configs">
    <copy todir="build/config">
        <fileset dir="src/config" includes="**/*.properties"/>
    </copy>
</target>
```

`<copy>` paired with `<fileset>` processes multiple files in a single task, taking advantage of Ant's timestamp/up-to-date checks. This is usually simpler and more efficient than looping over individual files and spawning new builds or targets.

The same mindset applies to `<javac>`, `<jar>`, `<zip>`, and other tasks accepting resource collections: prefer batching resources of the same kind into one step whenever there is no reason to split them.

## 5. Distinguishing Genuine Sub-Builds from Wasteful Self-Invocations

`<ant>` and `<subant>` are useful for coordinating **independent buildfiles**. The issue lies in how and how often they are invoked, not in the tasks themselves.

### 5.1. Signs of Unnecessary Sub-Builds

Consider this structure:

```text
repo/
├── build.xml
├── src/
└── modules/
    ├── service-a/
    │   └── build.xml
    └── service-b/
        └── build.xml
```

If `repo/build.xml` invokes itself with `<ant>` just to execute another target:

```xml
<target name="all">
    <ant antfile="build.xml" target="compile"/>
    <ant antfile="build.xml" target="package"/>
</target>
```

then both invocations rebuild a Project from the exact same buildfile. Usually, this should become:

```xml
<target name="all" depends="compile,package"/>
```

A similar warning sign is having `build-service-a`, `test-service-a`, and `package-service-a` targets repeatedly invoke `modules/service-a/build.xml` for targets that the child buildfile could coordinate itself.

### 5.2. When Should You Keep `<ant>`?

Keep a sub-build when a module:

- Has its own buildfile, lifecycle, and default target.
- Needs its properties, references, and target names isolated from the orchestrating Project.
- Must be buildable or testable standalone from the command line.
- Has specific configuration that is difficult or unsafe to merge into a single Project.
- Is organized across repositories, directories, or products with clear boundaries.

Example of a reasonable invocation:

```xml
<target name="package-service-a">
    <ant antfile="modules/service-a/build.xml"
         target="package"
         inheritAll="false"/>
</target>
```

Here, the cost of a new Project serves a real module boundary. Still, avoid calling the same module repeatedly when the child buildfile can execute the full sequence in a single call.

One way to reduce calls:

```xml
<!-- Parent calls the combined pipeline only once. -->
<target name="verify-service-a">
    <ant antfile="modules/service-a/build.xml"
         target="verify"
         inheritAll="false"/>
</target>
```

In `modules/service-a/build.xml`:

```xml
<target name="compile">...</target>
<target name="test" depends="compile">...</target>
<target name="package" depends="compile">...</target>
<target name="verify" depends="test,package"/>
```

Here, a single child Project handles the entire `verify` chain and shares dependency state internally.

### 5.3. `<subant>` Does Not Eliminate Project Overhead

For independent modules that each have a buildfile, `<subant>` provides systematic orchestration:

```xml
<target name="build-modules">
    <subant target="verify" inheritall="false">
        <fileset dir="modules" includes="*/build.xml"/>
    </subant>
</target>
```

This reduces repetitive XML in the parent, **but does not merge sub-builds into one Project**: each buildfile is still executed as a sub-build. Use `subant` because you need to manage multiple independent builds, not as an automatic performance optimization.

With a few large modules, isolation boundaries may outweigh slight startup costs. With hundreds of small modules, reconsider the orchestration architecture so common setup work is not repeated in every sub-build.

## 6. Using `import` or `include` When You Only Want to Split Configuration Files

Having multiple XML files does not automatically require sub-builds. If the goal is splitting files for readability while all targets belong to the same application, `<import>` or `<include>` loads definitions into the same Project.

Example:

```text
project/
├── build.xml
└── build/
    └── common.xml
```

File `build/common.xml`:

```xml
<project name="common">
    <target name="prepare">
        <mkdir dir="out"/>
    </target>

    <target name="compile" depends="prepare">
        <echo message="Compile sources"/>
    </target>
</project>
```

File `build.xml`:

```xml
<project name="app" default="verify" basedir=".">
    <import file="build/common.xml"/>

    <target name="test" depends="compile">
        <echo message="Run tests"/>
    </target>

    <target name="verify" depends="test"/>
</project>
```

Targets in the imported file run in the **same Project** as targets in the main file, so there is no need for `<ant antfile="build/common.xml".../>` just to call `compile`.

Points to evaluate before switching:

- `import` and `include` have distinct rules around target names, overriding, and name prefixes; resolve naming collisions carefully.
- Ant properties are shared and largely immutable once set. Modules that previously relied on different values for the same property name may collide when merged.
- Relative paths and `basedir` must be reviewed, especially if the imported file was previously invoked standalone. When referencing paths beside an imported file, Ant provides properties like `ant.file.<imported-project-name>`.
- If a module must run standalone, replacing sub-builds with `import` can alter its build contract. Do not apply it blindly solely to shave off time.

**Selection rule:** split XML configuration sharing one lifecycle → consider `import`/`include`; independent builds → keep `ant`/`subant`.

## 7. Properties and References: Why Mechanical Refactoring Fails

When removing `antcall` or `ant`, the biggest change is not speed—it is **execution context**.

### 7.1. Ant Properties Are Not Freely Reassignable Variables

Normally, a property is set once in a Project and subsequent attempts do not overwrite the existing value. With `antcall`, each child Project gets its own property set, allowing parameters to be passed via `<param>`:

```xml
<antcall target="render">
    <param name="format" value="html"/>
</antcall>
<antcall target="render">
    <param name="format" value="pdf"/>
</antcall>
```

Directly converting this into `depends="render,render"` **fails the intended behavior**: `render` runs only once in the same Project and cannot receive two different `format` values.

If `render` is actually a task sequence that needs to run twice with different parameters, move that logic into a `macrodef`:

```xml
<macrodef name="render-one">
    <attribute name="format"/>
    <sequential>
        <echo message="Render output as @{format}"/>
        <!-- Place actual render tasks here. -->
    </sequential>
</macrodef>

<target name="render-all">
    <render-one format="html"/>
    <render-one format="pdf"/>
</target>
```

If both runs genuinely require separate Project configurations, `antcall` may still be the right tool.

### 7.2. Changes Inside a Child Project Do Not Propagate Back to the Parent

Properties set inside a child Project **do not become new properties in the parent Project** after `antcall` or `ant` finishes. Therefore, do not use sub-builds like a "function returning a property."

With `antcall`, `inheritAll` defaults to forwarding existing properties into the child Project. `inheritRefs` controls forwarding of references and is off by default; references can be passed explicitly when needed. User properties passed on the command line generally carry higher precedence and cannot simply be overridden by `param`.

After switching to `depends` or `macrodef`, tasks share the main Project's properties and references. This eliminates context-creation overhead, but requires avoiding reliance on the previous isolation behavior.

### 7.3. `if` / `unless` Do Not Skip Target Dependencies

Suppose:

```xml
<target name="compile">
    <echo message="Expensive compile"/>
</target>

<target name="optional-test"
        depends="compile"
        if="run.tests">
    <echo message="Run optional tests"/>
</target>
```

In Ant, dependencies are evaluated **before** checking `if`/`unless` on the target body. Thus, calling `optional-test` when `run.tests` is unset can still run `compile`.

If migrating conditional logic out of `antcall` into a dependent target, redesign the condition boundaries properly. Do not put a condition on the parent target assuming all its dependencies will be skipped.

## 8. Reducing Repeated Work at the Task and Artifact Level

Even after eliminating unnecessary `antcall` calls, a build can remain slow if the remaining targets always redo their work.

### 8.1. Using Incremental-Capable Tasks

Ant provides several freshness-checking mechanisms:

- `<javac>` typically compares modification timestamps of sources and corresponding class files, compiling only sources that are older or missing class files.
- `<copy>` can skip destination files that are already up to date.
- `<jar>`/`<zip>` support archive update behaviors depending on configuration.
- `<uptodate>` sets a property when a target output set is newer than its inputs.

Example using `uptodate` to skip an expensive step:

```xml
<target name="check-generated">
    <uptodate property="generated.current"
              targetfile="build/generated/schema.java">
        <srcfiles dir="schema" includes="**/*.xsd"/>
    </uptodate>
</target>

<target name="generate"
        depends="check-generated"
        unless="generated.current">
    <mkdir dir="build/generated"/>
    <!-- Invoke the actual generator and produce schema.java here. -->
</target>
```

In this illustrative example, the output must be produced by an actual generator; relying solely on timestamps risks missing changes to generator logic or configuration. In real projects, treat configuration files, templates, and the generator version as inputs whenever they affect output.

### 8.2. Avoiding Targets That Always Delete Outputs Before Building

Inefficient example:

```xml
<target name="compile">
    <delete dir="build/classes"/>
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
```

If every `compile` execution deletes classes, `javac` is forced to recompile everything. In flows with multiple `antcall`s, the penalty compounds.

Instead, separate `clean` into an explicit target:

```xml
<target name="clean">
    <delete dir="build"/>
</target>

<target name="prepare">
    <mkdir dir="build/classes"/>
</target>

<target name="compile" depends="prepare">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
```

Run `ant clean compile` when a clean build is needed; run `ant compile` during daily development to leverage incremental builds.

### 8.3. Lifting Shared Preparation into a Common Dependency

If `lint`, `test`, and `package` all require the same metadata generation or directory setup, make them all depend on a shared `prepare` target:

```xml
<target name="prepare">...</target>
<target name="lint" depends="prepare">...</target>
<target name="test" depends="prepare">...</target>
<target name="package" depends="prepare">...</target>
<target name="verify" depends="lint,test,package"/>
```

Within the same Project, `prepare` executes only once. This is a direct benefit of designing the target graph cleanly.

## 9. Spotting Waste in a Real Buildfile

When auditing `build.xml` and imported files, look for these patterns first:

| Pattern spotted | Question to answer | Likely appropriate fix |
|---|---|---|
| Multiple `<antcall target="X"/>` in an orchestrator target | Do targets X genuinely need separate Projects? | Use `depends` if in the same Project |
| Repeated `<antcall>` with `<param>` | Are these parameterized task sequences? | Use `macrodef` |
| `<ant antfile="build.xml".../>` calling the same buildfile | Is it creating unnecessary build lifecycles? | Use internal target dependencies |
| Multiple `<ant>` calls to the same child buildfile | Can the child buildfile expose a `verify` or `all` target? | Invoke the sub-build once |
| One `<antcall>` per file | Does the underlying task accept a `fileset`/resource collection? | Process in batch |
| `clean` listed as a dependency of `compile` | Are routine builds wiping all outputs every time? | Run `clean` only when requested |
| `compile`, `generate`, or `archive` re-running unnecessarily | Do outputs already exist while tasks still do heavy work? | Enable incremental checks, declare inputs/outputs |
| Sub-builds inheriting many parent properties/references | Does the child genuinely need the whole parent environment? | Consider `inheritAll="false"` and explicit configuration |

Not every `antcall` is wrong. Every refactor should be grounded in each target's actual functional contract and expected outputs.

## 10. Measuring Performance Before and After Changes

Never claim a fixed speedup percentage, because actual timings depend on target count, buildfile size, task incremental behavior, disk speed, Ant/JDK versions, and cache state.

### 10.1. Measuring Both Scenarios Properly

**Cold/clean build:** delete outputs via `clean` before running. Verify whether the change reduces orchestration overhead or negatively affects compilation/packaging.

**Warm/repeated build:** run the same command with unchanged sources. This scenario often exposes time wasted on Project creation, configuration parsing, or repeated checks.

In Bash:

```bash
# Cold run: clean then build.
ant -f build.xml clean
time ant -f build.xml release

# Warm run: no source changes.
time ant -f build.xml release
```

In PowerShell:

```powershell
ant -f build.xml clean
Measure-Command { ant -f build.xml release }
Measure-Command { ant -f build.xml release }
```

When comparing two target organizations, keep the JDK/Ant version, machine, source tree, dependencies, and cache conditions comparable. Run multiple iterations and compare median/spread instead of a single measurement.

### 10.2. Observing Re-Executed Targets

Running with `-verbose` reveals execution order and task activity:

```bash
ant -f build.xml -verbose release
```

Count occurrences of targets such as `prepare`, `compile`, or nested buildfile calls. In multi-module builds, also record buildfile paths to avoid confusing identically named targets.

Ant supports custom loggers/listeners for finer timing. Depending on your distribution, you can use `org.apache.tools.ant.listener.ProfileLogger` via `-logger`:

```bash
ant -f build.xml \
  -logger org.apache.tools.ant.listener.ProfileLogger release
```

If your Ant distribution does not provide that logger, combine verbose logs with process-level timing or a compatible profiling listener. Logger timings are supporting evidence; the primary proof remains actual execution time and valid artifacts.

### 10.3. Results Recording Table

| Metric | Before refactor | After refactor |
|---|---|---|
| Total `antcall` / sub-build invocations | Count from execution flow | Re-count |
| `compile` executions during one `release` | Observe in log | Expect reduction if duplicated |
| Cold build time | Measure directly | Measure directly |
| Warm build time | Measure directly | Measure directly |
| Final artifact set | Record file list and checksums | Compare against baseline |
| Test results, exit code | Record | Must preserve contract |

In particular, **fewer `compile` target executions does not automatically mean fewer class compilations**: some prior calls may only have run up-to-date checks. Distinguish target executions, task executions, and files actually compiled.

## 11. Potential Pitfalls During Optimization

### 11.1. Incorrect Ordering Dependencies

If `package` requires outputs from `test` but only declared a dependency on `compile`, switching to `depends="package,test"` can break the previous order.

**How to handle:** declare the true domain relationship, such as `package` having `depends="test"` if packaging must wait for tests. Do not use `antcall` call order to implicitly mask missing dependencies.

### 11.2. Needing a Target to Run Twice When `depends` Runs It Once

Running a target twice with different parameters is **different** from a target being required by two dependencies. If logic must repeat, use `macrodef` or split into separate targets with separate outputs; if per-call Project isolation is genuinely required, keep `antcall` intentionally.

### 11.3. "Frozen" Properties

When importing two standalone buildfiles into one Project, both might use `build.dir` while expecting different values. Because properties are immutable by default, outputs could be written to the wrong directory.

**How to handle:** namespace properties clearly, such as `module.a.build.dir` and `module.b.build.dir`, or keep the builds separate.

### 11.4. Missing Classpaths/References in Child Projects

Migrating from `<ant>` to `<import>` can alter the context in which `path`, `taskdef`, classloaders, or references are created and registered. Conversely, keeping `antcall` while forgetting `inheritRefs` can prevent a child Project from seeing required references.

**How to handle:** declare classpaths/references explicitly and test the main targets of each configuration, rather than checking runtime alone.

### 11.5. Circular Dependencies

When replacing target calls with `depends`, avoid creating cycles such as:

```xml
<target name="compile" depends="package"/>
<target name="package" depends="compile"/>
```

Ant detects circular dependencies and aborts the build. Design a directed acyclic graph across stages: `prepare → compile → test/package → release`.

### 11.6. Using `<parallel>` to Compensate for Poor Structure

`<parallel>` can run multiple tasks concurrently, but it does not fix child Projects repeating dependencies, competing over output directories, or interleaving log files. Consider parallelization only after data boundaries and task independence are clear; otherwise, race conditions, non-deterministic results, and hard-to-reproduce failures are likely.

## 12. Step-by-Step Refactoring Workflow

Apply the following sequence to a large build:

1. **Identify real entry points:** the commands developers and CI actually run, such as `ant test`, `ant package`, `ant release`.
2. **Map the target and sub-build flow:** record target names, buildfiles, passed properties/params, and shared targets.
3. **Classify invocations:** same-Project targets, parameterized logic, or genuinely independent child buildfiles.
4. **Substitute the right mechanism:** `depends` for prerequisites, `macrodef` for parameterized steps, `fileset` for batch operations, `import` for shared configuration; retain `ant`/`subant` where independence is needed.
5. **Preserve outputs:** compare generated files, archive structure, test arguments, and exit codes between old and new flows.
6. **Re-measure:** check cold/warm builds, repeated target counts, and CI reports.
7. **Remove legacy call paths:** once the new flow works reliably, remove obsolete wrapper/helper targets to avoid maintaining two parallel paths.

Quick selection table:

| Requirement | Preferred solution |
|---|---|
| "Before `release`, `test` and `package` must run" | `depends="test,package"` |
| "Run the same task sequence repeatedly with different parameters" | `macrodef` |
| "Copy or package hundreds of files" | A single task with `fileset`/resource collection |
| "Split a long XML into multiple files sharing one build" | `import` / `include` |
| "Build modules with separate buildfiles and environments" | `ant` or `subant`, invoking each module as few times as needed |
| "Must run the same target with independent Project properties" | Keep `antcall` intentionally |
| "Need a separate JVM/process for an operation" | Configure appropriate fork/external process options; do not assume `antcall` spawns a new JVM |

## 13. Practice Exercises

### Exercise 1 — Identifying Duplicated Dependencies

Given the buildfile:

```xml
<project default="all">
    <target name="init"><echo message="INIT"/></target>
    <target name="compile" depends="init">
        <echo message="COMPILE"/>
    </target>
    <target name="test" depends="compile">
        <echo message="TEST"/>
    </target>
    <target name="package" depends="compile">
        <echo message="PACKAGE"/>
    </target>
    <target name="all">
        <antcall target="test"/>
        <antcall target="package"/>
    </target>
</project>
```

Tasks:

- Predict how many times `INIT` and `COMPILE` will print in the current flow.
- Replace only the `all` target with an appropriate dependency structure.
- Run `ant -verbose all` on each version and observe the difference.
- Explain why two repeated messages do not mean Ant started two separate JVMs.

### Exercise 2 — Replacing Parameterized Calls with a Macro

Given a config-copy target called three times using `antcall` and `param`, create a `macrodef` accepting `source` and `destination` and call it three times within a single target. Next, try replacing the three macro calls with one `<copy>` and `<fileset>` if all three sources live in the same directory.

### Exercise 3 — Preserving Module Boundaries

Suppose three modules each have an independent `build.xml` with `compile`, `test`, and `package` targets. The parent currently invokes each target using three separate `<ant>` calls per module.

Design a `verify` target inside each module using `depends`; have the parent invoke `verify` only once per module. Compare the number of child Projects created before and after while keeping each module independently buildable.

### Exercise 4 — Preserving Behavioral Contracts

A `render` target is called twice via `antcall` with `format=html` and `format=pdf`. Prove why `depends="render"` cannot replace it. Choose either `macrodef` or keeping `antcall` depending on isolation needs, then confirm both artifacts are produced.

## 14. References

- [Apache Ant — Targets and `depends`](https://ant.apache.org/manual/targets.html)
- [Apache Ant — `antcall` task](https://ant.apache.org/manual/Tasks/antcall.html)
- [Apache Ant — `ant` task](https://ant.apache.org/manual/Tasks/ant.html)
- [Apache Ant — `subant` task](https://ant.apache.org/manual/Tasks/subant.html)
- [Apache Ant — `macrodef` task](https://ant.apache.org/manual/Tasks/macrodef.html)
- [Apache Ant — `import` task](https://ant.apache.org/manual/Tasks/import.html)
- [Apache Ant — `include` task](https://ant.apache.org/manual/Tasks/include.html)
- [Apache Ant — `copy` task](https://ant.apache.org/manual/Tasks/copy.html)

**Key takeaway:** Ant performance relies heavily on Project boundaries and target graph design. A single Project with properly declared dependencies avoids re-initialization and repeated execution of shared targets. `antcall` and sub-builds remain valuable whenever independent properties, references, or lifecycles are required; optimization value comes from **using them only when that independence is truly needed**.
