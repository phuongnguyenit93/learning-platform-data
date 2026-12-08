# Packaging and Verifying Woven Artifacts in AOP

## 1. Objectives and Scope

In **Aspect-Oriented Programming (AOP)**, *weaving* is the process of combining aspect logic with code at matching *join points*. When this process happens before the application runs, the result is typically modified `.class` files or JARs: a **woven artifact**. Compiling without errors is not sufficient to conclude that the artifact delivered to runtime has been woven properly, carries all required dependencies, and executes advice in the right places.

This lesson guides you through:

- Distinguishing a **woven artifact**, an **artifact containing aspects but not yet woven**, and a **load-time weaving setup**.
- Defining inputs/outputs and the proper sequence of **compile → weave → package → verify → test → publish**.
- Packaging a JAR with woven bytecode; inspecting JAR contents, bytecode, and runtime behavior.
- Preserving resources, metadata, binary compatibility, and required dependencies when processing existing JARs.
- Designing CI checks to catch missing weaving, broken pointcuts, loading the wrong artifact, missing runtime libraries, or unintended advice effects.

Examples use **Java 17+** and the standalone **AspectJ** compiler/weaver to illustrate bytecode-based AOP. The packaging, verification, and output-tracing principles also apply to other AOP tools with similar weaving mechanisms.

## 2. What Does "Woven" Mean for Each Deployment Mode?

An aspect defines a **matching condition (pointcut)** and **additional behavior (advice)**. Merely having an aspect file inside a JAR does not mean advice was injected into every target class.

| Deployment mode | What exists at build time? | Conditions for proper runtime execution | What to verify |
|---|---|---|---|
| **Compile-time weaving (CTW)** | Compiler compiles Java/aspect sources and produces woven classes | Run the actual woven classes with required runtime libraries present | Weave log, classfiles, final JAR, and smoke test |
| **Post-compile / binary weaving** | Pre-compiled classes/JARs are transformed into a **new output** | Package the **transformed output**, never mistaking it for the raw input | Resource preservation, duplicate class detection, class diff, and runtime |
| **Load-time weaving (LTW)** | Application artifact may still contain unwoven bytecode; aspects and config must be available | Agent/transformer is enabled before loaders define target classes | Agent config, class loading, runtime weave logs, and real launch-command test |
| **Runtime proxy interception** | Artifact contains business code and proxy/interceptor wiring | Calls must cross the proxy/interception boundary | Verify call paths and advice behavior; do not infer "woven classes" from proxies alone |

For CTW/binary weaving, the output must be treated as a **distinct build product**. The unwoven classes directory must never silently overwrite the woven classes directory during the final packaging step.

### 2.1. An Artifact Is a Collection of Components

A release package may contain:

- Woven business `.class` files.
- Compiler-generated aspect or helper `.class` files.
- Configuration files, resources, `META-INF`, service descriptors, and an appropriate manifest.
- Runtime dependencies corresponding to the weaving technique used.
- Release metadata: source revision, JDK/toolchain, weaver version, dependency versions, and checksums.

**Merely seeing an aspect filename inside a JAR is not enough.** An advice might match zero join points; or the JAR might contain the aspect while target classes remain untransformed bytecode.

## 3. A Verifiable Build Pipeline

An easily verifiable pipeline flows unidirectionally:

```text
Business sources + aspect sources + pointcut config
                         |
                         v
                 Compile / Weave
                         |
                  Weave info, errors
                         |
                         v
           Clean woven output directory
                         |
                         v
           Package → application-woven.jar
                         |
          +--------------+---------------+
          |                              |
          v                              v
     Static checks                 Runtime checks
  jar/list/javap/metadata      expected advice + business logic
          |                              |
          +--------------+---------------+
                         |
                    CI verification
                         |
                         v
                Sign / publish / deploy
```

To keep the pipeline reliable:

1. **Pin inputs:** source versions, pointcut config, weaver, JDK, and dependencies. Identical sources with different weaving configs can emit different classes.
2. **Produce clean, isolated output:** e.g., `build/woven-classes`. Prevent deleted sources or stale outputs from previous builds from leaking into the JAR.
3. **Inspect weaving results:** compiler succeeds, critical join points appear in the weave report, and no scope warnings or classpath errors are ignored.
4. **Package after weaving:** take classes strictly from the woven output, adding resources/manifest per deployment contract.
5. **Inspect the final JAR**, then run tests using **that exact JAR**. Tests running solely against build directories do not prove the release JAR is right.
6. **Sign and publish last:** if signing JARs, modifying bytecode or entries after signing invalidates the signature.

## 4. End-to-End Example: Weave, Package, and Run a JAR

This example uses AspectJ syntax to weave **before advice** into a Java method without any application framework.

### 4.1. Source Structure

```text
sample/
└── src/
    └── demo/
        ├── Calculator.java
        ├── Main.java
        └── AuditAspect.aj
```

File `src/demo/Calculator.java`:

```java
package demo;

public final class Calculator {
    private Calculator() {
    }

    public static int sum(int a, int b) {
        return a + b;
    }
}
```

File `src/demo/Main.java`:

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("RESULT=" + Calculator.sum(3, 4));
    }
}
```

File `src/demo/AuditAspect.aj`:

```java
package demo;

public aspect AuditAspect {
    before(): execution(public static int demo.Calculator.sum(int, int)) {
        System.out.println("AOP: before sum");
    }
}
```

The pointcut targets only the **execution** of `Calculator.sum(int,int)` matching those exact modifiers, return type, and parameters. `before` runs ahead of the method body whenever that execution join point occurs; business code never calls the aspect manually.

### 4.2. Tools and Versions

Requires JDK 17+ with `java`, `javac`, `jar`, `javap`; the example uses **AspectJ 1.9.24** (which supports Java 17). `aspectjtools` contains the compiler/weaver; `aspectjrt` is the runtime library for woven classes. Keep related AspectJ components on the same version.

The following commands are for a POSIX-style terminal (`bash` or equivalent), executed inside `sample`. Download dependencies from Maven Central, then compile and weave with `ajc`:

```bash
mkdir -p tools build/woven-classes

curl -fLsS \
  https://repo.maven.apache.org/maven2/org/aspectj/aspectjtools/1.9.24/aspectjtools-1.9.24.jar \
  -o tools/aspectjtools-1.9.24.jar
curl -fLsS \
  https://repo.maven.apache.org/maven2/org/aspectj/aspectjrt/1.9.24/aspectjrt-1.9.24.jar \
  -o tools/aspectjrt-1.9.24.jar

java -cp tools/aspectjtools-1.9.24.jar \
  org.aspectj.tools.ajc.Main \
  -17 -encoding UTF-8 \
  -classpath tools/aspectjrt-1.9.24.jar \
  -showWeaveInfo \
  -d build/woven-classes \
  src/demo/Calculator.java \
  src/demo/Main.java \
  src/demo/AuditAspect.aj
```

`-17` sets Java 17 source/target compliance. `-showWeaveInfo` instructs the compiler to report woven join points. **Read and archive** this report in CI: exit code `0` does not prove a specific pointcut actually matched. Weave info formatting depends on the tool version, so avoid writing brittle tests tightly coupled to exact log wording.

Clear stale outputs before every independent build; the commands above assume a fresh build tree. CI should run an explicit clean step per the build tool before invoking these commands.

### 4.3. Packaging Woven Classes

```bash
jar --create \
  --file build/calculator-woven.jar \
  -C build/woven-classes .
```

`-C build/woven-classes .` packages all classes under the woven directory into the JAR at relative paths such as `demo/Calculator.class`. Never package from `src` or `build/plain-classes`.

**Distinguish compiler from runtime library:** `calculator-woven.jar` contains the application and compiled aspect; it **does not automatically bundle** `aspectjrt`. To distribute a fully self-contained package, design dependency packaging intentionally (fat JAR, multi-JAR distribution, manifest classpath, or launcher mechanism) and verify resource/metadata handling. Never assume a plain JAR is an executable JAR.

### 4.4. Inspecting the JAR Contents and Bytecode Directly

```bash
jar --list --file build/calculator-woven.jar

javap -classpath build/calculator-woven.jar \
  -c -p demo.Calculator
```

The entry listing must include at least:

```text
demo/Calculator.class
demo/Main.class
demo/AuditAspect.class
```

The JAR may also include a manifest entry and additional compiler-generated classes/metadata. Entry order in `jar --list` is not proof of weaving.

In `javap -c -p` output, inspect the bytecode of **method `demo.Calculator.sum`**: woven code typically contains helper calls to the aspect/advice or additional instructions. Helper naming and bytecode layout are determined by the weaver version, so **do not expect a rigid instruction pattern**. If bytecode is unchanged, investigate the pointcut, compiler inputs, classpath, and output location; however, reading disassembly alone still does not prove full semantic correctness.

### 4.5. Running the Released JAR and Verifying Stdout

```bash
java -cp "build/calculator-woven.jar:tools/aspectjrt-1.9.24.jar" \
  demo.Main
```

Example output:

```text
AOP: before sum
RESULT=7
```

This ordering proves both that **the before advice ran ahead of `sum`'s body** and that **the business result remains 7**. This is a functional check, not a benchmark. On Windows, use semicolons `;` instead of colons `:` as the classpath separator.

You can automate the check in a POSIX terminal:

```bash
actual=$(java -cp \
  "build/calculator-woven.jar:tools/aspectjrt-1.9.24.jar" \
  demo.Main)
expected=$(printf 'AOP: before sum\nRESULT=7')
test "$actual" = "$expected"
```

`test` exits non-zero if the output mismatches. Never check solely for `RESULT=7`: if advice is missing, business logic can still return 7 and an overly weak test would falsely pass.

### 4.6. Comparing Against an Unwoven Artifact to Catch Wrong Outputs

You can compile **only the two business Java classes** into a baseline:

```bash
mkdir -p build/plain-classes

javac -d build/plain-classes \
  src/demo/Calculator.java src/demo/Main.java

jar --create \
  --file build/calculator-plain.jar \
  -C build/plain-classes .

java -cp build/calculator-plain.jar demo.Main
```

Baseline output:

```text
RESULT=7
```

If an artifact deployed as `calculator-woven.jar` produces the baseline output, typical causes are **packaging the wrong directory**, **an unmatched pointcut**, **classes loaded from a different JAR**, or **advice omitted from the weaving step**.

## 5. Binary Weaving When You Only Have Compiled Classes/JARs

When receiving a library as bytecode, you can weave using a compiler/weaver supporting **`-inpath`** (input class directory or JAR) and write to a separate output. Continuing from the baseline above:

```bash
mkdir -p build/binary-woven-classes

java -cp tools/aspectjtools-1.9.24.jar \
  org.aspectj.tools.ajc.Main \
  -17 -encoding UTF-8 \
  -classpath tools/aspectjrt-1.9.24.jar \
  -inpath build/plain-classes \
  -showWeaveInfo \
  -d build/binary-woven-classes \
  src/demo/AuditAspect.aj

jar --create --file build/calculator-binary-woven.jar \
  -C build/binary-woven-classes .

java -cp "build/calculator-binary-woven.jar:tools/aspectjrt-1.9.24.jar" \
  demo.Main
```

Expected output remains:

```text
AOP: before sum
RESULT=7
```

**`-inpath`** supplies compiled classes as input for weaving; **`-classpath`** lets the compiler resolve types/dependencies without automatically weaving everything on the classpath. **`-aspectpath`** is used when aspects are already compiled as binaries/libraries and must be applied to input classes; at runtime, those aspect libraries must also be on the runtime classpath.

If the input is a **JAR containing resources or a custom manifest**, inspect those resources in the output as well; the minimal example above contains only classes and thus does not verify preservation of a complex production JAR. Binary weaving also alters class contents, invalidating original JAR signatures. Never reuse old signatures as though signed bytes remained untouched.

### 5.1. Questions to Answer About Input JARs

- Which classes truly belong in weaver scope? Should external dependency classes stay strictly on the classpath or become weaving inputs?
- Are there `META-INF/services` resources, configurations, manifest `Main-Class`/`Class-Path` entries, module descriptors, or multi-release classes?
- Does the output overwrite input, introduce duplicate class versions, or leave stale classes behind?
- Is **shading/relocation** applied after weaving in ways that alter package names, annotations, signatures, or pointcuts relative to build time?
- Must binary aspect classes be present at runtime because woven code invokes them?
- Does packaging place woven classes where the real runtime classloader actually searches?

These questions matter more than build directory names: **the actual bytecode loaded by the JVM decides whether the program runs advice**.

## 6. Multi-Layer Verification: From Files to Behavior

### 6.1. Verifying Release Package Structure

| Verification layer | Tools/techniques | Purpose | Limitation |
|---|---|---|---|
| **Files and paths** | `jar --list`, duplicate entry checks | Are classes/aspects/resources packaged properly? | Presence of files does not prove advice matched |
| **Bytecode** | `javap -c -p`, classfile reader | Are weaving-generated instructions/helpers present? Does class version match target JDK? | Requires understanding compiler-generated code |
| **Weave report** | `-showWeaveInfo`, build diagnostics and warnings | Did intended pointcuts affect the right types/join points? | Valid logs do not guarantee the final artifact contains the right classes |
| **Dependencies** | Runtime classpath, dependency resolution, JAR inspection | Can woven classes resolve aspects and runtime libraries? | Wrong versions may still be loaded |
| **Behavior** | Smoke/integration tests running the final JAR | Right advice timing, count, and business preservation? | One happy path does not cover all branches |
| **Deployment** | Run via actual launcher/container/agent | Same classpath, module path, loader, and config in target environment? | Must select representative workloads |

Each layer answers a different question. A minimally sound pipeline **combines the weave report, final JAR inspection, and behavioral testing**.

### 6.2. Inspecting Bytecode and Java Version

This command prints bytecode, class metadata, and version info when needed:

```bash
javap -classpath build/calculator-woven.jar \
  -verbose demo.Calculator
```

If targeting Java 17, corresponding classfiles normally carry **major version 61**. This confirms the output bytecode level, not that the JAR runs on every Java 17 JVM: dependencies, runtime APIs, and module configs must also match. Do not assume a newer compiler defaults to Java 17; **specify source/target levels explicitly**.

When weaving Java libraries with binary-compatibility-sensitive APIs, check further:

- Method signatures, visibility, generic signatures, and annotations actually relied upon by clients.
- Serialization contracts and `serialVersionUID` for serializable classes; weaving can affect compatibility details.
- Resource lookups, service loading, module descriptors, package sealing, and classloader boundaries.
- Whether stack traces and line-number metadata remain adequate for debugging after weaving.

### 6.3. Advice Tests Must Cover Both "Should Run" and "Should Not Run"

Beyond a matching case, include cases that **do not match the pointcut**. For example, another method outside `Calculator.sum(int,int)` must not print the audit line if that is the configured contract. In systems with multiple advice, verify:

1. **Invocation count:** exactly once per intended join point (or the explicitly defined count).
2. **Ordering:** `before`, `after returning`, `after throwing`, and `around` per the semantics of the AOP mechanism in use.
3. **Return values/exceptions:** advice does not unintentionally alter results, exceptions, stack traces, or cancellation behavior.
4. **Recursion/self-calls:** do internal calls that are real target join points receive advice as intended?
5. **Multithreading:** is advice thread-safe when updating shared state/counters/contexts? Could it create race conditions?
6. **Classloader boundaries:** do classes loaded by different loaders use the right woven classes and dependencies?
7. **Missing/unmatched runtime cases:** if a required dependency is removed, build/runtime fails clearly rather than silently dropping advice.

For critical logic such as security or transactions, test end-to-end behavior; **seeing advice logs alone cannot replace verifying business outcomes**.

## 7. Safe Packaging in Real-World Applications

### 7.1. Regular JARs, Executable JARs, and Dependencies

The example created `calculator-woven.jar` as a **class JAR**, launched with `java -cp ... demo.Main`. `java -jar ...` only works if the JAR has an appropriate `Main-Class` manifest attribute; moreover, launcher classpath handling with `-jar` differs from passing `-cp` externally. If not building a self-contained bundle, provide dependency JARs via manifest `Class-Path` or a verified launch script.

When building fat JARs, handle intentionally:

- Duplicate `META-INF/services/*` entries and colliding resource names.
- Dependency manifests and metadata, noting cryptographic signatures become invalid after transformation/merging.
- Write order when classes collide; **fail the build** if two conflicting class versions exist rather than relying on accidental order.
- License files and dependency notices when distributing.
- Loading `aspectjrt` or the matching runtime in the real production environment.

Run smoke tests on **the exact packaging format** being released: if shipping an image/container, test inside the image, not just the build directory.

### 7.2. Metadata, Modules, and Classloaders

Weaving may emit calls into aspect/helper classes. If the target classloader cannot see those classes, `NoClassDefFoundError` or `LinkageError` can occur when the join point first executes. Under the Java Platform Module System, module readability, exports/opens, and module descriptors can affect linking or reflection. Do not relax encapsulation blindly without understanding the requirement.

For **multi-release JARs** (`META-INF/versions/*`), know which class version applies to the deployment JDK. Weaving the wrong variant or checking only base classes can miss real runtime behavior. For **signed JARs**, the valid flow is typically transform → package → verify → sign final artifact, then verify the signature on that exact artifact.

### 7.3. Avoiding Double Weaving from Mixed Pipelines

If you weave at build time and also configure a load-time transformer of the same type, the application may suffer redundant checks, reweaving, or unpredictable behavior depending on the tool's reweaving rules. Never assume every woven class is safe to transform again. Document a clear **weaving-stage owner**: build, post-compile, or runtime; test under the final deployment configuration.

### 7.4. Untrusted Inputs and Integrity

The weaver processes bytecode supplied by the build; binary dependencies must be managed with trusted versions and checksums. When releasing:

- Pin the provenance and versions of the weaver/runtime; track dependency graph changes.
- Record checksums for artifacts **after weaving and packaging** (e.g., SHA-256) to trace back to the exact deployed build.
- If byte-for-byte reproducible builds are required, control ZIP entry timestamps, entry ordering, manifest, and input metadata; two ordinary `jar` invocations do not automatically guarantee full reproducibility.
- Never modify an already-signed or published JAR while keeping the same identity/version as if nothing changed.

## 8. CI/CD Verification: Meaningful Pass/Fail Rules

Example minimal pipeline:

```text
[1] Checkout + resolve version-pinned toolchain
[2] Clean output
[3] Compile & weave; archive logs, fail on compiler errors
[4] Assert weave report contains mandatory join points
[5] Package from woven output, never from input
[6] Inspect JAR: expected classes/resources, no duplicates
[7] Run smoke test using the released JAR; check stdout/behavior
[8] Run unit/integration/regression suites with advice active
[9] Run tests in the final packaged environment
[10] Compute checksums, sign (if needed), publish verified artifact
```

**Never rely on a single signal:** build exit code can succeed even when pointcuts fail to match; the weave report can look right while packaging grabs unwoven classes; the JAR can hold the right classes while the runtime classpath picks another copy.

An example deterministic failure check appeared in Section 4.5: `test "$actual" = "$expected"`. In larger applications, replace stdout comparisons with assertions on observable effects or business outcomes using controlled fixtures.

### 8.1. Regression Testing for Pointcuts

When refactoring method signatures, packages, or modifiers, explicit pointcuts may stop matching. Some compilers emit warnings, yet **without asserting mandatory join point counts, the pipeline can still pass**. Useful practices:

- Map every critical advice to one or more tests proving it actually executes.
- Archive weave reports to inspect join point changes between builds without treating message strings as a stable API.
- When editing pointcuts, also test for **over-matching**, since an aspect touching unintended classes changes behavior and overhead.
- For control-flow-altering (`around`) advice, test success paths, exception paths, and paths that skip `proceed` if designed to do so.

### 8.2. Matching the Test Matrix to Your Product

Choose a matrix reflecting real environments:

| Dimension | What to observe |
|---|---|
| Lowest supported target JDK | Class version, dependencies, and APIs used at runtime |
| Production JDK | Behavior, modules, classloaders, JVM options |
| Distribution JAR | Woven classes and available runtime dependencies |
| Final deployment package (container, installer...) | Entry point, classpath, resources, and real smoke test |
| Coexisting Java agents | Transformer ordering, compatibility, no unintended weaving |
| Failure paths / concurrent execution | Exception preservation and thread safety in advice |

You do not need an infinite combinatorial matrix, yet at least one test must execute **the final release artifact** under production-like JVM settings.

## 9. When an Artifact Behaves Unexpectedly

| Symptom | First diagnosis | Remediation |
|---|---|---|
| No advice runs while business logic works | Weave report shows no matches or JAR packaged plain output | Check pointcuts and packaging paths; run the exact final JAR |
| Build reports weaving, runtime lacks advice | JVM loads `.class` from another classpath/module path location | Inspect loader/classpath, remove duplicate classes, smoke test final bundle |
| `NoClassDefFoundError` or `LinkageError` | Missing aspect/helper/runtime or invisible to classloader | Check dependencies, modules, and actual classpath |
| `UnsupportedClassVersionError` | Bytecode exceeds target JVM version | Set matching `-target` and verify major version |
| `VerifyError` after weaving | Invalid bytecode transformation or incompatible tools | Check JDK/weaver/agent versions, stack-map frames, overlapping transforms |
| Advice runs twice | Unintended join point match or multi-layer weaving/interception | Analyze weave report, call paths, and per-stage weaving config |
| JAR signature verification fails | Bytecode/resources altered after signing | Weave and package before re-signing the final artifact |
| Tests pass on classes dir, fail in deployment | JAR lacks resources, manifest, dependencies, or right classes | Test the actual released JAR/container |
| Bug appears only after startup | Late-loaded classes, LTW missing transformer, or lazy config | Observe class loading and weave logs in real execution flow |

**Logical debugging order:** confirm *which artifact* the JVM runs → *which classes* the artifact contains → *which join points* were woven into those classes → *which dependencies and loaders* runtime sees → confirm *actual advice behavior*. Jumping straight to guessing pointcut bugs before verifying which JAR was loaded wastes time.

## 10. Acceptance Checklist for a Woven Artifact

Before considering an artifact ready for deployment:

- [ ] Clearly defined **CTW, binary weaving, or LTW** along with intended join point scope.
- [ ] Inputs, weaver/compiler, JDK, and dependencies are version-pinned.
- [ ] Woven output is generated into a clean location separate from unwoven input.
- [ ] Compiler/weaver succeeded; report proves **mandatory join points** were actually woven.
- [ ] Final JAR contains the right woven classes, aspects/helpers, resources, manifest, and module metadata; no duplicate classes causing wrong resolution.
- [ ] Bytecode, classfile version, binary compatibility, and runtime dependencies verified per requirements.
- [ ] Smoke test runs from the **final JAR/deployment package**, verifying both advice and business outcome.
- [ ] Tests cover non-matching paths, exceptions, advice ordering, concurrency, and special call paths where applicable.
- [ ] Classpath/module path/agent/loader configuration verified on the target deployment JVM.
- [ ] Verified artifact has checksums computed and is signed/published in the proper order when required.

## 11. Technical References

- [AspectJ — ajc compiler/weaver](https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html): `-inpath`, `-aspectpath`, `-outjar`, `-showWeaveInfo` options and compilation/weaving mechanics.
- [AspectJ — Java version compatibility](https://github.com/eclipse-aspectj/aspectj/blob/master/docs/release/JavaVersionCompatibility.adoc): mapping tool versions to Java language/bytecode levels.
- [Maven Central — org.aspectj:aspectjrt](https://central.sonatype.com/artifact/org.aspectj/aspectjrt/1.9.24): runtime needed for AspectJ-woven bytecode in the example.
- [JDK tools — jar](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html) and [javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): packaging, listing JARs, and disassembling bytecode for inspection.

**Technical conclusion:** "Successfully woven" is a property you must prove on the **actual released output** by cross-checking **weave report + bytecode/JAR + runtime behavior**. Keeping unwoven inputs separate from woven outputs and testing the final artifact eliminates most silent failures in AOP integration pipelines.
