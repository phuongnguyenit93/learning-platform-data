# Handling Strong Encapsulation and Eliminating JDK Internal API Dependencies

## 1. Problems When Moving an Application to Java 27

An application may run fine on an older JDK yet fail when moved to Java 27, even without changing a single line of business code. The root cause usually lies not in Java syntax, but in **assumptions about access to internal JDK components**: importing unpublished classes, using reflection to read private fields of JDK classes, instantiating objects via unsupported mechanisms, or relying on runtime structures subject to change.

Typical scenarios:

- Code or a dependency imports **`jdk.internal.\*`** or **`sun.\*`** classes outside the supported API.
- An older framework calls **`setAccessible(true)`** to inspect **`java.lang.String.value`** or private fields of classes in **`java.base`**.
- A library uses memory-access methods from **`sun.misc.Unsafe`**.
- Startup scripts carry over **`--illegal-access=permit`** from legacy configurations.
- Reflection mutates **`final`** fields and triggers warnings on JDK 26/27.
- A plugin or agent uses unexported APIs or assumes opening a package allows modifying arbitrary state.
- Tests run only on the classpath, while production runs with named modules enforcing different access rules.

The goal of this lesson is not to find ways to open every package in the JVM. The goal is to **detect internal API dependencies, replace them with supported APIs, bound temporary exceptions, and verify compatibility in real environments**.

**Scope:** **Java 27 Upgrade and Compatibility** chapter, in the **Java 27 and Related Knowledge** module. Following the principle of covering only currently applicable knowledge, recommendations here use current Java 27 APIs and tools. Legacy mechanisms are mentioned solely to identify and eliminate them.

## 2. What Is Strong Encapsulation?

**Strong encapsulation** is the strict encapsulation rule of the Java Platform Module System (JPMS), restricting code in other modules from accessing packages and members not exposed by a module's contract.

Before modularization, many libraries relied on non-public JDK classes simply because they happened to sit on the classpath or reflection was loosely permitted at runtime. Such dependencies introduce security risks, tie code to implementation details, and complicate upgrades.

In Java 27:

- **Public APIs of `exports`-ed packages** can be used via normal Java access when module readability permits.
- **Non-public members** do not become accessible just because their enclosing class is `public`.
- **Deep reflection** from external modules requires the package to be **`opens`** to the calling module, or an explicit equivalent permission.
- Many **JDK internal packages** are neither exported nor opened by default.
- Special legacy APIs in **`jdk.unsupported`** retain a historical exception, yet **do not become stable APIs** since they remain subject to change or removal.

~~~mermaid
flowchart TD
    A["Module A uses a class in Module B"] --> B{"Is Package B exported to A?"}
    B -->|"Yes"| C["Access public API per Java visibility"]
    B -->|"No"| D["Cannot import/access directly"]
    C --> E{"Needs deep reflection into private members?"}
    E -->|"No"| F["Use normal public API"]
    E -->|"Yes"| G{"Is package opened to A?"}
    G -->|"Yes"| H["Reflection may be permitted per API contract"]
    G -->|"No"| I["setAccessible is denied"]
~~~

**Encapsulation is not authentication/authorization.** Having a package opened does not grant a module business-level user permissions, nor does it make external code safe. JPMS primarily defines compile-time/runtime linkage and access boundaries, not a sandbox for untrusted code.

## 3. Key Milestones to Remember When Upgrading

| Milestone | Impact Still Important in Java 27 |
|---|---|
| **JDK 9 – JEP 261** | JPMS, module descriptors, `exports`/`opens`, and modular runtime image |
| **JDK 16 – JEP 396** | Strong encapsulation became default for JDK internals in preparation for transition |
| **JDK 17 – JEP 403** | Strong encapsulation of JDK internals, except select legacy APIs retained in `jdk.unsupported` |
| **JDK 23 – JEP 471** | Memory-access methods of `sun.misc.Unsafe` deprecated for removal |
| **JDK 24 – JEP 498** | Runtime warnings emitted by policy when calling those methods |
| **JDK 26 – JEP 500** | Warnings when deep reflection mutates `final` fields without granted permission |
| **JDK 27** | Continues enforcing these boundaries; prepare for stricter future restrictions |

These milestones do not mean **every** class prefixed with **`com.sun`** or **`sun`** has been deleted. Inspect each API and module individually.

**Important:** The legacy **`--illegal-access`** option that relaxed encapsulation in older releases **is no longer effective** as a solution in Java 27. Do not include it in upgrade guides or new production pipelines.

## 4. Public APIs, JDK-Specific APIs, and Internal APIs

Do not judge support status solely by a package-name prefix.

| Category | Examples | Strategy |
|---|---|---|
| Java SE public API | **`java.util.Base64`**, **`java.lang.invoke.VarHandle`**, **`java.nio.file.Files`** | Default choice |
| Standard FFM API | **`java.lang.foreign.MemorySegment`**, **`Arena`** | Use for off-heap memory when appropriate |
| Documented JDK-specific API | **`com.sun.net.httpserver`** in **`jdk.httpserver`**, JFR APIs in **`jdk.jfr`** | Usable per support contract and deployment target |
| Internal, non-exported | **`jdk.internal.misc`**, **`jdk.internal.reflect`**, select **`sun.\*`** packages | Avoid dependencies; find replacement APIs |
| Unsupported legacy compatibility API | **`sun.misc.Unsafe`** in **`jdk.unsupported`** | Plan elimination; write no new code depending on it |

Just because a class can be found via **`Class.forName`** or inside **`jrt:`** does not mean it has a stable public contract. **Class discoverability does not equal accessibility or compatibility guarantees.**

Some JDK-specific APIs are officially documented and exported; there is no need to pretend only `java.*` is valid. Use **published Javadoc** and **module descriptors** to verify support rather than simple prefix matching.

## 5. JPMS Boundaries: `requires`, `exports`, and `opens`

Suppose module **`com.acme.catalog`** holds models and module **`com.acme.inspector`** needs to read them.

~~~java
// src/com.acme.catalog/module-info.java
module com.acme.catalog {
    exports com.acme.catalog.api;
}
~~~

~~~java
// src/com.acme.inspector/module-info.java
module com.acme.inspector {
    requires com.acme.catalog;
}
~~~

Meaning:

- **`requires com.acme.catalog`** establishes readability from inspector to catalog.
- **`exports com.acme.catalog.api`** lets other modules access public types and public members under Java rules.
- Without an export for **`com.acme.catalog.internal`**, inspector cannot import public classes inside that internal package as public API.
- **`exports`** does not grant access to private fields via deep reflection.

If inspector genuinely needs reflective access to private members of a **package owned by the application**, consider selective opening:

~~~java
module com.acme.catalog {
    exports com.acme.catalog.api;

    opens com.acme.catalog.model to com.acme.inspector;
}
~~~

**Qualified `opens`** exposes the model package solely to the inspector module, not to all modules. This is acceptable when a framework needs serialization/binding and the module owning the data model explicitly consents.

**Do not add `opens` to every package in the application just because a framework threw an error on one package.** Open only the required scope, or prefer public accessors and constructors where feasible.

## 6. `exports` Is Not `opens`

| Need | `exports` | `opens` |
|---|---|---|
| Another module imports a public class | Yes, with module readability | **No**, `opens` alone does not make a class a compile-time API |
| Calling normal public methods | Yes | Does not grant compile-time access |
| Deep reflection on private fields/methods | Insufficient | May allow it, subject to other limits |
| Syntax in `module-info.java` | **`exports p;`** or **`exports p to m;`** | **`opens p;`** or **`opens p to m;`** |
| Temporary command-line override | **`--add-exports`** | **`--add-opens`** |
| Typical purpose | Public contract | Controlled framework reflection/serialization |

An **`open module`** opens every package for deep reflection per JPMS rules; its scope is far wider than **`opens p to m`**. Do not convert an entire module into an **`open module`** when only a single package needs opening.

Note: an opened package may still face member-validity rules, restrictions on `final` fields, or newer runtime policies. **`opens` is not a license to bypass every JVM integrity check.**

## 7. Identifying Module Encapsulation Errors

Common failure patterns:

| Symptom | Primary Suspect | What to Verify |
|---|---|---|
| **`package ... is not visible`** | Missing compile-time `exports`/`reads` | Module descriptor, flags, and dependencies |
| **`InaccessibleObjectException: module ... does not "opens ..."`** | Deep reflection blocked | Source module/package/calling module |
| **`IllegalAccessException`** on reflective get/invoke | Access rules unsatisfied | Member visibility, `opens`, and API |
| **`IllegalAccessError`** at runtime | Binary linking/access mismatch | Actually loaded JARs, exports, and module path |
| **`NoClassDefFoundError`** | Missing dependency or class initialization failure | Do not confuse with encapsulation errors |
| **`ClassNotFoundException`** | Class not found by loader/module | Classpath/module path |
| **`NoSuchMethodError`** | Binary incompatibility between code and library | Dependency graph, runtime artifacts |
| **`sun.misc.Unsafe`** warnings | Library still calls methods slated for removal | Locate caller; upgrade/replace |
| **`final`** mutation warning | Reflection mutating `final` fields | Serializer/DI library, final-field restriction APIs |

Do not apply **`--add-opens`** blindly to every class-loading error. It will not supply a missing JAR, recreate a deleted method, or substitute for **`--add-exports`** when code imports a public type from an unexported package.

## 8. Demo: `setAccessible` Cannot Override JDK Boundaries on Its Own

The following snippet illustrates reflection attempting to reach an implementation detail of **`java.lang.String`**. The **`value`** field here is an implementation detail of current JDKs; **never treat it as an API in real applications**.

**File `StrongEncapsulationDemo.java`:**

~~~java
import java.lang.reflect.Field;
import java.lang.reflect.InaccessibleObjectException;

public class StrongEncapsulationDemo {
    public static void main(String[] args) throws Exception {
        Field internalField = String.class.getDeclaredField("value");

        System.out.println("Field: " + internalField.getName());
        System.out.println("Direct access permitted: "
            + internalField.canAccess("example"));

        System.out.println("trySetAccessible: "
            + internalField.trySetAccessible());

        try {
            internalField.setAccessible(true);
            System.out.println("Deep reflection was opened explicitly");
        } catch (InaccessibleObjectException denied) {
            System.out.println("Strong encapsulation blocks access");
        }
    }
}
~~~

Compile and run under default JDK 27 settings:

~~~bash
javac StrongEncapsulationDemo.java
java StrongEncapsulationDemo
~~~

Expected output on common HotSpot/JDK builds:

~~~text
Field: value
Direct access permitted: false
trySetAccessible: false
Strong encapsulation blocks access
~~~

**This demo depends on the name of a private implementation field; never treat it as a long-term API compatibility test.** If a JDK alters `String`'s internal representation, **`getDeclaredField("value")`** may throw **`NoSuchFieldException`**. The core takeaway is **never depend on private JDK implementation details**.

**`AccessibleObject.trySetAccessible()`** is a gentler API when probing access: it returns **`false`** if access cannot be enabled, whereas **`setAccessible(true)`** throws **`InaccessibleObjectException`**. Both remain governed by JPMS.

## 9. Distinguishing Legitimate Reflection from Reflection Abuse

Reflection **is not banned**. Reflecting over public APIs, or controlled access into packages intentionally opened by your application, remains a valid pattern.

Preferred practices:

- Use **public constructors, methods, and record accessors** instead of reading private fields directly.
- When authoring frameworks, document explicitly which packages need **`opens`**.
- Rely on annotations and metadata in the public contract rather than internal field names/orderings.
- When populating immutable data, prefer constructor or factory invocation.
- For plugins, use **`ServiceLoader`** or a public SPI rather than scanning arbitrary private implementation classes.
- Stop treating **`setAccessible(true)`** as a mandatory step for every data binding.

Example public record needing zero deep reflection to read fields:

~~~java
record Product(String sku, int stock) {}

Product item = new Product("PEN-01", 20);

System.out.println(item.sku());
System.out.println(item.stock());
~~~

If an ORM/serialization library truly requires deep reflection, read the guide for its **maintained** version and open only the exact **application packages** rather than opening core packages of **`java.base`**.

## 10. `jdeps`: First Static Inspection Step

**`jdeps`** is the JDK-provided dependency analysis tool. The **`--jdk-internals`** option (alias **`-jdkinternals`**) locates class-level bytecode dependencies on JDK internal APIs.

~~~bash
# Analyze a single JAR:
jdeps --jdk-internals app.jar

# Include dependencies on the classpath:
jdeps --jdk-internals --class-path "libs/*" app.jar

# Follow the dependency graph and multi-release JAR view:
jdeps --jdk-internals --recursive --multi-release 27 --class-path "libs/*" app.jar
~~~

**Replace `app.jar` and `libs` with your project's real artifacts when executing.** Quotes around **`"libs/*"`** pass the wildcard as a classpath entry rather than letting the shell expand it; exact quoting rules depend on your shell.

Results can pinpoint which class references which internal class/package, the owning JDK module, and suggested replacement APIs when available to the tool.

**Do not mistake `--jdk-internals` for an automated code fixer.** It surfaces evidence; developers or library maintainers must decide how to eliminate the dependency.

## 11. Limitations of Static Analysis

**`jdeps`** primarily inspects links encoded in class files. It may **miss**:

- Dynamically concatenated strings passed to **`Class.forName`**.
- Reflection looking up fields/methods by string names.
- Classes generated via runtime bytecode generation.
- Logic loaded by `ServiceLoader`, plugin loaders, or runtime agents.
- Branches active only under specific feature flags, OSes, or JVM options.
- JNI/native code calling APIs outside Java bytecode.
- Reflective `final`-field mutations lacking static references to specific internal APIs.

Therefore, combine methods:

~~~mermaid
flowchart LR
    A["Inventory artifacts + Java version"] --> B["jdeps --jdk-internals"]
    A --> C["Compile warnings / code review"]
    A --> D["Runtime tests with Java 27"]
    D --> E["Reflection errors + JDK warnings"]
    B --> F["Replacement backlog"]
    C --> F
    E --> F
    F --> G["Remove workarounds + regression tests"]
~~~

To catch dynamic reflection, run **integration tests on Java 27** exercising real business flows; never assume empty `jdeps` output guarantees a clean bill of health.

## 12. Checking Multi-Release Artifacts and Transitive Dependencies

A **multi-release** JAR can embed JDK-version-specific classes under **`META-INF/versions/`**. Scanning only base classes can overlook code paths used by Java 27.

~~~bash
jdeps --multi-release 27 --jdk-internals application.jar
~~~

**`--multi-release 27`** instructs the tool to select the matching bytecode view when inspecting multi-release JARs instead of assuming a single bytecode set.

Beyond the main artifact, inspect:

1. Direct dependencies.
2. Indirect/transitive dependencies.
3. Test/runtime-only dependencies.
4. Plugins, build tools, annotation processors, and Java agents.
5. Extra JARs bundled by platforms inside containers.
6. Library differences across dev, staging, and production.

If the offending code sits in a dependency outside your source control, **prefer upgrading or replacing the library** over maintaining a custom fork. Track each finding with **artifact coordinates, version, caller, and internal API** for accountable follow-up.

## 13. `--add-exports`: Exposing Public Types of Unexported Packages

The temporary **`--add-exports`** option uses this syntax:

~~~text
--add-exports=<source-module>/<package>=<target-module>[,<target-module>...]
~~~

Example of a legacy library on the classpath accessing a public class inside an internal JDK package:

~~~bash
java --add-exports=java.base/jdk.internal.misc=ALL-UNNAMED -cp "app.jar" com.acme.Main
~~~

Here **`ALL-UNNAMED`** covers all unnamed modules, typically corresponding to code running on the classpath. If the caller is a named module, specify that exact module name instead of `ALL-UNNAMED`.

**`--add-exports`**:

- Grants normal access to **public types/public members** in the named package when other module rules are met.
- Does not turn private fields into public ones.
- Does not guarantee internal APIs stay unchanged across JDK releases.
- Is not a long-term upgrade strategy.

You may need to pass it to both **`javac` and `java`** if source directly imports an internal API. **`--release`** and exporting internal system packages have specific constraints; do not assume arbitrary flag combinations succeed without error. If new code needs `--add-exports` to compile, revisit the design.

## 14. `--add-opens`: Permitting Deep Reflection per Package

The **`--add-opens`** option uses this syntax:

~~~text
--add-opens=<source-module>/<package>=<target-module>[,<target-module>...]
~~~

A targeted temporary opening of **`java.lang`** for classpath code:

~~~bash
java --add-opens=java.base/java.lang=ALL-UNNAMED -cp app.jar com.acme.Main
~~~

In Section 8's demo, running:

~~~bash
java --add-opens=java.base/java.lang=ALL-UNNAMED StrongEncapsulationDemo
~~~

can allow **`trySetAccessible()`** to succeed for the demonstrated private field on the current implementation.

However, **this illustrates the risk**, not a recommended setup. It opens deep reflection into a core package for **every** unnamed module, potentially exposing it to many unrelated libraries.

If the caller belongs to a named module, prefer targeting that module specifically:

~~~bash
java --add-opens=java.base/java.lang=com.acme.legacy.adapter --module-path mods --module com.acme.app/com.acme.Main
~~~

Module names above are examples; verify the exact calling module and ensure it actually resolves.

**Never use `--add-opens` to fix compile-time imports of internal packages.** It primarily affects runtime reflective access; **`--add-exports`** and public API design are distinct mechanisms.

## 15. Workarounds Must Have Scope Limits and Removal Dates

When blocked by a dependency lacking a compatible release, a temporary workaround may be acceptable only if documented:

| Tracking Field | Required Information |
|---|---|
| Actual failure | Original exception/warning and stack trace |
| Source package | e.g., **`java.base/java.lang`** |
| Module/caller needing access | Named module or `ALL-UNNAMED` |
| Offending dependency | Exact library/agent and version |
| Temporary flag | Scoped **`--add-opens`** or **`--add-exports`** |
| Risk | Opened reflection or unsupported API reliance |
| Owner | Team/vendor responsible for replacement |
| Removal criteria | Compatible dependency release + passing tests |
| Due date | Team-defined release/sprint milestone |

**Avoid** copying mega-lists of JVM options from the Internet opening dozens of JDK packages where nobody knows which ones are still needed. Doing so hides upgrade debt, widens the access surface, and complicates future Java upgrades.

A vital validation step: **test removing one workaround at a time in staging** after upgrading dependencies, run integration tests, and prune flags that are no longer needed.

## 16. Fix by Caller, Not Blindly by Package

Sample error message:

~~~text
java.lang.reflect.InaccessibleObjectException:
Unable to make field private ... accessible:
module java.base does not "opens java.lang" to unnamed module @...
~~~

How to read it:

1. **`module java.base`** is the module owning the member.
2. **`java.lang`** is the package not opened to the caller.
3. **`unnamed module`** shows the caller resides in an unnamed module.
4. The stack trace reveals **which class/library actually invoked `setAccessible`**.
5. Do not assume that class is your application code; it may be a framework, serializer, or agent.

Prioritized remediation path:

1. Identify the exact caller JAR and version.
2. Check for a newer compatible release of the dependency.
3. Remove private-JDK reflection if your application owns the code.
4. If an immediate upgrade is impossible, consider a narrowly scoped **`--add-opens`** to keep the service running.
5. Schedule flag removal in the backlog and re-verify in CI after upgrading.

**Adding `--add-opens` for one package does not guarantee all other reflection will succeed.** The framework may still attempt to open additional packages or rely on techniques restricted by separate rules.

## 17. Mapping Internal APIs to Supported Replacements

| Legacy Dependency / Pattern | Current Alternative | Conditions to Watch |
|---|---|---|
| **`sun.misc.BASE64Encoder/Decoder`** | **`java.util.Base64`** | Choose basic, URL-safe, or MIME per protocol |
| **`sun.misc.Unsafe`** for atomic field ops | **`VarHandle`**, **`AtomicInteger/Long/Reference`**, concurrent collections | Check memory ordering and atomicity |
| **`Unsafe`** for off-heap memory | **`java.lang.foreign.MemorySegment`, `Arena`** | Lifetime, bounds, confinement, native restrictions |
| **`Unsafe`** for byte buffers | **`ByteBuffer`** / **`MemorySegment`** | Capacity, byte order, lifecycle |
| **`sun.misc.Cleaner`** | **`java.lang.ref.Cleaner`** or `AutoCloseable` | `Cleaner` does not replace explicit `close()` |
| **`sun.misc.Signal`** / OS-specific hooks | **`Runtime.addShutdownHook`** where suitable; OS/service manager | No portable 1:1 replacement for arbitrary signals |
| Private `String`/`ArrayList` implementation fields | Public methods, collections, arrays, streams | Never assume internal layout |
| **`jdk.internal.reflect`** to invoke methods/constructors | **Public Reflection API**, **`MethodHandles`**, and public constructors | Never bypass private access improperly |
| Internal crypto/security implementations | **`java.security`**, **`javax.crypto`**, standard X.509 APIs; maintained libraries | Distinguish parsing vs. certificate issuance |
| Internal network/file implementations | **`java.net.http.HttpClient`**, **`java.net`**, **`java.nio.file`** | Verify exact protocols and permissions |
| Internal Unicode/charset helpers | **`java.nio.charset`**, **`java.text.Normalizer`** | Semantics differ; add Unicode tests |
| Internal serialization shortcuts | Public constructors/factories, modern serialization frameworks | Never bypass object invariants |

**Not every internal API has a one-to-one replacement.** Techniques like allocating instances without calling constructors violated program invariants; the lack of a public equivalent signals a need to fix the object-creation model rather than expecting the JDK to provide an identical loophole.

## 18. Example: Replacing `sun.misc.BASE64Encoder` with `Base64`

Supported since Java 8 and still idiomatic in Java 27:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class Base64MigrationDemo {
    public static void main(String[] args) {
        byte[] original = "Hello".getBytes(StandardCharsets.UTF_8);

        String encoded = Base64.getEncoder()
            .encodeToString(original);

        byte[] decoded = Base64.getDecoder()
            .decode(encoded);

        System.out.println(encoded);
        System.out.println(
            new String(decoded, StandardCharsets.UTF_8)
        );
    }
}
~~~

**Distinguish variants:**

- **`Base64.getEncoder`/`getDecoder`** for the basic alphabet.
- **`getUrlEncoder`/`getUrlDecoder`** for the URL/filename-safe alphabet.
- **`getMimeEncoder`/`getMimeDecoder`** for MIME line formatting.

Never assume every Base64 string from a legacy system uses the same alphabet, line wrapping, or padding. When replacing encoders, prepare **test vectors** and verify bidirectional compatibility with existing data and partners.

## 19. `VarHandle` Replaces Atomic Field Operations

Many legacy libraries used `Unsafe` for volatile reads/writes or compare-and-set operations. Java provides the official **`VarHandle`** API in **`java.lang.invoke`**; when only a counter is needed, **`AtomicInteger`** is even simpler.

**File `VarHandleMigrationDemo.java`:**

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleMigrationDemo {
    static final class Counter {
        volatile int value;
    }

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                Counter.class, "value", int.class
            );
        } catch (ReflectiveOperationException failure) {
            throw new ExceptionInInitializerError(failure);
        }
    }

    public static void main(String[] args) {
        Counter counter = new Counter();

        VALUE.setVolatile(counter, 10);

        int previous = (int) VALUE.getAndAdd(counter, 5);

        System.out.println(previous);                    // 10
        System.out.println((int) VALUE.getVolatile(counter)); // 15

        boolean changed = VALUE.compareAndSet(counter, 15, 20);

        System.out.println(changed); // true
        System.out.println((int) VALUE.getVolatile(counter)); // 20
    }
}
~~~

The example obtains a `VarHandle` for a **class owned by the application itself** using a lookup with legitimate access. This is the supported usage pattern, **not** a backdoor to read private `String` fields inside `java.base`.

**`VarHandle` supports multiple memory access modes** (plain/opaque/acquire/release/volatile/atomic), so never swap an `Unsafe` call mechanically for an arbitrary `VarHandle` method. Verify **memory ordering, CAS semantics, field types, and thread-safety requirements**.

If you only need a concurrent counter:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();
counter.incrementAndGet();
System.out.println(counter.get()); // 1
~~~

## 20. FFM API Replaces Eligible Native Memory Access

The **Foreign Function and Memory API** has been official since **JDK 22** (JEP 454) in **`java.lang.foreign`**. It provides deterministic lifetime management for off-heap memory, memory layouts, bounds checking, and typed access.

**File `MemorySegmentMigrationDemo.java`:**

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class MemorySegmentMigrationDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(
                ValueLayout.JAVA_INT
            );

            segment.set(ValueLayout.JAVA_INT, 0, 42);

            int value = segment.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value); // 42
        }
    }
}
~~~

**Advantages over raw `Unsafe` address manipulation:**

- Explicit lifetime scope managed by **`Arena`**.
- Bounds, lifetime, and access-confinement checks.
- Typed read/write semantics via **`ValueLayout`**.
- Clean API support for native interop when needed.

**Do not assume every FFM call requires enabling native access.** Only **restricted methods** carry that requirement, particularly operations linking native code or handling unverified addresses. If an application calls restricted APIs, configure **`--enable-native-access`** specifically per module in accordance with Java 27 guidance.

FFM does not automatically make native code completely safe. When invoking native libraries, still manage ABI, memory lifecycles, threading, OS permissions, and platform-specific tests.

## 21. Do Not Use `Cleaner` Instead of Timely Resource Closing

Some legacy code used **`sun.misc.Cleaner`** or relied on indeterminate cleanup lifecycles. Java offers **`java.lang.ref.Cleaner`**, yet reachability-based cleanup actions **are not guaranteed to run promptly or even before process exit**.

For application-owned resources, prefer **`AutoCloseable` and `try`-with-resources**:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class ResourceLifecycleDemo {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("config.txt");

        try (InputStream input = Files.newInputStream(file)) {
            byte[] firstBytes = input.readNBytes(64);
            System.out.println("Read bytes: " + firstBytes.length);
        }
    }
}
~~~

This example runs only when **`config.txt`** exists; it demonstrates resource lifetimes, not GC-driven file cleanup.

If a library genuinely needs fallback cleanup, **`Cleaner`** can serve as an extra safety net. **Never replace explicit closing of native memory, sockets, files, or database connections with `Cleaner`** when the program knows when they are no longer needed.

## 22. Do Not Use JDK Internal Certificate Implementations

Older libraries sometimes reached into packages like **`sun.security.x509`** to read or build certificate structures. Separate two distinct problems:

**Reading/inspecting X.509 certificates** has public APIs:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

public class CertificateReadDemo {
    public static void main(String[] args) throws Exception {
        Path certificatePath = Path.of("server-cert.pem");

        CertificateFactory factory =
            CertificateFactory.getInstance("X.509");

        try (InputStream input = Files.newInputStream(certificatePath)) {
            X509Certificate certificate =
                (X509Certificate) factory.generateCertificate(input);

            certificate.checkValidity();
            System.out.println(certificate.getSubjectX500Principal());
        }
    }
}
~~~

This example illustrates only **parsing and validity-period checking**. **`checkValidity()` does not verify trust chains, signatures to a trust anchor, hostnames, revocation, or PKI policies**; those require full certificate validation logic such as PKIX, TLS implementations, or libraries with well-defined contracts.

**Creating and signing certificates** is a separate task. Do not assume Java SE provides public equivalents for every internal constructor in **`sun.security.x509`**. Use supported PKI tools or maintained libraries evaluated for your security requirements.

Never add **`--add-exports java.base/sun.security.x509=...`** as a long-term strategy to keep custom certificate generation running.

## 23. Which Reflection Uses Can `MethodHandles` Replace?

**`MethodHandles`** and **`MethodHandles.Lookup`** are official Java APIs for typed method invocation and variable access with explicit linkage contracts. They suit frameworks, adapters, and dynamic invocation tooling.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class MethodHandleDemo {
    public static void main(String[] args) throws Throwable {
        MethodHandle upper = MethodHandles.publicLookup()
            .findVirtual(
                String.class,
                "toUpperCase",
                MethodType.methodType(String.class)
            );

        String result = (String) upper.invokeExact("java");
        System.out.println(result);
    }
}
~~~

The example looks up only a **public method**. **`privateLookupIn`** can obtain a lookup with appropriate privileges into a class in an opened package, yet **it still obeys JPMS rules**. Do not treat `MethodHandles` as an automatic way around strong encapsulation.

**Use `MethodHandles` when genuine dynamic invocation needs exist** and complexity has been weighed. For calling a known public API at compile time, ordinary Java method calls are clearer and easier to maintain.

## 24. Complete Named-Module and Qualified-`opens` Example

Create two application-owned named modules. The domain module exports its public API and opens its model package selectively to the reader module only when necessary.

~~~text
src/
├── com.acme.domain/
│   ├── module-info.java
│   └── com/acme/domain/model/Customer.java
└── com.acme.reader/
    ├── module-info.java
    └── com/acme/reader/Main.java
~~~

**`src/com.acme.domain/module-info.java`:**

~~~java
module com.acme.domain {
    exports com.acme.domain.model;

    // Open model solely to this named module.
    opens com.acme.domain.model to com.acme.reader;
}
~~~

**`src/com.acme.domain/com/acme/domain/model/Customer.java`:**

~~~java
package com.acme.domain.model;

public final class Customer {
    private final String demoMemo;

    public Customer(String demoMemo) {
        this.demoMemo = demoMemo;
    }

    public String publicView() {
        return "customer";
    }
}
~~~

**`src/com.acme.reader/module-info.java`:**

~~~java
module com.acme.reader {
    requires com.acme.domain;
}
~~~

**`src/com.acme.reader/com/acme/reader/Main.java`:**

~~~java
package com.acme.reader;

import java.lang.reflect.Field;
import com.acme.domain.model.Customer;

public final class Main {
    public static void main(String[] args) throws Exception {
        Customer customer = new Customer("demo-only");

        // Use public API: no deep reflection needed.
        System.out.println(customer.publicView());

        // Illustrates access EXPLICITLY granted by the domain module.
        Field field = Customer.class.getDeclaredField("demoMemo");
        field.setAccessible(true);
        System.out.println(field.get(customer));
    }
}
~~~

Compile and run in a terminal with JDK 27:

~~~bash
javac --module-source-path src -d mods src/com.acme.domain/module-info.java src/com.acme.domain/com/acme/domain/model/Customer.java src/com.acme.reader/module-info.java src/com.acme.reader/com/acme/reader/Main.java

java --module-path mods --module com.acme.reader/com.acme.reader.Main
~~~

Output:

~~~text
customer
demo-only
~~~

**Remove the `opens` line** in the domain module, recompile/rerun, and **`setAccessible(true)`** will be blocked while **`publicView()`** still works via `exports`.

This exercise shows the effect of **qualified `opens`** in application-controlled code; **accessing sensitive fields via reflection is not recommended when a public contract already exists**.

If you prefer not opening the package, a cleaner approach is adding a **public accessor** or dedicated DTO for the reader module and removing reflection altogether.

## 25. Mutating `final` Fields via Deep Reflection Is a Separate Issue

Starting in **JDK 26**, the JDK emits warnings when code uses deep reflection to **mutate `final` instance fields** unless the calling module is granted appropriate permission. This rule remains critical in **Java 27**.

**An `opens` package does not guarantee warning-free mutation of `final` fields.**

To uncover libraries or serializers still mutating `final` fields, Java provides:

~~~bash
# Recommended in test environments checking future compatibility.
java --illegal-final-field-mutation=deny -jar application.jar
~~~

Without permission, attempts to mutate a `final` field reflectively are rejected per policy and API rules — for example, **`Field.set`** may throw **`IllegalAccessException`**.

Where immediate replacement is blocked, the launcher offers a controlled option:

~~~bash
# Enable only for a module that genuinely requires this capability.
java --enable-final-field-mutation=com.acme.serialization --module-path mods --module com.acme.app/com.acme.Main
~~~

For classpath code:

~~~bash
java --enable-final-field-mutation=ALL-UNNAMED -jar application.jar
~~~

**This is a temporary permission, not a recommended design direction.** The package holding the `final` field must still meet access/opening requirements. Never grant permission to all unnamed modules just because one legacy library mutates a field.

**`--illegal-final-field-mutation`** supports modes **`allow`, `warn`, `debug`, `deny`**; in Java 27 **`warn`** is the default and **`deny`** by default is planned for a future JDK release. The upgrade goal is updating serializers, DI mappers, or object contracts so they stop mutating `final` fields in violation of language invariants.

## 26. JDK 27 and the Removal Roadmap for `sun.misc.Unsafe`

Do not claim **`sun.misc.Unsafe` has completely vanished in Java 27**. Part of the legacy API remains available via **`jdk.unsupported`**, though many memory-access methods are **deprecated for removal** and emit runtime warnings since JDK 24.

To detect code still calling warned methods, run in a test environment:

~~~bash
java --sun-misc-unsafe-memory-access=debug -jar application.jar
~~~

**`debug`** mode prints warnings with stack traces identifying the caller. For stricter readiness testing:

~~~bash
java --sun-misc-unsafe-memory-access=deny -jar application.jar
~~~

In **`deny`** mode, restricted memory-access calls throw **`UnsupportedOperationException`** per launcher policy.

| Mode | Meaning |
|---|---|
| **`allow`** | Permits affected operations without warnings |
| **`warn`** | Permits and warns of impending restriction per policy |
| **`debug`** | Permits, warns, and prints diagnostic stack traces |
| **`deny`** | Rejects restricted memory-access methods |

**Never set `allow` and declare a library compatible.** It merely hides symptoms of an API slated for removal without proving code will work on future JDKs.

Better plan: adopt newer framework/agent versions, migrate to `VarHandle`/Atomic classes or FFM, verify memory ordering, and add regression tests.

## 27. Native Access Is an Independent Boundary

Alongside strong encapsulation, APIs tied to **JNI** and **restricted FFM methods** enforce **native access restrictions** in modern Java.

Some code paths may require specifying:

~~~bash
java --enable-native-access=com.acme.nativebridge --module-path mods --module com.acme.app/com.acme.Main
~~~

To detect code lacking declared native-access rights during testing:

~~~bash
java --illegal-native-access=deny -jar application.jar
~~~

For classpath code, permissions can be enabled via **`--enable-native-access=ALL-UNNAMED`**, though with broader scope. Isolate native-requiring code into its own module where possible.

**Clearly distinguish the three permissions:**

| Mechanism | What It Governs |
|---|---|
| **`--add-opens`** | Deep reflection across package/module boundaries |
| **`--enable-final-field-mutation`** | Permits specified modules to mutate `final` fields under separate rules |
| **`--enable-native-access`** | Permits restricted native access for a module |

Never expect one flag to resolve the other two restriction types. If a library performs both reflection and JNI calls, you may need to address two independent issues — and prefer **upgrading the library** over opening the entire system.

## 28. Legacy JDK Assumptions That Should Be Retired

While removing internal API dependencies, audit assumptions tied to older JDKs:

- **The system class loader is a `URLClassLoader`**: no longer a valid assumption in modern JDKs.
- **The JDK contains `rt.jar`** holding all core classes: the runtime uses a modular image and **`jrt:`**.
- Classes can be found by scanning **`lib/ext`** or **`java.ext.dirs`**: the extension mechanism has been removed.
- Every package in **`java.base`** allows reflecting into private members.
- Any class loader can be cast to an internal implementation type.
- Merely having a class file present causes its module to auto-resolve and export that package.
- **`--illegal-access=permit`** restores pre-JDK-17 access permissions.
- `SecurityManager` can sandbox plugins: in **JDK 24+ Security Manager is permanently disabled**.
- **`final`** fields can be mutated via reflection without constraints or warnings.

Instead of recreating old mechanisms, use **public `ClassLoader` APIs**, JPMS, module resolution, **`ServiceLoader`**, public SPIs, and OS/process security boundaries.

## 29. Inspecting Module Descriptors and Current Configuration

Before adding flags, identify the **source module, package, and calling module**. Helpful tools include:

~~~bash
# JDK module details:
java --describe-module java.base

# Specific module details:
java --describe-module java.sql

# List modules in the JDK:
java --list-modules

# Analyze module requirements and references:
jdeps --list-deps application.jar

# Inspect jdeps options on the installed version:
jdeps --help
~~~

Commands use placeholder artifacts and may require **`--module-path`** or classpath matching the application.

**Do not assume module reads/exports are the only possible cause.** A class may be missing because of an omitted JAR, split packages across modules, or an unregistered service provider. Distinguish configuration errors from genuine encapsulation errors.

**`module-info.class`** and JAR manifests hold metadata helpful for understanding modules; however, since assignment constraints restrict reading only to assigned lesson files, this article covers the tools educationally without executing them against the current repository.

## 30. Upgrading Libraries: Verify Which Dependency Actually Loads

An error message may name a dependency class, yet updating the version in a build file does not guarantee the runtime artifact changed.

Questions to answer:

1. Which JAR version is actually selected at runtime?
2. Is a transitive dependency pulling in an older version?
3. Are there version conflicts between build, test, and runtime configurations?
4. Does the app include a Java agent, plugin, or separately packaged driver?
5. Do the Docker image and deployment environment still carry an old JAR?
6. Does a newer library require upgrading related libraries or the whole framework?

Example commands to run **inside a team-owned project, not inside the assignment worker**:

~~~bash
# Example for a Gradle project with a wrapper.
./gradlew dependencies --configuration runtimeClasspath

# When suspecting a specific module:
./gradlew dependencyInsight --dependency example-library --configuration runtimeClasspath
~~~

Configuration names may vary across projects and build tools. With Maven, use the corresponding dependency tree and effective dependency management tools.

**Never assume the latest framework release is automatically the right answer**: pick a version compatible with JDK 27, your current platform, plugins, test engines, and build tool, then read the release notes.

## 31. Preparing a Test Matrix for Java 27

Upgrading the JDK is a foundational change. A minimum test suite should cover:

| Test Suite | Goal |
|---|---|
| **Compile tests** | No internal API imports; code matches source/target |
| **Unit tests** | Business behavior, boundary values |
| **Integration tests** | Serialization, ORM, DI, reflection, proxies, database drivers |
| **Module-path tests** | Named-module `reads`/`exports`/`opens` and `ServiceLoader` |
| **Classpath tests** | Legacy unnamed-module behavior if still used |
| **Startup tests** | Spring/app-server/agent startup and static initialization |
| **Runtime smoke tests** | Actual APIs and JARs loaded |
| **JDK diagnostics** | `jdeps` results, runtime warnings, exception traces |
| **Native access tests** | JNI/FFM restricted calls and module permissions |
| **Performance tests** | Startup, throughput, p95/p99, GC, memory |
| **Security tests** | No unnecessary packages/modules opened |

Specifically for reflection errors, pure unit tests may fail to exercise real schema mapping or trigger proxy code paths. Include integration tests covering **workflows that actually execute reflection**.

If the application runs on a **custom `jlink` runtime image**, also verify included modules, `services`/`provides`, and runtime configs; a missing-module error differs from a deep-reflection error.

## 32. Compiling Against the Chosen Public API Surface

**`javac --release`** verifies source language level, classfile target, and supported public API surface for the chosen release. For example, building for JDK 27:

~~~bash
javac --release 27 -d out src/com/acme/Main.java
~~~

This command is illustrative; substitute real source files when applying it.

If the project must run on a JDK older than Java 27, choose **`--release` for the lowest supported version** and run corresponding runtime tests. **Compiling with JDK 27 does not automatically make bytecode runnable on JDK 21.**

**Do not use `--add-exports` as a default way to make new code compile.** Accessing internal system packages can conflict with **`--release`** goals: refactor the API or pick a supported target.

**Source**, **binary**, and **behavioral** compatibility are three distinct layers; successful compilation does not prove runtime will be free of reflection, module-access, or behavioral issues.

## 33. Quality Gates in CI

A migration pipeline can include:

~~~mermaid
flowchart TD
    A["Source + locked dependencies"] --> B["Compile / --release"]
    B --> C["jdeps --jdk-internals"]
    C --> D["Unit + integration tests"]
    D --> E["Java 27 runtime tests"]
    E --> F["Native / final / Unsafe strict-mode checks"]
    F --> G["Review temporary flags"]
    G --> H["Artifact and deployment approval"]
~~~

Principles:

- **Never rely solely on `jdeps`'s exit code to conclude no internal APIs are used.** Archive and inspect the dependency report; build CI rules around actual tool data.
- **`deny` modes** for readiness testing intentionally fail broken workloads; run them in test environments, never enable them abruptly in production.
- Log warnings/stack traces alongside build IDs to pinpoint responsible libraries.
- Maintain an allowlist of approved **`--add-opens`/`--add-exports`** flags and flag any newly introduced ones lacking justification.
- Verify **JDK vendor/version**, not just the compiler's major Java number.
- Run tests under production-equivalent conditions: classpath/module path, Java agents, containers, and JVM options.

**Desired outcome:** for every warning or internal dependency, the team knows how to reproduce it, who owns it, the replacement plan, and criteria for removing the workaround.

## 34. Security Trade-Offs of Opening Packages

JVM flags that open packages can restore service availability, yet simultaneously **weaken encapsulation boundaries**.

Risks include:

- External code can read or manipulate private state never meant as API.
- Libraries may grow even more coupled to unstable implementation details.
- **`ALL-UNNAMED`** grants access to numerous unrelated JARs simultaneously.
- Configuration drift across local, CI, and production causes unexpected failures.
- As the JDK tightens integrity constraints (like `final` mutation), old `opens` flags become insufficient.
- Tracking vulnerabilities or swapping dependencies grows harder when internal access is normalized.

**Mitigating risks:**

1. Use qualified `opens` in **`module-info`** for code you own.
2. When launch flags are unavoidable, specify exact packages and target modules where possible.
3. Never open core packages merely to silence an uninvestigated test failure.
4. Record owners, deadlines, and dependent versions.
5. Remove workarounds promptly once compatible library releases arrive.
6. Rely on public APIs, validation, and process/OS boundaries for security isolation.

**JPMS does not replace OS privileges.** An untrusted library must never run inside the same high-privilege process expecting module encapsulation to sandbox all its behavior.

## 35. Sample Migration Scenario from Legacy Java to Java 27

Suppose an e-commerce application exhibits three symptoms:

- A serialization framework throws **`InaccessibleObjectException`** on `java.base/java.lang`.
- A caching library calls **`sun.misc.Unsafe`** and emits runtime warnings.
- An older serializer attempts to mutate a **`final` field**.

**Phase 1 — Inventory and baseline**

~~~text
Old JDK / JDK 27:
  source version, binary target, dependencies,
  java agents, containers, flags, test coverage.
~~~

Run `jdeps`, inspect runtime logs, and identify exact artifacts.

**Phase 2 — Purposeful changes**

- Upgrade the serialization framework to a release with a Java-27-compliant code path.
- Replace the caching library or adapter using `Unsafe` with one backed by `VarHandle`.
- Switch DTO deserialization to constructor/record factories rather than mutating `final` fields.
- If an internal component needs metadata access, add **public accessors** or qualified `opens` on an application-owned package.

**Phase 3 — Temporary bridge (if mandatory)**

Keep one flag opening the exact required package so the system stays operational while awaiting a vendor fix. File a tracking ticket and test behavior when removing the flag. Avoid deploying broad, unexplained `--add-opens` sets.

**Phase 4 — Readiness tests**

- Run Java 27 with realistic application settings.
- Run tests with **`--sun-misc-unsafe-memory-access=deny`**.
- Run tests with **`--illegal-final-field-mutation=deny`**.
- If native libraries exist, run tests with **`--illegal-native-access=deny`**.
- Inspect `jdeps` results and reflection flows with realistic data.

**Phase 5 — Operations**

Compare startup, latency, GC, resource consumption, and error rates before and after. Confirm no unowned package-opening flags remain and deployment docs reflect the new JDK.

## 36. How to Read Typical Upgrade Errors

| Error or Warning | Accurate Diagnosis | Priority Step |
|---|---|---|
| **`does not export p to m`** | Public type in `p` is not exported | Fix API/module contract; replace internal API |
| **`does not opens p to m`** | Deep reflection into `p` is blocked | Upgrade framework, add public accessors, qualified `opens` |
| **`InaccessibleObjectException`** | `setAccessible` violates JPMS | Identify caller and package |
| **`IllegalAccessError`** | Binary linkage lacks required access | Check `exports`, `reads`, and binary/runtime artifacts |
| **`ClassNotFoundException`** | Loader cannot locate class | Check classpath, module path, artifacts |
| **`NoClassDefFoundError`** | Class missing or static initialization failed | Find root cause; do not just add `opens` |
| **`NoSuchMethodError`** | Binary API mismatch | Align dependencies and JDK versions |
| **`UnsupportedClassVersionError`** | Bytecode target newer than runtime | Run matching JDK or adjust `--release` |
| Warning about **`sun.misc.Unsafe`** | Unsupported memory operation still active | Locate caller; upgrade/replace API |
| Warning about **`final` field mutation** | Serializer/ORM mutating `final` field | Constructor/factory or newer library release |
| **`IllegalCallerException`** in native `deny` mode | Module lacks restricted native-access permission | Evaluate FFM/JNI and scoped permissions |
| **`UnsupportedOperationException`** in `Unsafe` `deny` mode | Restricted memory-access method invoked | Replace with `VarHandle`/FFM |

Never ignore **the first stack trace**: during cascading initialization failures, later exceptions are often mere consequences of the initial failure.

## 37. Exercise 1: Classify the Cases

Decide between **replace API**, **`exports`**, **`opens`**, or **fix dependency**, with reasoning:

1. Application code calls **`sun.misc.BASE64Encoder`**.
2. A legacy library tries to read a private field of `String`.
3. A domain module wants a report module to call a public class in its `api` package.
4. A framework needs reflection into a private field of a domain-owned entity.
5. The team uses **`sun.misc.Unsafe.getAndAddInt`**.
6. A Java agent mutates a `final` field of a DTO during initialization.
7. **`NoClassDefFoundError`** occurs after swapping JDKs without any `opens` error.
8. A plugin JAR is read solely through `ServiceLoader` via a public interface.

**Self-assessment guidance:** for 1 and 5, pick stable replacement APIs; for 2 and 6, upgrade the library and object model; for 3, use `exports`; for 4, consider public accessors or qualified `opens`; for 7, investigate dependencies/initialization; for 8, check service descriptors and module resolution without granting gratuitous permissions.

## 38. Exercise 2: Diagnostics with `jdeps`

On **a sample project you are permitted to inspect**:

1. Build the artifact using the project's existing workflow.
2. Run **`jdeps --jdk-internals`** on the main JAR.
3. Re-run with **`--class-path`** containing dependencies and **`--multi-release`** as needed.
4. Classify findings into **team-owned code** vs. **third-party code**.
5. Map each internal package to a public replacement API.
6. List cases `jdeps` cannot detect, such as string-based reflection.
7. Run integration tests on Java 27 and compare against `jdeps` findings.

**Do not modify unrelated files in exercises while executing inside an assignment worker.** Those commands are intended for learners in their own practice environment.

## 39. Exercise 3: Testing Module Encapsulation

Using the two-module example from Section 24:

1. Run while the `model` package has **`opens ... to com.acme.reader`**.
2. Remove `opens`, recompile, and rerun.
3. Observe **`InaccessibleObjectException`** while the public method still succeeds.
4. Add a public accessor for the required data and eliminate deep reflection completely.
5. Leave `opens` removed and verify the application still runs.
6. Explain why **`exports`** alone does not expose private fields.

If testing command-line workarounds, do so inside a controlled demo and **never** carry experimental flags blindly into production.

## 40. Exercise 4: Testing `final`-Field and Native Restrictions

In a sample application or test library:

- Check whether libraries mutate `final` fields reflectively; run **`--illegal-final-field-mutation=deny`** to test readiness.
- With the FFM API, distinguish ordinary safe `MemorySegment` operations from **restricted native methods**.
- If JNI or restricted FFM access exists, test with **`--illegal-native-access=deny`** and grant selective permissions only when genuinely needed.
- If legacy `Unsafe` is present, pinpoint callers using **`--sun-misc-unsafe-memory-access=debug`**, then test **`deny`** in a test environment.
- Identify precisely which restrictions cannot be solved by **`--add-opens`** alone.

The objective is finding code that must be fixed, not cultivating further reliance on special permissions.

## 41. Pre-Production Checklist for Java 27

- [ ] Identified target Java version, vendors, and deployment environments.
- [ ] Know exact provenance of build artifacts and runtime dependencies in use.
- [ ] Ran **`jdeps --jdk-internals`** on all relevant JARs.
- [ ] Accounted for multi-release JARs, plugins, agents, and transitive dependencies.
- [ ] Tested dynamic reflection paths invisible to `jdeps`.
- [ ] Distinguished Java SE public, documented JDK-specific, and internal APIs.
- [ ] No new code imports JDK internal packages.
- [ ] Replaced legacy Base64 with **`java.util.Base64`**.
- [ ] Evaluated `VarHandle`/Atomic classes for atomic operations and FFM for native memory.
- [ ] Did not use **`--illegal-access`** as a compatibility fix.
- [ ] Know exactly when **`exports`** vs. **`opens`** is needed.
- [ ] Preferred public accessors/factories before adding deep reflection.
- [ ] Any temporary **`--add-exports`/`--add-opens`** flag has a documented caller, owner, and deadline.
- [ ] Avoided copying broad `ALL-UNNAMED` flag lists from the Internet.
- [ ] Did not treat `opens` as unrestricted permission to mutate `final` fields.
- [ ] Checked `final`-field mutation warnings and **`deny`** behavior in tests.
- [ ] Checked **`sun.misc.Unsafe`** memory-access methods, including warnings and `deny`.
- [ ] Verified native access separately when using JNI/restricted FFM operations.
- [ ] Reviewed module descriptors, startup layers, and service discovery.
- [ ] Executed unit, integration, reflection, serialization, module-path, and smoke tests.
- [ ] Verified source/binary/runtime compatibility, not just compilation success.
- [ ] Measured startup/performance/memory against baseline under identical workloads.
- [ ] Reviewed private data and security implications of `opens`/`exports`.
- [ ] Prepared rollback plans, release notes, and post-deployment error monitoring.
- [ ] Removed workaround flags that are no longer needed.
- [ ] Built no new sandboxes on the disabled Security Manager.

**Conclusion:** A successful Java 27 upgrade does not mean "opening enough packages until errors vanish." Strong encapsulation is an engineering contract protecting JDK implementation details. The sustainable upgrade path is **adopting supported APIs, updating libraries, scoping module permissions explicitly, testing at runtime, and retiring workarounds on schedule**. Flags like **`--add-opens`** or **`--add-exports`** are scoped, temporary measures — never long-term guaranteed public APIs.

## References

- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): Java 27 upgrade guidance and compatibility changes.
- [Oracle JDK 27 — Migrating from JDK 8 to Later Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): strong encapsulation, `--add-opens`/`--add-exports`, `Unsafe`, native access, and `final` fields.
- [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): scanning JDK internal dependencies with `jdeps` and limits of static analysis.
- [Oracle JDK 27 — Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html): warnings and permissions for mutating `final` instance fields.
- [Oracle JDK 27 — java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--add-opens`, `--add-exports`, `--enable-final-field-mutation`, `--enable-native-access`, and `deny` modes.
- [Oracle JDK 27 — jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): `--jdk-internals`, `--multi-release`, classpath/module path.
- [Java SE 27 — AccessibleObject](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `canAccess`, `trySetAccessible`, `setAccessible`, and JPMS boundaries.
- [Java SE 27 — VarHandle](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): supported memory access modes.
- [Java SE 27 — MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html), [Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): foreign memory and segment lifetimes.
- [Java SE 27 — Base64](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Base64.html): basic, URL-safe, and MIME variants.
- [Java SE 27 — MethodHandles](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html): lookup and reflective invocation.
- [JEP 261 — Module System](https://openjdk.org/jeps/261): module system, `exports`/`opens`, and migration flags.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): strong encapsulation.
- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471): rationale for replacing `Unsafe`.
- [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498): warnings and `warn`/`debug`/`deny` modes.
- [JEP 500 — Prepare to Make final Mean Final](https://openjdk.org/jeps/500): integrity by default and restricting `final`-field mutation.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): official FFM API.
