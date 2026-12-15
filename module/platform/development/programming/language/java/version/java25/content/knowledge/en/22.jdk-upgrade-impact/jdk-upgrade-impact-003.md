# Reviewing Removed, Restricted, or Behavior-Changed APIs Affecting Existing Code

## 1. Purpose and Context

A JDK upgrade is not merely swapping a compiler version or a container image. An application may still compile yet fail at runtime because an API was removed, internal access was closed, a JNI call requires declaring native access permission, or an API still exists while its default behavior changed.

For Java 25, three forms of compatibility must be distinguished:

| Form | Question to Check | Example Failure |
| --- | --- | --- |
| **Source compatibility** | Does current source still compile? | Calling a removed constructor or importing a removed class. |
| **Binary compatibility** | Do compiled classes/JARs still link and load? | Bytecode references a method/constructor no longer present in the runtime. |
| **Behavioral compatibility** | Does the program still produce the same results and behavior as before? | `File.delete()` returns `false` on read-only files on Windows; TLS handshake rejects legacy algorithms. |

**JDK 25 is an LTS release**, yet migrating from JDK 8, 11, 17, or 21 to JDK 25 still requires checking changes introduced in intermediate releases. In particular, several major changes took place in JDK 17, 18, 23, and 24 and continue to affect execution on JDK 25.

The lesson **Reviewing Removed, Restricted, or Behavior-Changed APIs Affecting Existing Code**, in the **Upgrade Impact** chapter of the **JAVA_VERSION_JAVA25** track, covers:

1. Classifying removed APIs, APIs deprecated for removal, disabled features, and changed behaviors.
2. Identifying key changes in JDK 24 and JDK 25.
3. Checking foundational changes from JDK 17, 18, and 23 that still impact applications.
4. Replacing legacy APIs or configurations with supported alternatives.
5. Scanning bytecode, JDK internals, and native access before upgrading.
6. Designing compatibility tests, rollout, and rollback plans.

**Scope:** this lesson focuses on changes that remain relevant when running an application on JDK 25. Removed flags, mechanisms, or APIs are mentioned to help identify legacy code and plan migration; they are not presented as new solutions.

## 2. Reading the Status of an API or Feature Correctly

Not every warning line in migration documentation carries the same urgency.

| Status | Meaning | Action |
| --- | --- | --- |
| **Removed** | The API/feature no longer exists in the target release. | Remove old calls and replace with another API or implementation. |
| **Deprecated** | The API still exists but should not be used in new code. | Plan replacement; check the reason for deprecation. |
| **Deprecated for removal** | The API is intended to be removed in a future release. | Prioritize migration; do not add new dependencies on it. |
| **Restricted** | The API still exists but requires specific runtime permissions or conditions. | Grant scoped permission or replace with a recommended API. |
| **Behavior changed** | The API remains, but return values, exceptions, or defaults changed. | Check tests and logic relying on old behavior. |
| **Obsolete option** | The flag may still be accepted but has no effect or is slated for removal. | Remove from startup scripts; do not rely on it to fix errors. |

A deprecated API is not necessarily removed in the very next release. Conversely, an API that is not deprecated but changes behavior can still break an application. Therefore, inspect compiler warnings, runtime warnings, release notes, and integration tests together.

## 3. Java SE APIs Directly Removed in JDK 25

According to the Oracle JDK Migration Guide, two Java SE API items are listed as removed in Java SE 25:

| Removed API | Reason / Impact | Migration Path |
| --- | --- | --- |
| **`javax.swing.plaf.synth.SynthLookAndFeel.load(URL)`** | The old overload was deprecated for removal. | Use **`load(InputStream, Class<?>)`** to load Synth files, or **`setStyleFactory(...)`** if the application supplies its own style factory. |
| **`javax.swing.plaf.basic.BasicSliderUI()`** | The no-arg constructor was accidentally exposed in JDK 16, deprecated for removal in JDK 23, and removed in JDK 25. | Use **`BasicSliderUI(JSlider)`** or let the Look and Feel create the UI delegate via **`createUI(JComponent)`**. |

Example migrating Synth Look and Feel loading:

~~~java
import javax.swing.UIManager;
import javax.swing.plaf.synth.SynthLookAndFeel;
import java.io.InputStream;

public final class SynthThemeLoader {

    public static void install() throws Exception {
        SynthLookAndFeel lookAndFeel = new SynthLookAndFeel();

        try (InputStream input = SynthThemeLoader.class
                .getResourceAsStream("/theme/synth.xml")) {
            if (input == null) {
                throw new IllegalStateException("theme/synth.xml not found");
            }
            lookAndFeel.load(input, SynthThemeLoader.class);
        }

        UIManager.setLookAndFeel(lookAndFeel);
    }
}
~~~

This example uses the overload still supported in Java 25. The `Class` parameter serves as the resource base so Synth can resolve relative paths in the theme file.

For `BasicSliderUI`, if you genuinely need to instantiate the delegate directly, pass a `JSlider`:

~~~java
import javax.swing.JSlider;
import javax.swing.plaf.basic.BasicSliderUI;

JSlider slider = new JSlider();
BasicSliderUI ui = new BasicSliderUI(slider);
~~~

In typical Swing applications, you should not instantiate UI delegates directly when the Look and Feel already manages that lifecycle.

## 4. `Socket` Constructors Can No Longer Create Datagram Sockets

JDK 25 changes the two deprecated `java.net.Socket` constructors that take a `stream` parameter. When `stream` is `false`, they throw `IllegalArgumentException`. These constructors can no longer be used to create UDP/datagram sockets.

Old pattern:

~~~java
// Old pattern: no longer valid in JDK 25
Socket socket = new Socket(address, port, false);
~~~

Correct pattern:

~~~java
import java.net.DatagramSocket;
import java.net.InetSocketAddress;

try (DatagramSocket socket =
        new DatagramSocket(new InetSocketAddress(0))) {
    socket.connect(remoteAddress, remotePort);
    // Send/receive DatagramPacket over UDP.
}
~~~

Distinguish clearly:

- **`Socket`** represents a stream connection such as TCP.
- **`DatagramSocket`** represents datagram communication such as UDP.

The two legacy constructors remain present, but their behavior changed and they are scheduled for removal in a future release. Do not keep them simply because the code still compiles.

## 5. Notable Behavioral Changes in JDK 25

Several changes do not cause compile errors in source code yet can make tests or production applications behave differently:

| Area | Change | Potential Impact |
| --- | --- | --- |
| Files on Windows | **`File.delete()`** no longer clears the DOS read-only attribute automatically before deleting a file. | Deletion returns `false` if a regular file has the read-only attribute. |
| Paths on Windows | Paths whose file/directory name components end with a space are rejected consistently. | `mkdir()` may return `false`; `createNewFile()` may throw `IOException`. |
| ICC profiles | Shared instances provided by the JDK no longer allow applications to modify profile data. | Calling mutating operations on shared instances may throw an exception. |
| Console | `System.console()` is no longer backed by JLine by default. | Advanced line editing/terminal experience may differ compared to JDK 22–24. |
| `jpackage` | Runtime images no longer include service bindings by default. | Service providers are absent from the runtime image unless explicitly added. |
| TLS 1.2/DTLS 1.2 | SHA-1 handshake signatures are disabled by default. | Connections to peers that only support SHA-1 handshake signatures may fail. |

### 5.1. Deleting Read-Only Files on Windows

Starting in JDK 25, `File.delete()` returns `false` for regular files with the DOS read-only attribute. Previously, the JDK cleared that attribute before attempting deletion; the two operations were non-atomic and could leave the file with modified attributes if deletion failed.

If business logic legitimately allows deleting read-only files, clear the attribute explicitly:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.DosFileAttributeView;

static void deleteReadOnlyFile(Path path) throws IOException {
    DosFileAttributeView dos =
            Files.getFileAttributeView(path, DosFileAttributeView.class);

    if (dos != null && dos.readAttributes().isReadOnly()) {
        dos.setReadOnly(false);
    }

    Files.delete(path);
}
~~~

Only clear the read-only flag when permitted by business policy. Do not treat file attributes as a way to bypass OS access controls.

JDK 25 provides the property **`jdk.io.File.allowDeleteReadOnlyFiles=true`** to temporarily restore the old behavior. This is a compatibility switch for the transition period; fix the deletion code and remove the property from long-term configurations.

### 5.2. Paths Ending with a Space on Windows

File or directory names with components ending in a space are not valid pathnames on Windows. JDK 25 makes file operations fail consistently instead of occasionally appearing to succeed.

Validate filenames coming from users, imports, batches, or external systems. If business rules allow normalizing names, normalize at the data ingestion boundary and log the change. Do not silently trim every system path, as that could collapse two distinct names into the same file.

### 5.3. Console No Longer Uses JLine by Default

In JDK 22–24, the default implementation of `System.console()` was based on JLine. JDK 25 returns the JLine implementation to opt-in mode. If an application depends on line editing, history, or advanced terminal features, test in real terminal/IDE environments.

If those features are a product requirement, declare and use a terminal library as a direct dependency rather than relying on the internal implementation of `System.console()`.

## 6. `jpackage` No Longer Automatically Binds Service Providers

Starting in JDK 25, `jpackage` creates runtime images without automatically including service bindings. The runtime image may contain fewer modules than images created with earlier JDKs.

This can affect applications that use:

- `ServiceLoader`.
- JDBC drivers discovered via service providers.
- Logging providers.
- Plugins or frameworks locating implementations via module service bindings.
- Service implementations on the module path that are not added explicitly.

If the runtime image needs service providers, add `--bind-services` to `jpackage`'s jlink options:

~~~bash
jpackage --name OrdersApp ^
  --input input ^
  --main-jar orders-app.jar ^
  --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services"
~~~

In the Windows example, `^` is the `cmd.exe` line-continuation character; in PowerShell, you can write the command on one line or use a backtick for line continuation. On Linux/macOS, use a backslash for line continuation.

Do not add `--bind-services` out of habit to every image. Check which service providers the application actually needs, then confirm the modules are present in the image with `java --list-modules` and run a smoke test on the exact packaged runtime image.

## 7. TLS Security and Cryptographic Provider Changes

A JDK upgrade can break an existing connection or cryptographic operation even when source code is unchanged. Two areas to check in JDK 25:

### 7.1. SHA-1 in TLS/DTLS 1.2 Handshakes

JDK 25 disables SHA-1 handshake signatures by default for TLS 1.2 and DTLS 1.2, including:

- **`rsa_pkcs1_sha1`**
- **`ecdsa_sha1`**
- **`dsa_sha1`**

This applies to signatures during the handshake; it does not mean every SHA-1 signature across all data formats is removed at the same time.

If a connection fails after upgrading, inspect JSSE logs and the peer's algorithm configuration. The durable solution is to update server/client, certificates, and TLS settings to use supported modern signature algorithms. Do not re-enable SHA-1 simply to keep legacy connections working.

### 7.2. SunPKCS11 Drops Certain PBE `SecretKeyFactory` Implementations

JDK 25 removes password-based `SecretKeyFactory` implementations in the `SunPKCS11` provider, such as:

- **`PBEWithHmac[MD]AndAES_128`**
- **`PBEWithHmac[MD]AndAES_256`**
- **`HmacPBE[MD]`**

where `[MD]` can be `SHA1`, `SHA224`, `SHA256`, `SHA384`, or `SHA512`. The old implementations produced key encodings different from the corresponding `SunJCE` implementations, easily causing confusion and interoperability errors.

If the application calls these algorithms via `SunPKCS11`, verify the actual provider and intended use. For general password-based encryption, use a supported provider such as `SunJCE` when appropriate; if HSM execution is required, verify native PKCS#11 mechanisms supported by the device/provider and test key encoding compatibility.

JDK 25 also improves `SunJCE` PBE to support Unicode passwords via UTF-8. If the system uses non-ASCII passwords, re-verify encryption/decryption at both ends and confirm they share the same password-to-bytes conversion rules.

### 7.3. Root Certificates Removed from `cacerts`

JDK 25 removes expired or discontinued root certificates, including Baltimore CyberTrust Root after its expiration date and two Camerfirma roots. If the system connects to legacy endpoints, chains may no longer be trusted as before.

Do not automatically re-add removed roots. Inspect the chain, issuer, and validity period; ask partners to update their certificate chain to a currently trusted CA. If your organization manages its own truststore, review your organization's trust policies and certificate lifecycle.

## 8. Security Manager Has Been Disabled Since JDK 24

This is a change that must be handled when upgrading from JDK 17 or 21 to JDK 25. JDK 24 **permanently disabled the Security Manager**. The APIs remain for partial compatibility, but they no longer enforce the old permission model.

Important behaviors:

| API/Configuration | Behavior on JDK 24+ |
| --- | --- |
| Launching with **`-Djava.security.manager`** | JVM reports an error and exits. |
| **`System.setSecurityManager(...)`** | Throws `UnsupportedOperationException`. |
| **`System.getSecurityManager()`** | Always returns `null`. |
| **`SecurityManager.checkPermission(...)`** | Throws `SecurityException`/`AccessControlException` per API. |
| **`AccessController.doPrivileged(...)`** | Executes the action immediately, as if no Security Manager is present. |
| **`Policy.setPolicy(...)`** | Throws `UnsupportedOperationException`. |
| **`Subject.getSubject(...)`** | Throws `UnsupportedOperationException`. |

For JAAS, migrate:

- **`Subject.getSubject(AccessController.getContext())`** to **`Subject.current()`**.
- **`Subject.doAs(...)`** to **`Subject.callAs(...)`**.

There is no direct Java API replacement for the Security Manager. If the application used it to sandbox plugins or untrusted code, move the security boundary outside the JVM: separate processes, separate OS users, containers, least-privilege filesystem/network permissions, and controlled IPC.

If a library merely calls `System.getSecurityManager()` to check for `null` or calls `AccessController.doPrivileged()` in an old idiom, it may continue running, but those calls no longer provide sandboxing. Audit the actual intent rather than merely suppressing warnings.

## 9. JNI, FFM, and Native Access Permissions

Since JDK 24, JNI usage and Foreign Function & Memory API restricted methods are subject to native access restrictions. By default, ungranted calls still run while emitting warnings; in a future release, the default behavior will shift to denying them.

Cases to audit:

- **`System.loadLibrary(...)`**, **`System.load(...)`**.
- **`Runtime.loadLibrary(...)`**, **`Runtime.load(...)`**.
- **`native`** method declarations.
- FFM restricted methods such as reinterpret operations or native memory access.

First, scan the JAR:

~~~bash
jnativescan --release 25 --class-path app.jar
~~~

If the application uses the module path:

~~~bash
jnativescan --release 25 --module-path mods --add-modules com.example.app
~~~

To obtain the list of modules needing native access:

~~~bash
jnativescan --release 25 --class-path app.jar --print-native-access
~~~

After identifying which modules genuinely need it, enable native access selectively:

~~~bash
java --enable-native-access=com.example.nativebridge -m com.example.app/com.example.Main
~~~

If code resides on the classpath (unnamed module), **`--enable-native-access=ALL-UNNAMED`** can be used. This grants broad permission to all classpath code; use it only after inventorying and accepting that scope.

Run integration tests with:

~~~bash
java --illegal-native-access=deny --enable-native-access=com.example.nativebridge -jar app.jar
~~~

`deny` helps catch ungranted native calls before the JDK changes its default. `jnativescan` is static analysis and cannot see every path created dynamically through reflection or runtime configuration; functional testing is still required.

Note: **`--illegal-native-access`** is also slated for removal in a future release. Use **`deny`** mode only as a transitional testing step on JDK 25; long-term configuration should focus on granting **`--enable-native-access`** to the right modules and eliminating unnecessary native call paths.

## 10. `sun.misc.Unsafe` and Accessing JDK Internals

Two groups of issues are often conflated yet require different handling:

### 10.1. Memory-Access Methods of `sun.misc.Unsafe`

The memory-access methods of `sun.misc.Unsafe` have been deprecated for removal since JDK 23. JDK 24 and newer emit runtime warnings when they are called. The `sun.misc.Unsafe` class remains present in JDK 25, but it should not be treated as a stable, supported API.

Replacement directions depend on the goal:

| Legacy Purpose | Replacement Direction |
| --- | --- |
| Typed read/write of fields or memory locations | `VarHandle` |
| Accessing native memory or calling native functions | Foreign Function & Memory API |
| Atomic updates and memory ordering | `VarHandle` with appropriate access modes |
| Native resource management | `Arena`, `MemorySegment`, and try-with-resources via FFM API |

Do not mechanically translate every `Unsafe` call into a `VarHandle` call. Inspect the memory ordering, alignment, lifetime, bounds, and concurrency semantics of the original operation.

### 10.2. Strong Encapsulation Since JDK 17

JDK 17 and later strongly encapsulate JDK internals. Reflection accessing private fields/methods in unopened `java.*` packages can throw `InaccessibleObjectException`. `--illegal-access` has been obsolete since JDK 17 and does not reopen access.

If a legacy library needs access to public types in an unexported package, `--add-exports` can open compile/runtime access. If reflection into non-public members is needed, `--add-opens` can open a specific package.

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
~~~

This is only a scoped workaround to confirm root cause or while waiting for a library upgrade. Do not blindly add `--add-opens` across all modules; update the library to use public APIs and remove the opening flags once migrated.

## 11. Changes Introduced in JDK 17, 18, and 23 That Still Affect JDK 25

When upgrading from JDK 8 or 11, you cannot read only the JDK 25 change list. The following intermediate changes remain in effect:

| Version | Change | Risk When Application Still Relies on Old Behavior |
| --- | --- | --- |
| JDK 9 | Module system, modular runtime image, `rt.jar`/`tools.jar` removed. | Tools looking for `rt.jar`, reading bootstrap loader classpath, or relying on extension mechanism fail. |
| JDK 9–17 | Strong encapsulation applied progressively; JDK 17 closes internal access by default. | Reflection into private JDK fields/methods throws `InaccessibleObjectException`. |
| JDK 18 | UTF-8 becomes default charset across all operating systems. | Reading/writing text files relying on legacy Windows code pages may alter content. |
| JDK 23 | Legacy `JRE`/`COMPAT` locale data removed. | `java.locale.providers=JRE,CLDR` no longer restores legacy locales. |
| JDK 23 | Memory-access methods of `sun.misc.Unsafe` deprecated for removal. | JDK 24+ emits runtime warnings when called. |
| JDK 24 | Security Manager disabled. | Sandboxes or permission checks based on Security Manager no longer take effect. |
| JDK 24 | JNI/FFM native access emits warnings unless granted. | Applications needing native access must declare permitted modules; future releases will deny by default. |
| JDK 24 | ZGC supports only generational mode. | Configurations or scripts requesting non-generational ZGC must be removed. |

### Default Charset

On JDK 17 and earlier, the default charset depended on the environment. Since JDK 18, the default charset is UTF-8. Specify the charset explicitly when reading/writing formatted data:

~~~java
Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, content, StandardCharsets.UTF_8);
~~~

For protocols or files with a fixed encoding, always pass an explicit charset instead of relying on `Charset.defaultCharset()`.

### Locale and Date/Time Formatting

CLDR has been the default locale data since JDK 9; the legacy locale provider was removed in JDK 23. If the application depends on exact date/month strings, currencies, or country names per locale, test both formatting and parsing.

Do not use formatted display strings as an interchange format between systems. Use fixed protocol formats, such as ISO-8601 for dates/times, and explicit locales for display content.

## 12. APIs and Flags Deprecated for Removal in JDK 25

Several items still run but must be reviewed before upgrading:

| API/Flag | Status in JDK 25 | Handling Guidance |
| --- | --- | --- |
| **`UseCompressedClassPointers`** | Deprecated; uncompressed option slated for removal. | Remove `+` or `-` flag from startup options; compressed class pointers are already the default. |
| **`java.locale.useOldISOCodes`** | Deprecated; setting `true` has no effect. | Remove the property and update code/outputs to current ISO codes. |
| **`DescriptorSupport`** XML interchange | XML constructors/methods and `XMLParseException` deprecated for removal. | Stop using legacy XML interchange; if metadata storage is needed, choose an application-managed format and serializer. |
| **`Object.finalize()`** | Deprecated for removal since JDK 18; still exists but should not be used for cleanup. | Use `AutoCloseable` and try-with-resources for resources needing explicit closing; `Cleaner` is only a fallback safeguard. |
| **`Permission` classes** tied to Security Manager | Multiple classes deprecated for removal. | Audit code using `Permission` for Security Manager checks; move protection boundaries outside the JVM. |
| **`-Djdk.lang.Process.launchMechanism=VFORK`** on Linux | Deprecated due to inherent risks. | Use the default `posix_spawn`-based mechanism; consider `FORK` only with verified justification. |

The permission classes deprecated for removal include several classes across `java.security`, `java.io`, `java.net`, JMX, JFR, and the Attach API. This does not mean the entire JMX, JFR, or Attach APIs were removed; only the Security Manager-dependent classes/permissions cited in the release notes are marked.

Do not keep configuring deprecated flags simply because they do not fail immediately. Each such flag adds burden for the next JDK upgrade.

## 13. Monitoring and JMX Changes

JDK 25 removes several very old JMX system properties that existed only for legacy compatibility behavior:

- **`jmx.extend.open.types`**
- **`jmx.invoke.getters`**
- **`jdk.jmx.mbeans.allowNonPublic`**
- **`jmx.mxbean.multiname`**
- **`jmx.tabular.data.hash.map`**
- **`jmx.remote.x.buffer.size`**

For the remote notification buffer, the proper property name since JDK 6 has been **`jmx.remote.x.notification.buffer.size`**. Remove the old alias and use the proper name.

JDK 25 removes periodic sampling functionality in PerfData, including `StatSampler`. The **`-XX:PerfDataSamplingInterval`** flag is marked obsolete and slated for removal in a future release; it should not be described as completely removed in JDK 25. Several **`sun.rt._sync*`** counters were also removed. If monitoring agents read PerfData or these internal counters directly, update the agents.

Maintained alternatives:

- Use standard JMX APIs for heap, runtime, and garbage collector metrics.
- Use JFR events for monitor contention and detailed JVM activity.
- Use Micrometer/application metrics endpoints for business metrics.

For the removed monitor counters, the JDK release notes suggest JFR events such as **`jdk.JavaMonitorEnter`**, **`jdk.JavaMonitorWait`**, **`jdk.JavaMonitorNotify`**, **`jdk.JavaMonitorInflate`**, **`jdk.JavaMonitorDeflate`**, and **`jdk.JavaMonitorStatistics`** depending on the metric needed.

## 14. Scanning Deprecated and Internal APIs Before Upgrading

Do not search only source code by API name. Third-party dependencies are precompiled and can contain bytecode calling old APIs.

### 14.1. `jdeprscan`

`jdeprscan` scans JARs or class files for calls to deprecated Java SE APIs:

~~~bash
# List APIs deprecated for removal in Java SE 25
jdeprscan --release 25 --list --for-removal

# Scan the application JAR
jdeprscan --release 25 --for-removal build/orders-app.jar

# Scan all deprecated Java SE APIs
jdeprscan --release 25 build/orders-app.jar
~~~

If the tool cannot find dependency classes, provide the classpath with `--class-path`. `jdeprscan` reports only deprecated APIs belonging to Java SE; it does not scan third-party library deprecations.

### 14.2. `jdeps`

`jdeps` finds dependencies on JDK-internal APIs:

~~~bash
jdeps --jdk-internals --recursive build/orders-app.jar
~~~

To view dependency modules:

~~~bash
jdeps --list-deps build/orders-app.jar
~~~

If the JAR is a multi-release JAR, select the version to analyze with `--multi-release 25`.

### 14.3. `jnativescan`

`jnativescan` scans native method declarations and restricted method calls:

~~~bash
jnativescan --release 25 --class-path build/orders-app.jar
~~~

With a module path, pass `--module-path` and `--add-modules`. Use `--print-native-access` to get the list of modules needing native access declarations.

### 14.4. Limitations of Scanning Tools

No tool completely replaces runtime testing:

- `jdeprscan` does not find deprecations in third-party dependencies.
- `jdeps` does not detect all string-based reflection or dynamically generated access paths.
- `jnativescan` does not audit C/C++ native code and cannot know every dynamically configured library loading path.
- Tools do not prove that a TLS peer, database driver, or HSM is compatible with new policies.

Combine bytecode scanning, source searching, dependency updates, and integration tests on the target JDK.

## 15. Inspecting Dependencies and Runtime Images

Before upgrading, list:

1. JDK vendor, build, OS, and architecture.
2. Frameworks, application servers, JDBC drivers, logging providers, and agents.
3. JARs using reflection or JDK internals.
4. JNI libraries, FFM code, native images/agents, and HSM providers.
5. JVM flags, system properties, security properties, and environment variables.
6. Runtime images built with `jlink` or `jpackage`.

Verify libraries via the vendor's own release notes and framework versions. Do not assume a library that ran on JDK 21 automatically runs properly on JDK 25 just because its bytecode class-file version is compatible.

### Checking a `jpackage` Image

If the application uses `ServiceLoader`, after creating the runtime image:

~~~bash
java --list-modules
~~~

Verify that the providers are actually packaged and run a smoke test using the runtime inside the image, not just the JDK installed on the development machine. The runtime image may omit service provider modules if `--bind-services` was forgotten.

## 16. Designing Change-Specific Compatibility Tests

Do not run only generic unit tests. Each change needs dedicated verification tests:

| Change Group | Required Test |
| --- | --- |
| Removed API | Compile all source and run tests instantiating affected UI/drivers. |
| UDP Socket | Test creating sockets, sending/receiving datagrams, and timeouts. |
| Windows files | Test deleting read-only files, trailing-space paths, and empty pathnames on Windows. |
| Console | Test in a real terminal, IDE, and console-less environments. |
| `jpackage` | Run `ServiceLoader` and inspect modules inside the runtime image. |
| Security Manager | Test startup scripts and libraries that previously checked permissions. |
| Native access | Run with `--illegal-native-access=deny`, grant required module access, and test JNI/FFM. |
| TLS/PKCS11 | Test handshake to real peers, certificate chains, providers, and HSM operations. |
| Charset/locale | Test UTF-8 files, date/time, number, and currency parse/format with production locales. |
| Unsafe/JDK internals | Run tests on the target JDK and inspect warnings/inaccessible access. |

### Comparing Pre- and Post-Upgrade Results

For each key test, record:

- JDK vendor and `java -version`.
- Full JVM options.
- Output or exit code.
- New warnings on stderr.
- Logs from TLS, providers, native libraries, and service loaders where relevant.
- Startup time, latency, and GC if the change affects performance.

A passing test with new warnings still needs triage. Warnings about native access or `Unsafe` can signal a library that will be blocked in a future release.

## 17. Controlled Upgrade Workflow

~~~mermaid
flowchart TD
    A["Lock target JDK and environment"] --> B["Scan deprecated APIs / JDK internals / native"]
    B --> C["Update code and dependencies"]
    C --> D["Build on target JDK"]
    D --> E["Unit + integration tests"]
    E --> F["Test native access deny and TLS/provider"]
    F --> G["Package runtime image and smoke test"]
    G --> H["Canary / staging"]
    H --> I{"SLOs and behavior pass?"}
    I -->|No| J["Isolate and roll back"]
    I -->|Yes| K["Expand rollout"]
    K --> L["Monitor remaining warnings and deprecations"]
~~~

### Phase 1 — Inventory

Collect all JDK options, properties, dependencies, modules, providers, and native libraries. Save current configurations for comparison.

### Phase 2 — Static Scan

Run `jdeprscan`, `jdeps --jdk-internals`, and `jnativescan`. Classify findings by severity:

- Build blocker.
- Runtime failure.
- Warning to resolve before the next release.
- Internal API workaround to eliminate.

### Phase 3 — Migration

Replace removed APIs, remove old flags, update dependencies, and update native access grants. Avoid bundling everything into one giant patch when changes can be separated by cause.

### Phase 4 — Test on Real JDK

Use the exact vendor/build that will be deployed. Run tests on the production OS and architecture; verify the packaged runtime image.

### Phase 5 — Canary and Rollout

Roll out to a fraction of traffic; compare error rate, latency, heap, GC, TLS failures, and warning logs. Keep the ability to roll back to the previous JDK/runtime image throughout the rollout.

## 18. Priority Table When Upgrading from Older JDKs to JDK 25

| Priority | Item | Reason |
| --- | --- | --- |
| **P0 — upgrade blocker** | Security Manager startup/custom policy; removed Java SE APIs; denied native access. | JVM fails to start or code cannot execute. |
| **P1 — check early** | Reflection into JDK internals; `sun.misc.Unsafe`; JNI/FFM; TLS SHA-1; PKCS11 provider. | Can cause runtime failures or security-related warnings. |
| **P1 — platform tests** | File delete/read-only, trailing-space paths, Console, Swing UI. | Behavior varies by OS or desktop runtime. |
| **P1 — packaging** | `jpackage` service bindings and custom runtime modules. | Packaged application may lack providers/modules when run standalone. |
| **P2 — config cleanup** | JMX legacy properties, PerfData sampling, `sun.rt._sync*` counters, deprecated flags. | Agents or monitoring scripts may lose metrics. |
| **P2 — data tests** | UTF-8 default, CLDR locales, ISO codes, and format/parse. | Input/output data may differ from before. |
| **P2 — prepare for later releases** | Finalization, permission classes, `UseCompressedClassPointers`, `VFORK`. | Not all are removed yet, but they are on the removal path. |

P0/P1 does not mean every application is affected. This is the verification priority order based on the actual inventory.

## 19. Practical Exercises

### Exercise A — Scan a JAR Before Upgrading

Run `jdeprscan --release 25 --for-removal`, `jdeps --jdk-internals --recursive`, and `jnativescan --release 25`. Record dependencies or APIs requiring action.

**Pass:** distinguishes all three warning categories and states the limitations of each tool.

### Exercise B — Fix Removed APIs

Create a test branch calling `BasicSliderUI()` or `SynthLookAndFeel.load(URL)`. Migrate to constructors/overloads supported in Java 25 and run Swing tests.

**Pass:** code compiles on JDK 25 and no longer calls removed APIs.

### Exercise C — Test Files on Windows

Create a read-only file and attempt deletion with `File.delete()`. Check the return value, then use `DosFileAttributeView` to clear read-only before deleting.

**Pass:** understands the JDK 25 change and does not rely on the compatibility property long-term.

### Exercise D — Test Native Access

Use a JAR with JNI or FFM. Run `jnativescan`, then run the application with `--illegal-native-access=deny` and grant access only to the required modules.

**Pass:** identifies modules needing native access and avoids enabling `ALL-UNNAMED` unless required.

### Exercise E — Test Runtime Image

Package an application using `ServiceLoader` with `jpackage`. Compare the default runtime image with an image built with `--bind-services`.

**Pass:** explains why service providers can disappear in a JDK 25 runtime image.

### Exercise F — Audit Security Manager

Find code and dependencies calling `System.setSecurityManager`, `AccessController`, `Policy`, or `Subject.getSubject`. Classify which parts are only compatibility wrappers and which previously enforced sandboxing.

**Pass:** proposes appropriate replacements; does not assume `doPrivileged` still provides a security boundary.

### Exercise G — Test TLS and Providers

Connect to a test endpoint supporting only SHA-1 TLS handshakes or using PBE via `SunPKCS11`. Identify the failure on JDK 25 and propose updating the peer/provider.

**Pass:** understands cryptographic changes are security policy and does not automatically re-enable weak algorithms.

## 20. Self-Check Questions

1. How do source compatibility, binary compatibility, and behavioral compatibility differ?
2. Which two Java SE APIs does Oracle list as removed in Java 25?
3. Why can `Socket` constructors with `stream=false` no longer create UDP sockets?
4. How does `File.delete()` on Windows change for read-only files?
5. Why can a runtime image from `jpackage` miss service providers in JDK 25?
6. In which JDK was Security Manager disabled, and how does `System.setSecurityManager()` respond?
7. When is `--enable-native-access` needed, and how do you find which modules need permission?
8. What distinct issues do `jdeprscan`, `jdeps`, and `jnativescan` detect?
9. Why is `--illegal-access` no longer a solution for strong encapsulation?
10. Has `sun.misc.Unsafe` been completely removed in JDK 25? Which APIs are replacement paths?
11. Why can default charset and locale data alter output even when code does not change?
12. To what scope is SHA-1 disabled in TLS 1.2?
13. What is the status of `UseCompressedClassPointers` and `java.locale.useOldISOCodes`?
14. Why must tests run on the packaged runtime image rather than only on the installed JDK?

## 21. Official References

- [Oracle JDK Migration Guide — Release 25](https://docs.oracle.com/en/java/javase/25/migrate/index.html): upgrade workflow and changes per release.
- [Removed APIs — Java SE 25](https://docs.oracle.com/en/java/javase/25/migrate/removed-apis.html): list of Java SE APIs removed from JDK 11 through JDK 25.
- [Removed Tools and Components — JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/removed-tools-components.html): removed or deprecated features, options, properties, and tools.
- [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): behavioral, API, security provider, and compatibility changes.
- [Security Manager Is Permanently Disabled — Java SE 25](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html): API behavior after JEP 486.
- [Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html): UTF-8 default, CLDR, strong encapsulation, Security Manager, finalization, and native access.
- [The jdeprscan Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html): scanning deprecated Java SE APIs.
- [The jdeps Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): dependency analysis and JDK-internal APIs.
- [The jnativescan Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jnativescan.html): scanning JNI declarations and restricted native methods.
- [Restricted Methods — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/doc-files/RestrictedMethods.html): native access restrictions.
- [Packaging Overview — jpackage](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): runtime images and service bindings.
- [JEP 403 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/403): strong encapsulation.
- [JEP 421 — Deprecate Finalization for Removal](https://openjdk.org/jeps/421): path to replacing finalization.
- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471): replacing Unsafe memory-access methods.
- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): native access restrictions.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): Security Manager disabled.
- [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498): runtime warnings for Unsafe memory access.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change.
- [JEP 252 — Use CLDR Locale Data by Default](https://openjdk.org/jeps/252): locale data change.

**Currency note:** Examples and target lists in this lesson use JDK 25 as the target runtime. When moving to a newer JDK, inspect the migration guide and release notes for that exact target release because additional APIs or flags may have been removed. Do not treat compatibility properties, `--add-opens`, or re-enabling weak algorithms as long-term upgrade solutions.

**Required submission:** API/flag/dependency inventory table, `jdeprscan`/`jdeps`/`jnativescan` output, list of fixed changes, OS and security provider compatibility tests, `jpackage` runtime image results, and an evidence-backed rollout/rollback decision. The submission must demonstrate that you caught removed APIs, restricted access, and behavioral changes before deploying JDK 25.
