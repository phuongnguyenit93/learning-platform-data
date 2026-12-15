# Replacing Deprecated or For-Removal APIs with Supported Alternatives

When upgrading an application to **Java 27**, a successful compilation does not mean every API the program uses is suitable for continued maintenance. One API may still exist while marked `@Deprecated`; another may be marked **forRemoval**; and a removed API cannot be referenced in Java 27 source code at all.

This lesson belongs to the **Java 27 Upgrade and Compatibility** chapter, in the **Java 27 and Related Knowledge** module. The goal is to establish an **identify → classify → replace → verify** workflow for APIs needing migration, choosing options **currently supported by Java SE 27**. Legacy snippets appear only to illustrate **what must be eliminated**, not as recommendations for new usage. Never assume a removed API always has a one-to-one equivalent replacement.

Pay particular attention to actual milestones:

- **JDK 24:** Security Manager was permanently disabled under JEP 486. It still appears as an API marked for removal in Java 27, but it no longer acts as an in-process Java sandbox.
- **JDK 26:** `Thread.stop()` and the Applet API were **removed**, not merely left as deprecation warnings. Java 27 cannot use these APIs as before.
- **JDK 27:** certain APIs in `java.lang.reflect.Modifier` and `com.sun.source.util.SourcePositions`/`DocSourcePositions` are newly deprecated; official migration targets are `AccessFlag` and the new overloads that do not require `CompilationUnitTree`.
- APIs such as `Class.newInstance()`, `URL` constructors, `Locale` constructors, and `Object.finalize()` must each be evaluated according to their individual status.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `@Deprecated`, `@Deprecated(forRemoval = true)`, and removed APIs.
2. Consult Java SE 27's official **Deprecated API** and **Removed APIs** documentation to verify status rather than relying on outdated lists.
3. Detect deprecated API usage with `javac -Xlint`, `jdeprscan`, and internal dependencies with `jdeps`.
4. Choose the right remediation timing: prioritize compile/runtime blockers, APIs marked for removal, then standard deprecated APIs carrying risk.
5. Replace `Class.newInstance()` with reflective instantiation via `Constructor.newInstance()` and proper exception handling.
6. Replace the removed forced thread-stopping pattern with **cooperative cancellation** and task lifecycle management.
7. Replace `finalize()` with explicit ownership, `AutoCloseable`, and `try`-with-resources.
8. Stop looking for a "new SecurityManager sandbox" in Java; replace it with architectural and OS-level controls.
9. Use `VarHandle` or FFM when migrating eligible operations off `sun.misc.Unsafe`, without assuming strict one-to-one equivalence.
10. Replace `URL` constructors with `URI` and `toURL()` only when `URL` is strictly required.
11. Replace form encoding and `Locale`/date-time construction with APIs specifying explicit charset/locale/time zone.
12. Use `ProcessBuilder` with separate argument elements instead of `Runtime.exec(String)`.
13. Understand specific JDK 27 changes in `Modifier`/`AccessFlag` and compiler-tree APIs.
14. Evaluate source, bytecode, behavioral, serialization, third-party library, and deployment compatibility.
15. Plan a migration backed by tests, runtime observation, rollback, and without indefinite warning suppression.

## 2. Three API States You Must Distinguish

### 2.1. Deprecated, Yet Still Usable

A member annotated `@Deprecated` typically remains in the API and compiles, but the API authors advise against continued use. Reasons include misleading design, safer alternatives, or behavior that is no longer appropriate.

~~~java
@Deprecated(since = "27")
public void oldOperation() {
    // Only illustrates how a library marks deprecation.
}
~~~

This annotation by itself **does not delete the method**, nor does it guarantee removal in the next release. `since` records when deprecation began, not a scheduled deletion date.

### 2.2. Deprecated for Removal

~~~java
@Deprecated(since = "27", forRemoval = true)
public void obsoleteOperation() {
    // Annotation example, not a specific JDK API.
}
~~~

`forRemoval = true` signals intent for future removal and warrants higher migration priority. However, it is **not a guaranteed removal schedule for a specific release**. Check release notes, JEPs, and the Deprecated List for actual Java 27 status.

### 2.3. Removed APIs

If a type or method is actually deleted, source referencing it directly no longer compiles under Java 27. Precompiled binaries may throw linkage errors such as `NoSuchMethodError` or `NoClassDefFoundError` when execution reaches that code.

For instance, `Thread.stop()` was removed in JDK 26; do not write new Java 27 code calling it expecting a normal warning. For Applets (`java.applet`, `javax.swing.JApplet`), no one-to-one drop-in replacement exists in Java SE 27.

### 2.4. Decision Table

| Status | What Happens in Java 27 | Recommended Action |
|---|---|---|
| Standard deprecated | Still compiles, emits warning at call sites | Evaluate deprecation rationale, replacement options, and semantic differences |
| Deprecated for removal | May still compile, emits stronger removal warning | Prioritize in backlog; assess dependency/transitive impact |
| Removed | Source fails to compile; binary may fail linkage at runtime | Mandatory redesign, replacement path, or feature removal |
| Internal API `sun.*` / `jdk.internal.*` | No public contract; may hit module encapsulation or warnings | Use publicly exported Java SE/JDK APIs; plan migration |
| Old API, **not deprecated** | Still supported | Do not replace solely because of age; decide based on real needs |
| Deprecated API **with no direct replacement** | Cannot swap via find-and-replace | Requires design, contract, or infrastructure changes |

**Do not treat "deprecated" as "removed."** Likewise, do not treat **non-deprecated** APIs such as `java.io.File`, `synchronized`, or `java.util.Date` (only specific constructors/methods are deprecated) as "unsupported."

## 3. Reliable Sources of Truth for Each API

Verification order should be:

1. **Java SE 27 Deprecated API List:** all currently deprecated APIs, including terminally deprecated ones.
2. **Oracle JDK 27 Migration Guide — Removed APIs:** types/methods removed in earlier releases and notable deprecations in 27.
3. **Exact Javadoc of the class/method:** explains why it was deprecated and what replacement is recommended.
4. **JDK 27 Release Notes and related JEPs:** when changes affect runtime or deployment compatibility.
5. **Driver/framework/vendor documentation:** when the deprecation belongs to a third-party library rather than Java SE.

For example, `Thread.getId()` is deprecated and `Thread.threadId()` is recommended. Meanwhile, `SecurityManager` explicitly documents **there is no replacement**. Trying to hunt for a similarly named replacement for Security Manager easily leads to incorrect guidance.

## 4. Detecting Deprecated APIs in Source and Bytecode

### 4.1. Warnings from `javac`

When compiling with **JDK 27**, enable warnings:

~~~bash
javac --release 27 \
      -Xlint:deprecation,removal \
      -d out \
      src/com/example/App.java
~~~

Assuming a valid source path, plus classpath/module path if dependencies exist. `deprecation` reports deprecated APIs, while `removal` focuses warnings on APIs marked for removal.

Use `-Werror` once a module set is warning-clean:

~~~bash
javac --release 27 \
      -Xlint:deprecation,removal \
      -Werror \
      -d out \
      src/com/example/App.java
~~~

`-Werror` fails compilation **on warnings in general**, not only one chosen category; adopt it incrementally rather than locking down an entire codebase with unrelated pre-existing warnings.

### 4.2. Using `jdeprscan` on Compiled JAR/Class Files

~~~bash
# Scan deprecated APIs inside an artifact.
jdeprscan --release 27 \
           --class-path "lib/*" \
           app.jar

# Only APIs marked for removal.
jdeprscan --release 27 \
           --for-removal \
           --class-path "lib/*" \
           app.jar

# List APIs currently marked for removal in Java 27.
jdeprscan --release 27 --list --for-removal
~~~

These are **sample commands** requiring a real JDK 27 and corresponding JARs. On Windows, separate multiple classpath entries with `;` instead of `:`.

`jdeprscan` primarily analyzes **static bytecode references** to deprecated Java SE APIs. It does not automatically catch reflective invocations, runtime-generated bytecode, JNI/native calls, or deprecations in non-Java-SE libraries.

If dependencies are missing, add them to the classpath rather than treating an incomplete scan as "zero deprecated APIs."

### 4.3. Using `jdeps` to Find JDK Internal Dependencies

~~~bash
jdeps --jdk-internals --multi-release 27 app.jar
~~~

`jdeps` is a **dependency analysis tool**, not a duplicate of `jdeprscan`. `--jdk-internals` detects class-level dependencies on internal JDK APIs without compatibility guarantees.

For example, a dependency using `sun.misc.Unsafe` requires separate review even if its usage never surfaces as a deprecation warning in your own source code.

### 4.4. Tools Cannot Replace Runtime Testing

These code paths can evade static scanning:

- `Class.forName(nameFromConfig)` and reflective invocations.
- Proxy/bytecode-generating frameworks.
- Dynamically constructed method handles.
- JNI, FFM, and native libraries.
- Legacy serialized data referencing vanished class names.
- Drivers/frameworks invoking deprecated APIs only on rare branches.

Thus, reliable assurance combines **source inspection, binary scanning, integration tests on Java 27, and runtime observation**.

## 5. Building a Risk-Based Migration Backlog Instead of Mass Edits

A migration tracking table should contain at least:

| Field | Meaning |
|---|---|
| API in use | Fully qualified name and method/type signature |
| Status in JDK 27 | Deprecated / forRemoval / removed / internal |
| Usage location | Module, JAR, source path, or dependency |
| Recommended replacement | Supported API or architectural change |
| Semantic risk | Differences in exceptions, timezone, encoding, identity, lifetime, etc. |
| Guarding tests | Unit, integration, binary compatibility, load tests |
| Owner | Team owning the code/dependency |
| Rollback | How to revert to a stable release if changes fail |

Priority order:

1. **Removed APIs** causing compile/runtime failures.
2. **For-removal APIs**, especially impacting security or correctness.
3. Deprecated APIs causing logic, security, or compatibility bugs.
4. Low-risk deprecated APIs with straightforward replacements.
5. Still-supported APIs: do not replace blindly without justification.

Do not perform a sweeping "rename every class across the repo" when business semantics are unverified. Changes around dates/times, charsets, I/O, and exceptions typically need stricter boundary testing than a plain text replacement.

## 6. Newly Deprecated APIs in JDK 27: `Modifier` and `AccessFlag`

### 6.1. Why Were `Modifier` APIs Deprecated?

Java 27 deprecates methods such as:

- `Modifier.toString(int)`.
- `Modifier.classModifiers()`, `interfaceModifiers()`, `constructorModifiers()`.
- `Modifier.fieldModifiers()`, `methodModifiers()`, `parameterModifiers()`.

They are tied to the legacy modifier bitmask model; however, **JVM class-file access flags** and **Java language modifiers** do not map one-to-one. For instance, `sealed` is a language-level modifier with no direct JVM access flag bit, whereas `synthetic` is an access flag without a normal Java language modifier.

### 6.2. Choosing Replacement APIs by Actual Goal

| What You Actually Need | Current API |
|---|---|
| List of JVM access flags of a class | `Class.accessFlags()`, returning `Set<AccessFlag>` |
| List of access flags of a method | `Executable.accessFlags()` |
| List of access flags of a field | `Field.accessFlags()` |
| Valid flags at each class-file location | `AccessFlag.Location.CLASS/METHOD/FIELD.flags()` |
| String describing Java-language modifiers of a class | `Class.toGenericString()` |
| String describing a method declaration | `Method.toGenericString()` |
| Simple check for `public`/`private` bit | `Modifier.isPublic(...)` and other still-supported methods, if appropriate |

**Do not** replace every `Modifier.isPublic(...)` call blindly, since only `Modifier.toString(int)` and certain mask helpers were newly deprecated in Java 27; check each method's status individually.

### 6.3. Java 27 Example

~~~java
import java.lang.reflect.AccessFlag;
import java.lang.reflect.Method;
import java.util.Set;

public final class ReflectionFlagsDemo {

    public String greet(String name) {
        return "Hello " + name;
    }

    public static void main(String[] args)
            throws NoSuchMethodException {

        Class<?> type = ReflectionFlagsDemo.class;

        Set<AccessFlag> classFlags = type.accessFlags();
        System.out.println("Flags: " + classFlags);
        System.out.println("Declaration: " + type.toGenericString());

        Method method = type.getDeclaredMethod("greet", String.class);
        System.out.println("Method flags: " + method.accessFlags());
        System.out.println("Method: " + method.toGenericString());

        Set<AccessFlag> methodLocationFlags =
                AccessFlag.Location.METHOD.flags();

        System.out.println(
                "Possible method flags: " + methodLocationFlags);
    }
}
~~~

Save as `ReflectionFlagsDemo.java` to run later. This is a **standard JDK 27 API** example with no preview APIs or internal class-file dependencies.

### 6.4. Distinguishing Semantics During Migration

`Class.accessFlags()` returns **JVM flags**; `toGenericString()` formats a language-level declaration string. If legacy code used `Modifier.toString(int)` to drive a UI displaying Java source modifiers, printing `Set<AccessFlag>` directly may **alter the output contract**. Pick the API matching real requirements rather than replacing mechanically.

## 7. Replacing Compiler-Tree APIs Deprecated in JDK 27

Some static analysis tools, annotation processors, or IDE plugins use `com.sun.source.util.SourcePositions` / `DocSourcePositions`.

In JDK 27, these overloads:

~~~text
SourcePositions.getStartPosition(CompilationUnitTree, Tree)
SourcePositions.getEndPosition(CompilationUnitTree, Tree)

DocSourcePositions.getStartPosition(CompilationUnitTree,
                                    DocCommentTree, DocTree)
DocSourcePositions.getEndPosition(CompilationUnitTree,
                                  DocCommentTree, DocTree)
~~~

are marked deprecated. The replacements are:

~~~text
SourcePositions.getStartPosition(Tree)
SourcePositions.getEndPosition(Tree)

DocSourcePositions.getStartPosition(DocCommentTree, DocTree)
DocSourcePositions.getEndPosition(DocCommentTree, DocTree)
~~~

### 7.1. New Call Pattern Example

~~~java
import com.sun.source.tree.Tree;
import com.sun.source.util.SourcePositions;

static long startOffset(SourcePositions positions, Tree tree) {
    return positions.getStartPosition(tree);
}
~~~

Here `positions` comes from the compiler-tree tool analyzing the compilation unit. For doc-comment ASTs, use `DocSourcePositions` with the two arguments `DocCommentTree` / `DocTree` respectively.

### 7.2. This Is a Toolchain-Specific Migration

Do not introduce `SourcePositions` into an ordinary backend service simply because it is a "new" API. These changes matter to tool authors building linters, code analyzers, documentation generators, or compiler plugins.

Tools supporting **multiple JDK versions** must consider compile targets, runtime versions, and compatibility adapters. New Java 27 APIs do not magically appear on Java 21; code calling the new overloads will not run verbatim on older JDKs.

## 8. Reflection: From `Class.newInstance` to `Constructor.newInstance`

### 8.1. Why Was `Class.newInstance` Deprecated?

`Class.newInstance()` has been deprecated since JDK 9 because it allowed checked exceptions thrown by the constructor to **escape directly**, bypassing compile-time exception checking.

Replace with:

~~~java
type.getDeclaredConstructor().newInstance();
~~~

The replacement models instantiation explicitly through a constructor and wraps constructor-thrown exceptions in `InvocationTargetException`.

### 8.2. Standalone Example

~~~java
import java.lang.reflect.InvocationTargetException;

public final class ConstructorMigrationDemo {

    public static final class Service {
        public Service() {}

        String label() {
            return "Java 27";
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Class<Service> type = Service.class;

        try {
            Service service = type.getDeclaredConstructor().newInstance();
            System.out.println(service.label());

        } catch (InvocationTargetException error) {
            // Actual failure thrown by the constructor.
            Throwable constructorFailure = error.getCause();
            throw new IllegalStateException(
                    "Constructor failed", constructorFailure);
        }
    }
}
~~~

`getDeclaredConstructor()` looks up a zero-argument constructor, throwing `NoSuchMethodException` if absent. If the constructor or class is inaccessible to the caller, it can throw `IllegalAccessException` or hit JPMS restrictions. Do not scatter `setAccessible(true)` indiscriminately to bypass module encapsulation.

### 8.3. Do Not Force Reflection at All Costs

If legacy code relied on `Class.newInstance()` instantiating arbitrary classes, migration may expose flawed encapsulation. Prefer factory methods or dependency injection whenever possible.

This change also alters exception contracts: tests must unwrap `InvocationTargetException.getCause()` rather than expecting constructor exceptions to surface directly as before.

## 9. `Thread.stop` Is Removed: Move to Cooperative Cancellation

### 9.1. Why Is Forced Thread Termination Unsafe?

`Thread.stop()` could terminate a thread mid-modification of shared state, leaving invariants corrupted. This method was **removed in JDK 26**.

There is no new method to "safely kill any Java thread immediately." The proper model is **cooperative cancellation**:

- The caller issues a stop request.
- The worker checks status or interruption signals at appropriate points.
- The worker releases resources and exits cleanly.
- The caller waits for completion with a reasonable deadline.

### 9.2. `Thread.interrupt` and a Cooperative Loop

~~~java
public final class CooperativeWorkerDemo {

    public static void main(String[] args)
            throws InterruptedException {

        Thread worker = Thread.ofVirtual().start(() -> {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    Thread.sleep(100);
                    // Perform a short unit of work here.
                }
            } catch (InterruptedException interrupted) {
                // Thread.sleep clears the interrupt status upon throwing.
                Thread.currentThread().interrupt();
            } finally {
                System.out.println("Worker cleanup");
            }
        });

        worker.interrupt();
        worker.join();
    }
}
~~~

Whether the worker receives the interrupt before or during `sleep`, the code still reaches termination and cleanup. The example uses current virtual threads, though interruption/cancellation rules apply equally to platform threads.

**Never** claim `interrupt()` forcibly halts all socket/native I/O or arbitrary CPU loops. If a worker neither checks interruption nor uses interruptible blocking operations, it can keep running.

### 9.3. Task-Based Management with `Future`

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    Future<?> task = executor.submit(() -> {
        // Real work requires a cooperative cancellation contract.
    });

    task.cancel(true);
}
~~~

`Future.cancel(true)` signals cancellation intent and may request interruption depending on the implementation and task. `ExecutorService.close()` waits for task termination per contract; do not rely solely on `try`-with-resources if a task can block indefinitely without cooperating on cancellation.

`CompletableFuture.cancel(true)` has different semantics: its `mayInterruptIfRunning` argument does not interrupt the underlying computation per `CompletableFuture`'s contract. Never treat all `Future` types as identical.

### 9.4. `Thread.getId` to `threadId`

`Thread.getId()` still exists in Java 27 but is deprecated because subclasses could override it and return something other than the actual thread ID.

~~~java
long id = Thread.currentThread().threadId();
~~~

`threadId()` is the current supported API. Do not use the ID for access checks or as a long-lived global identifier; its meaning is scoped to the JVM and thread lifecycle per contract.

## 10. `Object.finalize` and Explicit Resource Management

### 10.1. Finalization Is Marked for Removal

`Object.finalize()` is a GC-triggered cleanup mechanism invoked when an object becomes unreachable. It has **no guaranteed deadline**, may never run before process exit, introduces security/performance/reliability issues, and is deprecated for removal.

Never rely on finalizers as the primary cleanup path for file descriptors, sockets, native memory, or database connections.

### 10.2. Replace with `AutoCloseable`

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class ResourceOwnershipDemo {

    static List<String> readLines(Path file) throws IOException {
        // Files.readAllLines closes its underlying stream automatically.
        return Files.readAllLines(file);
    }

    static long countLines(Path file) throws IOException {
        try (var lines = Files.lines(file)) {
            return lines.count();
        }
    }

    public static void main(String[] args) throws IOException {
        Path file = Path.of("input.txt");
        // Call only when the file actually exists in the deployment environment.
        if (Files.exists(file)) {
            System.out.println(countLines(file));
        }
    }
}
~~~

`Files.lines` returns a stream backed by an open resource; `try`-with-resources guarantees closure on scope exit, even on exceptions. This exemplifies **explicit lifetime management** instead of waiting on GC.

Classes managing their own resources should implement `AutoCloseable` / `Closeable` and document ownership for callers.

### 10.3. `Cleaner` Is Not a Direct One-to-One Replacement for Finalizers

`java.lang.ref.Cleaner` can serve as a **safety-net cleanup mechanism** for special resources once an object becomes unreachable. However, `Cleaner` still depends on reachability/GC, has no timing guarantees, and cleanup actions must never hold a strong reference to the object being cleaned.

The primary cleanup path should be an explicit `close()` call. Never swap `finalize()` for `Cleaner` and keep forgetting to close resources.

## 11. `SecurityManager`: No Drop-In Replacement

### 11.1. Status in Java 27

Since JDK 24, the Security Manager has been permanently disabled. APIs such as `System.setSecurityManager(...)` no longer permit enabling an in-JVM sandbox and may throw `UnsupportedOperationException`. `System.getSecurityManager()` no longer provides an active Security Manager.

Types and concepts like `SecurityManager`, `AccessController`, `AccessControlContext`, and permission policies serving the legacy Java sandbox are **deprecated for removal** or no longer retain their original semantics. Official documentation states **there is no direct replacement** for the Security Manager.

### 11.2. Choose Solutions Matching Real Security Goals

| Original Goal | Current Design Approach |
|---|---|
| Restrict untrusted code from reading files | Run in a separate process/container with OS filesystem permissions |
| Restrict network egress | OS or infrastructure network policies/firewalls/proxies |
| Enforce business user authorization | Application/server authentication and authorization |
| Run third-party plugins | Process boundaries, IPC/RPC, minimal contract APIs |
| Protect production secrets | Secret managers, least-privilege processes, never pass secrets to plugins |
| Observe anomalous behavior | Auditing/telemetry, OS-level sandboxing, defense in depth |

`JPMS exports/opens`, `ClassLoader`, or `AccessController.doPrivileged` **do not** constitute a replacement security sandbox. Module encapsulation aids architecture, not isolating untrusted or native code within the same process.

### 11.3. Updating Authentication Propagation vs. Enabling a Sandbox

If a library used `Subject.getSubject(AccessControlContext)` / `Subject.doAs` for JAAS in legacy Security-Manager contexts, migrate to current APIs `Subject.current()` and `Subject.callAs(...)` according to their specific contract and scope.

This is specifically an **identity propagation** migration, not a way to re-enable the Security Manager or replace lost permission checks.

## 12. `sun.misc.Unsafe`: Choose `VarHandle` or FFM by Operation Type

### 12.1. Do Not Build New Code on JDK Internal APIs

Memory-access methods in `sun.misc.Unsafe` are not long-term supported Java SE APIs. Methods deprecated for removal in JDK 23 can emit runtime warnings starting in JDK 24.

Do not reassure teams that "JDK 27 still has Unsafe so keep using it" or tell users to silence warnings forever. Check each method's exact deprecation status and proactively plan replacements.

### 12.2. On-Heap Cases: `Atomic` / `VarHandle`

When the goal is simply an atomic counter:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class Counter {
    private final AtomicInteger value = new AtomicInteger();

    int increment() {
        return value.incrementAndGet();
    }

    int current() {
        return value.get();
    }
}
~~~

When explicit atomic field access or finer memory-ordering control is needed, use `VarHandle`:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class VarHandleCounterDemo {

    private volatile int value;

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    VarHandleCounterDemo.class, "value", int.class);
        } catch (ReflectiveOperationException failure) {
            throw new ExceptionInInitializerError(failure);
        }
    }

    void increment() {
        VALUE.getAndAdd(this, 1);
    }

    int current() {
        return (int) VALUE.getVolatile(this);
    }

    public static void main(String[] args) {
        VarHandleCounterDemo counter = new VarHandleCounterDemo();
        counter.increment();
        System.out.println(counter.current()); // 1
    }
}
~~~

`VarHandle` exposes multiple access modes with distinct memory-ordering guarantees. `getAndAdd` in the example is atomic; **never** replace it with a "plain read followed by plain write" when invariants require atomicity.

### 12.3. Off-Heap Cases: FFM

For native memory, use `Arena`, `MemorySegment`, and `ValueLayout` from the Foreign Function and Memory API:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ForeignMemoryMigrationDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment =
                    arena.allocate(ValueLayout.JAVA_INT);
            segment.set(ValueLayout.JAVA_INT, 0, 27);
            System.out.println(
                    segment.get(ValueLayout.JAVA_INT, 0));
        }
    }
}
~~~

Scoped segment allocation and access above are current official APIs. Restricted FFM operations, such as linking native functions via `Linker.downcallHandle(...)` or reinterpreting unchecked addresses, carry separate **native access** rules; do not assume every FFM call requires `--enable-native-access`.

**There is no one-to-one mapping** for every raw memory operation in `Unsafe`: redesign bounds, alignment, ownership, thread safety, and lifetime error handling.

## 13. Deprecated `URL` Constructors: Use `URI` Properly

### 13.1. Status

`java.net.URL` constructors have been deprecated since JDK 20. The recommended pattern is parsing/constructing with `URI`, then calling `URI.toURL()` **only when an API explicitly requires `URL`**.

Key reason: legacy `URL` construction had inconsistent parsing/validation semantics across protocol handlers. `URI` provides cleaner representation, escaping, and syntax validation.

### 13.2. Java 27 Example

~~~java
import java.net.URI;
import java.net.URL;
import java.nio.file.Path;

public final class UriMigrationDemo {
    public static void main(String[] args) throws Exception {
        URI endpoint =
                URI.create("https://example.org/api?q=Java%2027");

        // Most application logic should stay on URI.
        System.out.println("Host: " + endpoint.getHost());

        // Convert only at boundaries requiring URL.
        URL legacyBoundary = endpoint.toURL();
        System.out.println(legacyBoundary);

        // File paths with spaces convert safely through URI.
        URL local = Path.of("report 2027.txt")
                .toAbsolutePath()
                .toUri()
                .toURL();

        System.out.println(local);
    }
}
~~~

This example **opens no network connections**. Creating a `URI` or `URL` does not prove a server exists, TLS is secure, or the address is safe to reach; for user-supplied URLs, enforce SSRF, scheme, host, redirect, and DNS re-resolution controls at the network boundary.

### 13.3. Differences to Test

- `URI.create` throws `IllegalArgumentException` on syntactically invalid URI strings.
- `URI.toURL()` can throw `MalformedURLException` for unsupported schemes.
- Resolve relative references using `URI`'s `base.resolve(relative)` instead of relying on `URL(context, spec)`.
- Convert file paths via `Path.toUri()`, never by concatenating OS paths directly onto `"file://"`.
- Component-level URL encoding differs from form encoding an entire URL.

For external integrations, write regression tests for paths containing spaces, Unicode characters, queries/fragments, IPv6, authorities, and blocked hosts.

## 14. `URLEncoder`/`URLDecoder`: Specify Explicit Charsets and Scope

### 14.1. Overloads Without Charset Are Deprecated

`URLEncoder.encode(String)` and `URLDecoder.decode(String)` used the platform default charset under legacy contracts, causing environment-dependent results.

Use the overloads accepting `Charset`:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public final class FormEncodingDemo {
    public static void main(String[] args) {
        String input = "Java 27 & Việt Nam";

        String encoded = URLEncoder.encode(
                input, StandardCharsets.UTF_8);
        String decoded = URLDecoder.decode(
                encoded, StandardCharsets.UTF_8);

        System.out.println(encoded);
        System.out.println(decoded);
    }
}
~~~

### 14.2. This Is `application/x-www-form-urlencoded`

`URLEncoder` does not encode arbitrary URL components. It turns spaces into `+` per HTML form encoding rules; feeding its output directly as a full URI, path segment, or authority can break semantics.

When building complex URIs, use component-aware URI builders distinguishing path segments, query parameters, and raw encoding. When replacing old overloads, add tests verifying UTF-8 byte encoding and Unicode round-trips.

### 14.3. Compatibility with Stored Data

If a system previously persisted data encoded with a charset other than UTF-8, switching **new data** to UTF-8 will not repair historical records automatically. Plan data migration, identify source charsets, and avoid double-encoding or double-decoding.

## 15. Legacy `Date`/`Calendar` vs. `java.time`

### 15.1. Do Not Claim All of `Date` Was Removed

`java.util.Date` remains a supported type, offering `Date.from(Instant)` and `toInstant()` for legacy interop. However, many constructors and methods such as `Date.getYear()`, `Date.getMonth()`, and `Date.parse(String)` have long been deprecated.

For new business logic, prefer `java.time` types expressing explicit intent:

| Need | Appropriate Type |
|---|---|
| A point on the timeline | `Instant` |
| Calendar date only | `LocalDate` |
| Local date/time without a zone | `LocalDateTime` |
| Zoned instant with DST rules | `ZonedDateTime` |
| Timeline-based duration | `Duration` |
| Calendar span such as months/years | `Period` |
| Patterned formatting/parsing | `DateTimeFormatter` |
| Interop with APIs accepting `Date` | `Date.from(instant)`, `date.toInstant()` |

### 15.2. Example of Date/Time with Explicit Zone

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Date;

public final class TimeMigrationDemo {

    public static void main(String[] args) {
        LocalDate bookingDay = LocalDate.of(2027, 6, 15);
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

        ZonedDateTime start =
                bookingDay.atStartOfDay(zone);

        Instant instant = start.toInstant();

        // Convert only when integrating with legacy signatures expecting Date.
        Date dateForInterop = Date.from(instant);

        System.out.println(dateForInterop.toInstant());
    }
}
~~~

Never assume `LocalDateTime` converts to `Instant` without specifying a timezone or offset. In global applications, conversions across DST transitions can shift outcomes; always test with target zones.

### 15.3. `DateTimeFormatter` Instead of Ambiguous Parsing

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

DateTimeFormatter formatter =
        DateTimeFormatter.ISO_LOCAL_DATE;

LocalDate date = LocalDate.parse("2027-06-15", formatter);
~~~

Never use `Date.parse(String)` for arbitrary inputs. If multiple formats are valid, define an explicit list of allowed formats, trial order, and error handling; never guess day/month order from default locales.

## 16. Deprecated `Locale` Constructors: Choose the Right Factory

### 16.1. Java 27 Options

Constructors like `new Locale("vi", "VN")` are deprecated; alternatives include:

~~~java
import java.util.Locale;

Locale vietnamese = Locale.of("vi", "VN");
Locale tag = Locale.forLanguageTag("vi-VN");
Locale built = new Locale.Builder()
        .setLanguage("vi")
        .setRegion("VN")
        .build();
~~~

- `Locale.of(...)` is convenient when language/region components are already supplied separately.
- `Locale.forLanguageTag(...)` parses a BCP 47 language tag.
- `Locale.Builder` validates syntax when setting components, ideal when invalid inputs must be caught early.

`Locale.of(...)` does not strictly validate well-formedness for every input the way `Builder` does. Do not treat swapping the constructor for `of` as solving user-input validation.

### 16.2. `Locale` Is Not a Time Zone

`Locale.of("vi", "VN")` describes language/regional formatting conventions; `ZoneId.of("Asia/Ho_Chi_Minh")` selects a time zone. Never use `Locale` in place of `ZoneId` in deadline logic.

For formatters and currency/number output, always verify display rules on the actual target JDK runtime because locale data updates between releases.

## 17. `Runtime.exec(String)`: Use `ProcessBuilder`

### 17.1. Problems with a Single Command String

`Runtime.exec(String)` has been deprecated since JDK 18 because it splits commands by whitespace, breaking when filenames or arguments contain spaces. Never treat it as a reliable shell parser.

Prefer `ProcessBuilder` or the `Runtime.exec(String[])` overload; `ProcessBuilder` is typically cleaner when configuring working directories, environment variables, and I/O redirection.

### 17.2. Pass Each Argument as a Separate Element

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class ProcessBuilderMigrationDemo {

    public static void main(String[] args)
            throws IOException, InterruptedException {

        Process process = new ProcessBuilder(
                "java", "-version")
                .redirectErrorStream(true)
                .start();

        try (var output = process.getInputStream()) {
            String text = new String(
                    output.readAllBytes(), StandardCharsets.UTF_8);
            System.out.print(text);
        }

        int exitCode = process.waitFor();
        System.out.println("Exit status: " + exitCode);
    }
}
~~~

`ProcessBuilder` **does not invoke a shell automatically** for pipes or shell expansions; if a shell pipeline is explicitly required, that is a separate choice carrying command-injection risk if built from untrusted input.

Never concatenate raw user parameters into a command string passed to a shell. Pass discrete arguments, restrict allowed executables, validate working directories, and configure environments explicitly.

### 17.3. Manage Process Lifecycle and Output

An external process may:

- Not exist on `PATH`.
- Return a non-zero exit code.
- Write massive amounts of data to stdout/stderr.
- Hang or fail to exit.
- Produce different output ordering across OSes.

Applications need deadlines, stdout/stderr consumption, and cleanup on cancellation. Calling `waitFor()` without a timeout **is safe only for tasks known to finish quickly**; for untrusted processes, use `waitFor(timeout, unit)` and a `destroy`/`destroyForcibly` policy per contract.

## 18. Deprecated Wrapper Constructors: Factories and Parsing

### 18.1. `Integer`, `Long`, `Double`, and Other Wrappers

Constructors such as `new Integer(42)` and `new Long("42")` are deprecated. Replace with:

~~~java
int primitive = Integer.parseInt("42");
Integer boxed = Integer.valueOf(42);

long durationMillis = Long.parseLong("1500");
Long boxedLong = Long.valueOf(durationMillis);

double ratio = Double.parseDouble("0.25");
Double boxedDouble = Double.valueOf(ratio);
~~~

Choose `parseXxx` when you want a primitive, and `valueOf` when you want a wrapper. Autoboxing may be convenient, but watch out for `null` and automatic unboxing throwing `NullPointerException`.

### 18.2. Object Identity Differences

Wrapper constructors allocate fresh objects, whereas `valueOf` may return cached instances. Never use `==` on wrappers to compare values:

~~~java
Integer left = Integer.valueOf(1_000);
Integer right = Integer.valueOf(1_000);

boolean sameValue = left.equals(right);
~~~

Do not rely on wrapper object identity; that is not a value-comparison contract Java recommends.

## 19. `Runtime.Version` and `LogRecord`: Clearer Type APIs

### 19.1. `Runtime.Version`

Old accessors `Runtime.Version.major()`, `minor()`, and `security()` are deprecated. Current version components are:

~~~java
Runtime.Version version = Runtime.version();

int feature = version.feature();
int interim = version.interim();
int update = version.update();
int patch = version.patch();
~~~

Do not assume "major 27" and "minor 0" under pre-JDK-9 versioning conventions. For feature gating, inspect `version.feature()` against the exact version range your application supports.

### 19.2. `java.util.logging.LogRecord`

`LogRecord.getThreadID()` and `setThreadID(int)` are deprecated because modern thread IDs are `long`:

~~~java
import java.util.logging.Level;
import java.util.logging.LogRecord;

LogRecord record = new LogRecord(Level.INFO, "Started");
record.setLongThreadID(Thread.currentThread().threadId());

long id = record.getLongThreadID();
~~~

Similarly, `LogRecord.setMillis(long)` is superseded by `setInstant(Instant)` when higher precision is desired.

Do not treat Java thread IDs as distributed trace IDs or security principals. For cross-service request correlation, use dedicated trace context propagation.

## 20. APIs Without Direct Replacements

### 20.1. Applet Has Been Removed

`java.applet` and `javax.swing.JApplet` were removed in JDK 26. No single Java SE 27 rename runs equivalent Applet code inside a browser.

Possible paths forward:

- Decouple business logic from Applet/GUI classes.
- Redesign as a web application with a Java backend or a desktop app as appropriate.
- Re-evaluate UI, security model, I/O, and deployment from scratch.
- Do not retain old binaries/libraries hoping a module flag will resurrect removed APIs.

### 20.2. `SecurityManager` and In-App Sandboxes

There is no direct in-process replacement. Architectural changes and OS-level isolation are required if the product previously relied on blocking untrusted code operations inside the JVM.

### 20.3. `Thread.stop` and Forced Termination

There is no "instant safe stop" in Java. Design cooperative task cancellation, I/O timeouts, or process isolation for non-cooperative workloads.

### 20.4. `Unsafe` Memory Internals

There is no uniform mapping for every raw pointer operation. Choose `VarHandle`/atomics, `MemorySegment`/FFM, or modern JNI libraries based on capabilities and safety.

**Lesson:** A "supported API" can mean a new architectural design, not just a renamed method.

## 21. Compatibility Types to Verify Post-Migration

### 21.1. Source Compatibility

Code using newer APIs may compile on Java 27 yet fail on Java 21. If a library still commits to Java 21+, do not call Java 27 APIs in shared source without a multi-release JAR strategy, guarded loading, or target-split builds.

`--release 21` checks Java 21 APIs usable by source. `--release 27` targets Java 27 and **does not** guarantee execution on older JVMs.

### 21.2. Binary Compatibility

Changing a public method signature can trigger `NoSuchMethodError` in precompiled clients, even when internal logic upgraded cleanly. For public library APIs, consider non-deprecated adapter methods for callers or a major release accompanied by a migration guide.

Conversely, keeping a deprecated method in your own library temporarily for compatibility can be reasonable if backed by a removal plan, documentation, and tests.

### 21.3. Behavioral Compatibility

Small changes can alter:

- URL parsing and validation errors.
- Timezone/date formatting.
- Charset/escaping in form data.
- Object identity/caching.
- Reflective exception wrapping.
- Task cancellation and actual stopping behavior.
- Concurrency/volatile/atomic ordering.
- Security boundaries after SecurityManager removal.

Test **contractual behavior**, not just compilation.

### 21.4. Deployment Compatibility

Verify JDK vendor/runtime build, module path, Java agents, FFM/JNI, OS/CPU, container images, TLS, driver versions, and flags. Settings like `--add-opens` can temporarily bridge reflective migration, but are not long-term fixes for broken encapsulation.

Never pile on blanket `--add-opens=...` flags to hide errors without knowing which component needs deep reflection and why.

### 21.5. Serialization and Data Contracts

If you change classes/types used in object serialization, JSON/XML formats, or database mappings, verify compatibility with historical data.

For example, switching a DTO field from `Date` to `Instant` can alter JSON format, timezone representation, or schema; boundary adapters may need to preserve legacy formatting for clients during transition.

## 22. Consolidated Example: Java 27 Code Using Only Supported APIs

The following example combines several straightforward improvements into a small standalone program. Save it as `ModernApiMigrationDemo.java`. It **requires no external libraries**, opens no network connections, and uses no Preview features.

~~~java
import java.lang.reflect.AccessFlag;
import java.net.URI;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Date;
import java.util.Locale;
import java.util.Set;

public final class ModernApiMigrationDemo {

    public static final class Handler {
        public Handler() {}

        public String process(int value) {
            return "value=" + value;
        }
    }

    public static void main(String[] args) throws Exception {

        // Wrapper: primitive parsing instead of deprecated constructor.
        int count = Integer.parseInt("27");

        // Reflection: explicit constructor lookup.
        Handler handler =
                Handler.class.getDeclaredConstructor().newInstance();

        // URL: construct via URI, convert to URL only at boundary.
        URI endpoint =
                URI.create("https://example.org/items?q=Java%2027");
        URL urlForLegacyApi = endpoint.toURL();

        // Form encoding: explicit charset.
        String form = URLEncoder.encode(
                "Java 27 & Việt Nam", StandardCharsets.UTF_8);

        // Locale and java.time.
        Locale locale = Locale.of("vi", "VN");
        LocalDate date = LocalDate.of(2027, 1, 15);
        Instant startOfDay = date
                .atStartOfDay(ZoneId.of("Asia/Ho_Chi_Minh"))
                .toInstant();

        // Date remains supported for interop.
        Date oldLibraryBoundary = Date.from(startOfDay);

        // Modern thread ID, synchronizing completion with join.
        Thread worker = Thread.ofVirtual().start(
                () -> System.out.println("Worker running"));
        worker.join();

        long threadId = worker.threadId();

        // Classfile flags and source declaration string.
        Set<AccessFlag> flags = Handler.class.accessFlags();
        String declaration = Handler.class.toGenericString();

        System.out.println(handler.process(count));
        System.out.println("URI host = " + endpoint.getHost());
        System.out.println("URL = " + urlForLegacyApi);
        System.out.println("Encoded form = " + form);
        System.out.println("Locale = " + locale);
        System.out.println("Instant = " + oldLibraryBoundary.toInstant());
        System.out.println("Thread id = " + threadId);
        System.out.println("Flags = " + flags);
        System.out.println("Declaration = " + declaration);
        System.out.println("JDK feature = " +
                Runtime.version().feature());
    }
}
~~~

Reference commands to compile and run with JDK 27:

~~~bash
javac --release 27 \
      -Xlint:deprecation,removal \
      ModernApiMigrationDemo.java

java ModernApiMigrationDemo
~~~

Log order may vary slightly if the worker finishes before other statements, though `worker.join()` guarantees the worker finishes before subsequent prints run. Never assert scheduler ordering in tests.

**Note:** `oldLibraryBoundary` is a supported `Date` created via `Date.from`. Its name illustrates integration with a library expecting a `Date` contract, **not** an implication that everything in `java.util.Date` was removed.

## 23. Migration Plan for a Real Java Application

### 23.1. Inventory and Establish the Baseline

Before editing:

~~~text
Current JDK runtime:
Target JDK 27 vendor/build:
Application and dependencies:
Deprecated-for-removal APIs:
Removed APIs:
JDK internals:
Security / native-related features:
Integration test and benchmark inventory:
Rollback artifact:
~~~

Record JAR versions, launch modes (`-cp`, `--module-path`), startup flags, and deployment environments.

### 23.2. Split Migration into Small Batches

One effective grouping:

1. **Compile blockers:** Applet/`Thread.stop` or removed types/methods.
2. **Security/resource correctness:** SecurityManager, `finalize`, `Unsafe`, native code.
3. **API signatures/exception behavior:** reflection, `ProcessBuilder`, HTTP/URI.
4. **Data semantics:** locale, date/time, charset, serialization.
5. **API hygiene:** wrapper constructors, `Runtime.Version`, logging, JDK 27 reflection flags.

Avoid bundling all these change categories into one massive commit if easy rollback is required.

### 23.3. Testing Tiers

| Tier | Examples to Verify |
|---|---|
| Unit | URI/date parsing, encoding, timezone boundaries, reflection exceptions |
| Integration | Class loading, module encapsulation, external processes, DB/HTTP, native libs |
| Behavioral regression | Error ordering, API outputs, and client-facing data |
| Binary compatibility | Public library API does not break downstream client linkage |
| Security | Input validation, process isolation, no invalid trust assumptions |
| Performance | No significant degradation in throughput, memory, or latency |
| Deployment smoke | Identical Java 27 vendor/build and startup flags as production |

Some migrations can be fully verified only on the target OS/architecture, especially when JNI/FFM or external tools are involved.

### 23.4. Do Not Silence Warnings with `@SuppressWarnings` Indefinitely

`@SuppressWarnings("deprecation")` or `@SuppressWarnings("removal")` can be useful **temporarily** at an owned compatibility boundary paired with a removal ticket. Applied broadly merely to keep builds green, however, it destroys visibility into risk.

Document the rationale, scope, migration plan, and review date instead of treating suppression as a coding standard.

### 23.5. Verification and Rollout

~~~mermaid
flowchart TD
    A[Inventory deprecated / for-removal / removed] --> B[Prioritize by risk]
    B --> C[Replace supported APIs or redesign]
    C --> D[Compile with JDK 27 warnings]
    D --> E[jdeprscan + jdeps]
    E --> F[Unit + integration + security tests]
    F --> G[Staging on target runtime]
    G --> H{Compatibility and behavior OK?}
    H -->|No| I[Fix / rollback]
    I --> C
    H -->|Yes| J[Canary + monitoring]
    J --> K[Rollout / retain rollback artifact]
~~~

If an API has no replacement, that is a **design-scope change** to schedule on the product roadmap rather than expecting a compiler flag to solve it.

## 24. Checklist Before Concluding API Replacement Is Complete

- [ ] Recorded **exact API names and statuses in JDK 27** (not guessed from older JDKs)?
- [ ] Classified deprecated, forRemoval, removed, and internal APIs?
- [ ] Prioritized compile/runtime blockers first?
- [ ] `javac -Xlint:deprecation,removal` emits no warnings outside accepted scope?
- [ ] `jdeprscan` scanned artifacts with appropriate dependencies?
- [ ] `jdeps --jdk-internals` identified and analyzed JDK internals?
- [ ] Dynamic/reflection/JNI calls tested at runtime?
- [ ] Thread management shifted from forced termination to cooperative cancellation where needed?
- [ ] Resource cleanup uses ownership/`AutoCloseable`, not finalizers?
- [ ] Security controls redesigned if previously relying on `SecurityManager`?
- [ ] Native memory/concurrency code verified for ordering, bounds, and lifecycle?
- [ ] URI/URL, form encoding, and charsets have regression tests?
- [ ] Dates/times specify explicit timezones and formats?
- [ ] Reflection handles exceptions properly and respects JPMS?
- [ ] Public API/library binary compatibility verified?
- [ ] Avoided abusing `--add-opens` or `@SuppressWarnings` to mask errors?
- [ ] Dependencies are on versions supporting JDK 27?
- [ ] CI and production use a verified Java runtime vendor and build?
- [ ] Release includes startup/linkage monitoring, rollback, and regression tests?
- [ ] Not promising Java 21 support while calling methods added only in Java 27?

## 25. Common Misconceptions

| Wrong Claim | Correction |
|---|---|
| "Deprecated means definitely removed in the next JDK" | No guaranteed schedule; check `forRemoval`, JEPs, and release notes |
| "If it is removed, just disable warnings to run" | Compilation/linkage cannot resurrect deleted APIs by silencing warnings |
| "Just swap any deprecated API for a similarly named one" | Compare semantics, exceptions, threading, and encoding |
| "All of `Date` or `File` is deprecated" | Only specific members; the core types remain supported |
| "`Thread.stop` still exists in Java 27" | Removed in JDK 26 |
| "You can re-enable `SecurityManager` via a VM flag" | Permanently disabled since JDK 24; no direct replacement |
| "`Class.newInstance` and `Constructor.newInstance` throw the same exceptions" | Constructor exceptions are wrapped in `InvocationTargetException` |
| "`URL` constructors remain the default choice" | Constructors are deprecated; prefer `URI` then `toURL` |
| "`URLEncoder` encodes full URLs" | Only HTML form encoding |
| "`Locale.of` strictly validates all inputs" | For strict syntax validation, use `Locale.Builder` |
| "`VarHandle` and `Unsafe` are completely equivalent" | Different contracts and safety guarantees; redesign required |
| "`ProcessBuilder` automatically prevents all command injection" | Must still validate executables/args/env and avoid shell string concatenation |
| "`jdeprscan` detects all deprecated APIs" | Focuses on Java SE bytecode references; misses third-party/dynamic calls |
| "`--release 27` means runnable on Java 21" | No; target is Java 27 |
| "Deprecated warnings should be suppressed repo-wide" | Eliminates upgrade visibility; limit temporarily to planned boundaries |

## 26. Self-Check Questions

1. How does `@Deprecated(forRemoval = true)` differ from ordinary deprecation?
2. In Java 27, is `Thread.stop()` deprecated or removed?
3. Why does `java.applet` have no one-to-one Java SE 27 replacement?
4. Can `jdeprscan` detect deprecations in third-party libraries?
5. How does `jdeps --jdk-internals` differ from `jdeprscan`?
6. When using `-Werror`, why should you avoid enabling it repo-wide across a monorepo immediately?
7. Why was `Modifier.toString(int)` deprecated in JDK 27?
8. When should you use `AccessFlag`, and when should you use `toGenericString()`?
9. Which `SourcePositions` overloads were deprecated in Java 27?
10. Why was `Class.newInstance()` problematic regarding checked exceptions?
11. What changes in exception handling when using `getDeclaredConstructor().newInstance()`?
12. Is `Thread.interrupt()` an unconditional, guaranteed thread-kill command?
13. Why is `CompletableFuture.cancel(true)` not equivalent to `Future.cancel(true)` for all implementations?
14. Does `Object.finalize()` guarantee resource cleanup before JVM shutdown?
15. Can `Cleaner` replace `AutoCloseable` for resources that require prompt closure?
16. Why is JPMS not a security sandbox replacement for `SecurityManager`?
17. When should you choose `AtomicInteger`, `VarHandle`, and `MemorySegment`?
18. Why is `URI.toURL()` preferable to `URL` constructors when integrating with APIs requiring `URL`?
19. Is `URLEncoder.encode(text, UTF_8)` appropriate for encoding an entire URL?
20. Why can changing from `Date` to `Instant` alter JSON wire formats?
21. How do `Locale.of` and `Locale.Builder` differ regarding validation?
22. Why does `Runtime.exec(String)` fail with arguments containing spaces?
23. In what cases does `Integer.valueOf` differ from `new Integer` in object identity?
24. What is `Runtime.version().feature()` used for when deploying across multiple JDKs?
25. Why might a library compiled for Java 27 fail to run on Java 21?
26. How many compatibility layers should be tested before rolling out a migration?
27. If no replacement exists, what is the right product and architectural approach?

## 27. Official References for Java SE 27

- [Java SE 27 — Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html): deprecated/forRemoval status and per-API replacement guidance.
- [JDK 27 Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/27/migrate/removed-apis.html): removed APIs including `Thread.stop` and Applet in JDK 26, plus new deprecations in JDK 27.
- [Java SE 27 — jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): scanning bytecode for deprecated API references.
- [Java SE 27 — jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): detecting dependencies and JDK internal APIs.
- [Java SE 27 — javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `-Xlint`, and compilation warnings.
- [Java SE 27 API — Modifier](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Modifier.html): Java 27 deprecations and migration guidance.
- [Java SE 27 API — AccessFlag](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessFlag.html): JVM access flags and `Location`.
- [Java SE 27 API — Class](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html): `getDeclaredConstructor`, `newInstance`, and `accessFlags`.
- [Java SE 27 API — SourcePositions](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.compiler/com/sun/source/util/SourcePositions.html): new overloads without `CompilationUnitTree`.
- [Java SE 27 API — DocSourcePositions](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.compiler/com/sun/source/util/DocSourcePositions.html): new overloads for doc-comment trees.
- [Java SE 27 API — Thread](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): `threadId`, interruption, and virtual threads.
- [Java SE 27 API — Object](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html): `finalize` deprecated for removal.
- [Java SE 27 API — Cleaner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/Cleaner.html): fallback cleanup, not replacing explicit ownership.
- [JEP 421 — Deprecate Finalization for Removal](https://openjdk.org/jeps/421): rationale and migration paths away from finalizers.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): `SecurityManager` status since JDK 24.
- [Oracle Java SE 27 — Migrating from JDK 8](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): migrating native code, Security Manager, `Unsafe`, and finalization.
- [Java SE 27 API — VarHandle](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): access modes and memory ordering.
- [Java SE 27 API — MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): off-heap memory via FFM.
- [Java SE 27 API — URI](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/URI.html): parse/resolve and `toURL`.
- [Java SE 27 API — URL](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/URL.html): deprecated constructors, migrating through `URI`.
- [Java SE 27 API — URLEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/URLEncoder.html): HTML form encoding with `Charset`.
- [Java SE 27 API — Locale](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html): `of`, `forLanguageTag`, `Builder`.
- [Java SE 27 API — Instant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html): timeline points, zone-safe conversions.
- [Java SE 27 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ProcessBuilder.html): starting processes with explicit argument boundaries.
- [Java SE 27 API — Runtime.Version](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.Version.html): `feature`, `interim`, `update`, `patch`.
- [Java SE 27 API — LogRecord](https://docs.oracle.com/en/java/javase/27/docs/api/java.logging/java/util/logging/LogRecord.html): `getLongThreadID`, `setLongThreadID`, and timestamps.

**Authoring scope limitation:** This Knowledge document focuses on current Java SE 27 APIs and illustrative examples, not actual build/CI execution results or deep academic verification passes. Compilation, test execution, and library compatibility comparisons are performed in subsequent verification steps of the project workflow.
