# Replacing JDK Internal API Access with Supported APIs

JDK internal APIs are classes, methods, or fields intended solely for the JDK's own implementation. They are not a stable contract for applications. Their names, structure, accessibility, or behavior can change between JDK releases, causing applications to fail compilation or throw errors at runtime.

When upgrading to Java 21 and newer JDKs, eliminate dependencies on internal APIs and replace them with Java SE APIs or documented, supported JDK APIs. This is especially important because JDK 17 enabled strong encapsulation for most internal APIs; legacy reflective access is no longer permitted by default. Some classes such as `sun.misc.Unsafe` still exist in the JDK, but its memory-access methods have been deprecated for removal and emit warnings in newer JDKs.

## 1. Identifying JDK Internal APIs

Packages such as `sun.*`, `jdk.internal.*`, and certain internal implementation packages under `com.sun.*` typically contain APIs not intended for application use. However, do not judge solely by prefix: the JDK also includes some `com.sun.*` packages that are documented and exported as JDK APIs. Check Javadoc, module descriptors, and `jdeps` output to determine whether an API is supported.

Distinguish three categories:

| Category | Characteristics | Action |
|---|---|---|
| Java SE API | Specified in the Java Platform API, e.g., `java.util`, `java.lang.invoke`, `java.nio` | Prefer using |
| Documented JDK API | May belong to extended JDK modules outside Java SE; documented with product support commitments | Check runtime requirements and compatibility level before using |
| Internal API | Implementation detail, no compatibility guarantee for applications | Replace with a supported API |

An API does not become supported merely because it is public, importable, located in module `jdk.unsupported`, or currently happens to run. Accessibility in one release is not a guarantee that it will exist in the next.

## 2. Strong Encapsulation and Changes Since JDK 17

JDK 9 introduced the module system (JPMS) and encapsulation mechanisms. JDK 16 switched to strong encapsulation by default for most internal APIs; JDK 17 completed strong encapsulation under JEP 403. Consequently, code relying on internal access can encounter errors such as:

- `IllegalAccessError` when bytecode accesses types or members in an unexported package.
- `InaccessibleObjectException` when reflection attempts to access a member not opened to the calling module.
- Compilation errors when source code imports an internal type that is unexported or no longer exists.
- `NoClassDefFoundError` or `NoSuchMethodError` if an internal class or method was changed or removed between runtimes.

The `--illegal-access` option became obsolete in JDK 17 and no longer restores broad access from older JDKs. Do not add `--illegal-access=permit`, `warn`, `debug`, or `deny` to Java 21 configurations to fix migration errors; this option does not resolve the problem.

### Distinguishing --add-exports and --add-opens

The following two options remain available as transitional support for specific packages, but they do not replace migrating away from internal APIs:

```bash
# Allow access to public types in an unexported package.
java --add-exports=java.base/sun.nio.ch=ALL-UNNAMED -jar app.jar

# Allow deep reflection into the specified package at runtime.
java --add-opens=java.base/java.lang=ALL-UNNAMED -jar app.jar
```

| Option | Purpose | What It Cannot Do |
|---|---|---|
| `--add-exports` | Exports a source module's package to a target module; usable at compile time and runtime | Does not automatically permit reflective access to private members |
| `--add-opens` | Opens a package for deep reflection at runtime | Does not turn internal types into stable public APIs or fix compile-time errors |

`ALL-UNNAMED` applies to code running on the classpath. For modular applications, specify the target module name. If these flags are needed, restrict them to the exact package and module, record the library causing the requirement, upgrade or replace that library, and remove the flags once migration is complete. Avoid broadly opening entire modules or multiple internal packages.

## 3. Finding Dependencies with jdeps

`jdeps` is the JDK dependency analysis tool. The `--jdk-internals` option (also available as `-jdkinternals`) finds bytecode references to JDK internal APIs:

```bash
# Analyze a JAR built for Java 21.
jdeps --jdk-internals --multi-release 21 app.jar

# Analyze an application along with dependencies on the classpath.
jdeps --jdk-internals --class-path "lib/*" app.jar
```

The output lists referenced internal classes and suggests replacement APIs. For example, `sun.misc.BASE64Encoder` can be replaced by `java.util.Base64`.

For multi-release JARs, `--multi-release 21` instructs `jdeps` to analyze the class version matching the target runtime. If the application has multiple modules or complex dependencies, analyze the actual packaged artifacts and include required libraries on the classpath/module path when running the tool.

### Limitations of jdeps

`jdeps` analyzes static dependencies from bytecode. It cannot reliably find dynamically constructed dependencies, such as:

- `Class.forName("jdk.internal....")` or class names concatenated from strings.
- Reflection looking up fields or methods by name.
- Method handles created from runtime data.
- Code generated at runtime, script engines, or bytecode generators.
- Dependencies loaded only inside a specific plugin or deployment profile.

Therefore, clean output without warnings does not prove an application no longer uses internal APIs. Combine `jdeps` with source/configuration searches, third-party dependency checks, testing on the target runtime, and monitoring runtime access errors.

`jdeprscan` is a separate tool for finding usage of deprecated APIs. A deprecated API can still be a documented public API; an internal API is a stability and support issue. Both checks may be needed in an upgrade, but they answer different questions.

## 4. Replacement Table for Common Cases

| Internal API or Legacy Usage | Actual Need | Supported API to Consider |
|---|---|---|
| `sun.misc.BASE64Encoder` / `BASE64Decoder` | Base64 encoding and decoding | `java.util.Base64` |
| `sun.misc.Unsafe` field/array access, CAS, volatile, or memory ordering | Variable access with defined atomic and memory semantics | `VarHandle`; for simple operations, `AtomicInteger`, `AtomicLong`, `AtomicReference`, and appropriate atomic classes |
| `sun.misc.Unsafe` native memory allocation/access | Off-heap memory or native data | Foreign Function & Memory API (`MemorySegment`, `Arena`) on JDK 22+; `ByteBuffer.allocateDirect` for simple direct buffer cases |
| `sun.misc.Unsafe.park/unpark` | Parking and unparking threads | `LockSupport.park()` / `LockSupport.unpark()` |
| `sun.misc.Unsafe.defineClass` | Dynamic class definition | `MethodHandles.Lookup.defineClass()` or `defineHiddenClass()`; custom `ClassLoader#defineClass` if a separate loader is needed |
| `sun.misc.Unsafe.ensureClassInitialized` | Eager class initialization | `MethodHandles.Lookup.ensureInitialized()` or `Class.forName(name, true, loader)` when working by class name |
| `sun.misc.Cleaner` or internal cleaner mechanisms | Cleanup when an object is no longer reachable | `java.lang.ref.Cleaner` for fallback cleanup; prefer `AutoCloseable` and try-with-resources for deterministic resource release |
| `sun.nio.ch.*` | Sockets, files, channels, and selectors | `java.nio.channels`, `java.net`, `java.nio.file` |
| `sun.security.*` | Digital signatures, certificates, keys, ciphers, and providers | `java.security`, `java.security.cert`, `javax.crypto`, JCA/JCE |
| `com.sun.org.apache.xerces.internal.*` | XML parsing/transformation | JAXP: `javax.xml.parsers`, `javax.xml.transform`, `org.w3c.dom`, `org.xml.sax` |
| Accessing private JDK fields via reflection | Reading info or performing operations on JDK objects | Documented public APIs; `MethodHandles` only when the caller has valid access rights |

Not every case has a one-to-one replacement. If a library requires a capability with no equivalent public API, revisit the design or choose a maintained library supporting the target JDK; do not build a new wrapper layer around an internal API and consider the problem solved.

## 5. Replacing Internal Base64 with java.util.Base64

`java.util.Base64` has been a standard API since Java 8. It provides encoders/decoders for basic Base64, URL-safe Base64, and MIME:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

byte[] input = "Java 21".getBytes(StandardCharsets.UTF_8);

String encoded = Base64.getEncoder().encodeToString(input);
byte[] decoded = Base64.getDecoder().decode(encoded);

String restored = new String(decoded, StandardCharsets.UTF_8);
System.out.println(restored); // Java 21
```

When working with data in URLs or file names, use the URL encoder/decoder:

```java
String token = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(input);

byte[] original = Base64.getUrlDecoder().decode(token);
```

If MIME formatting with line separators is required, use `Base64.getMimeEncoder()` and `getMimeDecoder()`. Choose the variant matching the protocol; Base64 is not cryptographic security and does not replace encryption.

## 6. Replacing Unsafe Field/Atomic Operations with VarHandle

`VarHandle` has been a standard API since Java 9 for accessing variables under explicit memory access modes such as plain, opaque, acquire/release, volatile, and atomic updates. It fits cases where legacy code used `Unsafe` to read/write fields or perform compare-and-set.

The example below creates a `VarHandle` for the class's own `state` field and uses acquire/release and compare-and-set:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class StateCell {
    private int state;

    private static final VarHandle STATE;

    static {
        try {
            STATE = MethodHandles.lookup().findVarHandle(
                    StateCell.class, "state", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int getAcquire() {
        return (int) STATE.getAcquire(this);
    }

    void setRelease(int value) {
        STATE.setRelease(this, value);
    }

    boolean compareAndSet(int expected, int update) {
        return STATE.compareAndSet(this, expected, update);
    }
}
```

`MethodHandles.lookup()` inside the declaring class has permission to look up that private field. If creating a lookup from another class, access checks still apply; `VarHandle` is not a mechanism to bypass encapsulation. Do not mechanically convert every `Unsafe` call to `VarHandle`: choose the memory access mode based on the memory ordering required by the algorithm.

For a simple counter or reference, higher-level atomic classes are usually easier to read and less error-prone:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class RequestCounter {
    private final AtomicInteger count = new AtomicInteger();

    int increment() {
        return count.incrementAndGet();
    }
}
```

Use `VarHandle` only when you need explicit memory modes, CAS, or array/field access patterns that standard atomic classes cannot express conveniently.

## 7. Replacing Native Memory Allocation with Appropriate APIs

If legacy code uses `Unsafe.allocateMemory`, `freeMemory`, `copyMemory`, or raw address access, first clarify the goal:

- If you only need a direct byte buffer for I/O, `ByteBuffer.allocateDirect()` can satisfy the need without managing raw pointers. Direct buffer memory lifetimes are managed by the JDK; this API does not provide a deterministic `free` operation like `Arena.close()`.
- If you need native memory with deterministic lifetime, layout-based access, or native function calls, the Foreign Function & Memory API is the standard choice on JDK 22 and later.
- If you must stay on Java 21, FFM in Java 21 is still a preview API; do not treat it as a stable Java 21 API. You can use a direct `ByteBuffer` if sufficient, or maintain a tested native binding while planning a runtime upgrade.

FFM example on JDK 22+ (finalized as of JDK 22):

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(4, 4);
    memory.set(ValueLayout.JAVA_INT, 0, 42);

    int value = memory.get(ValueLayout.JAVA_INT, 0);
    System.out.println(value); // 42
}
// Arena closes and releases native memory.
```

`Arena` defines the lifetime of a segment; once the arena closes, segments tied to it are no longer valid. This is a key advantage over managing raw addresses with `Unsafe`. In Java 21, FFM is in its third preview; if you need to use it, you must enable preview properly and accept depending on a preview API specific to Java 21. For production applications requiring stable APIs, use a public API solution suited to Java 21 or upgrade the runtime to JDK 22+.

`ByteBuffer.allocateDirect()` is not a general replacement for all raw memory operations. It provides direct buffers for I/O and native interop under the `ByteBuffer` contract, but does not offer arbitrary pointer manipulation or native layouts like FFM.

## 8. Replacing defineClass and Internal Reflective Access

Some older frameworks use `Unsafe.defineClass` to define bytecode inside a loader/package. Choose an API matching the real requirement:

```java
import java.lang.invoke.MethodHandles;

// Define a class in the same package/loader as the lookup class.
Class<?> generated = MethodHandles.lookup().defineClass(classBytes);
```

`Lookup.defineClass()` requires the class bytes to match the package of the lookup class and respects the lookup's access permissions. If you need to create a JVM-level anonymous class (*hidden class*) for a framework or runtime-generated implementation, look at `Lookup.defineHiddenClass()`.

If the goal is loading classes into a separate namespace, implement an appropriate `ClassLoader` and use its protected `defineClass` API. Do not try to use internal APIs to inject arbitrary classes into JDK loaders.

For reflection, prefer public APIs on the target object. If accessing private members of your own application module, design the module descriptor with scoped `opens` to the required framework module, or use `MethodHandles.privateLookupIn()` when the module/package is legitimately open. `privateLookupIn` cannot bypass strong encapsulation of unopened JDK packages.

If the application needs to read a JDK property not exposed by a public API, reconsider whether the business logic truly needs it. Relying on private fields such as offsets, internal caches, or implementation structures is very fragile across JDK upgrades.

## 9. Replacing Internal APIs in Networking, XML, and Security

### Networking and File I/O

Do not declare `sun.nio.ch.*` types in public method signatures or store them as application dependencies. Use public abstractions:

- `Socket`, `ServerSocket`, `DatagramSocket` in `java.net` for traditional blocking sockets.
- `SocketChannel`, `ServerSocketChannel`, `DatagramChannel`, `Selector` in `java.nio.channels` for NIO.
- `HttpClient` in `java.net.http` for HTTP clients.
- `Path`, `Files`, and `FileChannel` in `java.nio.file`/`java.nio.channels` for files.

These APIs have public contracts and are tested with the JDK. If implementation-specific behavior such as direct buffer addresses or selector internals is needed, re-evaluate the design rather than importing implementation classes.

### XML

Replace `com.sun.org.apache.xerces.internal.*` with JAXP and public XML APIs. For example, use `DocumentBuilderFactory`/`DocumentBuilder` for DOM parsing, `SAXParserFactory` for SAX, or `TransformerFactory` for transforms. When processing untrusted XML, configure parsers to disable external entities and external DTDs per security requirements; using the default provider does not guarantee every parsing configuration is safe.

### Security and Cryptography

Replace `sun.security.*` with JCA/JCE: `KeyStore`, `KeyFactory`, `Signature`, `Cipher`, `MessageDigest`, `CertificateFactory`, `X509Certificate`, and APIs in `java.security`/`javax.crypto`. When specific algorithms or providers are needed, select them through the JCA provider mechanism and documented algorithm names; do not call Sun provider implementation classes directly.

## 10. Safe Migration Process

A repeatable process for each application or library:

1. **Lock down the target runtime.** Decide whether the application runs on Java 21 or a newer JDK; this determines which APIs are finalized and usable.
2. **Scan bytecode.** Run `jdeps --jdk-internals` on the application JAR and packaged dependencies.
3. **Scan source and configuration.** Search for `sun.`, `jdk.internal.`, `com.sun.` requiring verification, `Class.forName`, reflective strings, `setAccessible`, method handles, and configured `--add-exports`/`--add-opens`.
4. **Identify the intent.** Record whether the code needs memory access, native memory, class definition, Base64, XML, networking, or some private information.
5. **Choose a supported API.** Use Java SE APIs first; if an API exists only in a newer JDK, consider upgrading the runtime or picking a solution compatible with the current runtime.
6. **Upgrade dependencies.** If a framework or third-party library uses internal APIs, prefer a version supporting the target JDK. Do not patch internal classes of a dependency inside your application if a maintained update exists.
7. **Replace and test.** Test results, concurrency/memory semantics, performance, serialization, native interop, and module compatibility for the actual use case.
8. **Remove temporary access permissions.** Remove `--add-exports`/`--add-opens` that are no longer needed and rerun the full test suite on the target runtime.
9. **Add to CI.** Run internal API scans on new artifacts in the pipeline to prevent dependencies from creeping back in.

Example minimal CI step:

```bash
# Run after building the artifact for Java 21.
jdeps --jdk-internals --multi-release 21 build/libs/application.jar
```

Place this step alongside build/test and treat findings with internal dependencies as migration errors requiring review. For reflective/dynamic dependencies, supplement with source checks and integration tests; do not rely solely on `jdeps`.

## 11. Practices to Avoid as Long-Term Solutions

| Practice | Why It Is Unsuitable |
|---|---|
| Adding `--illegal-access=permit` | Obsolete since JDK 17; does not reopen broad access |
| Opening all `java.base` packages with many `--add-opens` flags | Weakens encapsulation, hides dependencies needing fixes, and increases risk on future JDK upgrades |
| Treating `sun.misc.Unsafe` as stable because it is still importable | Its memory-access methods are unsupported, terminally deprecated as of JDK 23, and emit warnings as of JDK 24 |
| Copying source or bytecode of internal classes into the application | Creates an implementation-dependent fork prone to drift and potential maintenance/legal issues |
| Testing only compilation on JDK 21 | Misses reflection errors, dynamic loading issues, or dependencies triggered only in production |
| Ignoring warnings because the app currently runs | Warnings often foreshadow restrictions or removal in upcoming JDK releases |

### Specific Note on sun.misc.Unsafe in Newer JDKs

`sun.misc.Unsafe` is a historical exception to strong encapsulation: the class remains accessible in current JDKs. However, its memory-access methods are unsupported APIs. JEP 471 terminally deprecated those methods in JDK 23; JDK 24 adds runtime warnings when they are invoked under JEP 498. Do not interpret "the class still exists" as "safe to keep using." Replace memory access with `VarHandle` or FFM according to memory type and target runtime.

## 12. Migration Completion Checklist

- [ ] Target runtime and stable APIs usable on that runtime are clearly identified.
- [ ] `jdeps --jdk-internals` has been run on the application and relevant dependencies.
- [ ] Reflection, string-based class names, method handles, and dynamically generated code have been audited.
- [ ] The actual purpose of each internal API usage was identified before choosing a replacement.
- [ ] Replaced with Java SE APIs or documented JDK APIs.
- [ ] For `Unsafe`, an appropriate `VarHandle`, atomic class, or FFM was chosen; FFM is not assumed finalized in Java 21.
- [ ] Memory ordering, native memory lifecycle, and cleanup were verified after replacement.
- [ ] Frameworks/dependencies using internal APIs have been upgraded.
- [ ] Unneeded `--add-exports` and `--add-opens` flags have been removed.
- [ ] `--illegal-access` is no longer relied upon.
- [ ] Tests have been executed on the exact target runtime, classpath/module path, and production-equivalent environment.
- [ ] Internal API checks are integrated into CI and warnings are monitored on newer JDKs.

## References

- [Preparing for Migration — Java SE 21](https://docs.oracle.com/en/java/javase/21/migrate/preparing-migration.html): guide to running `jdeps --jdk-internals`, suggested replacements, and static analysis limitations.
- [The jdeps Command — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html): `--jdk-internals` syntax, classpath, module path, and multi-release JARs.
- [JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): default strong encapsulation since JDK 17 and goal of removing internal API dependencies.
- [JDK 17 Release Notes](https://www.oracle.com/java/technologies/javase/17-relnote-issues.html): `--illegal-access` obsolete and no longer restores broad access.
- [VarHandle — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/VarHandle.html): access modes and atomic operations on fields/arrays.
- [MethodHandles.Lookup — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineClass`, `defineHiddenClass`, `ensureInitialized`, and lookup access checks.
- [Base64 — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Base64.html): basic, URL-safe, and MIME Base64 encoders/decoders.
- [JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471): rationale for replacing Unsafe with supported APIs.
- [JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498): runtime warnings starting in JDK 24 when calling Unsafe memory-access methods.
- [Foreign Function & Memory API — Java SE 21 Guide](https://docs.oracle.com/en/java/javase/21/core/foreign-function-and-memory-api.html): third preview status of FFM in Java 21.
- [Foreign Function & Memory API — Java SE 22 Guide](https://docs.oracle.com/en/java/javase/22/core/foreign-function-and-memory-api.html): FFM finalized as of JDK 22, `MemorySegment`, `Arena`, and native functions.
