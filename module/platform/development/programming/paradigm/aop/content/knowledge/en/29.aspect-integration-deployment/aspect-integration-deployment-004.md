# Managing Tool Versions, Code Formats, and Library Dependencies in AOP

Aspect-Oriented Programming (AOP) enables inserting cross-cutting concerns such as timing, auditing, or observability at many execution points (join points). When integrated into a Java system, aspects may be woven into bytecode at compile time, post-compile time, during class loading, or enforced via runtime call interception. Each deployment approach creates specific compatibility requirements across **source code, compiler, aspect weaver, class/JAR format, JVM, and dependent libraries**.

A compiler or weaver upgrade can break a build; a JDK upgrade can produce bytecode unreadable by an older runtime; an instrumentation library can alter class structures and affect classloaders. Consequently, AOP version management is not simply picking the latest library release. You must define a **verified version set**, record the exact artifact-creation configuration, verify post-weaving outputs, and maintain a rollback path for deployment.

This lesson presents AOP concepts independently of any specific application framework. Names such as AspectJ, ASM, or Byte Buddy serve as **examples of tools in the Java ecosystem**, without equating a single tool with AOP as a whole.

## 1. Components Requiring Version Management

| Component | Role when using AOP | What to verify |
| --- | --- | --- |
| Business code | Defines classes, methods, interfaces, and core behavior | Source version, API/ABI, join point types to target |
| Aspect definitions | Pointcuts, advice, types, and precedence rules | Whether syntax is understood by current compiler/weaver; advice ordering |
| Java compiler | Emits class files from Java sources | Supported language level, target/release mode, debug metadata |
| AOP compiler/weaver | Combines aspect logic at execution points | Supported Java/bytecode versions, weaving mode, behavioral changes |
| AOP runtime or agent | Intercepts calls or transforms classes on load/run | JVM compatibility, classloaders, modules, startup flags |
| Bytecode library | Reads, parses, and writes class files | Whether it understands target JDK class-file versions and bytecode structures |
| Java runtime | Verifies and executes bytecode, manages classes | Class-file version, module access, verifier, instrumentation constraints |
| Business libraries | Types, annotations, APIs referenced by advice | Binary compatibility, class/method renames, transitive dependencies |
| Build tool and plugins | Compiles, weaves, tests, packages, and publishes artifacts | Wrapper version, plugin APIs, task order, dependency locking |
| Packaging/release infrastructure | Builds JARs, agent JARs, containers, and config files | Right artifacts, manifests, classpath/module path, output integrity |

An application that compiles cleanly is not guaranteed to work at class-loading time. Version management must distinguish at least four compatibility levels:

1. **Source compatibility:** Java/aspect code is parsed and compiled cleanly by the current tools.
2. **Binary compatibility:** compiled classes link with other classes/dependencies without hitting NoSuchMethodError or NoClassDefFoundError.
3. **Runtime compatibility:** the JVM and aspect application mechanism can load, verify, and execute classes in the real deployment environment.
4. **Behavioral compatibility:** pointcuts still match the intended join point set; advice preserves ordering, results, exceptions, thread safety, and side effects after upgrades.

All four levels must be verified independently. A "green build" proves only part of the compatibility contract.

## 2. Selecting and Documenting the Aspect Deployment Mechanism

Before discussing versions, identify the **mechanism used to apply aspects**. Tool names and configurations cannot be swapped arbitrarily.

| Mechanism | When applied | Versioned components to control | Typical risks |
| --- | --- | --- | --- |
| Compile-time weaving | While compiling source to classes | Aspect compiler, Java source/target, compile dependencies | Compiler does not yet support new syntax or class-file formats |
| Post-compile/binary weaving | After compilation, before packaging or deployment | Weaver, input classes, classpath, bytecode writer | Double weaving, overwritten metadata, invalid class edits |
| Load-time weaving | When classloaders load classes | Weaving agent/runtime, JVM, classloaders, config files | Missed pre-loaded classes, transformer conflicts, module access errors |
| Runtime proxy/interception | When calls cross an interception object | Proxy/interceptor library, proxy creation rules, target APIs | Internal calls bypass proxy, method/class type restrictions |

**Never infer capability compatibility from mode names.** Identical advice definitions under two mechanisms may recognize different join point sets. For instance, JDK dynamic proxies intercept calls passing through proxied interfaces; they do not automatically apply to constructors, field accesses, or direct internal self-calls on the target. Bytecode-weaving mechanisms can support different join point sets depending on their pointcut language and implementation.

Assign **a single clear owner for weaving** per artifact per stage. Combining uncontrolled post-compile weaving with runtime weaving can apply advice twice to one join point or cause conflicting transformations. Never assume weaving is idempotent; verify reweaving behavior against the exact documentation for your tool version.

In release records, document: weaving mechanism, build stage/task performing weaving, input classes/JARs, agent attachment point, weaver version, config files, pointcut set, and transformer ordering if multiple agents exist.

## 3. Managing Java Versions and Bytecode Formats

### 3.1 Source Level, Target, and Runtime Are Three Different Things

For example, a compiler running on JDK 21 can still be configured to emit Java 17 bytecode. In Java, **`javac --release 17`** constrains language syntax, bytecode version, and platform APIs to Java 17 simultaneously. Changing target alone without constraining APIs can cause runtime errors on older JVMs.

In a class file, the first four bytes are the **CAFEBABE** magic number, followed by minor and major versions. Common milestones:

| Java | Class-file major |
| --- | ---: |
| 8 | 52 |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |

A JVM older than the emitted class-file version typically refuses to load it with UnsupportedClassVersionError. Yet JVM support for a major version **does not guarantee** your weaver or bytecode parser supports it; those tools maintain their own parsers, verification rules, and class writers.

Woven code may differ from input code in method structure, constant pool, stack map frames, exception tables, generic signatures, and annotations. An outdated tool may reject new class files or write malformed attributes. Therefore, inspect **class-file major versions of both input and output classes** and actually load/run the output bytecode on the target JVM.

### 3.2 Preview Features, Multi-Release JARs, and Metadata

Class files compiled with preview features have special runtime requirements; never accidentally publish preview bytecode as a standard Java-compatible artifact. If preview features are required, explicitly document the JDK version and flags in the deployment contract.

Multi-release JARs may hold different class variants under META-INF/versions/. The JVM selects entries according to its runtime version. A weaving tool must clarify whether it processes base classes, versioned overlays, or both. Weaving only base classes can cause aspects to appear on one JDK and vanish on another.

When weaving, preserve or regenerate valid metadata: annotations, signatures, parameter names where needed, exception attributes, stack map frames, nest/module attributes, and line-number tables for debugging. Never assume metadata stays intact simply because public APIs look unchanged.

### 3.3 Aspect Source Format Is Not Standardized Across Tools

AOP defines abstract concepts: join points, pointcuts, and advice. **Concrete syntax** is specific to each tool or language extension. One tool uses standalone aspect files, another uses annotations on Java classes, another uses external configuration, and another uses interceptor APIs. Formats are not inherently cross-compatible.

For instance, the AspectJ ecosystem supports code-style aspect sources in `.aj` files with its own pointcut expression language. Switching the compiler to plain `javac` while keeping `.aj` files will not make `javac` understand aspect syntax. With annotation-based aspect definitions, successful compilation still does not prove aspects are woven into join points: the right weaver and build or runtime configuration are still needed.

Therefore, when upgrading, record **syntax/DSL version, aspect definition style, activation mechanism, and loader configuration**—not just "AOP enabled."

## 4. Rules for Managing Tool Versions

An AOP system should use a shared **verified toolchain contract**. Below is a template of information to track, not mandatory configuration syntax for any specific tool:

```yaml
toolchain:
  language: Java
  javaRelease: 17
  targetRuntime: Java 17+
  build: Gradle wrapper pinned in repository
aop:
  mode: compile-time weaving
  sourceRepresentation: tool-specific aspect source
  aspects:
    - timing
    - auditing
  pointcutContract:
    - method executions in selected application packages
verification:
  - compile and weave from clean checkout
  - inspect emitted class-file major version
  - run integration tests against woven classes
  - verify advice invocation count and order
  - compare runtime behavior with controlled baseline
```

These fields must be populated with **concrete tested artifact coordinates and versions** in actual lockfiles/release manifests; the template only illustrates contract structure. Never assume a weaver version supports Java 17 or Java 21 just because its artifact exists in a repository. Always consult the compatibility matrix, release notes, and vendor tests for the exact version selected.

To keep builds reproducible:

1. **Pin the build tool version:** commit the Gradle wrapper or Maven wrapper, plugin versions, and repositories instead of relying on developer machine installations.
2. **Declare explicit AOP compiler/weaver and runtime versions:** specify exact versions directly rather than pulling latest dynamically in CI.
3. **Control transitive dependencies:** use dependency locking/verification or lockfiles so underlying libraries do not silently shift major versions.
4. **Record build and runtime JDK versions:** use Java toolchains, container image digests, or CI environment specs; test artifacts on the lowest supported runtime.
5. **Track checksums and download sources:** dependency verification, vetted artifact repositories, and proper access controls protect reproducibility and the supply chain.
6. **Classify upgrades:** patch/minor updates can still affect weavers and bytecode; every upgrade to a class-transforming tool requires re-running the compatibility test matrix.
7. **Avoid floating release labels:** dynamic syntaxes like latest, plus-ranges, or unconstrained version ranges allow the same commit to yield different artifacts over time.

**Version pinning does not mean permanent freezing.** Maintain a schedule for reviewing CVEs, JDK end-of-support dates, and compatibility matrices, documenting upgrade decisions and testing in small increments. Test JDK upgrades and weaver upgrades in separate branches/experiments first before validating the combined pair.

## 5. Managing Library Dependencies and Classpath Boundaries

### 5.1 Identifying Dependency Roles Properly

- **Build-only:** aspect compilers, weavers, bytecode-verification plugins; needed only during build if the output is fully woven classes.
- **Compile-time:** annotation APIs, types, and classes referenced by aspect or business sources during compilation.
- **Runtime:** runtime libraries for calls emitted by woven code, interceptor libraries, or load-time weavers; never blindly treat all of them as build-only.
- **Test-only:** test libraries, instrumentation verification agents, profilers, or load simulators; normally excluded from production runtime.

Misplacing dependencies causes two opposite failure modes. If a **runtime-needed** dependency is compile-only, the app can crash with NoClassDefFoundError or NoSuchMethodError after deployment. If unnecessary compiler/weaver libraries leak into runtime, artifacts bloat, conflict surface expands, and security patching burden grows.

For Java agents, check both manifests and JVM rules: a Java agent loaded via **`-javaagent`** requires a JAR manifest declaring Premain-Class and a valid premain method. Some agents support post-startup attach via Agent-Class/agentmain, though attach permissions and instrumentation behavior depend on runtime policies and versions. Never swap agent loading methods without equivalent testing.

### 5.2 Analyzing the Graph, Not Just Direct Dependencies

A common failure: an app uses weaver A, an observability library pulls ASM/Byte Buddy version B, and another agent bundles bytecode library version C. If components share a classloader, incompatible versions cause linkage errors. Even when agents isolate their own classpaths, they can still conflict by transforming the same classes.

Inspect dependency graphs across **compile, runtime, and test scopes**; watch differences between compileClasspath and runtimeClasspath, excludes, shading/relocation, and resolution rules. A dependency tree showing "no duplicate version names" does not prove compatibility if two agents transform the same bytecode. Conversely, two libraries with properly relocated/isolated copies may coexist once verified.

Never forcibly pin the entire graph to a newer ASM/Byte Buddy version without verifying dependent tools support that API. Forcing versions can resolve a naming conflict while breaking bytecode parsers or method linkage elsewhere.

### 5.3 Shading, Fat JARs, Module Paths, and Classloaders

When packaging executable JARs or shaded JARs, inspect:

- **Duplicate class names:** which copy wins when multiple JARs contain the same FQCN? If relocating, do resources and reflective class-name lookups stay valid?
- **ServiceLoader and metadata:** META-INF/services files, module descriptors, and resources must be merged/copied properly; losing them can prevent weavers/extensions from being discovered.
- **Manifest:** preserve Main-Class, Premain-Class, and Multi-Release where needed, keeping only entries that remain valid after repackaging.
- **JAR signatures:** modifying bytecode inside a signed JAR invalidates old signatures. If valid signatures are required, re-sign the artifact **after** transformation using the proper release flow.
- **Classloaders:** plugins/containers use separate loaders; identical class names across two loaders create distinct runtime types. Advice can throw ClassCastException when passing objects across improper loader boundaries.
- **JPMS:** module exports/opens and reflection/instrumentation permissions can block operations. Add only narrowly scoped opens/exports after understanding which classes and modules require access.
- **Native image/AOT:** runtimes do not share standard JVM class loading/instrumentation behavior; design specifically around platform and tool capabilities. Never assume a load-time agent behaves identically.

A build containing all JARs yet missing its pointcut configuration can **run without applying advice**, which is dangerous because no obvious error is thrown. Release checks should verify join point counts and that advice actually runs.

## 6. Protecting Aspect Definitions and Code Formats Over Time

When multiple teams author aspects, establish conventions to prevent silent regressions during upgrades:

1. **Naming conventions:** aspect, advice, and pointcut names express intent; avoid overly broad expressions matching entire libraries.
2. **Single source for pointcut scope:** keep expressions/configs under version control with code review and join point selection tests.
3. **Separate behavior from mechanism:** metric/audit emission logic should sit behind clean internal APIs; pointcut syntax and weaver adapters remain testable, replaceable layers.
4. **Execution conditions and advice ordering:** document interactions among logging, timing, authorization, and retry; changing order alters semantics and measured durations.
5. **Exception handling:** around advice must preserve original return values or exceptions unless transformation is explicitly designed. Use finally for cleanup/timing that must finish on error.
6. **Reentrancy and concurrency:** advice is commonly invoked concurrently. Shared mutable state, counters, caches, and contexts must be thread-safe; never assume sequential requests.
7. **Self-application guards:** prevent pointcuts from matching the advice's own infrastructure code if that causes recursion, double counting, or log storms.
8. **Consistent source formatting:** uniform UTF-8 charset, newline/indentation rules, and formatters that understand the aspect language syntax; never run plain Java formatters on files containing syntax they cannot parse.
9. **Documented metadata:** if logic relies on parameter names, annotations, or line numbers, test that those attributes survive build and weaving.

A simple package rename can silently make wildcard pointcuts over-match or under-match join points. Therefore, alongside functional tests, maintain **pointcut contract tests**: given known inputs, advice X must run exactly once for case A and zero times for case B.

## 7. Java 17 Example: Checking Class-File Format with a Standalone Program

Before and after weaving, inspecting class-file headers catches bytecode exceeding the target runtime version early. The example below needs no AOP library; it verifies one part of the **artifact contract** and acts as a helper check, not a replacement for the verifier or execution tests.

Save the complete program as **ClassVersionAudit.java**:

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ClassVersionAudit {
    private ClassVersionAudit() {}

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java ClassVersionAudit <file.class>");
            System.exit(2);
        }

        Path file = Path.of(args[0]);
        try (DataInputStream in =
                     new DataInputStream(Files.newInputStream(file))) {
            if (in.readInt() != 0xCAFEBABE) {
                throw new IOException("Not a class file: " + file);
            }

            int minor = in.readUnsignedShort();
            int major = in.readUnsignedShort();
            String target = major >= 49
                    ? "Java " + (major - 44)
                    : "legacy JVM class version " + major;

            System.out.printf(
                    "%s: major=%d, minor=%d (%s)%n",
                    file, major, minor, target);
        }
    }
}
```

Using JDK 17 or newer, compile targeting Java 17 explicitly:

```bash
javac --release 17 ClassVersionAudit.java
java ClassVersionAudit ClassVersionAudit.class
```

Deterministic output when compiled with the command above:

```text
ClassVersionAudit.class: major=61, minor=0 (Java 17)
```

To inspect a woven file, pass the **path to the woven `.class` file** (do not pass a JAR path directly, since JARs do not begin with a class-file header). To inspect a class inside a JAR, extract the entry with ZIP/JAR tools first or write an archive reader. For multi-release JARs, inspect versioned entries corresponding to supported runtimes as well.

**Program limitations:** it validates only the header magic, major, and minor numbers; it does not prove the constant pool, bytecode, stack map frames, references, or advice calls are valid. A major-61 file can still fail with VerifyError, ClassFormatError, or linkage errors. Always pair this step with class loading, real tests on the target runtime, and version-appropriate classfile/bytecode inspection tools where needed.

## 8. Upgrade and Deployment Test Matrix

A solid test suite verifies both behavior and woven artifacts. Example gate sequence for a tool version upgrade:

| Gate | Action | PASS signal |
| --- | --- | --- |
| G1 — Resolve | Build from clean checkout using committed wrapper and dependency lock | Identical coordinates/versions/checksums; no dynamic versions remaining |
| G2 — Compile | Compile Java sources and aspect definitions for target release | Zero syntax, classpath, or severe compatibility warnings/errors |
| G3 — Weave | Run the single designed weaving step; record transformed class list | Exact expected classes and join points; no double weaving or misses |
| G4 — Binary audit | Inspect class major/minor, manifest, service resources, and signatures | Minimum runtime compatibility, valid artifact, all resources intact |
| G5 — Functional test | Exercise normal paths, exception paths, and nested calls | Correct results, exceptions, side effects; advice counts/order match |
| G6 — Runtime test | Run packaged output inside real JVM/container | No ClassNotFound, NoClassDefFound, VerifyError, module access, or agent startup errors |
| G7 — Performance | Compare baseline and upgraded build under representative load | Latency, CPU, allocation, GC, and throughput within thresholds |
| G8 — Release | Publish immutable artifact with source/version manifest | Complete rollback path to matching artifacts and configurations |

The minimum version matrix should cover the **lowest supported JVM**, the primary production JVM, and the upgrade target JVM. If multiple classloaders, weaving modes, or archive types exist, test the combinations actually operated; avoid an expensive full Cartesian product lacking real risk coverage.

For agents/runtime interception, add tests for multi-agent ordering, class load timing, retransform/redefine behavior where used, and target runtime module/attach policies. When upgrading bytecode libraries, also test classes using newer language features such as records, sealed classes, invokedynamic, or nestmates if used in the project.

### Behavioral Equivalence Checks Across Version Changes

Write tests with a fixed checklist of scenarios:

- Calls matching pointcuts pass through advice the exact expected number of times; non-matching calls are untouched.
- Advice executes in the right order when multiple aspects apply.
- Return values and exceptions from target methods are preserved per contract.
- Per-thread/per-request contexts are created and cleaned up cleanly under concurrency.
- No instrumentation loops or duplicated logs/telemetry occur.
- Startup, class loading, and advice overhead remain within defined budgets.

If results change after an upgrade, classify the root cause as **syntax/pointcut change, bytecode generation, dependency linkage, JVM behavior, or deployment configuration** before applying fixes.

## 9. Reproducible Releases and Rollback Planning

A safe AOP deployment strategy manages **both the woven artifact and runtime configuration**. Reference workflow:

1. Produce artifacts in CI using a pinned toolchain; run a second clean build from the same commit to detect dynamic version dependencies or stale build state.
2. Attach release metadata: commit, JDK release, wrapper/plugin, aspect/weaver/runtime versions, dependency lock fingerprint, weaving mode, JAR checksums, and agent config if used.
3. Store woven artifacts as immutable products. Never let production environments re-weave differently from what was tested if your model is compile/post-compile weaving. If using load-time weaving, version-control agent and runtime configs accordingly.
4. Test the final package after shading, signing, and containerization; ensure the actual executed classes are tested, not only temporary build directories.
5. Roll out in controlled stages, tracking join point counts, startup failures, tail latency, CPU, GC, and errors/timeouts. An aspect silently failing to execute while requests still succeed can be a severe regression.
6. When rolling back, revert artifacts, weavers/agents, JVM images, and related configs **together**. Rolling back a single dependency while keeping classes woven by a newer version can be incompatible.

With load-time weaving, the application artifact might stay identical while changing the agent version or pointcut config yields different in-memory bytecode; thus the **startup environment's version** belongs to the release identity. With compile-time weaving, the woven artifact is the tested product and should not be silently altered afterward by other tools.

## 10. Version Failure Symptoms and Root-Cause Tracing

| Symptom | Cause to investigate | Remediation |
| --- | --- | --- |
| UnsupportedClassVersionError | Class compiled/woven for newer Java than the running JVM | Check major version and target; rebuild with appropriate release if supported |
| Unsupported bytecode/class file version in weaver | Bytecode parser too old for input classes | Consult support matrix and upgrade weaver/parser together |
| VerifyError or ClassFormatError | Malformed stack frames, bytecode, constant pool, or metadata | Preserve pre/post-weaving classes; isolate offending transformer; use supported version |
| NoSuchMethodError, NoClassDefFoundError | Runtime dependencies drift from compile or woven classes | Compare compile/runtime dependency graphs and libraries referenced by advice |
| ClassCastException on same-named classes | Classes loaded by different classloaders | Identify loader identities, isolate or unify type boundaries |
| InaccessibleObjectException, IllegalAccessError | Incompatible JPMS/module/package access | Check exports/opens and access permissions per runtime documentation |
| Agent startup failure | Invalid manifest, agent JAR, attach permissions, or flags | Verify Premain-Class, argument order, and runtime support |
| Build succeeds but advice does not run | Pointcuts no longer match, missing config, or skipped weaving phase | Test join point counts, check weaver diagnostic logs, inspect packages/classloaders |
| Advice runs twice | Double weaving, nested proxies, or multiple interceptors matching | Trace call paths, inspect configurations and transformer applications |
| Fails on only one JDK version | Multi-release entries, metadata, or differing module behavior | Inspect the exact classes loaded on each JVM, not only the base JAR |
| Signed JAR fails verification | Class/JAR bytes modified after signing | Reorder pipeline to transform before signing per release policy |
| p99 or memory spikes after upgrade | Weaving altered code paths, advice adds allocations/IO, or conflicts | Compare baseline, profile, verify advice counts under representative load |

When reporting incidents, attach at minimum: full stack trace, JVM version and flags, toolchain/weaver versions, runtime dependency list, JAR checksums, weaving mode, classloader details, and pre/post-weaving classes. Omitting these invites random version swapping that introduces extra variables into debugging.

## 11. Controlled Upgrade Decision Example

Suppose an application runs Java 17 with a build-time woven timing aspect. The team wants to upgrade the compiler/weaver to support newer Java syntax and reduce class-parsing bugs. Sensible steps:

1. Capture a **baseline** of the live release: source commit, lockfile, artifact checksums, woven class list, advice counts, tests, and performance metrics.
2. Upgrade only the compiler/weaver on an experimental branch; keep Java release 17, runtime, and other dependencies fixed within allowed bounds.
3. Read release notes and confirm the support matrix for that exact version; run G1–G7. Even if the new compiler alters metadata while keeping major version 61, still verify bytecode verification and advice behavior.
4. If upgrading the Java runtime as well, split it into a second experiment: run the verified artifact on the new JVM, then test the combined new toolchain + new JVM. Never assume combined compatibility from independent tests when interactions exist.
5. Release only when pointcut contracts, business behavior, and operational thresholds pass; otherwise keep the old artifact and archive experiment results for analysis.

Switching from compile-time weaving to load-time weaving is a **deployment architecture change**: class loading paths, transformer ordering, agent manifests, module access, and output artifacts all differ. It requires its own compatibility profile and testing, not merely swapping a dependency and seeing a green build.

## 12. Maintenance Checklist for Every Release

- [ ] Documented the AOP mechanism and every tool involved in creating/running aspects.
- [ ] Verified compatibility of compiler, weaver, runtime/agent, and bytecode libraries against the target JDK.
- [ ] Build wrappers, dependency versions, transitive graphs, and checksums are managed reproducibly.
- [ ] Aspect sources, pointcut expressions, weaving config, and advice ordering are under version control.
- [ ] No unintended weaving steps exist and no join point is double-applied.
- [ ] Checked class-file major/minor versions, metadata, multi-release entries if present, manifests, signatures, and classpath/module path.
- [ ] Verified API and behavior: join points match intended scope, and results/exceptions/side effects are preserved.
- [ ] Executed the real packaged artifact on the lowest supported JVM and target environment.
- [ ] Compared startup, representative load, latency, CPU, and memory/GC before rollout.
- [ ] Retained sufficient metadata and artifacts to roll back a consistent version set.

Successful AOP version management means **every artifact can be traced back to the exact compiler, weaver, libraries, class-file format, and runtime used**, backed by evidence that advice executes in the right places with the right behavior and cost. When those conditions are controlled, upgrading and deploying aspects becomes predictable, verifiable, and recoverable.
