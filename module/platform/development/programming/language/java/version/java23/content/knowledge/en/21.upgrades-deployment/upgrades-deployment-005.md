# Detecting Internal APIs and Migrating to Public APIs

A Java application may run reliably for years while still depending on internal JDK classes, fields, or methods. These dependencies commonly appear in high-performance libraries, frameworks, bytecode tools, agents, serializers, or native code. Upon upgrading the JDK, they may fail to compile, be blocked by the module system, emit warnings, or be removed.

The goal of migration is to locate such dependencies, determine accurately whether they belong to the JDK, a public JDK API, or a third-party library, and replace them with APIs that carry an explicit support contract. With JDK 27, key replacements include `VarHandle`, the Foreign Function & Memory API, the Class-File API, `MethodHandles.Lookup`, and standard Java SE APIs.

## 1. Distinguishing Public APIs, JDK APIs, and Internal APIs

Do not conclude an API is internal solely from its package name. Inspect the module owning the package, whether the package is exported, whether API documentation is public, and whether the JDK commits to supporting that API.

| Group | Examples | Contract and Handling |
| --- | --- | --- |
| Java SE public API | `java.lang.invoke.VarHandle`, `java.nio.file.Files`, `java.util.Base64` | Standard Java SE API; prefer whenever requirements can be met |
| Public JDK-specific API | Some packages exported in `jdk.*` modules, e.g., `com.sun.management` | Documented and provided by the JDK, though not guaranteed on every Java SE implementation; use only when accepting dependency on a specific JDK |
| JDK internal API | `jdk.internal.*`, unexported internal packages, JDK implementation classes | No public compatibility contract; may change or be removed between releases; must eliminate the dependency |
| Critical internal API retained for compatibility | `sun.misc.Unsafe` in module `jdk.unsupported` | Still accessible in JDK 27, but not a supported API; memory-access methods are deprecated for removal with runtime warnings |
| Third-party API | `org.objectweb.asm`, `net.bytebuddy`, `com.google.*` | Not JDK internal merely because of package name; check vendor version, license, compatibility, and docs |

JDK 27 distinguishes Java SE APIs from JDK APIs. Java SE APIs are defined in modules whose names start with `java`; JDK-specific APIs reside in modules whose names start with `jdk` and are not necessarily provided by every Java SE implementation. An exported JDK-specific API with Javadoc is still different from an unexported implementation detail.

Packages `sun.*`, `jdk.internal.*`, and some `com.sun.*` are indicators to investigate. However, not every package named `com.sun` is internal. Use module descriptors, Javadoc, and `jdeps` output to classify rather than applying package-naming rules mechanically.

## 2. Strong Encapsulation Since JDK 17

The Java Platform Module System was introduced in JDK 9. From JDK 9 to JDK 16, the JDK permitted certain illegal reflective accesses to ease migration while emitting warnings. JEP 403 made strong encapsulation the default in JDK 17: internal JDK packages are no longer automatically open to external code.

Common consequences:

- Source code referencing an unexported internal type may fail to compile.
- Access to a type or member not exported by its module may fail at linkage or runtime.
- Reflection using `setAccessible(true)` to access non-public members of encapsulated `java.*` packages may throw `InaccessibleObjectException`.
- Older libraries may run on JDK 8 yet fail when running on JDK 17 or later.

Strong encapsulation does not mean all `sun.*` packages disappeared. Oracle explicitly notes that `sun.misc` and `sun.reflect` were not strongly encapsulated in the same way as `java.*` packages; `sun.misc.Unsafe` remains present for compatibility. However, accessibility does not equate to a support commitment or guarantee of future existence.

### `--illegal-access` Is Obsolete

The options `--illegal-access=permit`, `warn`, `debug`, and `deny` belonged to the JDK 9–16 transition period. Since JDK 17, `--illegal-access` is obsolete and no longer opens internal packages. When running JDK 17 or later, this option only emits a warning and does not restore the old behavior.

### Distinguishing `--add-exports` and `--add-opens`

These two options remain for limited migration support:

| Option | Permits | Does Not Permit |
| --- | --- | --- |
| `--add-exports module/package=target` | Code in target module to access `public` types and members of the exported package | Does not grant reflective access to private fields or methods |
| `--add-opens module/package=target` | Deep reflection into non-public members of the opened package | Does not make the package exported at compile time |

Syntax examples:

```bash
# Allow code in the application module to access public types of the package.
java '--add-exports=java.base/<internal-package>=com.example.app' -m com.example.app/com.example.Main

# Allow deep reflection from the application module into the package.
java '--add-opens=java.base/<package>=com.example.app' -m com.example.app/com.example.Main
```

Replace the placeholders above with the actual identified modules and packages. Do not copy a broad flag like `ALL-UNNAMED` into production without understanding what privileges all code on the classpath will receive.

`--add-exports` and `--add-opens` should only serve as temporary bridges for legacy dependencies that cannot yet be replaced. They do not convert internal APIs into supported APIs. When the JDK changes or a package is removed, the application can still break.

## 3. Using `jdeps --jdk-internals` to Find Dependencies in Bytecode

`jdeps` analyzes dependencies of class files, directories, and JARs. On JDK 27, `--jdk-internals` (shorthand `-jdkinternals`) finds class-level dependencies on JDK internal APIs.

Check a single JAR:

```bash
jdeps --jdk-internals application.jar
```

Check both classpath dependencies and transitively referenced dependencies:

```bash
jdeps --jdk-internals \
  --recursive \
  --class-path "lib/*" \
  application.jar
```

If the JAR is a multi-release JAR, specify the version to analyze:

```bash
jdeps --jdk-internals \
  --multi-release 27 \
  --recursive \
  --class-path "lib/*" \
  application.jar
```

On Windows, multiple classpath entries use semicolons (`;`); on Linux/macOS they use colons (`:`). Quote paths containing wildcards so the shell does not expand them improperly.

`jdeps` also accepts paths to class files or class directories:

```bash
jdeps --jdk-internals build/classes/java/main
jdeps --jdk-internals build/classes/java/main/com/example/LegacyAdapter.class
```

Output identifies the referenced internal class, the JAR or class containing the dependency, and sometimes suggests a replacement API. Oracle's historical example is replacing `sun.misc.BASE64Encoder` with `java.util.Base64`.

### Understanding `jdeps` Limitations

`jdeps` analyzes dependencies identifiable from class files. This is an essential step, not a complete inventory. It may miss:

- Reflection looking up classes/members by string, e.g., `Class.forName("jdk.internal...")`.
- `MethodHandles.Lookup`, `privateLookupIn`, `getDeclaredField`, `setAccessible`, or `trySetAccessible` used to resolve members dynamically.
- Class or method names concatenated from strings at runtime.
- Runtime-generated bytecode, dynamically loaded plugins, agents, or network-loaded code.
- Internal API access inside native libraries or through JNI.
- Non-internal APIs that are deprecated for removal, if outside the internal set `jdeps` checks.

Therefore, never treat an empty `jdeps` report as sole proof that the application has no risky dependencies.

## 4. Scanning Source Code and Dynamic Access Paths

Combine `jdeps` with searches across source code, build configurations, and packaged libraries. Example using ripgrep:

```bash
rg -n "jdk\.internal\.|sun\.misc\.|sun\.reflect\.|com\.sun\." src test
rg -n "Unsafe|setAccessible|trySetAccessible|privateLookupIn|Class\.forName|getDeclared(Field|Method|Constructor)" src test
rg -n -e "--add-exports|--add-opens|--illegal-access|sun-misc-unsafe-memory-access" .
```

Patterns only produce a review list. A `com.sun.*` match may be a public JDK API; an `Unsafe` match may be in a comment or third-party library. Open the code and verify the actual class loaded.

Also inspect:

- `module-info.java`, `MANIFEST.MF`, launcher configurations, and deployment scripts.
- Maven/Gradle dependency trees, build plugins, annotation processors, code generators, and test fixtures.
- Java agents, instrumentation agents, profilers, mocking frameworks, serializers, and ORMs.
- Service provider configurations in `META-INF/services`.
- Reflection configurations, native-image metadata, or framework configuration files.
- Nested JARs in fat JARs, plugin directories, and libraries loaded by custom extension mechanisms.

Analyze both direct and transitive dependencies. If an internal API lives in a third-party library, prefer upgrading the library to a migrated version. Avoid patching bytecode yourself or copying internal JDK implementations into your application.

You can supplement with `jdeprscan` to find deprecated Java SE APIs, especially those deprecated for removal:

```bash
jdeprscan --for-removal --class-path "lib/*" application.jar
```

`jdeprscan` and `jdeps --jdk-internals` have different scopes. `jdeprscan` scans for deprecated APIs defined in Java SE; it does not replace finding JDK internal APIs and does not report deprecated APIs of third-party libraries. Use both tools as complementary checks rather than merging their findings into one dependency category.

## 5. Checking `sun.misc.Unsafe` Usage on JDK 27

`sun.misc.Unsafe` is a critical internal API historically used by many frameworks for memory operations, field offsets, atomic updates, and native memory. The class still exists in JDK 27, but is not a supported API for new applications.

Milestones to distinguish:

| JDK | JEP | Change |
| --- | --- | --- |
| JDK 9 | JEP 193 | Introduced VarHandle, standard API for variable access, atomic operations, and memory ordering; `sun.misc.BASE64Encoder`/`BASE64Decoder` removed, replaced by `java.util.Base64` |
| JDK 11 | — | `sun.misc.Unsafe.defineClass` removed; use `MethodHandles.Lookup.defineClass` |
| JDK 15–17 | JEP 371 | Hidden Classes introduced in JDK 15; `sun.misc.Unsafe.defineAnonymousClass` removed in JDK 17, replaced by `Lookup.defineHiddenClass` |
| JDK 17 | JEP 403 | Strong encapsulation became default; certain critical internal APIs like `sun.misc.Unsafe` remained exceptions |
| JDK 22 | JEP 454 | Foreign Function & Memory API became stable; `Unsafe.shouldBeInitialized` and `ensureClassInitialized` removed; `park`/`unpark`, `getLoadAverage`, and fence methods deprecated for removal |
| JDK 23 | JEP 471 | Memory-access methods of `sun.misc.Unsafe` terminally deprecated for removal |
| JDK 24 | JEP 498 | JVM emits a runtime warning on first call to `sun.misc.Unsafe` memory-access methods |
| JDK 24 | JEP 472 | Warnings introduced for native access via JNI; FFM restricted operations also subject to native-access restrictions |
| JDK 27 | — | Methods remain present but unsupported/deprecated for removal; launcher provides `warn`, `debug`, `deny` modes |

Do not state that the entire `sun.misc.Unsafe` class was removed in JDK 27. What JEP 471 and JEP 498 target are the memory-access methods; other helper methods have their own deprecation/removal histories. Read the exact Javadoc and release notes of the specific method rather than generalizing the status of the whole class.

### Enabling Warnings and Deny Mode

JDK 27 provides the option:

```bash
java --sun-misc-unsafe-memory-access=debug -jar application.jar
```

Supported values:

| Value | Behavior |
| --- | --- |
| `allow` | Permits memory-access methods without warning |
| `warn` | Permits and emits a warning on first use; this is the default |
| `debug` | Permits and emits warnings with stack traces to locate call sites |
| `deny` | Rejects memory-access methods with `UnsupportedOperationException` on every call |

After addressing warnings, run the test suite in deny mode:

```bash
java --sun-misc-unsafe-memory-access=deny -jar application.jar
```

Deny mode is a strong migration check useful in CI or staging. It only checks the group of memory-access methods controlled by this option; it does not replace `jdeps`, source scans, or reflection tests. Do not use `allow` as a permanent fix solely to suppress warnings.

## 6. Choosing Replacement APIs by Intent, Not by Method Name

`Unsafe` bundles many low-level capabilities. No single API replaces all of them. Identify the operation actually needed and select the appropriate API.

| Old Need | Supported API to Consider | Migration Notes |
| --- | --- | --- |
| Read/write field or array element by offset | `VarHandle` | Use strongly typed handles with explicit coordinates; do not compute byte offsets manually |
| Volatile read/write, CAS, compare-and-exchange, atomic add | `VarHandle` or `java.util.concurrent.atomic` | Choose access mode matching memory semantics; do not replace CAS with get/set pairs |
| Memory fences | Fence methods on `VarHandle` | Choose `acquireFence`, `releaseFence`, `fullFence`, `loadLoadFence`, or `storeStoreFence` per actual ordering needed; do not map by name alone |
| Allocate, read/write, copy, or free native memory | FFM: `Arena`, `MemorySegment`, `ValueLayout` | Manage lifetime, bounds, alignment, and thread access |
| Call native functions | FFM: `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MethodHandle` | Verify ABI, native libraries, and native-access restrictions |
| Read, generate, or transform class files | Class-File API (`java.lang.classfile`) | Standard API since JDK 24; do not use `jdk.internal.org.objectweb.asm` |
| Define a class in a runtime package | `MethodHandles.Lookup.defineClass` | Lookup needs PACKAGE access; class bytes must share the package |
| Create helper class without ordinary binary name | `MethodHandles.Lookup.defineHiddenClass` | Fits hidden-class semantics only; not a general replacement for every ClassLoader |
| Initialize a class | `MethodHandles.Lookup.ensureInitialized` | Requires a lookup with access to the class |
| Park/unpark threads | `LockSupport.park` and `LockSupport.unpark` | Must recheck condition in a loop because `park` may return spuriously |
| Base64 | `java.util.Base64` | Standard API since Java 8 |
| Instantiate without running constructor | Constructor, factory, or `MethodHandles.Lookup.findConstructor` | No safe general replacement for intentionally bypassing constructors |

## 7. Using VarHandle for Field Access and Atomic Operations

VarHandle was introduced in JDK 9 under JEP 193. It is a strongly typed reference to a field, array element, or component of an off-heap data structure. Access modes include plain, opaque, acquire/release, volatile, compare-and-set, compare-and-exchange, and numeric/bitwise atomic updates.

Example replacing obtaining object field offsets and updating via Unsafe:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Counter {
    private int value;

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                Counter.class, "value", int.class
            );
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int incrementAndGet() {
        return (int) VALUE.getAndAdd(this, 1) + 1;
    }

    int readVolatile() {
        return (int) VALUE.getVolatile(this);
    }
}
```

`VarHandle` eliminates storing and passing raw object offsets. Field types and access coordinates are checked via access mode types. For `private` fields, create the handle inside a class with appropriate access and keep the handle within trusted scope; do not hand out handles capable of reading/writing private fields to untrusted code.

If you only need standard counters or reference atomics, `AtomicInteger`, `AtomicLong`, `AtomicReference`, and classes in `java.util.concurrent.atomic` are often easier to read. Use VarHandle when direct field/array access, explicit memory ordering control, or low-level data structures are needed.

### Do Not Replace Raw Offsets with Another Magic Number

`Unsafe.objectFieldOffset`, `arrayBaseOffset`, and `arrayIndexScale` were often used to compute data locations manually. For the Java heap, operate through fields, arrays, or VarHandles. The JVM can change object layouts, compressed references, and data arrangement; raw offsets are not a stable contract of the Java object model.

## 8. Using Foreign Function & Memory API for Native Memory

The FFM API has been stable since JDK 22 under JEP 454. Two key abstractions are:

- `MemorySegment`: represents a contiguous region of memory, either on the Java heap or off-heap.
- `Arena`: manages the lifetime and per-thread accessibility of native memory segments.

Example allocating native memory, reading/writing, and freeing automatically:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_LONG);

            segment.set(ValueLayout.JAVA_LONG, 0, 42L);
            long value = segment.get(ValueLayout.JAVA_LONG, 0);

            System.out.println(value);
        }
        // Arena closes: segment becomes invalid and native memory is freed.
    }
}
```

`Arena.ofConfined()` restricts segment access to the thread owning the arena. If a segment must be shared across threads, choose a shared arena and design proper synchronization. Do not use the global arena for allocations that require bounded deallocation because memory in the global arena is never freed.

FFM provides spatial safety (checking out-of-bounds access) and temporal safety (preventing access to a segment after its arena has closed). This is a key difference from Unsafe's raw pointers and native addresses. Nevertheless, FFM does not automatically make all native algorithms safe: you must choose the right layout, alignment, byte order, ABI, and lifetime.

### Copying and Calling Native Functions

`MemorySegment.copyFrom(...)` or `MemorySegment.copy(...)` overloads handle bulk copying between segments. `Linker`, `SymbolLookup`, and `FunctionDescriptor` allow linking foreign functions and calling them via `MethodHandle`, avoiding JNI for appropriate cases.

When calling native functions or using restricted FFM operations, comply with JDK 27 native-access restrictions. Enable native access for the exact deployed module, then run tests in deny mode to catch modules still performing ungranted native access:

```bash
java \
  --enable-native-access=com.example.app \
  --illegal-native-access=deny \
  -m com.example.app/com.example.Main
```

`--illegal-native-access=warn` is the default in JDK 27; `deny` throws `IllegalCallerException` for unpermitted native access. Do not use `ALL-UNNAMED` if only one module needs permission. This is a dedicated native-access check and does not replace `--sun-misc-unsafe-memory-access=deny`.

## 9. Using Class-File API Instead of Internal Implementations

Some frameworks previously used `jdk.internal.org.objectweb.asm` or other internal classes to parse, generate, or transform bytecode. These are JDK implementation details and not the public ASM API.

The Class-File API in package `java.lang.classfile` was standardized in JDK 24 under JEP 484. On JDK 27, the public API supports parsing, generating, and transforming class files. Example reading class bytes into a model:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] bytes = Files.readAllBytes(Path.of("Example.class"));
ClassModel model = ClassFile.of().parse(bytes);

System.out.println(model.thisClass().asInternalName());
System.out.println("Methods: " + model.methods().size());
```

The API models classes, fields, methods, attributes, and bytecode as immutable models/elements. Parsing is lazy, so only accessed parts need to be decoded. The Class-File API fits when building class-file analysis or transformation tools without depending on internal JDK implementations.

Distinguish two responsibilities:

- **Class-File API** reads, generates, or transforms bytecode.
- **`MethodHandles.Lookup.defineClass` / `defineHiddenClass`** defines a class in the JVM from class bytes.

If a framework needs to create an ordinary class in the same runtime package, `Lookup.defineClass` may fit. If a helper class not discoverable by normal binary name is needed, look at `defineHiddenClass`. These APIs have specific access requirements and semantics; they are not drop-in replacements for every usage of `Unsafe.defineClass` or anonymous classes.

If the application uses the third-party ASM library (`org.objectweb.asm`), that is a separate dependency, not a JDK internal API. You can continue using a vendor-supported version or migrate to the Class-File API when features and ecosystem support meet requirements.

## 10. Other Replacement Standard APIs

Not every internal dependency needs VarHandle, FFM, or Class-File API. Many standard APIs are already available:

| Internal / Old API | Standard API to Use | Notes |
| --- | --- | --- |
| `sun.misc.BASE64Encoder` / `BASE64Decoder` | `java.util.Base64` | Provides basic, URL, and MIME encoders/decoders |
| `Unsafe.park` / `Unsafe.unpark` (deprecated for removal since JDK 22) | `LockSupport.park` / `LockSupport.unpark` | Used in synchronization primitives; must recheck condition in a loop after `park` |
| `Unsafe.loadFence`, `storeFence`, `fullFence` (deprecated for removal since JDK 22) | `VarHandle` fence methods | Choose `acquireFence`, `releaseFence`, `fullFence`, `loadLoadFence`, or `storeStoreFence` after checking ordering; prefer acquire/release access modes when suitable |
| `Unsafe.ensureClassInitialized` (removed JDK 22) | `MethodHandles.Lookup.ensureInitialized` | Requires a lookup with access to the class |
| `Unsafe.defineClass` (removed JDK 11) | `MethodHandles.Lookup.defineClass` or dedicated class loader | Lookup needs PACKAGE access and class bytes in the same package |
| `Unsafe.defineAnonymousClass` (removed JDK 17) | `MethodHandles.Lookup.defineHiddenClass` | Hidden classes lack normal binary names; consider unloading and nest access |
| `sun.misc.BASE64Encoder` / `BASE64Decoder` (removed JDK 9) | `java.util.Base64` | Use basic, URL, or MIME encoder/decoder as required |
| `Unsafe.getLoadAverage` (deprecated for removal since JDK 22) | `OperatingSystemMXBean.getSystemLoadAverage()` | Value may be negative if the OS does not provide load average |

Some operations have no exact replacement. For example, `Unsafe.allocateInstance` intentionally creates an object without invoking a constructor. Do not replace it with reflection or method handles just to keep bypassing object invariants. Fix the design to use constructors, factories, builders, or a supported serialization abstraction. If special semantics are genuinely required, prove correctness and re-evaluate the architecture rather than hunting for another internal API.

## 11. Do Not Confuse JDK Internal APIs with Third-Party Libraries

For example, `org.objectweb.asm` is the standalone ASM library; `net.bytebuddy` is the Byte Buddy library. They are not internal APIs simply because they manipulate bytecode or reflection. Conversely, `jdk.internal.org.objectweb.asm` is the JDK-bundled copy of ASM and carries no public contract.

When a dependency is found:

1. Determine whether the class comes from a JDK module, an application module, or a third-party JAR.
2. Check whether the package is exported in its module descriptor.
3. Check Javadoc and the vendor's compatibility policy.
4. For third-party libraries, check release notes and versions supporting JDK 27.
5. For internal JDK APIs, eliminate the dependency or migrate to the corresponding public API.

Do not replace an internal dependency with a third-party library without assessing licensing, security updates, support lifecycle, and compatibility. The goal is a clear contract, not just renaming packages.

## 12. Inventory-Driven Migration Plan

Create an inventory to track every finding:

| Field | What to Record |
| --- | --- |
| Dependency | Class, method, field, or package used |
| Origin | JDK module, application code, or third-party artifact |
| Detection | `jdeps`, source scan, reflection scan, runtime warning, or test |
| Caller | Class/call site and feature requiring the dependency |
| Risk | Compile failure, runtime access failure, deprecation/removal, behavior change |
| Replacement | VarHandle, FFM, Class-File API, MethodHandles, or other standard API |
| Owner | Team or vendor responsible for the change |
| Target version | Library/JDK version containing the migration |
| Verification | Unit/integration tests, JDK 27 runtime, and deny-mode results |
| Temporary flags | Whether `--add-exports`, `--add-opens`, or Unsafe warning modes are still needed |
| Status | Open, in progress, migrated, verified, or time-boxed exception |

Prioritize dependencies that:

- Are already removed or fail to compile on JDK 27.
- Emit deprecated-for-removal warnings.
- Are used in startup, serialization, class loading, or concurrency code paths.
- Appear in widely used libraries affecting many modules.
- Only run because of broad `--add-exports` or `--add-opens`.

If the dependency lives in a third-party library, update the library before writing a custom workaround. If the vendor does not yet have a compatible version, log a blocker, pin the current version, and apply a narrow flag as a time-boxed transitional measure.

## 13. Testing After Replacing APIs

Replacing low-level APIs can alter memory ordering, object lifetimes, class loading, or native behavior. Do not check only that compilation succeeds.

### Testing Field Access and Atomic Operations

- Verify read/write results, CAS success/failure, and multi-threaded contention.
- Confirm the access mode matches previous volatile/acquire/release semantics.
- Verify array bounds, primitive/reference types, and visibility between producers and consumers.
- Do not compare via benchmarks alone; test correctness first, measure performance afterward.

### Testing FFM / Native Memory

- Check bounds, alignment, byte order, and layouts.
- Verify segments are not used after the arena closes.
- Check confined/shared arenas against actual thread access.
- Test native libraries on each supported OS/architecture.
- Run tests with native-access warnings to identify restricted operations and modules requiring permission.

### Testing Class Generation

- Parse, transform, and verify generated class files.
- Load and run defined classes inside the target class loader/module.
- Check package, nestmate, hidden-class visibility, linkage, and unloading if the framework relies on those behaviors.
- Verify bytecode on the target JDK and appropriate class-file version.

## 14. Rollout Process and Preventing Regressions

1. Run the application and test suite on JDK 27 before making edits to collect baseline errors and warnings.
2. Run `jdeps --jdk-internals` on the application, direct libraries, and transitive dependencies.
3. Scan source, build files, reflection paths, agents, plugins, and generated code.
4. Classify every finding: Java SE public, JDK-specific public, JDK internal, Unsafe memory method, or third-party API.
5. Update third-party libraries first; then replace dependencies in source code according to use case.
6. Run unit, integration, serialization, concurrency, startup, and native tests.
7. Run JDK 27 with `--sun-misc-unsafe-memory-access=debug`; then use `deny` in CI/staging to confirm no Unsafe memory-access methods remain.
8. Gradually remove `--add-exports` and `--add-opens`; confirm the application runs under default module encapsulation.
9. Verify across OSes, architectures, and JDK vendors in the support matrix.
10. Archive the inventory, JDK build, dependency versions, test results, and final flags.

To prevent regressions, add a CI job running `jdeps --jdk-internals` on release artifacts and fail the build if any unreviewed new dependency appears. Retain source scans for reflection/dynamic lookups and runtime tests with Unsafe deny. When upgrading the JDK or major libraries, rerun the inventory rather than relying on the previous migration's results.

## 15. Migration Completion Checklist

- [ ] Classified all `jdeps` findings by origin and support level.
- [ ] Reviewed source code, reflection, method handles, agents, and code generation.
- [ ] Checked both direct and transitive dependencies.
- [ ] Upgraded or replaced libraries using JDK internal APIs.
- [ ] Replaced Unsafe memory access with appropriate VarHandle or FFM.
- [ ] Replaced internal bytecode tooling with the Class-File API or a supported third-party library.
- [ ] Reviewed standard APIs such as `Base64`, `LockSupport`, and `MethodHandles.Lookup`.
- [ ] Ran tests on JDK 27 with Unsafe `debug` and `deny`.
- [ ] Removed `--add-exports`/`--add-opens` that are no longer needed.
- [ ] Confirmed no reliance on `--illegal-access`.
- [ ] Tested behavior, concurrency, native memory, class loading, and performance.
- [ ] Documented the inventory, remaining exceptions, owners, and due dates.

Migrating off JDK internal APIs is more than fixing an import so code recompiles. Identify the exact contract the old code relied upon, pick a public API with matching semantics, and verify behavior on the target runtime. JDK 27 provides mature options such as VarHandle, FFM, and the Class-File API; using them alongside standard APIs lowers risk in future JDK upgrades.

## References

- [Preparing for Migration — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — migration process, updating third-party libraries, and running `jdeps`.
- [Migrating from JDK 8 to Later JDK Releases — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — strong encapsulation, `--add-exports`, `--add-opens`, and Unsafe removal plan.
- [The `jdeps` Command — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — `--jdk-internals`, classpath, module path, multi-release JARs, and recursive analysis.
- [The `jdeprscan` Command — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — scanning deprecated Java SE APIs and `--for-removal`.
- [The `java` Command — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — Unsafe memory-access modes, `--enable-native-access`, and `--illegal-native-access`.
- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, atomic operations, fences, and memory ordering.
- [Foreign Function & Memory API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/package-summary.html) — MemorySegment, Arena, Linker, foreign memory, and foreign functions.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — bounds, lifetime, access operations, and copying.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — lifetime, confined/shared access, and deallocation.
- [Class-File API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — parsing, generating, and transforming class files.
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — defineClass, defineHiddenClass, and ensureInitialized.
- [LockSupport — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/LockSupport.html) — park/unpark and synchronization semantics.
- [JEP 403: Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/403) — strong encapsulation since JDK 17.
- [JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — deprecated for removal since JDK 23.
- [JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — runtime warnings since JDK 24.
- [JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — warnings and roadmap for restricting native access.
- [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — VarHandle since JDK 9.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API stable since JDK 22.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — Class-File API stable since JDK 24.
- [JEP 371: Hidden Classes](https://openjdk.org/jeps/371) — hidden classes and dynamic class generation.
