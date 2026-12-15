# Operating System, CPU, Locale, and Driver Version Matrix

*Status verified against Oracle JDK 26 and current driver documentation as of 27/11/2026.*

A Java application can compile cleanly yet still fail when running on a different operating system, CPU architecture, locale, or driver version. For reliable releases, you must test the actual environment combinations the application supports, record exact versions of every component, and distinguish Java bytecode issues from native library or external integration failures.

The testing matrix in this lesson covers four main axes:

1. **Operating System (OS):** name, version, patch level, and deployment environment.
2. **CPU architecture:** x64, AArch64, or other architectures supported by the JDK and dependencies.
3. **Locale and timezone:** date, number, and currency formatting, collation, parsing, and JDK locale data.
4. **Driver version:** driver version along with dependent components such as JDK, server, native client, and protocol.

This is a deployment testing guide for Java 26, not a guaranteed OS/CPU list for every JDK vendor. Oracle's certification table applies only to Oracle JDK; OpenJDK builds from other vendors may maintain different support matrices.

## 1. Why a Matrix Is Needed Instead of Testing Only on a Developer Machine

Java bytecode is designed to run on a compatible JVM, but the runtime environment includes many platform-dependent components:

- The JVM build and native code inside the JDK.
- JNI, JNA, Foreign Function & Memory API, and native libraries bundled with the application.
- Drivers relying on native clients, OS libraries, or custom protocols.
- Locale data, timezone database, and machine default settings.
- File system, path semantics, permissions, encoding, and network stack.
- Differences between x64 and AArch64 in JIT compilation, native libraries, and CPU instructions.

One successful run on Windows x64 does not prove the application works on Linux AArch64. Similarly, testing with `en-US` will not catch failures when parsing `dd/MM/yyyy` dates, decimal separators, currency symbols, or Vietnamese collation order.

A matrix clarifies which combinations must be fully supported, which need smoke tests, and which are tested by risk-based pairing. You do not need to run every conceivable combination; you must ensure critical combinations and error-prone intersections are covered.

## 2. Distinguishing Build Compatibility from Runtime Compatibility

When compiling Java, `javac` produces class files for the JVM. The `--release` option governs language rules, permitted Java/JDK APIs, and the target class-file version for the chosen release.

Example compiling with JDK 26 for Java 26:

```bash
javac --release 26 -Xlint:all -d out @sources.txt
```

If the product must run on Java 25, compile for that target with `--release 25` provided the compiler supports that release:

```bash
javac --release 25 -Xlint:all -d out @sources.txt
```

Do not use `-source` and `-target` alone in place of `--release` when checking API compatibility. `--release` compiles against the target release's API surface, preventing accidental calls to APIs present only in the installed JDK.

However, `--release` is **not a cross-compiler for OS/CPU**. It does not generate JNI libraries for Windows, Linux, or AArch64, nor does it verify that native drivers can load on the target host. A pure Java JAR can be shared across platforms, but native components and OS integrations require separate artifacts, configuration, and tests.

| Check Type | Question Answered | Tool or Approach |
|---|---|---|
| Compile target | Which Java release's language and APIs does source use? | `javac --release` |
| Bytecode compatibility | Does the class-file target fit the target JVM? | `javap -verbose`, running on target JVM |
| OS compatibility | Do the JVM and dependencies run on this OS? | Install exact vendor/build JDK on real OS |
| CPU compatibility | Do the JVM and native libraries match the architecture? | Run on target x64/AArch64 |
| Locale compatibility | Do formatting, parsing, and sorting work properly? | Test with explicit locales and default locale |
| Driver compatibility | Is the driver compatible with JDK, server, and native client? | Vendor compatibility matrix and integration tests |

Never treat a successful compilation as proof for the entire runtime matrix.

## 3. Oracle JDK 26 OS and CPU Matrix

Oracle publishes a dedicated Certified System Configurations table per release. At the time of review, representative configurations for Oracle JDK 26 include:

| Operating System | CPU Architecture | Notes |
|---|---|---|
| Windows 11 | x64 | 64-bit JVM |
| Windows Server 2016, 2019, 2022, 2025 | x64 | 64-bit JVM |
| Oracle Linux 8, 9 | x64; some versions include AArch64 | Some display-server restrictions by architecture |
| Oracle Linux 10 | x64, AArch64 | ARM requires an appropriate UEK kernel version |
| Red Hat Enterprise Linux 8, 9, 10 | x64; some versions include AArch64 | Check X.org/XWayland notes per OS version |
| Ubuntu 24.04 LTS | x64 | Certified configuration |
| Ubuntu 26.04 LTS | x64 | Added starting in JDK 26.0.1 |
| SUSE Linux Enterprise Server 15 | x64 | X.org per certification notes |
| SUSE Linux Enterprise Server 16 | x64 | Added starting in JDK 26.0.1 |
| macOS 14 | x64, AArch64 | 64-bit JVM |
| macOS 15 | x64, AArch64 | Oracle certifies up to macOS 15.6 |
| macOS 26 | AArch64 | Apple Silicon |

This table is an example from Oracle JDK 26 Certified System Configurations, not a commitment for all OpenJDK distributions. Oracle also notes that only 64-bit JVMs are certified. An OS may be supported on x64 before AArch64, or added in a post-GA update release.

When selecting a JDK for production:

1. Identify the JDK vendor that will run in production.
2. Consult that exact vendor's supported platforms page.
3. Verify OS version, CPU architecture, and kernel/display-server notes.
4. Record the exact JDK update/build, not just "Java 26."
5. Verify that container images and hypervisors fall within vendor support.

Do not extrapolate Oracle's table to infer support for Temurin, Corretto, Microsoft Build of OpenJDK, Azul Zulu, or other builds. Vendors differ in platform certification, patch cadence, and native packaging.

## 4. Verifying CPU Architecture and Native Dependencies

Two machines running Linux on different CPU architectures can require different dependencies. For example:

- x64 commonly uses the architecture names `amd64` or `x86_64`.
- 64-bit ARM commonly uses `aarch64` or `arm64`.
- Maven artifact classifiers may differ from the string returned by the OS.

For pure Java JARs, bytecode is generally CPU-independent. For JNI/JNA, FFM, or native drivers, binaries must be compiled for the exact OS and architecture. Never rename a `.so`, `.dll`, or `.dylib` file to pretend a binary belongs to another architecture.

Example inspecting runtime properties in Java:

```java
public class RuntimePlatform {
    public static void main(String[] args) {
        System.out.println("java.version = "
                + System.getProperty("java.version"));
        System.out.println("java.vendor = "
                + System.getProperty("java.vendor"));
        System.out.println("os.name = "
                + System.getProperty("os.name"));
        System.out.println("os.version = "
                + System.getProperty("os.version"));
        System.out.println("os.arch = "
                + System.getProperty("os.arch"));
        System.out.println("data.model = "
                + System.getProperty("sun.arch.data.model"));
        System.out.println("runtime = " + Runtime.version());
    }
}
```

These properties are useful for diagnostic logging, not as a platform certification API. The value of `os.arch` depends on JDK/vendor naming conventions; do not write business logic branching on a single architecture string without handling aliases.

### When Must Native Tests Run on Every Architecture?

Run on the target OS/CPU whenever the application or a dependency includes any of the following:

- JNI/JNA or native libraries packaged by classifier.
- FFM invoking native functions or manipulating ABI-dependent memory layouts.
- Drivers requiring OS client libraries.
- Components using SIMD/native instructions or CPU-feature optimizations.
- Software installing services or interacting with file locks, signals, processes, or devices.

In your matrix, record every native artifact shipped with the application: filename, version, checksum, OS, architecture, and ABI. Minimum tests must verify that the library loads, basic functions can be invoked, errors are handled, and resources are released properly.

## 5. Locale in Java 26: Data and Defaults

Locale affects date/time, number, and currency formatting, month/country names, collation, and certain text operations. Locale is not synonymous with timezone or charset.

Oracle JDK 26 uses locale data from CLDR 48 by default. JDK 26 supports three locale data providers:

- `CLDR`: data from the Unicode Common Locale Data Repository; this is the default.
- `HOST`: reflects OS-level locale customizations. In Oracle JDK 26, this provider is available on Windows and macOS.
- `SPI`: providers implemented by applications or libraries via `java.text.spi` and `java.util.spi`.

Oracle's Supported Locales documentation also notes that CLDR data for `BreakIterator` and `Collator` is not applied in the usual way in this JDK release. If an application depends on text segmentation or language-specific sorting, test those exact outcomes on JDK 26 directly rather than inferring behavior from the CLDR version alone.

The legacy `COMPAT`/`JRE` providers have been removed. Do not build new configurations relying on them. If you need OS-customized behavior, you can configure `HOST,CLDR`; when unset, default behavior equals `CLDR`.

Example selecting providers at startup:

```bash
java -Djava.locale.providers=CLDR -jar app.jar
```

Or prioritizing OS data where the `HOST` provider is available:

```bash
java -Djava.locale.providers=HOST,CLDR -jar app.jar
```

`java.locale.providers` is read and cached when locale provider classes initialize. Therefore, setting it on the command line / JVM startup is reliable; do not attempt to alter it via `System.setProperty()` after the application has already begun using locale APIs.

### Locale Data and the `jdk.localedata` Module

In Oracle JDK 26, `java.base` contains only US English locale data and parent locales including `ROOT`. All other locale data resides in the `jdk.localedata` module. A full JDK typically includes this module, whereas a trimmed runtime image built with `jlink` may omit it.

Example creating a runtime image keeping only selected locales:

```bash
jlink --add-modules java.base,jdk.localedata --include-locales en,vi,ja -o runtime
```

The active locale list must be checked against the data supported in your JDK and module image. If the application uses `jlink`, test the packaged image itself rather than only a full developer JDK. Missing locale data can cause silent fallback to parent locales or unexpected formatting results.

## 6. Designing a Locale Test Matrix

Do not test only the CI machine's default locale. Select locales based on business risk:

| Locale | What to Verify |
|---|---|
| `vi-VN` | Vietnamese diacritics, date/number formatting, and month names |
| `en-US` | Decimal point is `.`; thousands separator is `,` |
| `de-DE` | Decimal separator is `,`; thousands separator is `.` and currency formatting |
| `ja-JP` | Calendar, month/day names, and Japanese locale data |
| `th-TH` | Locale calendar/numbering system and extensions if used |
| `ar-EG` | Text direction, digits, date formatting, and currency |
| `Locale.ROOT` | Stable formatting for technical data and protocols |

This is a sample locale set, not a mandatory list for every product. Choose based on target markets, user data, and API contracts.

Tests should cover:

- Formatting and round-trip parsing of dates/times, decimals, and currencies.
- Month names, weekday names, grouping separators, and decimal points.
- Language-sensitive sorting/collation.
- Unicode and accented characters, not just ASCII.
- `Locale.Category.FORMAT` and `Locale.Category.DISPLAY` if the application separates the two categories.
- Timezone behavior independently of locale, especially across DST transitions.
- Comparing JDK 25 and JDK 26 outputs when runtime upgrades update CLDR data.

Example formatting with explicit locales:

```java
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class LocaleCheck {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2026, 11, 27);

        for (Locale locale : new Locale[] {
                Locale.forLanguageTag("vi-VN"),
                Locale.US,
                Locale.GERMANY,
                Locale.JAPAN
        }) {
            DateTimeFormatter formatter =
                    DateTimeFormatter.ofLocalizedDate(
                            java.time.format.FormatStyle.LONG
                    ).withLocale(locale);

            NumberFormat numberFormat =
                    NumberFormat.getNumberInstance(locale);

            System.out.println(locale.toLanguageTag());
            System.out.println(formatter.format(date));
            System.out.println(numberFormat.format(1234567.89));
        }
    }
}
```

When formatting for end users, pass an explicit locale so output does not shift just because the server runs in a different region. When formatting for protocols, machine-readable logs, or interchange files, use standardized protocol formats rather than the default locale.

For example, numbers in JSON must use a decimal dot per JSON grammar. Never use `NumberFormat.getInstance()` with the default locale to serialize numbers into JSON strings.

## 7. Separating Locale, Timezone, and Charset

These three settings are frequently confused:

| Setting | Controls | How to Inspect |
|---|---|---|
| Locale | Language, date/number/currency formatting, collation | `Locale.getDefault()` |
| Timezone | Offsets and local time/DST rules | `ZoneId.systemDefault()` |
| Charset | Converting text to and from bytes | `Charset.defaultCharset()` or explicit charset |

Log all three during test runs:

```java
import java.nio.charset.Charset;
import java.time.ZoneId;
import java.util.Locale;

public class RuntimeDefaults {
    public static void main(String[] args) {
        System.out.println("locale.format = "
                + Locale.getDefault(Locale.Category.FORMAT));
        System.out.println("locale.display = "
                + Locale.getDefault(Locale.Category.DISPLAY));
        System.out.println("timezone = " + ZoneId.systemDefault());
        System.out.println("charset = " + Charset.defaultCharset());
    }
}
```

Never assume changing `Locale` changes the timezone. Never rely on the default charset for cross-system data exchange; specify an explicit charset such as UTF-8 in I/O APIs and protocols. When testing timezones, run dedicated cases for UTC, business timezones, and DST-observing regions.

## 8. Driver Versions: Know Exactly Which Type You Are Testing

In the Java ecosystem, "driver" can refer to several distinct components. Explicitly state the driver type in the matrix:

- **JDBC driver:** database connectivity; check JDK, database server, and supported JDBC features.
- **JDBC driver with native client:** requires OS/CPU-specific native libraries in addition to the JAR.
- **Browser/WebDriver:** check browser, driver binary, and Selenium/client versions against the vendor matrix.
- **GPU, hardware, or native driver:** check OS, architecture, ABI, and corresponding runtime libraries.

Never use a JDBC matrix to conclude that browser drivers or native device drivers are compatible.

### JDBC Thin and OCI Have Different Platform Dependencies

For example, Oracle JDBC:

- JDBC Thin is a pure Java driver requiring no separate Oracle Client installation on the application host; it connects via TCP/IP to the database listener.
- JDBC OCI requires Oracle Client, Oracle Net, and OCI native libraries. On Linux it requires shared libraries such as `libocijdbc*.so`; on Windows it requires the corresponding DLLs and library path configuration.

Therefore, JDBC Thin can share the same JAR across supported OS/CPUs, whereas OCI must verify the native client version, OS, architecture, and library path. This is why driver type belongs in the matrix alongside JAR version.

### Do Not Confuse Driver Major Version with JDK Major Version

The number `26` in a driver or database product line does not automatically mean the driver is certified for JDK 26. Oracle Database 26 documentation separates two matrices:

1. The JDBC driver version vs. database server version matrix.
2. The driver JAR vs. supported JDK versions matrix.

In the referenced documentation tables, the JDBC 26.x line is listed as compatible with database 26.x, 21.x, and 19.x; the JAR/JDK table specifically lists supported JDKs for `ojdbc17.jar`, `ojdbc11.jar`, and `ojdbc8.jar`. Therefore, always read the exact JDK compatibility table and latest release notes for the driver artifact in use; never infer JDK support from the driver or database version number.

For instance, the Oracle JAR/JDK table referenced here lists `ojdbc17.jar` for JDK 17, 19, and 21; it does not list JDK 26. Do not assume JDK 26 certification from the name JDBC 26.x. Check the documentation of the exact driver release your project deploys and request vendor confirmation if JDK 26 does not yet appear in the compatibility matrix.

## 9. Verifying Driver Versions at Runtime

Do not rely solely on dependency names in build files. Read metadata from a live JDBC connection:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public final class JdbcVersionInfo {
    public static void printJdbcVersions(Connection connection)
            throws SQLException {
        DatabaseMetaData metadata = connection.getMetaData();

        System.out.println("driver = " + metadata.getDriverName());
        System.out.println("driver.version = " + metadata.getDriverVersion());
        System.out.println("driver.major = " + metadata.getDriverMajorVersion());
        System.out.println("driver.minor = " + metadata.getDriverMinorVersion());
        System.out.println("database = " + metadata.getDatabaseProductName());
        System.out.println("database.version = "
                + metadata.getDatabaseProductVersion());
    }
}
```

Record at least:

- Driver name, version, and major/minor version.
- Database product name and server version.
- JDK vendor, version, and build.
- OS, OS version, and CPU architecture.
- Connection type (Thin/OCI or matching native mode).
- TLS version, authentication mechanism, and extensions used by the application.

If multiple driver versions coexist on the classpath, runtime metadata reveals which driver was actually loaded. In diagnostics, you can also inspect class origin via `Class.getProtectionDomain().getCodeSource()`, though business logic must never depend on JAR file paths.

## 10. Building a Driver Test Matrix

For JDBC, minimum axes should include:

| Axis | Example Values | Question to Confirm |
|---|---|---|
| JDK | Supported JDK 26 update/build | Does the driver support this JDK release? |
| Driver artifact | Specific JAR version | Is this the vendor-recommended/certified artifact? |
| Database server | Supported server versions | Are driver and server interoperable? |
| OS/CPU | Windows x64, Linux x64, Linux AArch64 | Are there native clients or platform-specific dependencies? |
| Connection mode | Thin, OCI, or native mode | Which client libraries and environment variables are needed? |
| TLS/authentication | TLS config, wallet, Kerberos, or actual auth scheme | Do handshake and authentication succeed? |
| Feature usage | Batch, LOB, JSON, generated keys, stored procedures | Are the features used by the app supported? |

You do not need to test every historical driver version. Select at minimum:

- The oldest driver version still supported by the product.
- The currently approved or recommended production version.
- The newer version under evaluation for upgrade.
- Any older version maintained for existing customer deployments, if applicable.

When upgrading a driver, run integration tests against a real database server or equivalent environment. Unit tests mocking JDBC cannot validate TLS, authentication, wire protocols, transaction semantics, or native library loading.

## 11. Designing the OS × CPU × Locale × Driver Matrix

A full Cartesian matrix explodes quickly. For example, 4 OSes, 2 architectures, 5 locales, and 3 driver versions already produce 120 combinations before counting JDK builds and database versions.

Use tiered coverage:

**Tier 1 – Release blocking**

- All officially supported OS/CPU targets.
- Production JDK vendor and build.
- Primary market locales and `Locale.ROOT`.
- Approved production driver version.
- Native dependencies verified on each target architecture.

**Tier 2 – Compatibility**

- Additional OS versions still within support windows.
- Secondary market locales.
- Oldest supported driver version and candidate upgrade version.
- Next JDK update/build prior to rollout.

**Tier 3 – Pairwise or scheduled**

- Less common yet supported combinations.
- Uncommon locale and OS pairings.
- Infrequent driver/database combinations.
- Executed periodically or ahead of major releases.

Pairwise testing reduces combination counts, but never replaces testing known high-risk combinations. For instance, if OCI has native libraries on both Linux x64 and Windows x64, test both platforms explicitly; never treat a pairwise pass on one platform as proof for the other architecture.

Sample compact matrix:

| Job | OS | CPU | JDK | Locale | Driver |
|---|---|---|---|---|---|
| A | Windows 11 | x64 | JDK 26 | vi-VN, en-US | JDBC Thin production |
| B | Linux RHEL 9 | x64 | JDK 26 | vi-VN, de-DE | JDBC Thin production |
| C | Linux RHEL 9 | AArch64 | JDK 26 | en-US | JDBC Thin production |
| D | macOS 14 | AArch64 | JDK 26 | ja-JP | Driver/dev integration |
| E | Linux RHEL 9 | x64 | JDK 26 | vi-VN | OCI + matching Oracle Client |
| F | Windows 11 | x64 | JDK 26 | en-US | OCI + matching Oracle Client |

This is a design illustration, not a claim that every row above shares a single vendor certification. Before using any combination as a release gate, check each OS/CPU against the JDK and driver vendor certification matrices.

## 12. Compile, Smoke, and Integration Testing

A well-structured pipeline separates three test levels:

### Compile Test

Confirm sources, APIs, and dependencies compile against the target Java release:

```bash
javac --release 26 -Xlint:all -d out @sources.txt
```

With Maven/Gradle, configure toolchains and release targets consistently; pin plugin/compiler and dependency versions so jobs do not resolve diverging versions.

### Runtime Smoke Test

Run on each target OS/CPU:

- The JVM starts cleanly.
- Classpath/module path and native libraries load.
- Locale, timezone, and charset are recorded as expected.
- Basic file access, process creation, sockets, and TLS operate properly.
- The application starts, passes health checks, and shuts down cleanly.

### Integration Test

Exercise real integration flows:

- Database connections using the exact driver version.
- Authentication, queries, transaction commits/rollbacks.
- Prepared statements, batching, LOB/JSON, or stored procedures if used.
- TLS, certificates, wallets, and connection pooling.
- Locale-sensitive data parsing/formatting for target markets.
- File I/O with Unicode names and OS-specific paths.
- Native library calls and error handling on every architecture.

A compile job does not substitute for a smoke test, and a smoke test does not substitute for integration tests.

## 13. Capturing an Environment Fingerprint to Reproduce Bugs

Every CI run should store environment metadata. Without knowing the exact JDK, driver, and locale involved, diagnosing discrepancies between developer machines, CI, and production is very difficult.

Record:

```text
JDK vendor/version/build
OS name/version
CPU architecture
Container image digest
Locale FORMAT/DISPLAY
Timezone
Default charset
Driver artifact/version
Database product/version
Native client version
Test suite commit/build id
```

Never write passwords, access tokens, JDBC URLs containing credentials, or sensitive connection strings into CI artifacts. Record only service names, driver types, versions, and diagnostic metadata.

For containers, pin base images by immutable digest when exact reproducibility is needed. Tags such as `latest` or `jdk26` can move to different images over time. For drivers, lock dependency versions and checksums per organizational artifact policies.

## 14. Changes That Require Rerunning Matrix Cells

| Change | Tests to Rerun |
|---|---|
| JDK 26 update/build upgrade | Compile, smoke, locale, driver integration, and native tests |
| Switching JDK vendor | Entire critical runtime compatibility matrix |
| Moving from x64 to AArch64 | Native libraries, native drivers, performance smoke, and integration tests |
| Upgrading OS or base container image | Smoke, file/process/network/TLS, and native library loading |
| Upgrading JDBC driver | JDK/database compatibility, queries, transactions, TLS, and connection pooling |
| Upgrading database server | Driver/server interoperability and feature integration |
| Changing locale provider or `java.locale.providers` | Formatting, parsing, collation, and default locale tests |
| Building a new `jlink` image | Locale modules, service providers, native modules, and startup |
| Updating native client or shared library | Loading/linking, ABI, integration, and shutdown |
| Updating timezone database or OS locale config | Date/time, DST, and locale-dependent tests |

Do not rerun the entire matrix for unrelated changes, but do rerun every intersection a change can affect. For instance, upgrading a JDBC OCI client requires retesting the OS/CPU native matrix; updating locale data requires rerunning locale tests on the actual packaged runtime image.

## 15. Pre-Release Checklist

- [ ] Production JDK 26 vendor and build are identified.
- [ ] OS and CPU are cross-checked against that exact vendor's supported/certified configurations.
- [ ] `--release` compile target is distinguished from runtime OS/CPU testing.
- [ ] Native library artifacts are confirmed for every target architecture.
- [ ] Locale provider, locale data, and `jdk.localedata` module presence are verified.
- [ ] Market locales, `Locale.ROOT`, timezone, and charset are tested independently.
- [ ] Configurations relying on legacy `COMPAT`/`JRE` locale providers are removed.
- [ ] Driver type is recorded explicitly: JDBC Thin, OCI, browser, GPU, or native driver.
- [ ] Actual loaded driver version is verified at runtime.
- [ ] Driver compatibility is checked against JDK, database/server, OS, and CPU matrices.
- [ ] Integration tests run in a real or production-equivalent environment.
- [ ] Environment fingerprint and artifact versions are archived per CI job.
- [ ] Matrix re-run triggers are defined for JDK, OS, locale, and driver upgrades.

## References

1. [Oracle JDK 26 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk26certconfig.html)
2. [Oracle JDK 26 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html)
3. [Oracle Java SE 26 – LocaleServiceProvider API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html)
4. [Oracle Java SE 26 – javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
5. [Oracle Database 26 – JDBC Getting Started and Compatibility](https://docs.oracle.com/en/database/oracle/oracle-database/26/jjdbc/JDBC-getting-started.html)
6. [Oracle Java SE 26 – Internationalization Overview](https://docs.oracle.com/en/java/javase/26/intl/internationalization-overview.html)
