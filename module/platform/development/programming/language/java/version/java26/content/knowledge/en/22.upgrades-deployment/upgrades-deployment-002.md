# Reading Compatibility Changes Before Moving to Java 26

Upgrading an application to Java 26 requires evaluating compilation, bytecode linkage, and runtime behavior. A project may compile cleanly and still fail at runtime because an API was removed, a library uses deep reflection, a TLS certificate is no longer trusted, a JVM flag is obsolete, or locale data changed. Therefore, before switching the production runtime, compile a list of changes from intermediate JDKs, scan the application and dependencies, run trials on the exact target JDK/vendor planned for deployment, and test under realistic workloads.

This lesson focuses on changes that still have impact when moving to JDK 26, how to distinguish removed APIs from APIs newly marked deprecated, compatibility analysis tools, and the rollout process. New features still in preview or incubator status are identified separately to avoid inadvertently introducing unstable APIs into production contracts.

## Learning objectives

After this lesson, you will be able to:

- Distinguish source compatibility, binary compatibility, and behavioral compatibility.
- Identify which release notes to read when upgrading from an older JDK to JDK 26.
- Use `jdeprscan`, `jdeps`, `javac`, `jcmd`, and test suites to uncover risks before upgrading.
- Identify APIs, tools, and JVM options removed in JDK 26.
- Distinguish removed, deprecated for removal, and proposed for removal changes.
- Test behavioral changes in HTTP, TLS, JMX, JDBC, locale, time zone, and JVM defaults.
- Detect libraries mutating `final` fields via deep reflection.
- Distinguish finalized Java 26 features from preview and incubator features.
- Build an upgrade plan with baselines, canarying, rollback, and post-deployment verification.

## 1. Define the compatibility scope to inspect

JDK 26 is not just a new compiler. It encompasses the Java language, Java SE APIs, the JVM, tools, security providers, Unicode/locale/time zone data, and default implementations. When reading about a change, identify which layer of the system it affects.

| Compatibility type | Question to answer | Example failure |
|---|---|---|
| Source compatibility | Does old source still compile? | `javac` reports a removed API symbol cannot be found |
| Binary compatibility | Do old class files still link against the new runtime? | `NoSuchMethodError`, `NoClassDefFoundError` |
| Behavioral compatibility | Does the program still produce the same results and behavior? | HTTP timeout covers response body, number formatting changes, TLS handshake fails |
| Operational compatibility | Does the application run properly in current containers, OS, and pipelines? | JVM flag no longer exists, memory sizing differs, build tool lacks JDK support |
| Security compatibility | Do certificate, algorithm, and provider policies still accept old configs? | Certificate chain no longer trusted, JCE provider cannot be authenticated |

Do not stop at a passing compile. Old binaries may run until a rare branch invokes a removed method; unit tests may miss a formatting change that occurs only under a specific locale; TLS may fail only when connecting to a specific CA or server.

## 2. Read the right migration guides and release notes

Primary upgrade references are the Oracle JDK Migration Guide, JDK Release Notes, Java SE API Specification, and documentation from the JDK vendor you will deploy. Release notes list compatibility-impacting changes; the migration guide consolidates changes across multiple releases.

If upgrading from JDK 17 to JDK 26, review changes from JDK 18 through JDK 26, not just the JDK 26 page. If upgrading from JDK 21 to JDK 26, review releases from JDK 22 through JDK 26. Changes like UTF-8 default charset, Security Manager, annotation processing, and locale providers appeared in earlier releases yet still impact upgrades reaching JDK 26.

Oracle describes three compatibility categories in release notes:

- **Source:** ability to compile existing source code.
- **Binary:** ability to link compiled class files.
- **Behavioral:** runtime semantics of the code.

Read in this order:

1. Getting Started and Preparing for Migration to understand the overall workflow.
2. Significant Changes in JDK 26 to identify major features and shifts.
3. Removed APIs, Removed Tools and Components to find hard breaks.
4. Security Updates to check certificates, algorithms, providers, and TLS.
5. Deprecated APIs and options marked deprecated for removal.
6. Release notes for every intermediate JDK since your current runtime.
7. Compatibility notes for frameworks, JDBC drivers, application servers, agents, and third-party libraries.

A change marked *removed* can break compilation of old source or cause old bytecode to throw linkage errors. An API *deprecated for removal* may still exist now, but must be replaced before a future release. An API *proposed for removal* is an advance notice of intent, not yet a removed API.

## 3. Inventory the environment before running analysis

Record every place Java runs, not just developer machines:

| Category | Information to inventory |
|---|---|
| Runtime | Vendor, JDK build/update, architecture, OS, libc, and container base image |
| Build | Maven/Gradle wrapper, compiler toolchain, test runner, annotation processors, and plugins |
| Application | Artifacts, dependency locks, multi-release JARs, module path/classpath, startup scripts |
| JVM options | `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `JAVA_OPTS`, service flags, GC flags, and diagnostic flags |
| Libraries | Frameworks, ORM, JSON/XML, logging, HTTP client/server, JDBC drivers, JMX, and security providers |
| Runtime extensions | Java agents, APM/profilers, JVMTI agents, JNI/FFM native libraries, and custom class loaders |
| Security | Truststore, keystore, TLS versions/ciphers, certificate chains, crypto providers, JAR signing |
| Operations | Heap/memory limits, CPU quotas, readiness, health checks, autoscaling, and shutdown behavior |

Extract information from the actual running process:

```bash
java -version
javac -version
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
```

`java -version` in a terminal may point to a different JDK than the service running inside a container or launched by a service manager. `jcmd` must run on the same host and typically under the same user/group that launched the JVM.

Inspect environment variables and startup configuration files for indirectly passed JVM options. A flag absent from source code can still prevent the JVM from starting after a JDK upgrade.

## 4. Use analysis tools before running the application

### `jdeprscan`: finding deprecated Java SE APIs

`jdeprscan` scans class files, class directories, or JARs for deprecated Java SE APIs. To list APIs marked deprecated for removal in Java 26:

```bash
jdeprscan --release 26 --list --for-removal
```

To scan a built artifact:

```bash
jdeprscan --release 26 --for-removal \
  --class-path "lib/*" \
  build/libs/application.jar
```

To scan all deprecated APIs, omit `--for-removal`:

```bash
jdeprscan --release 26 \
  --class-path "lib/*" \
  build/libs/application.jar
```

`jdeprscan` only detects deprecated APIs belonging to Java SE; it does not report deprecated APIs from third-party libraries. Review dependency release notes and compiler warnings to assess those.

### `jdeps`: finding JDK internal APIs

Run `jdeps` to find dependencies on JDK internal packages/classes:

```bash
jdeps --jdk-internals \
  --class-path "lib/*" \
  build/libs/application.jar
```

You can analyze dependencies recursively with `-R`:

```bash
jdeps -R --jdk-internals \
  --class-path "lib/*" \
  build/libs/application.jar
```

JDK internal APIs are not stable Java SE contracts. If `jdeps` finds a dependency, prefer standard replacements such as `java.util.Base64`, `VarHandle`, or the Foreign Function & Memory API depending on the case. `--add-exports` and `--add-opens` should only serve as clearly scoped workarounds during migration; they do not turn internal APIs into supported APIs.

Because `jdeps` performs static analysis, it cannot fully detect access via reflection, dynamically constructed class names, JNI, or native code reading JVM structures directly. Combine it with runtime logs, tests, JFR, and source reviews of agents/native libraries.

### Checking compiler warnings and behavior

Compile with JDK 26 to surface new warnings/errors:

```bash
javac --release 26 -Xlint:deprecation -d build/classes @sources.txt
```

If the application must still emit bytecode for an older Java release, choose the corresponding release, such as `--release 21`; the source must then avoid APIs introduced in Java 26. Use `--release` to align language level, API surface, and target class file version. Do not combine `--release` with `-source` or `-target`.

## 5. APIs and tools removed in JDK 26

The items below are hard breaks to search for in source code, dependencies, scripts, and configuration.

| Removed component | Potential impact | Remediation |
|---|---|---|
| Applet API: `java.applet`, `Applet`, `AppletContext`, `AppletStub`, `AudioClip`, `javax.swing.JApplet`, `AppletInitializer` | Old source fails to compile; bytecode calling removed classes fails to link | Replace applet architecture with a supported web or desktop application; stop relying on browser plug-ins |
| `Thread.stop()` | New source fails to compile; old bytecode may throw `NoSuchMethodError` | Use interruption, cancellation tokens, timeouts, and cooperative resource closing |
| `DatagramSocketImpl.setTTL/getTTL()` and `MulticastSocket.setTTL/getTTL/send(DatagramPacket, byte)` | Multicast code using legacy TTL APIs fails to compile or link | Use integer `setTimeToLive(int)`/`getTimeToLive()` APIs and redesign send operations using supported APIs |
| XML interchange in `javax.management.modelmbean.DescriptorSupport` | Constructor taking XML, `toXMLString()`, and `XMLParseException` are removed | Use an application-managed serialization format instead of the removed XML interchange |
| `jrunscript` | Scripts relying on this tool fail to run | Use `jshell` for interactive Java or a separate supported scripting runtime |
| Module `jdk.jsobject` in Oracle JDK | JavaFX/browser bridge applications may miss the module | Check JavaFX version; `jdk.jsobject` is shipped with JavaFX 24 and later |
| InfiniBand Sockets Direct Protocol (SDP) and `com.sun.sdp.conf` | SDP configuration no longer has effect; SDP-based connections may fail | Move to a transport supported by current OS/JDK, such as TCP or a vendor-maintained InfiniBand solution |
| `jdk.nio.path.useNormalizationFormD` property on macOS | Legacy path normalization config is no longer recognized | Use current APFS path semantics; remove reliance on the HFS+ compatibility property |

JDK 26 also removes finalization methods from several `javax.imageio.stream` classes. If third-party ImageIO plugins rely on finalization to flush or release native resources, update the plugins and close streams explicitly via `close()`/try-with-resources.

`Object.finalize()` and the overall finalization mechanism are not yet removed in Java 26, though they were deprecated for removal in earlier releases. Do not write new code relying on finalizers; migrate to `AutoCloseable` for resources with deterministic lifetimes or `Cleaner` for appropriate fallback cleanup.

### Distinguishing removed from proposed for removal

APIs such as `SecurityManager`, `AccessController`, certain permission classes, and `java.beans.beancontext` may appear in lists of APIs proposed for removal or deprecated for removal. Do not document them as already deleted from JDK 26. Verify exact status in the target release's API Specification and `jdeprscan --release 26 --for-removal` output.

Security Manager was permanently disabled in JDK 24; APIs remain in some cases for compatibility, but it is no longer a sandbox mechanism protecting code. Applications relying on `System.setSecurityManager` or policy-based sandboxing must migrate to isolation via processes, containers, OS permissions, or deployment-layer security mechanisms.

## 6. Removed or deprecated JVM options

JDK 26 continues removing very old options and marks several tuning options as deprecated for removal. Check all startup scripts, Dockerfiles, systemd units, Helm charts, CI variables, and application server configs.

| Option/component | Status/recommendation |
|---|---|
| `-t`, `-tm`, `-Xfuture`, `-checksource`, `-cs`, `-noasyncgc` | Removed in JDK 24; strip from launcher scripts if any remain |
| `-verbosegc`, `-noclassgc`, `-verify`, `-verifyremote`, `-ss`, `-ms`, `-mx` | Legacy options deprecated for removal; use Unified Logging and current options like `-Xss`, `-Xms`, `-Xmx` where appropriate |
| `-Xmaxjitcodesize` | Deprecated for removal; use `-XX:ReservedCodeCacheSize` |
| `-XX:+AggressiveHeap` | Deprecated for removal; configure specific GC, heap, and TLAB based on workload |
| `-XX:MaxRAM` | Deprecated for removal; default value removed. Prefer `-Xms`/`-Xmx` if heap control is needed |
| `AlwaysActAsServerClassMachine`, `NeverActAsServerClassMachine` | Deprecated for removal; select collector explicitly if required by the application |
| `-XX:+TraceClassLoading`, `-XX:+TraceClassUnloading`, `-XX:+TraceExceptions` | Obsolete; use `-Xlog:class+load=info`, `-Xlog:class+unload=info`, `-Xlog:exceptions=info` |

Example replacing legacy tracing flags with Unified Logging:

```bash
java \
  -Xlog:class+load=info,class+unload=info,exceptions=info \
  -jar application.jar
```

Do not keep a JVM flag solely because it once made an app faster in an old benchmark. A deprecated flag may no longer have an equivalent effect or may be removed in the next release. Verify its original purpose, replace it with a specific option, and re-benchmark.

The three flags `TraceClassLoading`, `TraceClassUnloading`, and `TraceExceptions` have been obsolete since earlier JDKs, not newly in JDK 26; they still need removal if legacy scripts use them.

## 7. HTTP and network behavioral changes to test

### HTTP Client supports HTTP/3 but does not select it by default

JDK 26 adds HTTP/3 to `java.net.http.HttpClient` via JEP 517. HTTP/3 runs over QUIC/UDP, whereas HTTP/1.1 and HTTP/2 use TCP. HTTP/3 is not the default; applications must set `HttpClient.Version.HTTP_3` as the preferred version on the client or request.

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_3)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api"))
        .version(HttpClient.Version.HTTP_3)
        .GET()
        .build();
```

When upgrading:

- Verify firewalls, network policies, load balancers, and egress permit QUIC/UDP.
- Verify the server advertises and supports HTTP/3.
- Only `https` URIs can use HTTP/3 in the JDK implementation.
- The built-in implementation does not use HTTP/3 when requests go through a proxy.
- HTTP/3 can fall back to HTTP/2 or HTTP/1.1 depending on configuration and connectivity; forcing HTTP/3-only when unsupported can raise `UnsupportedProtocolVersionException`.
- Custom `SSLContext`/`SSLParameters` may be incompatible with HTTP/3; test the exact TLS configuration being deployed.

Do not assume calling `.version(HTTP_3)` means requests always run over HTTP/3. Log the negotiated protocol and measure fallback in a production-like environment.

### Request timeout now covers the response body

`HttpRequest.Builder.timeout()` previously applied only until response headers were received. In JDK 26, the timeout covers consumption of the response body as well. An existing client using a short timeout for streaming requests or large bodies may start timing out while reading the body even after headers arrive.

Test the following cases:

- Large downloads or long-lived streaming bodies.
- Response bodies read slowly by consumers.
- `BodyHandlers.ofInputStream()` or publishers/subscribers with independent reading lifecycles.
- Timeouts set lower than the actual completion time of the response.

Design timeouts around end-to-end request SLAs, and properly close/cancel bodies to release connections and resources.

### Other HTTP changes

| Change | Compatibility risk | Tests to run |
|---|---|---|
| Bodyless HTTP/1.1 requests with methods other than POST/PUT no longer automatically send `Content-Length: 0` | Legacy servers/proxies may rely on this header | Inspect actual requests and server contracts; allow restricted headers only with specific justification |
| `HttpCookie` prefers `Max-Age` over `Expires` when both are present | Cookie lifetime may differ from what old code inferred | Test sessions, expiration, and cookies from integrated domains |
| `CookieStore.getURIs()` and `get(URI)` return immutable lists in the JDK implementation | Code directly mutating the returned list throws `UnsupportedOperationException` | Copy to a mutable list if modification is required |
| `BodyPublishers.ofFile()` consistently uses `FileNotFoundException` when a path does not exist or is not on the default filesystem | Catching `NoSuchFileException` specifically may no longer match | Test exception handling for custom file providers and filesystems |
| `HttpClient` now uses named groups and signature schemes configured in `SSLParameters` during TLS handshakes | Previously ignored TLS configs now take effect, altering negotiation | Test handshakes against real servers and certificates |

### HTTP Server: HttpExchange attributes are no longer shared by default

In the `jdk.httpserver` HTTP server implementation, prior to JDK 26 the `HttpExchange` attribute map was shared with `HttpContext`. Starting in JDK 26, each exchange has its own map by default. Code calling `exchange.setAttribute()` to share state across requests will no longer work as before.

Distinguish between:

- Shared context data: set using `HttpContext.setAttribute()`.
- Per-request data: set using `HttpExchange.setAttribute()`.

You can temporarily restore the old behavior via the `jdk.httpserver.attributes` system property, but you should fix the code to use explicit data scopes.

## 8. JMX, JDBC, and library APIs with behavioral changes

### JMXServiceURL requires an explicit protocol

`JMXServiceURL` no longer defaults to the `jmxmp` protocol when constructed from separate parameters without specifying a protocol. The constructor may throw `MalformedURLException` if the protocol is missing. Find all places constructing JMX URLs and declare the configured protocol explicitly, such as `service:jmx:rmi:///jndi/rmi://host:port/jmxrmi` if the system uses RMI/JMX.

Do not rely on the legacy `jmxmp` default. Check agents, monitoring systems, JConsole/JMX clients, and administration scripts.

### JDBC 4.5 and drivers

JDK 26 adds JDBC 4.5 changes, including `DECFLOAT` and `JSON` SQL types, `AutoCloseable` support on `Array`, `Blob`, `Clob`, `Nclob`, and `SQLXML`, and new default methods on `Connection` for quoted identifiers.

Some JDBC drivers may be affected if internal implementations declare methods matching new default methods with private/protected visibility, or if multiple interfaces provide conflicting default implementations. You should:

- Update drivers to versions supporting the target JDK/JDBC level.
- Test connections, statements, metadata, transactions, LOBs, and SQLXML.
- Test custom `Connection` implementations or JDBC wrappers/proxies.
- Verify behavior of `enquoteIdentifier()` and `isSimpleIdentifier()` with SQL reserved words.

Avoid reimplementing full JDBC interfaces manually when an official driver and maintained wrapper can be used.

### Other API changes

- `java.nio.ByteOrder` was converted to an enum; `BIG_ENDIAN`, `LITTLE_ENDIAN`, and `nativeOrder()` remain standard usage. If reflection or frameworks inspect class metadata of `ByteOrder`, retest them.
- `AnnotatedType` methods such as `isAnnotationPresent`, `getAnnotation`, and `getDeclaredAnnotation` throw `NullPointerException` when passed null, matching the `AnnotatedElement` contract; old code expecting `false`/`null` must be updated.
- `AttributeList`, `RoleList`, and `RoleUnresolvedList` no longer accept incorrectly typed objects and defer checking until `asList()`; errors may surface earlier.
- `MBeanServer.registerMBean(null, ...)` now throws `RuntimeOperationsException` instead of `NullPointerException`.
- Native code must not assume `jmethodID` is a pointer to an internal JVM `Method` struct. JDK 26 changes its representation; treat `jmethodID` as an opaque identifier per the JNI contract.

## 9. Locale, number formatting, charset, and time zone

### CLDR and locale data

JDK 26 updates locale data to CLDR 48. Changes can affect date/time formatting, numbers, grouping separators, time zone names, first day of week, and locale names. `DecimalFormat` also switched to an algorithm based on `Double.toString(double)`; certain rare values may yield different formatted strings than in previous JDKs.

If the application:

- Compares formatted date/time/number strings in tests.
- Writes formatted numeric data to files or databases.
- Generates reports, invoices, CSVs, or content sent to external systems.
- Uses the machine's default locale instead of an explicit locale.

then run snapshot and integration tests using the actually supported locales. Do not use formatted strings for machine-to-machine data exchange when typed fields and explicit wire formats are possible.

JDK 26 provides a temporary property `-Djdk.compat.DecimalFormat=true` to re-enable the legacy algorithm during transitional releases. Use it only to isolate regressions and plan fixes; it should not be treated as a permanent compatibility setting.

### Legacy locale providers and default charset

If upgrading from a very old JDK:

- The `JRE`/`COMPAT` locale providers were removed in JDK 23. If `java.locale.providers` still references them, migrate to CLDR or an application-provided SPI provider.
- Java's default charset has been UTF-8 since JDK 18. If code reads/writes files without specifying a charset and previously relied on Windows/Linux default encodings, data may change. Use `StandardCharsets.UTF_8` or the protocol-defined charset.

### Time zone data depends on update builds

JDK 26 GA ships with IANA time zone data 2025b; subsequent updates may carry newer data. Therefore, do not check only major version `26`; record the vendor, update build, and time zone data of the actual runtime. Test DST transitions, historical timezone changes, and local-time deadlines.

## 10. Security, TLS, keystores, and cryptographic providers

### Cryptographic algorithms

In JDK 26, certain legacy implementation requirements such as DESede and `RSA/ECB/PKCS1Padding` were removed from the list of algorithms Java SE requires every implementation to support. This **does not mean every provider deleted these algorithms**, but applications can no longer rely on a guarantee that they exist in every JDK/provider.

PBES2 algorithms using AES and HMAC were newly added to the required support list. If your application uses DESede, RSA PKCS#1 v1.5 encryption padding, or a specific provider:

- Identify where the algorithm is used: encryption, keystore, signature, or interoperability.
- Verify the actual provider via `Cipher.getInstance(...)`, `SecretKeyFactory.getInstance(...)`, and real test data.
- Plan migration to modern algorithms supported by protocols and peers.
- Do not change algorithms on existing encrypted data without a re-encryption/migration strategy.

JDK 26 adds the `jdk.crypto.disabledAlgorithms` security property to restrict certain JCA/JCE services at the `Cipher`, `KeyStore`, `MessageDigest`, and `Signature` layers. Initially no algorithms are disabled by default via this property; defaults may change in later releases. Check both custom `java.security` files and the system property of the same name.

### Certificates and truststores

JDK 26 removes four decommissioned AffirmTrust root certificates from `cacerts`. Release notes also describe a distrust policy for TLS server certificates issued after 17-03-2026 chaining to Chunghwa root certificates. If systems connect to servers whose certificate chains depend on these roots, handshakes may fail.

Before moving to production:

- Inspect certificate chains of databases, LDAP, message brokers, API gateways, artifact repositories, and remote services.
- Verify SAN/hostname, expiration, issuer, intermediates, and trust anchors.
- Update server certificates or truststores per security policy; do not re-add distrusted roots arbitrarily.
- Use `keytool -printcert -sslserver host:port` or inspect configured keystores/truststores to verify chains.

### JKS/JCEKS and PKCS12

JDK 26 emits warnings when using JKS/JCEKS keystores because they use legacy algorithms and are targeted for future removal. Plan migration to PKCS12:

```bash
keytool -importkeystore \
  -srckeystore legacy.jks \
  -srcstoretype JKS \
  -destkeystore application.p12 \
  -deststoretype PKCS12
```

After conversion, verify aliases, private keys, certificate chains, key passwords, store passwords, and that the application can actually read the new keystore. Do not delete the original until backup/restore and rollout procedures are verified.

### Third-party JCE providers and TLS

Oracle JDK no longer accepts third-party cryptographic provider JARs signed with certificates from the legacy Sun Microsystems JCE Code Signing Root CA. Providers may throw `SecurityException: JCE cannot authenticate the provider`. Verify signatures with `jarsigner -verify -verbose -certs provider.jar` and update to a provider JAR signed by a currently trusted certificate chain. Check this behavior per JDK vendor; do not assume every distribution behaves identically to Oracle JDK.

The `SunX509` KeyManager now enforces algorithm constraints and certificate checks similar to `PKIX`, including peer signature algorithm checks and `jdk.tls.disabledAlgorithms`/`jdk.certpath.disabledAlgorithms`. Local certificate selection may differ from before. Do not rely on legacy behavior that skipped certificate checks.

For RMI over TLS, endpoint identification is enabled by default when using `SslRMIClientSocketFactory`. Server certificates require SANs matching the hostname; connections that previously worked by skipping hostname verification may fail. Fix the certificate/hostname before considering properties that disable endpoint identification.

JDK 26 also improves password handling in `keytool`/`jarsigner` when stdout is redirected. Verify automation does not rely on legacy password echoing or prompts.

### Security Manager and JNDI from earlier releases

If upgrading from JDK 17 or earlier, check systems using Security Manager, policy files, or JNDI remote code downloading. Security Manager was permanently disabled in JDK 24; JNDI remote code downloading was also permanently disabled. Do not attempt to re-enable legacy mechanisms with flags; redesign isolation and access control at the process/container/OS layer.

## 11. Reflection and final fields: warnings to address before future upgrades

JDK 26 begins emitting warnings when code uses deep reflection to mutate non-static `final` fields after an object has been constructed. This prepares for a future release where unauthorized mutations will be denied by default.

Example of what a library might do:

```java
Field field = SomeConfig.class.getDeclaredField("value");
field.setAccessible(true);
field.set(config, "replacement");
```

On JDK 26, the first mutation from a module emits a warning identifying the field and caller. Adding `--add-opens` alone is insufficient to permit final-field mutation; this capability is controlled separately.

To locate warning-producing dependencies:

```bash
java --illegal-final-field-mutation=debug \
  -jar application.jar
```

Or test strict mode in test/CI:

```bash
java --illegal-final-field-mutation=deny \
  -jar application.jar
```

`deny` causes `Field::set` to throw `IllegalAccessException` for unauthorized mutations, helping detect libraries early that will break in future JDKs. If an essential library cannot yet be replaced, `--enable-final-field-mutation=ALL-UNNAMED` or a module list can grant specific permission when the package is already open; treat this as a temporary exception with an owner and removal deadline.

Prefer updating frameworks/serializers/DI/mock libraries so they do not mutate final fields. For objects designed within your application, use constructors, factories, or builders to establish state before publishing the object.

## 12. JVM defaults and performance when upgrading to JDK 26

### Smaller default initial heap

JDK 26 removes the previous default value of `InitialRAMPercentage`. Unless `-Xms` or `-XX:InitialHeapSize` is specified, the JVM initializes the heap at its minimum (`MinHeapSize`) rather than defaulting to roughly 1/64 of physical RAM. This speeds startup on large-RAM machines, though the heap may grow gradually during early execution.

If workloads are startup-sensitive or require a large initial heap to avoid resizing, measure cold start and set `-Xms` explicitly instead of relying on the old default. For containers, check actual memory limits and cgroup behavior.

### G1 and `GCTimeRatio`

G1 throughput is improved via JEP 522 by reducing synchronization between application threads and GC refinement threads. The JDK 26 Tuning Guide describes `-XX:GCTimeRatio=24` for G1, corresponding to a target of roughly 4% of total time spent in GC per `1 / (1 + GCTimeRatio)`. This is a heuristic target used in heap sizing, not a hard CPU cap or a guarantee that every workload spends only 4% of time in GC.

When comparing an old JDK to JDK 26, record the collector and actual flag values. Run both measurements with the new defaults and controlled measurements with identical heap/GC settings if you need to separate code impact from ergonomic changes.

### Legacy heap flags

`AggressiveHeap` and `MaxRAM` are deprecated for removal; the default for `MaxRAM` has also been removed. If you need to control memory footprint, use `-Xms`/`-Xmx` and explicit container limits. Do not rely on `AggressiveHeap` to produce an unexplainable benchmark configuration.

### AOT object caching and virtual threads

JEP 516 enables AOT object caches to work with any garbage collector, including ZGC, by loading objects from a GC-agnostic format. If the application uses an AOT cache, record which build created the cache, which runtime loads it, and measure startup/warm-up with equivalent cache states.

JDK 26 also changes virtual thread behavior when waiting for another thread to finish class initialization: in most cases, the virtual thread is unmounted from its carrier while waiting. This can reduce pinning and avoid certain carrier exhaustion scenarios. Retest applications using virtual threads, static initializers with blocking I/O, concurrent class loading, and thread dumps.

## 13. Distinguishing final, preview, and incubator features

Not every new feature in JDK 26 is a stable API. Release notes classify key features as follows:

| Feature | Status in JDK 26 | Deployment implication |
|---|---|---|
| HTTP/3 in `HttpClient` — JEP 517 | Final | Use standard API; HTTP/3 must still be requested and may fall back based on connectivity |
| G1 reduced synchronization — JEP 522 | Final | Runtime improvement, no preview flag needed |
| AOT object caching with any GC — JEP 516 | Final | Test startup/cache with the deployed GC |
| Primitive types in patterns, `instanceof`, `switch` — JEP 530 | Fourth Preview | Compile and run with `--enable-preview`; syntax/API may still change |
| Lazy Constants — JEP 526 | Second Preview | Preview API; do not treat as a stable contract for long-term libraries |
| Structured Concurrency — JEP 525 | Sixth Preview | Preview API; expect changes across preview JDKs |
| PEM encodings — JEP 524 | Second Preview | Preview API; do not depend on preview APIs for long-term security formats without accepting risk |
| Vector API — JEP 529 | Eleventh Incubator | Incubator module `jdk.incubator.vector`; API may change and requires module flag |

### Enabling preview intentionally

If you genuinely need to trial a Java 26 preview feature:

```bash
javac --enable-preview --release 26 -d out @sources.txt
java --enable-preview -cp out example.Main
```

Compiler and runtime must use the matching preview release. Preview features are not final APIs; source code may need changes when moving to another JDK.

### Using incubator modules

The Vector API is an incubator module and must be added to the module graph:

```bash
javac --release 26 --add-modules jdk.incubator.vector \
  -d out @sources.txt

java --add-modules jdk.incubator.vector \
  -cp out example.VectorApplication
```

For modular applications, declare `requires jdk.incubator.vector;` in `module-info.java`. Incubator modules are not preview language features; do not enable `--enable-preview` just for using the Vector API. However, incubator APIs can still change or be replaced.

Do not expose preview/incubator types in the public API of shared libraries without a clear versioning and upgrade policy. If merely evaluating features, isolate experimental code from production-critical components.

## 14. Recommended upgrade workflow

### Phase A — Preparation and analysis

1. Lock down source JDK, target JDK vendor, update/build, OS, architecture, and container image.
2. Gather release notes for all intermediate releases.
3. Inventory JVM flags, environment variables, build tools, frameworks, JDBC drivers, security providers, agents, JNI, and native libraries.
4. Run `jdeprscan` and `jdeps`; classify every finding by mandatory remediation severity.
5. Check for removed APIs, final-field mutations, internal APIs, legacy TLS/keystores, and preview/incubator features.
6. Build a regression test list with owners for every risk.

### Phase B — Trial run before recompilation

Oracle recommends running the existing application on the new JDK before recompiling, then updating third-party libraries, compiling, and running `jdeps` iteratively. This separates runtime failures in old binaries from new source/compiler errors.

Run the old artifact on JDK 26 in a test environment, collecting stdout/stderr, JVM warnings, startup flags, JFR, and test results. If the JVM fails to start, check removed options or GC flags. If the app starts, compare behavior against the old baseline.

### Phase C — Updating dependencies and build

- Update frameworks, Maven/Gradle wrappers, compiler plugins, annotation processors, JDBC drivers, JMX clients, security providers, and agents to versions supporting JDK 26.
- Declare annotation processors explicitly. Since JDK 23, `javac` no longer automatically runs processors discovered on the classpath by default.
- Use `--release` to specify the API/source/bytecode target.
- Do not enable preview/incubator in production builds unless an architectural decision and upgrade plan exist.
- Verify dependency trees, licenses, checksums, and artifact sources.

### Phase D — Risk-matrix testing

| Area | Minimum testing |
|---|---|
| Startup/operations | Startup, readiness, shutdown, container memory, JVM flags, liveness probe |
| API/business | Unit, integration, contract, serialization, and database migrations |
| HTTP/network | HTTP/1.1, HTTP/2, HTTP/3 if enabled, timeouts, proxies, streaming, cookies, TLS |
| Security | Truststore, certificate chains, TLS hostnames, crypto providers, keystores, JAR signatures |
| JMX/monitoring | JMX URL, authentication, remote monitoring, APM agents, JFR |
| JDBC | Driver compatibility, transactions, LOBs, SQL types, pooling, and failover |
| Locale/time | Locale formats, decimals, currency, charsets, DST, and time zones |
| Concurrency | Virtual threads, cancellation, locks, class initialization, and thread dumps |
| Performance | Cold start, warm-up, throughput, p95/p99, CPU, RSS, allocation, and GC |

### Phase E — Canary and rollback

Deploy to a subset of traffic or a small group of instances first. Compare error rates, latency percentiles, CPU, heap, GC, TLS failures, database pools, queue depths, and startup. Retain old artifacts/runtimes and configurations for rollback. Do not delete old truststores, keystores, or JDKs until a sufficient observation window has passed and integration flows are verified.

Define rollback thresholds before rollout, such as error rates exceeding SLO, p99 exceeding thresholds, startup/readiness failures, or unstable TLS/database connections. Rollback must restore the matching JDK, JVM flags, container image, and configuration; swapping only the binary while keeping new JVM flags may fail to restore the prior state.

## 15. Pre-production checklist

- [ ] Identified exact source JDK, target vendor/build, and intermediate JDKs to review.
- [ ] Read JDK 26 Migration Guide, Release Notes, and vendor release notes.
- [ ] Scanned deprecated APIs with `jdeprscan`.
- [ ] Scanned JDK internal APIs with `jdeps` and checked reflection/JNI/native code.
- [ ] Checked for Applet, `Thread.stop`, legacy multicast TTL, `jrunscript`, `jdk.jsobject`, SDP, and JMX XML interchange.
- [ ] Found removed/deprecated JVM options in scripts, containers, and service managers.
- [ ] Audited final-field mutation using warning/debug and tested `deny` in CI/tests.
- [ ] Updated frameworks, build tools, annotation processors, drivers, agents, and providers.
- [ ] Verified TLS, truststores, keystores, certificate chains, and algorithm support.
- [ ] Verified locales, decimals, charsets, time zones, and formatted data.
- [ ] Verified HTTP timeout/body, HTTP/3, proxies, cookies, and `HttpContext` attributes if used.
- [ ] Verified `JMXServiceURL`, JDBC 4.5, and native/JVMTI integration if used.
- [ ] Classified preview/incubator features and ensured they are not enabled accidentally in production.
- [ ] Ran regression, load, soak, and canary tests in a production-like environment.
- [ ] Documented baseline, rollback thresholds, owners, and steps to restore the old runtime.

## 16. Common compatibility evaluation mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Reading only JDK 26 release notes when upgrading from JDK 17 | Misses changes from JDK 18–25 | Read every intermediate release or the full migration guide |
| Running only compilation | Misses binary linkage, TLS, locale, or behavioral regressions | Run the old artifact on the new runtime and test end-to-end |
| Treating deprecated for removal as already removed | Wrong remediation planning or misjudging runnability | Distinguish removed, deprecated for removal, and proposed for removal |
| Thinking `jdeps` catches all reflection | Misses dynamic access and native code | Combine static analysis, runtime warnings, JFR, and tests |
| Adding `--add-opens` for every reflection error | Masks encapsulation issues and final-field mutations | Open specific packages/modules as needed, update libraries, and fix final fields separately |
| Using `--enable-preview` to enable Vector API | Confuses incubator modules with preview language features | Use `--add-modules jdk.incubator.vector` |
| Assuming HTTP/3 is default in JDK 26 | Expecting a protocol that was not negotiated | Select `HTTP_3` intentionally and verify actual protocol |
| Keeping legacy JKS/JCEKS and old certificates untested | Warnings or TLS/provider failures | Migrate to PKCS12, update trust chains, and check providers |
| Keeping legacy `-XX:+AggressiveHeap` or `MaxRAM` | JVM warnings, unclear tuning, or errors in future releases | Use explicit `-Xms`/`-Xmx` and collector settings |
| Ignoring final-field mutation warnings | Libraries may break when a future JDK defaults to deny | Find callers, update dependencies, or remove mutations |
| Testing only on developer laptops | Misses container quotas, OS, providers, and production certs | Test on production-like images, quotas, and networks |

## 17. Practice exercise

A service currently runs on JDK 17 using Spring, Hibernate, a JDBC driver, JMX monitoring, HTTP Client, a JKS keystore, and a reflection-based serialization library. The team plans to upgrade to JDK 26 in the next deployment cycle.

**Tasks:**

1. Inventory the runtime, build tools, dependencies, JVM flags, agents, and native integrations.
2. List the release notes to review from JDK 18 through JDK 26.
3. Run `jdeprscan --release 26` and `jdeps --jdk-internals` on the artifact and dependencies.
4. Check code for removed APIs such as Applet or `Thread.stop`, and distinguish APIs merely deprecated for removal.
5. Run the existing application on JDK 26, recording warnings, TLS failures, locale output, and JVM flag errors.
6. Enable `--illegal-final-field-mutation=debug`, identify the library mutating `final` fields, and test `deny` in CI.
7. Migrate the keystore to PKCS12 and inspect trust chains and JCE providers.
8. Write tests for HTTP request timeouts with long response bodies, `HttpContext` attributes, and `JMXServiceURL`.
9. Compare cold start/heap sizing and steady-state performance against the old JDK's G1 configuration.
10. Draft a canary rollout, rollback thresholds, and a JDK 17 restoration plan.

**Expected outcomes:**

- A compatibility risk list categorized by source, binary, behavioral, operational, and security.
- No confusion between removed APIs and APIs deprecated/proposed for removal.
- Dependencies, JVM flags, and security configuration verified on the exact target vendor/build.
- Regression tests covering HTTP/JDBC/JMX/locale changes.
- Preview/incubator usage explicitly documented and excluded from unintended production dependencies.
- Baseline and rollout/rollback procedures executable by the operations team.

## References

- [Oracle JDK Migration Guide — Release 26](https://docs.oracle.com/en/java/javase/26/migrate/index.html): migration workflow, significant changes, security updates, removed APIs, and removed tools.
- [Preparing for Migration — JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html): running applications before recompilation, updating libraries, using `--release`, and `jdeps` analysis.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): source/binary/behavioral compatibility, preview/incubator, removed/deprecated features, and behavioral changes.
- [Removed APIs — JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html): removed APIs and APIs proposed for removal in later releases.
- [Removed Tools and Components — JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/removed-tools-components.html): removed/deprecated tools, modules, JVM options, certificates, and features.
- [Security Updates — JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/security-updates.html): crypto, provider, certificate, HPKE, and TLS changes.
- [Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html): warnings, `--illegal-final-field-mutation`, `--enable-final-field-mutation`, and finding mutating libraries.
- [The `jdeprscan` Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeprscan.html): scanning deprecated Java SE APIs.
- [The `jdeps` Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html): analyzing dependencies and JDK internal APIs.
- [HttpClient — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP/1.1, HTTP/2, HTTP/3, and protocol selection.
- [HotSpot Virtual Machine Garbage Collection Tuning Guide — JDK 26](https://docs.oracle.com/en/java/javase/26/gctuning/hotspot-virtual-machine-garbage-collection-tuning-guide.html): G1 ergonomics and `GCTimeRatio`.
