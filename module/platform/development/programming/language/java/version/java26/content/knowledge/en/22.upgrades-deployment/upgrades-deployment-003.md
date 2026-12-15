# Detecting Removed APIs and Replacing Them with Supported Public APIs

When upgrading the JDK, an application can encounter three types of issues: source code fails to compile because an API was deleted, existing bytecode fails to link at runtime because a class or method no longer exists, and behavior changes even though the program still compiles and starts successfully. All three must be detected before rolling a new runtime into production.

Java SE 26 removed several APIs such as the Applet API, `Thread.stop()`, legacy multicast socket TTL methods, XML interchange in `DescriptorSupport`, and finalizers in Image I/O. JDK 27 was also released in September 2026; in addition to JDK 26 changes, JDK 27 removes JVMCI and several legacy launcher options. This lesson focuses on supported public APIs and mechanisms, while distinguishing cases with direct API replacements from cases requiring feature redesign.

## 1. Distinguish deprecated, deprecated for removal, and removed APIs

Not all deprecation warnings carry the same urgency:

| Status | Meaning | Remediation |
|---|---|---|
| Deprecated | The API still exists but is no longer recommended; a replacement may exist | Plan migration to the recommended API and review the deprecation rationale |
| Deprecated for removal | The API is marked for potential deletion in a future JDK release | Prioritize removing it from code and dependencies before the next upgrade |
| Removed | The API is no longer present in the runtime | Source code must be fixed; existing bytecode may throw linkage errors at runtime |
| Internal/unsupported API | JDK internal API, not a public compatibility contract | Migrate to a standard API or documented public API |
| Removed tool/VM option | Tool or launch flag is no longer supported | Remove or replace with the option specified in release notes |

The `@Deprecated` annotation can supply `since` and `forRemoval`. For example:

```java
@Deprecated(since = "18", forRemoval = true)
public void oldOperation() {
    // Legacy API awaiting removal.
}
```

Do not assume an API is safe simply because it still appears in the current JDK's JavaDoc. Read the deprecation description, release notes, and migration guide for the exact target JDK.

When a method has been removed:

- Compiling new source code typically reports a missing symbol.
- Bytecode compiled on an older JDK may start up, then throw `NoSuchMethodError` or `NoClassDefFoundError` when an execution path reaches the missing API.
- Reflection, class names stored in config, plugins, or dynamically generated code may fail only when a rarely invoked feature runs.

## 2. Workflow to locate dependencies on removed APIs

Run this audit on the exact artifacts being deployed, including the application, internal libraries, and dependencies:

1. Identify the source JDK and target JDK. For this module, check JDK 26; if the current target runtime is JDK 27, also check JDK 27 changes.
2. Read the release notes and migration guides for each JDK version crossed. Do not read only the final target release's changes when jumping multiple major releases.
3. Scan for APIs deprecated for removal with `jdeprscan`.
4. Scan for dependencies on internal packages with `jdeps --jdk-internals`.
5. Search source code, configurations, launcher scripts, Dockerfiles, build files, plugin descriptors, service provider files, reflection strings, and native integrations.
6. Run the application on the target JDK before or alongside recompiling; inspect both warning logs and runtime behavior.
7. Update third-party dependencies, recompile, and run unit, integration, and smoke tests on the exact production JDK/provider/OS.

### Scanning deprecated APIs with jdeprscan

`jdeprscan` is a static analysis tool bundled with the JDK. It scans classes, class directories, or JARs for references to deprecated Java SE APIs. To list APIs deprecated for removal in the active JDK:

```powershell
jdeprscan --list --for-removal
```

To scan an application artifact on Windows:

```powershell
jdeprscan --for-removal --class-path "build\classes;lib\dependency-a.jar;lib\dependency-b.jar" build\app.jar
```

To scan all deprecated APIs instead of only those marked for removal, omit `--for-removal`:

```powershell
jdeprscan --class-path "build\classes;lib\*" build\app.jar
```

Run `jdeprscan` from the target JDK so the API list reflects the release being prepared for deployment. `--list` prints the list only and does not accept a JAR to scan. `--class-path` must include dependencies referenced by the scanned bytecode; if classes are missing, the tool reports `cannot find class`, making the results incomplete.

Remember its scope: `jdeprscan` only reports deprecated Java SE APIs. It does not report deprecated APIs specific to third-party libraries, does not replace `jdeps`, and cannot detect all calls made via reflection or native code.

### Scanning JDK internal APIs with jdeps

`jdeps --jdk-internals` finds bytecode references to JDK internal packages/classes:

```powershell
jdeps --jdk-internals --class-path "lib\*" build\app.jar
```

For multi-release JARs, specify the bytecode version to analyze:

```powershell
jdeps --jdk-internals --multi-release 26 --class-path "lib\*" build\app.jar
```

Internal APIs such as `sun.*`, `com.sun.*`, or `jdk.internal.*` carry no compatibility guarantee across JDK vendors or releases. Some APIs may remain in one JDK yet be encapsulated, change implementation, or vanish in another release. Do not treat `--add-exports` or `--add-opens` as replacement APIs.

`jdeps` performs static analysis. It may miss accesses through reflection, `Class.forName()` with class names from config, JNI, native libraries, runtime-generated bytecode, or plugins loaded after startup. Thus, a clean scan does not prove the application has no dynamic dependencies.

### Compiling against the target API and testing at runtime

If building with JDK 27 while the application must remain Java 26 compatible, use `--release 26` so the compiler only allows APIs from release 26:

```powershell
javac --release 26 -Xlint:deprecation -d build\classes @sources.txt
```

`sources.txt` lists source files in `javac` argument-file format. `--release` governs which Java SE APIs can be used at compile time. It does not scan internal APIs inside precompiled dependencies and does not catch obsolete VM flags in launch scripts. If targeting JDK 27, adjust the release accordingly.

Run the real artifact on the target runtime. Test rarely exercised paths, plugins, serialization, networking, GUI, scheduled tasks, shutdown hooks, and operations that run only on shutdown. A single successful startup does not prove compatibility.

## 3. Replace Thread.stop with controlled cancellation

`Thread.stop()` was removed in JDK 26. It is dangerous because it can terminate a thread mid-update or while holding invariants, leaving shared data and state inconsistent. There is no public API replacing it with a safe "kill thread immediately" command.

Design tasks to terminate cleanly upon receiving an interruption or cancellation signal:

```java
final class ImportTask implements Runnable {
    @Override
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                importNextBatch();
            }
        } catch (InterruptedException interrupted) {
            // Restore flag so callers know the task was interrupted.
            Thread.currentThread().interrupt();
        }
    }

    private void importNextBatch() throws InterruptedException {
        // Process a bounded unit of work.
        // Blocking operations should support interruption or timeouts.
    }
}
```

If the task is submitted to an executor, keep the `Future` to request cancellation:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
Future<?> future = executor.submit(new ImportTask());

// When requesting the task to stop:
future.cancel(true);

executor.shutdown();
if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
    executor.shutdownNow(); // Attempts to interrupt running tasks.
}
```

`Future.cancel(true)` requests an interrupt on the executing thread if the implementation knows that thread. It does not guarantee termination if the task ignores interruption or is stuck in an uninterruptible native call. `shutdownNow()` is also best-effort. Tasks must check interruption in loops, use interruptible blocking APIs, set I/O timeouts, and release resources in `finally`/try-with-resources.

If a task is blocked in an I/O API that does not respond to interruption, the task owner may need to close the underlying channel/socket/resource to unblock the operation. Design resource ownership clearly so closing does not inadvertently affect other tasks.

If catching `InterruptedException` without rethrowing it, typically call `Thread.currentThread().interrupt()` before returning or translating the error. Do not casually call `Thread.interrupted()` to inspect status because it reads and clears the interrupted flag.

## 4. Replace legacy MulticastSocket TTL methods

JDK 26 removes the terminally deprecated methods:

- `MulticastSocket.setTTL(byte)` and `getTTL()`.
- `MulticastSocket.send(DatagramPacket, byte)`.
- `DatagramSocketImpl.setTTL(byte)` and `getTTL()`.

For public multicast sockets, use `setTimeToLive(int)`, `getTimeToLive()`, and `send(DatagramPacket)`:

```java
try (MulticastSocket socket = new MulticastSocket()) {
    socket.setTimeToLive(16);

    int ttl = socket.getTimeToLive();
    System.out.println("Current multicast TTL: " + ttl);

    socket.send(packet);
}
```

`setTimeToLive(int)` takes an `int` and accepts values from 0 to 255. This sets the socket's default TTL for subsequent multicast packets. The new API does not accept a per-call TTL argument on `send()` like the removed overload did.

You can also configure the standard socket option:

```java
socket.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 16);
int ttl = socket.getOption(StandardSocketOptions.IP_MULTICAST_TTL);
```

If concurrent packets require different TTLs, do not mutate TTL on a shared socket without synchronization: one thread could change the option before another thread sends its packet. Use separate sockets per TTL policy or serialize TTL updates and sends. For NIO multicast code, look at `DatagramChannel`/`MulticastChannel` and `StandardSocketOptions.IP_MULTICAST_TTL`.

If writing custom implementations based on `DatagramSocketImpl`, review the SPI and design providers against currently documented APIs. Do not keep overrides for removed methods or use reflection to invoke old implementations.

## 5. Replace finalization with explicit resource closing

JDK 26 removes `finalize()` methods from `ImageInputStreamImpl` and its subclasses in Image I/O. JDK 27 also removes `ThreadPoolExecutor.finalize()`. This is part of the ongoing removal of finalization from Java.

For `ImageInputStream`, `close()` already exists and the interface implements `AutoCloseable`; use try-with-resources:

```java
try (ImageInputStream input =
        ImageIO.createImageInputStream(new File("photo.png"))) {
    if (input == null) {
        throw new IOException("No ImageInputStream provider is available");
    }

    // Read image data while the resource remains open.
}
```

For classes managing resources directly, provide `close()` and implement `AutoCloseable`:

```java
final class NativeBuffer implements AutoCloseable {
    private long address;

    @Override
    public void close() {
        if (address != 0) {
            releaseNativeBuffer(address);
            address = 0;
        }
    }

    private static void releaseNativeBuffer(long address) {
        // Call application-managed native memory release routine.
    }
}

try (NativeBuffer buffer = new NativeBuffer()) {
    // Use buffer.
}
```

`Cleaner` or `PhantomReference` can serve as a last-resort safeguard when an object is forgotten, but they do not replace timely resource closing. Cleanup actions must not retain a strong reference to the object being reclaimed. For resources with deterministic lifetimes, prefer `close()`/try-with-resources.

For `ThreadPoolExecutor`, do not rely on a finalizer to shut down the executor. Manage its lifecycle via `ExecutorService.close()` (usable with try-with-resources on modern JDKs), or call `shutdown()`/`awaitTermination()` explicitly. If the executor lives for the application's entire lifetime, close it in an application lifecycle hook.

## 6. Replace removed XML interchange in DescriptorSupport

JDK 26 removes XML interchange from `javax.management.modelmbean.DescriptorSupport`: the `DescriptorSupport(String inStr)` constructor, the `toXMLString()` method, and `XMLParseException` are deleted. Core descriptor management APIs remain supported, including constructors taking field names/values, `getFieldNames()`, `getFieldValues()`, `getFields()`, `setField()`, and `setFields()`.

Construct descriptors directly from fields:

```java
String[] names = {"name", "descriptorType"};
Object[] values = {"orders", "mbean"};

DescriptorSupport descriptor = new DescriptorSupport(names, values);
descriptor.setField("displayName", "Orders service");

String[] fieldNames = descriptor.getFieldNames();
Object[] fieldValues = descriptor.getFieldValues(fieldNames);

DescriptorSupport copy = new DescriptorSupport(fieldNames, fieldValues);
```

If a system previously passed `DescriptorSupport.toXMLString()` between processes, define an application-managed exchange format (such as versioned/schema-backed JSON), map fields to that format, and validate data types when reading. `Descriptor.toString()` is solely a human-readable string, not a serialization format for reconstructing descriptors.

Do not repurpose `XMLParseException` as a general application exception. Use errors from the chosen serialization format, or `IOException`/domain exceptions with specific causes.

## 7. Other APIs removed in JDK 26

| Removed API | Current remediation |
|---|---|
| `java.applet.*`, `javax.swing.JApplet`, `java.beans.AppletInitializer`, and `Beans.instantiate(..., AppletInitializer)` overload | Applets are no longer supported by modern browsers or JDKs; there is no one-to-one replacement. Migrate functionality to a web app/service or standalone desktop app. For JavaBeans, use application object creation/factories or dependency injection instead of applet lifecycles. |
| `javax.imageio.spi.ServiceRegistry.finalize()` and Image I/O stream `finalize()` methods | Drop reliance on finalization; close streams via `close()`/try-with-resources and manage plugin-allocated resources with explicit lifecycles. |
| `javax.management.modelmbean.XMLParseException` | No longer an exception for `DescriptorSupport` XML interchange; use exceptions from an application-managed exchange format. |
| `javax.swing.RepaintManager.addDirtyRegion(...)` | Request component redraws via public APIs such as `JComponent.repaint()` or its region overloads. Do not manipulate internal dirty-region queues directly. |
| `Beans.instantiate(..., AppletInitializer)` | Drop the applet initializer parameter; use application constructors/factories/containers for bean instantiation. |

Not every removed API has a direct replacement. When the original capability is obsolete or unsupported by the platform, remove the feature or redesign the protocol rather than searching for a similarly named class.

## 8. Changes to know when the current runtime is JDK 27

JDK 27 was released in September 2026. When upgrading from JDK 26 to JDK 27, also check the following removals:

| Removed component | Remediation |
|---|---|
| `ThreadPoolExecutor.finalize()` | Remove `finalize()` overrides/calls; close executors explicitly via `ExecutorService.close()` or `shutdown()`/`awaitTermination()`. |
| JVMCI and modules `jdk.internal.vm.ci`, `jdk.graal.compiler`, `jdk.graal.compiler.management`; `-XX:+UseGraalJIT` and JVMCI flags | JVMCI was an experimental compiler interface, not a public Java SE API. JDK 27 no longer supports this integration path. Use the default HotSpot compiler, or a dedicated vendor-supported runtime/distribution if the app depends on Graal. |
| `-noverify`, `-Xverify:none` | No replacement. Keep bytecode verification enabled; do not disable class file verification. |
| `-verifyremote` | Use `-Xverify:remote` if that specific verification mode is genuinely needed. |
| `-noclassgc` | Use `-Xnoclassgc` if there is a measured and verified operational reason to disable class unloading. |
| `-Djdk.lang.Process.launchMechanism=VFORK` on Linux | Remove the flag and use the default `POSIX_SPAWN` mechanism, or select `FORK` if needed and tested. |
| `java.locale.useOldISOCodes` | Remove the property; use current ISO language codes `he`, `yi`, `id` instead of legacy codes. |

JDK 27 also deprecates for removal several `DocSourcePositions`/`SourcePositions` overloads taking `CompilationUnitTree`:

```java
// New API in JDK 27:
long start = sourcePositions.getStartPosition(tree);
long end = sourcePositions.getEndPosition(tree);

long docStart = docSourcePositions.getStartPosition(docComment, docTree);
long docEnd = docSourcePositions.getEndPosition(docComment, docTree);
```

When using the Compiler Tree API, migrate to the overloads that do not require `CompilationUnitTree`. This is a JDK 27 change; if targeting Java 26 builds, maintain `--release 26` API compatibility or isolate compiler integrations per runtime.

## 9. Handling dependencies on JDK internal APIs

Internal packages such as `sun.*`, `com.sun.*`, or `jdk.internal.*` are not public APIs just because they can be imported in certain setups. JDK 9 and later enforce the module system and strong encapsulation; adding `--add-exports` or `--add-opens` may let legacy apps run temporarily, but provides no compatibility guarantee.

For example, if code calls an internal class to manipulate memory, locate the standardized API suited to the intent:

- Accessing variables/fields with controlled memory semantics: see `VarHandle`.
- Accessing native memory or native functions: see the Foreign Function & Memory API.
- Inspecting stack/callers: see the Stack-Walking API.
- Base64 encoding: use `java.util.Base64` when replacing legacy internal dependencies.

Do not substitute an internal API with a public API merely because their names sound alike. Verify exact semantics in use: atomicity, memory ordering, lifetime, alignment, exception behavior, and performance.

If forced to use `--add-exports`/`--add-opens` for a transitional deployment:

1. Restrict to specific packages and modules; avoid opening entire modules.
2. Record an issue and a target version for removing the workaround.
3. Add tests running on both the target JDK and the next JDK.
4. Monitor runtime warnings/diagnostics.
5. Remove the flags immediately once migrated to public APIs.

Do not treat these flags as a permanent substitute for migration.

## 10. Finding replacement APIs from official documentation

For each deprecated or removed API:

1. Open the JavaDoc of the old element in the source JDK and read the Deprecated and See Also sections.
2. Open the JavaDoc of the suggested API; verify `Since`, module, exceptions, semantics, and availability on the target release.
3. Verify whether the new API is a standard public Java SE API or a JDK-specific extension.
4. Read release notes to confirm which release deleted the API and whether related behavioral changes exist.
5. If no replacement exists, determine which capability must be dropped or redesigned at the architectural level.
6. Update code, tests, dependencies, configurations, launcher flags, and operational docs together.

Distinguish three forms of replacement:

- **Equivalent replacement:** e.g., `MulticastSocket.getTTL()` to `getTimeToLive()`.
- **Usage pattern change:** e.g., `Thread.stop()` to cooperative cancellation; `finalize()` to explicit resource lifecycle.
- **No one-to-one replacement:** e.g., Applet API, `SecurityManager`, or options disabling bytecode verification. Redesign or remove the feature.

## 11. Test matrix after replacing APIs

A migration is incomplete when only compile errors are fixed. Test source, binary, and behavioral compatibility:

| Test layer | What to verify |
|---|---|
| Compile | No remaining references to removed APIs; `-Xlint:deprecation` produces no unapproved warnings |
| Bytecode/dependency | `jdeprscan` and `jdeps --jdk-internals` report no dependencies requiring removal |
| Runtime linkage | No `NoSuchMethodError`, `NoSuchFieldError`, or `NoClassDefFoundError` when loading classes/plugins |
| Cancellation | Tasks respond to interruption without leaving transactions/resources in inconsistent states |
| Network | Multicast TTL, interface, packet scope are accurate and race-free across concurrent senders |
| Resource lifecycle | Streams, executors, and native resources close on success, failure, and cancellation |
| JMX/serialization | Descriptors preserve fields/values across the new exchange format; non-String field types handled |
| GUI/Image I/O | Components repaint properly; `ImageInputStream` closes and cached data flushes |
| Deployment | Scripts, container images, startup options, and service configs have no removed flags or modules |

Run tests on the exact OS, architecture, JDK vendor, JDK update, GC, container limits, providers, and dependency versions used in production. For networking or cryptography changes, test against real endpoints/providers; mocked unit tests do not prove protocol compatibility.

## 12. Pre-release checklist

- [ ] Identified source JDK, target JDK, and all intermediate releases.
- [ ] Read the migration guide, removed APIs, removed tools/components, and deprecated API lists of the target JDK.
- [ ] Ran `jdeprscan --for-removal` on the application and internal JARs.
- [ ] Ran `jdeps --jdk-internals` on artifacts, including multi-release JARs where applicable.
- [ ] Checked reflection, JNI, plugins, service providers, and dynamic configs.
- [ ] Replaced APIs with public APIs matching required semantics, or redesigned features without replacements.
- [ ] Removed unnecessary `--add-opens`/`--add-exports` workarounds.
- [ ] Audited launcher flags, system properties, tool scripts, and module paths.
- [ ] Compiled with `--release` matching the target runtime.
- [ ] Executed integration tests and smoke tests on the target JDK.

## 13. Key takeaways

- Deprecated, deprecated for removal, and removed are three distinct statuses; verify against the exact release.
- `jdeprscan` detects deprecated Java SE APIs; `jdeps --jdk-internals` detects bytecode dependencies on internal JDK APIs. The two tools complement each other.
- Static analysis does not fully uncover reflection, JNI, class names in config, launcher flags, or all runtime dependencies.
- JDK 26 removed the Applet API, `Thread.stop()`, legacy TTL methods, Image I/O finalizers, and `DescriptorSupport` XML interchange.
- `Thread.stop()` is replaced by cooperative cancellation; there is no safe thread-killing equivalent.
- Multicast TTL now uses `setTimeToLive(int)`/`getTimeToLive()` or `IP_MULTICAST_TTL`; TTL is a socket setting, requiring care with concurrency.
- Finalization is replaced by `close()`/`AutoCloseable` and try-with-resources; `Cleaner` is only a fallback safeguard.
- JDK 27 removes `ThreadPoolExecutor.finalize()`, JVMCI, and `-noverify`/`-Xverify:none`; there is no replacement for disabling verification.
- `--add-exports` and `--add-opens` are transitional workarounds, not replacement public APIs.
- Where no one-to-one replacement exists, remove the obsolete feature or redesign at the application/protocol level.

## References

- [Oracle JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/index.html)
- [Java SE 26: Removed APIs](https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html)
- [Java SE 26: Preparing for Migration](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html)
- [Java SE 26: jdeprscan command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeprscan.html)
- [Java SE 27: jdeps command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html)
- [Java SE 26: Deprecated API list](https://docs.oracle.com/en/java/javase/26/docs/api/deprecated-list.html)
- [Java SE 27: Deprecated API list](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html)
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Java SE 26 API: Thread](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html)
- [Java SE 26 API: MulticastSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/MulticastSocket.html)
- [Java SE 26 API: ImageInputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/stream/ImageInputStream.html)
- [Java SE 26 API: DescriptorSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/modelmbean/DescriptorSupport.html)
- [Java SE 27 API: ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html)
