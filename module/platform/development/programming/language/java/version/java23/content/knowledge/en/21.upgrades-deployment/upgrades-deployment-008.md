# Testing Source, Binary, and Behavioral Compatibility

> Updated 29-11-2026 per Oracle JDK 27. A JDK or library upgrade may preserve compilation while breaking linkage for older binaries; it may also preserve both source and binary compatibility while changing runtime behavior. Therefore, compatibility testing must separate three layers: source compatibility, binary compatibility, and behavioral compatibility.

Never conclude an application is compatible merely because `javac` compiles cleanly or the JVM starts. Source code, class files, dependencies, reflection, service providers, serialized data, and runtime environments each have separate contracts. A strong migration regression suite tests these contracts independently on the exact target JDK.

## 1. Three Kinds of Compatibility to Test

Oracle JDK Release Notes and the Java Language Specification distinguish three concepts:

| Kind | Question to Answer | Primary Verification |
| --- | --- | --- |
| Source compatibility | Does old source code still compile with the new compiler/APIs? | Recompile consumer source with `javac --release`, new dependencies, and real build settings |
| Binary compatibility | Do previously compiled class files continue linking against new libraries? | Keep old consumer binaries unchanged, swap dependencies/runtime, and run integration tests; inspect API signatures and class-file versions |
| Behavioral compatibility | Does the program still produce the same outputs and side effects? | Run regression suites, data fixtures, service loading, reflection, and locale/timezone/charset tests |

These three kinds of compatibility are related but cannot substitute for one another:

- Source compiling does not prove old binaries still run; source may recompile into new descriptors.
- Binary linking does not prove business results remain identical; a method may keep its signature while changing logic.
- Test results on one machine do not prove identical behavior on another if locale, timezone, charset, classpath, or module configuration differs.

The JLS defines binary compatibility by whether binaries that previously linked cleanly continue to link without error. Behavioral compatibility is broader because it examines execution semantics, data, and environmental interactions.

## 2. Lock the Version Matrix Before Upgrading

Before running tests, explicitly record:

- Current production JDK and target JDK, including vendor, version, build, and architecture.
- Minimum JDK the application must support.
- Versions of direct and transitive libraries, build plugins, annotation processors, and agents.
- Artifact bytecode version, module path/classpath, and JVM options.
- Operating system, container image, CPU architecture, locale, timezone, and encoding.
- Legacy data formats that must remain readable: Java Serialization, files, messages, database records, caches, or custom formats.
- SLOs and business behaviors that must not change.

A minimal matrix should include the following passes:

| Pass | Compiler | Runtime | Dependencies | Purpose |
| --- | --- | --- | --- | --- |
| Baseline | Current JDK | Current JDK | Current dependencies | Record reference results before upgrade |
| Source check | JDK 27 with `--release` per target | Target JDK | New dependencies | Check if old source compiles against target APIs |
| Binary check | Do not recompile old consumer | JDK 27 | New dependencies | Check if old binaries link and run |
| Behavioral check | Candidate artifact | JDK 27 | New dependencies | Check outputs, side effects, and integration |
| Environment check | Candidate artifact | JDK 27 | New dependencies | Run across representative locales, timezones, charsets, OSes, and containers |

If you change the JDK, libraries, module configuration, and data simultaneously, diagnosing failures becomes difficult. Change one controlled group at a time and save exact build/run commands.

## 3. Using `javac --release` to Verify Source/API Target

On JDK 27, `javac --release N` is the standard way to compile code for a supported Java release. This option simultaneously sets:

- Language rules/source level of release N.
- Published Java SE and JDK APIs of release N.
- Class-file target matching release N.

For example, an application that must continue supporting Java 17 while built with JDK 27:

```bash
javac --release 17 \
      -encoding UTF-8 \
      -d build/classes \
      src/main/java/com/example/App.java
```

If source uses an API introduced in Java 21 or later, this command reports an error even though the compiler runs on JDK 27. This is desirable: it catches source accidentally depending on APIs newer than the minimum runtime.

When targeting Java 27:

```bash
javac --release 27 \
      -encoding UTF-8 \
      -d build/classes \
      src/main/java/com/example/App.java
```

Do not combine `--release` with `--source` or `--target`; these options are mutually exclusive. When targeting JDK 9 or later, `--source` + `--target` alone are insufficient to restrict which APIs source can call. `--release` solves source rules, API signatures, and bytecode target together. The old bootclasspath approach for pre-module-system JDKs is not the standard approach for modern JDKs.

### Notes on `--release` and Preview

- The release value must be in the list supported by the current `javac` version; check `javac --help` on the exact JDK build.
- You cannot use `--release 17` to compile source relying on JDK 27 preview features.
- Class files depending on preview features are locked to that exact release; they cannot be treated as portable artifacts for other releases.
- `--release` checks compile-time APIs and does not replace binary compatibility tests against real dependencies.

### Check Tests and Generated Sources Too

Do not compile only `src/main/java`. Compile test sources, generated sources, module descriptors, annotation processor outputs, and separate integration test source sets with the same target release. If only production sources use `--release` while test sources compile against default JDK 27 APIs, tests can hide dependencies missing on the minimum runtime.

## 4. Inspecting Public API Signatures Before and After Upgrade

A library consumed by other modules should treat its public/protected API as a contract. Save an API snapshot of the released version and compare it against the new artifact.

### Using `javap` to Inspect Signatures

`javap` is included in JDK 27 and displays public/protected members and JVM descriptors:

```bash
javap -classpath old-library.jar -public -s com.example.PaymentService
javap -classpath new-library.jar -public -s com.example.PaymentService
```

`-public` restricts output to public members; `-protected` includes protected members; `-s` prints JVM descriptors. To inspect modifiers, annotations, generic signatures, and detailed attributes, use `-v` or `-p` in an appropriate inspection environment.

Example:

```text
public java.lang.String charge(java.math.BigDecimal);
  descriptor: (Ljava/math/BigDecimal;)Ljava/lang/String;
```

Descriptors are critical for understanding which method a binary links to. Generic types undergo type erasure; changing a generic signature can break recompiling source consumers even when the JVM descriptor stays unchanged.

### Using API Compatibility Tools in CI

`javap` is useful for investigation and snapshots, but manual comparison does not scale to large libraries. Integrate dedicated API compatibility checkers such as japicmp or Revapi into CI to compare public/protected APIs between baseline and candidate artifacts.

These tools are external to the JDK and must be version-pinned as build dependencies. Configure explicitly:

- Baseline artifact as the actual released version.
- Candidate artifact as the newly built JAR.
- Which packages/APIs form the public contract.
- Which severity of change fails the build: binary-incompatible, source-incompatible, or requiring review.
- How APIs marked internal, experimental, or internal-only are handled.

API checkers analyze declared structure only. They cannot prove method behavior remains unchanged or that every class loader/module can see a dependency.

### Changes That Commonly Break Source or Binary Compatibility

| Change | Source Compatibility | Binary Compatibility | Risk |
| --- | --- | --- | --- |
| Removing or renaming a public method | Incompatible | Incompatible | `NoSuchMethodError` in old binaries |
| Removing or renaming a public field | Incompatible | Incompatible if binaries still reference it | `NoSuchFieldError` |
| Changing return type or parameter type | Usually incompatible | Descriptor changes, usually incompatible | `NoSuchMethodError` or corresponding linkage error |
| Changing checked exceptions in `throws` | Source callers may need updates | Usually still links since `throws` is not in the JVM descriptor | Source rebuild fails or new error behavior |
| Adding an overload | May cause ambiguous calls when recompiling | Old binaries continue calling old descriptor | Old source may fail to compile |
| Changing generic signature while preserving erasure | May be source-incompatible | May remain binary-compatible | Compiler type inference or generic reflection changes |
| Reducing public/protected visibility | Incompatible | May cause `IllegalAccessError` | Old callers lose access |
| Changing static to instance or vice versa | Incompatible | Incompatible | `IncompatibleClassChangeError` |
| Changing logic while keeping signature | May still compile | May still link | Behavioral regression |

Example of an overload breaking source compatibility:

```java
// Old API
public void send(Object value) {}

// New API adds two overloads
public void send(String value) {}
public void send(Integer value) {}
```

Old source calling `send(null)` previously resolved to `send(Object)`, but after adding the two overloads, the call becomes ambiguous. Already-compiled old binaries still contain the `send(Object)` descriptor and do not automatically switch to a new overload.

## 5. Checking Class-File Versions and Preview Markers

Every Java release has a class-file major version. The JVM loads class files only within the version range supported by the runtime.

| Java Release | Major Version |
| --- | ---: |
| Java 8 | 52 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

JDK 27 supports class-file major versions up to 71. If an application or dependency is built with JDK 27 and run on an older JDK, the older runtime may throw `UnsupportedClassVersionError`.

Check version with `javap`:

```bash
javap -verbose -classpath build/classes com.example.App
```

In the output, check `major version` and `minor version`. You can use `javap -verbose path/to/App.class` to inspect a specific class file without needing a classpath.

### Preview Minor Version

For class files using preview features from Java 12 onward, minor version is `65535`. For example, class file `71.65535` depends on Java 27 preview features and is tied to that exact release. It requires a runtime of the same release and `--enable-preview`; enabling preview on another release does not make this class file portable.

If a product targets multiple JDKs, prevent preview class files from slipping into production artifacts outside intended usage. Check classes generated by compilers, annotation processors, bytecode enhancers, proxy generators, and plugins.

## 6. Running Old Binaries Against New Dependencies Without Recompiling

This is the direct test for binary compatibility. Do not recompile the old consumer before running, or the compiler can mask linkage errors.

Example workflow:

1. Compile `Client.class` against `old-library.jar`.
2. Keep the compiled consumer binary untouched.
3. Replace `old-library.jar` with `new-library.jar` on the runtime classpath/module path.
4. Run the original old binary on the target JDK.
5. Exercise real code paths, not just main class startup.

```bash
# Build consumer against old API
javac -cp old-library.jar -d old-client-classes src/Client.java

# Do not recompile Client.class; swap only the dependency at runtime
java -cp old-client-classes:new-library.jar com.example.Client
```

On Windows, the classpath separator is semicolon (`;`); the example above uses `:` for Linux/macOS. Use the syntax matching your CI shell and OS.

### Linkage Errors to Recognize

| Error | Common Cause |
| --- | --- |
| `NoSuchMethodError` | Method referenced by the binary no longer exists with the old descriptor |
| `NoSuchFieldError` | Field was removed, renamed, or its descriptor no longer matches |
| `AbstractMethodError` | Runtime dispatch reaches an abstract method whose concrete class lacks a valid implementation |
| `IncompatibleClassChangeError` | Class/interface or static/instance change incompatible with binary callers |
| `IllegalAccessError` | Member/type is no longer accessible under access/module rules |
| `NoClassDefFoundError` | Required class is missing from runtime linkage path or prior class initialization failed |
| `UnsupportedClassVersionError` | Class file has a major/minor version unsupported by the runtime |

`ClassNotFoundException` differs from `NoClassDefFoundError`: the former typically arises from explicit class-loading APIs such as `Class.forName`, whereas the latter arises when the JVM attempts to resolve a class during linkage or execution.

Errors may appear only when a branch is invoked for the first time. Integration tests must therefore exercise relevant methods, reflection paths, service providers, and plugin paths rather than only checking that the application boots.

## 7. Checking Dependencies and JDK Internal APIs

Applications depending on internal packages such as `sun.*`, `com.sun.*`, or `jdk.internal.*` face high risk during JDK upgrades. These packages are not public APIs with compatibility guarantees.

JDK 27 provides `jdeps` to analyze dependencies of classes, directories, and JARs:

```bash
jdeps --jdk-internals --recursive app.jar
jdeps --missing-deps app.jar
jdeps --api-only --recursive app.jar
```

- `--jdk-internals` finds references to JDK internal APIs.
- `--missing-deps` finds dependencies unresolved in the provided classpath/module path.
- `--api-only` restricts analysis to dependencies appearing in public/protected API signatures.

`jdeps` is static analysis. It cannot find every dynamically loaded class by string name, every resource lookup, or every dependency added by plugins. Combine it with runtime tests, class-loading logs, and plugin deployment tests.

Do not use internal JDK packages as fallback APIs simply because public equivalents are harder to locate. Move to Java SE APIs, officially exported JDK APIs, or maintained libraries with compatibility contracts.

## 8. Reflection, Module Access, and Frameworks

Upgrading the JDK can expose old assumptions about reflection. With the Java module system, accessing private members of packages in other modules depends on whether that package is `opens` to the calling module.

Example:

```java
Field field = LegacyModel.class.getDeclaredField("internalState");

if (field.trySetAccessible()) {
    Object value = field.get(model);
} else {
    throw new IllegalStateException(
            "Module/package does not open reflective access for internalState");
}
```

`trySetAccessible()` returns `false` if access checks cannot be suppressed. `setAccessible(true)` can throw `InaccessibleObjectException` when the module/package does not open the required access.

When investigating frameworks:

- Inspect stack traces to identify which package the framework is reflecting into.
- Prefer public APIs, constructors/factories, or official framework extension points.
- If deep reflection between two application-controlled modules is genuinely required, declare `opens package.name to target.module;` in `module-info.java`.
- `--add-opens source.module/package=target.module` can be used for diagnostics or controlled transition, but record required settings in deployment manifests along with a removal plan.
- Do not rely on `--illegal-access` as a current solution; that mechanism was removed after the module system transition period.

Reflection testing must cover both classpath and module path if the application supports both deployment modes. A framework may work in the unnamed module yet fail in a named module due to stricter `exports`/`opens` boundaries.

## 9. Service Loading and Plugin Discovery

An application may compile and link cleanly yet still miss service providers at runtime. `ServiceLoader` discovers providers differently depending on classpath, module path, class loaders, and module layers.

### Providers on the Classpath

Provider JARs require the resource:

```text
META-INF/services/com.example.PaymentGateway
```

Its contents are the binary fully qualified names of each provider, one per line:

```text
com.example.payment.stripe.StripeGateway
com.example.payment.bank.BankGateway
```

The provider configuration file must be packaged in the JAR and UTF-8 encoded. Inspect the actual artifact with `jar tf` or by opening the JAR to verify the resource exists and the service name matches exactly.

### Providers on the Module Path

The consuming module declares the service it uses:

```java
module com.example.checkout {
    requires com.example.payment.api;
    uses com.example.payment.PaymentGateway;
}
```

The provider module declares its implementation:

```java
module com.example.payment.stripe {
    requires com.example.payment.api;
    provides com.example.payment.PaymentGateway
        with com.example.payment.stripe.StripeGateway;
}
```

`uses` and `provides` are part of the module descriptor. Simply placing a JAR on the module path without declaring proper service directives can prevent providers from being discovered as expected.

### `ServiceLoader` Runtime Errors

Providers are discovered and instantiated lazily as the iterator/stream traverses them. `ServiceConfigurationError` can occur if a provider class fails to load, lacks a valid constructor/provider method, or fails initialization.

Do not rely on provider order across modules/layers unless the application contract specifies ordering. If the application needs a specific provider, configure selection by explicit name/priority rather than discovery order.

Regression tests should cover at least:

- Classpath with `META-INF/services`.
- Module path with `uses`/`provides`.
- Module layers or plugin class loaders if used by the product.
- Missing providers, duplicate providers, failing provider initialization, and providers depending on other libraries.

## 10. Serialization Compatibility and Stored Data

Binary compatibility of a class does not guarantee serialized data compatibility. A class may load and link yet fail to read old streams due to changes in `serialVersionUID`, serialized fields, class hierarchy, or custom serialization protocols.

For ordinary `Serializable` classes, verify:

- `serialVersionUID` matches the published serialized form.
- Field names and types in the stream remain compatible.
- Superclass/interface changes do not break the serialized class hierarchy.
- `writeObject`, `readObject`, `readObjectNoData`, `writeReplace`, `readResolve`, and `serialPersistentFields` have correct signatures and logic.
- Business invariants are still restored properly when new fields receive default values.

For example, adding a field may still read older streams, but the new field receives `null`, `0`, or `false` without custom initialization logic. Changing primitive field types or altering hierarchy may be incompatible. Keeping the UID alone does not fix every schema change.

Maintain serialized data fixtures produced by every still-supported producer version. Each fixture should assert expected business state after deserialization rather than merely checking that no exception was thrown. When using `ObjectInputFilter`, configure filters in tests to confirm valid classes remain permitted while out-of-contract classes are rejected.

Do not use untrusted serialized data as arbitrary fixtures in CI. Protect fixtures and deserialize only data controlled by appropriate allow-lists.

## 11. Testing Behavioral Compatibility Across Environments

A JDK upgrade can affect formatting, parsing, or time handling even when code still compiles and links. Test commonly overlooked environment dependencies.

### Locale

The default `Locale` is determined at JVM startup from the environment and system properties such as `user.language`, `user.script`, `user.country`, `user.variant`, and `user.extensions`. APIs formatting numbers, currencies, dates, and resource bundles can produce different output across developer machines, CI, and production.

For machine-readable data or protocols, specify a locale explicitly:

```java
String amount = NumberFormat.getNumberInstance(Locale.ROOT)
        .format(new BigDecimal("1234.50"));

DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("uuuu-MM-dd", Locale.ROOT);
```

For user-facing output, pass the user/request locale explicitly. Never use the JVM-wide default locale to generate keys, filenames, decimal strings, or protocol payloads.

### Timezone and TZDB

`ZoneId.systemDefault()` depends on the host timezone. `ZoneRulesProvider` supplies timezone rules, and TZDB data can update across JDK releases. JDK 27 includes IANA timezone database 2026b; when daylight saving rules or historical timezone rules change, converting local date-times to instants may differ from older runtimes.

Use `Instant` to store absolute points in time, keep regional `ZoneId` values when business logic requires geographical timezones, and specify timezones explicitly when formatting or scheduling:

```java
ZonedDateTime scheduled = LocalDateTime
        .of(2027, 3, 28, 9, 0)
        .atZone(ZoneId.of("Europe/Paris"));

String text = DateTimeFormatter.ISO_ZONED_DATE_TIME.format(scheduled);
```

Do not assume the same `ZoneId` always produces identical future offsets across TZDB versions. Test timestamps near DST gaps/overlaps, rule-change dates, and historical records. When persisting `ZoneId`, another runtime might lack the exact ruleset used when writing; test `ZoneRulesException` and data handling procedures.

### Charset

Since JDK 18, UTF-8 is the default charset for Java SE APIs using the default charset across all operating systems under JEP 400. JDK 17 and earlier often depended on the host locale/code page. Consequently, older text files written with Windows code pages or local encodings may be misread when upgrading to a newer JDK.

Never rely on the default charset for storage formats or protocols. Specify explicitly:

```java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    // read UTF-8 data required by the format
}

byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
```

Note that `System.in`, `System.out`, and `System.err` have their own encodings via `stdin.encoding`, `stdout.encoding`, and `stderr.encoding`; they do not necessarily equal `Charset.defaultCharset()`. If a CLI program is invoked by scripts or pipes, test encoding on both ends.

`-Dfile.encoding=COMPAT` on JDK 18+ can be used during investigation to reproduce legacy default charset behavior; it is not a permanent fix for undeclared data encodings. For legacy data, determine the true encoding and read with an explicit charset.

## 12. Checking Behavioral Changes in JDK Release Notes

Every JDK release can introduce behavioral incompatibilities or default changes. When jumping multiple releases, do not read only the final release's notes. Review changes release-by-release from the current JDK to the target JDK alongside migration guides.

Reference checklist on JDK 27:

1. Read the Oracle JDK 27 Migration Guide and Significant Changes.
2. Read consolidated release notes for every intermediate release crossed.
3. Look for source, binary, and behavioral compatibility notes as well as removed/deprecated APIs.
4. Check legacy JVM flags, internal APIs, default charsets, locale/timezone data, security policies, TLS providers, and serialization.
5. Run `jdeps`, source compilation, and binary tests before running the behavioral suite.
6. Document each impacting change, how it was verified, and the keep/fix decision.

JDK 27 release notes describe three kinds of incompatibility: source, binary, and behavioral. The Migration Guide also recommends trying to run the application on the new JDK first, then upgrading dependencies, recompiling when needed, and running `jdeps`; even when the application starts, run thorough tests to ensure behavior remains unchanged.

## 13. Building a Migration Regression Suite

A migration suite should separate independent test groups so you know exactly which compatibility layer broke.

| Test Group | Input | Pass Criteria |
| --- | --- | --- |
| Source compile | Old sources, test sources, generated sources | Compiles on JDK 27 with target `--release` |
| API signature | Baseline JAR and candidate JAR | No unapproved API breaks |
| Binary linkage | Old consumer binary + new dependencies | Loads/links and executes critical code paths with zero linkage errors |
| Class-file version | All classes in artifact/dependencies | Major/minor versions fit minimum runtime; no unintended preview markers |
| Reflection | Frameworks, plugins, serializers, DI/ORM | Required members accessible via public APIs or valid module `opens` |
| Service loading | Classpath/module path/plugin layers | Providers discovered, instantiated, and errors detected clearly |
| Serialization | Fixtures from older producer versions | Deserializes and restores business state; filters still reject non-allowlisted classes |
| Locale/timezone | Representative locales and TZDB | Parsing/formatting/scheduling results match policy |
| Charset | UTF-8 and legacy encoding fixtures | Bytes/text free of mojibake or out-of-contract changes |
| End-to-end | Real business workloads | SLOs, data, side effects, and integrations meet expectations |

### Parallel Source and Binary Testing

For each internal library:

1. Compile a clean source consumer against the candidate API.
2. Run a consumer binary built against the baseline with the candidate API without rebuilding.
3. Run the new consumer against the candidate API.
4. Compare compile errors, linkage errors, and business outputs.

These three passes distinguish source, binary, and behavioral errors. Testing only rebuilt consumers can miss older binaries still deployed in another service.

### Testing Data and Side Effects

Regression suites must verify not only return values, but also:

- Database writes, transaction boundaries, and schema mappings.
- Message keys, ordering, retries, and idempotency.
- File formats, encodings, newlines, and filenames.
- Serialization/deserialization, cache keys, and persisted state.
- Selected service providers, plugin lifecycles, and class loaders.
- Log/metric/trace labels if they are operational contracts.
- Threading, scheduling, timeouts, and resource cleanup.

When snapshot testing, snapshot only outputs guaranteed stable by contract. Avoid locking down entire stack traces, timestamps, locale-specific text, or provider order when those details are unspecified.

## 14. Upgrade Workflow and Acceptance Criteria

A practical workflow can be divided into steps:

1. **Inventory:** list runtimes, build tools, dependencies, agents, plugins, internal APIs, and stored data.
2. **Compile:** use JDK 27 with `--release` matching minimum runtime; resolve source warnings/errors.
3. **API review:** compare baseline/candidate signatures and classify source/binary changes.
4. **Binary test:** run old binaries with new libraries; fix linkage errors and class-file versions.
5. **Runtime integration:** test reflection, module boundaries, `ServiceLoader`, class loaders, and plugins.
6. **Data compatibility:** run serialization fixtures and historical stored data.
7. **Behavior matrix:** run across representative locales, timezones, charsets, OSes, containers, and timezone databases.
8. **End-to-end:** run the migration regression suite, load tests, and SLO checks.
9. **Canary:** shift partial traffic, monitor error rates, latency, logs, and live data.
10. **Rollback:** retain pre-upgrade artifacts, JDK images, and configs; verify rollback does not lose or corrupt data.

Accept the upgrade only when:

- Supported consumer sources compile with the target `--release`.
- Supported legacy consumer binaries link/run or have an approved rebuild plan.
- API breaks are documented with a versioning/migration plan.
- No unintended class-file versions or preview dependencies exist.
- Reflection, `ServiceLoader`, and module paths operate like real deployment.
- Old data fixtures read cleanly or have an explicit migration path.
- Behavioral regression suite passes and SLOs do not degrade beyond thresholds.
- Rollback plan exists and post-rollback data integrity is verified.

## 15. Misconceptions to Avoid

- **"`--release` proves binary compatibility."** No. It checks source/API targets and emits target bytecode; old binaries must be executed separately against new dependencies.
- **"A JAR built on JDK 27 runs on every older JDK."** No. Class-file major version and called APIs must fit the target runtime.
- **"Unchanged API signatures mean unchanged behavior."** No. A method can retain its descriptor while altering semantics, exceptions, or side effects.
- **"Adding an overload is always safe."** Old binaries may still link, while old source can become ambiguous when recompiled.
- **"The JVM starting means the migration passed."** No. Many linkage, reflection, service loading, or serialization paths fail only when invoked.
- **"Locale/timezone/charset are external configuration."** They directly affect parsing, formatting, scheduling, and byte/text data.
- **"Keeping `serialVersionUID` is enough."** No. Field types, hierarchies, and custom serialization protocols can still break compatibility.
- **"`--add-opens` solves reflection completely."** No. It merely opens packages; determine the API/module contract and narrow openings.

## References

- [Oracle JDK 27 Release Notes — Kinds of Compatibility](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html)
- [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html)
- [Oracle JDK 27 — `javac` Command and `--release`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Java Language Specification, Java SE 27 — Chapter 13: Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se27/html/jls-13.html)
- [Java Virtual Machine Specification, Java SE 27 — Class File Versions](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html)
- [Oracle JDK 27 — `javap` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html)
- [Oracle JDK 27 — `jdeps` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html)
- [Oracle Java SE 27 — `AccessibleObject`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Oracle Java SE 27 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ServiceLoader.html)
- [Oracle Java SE 27 — `ModuleDescriptor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleDescriptor.html)
- [Oracle Java SE 27 — `Locale`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html)
- [Oracle JDK 27 — Supported Encodings and Default Charset](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html)
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400)
- [Oracle JDK 27 — Release Notes and IANA Time Zone Data](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
