# Migrating Off JDK 22 to a Supported JDK, Replacing Preview APIs with Finalized Versions Where Available

## 1. The Destination of an Upgrade

Upgrading an application running on JDK 22 requires solving two things at once:

- Moving the application to a JDK distribution that still receives updates under the chosen support policy.
- Replacing preview feature/API usages with finalized forms where the target baseline provides them.

Changing `JAVA_HOME` alone updates only one piece of the environment. Source code, libraries, compiler, test JVM, packaged runtime, and launch commands must all align.

In the Practice and Migration chapter of the Java 22 module, this lesson picks **JDK 25 as the illustrative target baseline**. It already contains many finalized APIs that let you retain useful ideas learned in Java 22. API statuses in this lesson are checked against **Java 25** and should not be extrapolated to every subsequent JDK.

After this lesson, learners can:

1. Identify a “supported JDK” by distributor and update channel.
2. Inventory preview features, dependencies, and settings that need attention.
3. Distinguish features that became permanent, were withdrawn, or remain unfinalized on the target baseline.
4. Migrate source code to target APIs and recompile artifacts.
5. Verify behavior, roll out safely, and prepare a compatible rollback plan.

This lesson presents implementation code using only permanent features; old preview API names appear solely to spot code needing migration.

## 2. Selecting a Supported JDK

### 2.1. Support Depends on Distribution and Update Policy

Per Oracle's roadmap, Java 22 was a non-LTS release superseded by later feature releases; Java 25 is an LTS release. Commercial support dates in that roadmap apply to Oracle JDK and the audiences defined there. Do not treat them as blanket guarantees for every OpenJDK distribution. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html).

When selecting a target JDK for a project, record:

| Detail | Example Decision Required |
|---|---|
| Distributor | Distribution selected and maintained by the organization |
| Feature release | Java 25 in this lesson's scenario |
| Update build | Specific verified patch/update build |
| Platform | Operating system, CPU architecture, and container environment |
| Update source | Package repository, base image, or release channel chosen |
| Support policy | Update cadence and support window aligned with product lifecycle |

The fact that a JDK archive is still downloadable does not prove it still receives required updates. Similarly, an “LTS” label does not replace confirming the distribution's update channel.

This lesson uses JDK 25 to illustrate a stable migration path. When applying this later, re-check the distributor's roadmap at deployment time.

### 2.2. Why Is Java 25 the Illustrative Target Here?

Java 25 includes the permanent Scoped Values API, alongside Stream Gatherers and the Class-File API finalized in Java 24. Language features such as flexible constructor bodies and compact source files are also permanent in Java 25. Consequently, a team can preserve many valuable Java 22 concepts while removing corresponding preview dependencies.

If your organization selects a different supported release, rebuild the comparison table for that release. For instance, choosing Java 21 entails a different feature baseline: features finalized in Java 22 do not become permanent in Java 21.

## 3. Inventorying Before Changing Code

### 3.1. Capturing Current Configuration

Before upgrading a real application, collect a reproducible snapshot:

| Category | What You Need to Know |
|---|---|
| Source | Language features and preview APIs currently in use |
| Build | Compiler JDK, target release, plugins, and annotation processors |
| Tests | Actual JVMs running unit tests, integration tests, and custom tasks |
| Dependencies | Resolved versions, including transitive dependencies |
| Launch | JVM flags in scripts, services, containers, and IDEs |
| Artifacts | Released JARs, images, runtime images, or installers |
| Behavior | Business outputs, latency, memory, startup time, and existing warnings |

An upgrade plan manifest might read:

```text
Current state
  source uses preview ScopedValue and preview Stream Gatherers
  release compiler/runtime: JDK 22
  launch command contains --enable-preview

Target
  release compiler/runtime: JDK 25 from chosen distribution
  product release target: 25
  uses permanent ScopedValue and Gatherers
  no preview dependencies remain in this example's product
```

Do not claim “preview removed” just because the flag no longer appears in one build file. Flags can still come from profiles, environment variables, IDE configs, or separate test tasks.

### 3.2. Searching Both Old Names and JVM Selection Points

Artifacts to search in the project include:

- `--enable-preview` in compile, test, and launch configs.
- `ScopedValue`, `Gatherer`, `Gatherers`, `java.lang.classfile`.
- `StructuredTaskScope` and module `jdk.incubator.vector`.
- String Templates and any classes/processors built for that feature.
- `JAVA_HOME`, toolchains, `maven.compiler.release`, or `options.release`.
- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `JDK_JAVAC_OPTIONS`, and build tool JVM settings.
- Agents, mocking libraries, coverage tools, generated code, and bytecode-manipulation tools.

Pair each inventory item with an owner and a verification criterion. For example, “coverage agent must recognize Java 25 class files” is more actionable than “update libraries”.

## 4. Classifying Features Seen in Java 22

The table below targets **Java 25**. Rows without a permanent counterpart help decide how to remove dependencies; this lesson does not guide continued deployment of old experimental APIs.

| Java 22 Item | Status on Java 25 Baseline | Migration Path |
|---|---|---|
| Scoped Values preview | Permanent since Java 25 | Update to permanent API signatures and recompile |
| Stream Gatherers preview | Permanent since Java 24 | Use permanent API and verify pipeline behavior |
| Class-File API preview | Permanent since Java 24 | Align with new API; verify bytecode parse/transform/generate |
| Statements before `super(...)` preview | Flexible Constructor Bodies permanent since Java 25 | Follow finalized constructor rules |
| Implicitly declared classes & instance main preview | Compact source files & instance main permanent since Java 25 | Review source form, main signature, and I/O API |
| String Templates preview | Withdrawn; no permanent version in Java 25 | Choose string formatting or domain-specific APIs per need |
| Structured Concurrency preview | Still preview in Java 25 | Do not assume it stabilized alongside ScopedValue |
| Vector API incubator | Still incubator in Java 25 | Re-evaluate need; do not treat as a stable standard API |
| Foreign Function & Memory API | Permanent since Java 22 | Keep applicable patterns/APIs; verify native integration on new baseline |
| Unnamed variables and patterns | Permanent since Java 22 | Continue using without preview for this feature |

Verification sources: [ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html), [Gatherers](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html), [ClassFile](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html), [language changes by release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html), [Java 25 StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [Java 25 Vector module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/module-summary.html), [Foreign Function & Memory API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/package-summary.html).

This table leads to three distinct decisions:

1. **Finalized version exists:** migrate code and verify against the target API.
2. **Withdrawn:** redesign to fit the actual requirement.
3. **Not yet permanent on target:** substitute a permanent API where sufficient, or isolate the experimental part as an explicit exception.

A product aiming to eliminate all preview/incubator usage must address the third category as well. Switching to JDK 25 alone does not finish that goal.

## 5. Distinguishing Re-Running Artifacts from Recompiling Source

### 5.1. Non-Preview Artifacts Can Be Trial-Run on the New Runtime

For artifacts free of preview dependencies, trial-running on the target JDK helps surface dependency bugs, JVM option changes, and behavior shifts early. Oracle's migration guide recommends combining test runs, library updates, compilation, and dependency analysis. [Preparing for Migration](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html).

Still, starting up cleanly does not verify lazily loaded paths, native connections, background jobs, or production-only feature paths.

### 5.2. Preview-Dependent Class Files Require Different Handling

Class files marked preview-dependent are bound to their exact release. Enabling `--enable-preview` on a newer runtime does not allow loading preview class files from an earlier release. [Preview constraints in JVM Specification](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-1.html#jvms-1.5.1).

For example, a class file carrying a Java 22 preview marker cannot be turned into a permanent Java 25 class file merely by editing launch flags. You need source code or an updated dependency release to rebuild.

This applies equally to classes buried inside dependency JARs. One JAR can hold many classes with varied traits; the `main` class loading cleanly does not clear the whole artifact.

For team-owned source:

```text
Source using Java 22 preview
           |
           | migrate to target permanent API/language
           v
Source targeting Java 25
           |
           | rebuild with compatible dependencies
           v
Artifact verified on Java 25 runtime
```

For external libraries, obtain a release supporting the target baseline or replace the dependency; never patch class file version bytes to bypass checks.

## 6. Migrating Scoped Values and Stream Gatherers

### 6.1. ScopedValue: Comparing API Signatures

When old preview code contains calls on the left, migrate to the target form on the right:

| Legacy Trace to Migrate | Finalized API Form |
|---|---|
| `ScopedValue.runWhere(key, value, task)` | `ScopedValue.where(key, value).run(task)` |
| `ScopedValue.callWhere(key, value, () -> work())` | `ScopedValue.where(key, value).call(() -> work())` |
| `ScopedValue.getWhere(key, value, supplier)` | `ScopedValue.where(key, value).call(supplier::get)` |
| `carrier.get(supplier)` | `carrier.call(supplier::get)` |
| `carrier.call(callable)` with `Callable` variable | `carrier.call(callable::call)` |

Names in the left column serve purely to spot code needing modernization. Target signatures are specified in [Java 25 Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html).

`call` now accepts `ScopedValue.CallableOp<T, X>`, expressing both result and exception types. For a `Callable` variable, a method reference adapts the call while preserving the referenced method's exception contract. [CallableOp](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html).

Do not blindly replace every method named `get`. `key.get()` reads the active binding; `carrier.get(key)` remains a permanent API to inspect a carrier's mapping. Both differ from old preview overloads taking a supplier.

After updating syntax, re-verify:

- Where the binding begins and whether it covers the real work.
- Whether the context is safe to share as immutable data.
- Whether nested scopes and exception paths honor the contract.
- Whether callbacks or executors escape the original scope.

Finalized `ScopedValue` does not cause ordinary executors to inherit the submitter's bindings automatically. When execution crosses threads via an executor, design explicit data/context handoff.

### 6.2. Gatherers: Preserving the Pipeline Contract

With Gatherers, do not stop once imports compile and preview flags are gone. Verify edge-case outputs and pipeline execution modes:

| Pipeline Type | Behavior to Verify |
|---|---|
| Windowing | Ordering, window size, and trailing partial windows |
| Stateful pipelines | Fresh state per execution; no stale state reused |
| Short-circuiting | How far input is consumed and which side effects ran |
| Parallel execution | Use only when both gatherer and business logic allow it |
| Concurrent processing | Concurrency bounds, errors, cancellation, and resources |

The example below uses `windowFixed`, finalized since Java 24. The API allows the final window to hold fewer elements than the requested size. [Gatherers.windowFixed](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html#windowFixed(int)).

### 6.3. Complete Example After Migration

`MigrationDemo.java` combines finalized `ScopedValue` and `Gatherers` on Java 25:

~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class MigrationDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static List<List<String>> createBatches() {
        return Stream.of("book", "pen", "bag")
                .map(item -> REQUEST_ID.get() + ":" + item)
                .gather(Gatherers.windowFixed(2))
                .toList();
    }

    public static void main(String[] args) {
        List<List<String>> batches =
                ScopedValue.where(REQUEST_ID, "req-101")
                        .call(MigrationDemo::createBatches);

        System.out.println(batches);
        System.out.println(
                "request-bound-after=" + REQUEST_ID.isBound());
    }
}
~~~

In a practice environment with JDK 25:

~~~shell
javac --release 25 -encoding UTF-8 -d out MigrationDemo.java
java -cp out MigrationDemo
~~~

Expected output:

~~~text
[[req-101:book, req-101:pen], [req-101:bag]]
request-bound-after=false
~~~

The example needs no `--enable-preview`. The context key is private, the bound value is an immutable `String`, and pipeline execution runs synchronously inside the scope.

The printed output confirms two contracts to preserve during migration: every element carries the right request ID, and the binding disappears after the outer operation completes. In production code, add tests for failure paths and nested scopes whenever those occur in business flows.

## 7. Migrating Language Features to Permanent Forms

### 7.1. Flexible Constructor Bodies

In Java 25, constructors can perform allowed work before an explicit constructor invocation. Restrictions on accessing the object under construction still apply. [Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html).

Example `Product.java` normalizes and validates arguments before `super`:

~~~java
import java.util.Objects;

class NamedItem {
    private final String name;

    NamedItem(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }
}

public class Product extends NamedItem {
    Product(String name) {
        String normalized =
                Objects.requireNonNull(name, "name").strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Name must not be blank");
        }

        super(normalized);
    }

    public static void main(String[] args) {
        System.out.println(new Product("  Pen  ").name());
    }
}
~~~

Compile and run with JDK 25:

~~~shell
javac --release 25 -encoding UTF-8 -d out Product.java
java -cp out Product
~~~

Expected output:

~~~text
Pen
~~~

When migrating complex constructors, read the finalized rules and review initialization order, instance access, and exceptions before/after constructor invocations. Do not assume “statements before super are allowed” means every call on `this` is valid there.

### 7.2. Compact Source Files and Instance Main

If an exercise previously used preview implicitly declared classes, compare against Java 25 compact source files. A permanent `Hello.java` example is:

~~~java
void main() {
    IO.println("Ready on Java 25");
}
~~~

Run with JDK 25:

~~~shell
java Hello.java
~~~

On this baseline, `IO` belongs to `java.lang`; calling `IO.println(...)` is explicit and clear. Do not carry over implicit-import or I/O assumptions from earlier preview rounds into target code. [Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html).

An application that already has `public static void main(String[] args)` can keep that structure. Migrating off JDK 22 does not require rewriting every entry point into a compact source file.

## 8. Handling Withdrawn or Still-Unfinalized Features

### 8.1. String Templates: Migrate According to Purpose

Java 22's String Templates was withdrawn in Java 23 and has no permanent counterpart in Java 25. [Notes in Java Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html).

For simple text messages, select an appropriate standard API:

~~~java
String orderId = "ORD-101";
long total = 250_000L;

String message = "Order %s has total %d VND"
        .formatted(orderId, total);
~~~

`String.formatted` creates formatted strings. It does not automatically replicate the semantics of custom processors used in preview code. [String.formatted](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#formatted(java.lang.Object...)).

Choose the migration strategy by data domain:

| Original Need | Implementation Direction |
|---|---|
| Text messages | String concatenation, `formatted`, or an appropriate builder |
| SQL with user parameters | Keep parameters bound via prepared statements |
| JSON | Use a model-driven serializer |
| HTML | Use a context-aware template/encoding engine |
| Custom validating processor | Preserve validation behind an explicit API |

Example illustrating SQL parameterization, assuming a valid `Connection connection` and caller handling `SQLException`:

~~~java
try (var statement = connection.prepareStatement(
        "SELECT status FROM orders WHERE order_id = ?")) {
    statement.setString(1, orderId);

    try (var rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getString("status"));
        }
    }
}
~~~

What matters is keeping query structure separate from parameter values, rather than trying to imitate string interpolation syntax. [PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html).

### 8.2. Structured Concurrency and Vector API

In Java 25, Structured Concurrency remains preview and the Vector API remains incubator. They did not change status alongside `ScopedValue`.

If your migration plan mandates permanent APIs only:

- For concurrent tasks, evaluate `ExecutorService`, `Future`, and virtual threads where appropriate; explicitly design waiting, timeouts, cancellation, and error handling.
- For vector computations, evaluate standard Java implementations or project-approved libraries, then re-measure performance and numerical outputs.
- Isolate experimental parts from release paths requiring stability if no replacement meets the contract yet.

Do not treat a group of `submit/get` calls as equivalent to all guarantees of structured concurrency. Similarly, replacing vector operations with scalar loops must preserve numerical and performance requirements.

## 9. Items Not Solved Simply by Removing Preview

### 9.1. Class-File API and Bytecode Tooling

The Class-File API became permanent in Java 24 for parsing, transforming, and generating class files. [Java 25 ClassFile](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html).

Where legacy code used preview APIs, check each operation's signature. For compiler plugins, agents, coverage tools, or mocking frameworks, also verify that tool versions handle target class files and language features.

An application that never imports `java.lang.classfile` can still fail if an agent or bytecode library is incompatible. Inventory components loaded via agents and plugins too.

Do not rewrite a working bytecode library to the Class-File API solely “to use a new feature” unless that aligns with real upgrade goals.

### 9.2. FFM, Native Access, and Resource Lifetimes

The FFM API has been permanent since Java 22. When upgrading runtimes, still verify native libraries, ABIs, platforms, native access permissions, and `Arena`/`MemorySegment` lifetimes per application usage.

An Arena governs the lifetime of memory it allocates; the API being permanent does not remove resource-management responsibilities. [Foreign Function & Memory API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/package-summary.html).

Options like `--enable-native-access` serve dedicated purposes. Do not delete them simply because you are removing `--enable-preview`. Likewise, `--add-opens` may support a dependency; re-evaluate its necessity after updating libraries rather than removing flags wholesale. [java launcher options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).

### 9.3. JVM Options and Behavioral Changes

Review cumulative release changes across intermediate versions—here Java 23, 24, and 25. Watch for removed APIs/components, JVM options, security defaults, and locale data updates. [Removed Tools and Components](https://docs.oracle.com/en/java/javase/25/migrate/removed-tools-and-components.html).

Address the items your application actually touches. A raw list of every JDK change does not replace checking impact on your specific execution paths.

## 10. Step-by-Step Service Migration Process

### Step 1: Lock Scope and Capture Baseline Metrics

Record current artifacts, dependencies, configs, and behavior. Select key business scenarios with reproducible verification inputs.

Include failure cases, timeouts, cancellation, and resource cleanup in the baseline if the service relies on them. Performance comparisons should use matching load and environment conditions.

### Step 2: Prepare Toolchain and Dependencies for Target JDK

Select the JDK 25 build per organizational update policy. Confirm build tools, test engines, annotation processors, JDBC drivers, and agents support the target baseline.

Update dependencies based on verified compatibility. Keep unrelated feature work out of the upgrade scope so differences are easier to explain.

### Step 3: Migrate Each Preview Group

For each group:

1. Identify input, output, error, and lifecycle contracts.
2. Update code to target APIs/syntax.
3. Compile and verify corresponding behavior.
4. Record which experimental features have been removed from the product.

Use permanent APIs where finalized counterparts exist. Handle withdrawn or unfinalized items deliberately as in Section 8.

### Step 4: Rebuild with the Appropriate Release

For the product using permanent `ScopedValue` in this lesson, select Java 25 for that code:

~~~shell
javac --release 25 -encoding UTF-8 -d out MigrationDemo.java
~~~

`--release` constrains syntax, platform APIs, and output class format for the source being compiled. It does not transform existing dependencies. [javac documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html).

In real builds, align these levels:

| Component | Target for Illustrative Service |
|---|---|
| Compiler toolchain | JDK 25 from selected distribution |
| Product source release | `25` |
| Test JVM | Matching JDK 25 release |
| Integration test / custom job JVM | Explicitly defined; avoid implicitly falling back to JDK 22 |
| Runtime image / container / installer | Rebuilt for the target baseline |

If a shared library must still support older runtimes, separate its contract from services using Java 25 APIs. Never set a low release and directly call permanent APIs introduced in newer releases.

Rebuild all releasable product artifacts in a clean environment. Do not mix leftover class files from prior preview builds into new artifacts.

### Step 5: Remove Preview Flags After Removing Dependencies

Audit compiler settings, test JVMs, launch commands, IDEs, CI, services, and containers. Once no preview dependencies remain in the product, remove `--enable-preview` across those locations and verify builds and runs still pass.

A dependency still relying on preview can block this step. Update or resolve that dependency before marking completion.

### Step 6: Verify the Exact Deployable Artifact

Run verification suites against the packaged JAR/image on the actual runtime being shipped. If using `jlink` or `jpackage`, rebuild runtime images or installers per plan.

Check an observable runtime signal such as `java.version` and `java.home`. This catches cases where a terminal switched JDKs while a service still runs under a previously bundled runtime.

### Step 7: Deploy and Verify the Rollback Plan

Roll out initially to a constrained subset of environments per product procedure. Compare errors, latency, memory, and business results against acceptance criteria.

The rollback plan must specify a **compatible tuple of artifact, runtime, and configuration**. Never downgrade only the JVM to Java 22 while keeping artifacts compiled for Java 25.

Keep rollback strictly as a deployment safeguard; the operating goal after migration remains the selected, maintained JDK baseline.

## 11. Analysis Tools to Support Decisions

For an ordinary application JAR, run tools from the target JDK:

~~~shell
jdeps --jdk-internals app.jar
jdeprscan --release 25 --for-removal app.jar
~~~

These are minimal examples; in projects with dependencies, supply complete classpath/module path flags as required by the tools.

| Tool | What It Helps With | Limits to Remember |
|---|---|---|
| `jdeps` | Inspect class/package dependencies, flag internal JDK API usage | Does not verify all runtime behavior or reflective calls |
| `jdeprscan` | Find deprecated Java SE APIs, optionally filtering for removal | Does not comprehensively report third-party deprecations |
| Target JDK compiler | Catch source, signature, and API errors in chosen compile environment | Does not validate business logic changes or transitive JARs |
| Tests on release artifact | Observe verified live execution paths | Confidence depends on test coverage and environment |

Sources: [jdeps](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html), [jdeprscan](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html).

Fewer compiler warnings do not prove business behavior stayed intact. Conversely, a dependency-loading failure can strike before new application code runs. Record class, module, and root cause when diagnosing.

## 12. Acceptance Criteria

A migration from JDK 22 to the lesson's target baseline should provide matching evidence:

| Criterion | Expected Evidence |
|---|---|
| Target JDK has suitable update policy | Distributor, version, and update channel documented |
| Build tooling aligned | Logs show actual compiler/toolchain |
| Source migrated | Preview usages have explicit plans and concrete edits |
| Feature statuses not conflated | Comparison table verified against target baseline |
| Artifact free of preview per goal | Builds and launches without preview flags; relevant dependencies checked |
| Correctness preserved | Business outputs and critical failure scenarios pass |
| Context/resources properly managed | Scopes, exceptions, timeouts, cancellation, and cleanup verified where used |
| Dependencies and agents compatible | Both packaging and lazily loaded paths reviewed |
| Performance evaluated | Metrics and acceptance thresholds have explicit comparison conditions |
| Deployment runtime correct | Actual JAR/image runs on chosen baseline |
| Rollback feasible | Artifact, runtime, and config in rollback bundle are compatible |

A completion note should be concrete, such as: “Service built and verified on JDK 25 from the chosen distribution; ScopedValue and Gatherers use permanent APIs; String Templates replaced per use case; release artifact has no remaining preview dependencies.” Avoid writing merely “upgraded Java”, which reveals nothing about which constraints were actually resolved.
