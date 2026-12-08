# Reproducible Builds and Detecting Weaving Drift in AOP

## 1. The Problem: Given the Same Source, Is Weaving Still Identical?

In **Aspect-Oriented Programming (AOP)**, *weaving* is the process of integrating **aspects** into a program at **join points** selected by pointcuts. Depending on the tool, the output may be transformed bytecode, dispatch structures for advice, or interception behavior at class loading or runtime. As a project evolves, even a small change to pointcuts, classpaths, or weaver versions can cause advice to apply to more or fewer join points than before.

A **reproducible build** is a build produced from **the exact same pinned inputs** following the same process and yielding a **deterministic result** under chosen verification criteria. For AOP, evaluate at least two dimensions:

- **Binary output:** are the post-weaving `.class` file set and bytecode byte-for-byte identical? If packaged into a JAR, is the JAR byte-for-byte identical?
- **Semantic weaving output:** do the exact same join points receive advice, with the same ordering/precedence, `before`, `around`, `after` branches, and dynamic predicate behavior?

These two criteria differ: **a differing hash does not necessarily mean functionality changed** (e.g., debug info or differing metadata); conversely, **identical hashes do not prove identical runtime behavior** if runtime versions, agents, class loaders, or environment configs differ. To detect weaving drift reliably, combine artifact checks, woven join point inventories, and behavioral tests.

This lesson focuses on general AOP, using **AspectJ** as a concrete example of a weaving toolchain. The principles of pinning inputs, clean builds, fingerprinting, baselines, and CI gates apply to other weavers once data-collection commands are adapted.

## 2. Changes That Must Be Detected

A weaving drift detection setup should answer:

1. **Which aspects participated?** Was an aspect added, dropped from the build, reordered, or given changed precedence?
2. **Which join points did pointcuts select?** Did a new method accidentally match a broad wildcard? Did calls fall outside weaving scope?
3. **Was bytecode woven differently?** Did classes, methods, synthetic helpers, control flow, or annotation/debug metadata change?
4. **Did behavior change?** Did advice run fewer/more times, earlier/later, skip/repeat `proceed`, or alter exceptions and outputs?
5. **Was the change intentional?** Every delta should trace back to a source commit, config, dependency, toolchain, scope rule, or an unexplained drift.

For example, a pointcut `execution(* demo..*(..))` can match extra methods simply because a new class was added to package `demo`. Without inspecting matched join points, the next build may unexpectedly add logging or transaction boundaries even though `.aj` files never changed. This is **weaving drift caused by input code changes**, not necessarily a weaver bug.

## 3. Layering Reproducibility: From Bytes to Semantics

| Verification layer | Output compared | Good at detecting | Limitation |
| --- | --- | --- | --- |
| Sources and config | Commit, lockfiles, dependency hashes, flags, configs | Unintended input changes | Identical inputs do not guarantee identical artifacts |
| Post-weave file set | List of relative `.class` paths | Added, missing, or generated classes | Reveals nothing about bytecode contents |
| Per-`.class` hash | SHA-256 keyed by stable relative path | Byte-for-byte post-weave changes | Sensitive to debug info and compiler metadata |
| Packaged artifact | JAR/WAR hash plus packaging metadata | Byte changes in released bundle | Timestamps/entry ordering can add noise |
| Weaving inventory | Set of "aspect/advice → join point shadow" events | Added, dropped, or shifted target join points | Requires log normalization and completeness checks |
| Bytecode structure | `javap -c -p -l`, classfile parser/diff | Control-flow edits and advice calls | Disassembly also carries metadata/formatting noise |
| Behavioral tests | Outputs, advice order, counts, exceptions, `proceed` | Observable deltas in test scenarios | Does not exhaustively cover all runtime paths |

**The strictest standard** is that with identical pinned inputs and environment, two clean builds yield **the exact same class set and bytes**, followed by verifying expected behavior. In practice, you also need to *classify* differences when packaging, source paths, or debug metadata are non-deterministic.

### 3.1. "Byte-Identical" Differs from "Functionally Equivalent"

Two classes can behave identically at runtime while having different hashes due to line-number/local-variable tables, compiler-version metadata, constant pools, member ordering, or source file descriptors. Never dismiss all `.class` diffs as "harmless" without verifying their impact.

Two JARs can also have different hashes even with identical `.class` files purely due to timestamps, entry ordering, or MANIFEST differences. Therefore, when **JAR hashes differ**, compare the entry lists and individual class hashes next to separate packaging noise from weaving changes.

Conversely, **identical bytecode** confirms only that compile/weave outputs match; load-time weaving or runtime agent configs can still alter execution behavior.

## 4. Locking All Inputs to the Weaving Process

Weaving inputs extend well beyond `.aj` files:

| Input | Examples to lock/record | Risk if omitted |
| --- | --- | --- |
| Java/aspect sources | Commit hash, clean working tree state, UTF-8 encoding | Source code or pointcuts changed |
| Binary input | Hash of `-inpath` directories/JARs | Input bytecode changed |
| Aspect binaries | Version/hash of `-aspectpath` if using binary aspects | Identical Java source yet different advice |
| Toolchain | JDK vendor/version, compatible `ajc` and runtime, build system | Compiler, bytecode, or JIT/runtime shifts |
| Build options | `-source`/`-target` or `-17`, debug info, lint, weave flags | Differing bytecode levels, metadata, or processing order |
| Classpath | Exact library set, versions, order, and dependency resolution | Altered type/method resolution or duplicate classes |
| Weaving scope | Package/class includes/excludes, aspect configs, loaders | Added/dropped join points |
| Packaging | Resources, MANIFEST, timestamps, entry order, compression | Non-deterministic JAR hashes |
| Runtime weaving | Agent args, `aop.xml` if used, class loaders, load order | Load-time weaving results vary |
| Environment | OS, locale, timezone, paths, env vars, filesystem | Non-determinism or path/encoding drift |

**Lock dependencies by hash/actual content**, not version string alone. An artifact repository entry or image tag can be overwritten if immutability is not enforced. Record provenance so when hashes diverge you can identify which input changed. Clean builds must pull from the exact same commit and verified dependency cache/content.

Specifically in AspectJ, `ajc` requires passing all sources or bytecode needing weaving. Never assume it discovers every affected source automatically. Avoid passing the **output directory back into `-inpath`** on subsequent builds, as that turns already-woven classes into unintended inputs or introduces duplicate types.

### 4.1. Weaving Mode Determines Where to Measure

- **Compile-time weaving (CTW):** compiler takes Java/aspect sources and emits woven classes. Compare the class output directory right after building.
- **Post-compile/binary weaving:** weaver takes unwoven classes/JARs via inputs such as `-inpath` plus binary/source aspects. Fingerprint **before** and **after** weaving, verifying already-woven classes are not accidentally woven again.
- **Load-time weaving (LTW):** classes transform when class loaders load them into the JVM. Disk artifacts may stay unwoven, so on-disk file hashes do not reflect real weaving outcomes. Record agent/loader configs, runtime weaving events, and behavioral tests; if byte comparisons are needed, use a reliable mechanism provided by your tool to dump post-transform bytecode.

Do not mix CTW and LTW or repeatedly weave the same classes unless explicitly designed. An engine's *reweavable* feature does not replace input control and preventing unintended double-weaving.

## 5. A Minimal, Observable AspectJ Example

Use JDK 17 or newer, an `ajc` supporting Java 17, and matching `aspectjrt.jar`. The example intentionally includes a single method requiring advice so the join point list is easy to inspect.

**File `src/demo/Main.java`:**

```java
package demo;

public class Main {
    public static void main(String[] args) {
        Calculator calculator = new Calculator();
        int result = calculator.add(2, 3);
        System.out.println("result=" + result);
    }
}

class Calculator {
    int add(int a, int b) {
        return a + b;
    }
}
```

**File `src/demo/AuditAspect.aj`:**

```aspectj
package demo;

public aspect AuditAspect {
    before(int a, int b):
        execution(int demo.Calculator.add(int, int))
        && args(a, b) {
        System.out.println("audit add(" + a + "," + b + ")");
    }
}
```

The `execution` pointcut selects execution of `Calculator.add`. `args(a,b)` binds both arguments, allowing tests to confirm advice runs once when calling `add(2,3)`. No dynamic conditions depend on wall-clock time or external data sources.

**Source layout:**

```text
project/
├── src/demo/Main.java
├── src/demo/AuditAspect.aj
└── lib/aspectjrt.jar
```

### 5.1. Two Clean Builds with Identical Configuration

Run inside `project` on Windows PowerShell (using two initially empty output directories, e.g., from a fresh checkout). `-17` sets Java 17 source/target compliance; `-encoding UTF-8` pins source decoding; `-showWeaveInfo` prints locations where advice is woven.

```powershell
ajc -version
java -version

ajc -17 -encoding UTF-8 -g:lines,vars,source -showWeaveInfo -classpath "lib/aspectjrt.jar" -d build-A src/demo/Main.java src/demo/AuditAspect.aj
ajc -17 -encoding UTF-8 -g:lines,vars,source -showWeaveInfo -classpath "lib/aspectjrt.jar" -d build-B src/demo/Main.java src/demo/AuditAspect.aj

java -cp "build-A;lib/aspectjrt.jar" demo.Main
java -cp "build-B;lib/aspectjrt.jar" demo.Main
```

On Unix shells, change classpath delimiters from `;` to `:`. Ensure beforehand that `build-A` and `build-B` **contain no leftover classes/resources**; if re-running, use two brand-new output directories or a verified clean workspace. Never pass `build-A` or `build-B` to `-inpath`.

**Expected stdout from each run of `demo.Main`:**

```text
audit add(2,3)
result=5
```

`ajc -showWeaveInfo` output varies by version, paths, and diagnostic formatting; it serves to verify weave locations and should not be assumed byte-for-byte stable. Preserve both stdout/stderr and compiler exit status in CI. A warning does not necessarily fail a build; CI policy should specify which warning categories are fatal.

### 5.2. Verifying Sources and Artifacts

Immediately after each build:

1. Verify compiler exit status = 0; if a build fails, **do not** compare partial outputs.
2. Count and list all `.class` files using paths **relative** to `build-A`/`build-B`, sorted deterministically.
3. Compute SHA-256 for every `.class` file; a file present on one side and absent on the other is a diff.
4. Compare normalized weaving logs (paths normalized); inspect which advice was woven onto which methods.
5. Run behavioral tests on both outputs and compare outputs/counts/exceptions against the approved oracle.

If all classes share identical hashes yet JARs differ, inspect resources, manifests, and archive metadata separately.

## 6. Java 17 Tool for Exact Post-Weaving Class-Tree Comparison

The following is a **standalone Java 17 program**, independent of AspectJ, that compares entire `.class` trees by **relative path and SHA-256**. Unlike comparing file sizes or timestamps, it detects both added/removed classes and single-byte changes. Save as **`ClassTreeDiff.java`** inside `project`.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Stream;

public class ClassTreeDiff {
    private static Map<String, String> inventory(Path root)
            throws Exception {
        Map<String, String> hashes = new TreeMap<>();

        try (Stream<Path> paths = Files.walk(root)) {
            for (Path file : paths
                    .filter(Files::isRegularFile)
                    .filter(p -> p.toString().endsWith(".class"))
                    .toList()) {
                String relative = root.relativize(file)
                        .toString().replace('\\', '/');
                byte[] bytes = Files.readAllBytes(file);
                byte[] digest = MessageDigest.getInstance("SHA-256")
                        .digest(bytes);
                hashes.put(relative, HexFormat.of().formatHex(digest));
            }
        }
        return hashes;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println("Usage: java ClassTreeDiff <left> <right>");
            System.exit(2);
        }

        Map<String, String> left = inventory(Path.of(args[0]));
        Map<String, String> right = inventory(Path.of(args[1]));

        Set<String> paths = new TreeSet<>(left.keySet());
        paths.addAll(right.keySet());

        int changed = 0;
        for (String path : paths) {
            if (!Objects.equals(left.get(path), right.get(path))) {
                String kind = !left.containsKey(path) ? "ADDED"
                        : !right.containsKey(path) ? "REMOVED"
                        : "CHANGED";
                System.out.println(kind + " " + path);
                changed++;
            }
        }

        if (changed > 0) {
            System.out.println("FAIL: differing class files=" + changed);
            System.exit(1);
        }

        System.out.println("PASS: .class trees byte-identical");
    }
}
```

Run:

```powershell
javac ClassTreeDiff.java
java ClassTreeDiff build-A build-B
```

If both trees contain identical class sets and byte-identical contents, exact stdout is:

```text
PASS: .class trees byte-identical
```

If differences exist, the program prints `ADDED`, `REMOVED`, or `CHANGED` with each class path, reports the total count, and exits with **exit code 1**. Missing arguments exit with **2**. CI should treat non-zero exit codes as failures.

**Technical limitations:** this program checks only `.class` files, not resources, native libraries, or JAR packaging; it cannot tell whether differing bytes belong to advice logic, debug attributes, or compiler metadata. Pass only **trusted**, equivalent, cleanly generated output paths; for huge artifacts, switch to streaming reads to reduce memory usage while keeping the same hashing logic.

## 7. Semantic Weaving Comparison, Not Just Hashes

To catch a pointcut silently widening its scope, generate a **weaving inventory** from the same build. In AspectJ, `-showWeaveInfo` emits weaving information, though raw log lines can vary with absolute paths, source positions, compiler versions, or message ordering. Good workflow:

1. Capture full diagnostics from each `ajc` run, including warnings/errors and weave info.
2. Normalize **only non-semantic parts** such as workspace path prefixes and path separators. Preserve aspect names, advice kinds, pointcut/method signatures, class names, join point locations, and warning messages.
3. Parse into structured records if your compiler version's log format allows. Conceptual record example: `aspect=demo.AuditAspect | advice=before | kind=execution | target=demo.Calculator.add(int,int)`.
4. Sort deterministically while preserving multiplicities if multiple distinct shadows exist; avoid collapsing into a set that accidentally drops meaningful duplicate records.
5. Store the reviewed manifest as a **baseline**. Diff current branch records against baseline: **added**, **removed**, **changed**. Every change needs an explicit reason.
6. If log formatting changes on a compiler upgrade, update the parser alongside tests; never use overly permissive regexes that drop key fields.

**Note:** the record above is a *suggested inventory format*, not verbatim fixed output from `ajc`. Some weavers do not expose a complete list of join points/guards; combine bytecode inspection and behavioral tests there. `-showWeaveInfo` is insufficient proof for dynamic runtime predicates such as `if(...)` or `cflow(...)`.

### 7.1. Baselines for Intentional Changes

Suppose a pull request widens a pointcut from:

```aspectj
execution(int demo.Calculator.add(int, int))
```

to a broader expression:

```aspectj
execution(int demo.Calculator.*(int, int))
```

If `subtract(int,int)` also exists, the manifest gains a new target. That may be intentional or a bug. CI should surface the diff alongside PR changes so reviewers decide. **Never auto-accept a new baseline just to turn the pipeline green**; update the baseline only alongside reviewed semantic changes.

For around advice, tests must verify `proceed` call counts, skipped targets, return values, and exception paths. A manifest stating advice *may* weave at a join point does not guarantee it executes if dynamic conditions remain.

## 8. Inspecting Post-Weaving Bytecode When Hashes Differ

When `ClassTreeDiff` reports `CHANGED demo/Calculator.class`:

1. Confirm input classes/sources matched before weaving.
2. Compare `ajc` versions, JDKs, compiler flags, and aspect bytecode.
3. Disassemble both classes to inspect method bodies and helpers:

```powershell
javap -classpath build-A -c -p -l demo.Calculator > calculator-A.txt
javap -classpath build-B -c -p -l demo.Calculator > calculator-B.txt
```

4. Check whether differences sit in advice calls, control-flow branches, types/metadata, or only line tables and local variables.
5. Compare weaving inventories and run behavioral tests; if `proceed` wrapping or precedence shifted, add behavioral tests beyond hashing.

`javap -c -p -l` is a diagnostic tool, **not** a guaranteed bytecode canonicalizer. Disassembly formatting, constant-pool indices, or debug mappings can vary. Blindly stripping all metadata lines before diffing can hide real bugs. For production-grade classfile diffing, use a version-controlled bytecode AST parser that classifies differing sections cleanly.

### 8.1. What Else to Track Beyond Class Hashes?

- Count of woven classes and advised join point shadows.
- Added, removed, or differently applied aspects/advice.
- Sharp increases in class/method size, new helpers, or synthetic members.
- Warnings about unmatched join points, unapplied advice, classpath issues, and type resolution.
- Exception paths, `around`/`proceed`, and actual advice invocation counts.
- Class loaders, load order, and agent setup when weaving occurs at load time.

Never automatically label every class-size increase as a regression; inspect whether newly emitted code matches requirements.

## 9. Designing a CI Pipeline to Detect Weaving Drift

A pipeline can consist of six stages:

```text
Checkout pinned commit
          |
Verify toolchain/dependency locks + hashes
          |
Clean build + weave (archive logs)
          |
Generate class manifest + hashes / package artifact
          |
Diff woven targets + run AOP tests
          |
Diff against approved baseline and decide pass/fail
```

Recommended practices:

1. **Preflight:** verify commit, JDK, `ajc`, runtime, classpath, and config; fail if dependencies are missing or duplicate types exist. Ensure outputs start empty.
2. **Repeated clean rebuilds:** run **two independent clean builds** with identical locks and environment; compare `.class` hashes to catch non-determinism. For high assurance, repeat on a separate runner with documented environment specs and analyze OS diffs.
3. **Artifact diff against baseline:** compare class sets, hashes, and weaving inventories against the reviewed baseline commit; never confuse "two current builds match each other" with "unchanged from baseline."
4. **Weaving contract tests:** test advice matching/non-matching, exact counts, ordering, data flow, `return`, `throw`, dynamic true/false conditions, overloaded methods, and inheritance.
5. **Packaging:** inspect release contents; normalize timestamps/entry order/MANIFEST if **reproducible JAR bytes** are needed; compare individual classes if JAR hashes differ.
6. **Change approval:** attach reports of added/removed/changed joins, differing hashes, and rationale; update baselines only after semantic review.

Illustrative policy:

| Check | Result | Decision |
| --- | --- | --- |
| Two clean builds, identical inputs, differing class hashes | Build not byte-reproducible | Fail reproducibility step, locate non-determinism source |
| New build differs from baseline with unintended join points | Dangerous weaving drift | Fail, fix pointcut/scope |
| Hashes differ yet weaving inventory identical | Inspect bytecode/metadata | Review toolchain/debug/logic changes |
| Manifest changed intentionally, tests pass, baseline reviewed | Controlled change | Allowed to update baseline |
| Weaving inventory identical yet advice-order tests fail | Broken behavior | Fail; inventory alone omits semantic ordering |
| All class hashes match, yet LTW agent config changed | Runtime may differ | Must verify config and run LTW tests |

**Distinguish two essential checks:** reproducibility compares **A vs. B from the same commit**, whereas regression detection compares **the new commit against an approved baseline**. An intentional pointcut edit makes artifacts differ from the baseline while remaining cleanly reproducible across A and B.

## 10. Mutation Experiments to Prove Your Detection Works

To verify the pipeline does not falsely PASS due to testing stale classes or broken log parsers, deliberately test fault scenarios on an isolated branch:

**Case 1 — unchanged inputs:** two clean output directories with identical sources/aspects/toolchain. Expect identical stdout and identical class hashes for deterministic builds.

**Case 2 — edit advice body:** change `System.out.println("audit add(" + a + "," + b + ")");` to a different message. Expect class hashes to change and stdout tests to fail; if not, check whether builds are running stale artifacts.

**Case 3 — break pointcut so it no longer matches:** rename `add` in the pointcut to a nonexistent signature. Expect zero `audit add(2,3)` lines at runtime and the old record gone from the weaving inventory. The compiler may emit an appropriate warning depending on flags/version.

**Case 4 — widen pointcut:** add a method to the target type or broaden a wildcard. Expect the manifest to report the new join point if the method lies in weaving scope.

**Case 5 — dirty build inputs:** mix previously woven classes into `-inpath` or output. Expect preflight to catch invalid input provenance; never update baselines from a contaminated drift report.

**Case 6 — packaging-only change:** change JAR timestamps or entry order while keeping class bytes identical. Expect JAR hash to differ while class hashes remain identical; fix archive normalization rather than aspects.

**Case 7 — load-time weaving:** keep sources/JAR identical while altering includes/excludes or agent/class loader config. Expect runtime weaving events/tests to reflect the change; comparing on-disk classes alone is insufficient.

These fault cases evaluate the *detection power* of quality gates—never merge test mutations into release branches.

## 11. Frequently Overlooked Sources of Non-Determinism

### 11.1. Timestamps, Paths, and Environment

Timestamps and ZIP entry ordering alter JAR hashes; absolute source paths and debug metadata sometimes alter `.class` files when built in different directories. Locales/charsets or timezones can also affect build scripts that generate code or metadata. Pin required locales/encodings, and verify **empirically** rather than assuming which fields a compiler embeds.

### 11.2. Input Ordering and Duplicate Classes

Classpaths containing duplicate class names or non-deterministic dependency resolution easily produce varying outputs. Fix classpath order and source lists, verify dependency hashes, and forbid wildcards fetching "latest versions" in reproducible builds. With `-aspectpath`, use binary aspects compatible with your compiler version and matching runtime classpaths.

### 11.3. Incremental Builds vs. Clean Builds

Incremental builds may reuse stale classes, miss dependency changes, or retain deleted-source artifacts. Use **clean builds** as the reproducibility oracle; then separately verify incremental builds produce equivalent artifacts for the same commit. If they diverge, investigate build caches, dependency graphs, and invalidation correctness before trusting incremental outputs.

### 11.4. Advice Ordering and Runtime Conditions

Two builds with identical pointcut targets can still differ in precedence or argument binding. Target lists do not capture full **semantics**. `if(...)`, `cflow(...)`, and runtime type checks require true/false, nested-call, and multithreaded test cases as needed. For `around`, verify single vs. multiple `proceed` calls, modified arguments, exceptions, and return values.

### 11.5. Identical Outputs Do Not Prove Correctness

If two clean builds share the exact same bug byte-for-byte, reproducibility still PASSES. Combine functional tests, configuration checks, precedence policies, and join point baselines to ensure **correctness**. Never conflate "reproducible" with "verified correct."

## 12. Collecting Provenance and Release Evidence

A build record should include:

```text
build_id: release-2026-example
source_commit: <exact-commit-sha>
java_runtime: <vendor + version>
aspect_compiler: <ajc version>
aspect_runtime: <artifact version + sha256>
compiler_options: <-17, encoding, debug, weave flags>
compile_classpath: <ordered coordinates + content hashes>
binary_inpath: <ordered input paths + hashes, if any>
aspectpath: <ordered artifact hashes, if any>
weaver_config: <hash and content identity>
weaving_mode: <compile-time | binary | load-time>
output_class_manifest: <stable paths + sha256>
weaving_inventory: <normalized record set>
behavior_test_result: <suite, results, environment>
archive_metadata_policy: <timestamp/order/manifest rules>
```

This is an **illustrative template**, not a standard file auto-generated by AspectJ. Actual values must come from the build pipeline; angle brackets mark fields to populate during implementation. Never put secret internal paths, registry tokens, or sensitive credentials into public logs.

If artifacts are signed or published to a registry, link the manifest and verification results to the artifact digest. Signatures/provenance ensure traceability and distribution integrity; they **do not replace** confirming pointcuts and advice match intent.

## 13. Common Mistakes

- **"Same commit guarantees reproducibility."** Not enough: toolchains, dependencies, flags, weaving modes, classpaths, and environments can vary.
- **"Different JAR hashes mean aspects wove differently."** Not necessarily: could be timestamps, entry order, or resources.
- **"Identical class hashes mean LTW did not change."** False: load-time weaving and runtime configs can change while on-disk bytes remain unchanged.
- **"Identical weaving logs mean runtime always matches."** No: dynamic pointcuts, precedence, and runtime data still require testing.
- **"Comparing class file sizes suffices."** No: differing bytes with identical sizes occur; use per-path SHA-256.
- **"Comparing two current builds catches regressions."** No: you must compare against an approved baseline.
- **"We can strip all log diffs to reduce noise."** Dangerous: can hide added/dropped advice targets or new warnings.
- **"Incremental builds always match clean builds."** Must be tested and cache invalidation verified.
- **"`-inpath` can include previous woven outputs for convenience."** Risks duplicate inputs and unclear provenance; avoid without explicit reweaving design.
- **"Just update the golden file whenever CI turns red."** Semantic changes require review and tests before updating baselines.

## 14. Practical Project Checklist

1. **Lock inputs:** source revision, aspects, JDK, compiler/weaver versions, dependency hashes, flags, classpath order, includes/excludes.
2. **Select weaving mode:** CTW, binary, or LTW; identify where post-weave bytecode resides for comparison.
3. **Run at least two clean builds:** isolated outputs, exit code 0; compare class inventories and SHA-256 hashes.
4. **If packaging:** verify archive metadata and stabilize timestamps/order; separate JAR drift from class drift.
5. **Collect join point evidence:** `-showWeaveInfo` or equivalent, normalize only harmless fields, and diff against golden baseline.
6. **Run behavioral tests:** advice counts, precedence, dynamic true/false, `around`/`proceed`, returns/exceptions, exact targets.
7. **Investigate diffs systematically:** hashes → bytecode structure → woven targets → runtime behavior; verify sources and tooling first.
8. **CI gates:** fail on non-reproducibility, unintended target drift, or behavioral failures; approve baseline updates only after review.
9. **Attach provenance:** archive manifests, logs, toolchain identity, and artifact digests for traceability.
10. **Periodically test intentional mutations:** verify detection actually catches added and dropped join points.

**Conclusion:** a trustworthy AOP build requires **locked inputs**, **clean build environments**, **bytecode fingerprints**, **woven join point evidence**, and **behavioral tests**. Byte-for-byte comparison catches non-determinism; weaving inventories and tests catch semantic changes. Only by separating these two dimensions can you tell whether a difference is dangerous drift, an intentional change, or pure packaging noise.

## References

- Eclipse AspectJ Development Guide — `ajc`, `-inpath`, `-aspectpath`, `-showWeaveInfo`, `-argfile`, `-17`, `-encoding`, and `-d`: https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html
- Eclipse AspectJ Programming Guide — pointcuts, advice, weaving, and join point semantics: https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html
- AspectJ Load-Time Weaving documentation: https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html
- Reproducible Builds — overview of non-determinism sources, build paths, timestamps, and archive normalization: https://reproducible-builds.org/docs/
