# Reviewing Preview Contracts Before Moving from Java 26 to 27

## Objectives

After this lesson, you will be able to:

- Distinguish stable APIs, preview APIs, and incubator modules during a JDK upgrade.
- Inventory preview features used in Java 26 and compare them against Java 27.
- Identify source, binary, and runtime behavioral changes across preview APIs.
- Compile and run preview code on the exact matching JDK release.
- Understand why class files depending on Java 26 previews cannot run on Java 27.
- Organize separate builds, tests, and releases for preview code.
- Check JVM default changes in Java 27 beyond preview features.
- Decide which features to keep experimenting with, replace, or remove before upgrading.

## 1. Why re-verify preview contracts?

A preview feature is provided for developers to try out and give feedback. It is specified and implemented in a specific JDK, yet has not become a permanent Java SE contract. In the next release, the feature may:

- Remain unchanged and undergo another preview round.
- Change class names, method signatures, generic types, exceptions, or semantics.
- Be finalized into a stable API.
- Be withdrawn or removed.

Therefore, upgrading from JDK 26 to JDK 27 is not merely bumping a version in the build file. You must recompile and inspect every place depending on preview or incubator APIs. Code that compiles on JDK 26 may fail to compile on JDK 27 even when the feature keeps the same name and remains in preview.

Java 27 reached GA on 15-09-2026. As of 27-11-2026, Oracle released update JDK 27.0.1.1 on 17-11-2026. When testing or deploying, use the latest vendor-supported update and check the security baseline; do not treat the initial GA build as a long-term default. Java 25 remains the latest LTS release at this time, whereas Java 27 is a feature release. Factor in the support lifecycle when selecting a production version.

## 2. Map of preview and incubator features from Java 26 to 27

| Topic | Java 26 | Java 27 | Status in Java 27 |
|---|---|---|---|
| Primitive types in patterns, `instanceof`, `switch` | JEP 530, 4th preview | JEP 532, 5th preview | Preview language feature |
| Lazy Constants | JEP 526, 2nd preview | JEP 531, 3rd preview | Preview API |
| Structured Concurrency | JEP 525, 6th preview | JEP 533, 7th preview | Preview API |
| PEM Encodings | JEP 524, 2nd preview | JEP 538, 3rd preview | Preview API |
| Vector API | JEP 529, 11th incubator | JEP 537, 12th incubator | Incubator module |

Java 27 includes the single preview language feature and three preview API groups listed above. The Vector API remains an incubator. None of these features became a stable API merely by undergoing multiple preview rounds.

You can check the official preview API list for the release in the Java SE 27 API Specification and cross-check each feature's JEP. Do not infer status from package names or from the fact that code ran on an earlier release.

## 3. How do preview features differ from incubator modules?

A **preview feature** is a Java language, JVM, or API feature delivered in a release that is not yet permanent. Examples include `LazyConstant`, `StructuredTaskScope`, and the PEM API. To use a preview feature, preview mode must be enabled at both compile time and runtime on the exact matching release.

An **incubator module** is an experimental module delivered outside the standard stable API set. The Vector API lives in module `jdk.incubator.vector`. Applications must request this module at compile time and runtime. Incubator APIs can also change or be dropped in subsequent releases.

Do not confuse the two mechanisms:

- Preview: use `--enable-preview`.
- Incubator: use `--add-modules` with the module name.
- An application may need both if it uses both preview APIs and an incubator module.

Do not use `--enable-preview` as a way to enable incubator modules. Likewise, do not pass `--add-modules` to enable preview APIs.

## 4. Version constraints on preview class files

Java class files carry a `major.minor` version pair. Java 26 uses major version 70; Java 27 uses major version 71. When a class file depends on a release's preview features, its minor version is 65535.

| Release | Class file major | Preview class file |
|---|---:|---|
| Java 26 | 70 | 70.65535 |
| Java 27 | 71 | 71.65535 |

A Java 27 JVM is not permitted to load a `70.65535` class file that depends on Java 26 previews, even with `--enable-preview` enabled. Preview class files are bound to the release that defined the feature because later versions may alter or remove it.

Non-preview class files compiled with an appropriate target typically have minor version 0 and can run on newer JDKs if they do not depend on removed APIs. This does not make preview classes cross-release compatible.

You can inspect a class file's version:

~~~bash
javap -verbose -classpath out com.example.Main
~~~

Look for the `major version` and `minor version` lines in the output. When using Java 27 previews, the class file shows `major version: 71` and `minor version: 65535`.

## 5. Compiling and running preview code on the exact release

To use Java 27 preview features, invoke the JDK 27 compiler with `--enable-preview` and `--release 27`:

~~~bash
javac --enable-preview --release 27 -Xlint:preview -d out src/com/example/Main.java
java --enable-preview -cp out com.example.Main
~~~

Do not pass `--enable-preview --release 26` to the JDK 27 compiler to try generating Java 26 preview class files. A compiler only enables previews for its own current release. If you must maintain a Java 26 preview artifact for JDK 26, use a JDK 26 toolchain and separate pipeline.

For Java 26, the corresponding commands are:

~~~bash
javac --enable-preview --release 26 -Xlint:preview -d out26 src/com/example/Main.java
java --enable-preview -cp out26 com.example.Main
~~~

When moving to 27, recompile sources with JDK 27, resolve errors caused by API changes, and run tests on JDK 27. Never copy Java 26 preview class files into a Java 27 runtime image.

For multi-module applications or build tools, ensure compiler tasks, test JVMs, integration tests, migration runners, and runtime containers all receive the right options. Adding flags only to the compile task while forgetting tests/runtime causes failures at execution time.

## 6. Primitive patterns: fourth preview to fifth preview

Java 26 uses JEP 530; Java 27 uses JEP 532. Both remain a preview language feature. The Java 27 JLS notes no normative changes to the language definition in the fifth preview compared to the Java 26 preview. Nevertheless, code must still be recompiled with JDK 27 because Java 26 preview class files cannot be used directly.

This feature extends pattern matching to work with primitive types across pattern contexts, `instanceof`, and `switch`. A core part of the design is exact numeric conversion: a check matches only when the conversion loses no information and throws no exception.

Illustrative pattern example:

~~~java
static String describe(Object value) {
    return switch (value) {
        case int number -> "int: " + number;
        case long number -> "long: " + number;
        default -> "other";
    };
}
~~~

This is JDK 27 preview syntax; do not use it in sources compiled with JDK 25 or any release lacking the feature.

**Lifecycle risk to note:** on 09-11-2026, the Amber specification group announced the discontinuation of Primitive Types in Patterns and its removal from JDK 28. JDK 27 still includes JEP 532 fifth preview, but it is expected to be the final release carrying this feature. Do not build long-term code or public library APIs on primitive patterns; if experimenting with it, isolate the code so it can be replaced.

## 7. Lazy Constants: changed API and error behavior

JDK 26 uses JEP 526, second preview; JDK 27 uses JEP 531, third preview. This is an important change to audit closely because both API signatures and runtime semantics changed.

### Methods present in Java 26 but removed in Java 27

In JDK 26, `LazyConstant` offered:

- `isInitialized()`: checks whether the constant has been initialized.
- `orElse(other)`: reads the value if initialized, otherwise returns the fallback without triggering initialization.

These two methods are no longer in the JDK 27 `LazyConstant` API. Sources calling them will fail to compile when moving to JDK 27. Do not mechanically replace them with `get()` because `get()` triggers computation.

If the application needs to observe initialization state, revisit the design intent. Lazy constant state should not act as a mutable business flag. If public state tracking is required, model it with an explicit application type instead of relying on removed preview methods.

### Semantics when the computing function fails

In Java 26, if the computing function threw an exception, the exception propagated to the caller and the constant remained uninitialized; a subsequent `get()` call could retry computation.

In Java 27, if the computing function throws an unchecked exception or returns `null`, `LazyConstant` transitions into a failed state. The first access receives `NoSuchElementException` wrapping the cause; subsequent `get()` calls continue throwing `NoSuchElementException` without re-invoking the computing function. Recursive access also transitions into a failed state, with `IllegalStateException` as the cause.

This is a critical behavioral change. If a supplier depends on a transiently failing service, Java 26 code might retry on the next `get()`, whereas Java 27 pins the constant in a failed state. Do not use `LazyConstant` for operations requiring automatic retries. If retries are needed, place retry logic inside the supplier before completion or use an explicit stateful retry abstraction.

Example:

~~~java
static final LazyConstant<Settings> SETTINGS =
    LazyConstant.of(Settings::load);

Settings settings = SETTINGS.get();
~~~

The supplier should yield a stable result, initialize once, and enforce an appropriate error policy. `LazyConstant` offers no timeout or cancellation; if the supplier blocks indefinitely, other threads waiting on the same constant may block too.

### Set.ofLazy added in Java 27

Java 26 already had `List.ofLazy` and `Map.ofLazy`. Java 27 adds `Set.ofLazy(Set, Predicate)`, creating an unmodifiable set whose membership is computed on demand. `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy` all require the preview flag.

These lazy collections may retain the computing function as long as uncomputed elements remain. Operations such as `contains`, `get`, `values`, `entrySet`, `equals`, `hashCode`, or `toString` can trigger computation depending on the collection type. Do not assume a simple debug/logging call avoids triggering the supplier.

## 8. Structured Concurrency: generic and exception contract changes

JDK 26 uses JEP 525, sixth preview; JDK 27 uses JEP 533, seventh preview. The API changed significantly in its generic parameters and how `join()` represents failures.

| Component | Java 26 | Java 27 |
|---|---|---|
| `StructuredTaskScope` | `StructuredTaskScope<T,R>` | `StructuredTaskScope<T,R,R_X extends Throwable>` |
| `Joiner` | `Joiner<T,R>` | `Joiner<T,R,R_X extends Throwable>` |
| Default exception on subtask failure | `StructuredTaskScope.FailedException` | `ExecutionException` |
| Timeout method in `Joiner` | `onTimeout()` | `timeout()` |
| Timeout cause exception | `TimeoutException` | `CancelledByTimeoutException` |

In Java 27, the third generic parameter describes the exception type `join()` may throw. When implementing a custom `Joiner`, update type parameters, method signatures, and error policies. Do not merely swap imports from `FailedException` to `ExecutionException`; verify the `R_X` type and what exceptions the `Joiner` actually throws.

Default handling example in Java 27:

~~~java
try (var scope = StructuredTaskScope.open()) {
    var first = scope.fork(() -> fetchFirst());
    var second = scope.fork(() -> fetchSecond());

    scope.join();

    return combine(first.get(), second.get());
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    // Map business error based on cause.
}
~~~

With timeouts, Java 27 can throw `ExecutionException` with `CancelledByTimeoutException` as its cause. Custom `Joiner`s can choose different result and exception types; do not assume every `join()` throws only `ExecutionException`.

In Java 26, code commonly caught `StructuredTaskScope.FailedException` and `Joiner` defined `onTimeout()`. When upgrading to Java 27, update catch blocks, generic declarations, and `Joiner` implementations. Test subtask success, single subtask failure, multiple subtask failures, timeouts, cancellation, and thread interruption.

Subtasks must respond to interrupts so `close()` can complete promptly. Structured concurrency cannot guarantee fast shutdown if inner code blocks on an uninterruptible operation.

## 9. PEM API: renaming DEREncodable to BinaryEncodable

JDK 26 uses JEP 524, second preview; JDK 27 uses JEP 538, third preview. The API was broadened and renamed to reflect that objects can provide binary forms, not strictly DER.

Source changes to audit:

| Java 26 | Java 27 |
|---|---|
| `DEREncodable` | `BinaryEncodable` |
| `PEM` is a record | `PEM` is a `final class` |
| `PEM.content()` returns `String` | `PEM.content()` returns Base64 `byte[]` |
| `PEMDecoder.withFactory(provider)` | `PEMDecoder.withFactoriesOf(provider)` |
| `PEMDecoder` returns `DEREncodable` | `PEMDecoder` returns `BinaryEncodable` |
| `leadingData` could be mutated via the original array | `PEM` class protects arrays with defensive copies |

Because `PEM` is no longer a record, code using record patterns, record components, or assuming record `equals`/`hashCode` semantics must be rewritten. The `content()` method changed its return type from `String` to `byte[]`, so callers of `content()` must be checked and updated.

In JDK 27, `PEM` provides `content()` for Base64 bytes and `decode()` for the Base64-decoded binary payload. `leadingData()` returns a copy. Constructors accepting array arguments also copy inputs; required arguments must be non-null. This is an important change in byte-array ownership.

Example reading a PEM not mapped to a specific key/certificate class:

~~~java
PEMDecoder decoder = PEMDecoder.of();
BinaryEncodable decoded = decoder.decode(pemText);

if (decoded instanceof PEM pem) {
    byte[] base64 = pem.content();
    byte[] binary = pem.decode();
}
~~~

For `Provider` configuration, change `withFactory()` to `withFactoriesOf()`. The Java 27 API also introduces `CryptoException` for certain encryption/decryption failures, adds `encrypt` overloads taking `BinaryEncodable`, and adds `getKey(Key)`/`getKeyPair(Key)`. Update catch blocks and test password decryption, provider selection, key pairs, and PEM data lacking a dedicated class.

Do not use the preview PEM API for long-term production key storage unless you accept breaking changes in subsequent releases. If used, keep an adapter layer at the security boundary and test certificates, private keys, CRLs, encrypted private keys, and any other PEM types the system accepts.

## 10. Vector API remains an incubator

Java 26 uses JEP 529, eleventh incubator; Java 27 uses JEP 537, twelfth incubator. The API continues residing in module `jdk.incubator.vector`. It is not a preview API and is not yet a stable Java SE API.

On the classpath, add the module at compile time and runtime:

~~~bash
javac --release 27 --add-modules jdk.incubator.vector -d out src/com/example/VectorDemo.java
java --add-modules jdk.incubator.vector -cp out com.example.VectorDemo
~~~

With named modules, declare:

~~~java
module com.example.app {
    requires jdk.incubator.vector;
}
~~~

You do not need `--enable-preview` merely to use the Vector API. If the source simultaneously uses preview language/API features, enable preview separately.

The Vector API depends on CPU architecture, vector species, lane count, and hardware SIMD capabilities. Do not assume all CPUs have identical vector widths or achieve speedups. Use `VectorSpecies.PREFERRED`, test array tails, masks, alignment, overflow semantics, and compare against scalar implementations via benchmarks on target hardware.

Because it is an incubator module, confine Vector API code to an adapter or isolated module. Do not expose incubator types in the stable public API of a library if library consumers do not control the JDK runtime.

## 11. Default JVM changes to check beyond previews

Upgrading from Java 26 to 27 also alters runtime defaults. These changes require no preview flags yet can impact operations:

| Change | Java 27 | Checks during upgrade |
|---|---|---|
| G1 becomes the default GC in all environments | JEP 523 | Measure pauses, throughput, heap, and CPU if the app does not specify a GC |
| Compact Object Headers enabled by default | JEP 534 | Check native agents, JNI, instrumentation tools, and libraries relying on object layout; measure footprint and performance |
| Hybrid post-quantum key exchange for TLS 1.3 | JEP 527 | Test handshakes against proxies, load balancers, firewalls, and legacy peers |
| JFR in-process data redaction | JEP 536 | Verify dashboards/automation no longer depend on redacted command-line args or initial environment/system property values |
| Deep reflection warnings on final-field mutation | JEP 500 | Test serialization, DI, ORM, and reflection libraries; plan removal of unauthorized mutations |

If the application already specifies a GC explicitly, the G1 default change may not affect it. For TLS, applications using `javax.net.ssl` may receive hybrid key exchange by default, requiring compatibility verification with network appliances and external peers. For JFR, redaction reduces secret leakage but may omit certain diagnostic fields from recordings.

## 12. Inventorying before switching JDKs

Before switching toolchains, locate all preview or incubator usage:

- Source code importing `java.util.concurrent.StructuredTaskScope`, `java.lang.LazyConstant`, `java.security.PEM`, or `java.security.PEMEncoder/Decoder`.
- Code calling `LazyConstant.isInitialized()`, `LazyConstant.orElse()`, `Joiner.onTimeout()`, or `PEMDecoder.withFactory()`.
- Code referencing `DEREncodable`, `PEM.content()` as `String`, or record patterns over `PEM`.
- Module descriptors or build options mentioning `jdk.incubator.vector`.
- Compiler and runtime flags containing `--enable-preview`.
- Third-party dependencies containing preview class files or incubator modules.
- Plugins, annotation processors, test fixtures, code generators, and analysis tools depending on preview APIs.
- Docker images, launch scripts, systemd services, CI agents, and developer environments with differing JDK versions.

Search source code and build configurations to find update points. Consult the Javadoc Preview Lists for JDK 26 and 27 and read JEP histories for changes across preview rounds. Do not search only by JEP title, as APIs may be renamed or older methods removed.

You can pass `-Xlint:preview` to `javac` to detect where source uses preview features. Read compiler warnings rather than silencing lint just to get a green build. For binaries depending on previews, run `javap -verbose` to inspect major/minor versions.

## 13. Migration strategy by category

| Category | Strategy |
|---|---|
| Stable Java SE APIs | Recompile, run regression tests, and check API/deprecation notes |
| Primitive patterns preview | Recompile with JDK 27; keep strictly to replaceable experiments; note removal in JDK 28 |
| Lazy Constants preview | Remove `isInitialized`/`orElse`; update error handling and test supplier failures |
| Structured Concurrency preview | Update generic arity, `Joiner`, catch exceptions, and timeout handling |
| PEM preview | Switch to `BinaryEncodable`, update `PEM` accessors, decoder/provider calls, and exceptions |
| Vector incubator | Update module resolution, benchmark on target CPUs, and isolate adapters |

Avoid upgrading JDK, frameworks, ORM, JDBC drivers, GC flags, and application algorithms all at once when unnecessary. Isolate one primary variable per benchmark round so failures or deltas are attributable.

## 14. Build pipeline for preview code

Separate preview code from stable production code using dedicated source sets or modules. For example:

~~~text
application/
  src/main/                 # Stable APIs
  src/preview27/            # Java 27 preview
  src/vector27/             # Vector incubator
  test/
  build/
~~~

`src/main/` uses no preview APIs. The preview source set compiles under JDK 27 with `--enable-preview --release 27`; its test JVM must also launch with JDK 27 and `--enable-preview`. The vector source set requires `--add-modules jdk.incubator.vector` at compile time and runtime.

Configure explicit JDK toolchains in Maven/Gradle/CI instead of relying on arbitrary `JAVA_HOME` settings on developer machines. Record vendor, version, build, and flags in build metadata so artifacts remain reproducible.

If publishing binaries that use preview features, strictly scope compatible runtimes and mark artifacts experimental. Never expose preview APIs in the public API of SDKs or shared libraries targeting multiple JDK releases.

## 15. Post-migration test matrix for JDK 27

Run the following test suites:

1. **Compile:** compile all modules with JDK 27; enable `-Xlint:preview`; verify no stale preview methods or types remain.
2. **Runtime:** run with and without `--enable-preview` matching the artifact type; ensure preview classes run exclusively on JDK 27.
3. **Structured concurrency:** test success, subtask exceptions, cancellation, timeouts, interrupts, and `close()`.
4. **Lazy constants:** test concurrent initialization, supplier returning `null`, supplier throwing exceptions, recursion, and access after failed states.
5. **PEM:** test keys/certificates/CRLs, unrecognized PEMs, leading data, byte array defensive copies, encrypted private keys, and `Provider`s.
6. **Vector:** test scalar fallback, preferred species, masks, tail elements, overflow, and supported CPU architectures.
7. **GC/runtime:** measure startup, allocation, heap, pauses, and throughput with G1 and Compact Object Headers.
8. **TLS:** test TLS 1.3 handshakes with peers, proxies, and real network appliances.
9. **Observability:** verify JFR redaction and dashboards relying on command-line/environment properties.
10. **Native integration:** test JNI, JVMTI agents, and libraries directly inspecting object layouts.

Do not stop at unit tests. Concurrency, TLS, GC, and native integration changes require integration testing in a production-like environment.

## 16. Sample go/no-go checklist

Use the following conditions in release gates:

- No Java 26 preview class files remain in Java 27 artifacts.
- All preview sources compile with JDK 27 and run on JDK 27.
- All incubator modules are declared explicitly in compile/runtime/module descriptors.
- No calls to removed or return-type-changed APIs remain.
- Exception handling for `LazyConstant` and `StructuredTaskScope` is updated.
- PEM adapters handle `BinaryEncodable` and `byte[]` ownership properly.
- TLS 1.3 hybrid handshakes are tested against external systems.
- New performance baselines exist for GC and Compact Object Headers.
- JFR dashboards tolerate redacted fields.
- Production runtimes run an organization-approved JDK update build.
- Rollback artifacts and runtime images for the previously tested version are ready.

If a preview feature is mandatory yet unstable, the release gate must name an owner, usage scope, JDK version, and replacement plan. Never treat a passing build as proof that a preview feature is production-ready.

## 17. Version status and authoritative references

As of 27-11-2026:

- JDK 27 reached GA on 15-09-2026.
- JDK 27.0.1.1 released on 17-11-2026 is the latest Oracle-published update at this time.
- JDK 25 is the latest LTS release.
- Primitive Patterns remains preview in JDK 27, with withdrawal announced for JDK 28.
- Lazy Constants, Structured Concurrency, and PEM remain preview APIs.
- Vector API remains an incubator module.

These statuses can change in subsequent releases. Always consult the `preview-list` and release notes for the exact JDK build running in production.

## Conclusion

Before moving from Java 26 to 27, audit each preview contract rather than merely checking whether the JEP still exists. Primitive patterns remain in preview yet will be removed in JDK 28; Lazy Constants dropped `isInitialized`/`orElse` and changed supplier failure handling; Structured Concurrency changed generics, `Joiner`, and exceptions; PEM renamed `DEREncodable` to `BinaryEncodable` and changed `PEM` from a record to a class; and the Vector API remains an incubator. Because preview class files are bound to a release, Java 26 preview classes will not run on Java 27. Recompile with JDK 27, update APIs, run behavioral tests, and verify runtime shifts such as G1, Compact Object Headers, TLS hybrid key exchange, and JFR redaction. Release only once build, runtime, module flags, and JDK patch versions are explicitly pinned.

## References

- [Oracle JDK 27 – Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Oracle JDK 27 – Preview API List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html)
- [Oracle JDK 27 – Preview Language and VM Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [Java Virtual Machine Specification, Java SE 27 – Preview Feature Restrictions](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html)
- [Java Language Changes Summary – Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [JEP 531 – Lazy Constants (Third Preview)](https://openjdk.org/jeps/531)
- [JEP 533 – Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [JEP 538 – PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538)
- [JEP 537 – Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [JEP 532 – Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532)
- [Oracle Java SE 26 API – LazyConstant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [Oracle Java SE 27 API – LazyConstant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [Oracle Java SE 26 API – StructuredTaskScope](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle Java SE 27 API – StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle Java SE 26 API – PEM](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEM.html)
- [Oracle Java SE 27 API – BinaryEncodable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html)
- [Oracle Java SE 27 API – PEM](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEM.html)
- [OpenJDK Amber – Withdrawing the Primitive Patterns preview feature, 09-11-2026](https://www.mail-archive.com/amber-spec-experts%40openjdk.org/msg00923.html)
- [Oracle JDK 27.0.1.1 Release Notes, 17-11-2026](https://www.oracle.com/java/technologies/javase/27-0-1-1-relnotes.html)
