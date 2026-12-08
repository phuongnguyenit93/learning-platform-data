# Build Tools, Dependency Graphs, and Output Artifacts

A program is rarely created in a single action. Source code may need to be compiled, linked with libraries, tested, packaged, and placed into a distribution directory. As a project grows, running these steps manually is both slow and error-prone. **Build tools** describe and execute the tasks needed to turn inputs into **build artifacts**, based on a **dependency graph**.

This topic belongs to the *Tools and Environments* chapter in computer science fundamentals. It connects knowledge of programs, graph algorithms, operating systems, file systems, and complexity to real-world software development workflows.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish compilers, linkers, build tools, package managers, and CI systems.
- Read a dependency graph and correctly determine build order, tasks that can run in parallel, and tasks that must re-run when inputs change.
- Identify intermediate outputs, final outputs, and metadata supporting build traceability.
- Use a small Makefile to compile multiple C files, handle header file dependencies, and perform incremental builds.
- Explain the roles of caching, reproducibility, environment isolation, and artifact verification steps.

## 2. What is a build?

A **build** is the process of transforming a project's inputs into outputs that can be run, used, tested, or distributed. Inputs include not only source code, but also libraries, configuration files, assets, compiler flags, and sometimes toolchain versions themselves.

A simple pipeline for a program written in a compiled language might look like:

~~~text
Source code + header files + config
                 |
                 v
         Compile each file
                 |
                 v
           Object files
                 |
                 v
          Link libraries
                 |
                 v
         Runnable program
                 |
                 v
     Test / package / release
~~~

Not every ecosystem has these exact steps. In Java, the compiler typically emits bytecode and packages a JAR; in web applications, a bundler turns multiple JavaScript, CSS, and asset modules into distribution files; in Python, packaging may create a wheel without compiling all application code into machine code.

### Distinguishing tools that often work together

| Component | Primary role | Examples |
|---|---|---|
| **Compiler** | Translates source code or intermediate representation to target form | GCC, Clang, javac, rustc |
| **Linker** | Combines object files and libraries, resolves symbol references | ld, lld |
| **Build tool/system** | Manages tasks, dependency relationships, execution order, and outputs | Make, Ninja, Gradle, Bazel |
| **Build configuration/generator** | Generates configuration or control files for a build system | CMake (often generates Makefiles or Ninja configs) |
| **Package manager** | Fetches, resolves, and manages versions of external dependencies | npm, Maven, Cargo, pip |
| **CI** (continuous integration) | Automatically runs builds, tests, and checks on execution runners | GitHub Actions, GitLab CI |

Boundaries can overlap: Gradle manages dependencies; Cargo both manages packages and orchestrates builds; an npm script can invoke a bundler. Nevertheless, **installing packages**, **compiling**, **packaging**, and **running CI pipelines** remain distinct jobs with different purposes.

## 3. Dependency graph: the core model of the build process

A **dependency graph** represents what must be present before building a component. We can model:

- **Vertices (nodes):** input/output files, or tasks such as compiling, linking, and testing.
- **Directed edges A → B:** B needs A's result; therefore A must complete before B.
- **Targets:** desired outputs or work goals, such as building a binary, running tests, or packaging.

For example, a C program has two source files **main.c**, **calc.c** and one shared declaration file **calc.h**:

~~~mermaid
flowchart LR
    A["main.c"] --> C["Compile main"]
    H["calc.h"] --> C
    B["calc.c"] --> D["Compile calc"]
    H --> D
    C --> E["main.o"]
    D --> F["calc.o"]
    E --> G["Link"]
    F --> G
    G --> I["app"]
    I --> K["Package"]
    K --> L["Distribution package"]
~~~

This is an example of a **directed acyclic graph** (DAG). A DAG enables finding a **topological order**: steps are ordered so every prerequisite finishes before any dependent task begins.

In the example, the two compilation tasks can run in parallel once the source and header files exist. The linking task can only run once both object files are produced. Packaging waits for the complete program. Valid execution sequences can vary in the ordering of the two compilation tasks.

**Why are cycles forbidden?** If A needs B, B needs C, and C needs A, no task can finish before the others. Build systems typically report a dependency-cycle error so developers fix module organization or rules.

### There are multiple kinds of dependencies

| Kind | Example | Consequence when changed |
|---|---|---|
| Source dependency | main.o needs main.c | Must recompile main.o if source changes |
| Declaration dependency | main.o needs calc.h if source includes this header | Changing a function signature in the header may force recompiling multiple files |
| Task dependency | Linking step waits for compilation steps | Must enforce execution order |
| Tool/config dependency | Output depends on compiler, optimization flags, target architecture | May require rebuilding even if source files did not change |
| Library dependency | Program uses an external library | Version and linking mode affect the build |

A **direct dependency** is an edge directly connecting two components. A **transitive dependency** is a relationship through one or more vertices: if package A needs B and B needs C, then A indirectly needs C. Omitting transitive dependencies from the model can allow builds to succeed by accident on a personal machine yet fail in a clean environment.

The graph also reflects two levels: a *file dependency* graph specifies which files an output requires, while a *task dependency* graph specifies which tasks must complete first. A modern build system can combine both levels and also represent implicit inputs such as command flags or code-generation tools.

## 4. Incremental builds, topological order, and parallel execution

Rebuilding everything after editing a single line of code is wasteful. An **incremental build** re-runs only tasks whose outputs are no longer valid and the steps that depend on them.

Suppose the example above has already been built cleanly:

| Change | Outputs that may need rebuilding | Reason |
|---|---|---|
| Edit only main.c | main.o, app, distribution package if present | calc.o does not depend on main.c |
| Edit only calc.c | calc.o, app, distribution package if present | main.o does not depend on calc.c |
| Edit calc.h included by both C files | main.o, calc.o, app, distribution package if present | Both compilation steps use the header |
| Edit only documentation unused in build | No executable outputs need rebuilding | No dependency edge from docs to executable |
| Change compiler flags | May need to recreate all objects and re-link | Output depends on compiler flags too |

A general algorithm:

~~~text
Identify the target to build
Find all prerequisites of the target
Detect cycles; report error if any exist
Sort tasks in topological order
For each task whose turn arrives:
    If output is missing or inputs/config/tool changed:
        Execute task
    Else:
        Reuse valid output
~~~

In practical implementations, systems must also handle tasks generating multiple files, dynamically discovered inputs, mid-build errors, and concurrent task execution.

**Parallel execution** exploits branches that do not depend on each other. When compiling 100 independent source files, the system can utilize multiple CPU cores to run compilations simultaneously. However, adding workers does not guarantee linear speedup: CPU, RAM, disk I/O, file locking, linking steps, and the DAG's critical path all limit throughput.

With **V** tasks and **E** edges, traversing the graph and finding a topological order can be performed in **O(V + E)** time. That is the scheduling overhead of the model; actual build time is mostly spent in compilation, I/O, caching, and tasks along the critical path.

## 5. Practical example: building a C program with Make

This example uses **Make** and a C compiler compatible with GCC or Clang. Create three source files and a Makefile in the same directory:

~~~text
demo-build/
├── main.c
├── calc.c
├── calc.h
└── Makefile
~~~

**calc.h** declares the function and uses an include guard to prevent duplicate declarations when a translation unit includes the header multiple times:

~~~c
#ifndef CALC_H
#define CALC_H

int add(int a, int b);

#endif
~~~

**calc.c** provides the definition:

~~~c
#include "calc.h"

int add(int a, int b) {
    return a + b;
}
~~~

**main.c** calls the declared function:

~~~c
#include <stdio.h>
#include "calc.h"

int main(void) {
    printf("%d\n", add(2, 3));
    return 0;
}
~~~

Create the following **Makefile**. **Note:** command lines under each rule must begin with a **Tab character**, not spaces.

~~~makefile
CC := cc
CFLAGS := -std=c11 -Wall -Wextra -O2 -MMD -MP
SOURCES := main.c calc.c
OBJECTS := $(SOURCES:.c=.o)
DEPS := $(OBJECTS:.o=.d)
TARGET := app

.PHONY: all clean

all: $(TARGET)

$(TARGET): $(OBJECTS)
	$(CC) $(OBJECTS) -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

-include $(DEPS)

clean:
	$(RM) $(TARGET) $(OBJECTS) $(DEPS)
~~~

In the Makefile:

- **all** is the default target because it is the first rule; it requests building **app**.
- The rule **app: main.o calc.o** expresses the dependencies of the linking step.
- The rule **%.o: %.c** is a pattern rule compiling a source file into an object file.
- **$@** is the target name of the running rule; **$<** is the first prerequisite.
- **-MMD** instructs the compiler to generate dependency files **.d** for non-system headers; **-MP** adds phony targets so deleted or renamed headers are handled gracefully. **-include** loads **.d** files if they exist and ignores them if not yet generated.
- **.PHONY** declares **all** and **clean** as task names to avoid colliding with files of the same name.
- **clean** deletes the example's outputs; it is not a mandatory dependency for normal builds.

Example run in an environment with **make** and **cc** (if the machine only has GCC, you can change **CC := gcc**):

~~~sh
make
./app
make
make -n
make -j2
make clean
~~~

The first **make** compiles main.c, calc.c, and links app. Running **./app** on Unix-like systems prints:

~~~text
5
~~~

The second **make** normally needs no further compilation because outputs are up to date. **make -n** prints the commands Make plans to run without executing ordinary recipes; **make -j2** allows up to two tasks to run concurrently. After **make clean**, the next build must recreate the outputs. On Windows, the executable name and invocation might be **app.exe**; if using Make with a toolchain producing that suffix, set **TARGET := app.exe**.

After compiling, the directory typically contains:

~~~text
main.o   calc.o     # intermediate compiler outputs
main.d   calc.d     # metadata tracking header dependencies
app                  # linked program (on Unix-like systems)
~~~

Try editing only **calc.c** and re-running **make**: Make usually recompiles only calc.c and links app. Next edit **calc.h**: because both C files include this header and that information is recorded in the **.d** files, both object files must be updated. This empirically verifies the edges in the graph.

### Why is listing only `.c` dependencies insufficient?

A minimal Makefile with rule **%.o: %.c** that does not load header dependencies will not automatically know that **main.o** needs **calc.h**. If calc.h changes, Make may reuse the stale main.o and produce an inconsistent build. This often causes subtle bugs when function signatures, data types, or macros change.

In other projects, tools may discover dependencies automatically via language analyzers, input manifests, lockfiles, or build configurations. The general principle is that **every input affecting an output must be fully represented or tracked**.

## 6. What are output artifacts?

An **artifact** is a file or set of files produced by a step in the build process. They can be categorized by role:

| Artifact group | Examples | Purpose |
|---|---|---|
| **Intermediate** | .o, .obj, generated code, temporary bytecode | Serve subsequent build steps |
| **Executable/usable** | Executables, .a/.so/.dll libraries, JAR, wheel | Run or integrate into other software |
| **Distribution** | ZIP archives, APKs, Docker/OCI images, web bundles in dist/ | Deploy to runtime environments or release |
| **Testing and quality** | Test reports, coverage, lint info | Prove verification results |
| **Build metadata** | Dependency lists, manifests, checksums, SBOMs, version info | Support reproduction, comparison, traceability |

For example, in a web project, bundled and minified JavaScript/CSS files are artifacts; in a C project, object files and the linked binary are artifacts. Not every artifact belongs in Git: many build files can be regenerated from source code and configuration, so they are typically excluded from version control per project conventions.

**Artifacts vs. source:** source is input authored by humans or tools to describe the program; an artifact is the result of a processing step. However, one step may generate source code for the next step, so the same file can be an *artifact of the prior step* and an *input to the next step*.

For released software, you need to know which build came from which commit, configuration, toolchain, and dependency set. Identifying artifacts with versions or checksums helps detect mix-ups between builds; a checksum proves byte equivalence against a trusted reference value, though by itself it does not prove an artifact is safe.

## 7. Caching and conditions for refreshing outputs

### Tracking modification times

Traditional Make typically relies on **modification timestamps (mtime)**: if a prerequisite is newer than its target, Make decides the target must be rebuilt. This is simple and fast, yet has limitations: skewed clocks, file copies preserving mtime, timestamp resolution, or tool changes not modeled in rules can produce unexpected results.

### Tracking content fingerprints

Some build systems compute a **fingerprint** from input contents and relevant parameters, such as:

~~~text
cache_key = H(
    source_code,
    relevant_headers_and_dependencies,
    compiler_flags,
    toolchain_version_and_config,
    environment_factors_affecting_output
)
~~~

When the fingerprint matches a stored entry and the artifact is still valid, the system can reuse the result. When it differs, the task must re-execute. Some systems use **content-addressed storage** to identify content by hash and share caches across multiple machines.

Terms to distinguish:

- **Incremental build**: re-runs only affected parts of the graph.
- **Build cache**: stores and reuses equivalent task outputs across builds or machines.
- **Clean build**: rebuilds from a state with no retained intermediate artifacts; useful when suspecting stale outputs or incomplete dependency definitions.

Effective caching depends on accurately declaring inputs and outputs. If a task implicitly reads an untracked config file or depends on an unrecorded environment variable, the cache may return stale outputs. Conversely, overly broad dependencies cause unrelated edits to invalidate the cache.

## 8. Reproducible builds and execution environments

Two builds from the same commit do not automatically produce identical artifacts. Outcomes can also depend on:

- Versions of compilers, linkers, SDKs, plugins, and libraries.
- Optimization flags, operating system, CPU architecture, locale, time zone, or environment variables.
- Build timestamps embedded in files, absolute paths, directory traversal order, or random values.
- Network-fetched data, unpinned packages, and non-deterministic code generation steps.

A **deterministic build** aims for specified inputs and required conditions to always produce the same output. A **reproducible build** emphasizes the ability for another person or environment to repeat the process and obtain an equivalent artifact, often aiming for bit-for-bit identical results when strictly required. A **hermetic build** tries to isolate tasks from undeclared inputs, e.g., allowing access only to an explicit set of files and tools.

Common practices include pinning dependency versions, specifying toolchains, separating output directories, restricting environment inputs, fixing data sources, and recording build parameters. Containers help standardize part of the environment, yet merely using containers **does not guarantee** reproducibility if image tags and other inputs still drift.

### Producing artifacts in CI

A typical CI pipeline:

~~~text
Check out source at a specific commit
             |
             v
Install/restore pinned dependencies
             |
             v
           Build
             |
             v
    Tests + static analysis
             |
             v
 Store artifacts + metadata + checksum
             |
             v
  Approve / release / deploy
~~~

CI should promote the exact tested artifact to the release step when consistency is required. If each environment rebuilds from scratch with varying inputs, two binaries carrying the same version label may differ.

Running build scripts and downloading plugins from external sources is also part of the **software supply chain**: build scripts can execute code with the build machine's privileges. Control dependency sources, lock versions, restrict permissions, and record artifact provenance commensurate with the project's criticality.

## 9. Diagnosing build-graph issues

| Symptom | Common cause | Where to inspect |
|---|---|---|
| Editing a header does not update the program | Missing dependency edge to header | Check `.d` files / input declaration rules |
| Everything recompiles on every run | Target not created with exact name, unstable mtime, missing output, or phony task | Match target name, actual output, and rebuild condition |
| Parallel build fails intermittently | Missing ordering edge; multiple tasks write the same file | Add dependency edges and isolate output write targets |
| Local build succeeds, CI fails | Different tools/dependencies/environment; hidden inputs | Compare tool versions, lockfiles, environment variables |
| Cache returns stale result | Cache key omits an input or parameter | Verify input declarations and key generation rules |
| Clean build is very slow | Too many sequential steps, network fetches, poor caching | Inspect critical path, time each step, check parallelizability |
| Linker reports missing symbol | Missing object/library or wrong link setup | Check linker inputs and linker order/flags |

An effective diagnostic strategy starts from the **broken target**, traces backward along prerequisites to find the task producing it, and verifies that task's inputs, recipe, and outputs. Logs showing full command lines and tool versions aid root-cause tracing far better than looking only at the final error message.

## 10. Misconceptions to avoid

1. **"Building is just running the compiler."** In reality, builds can include code generation, linking, asset processing, testing, packaging, and metadata generation.
2. **"Every step can run in parallel."** Only steps that do not violate dependency edges can safely run concurrently.
3. **"If the output file already exists, nothing needs to be done."** Outputs can become stale when sources, configs, toolchains, or dependencies change.
4. **"A clean build is always the best choice."** Clean builds eliminate stale artifacts, yet are often slow; a correct incremental build gives much faster feedback.
5. **"Same source always yields the exact same binary."** Output also depends on environment, tools, configs, and determinism of build steps.
6. **"Artifacts are only the final executable."** Object files, libraries, test reports, distribution packages, and manifests are also artifacts.

## 11. Practice exercises

**Exercise 1 — Identifying steps to re-run.** Given the graph A.c → A.o → P; B.c → B.o → P; common.h → A.o and common.h → B.o. If only B.c changes, which steps must re-run? What if common.h changes?

**Hint:** When B.c changes, regenerate B.o and re-link P. When common.h changes, both A.o and B.o must recompile, then re-link P.

**Exercise 2 — Detecting cycles.** Three tasks T1, T2, T3 have conditions: T1 needs T2, T2 needs T3, T3 needs T1. Does a topological order exist? What must be done?

**Hint:** No topological order exists. Break the cycle by redesigning dependency relationships or extracting a shared part into an independent input.

**Exercise 3 — Designing a web app build.** Inputs are app.js, style.css, and logo.svg. Outputs are bundle.js, style.min.css, and the dist/ directory. Sketch the minimal dependency edges and state which tasks can run in parallel.

**Hint:** Building bundle.js from app.js and style.min.css from style.css can be independent; copying/optimizing logo.svg can run in parallel. The final step assembling dist must wait for all required outputs.

**Exercise 4 — Cache bug.** A compile command reads optimization flags from an environment variable, yet the cache key only includes source code. Why can reusing an artifact be wrong? What needs to be added?

**Hint:** Same source with different optimization flags produces different binaries. The cache key must include compiler flags and relevant inputs, including toolchain configuration if it affects output.

**Exercise 5 — Make practice.** Run the example in section 5; record how many recipes run on the first run, second run, after editing calc.c, and after editing calc.h. Explain the differences based on graph edges.

## 12. Key takeaways

**The dependency graph is the map of the build**: it specifies which data or tasks are prerequisites for an output. **The build system** uses this map to execute in proper order, exploit parallelism, detect what needs updating, and reuse valid results. **Artifacts** are the tangible products of each step, from intermediate object files to release packages.

Understanding these three concepts together lets learners explain why a small change triggers a specific set of tasks, why builds sometimes break or run slowly, and how to design verifiable, traceable software creation workflows.
