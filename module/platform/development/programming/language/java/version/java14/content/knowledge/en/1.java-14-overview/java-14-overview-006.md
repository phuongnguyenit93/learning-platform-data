# Looking Up API Contracts and Platform Support Scope

> **Scope and currency (11/2026):** This lesson sits within the Java 14 topic, yet uses lookup methods that remain valid for modern Java. Java 14 is an old **non-LTS** release and is no longer suitable for new deployment projects. As of November 2026, Oracle lists Java 27 as the latest release and Java 25 as the latest LTS. Java 14 documentation is used only to verify legacy compatibility requirements; for current products, choose a vendor-maintained JDK and read the specification of that exact release.

## 1. What must you find?

Whenever you want to use a Java API, a developer needs to verify:

1. **API contract:** Method signature, parameters, return value, input preconditions, exceptions, edge-case behavior, and thread-safety guarantees.
2. **Version:** In which release was the API added, is it included in the product's minimum Java version, is it deprecated/removed, or is it in preview?
3. **Platform boundary:** Is it standard Java SE, a JDK-specific API, Android SDK, Jakarta EE, or a third-party library?
4. **Target environment:** Does the runtime include the required module? Which JDK vendor? Which OS and CPU architectures are supported? Does the functionality depend on the filesystem, permissions, or native libraries?
5. **Evidence:** Official documentation for the target release, compilation results with `--release`, and test results on the actual runtime.

**IDE autocomplete suggesting a method name is not proof that the API exists in Java 14 or runs on every platform.**

## 2. Reading the "contract" in Javadoc

An API contract is the **publicly specified** behavior that callers can rely on. When opening a Javadoc page, check:

| Documentation section | What to verify |
| --- | --- |
| **Module / Package / Class / Method** | Exact module, class, and overload (same name with different parameters may have different contracts). |
| **Signature** | Visibility, static/instance, parameter types, generics, return type, and declared exceptions. |
| **Description / Parameters / Returns** | Input constraints, `null` handling, meaning of the return value, preconditions, and specific guarantees. |
| **Throws** | When exceptions occur, and which cases the application must catch or handle. |
| **Since** | In which release the API first appeared; this milestone does not guarantee every environment supports it or that the API remained unchanged in newer releases. |
| **Deprecated / forRemoval** | Do not default to using it in new code; look up the reason, version, and current replacement. |
| **API Note / Implementation Requirements / Implementation Note** | Distinguish usage guidance, requirements for all implementations, and details of a specific implementation. |
| **Specified by / Overrides** | Contract on the interface/superclass that the method must obey. |

For example, `Path.of("logs", "app.log")` constructs a `Path` object via the filesystem provider; it **does not create a file** and **does not guarantee** that its string representation uses the same separator across all operating systems. `Files.move(..., ATOMIC_MOVE)` may throw `AtomicMoveNotSupportedException` if the filesystem does not support atomic operations. Both details are part of the contract you must read before designing the program.

For language syntax and semantics, use the **Java Language Specification (JLS)**; for VM model and bytecode, use the **Java Virtual Machine Specification (JVMS)**; for API behavior, use the **Javadoc API Specification**; for `javac`, `jdeps`, or `jlink`, use the **JDK Tool Specifications**. JEPs explain changes and feature status, but do not replace the API documentation of a specific release.

## 3. Support scope has multiple dimensions

| Dimension | Verification question | Primary source |
| --- | --- | --- |
| Language / bytecode | Do syntax and class files fit the minimum Java version? | JLS/JVMS, `javac --release`. |
| Java SE API | Is the class/method in Java SE for the target release? | Release-specific Javadoc. |
| JDK-specific API | Is the API in a `jdk.*` module or implementation-specific? | JDK branch of Javadoc, vendor docs. |
| Runtime modules | Are required modules present in the packaged runtime image? | `java --list-modules`, `java --describe-module`, `jlink` config. |
| Vendor and updates | What are the JDK binary, security updates, and support lifecycle? | Vendor release notes and support roadmap. |
| OS / CPU | Is the exact Linux/Windows/macOS version, x64/AArch64 certified? | Certified System Configurations for the **exact vendor + JDK release**. |
| Environment capabilities | Are file permissions, devices, GUI, TLS, filesystem features, native libs available? | Javadoc, OS/provider docs, and actual tests. |
| Other platforms | Do Android/Jakarta EE/dependencies have separate contracts? | Android API level, Jakarta specs, library documentation. |

Java SE provides modules such as `java.base`, `java.net.http`, and `java.sql`. The JDK also includes modules like `jdk.jdeps`, `jdk.jlink`, and other utilities; JDK-specific modules are not automatically part of every Java SE implementation's contract. Do not infer an API solely from its package name; check the **module and Java SE/JDK section** of the Javadoc.

Cross-platform bytecode portability does not make every API uniformly available everywhere. OS, CPU, container, filesystem provider, permissions, and packaged modules can all affect behavior.

## 4. Practical lookup workflow

### Step 1 — Identify the exact target to support

Write down the minimum Java release, JDK used for building, actual JDK used at runtime, vendor/update, OS/CPU, container, and library dependencies. Run:

```bash
java --version
javac --version
javac --help
java --list-modules
```

`java --version` in the terminal may differ from Gradle/Maven's Java toolchain and from the production runtime. Check those environments separately. `javac --help` shows whether the current compiler supports the target release of `--release`.

### Step 2 — Open the exact release API documentation

- [Javadoc Java SE 14 / JDK 14](https://docs.oracle.com/en/java/javase/14/docs/api/index.html) — check Java 14 compatibility.
- [Javadoc Java SE 25 / JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/index.html) — a current LTS release.
- [Javadoc Java SE 27 / JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/index.html) — the latest Java SE release at the time of writing.

Look up the **full name** including package and method, confirm the exact overload, and read `Since`, `Throws`, preconditions, and provider notes. If Java 14 compatibility is required, you must check **Javadoc 14**; if writing a new application, use the documentation of the JDK your project currently selects.

### Step 3 — Check stability and lifecycle

Review the **Deprecated API**, **Preview API**, and **New API** lists (when provided by the release docs), along with release notes. Do not rely on internal/unexported APIs, old experimental APIs, or workarounds bypassing encapsulation for production code. `@since 11` only tells when it appeared; it does not prove the API has not been deprecated, nor does it promise support across every OS.

### Step 4 — Check the module

For example, `java.net.http.HttpClient` belongs to `java.net.http`:

```bash
java --describe-module java.net.http
java --list-modules
```

Modular code using `module-info.java` must declare `requires java.net.http;` if it depends on this module. With a runtime built via `jlink`, verify the actual modules included in the image; the full JDK on a developer machine may contain more modules than the packaged application.

### Step 5 — Cross-check OS, CPU, and environment

Consult the vendor's **certified/supported system configurations** matrix, picking the exact JDK release and OS version; for example, [Oracle JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html). Do not apply Oracle JDK's support claims to every other OpenJDK vendor. In container environments, also examine the base image, libc, filesystem mounts, permissions, networking, and headless/GUI requirements.

### Step 6 — Lock the API to the target Java release at compile time

When the compiler supports the required release:

```bash
javac --release 14 PortablePath.java
```

`--release` checks syntax, class file format, **and the public API set of the target Java release**. By contrast, `--source 14 --target 14` on a modern compiler does not automatically prevent calling APIs added only in newer Java releases. If the current `javac` does not support `--release 14`, use an appropriate toolchain to verify compatibility instead of skipping the check.

You can assist dependency auditing with:

```bash
jdeps --jdk-internals app.jar
jdeprscan app.jar
```

`jdeps` helps detect dependencies on JDK internal APIs; `jdeprscan` helps scan for deprecated APIs. These commands do not replace compiling against the target release and running functional tests in the target environment.

### Step 7 — Run tests across the committed matrix

Run CI/integration tests across the combinations of JDK vendor × update × OS × CPU that the product intends to support. Check file paths, permissions, filesystem case sensitivity, locale/timezone, TLS, native libraries, memory limits, and headless execution. Record the reference docs, lookup date, and test results; when upgrading the JDK or OS, re-evaluate the affected areas.

## 5. Example 1 — `Path.of`: present in Java 14 and still valid

The Java 14 Javadoc page for `java.nio.file.Path.of(String, String...)` lists **Since: 11**. This API exists in Java 14 and remains useful in modern JDKs. It creates an abstract path from components without accessing or creating a file.

Save the code in `PortablePath.java`:

```java
import java.nio.file.Path;

public class PortablePath {
    public static void main(String[] args) {
        Path file = Path.of("reports", "2026", "summary.txt");
        System.out.println(file.getNameCount());
        System.out.println(file.getFileName());
    }
}
```

```bash
javac --release 14 PortablePath.java
java PortablePath
```

Run the commands on a JDK compiler supporting target 14. **Exact stdout:**

```text
3
summary.txt
```

There are three name elements; the last element is `summary.txt`. If printing `file` directly, how separators appear may vary across providers/OSes. In the Javadoc, do not overlook `InvalidPathException` or the note that joining strings is **provider-dependent**. When proceeding with `Files.*` operations, also check I/O exceptions and permissions.

Documentation: https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/nio/file/Path.html

## 6. Example 2 — `HexFormat`: stable today, absent in Java 14

`java.util.HexFormat` was introduced in **Java 17**, according to the Javadoc (Since: 17). This code runs on an appropriate Java 17+, but it is not an API available in Java 14.

File `HexApi.java`:

```java
import java.util.HexFormat;

public class HexApi {
    public static void main(String[] args) {
        byte[] bytes = {0x0A, (byte) 0xFF};
        System.out.println(HexFormat.of().formatHex(bytes));
    }
}
```

```bash
javac --release 17 HexApi.java
java HexApi
```

**Exact stdout:**

```text
0aff
```

If the compiler supports `--release 14`, running `javac --release 14 HexApi.java` will **report an error** because `java.util.HexFormat` is not found in the Java 14 API. This catches compatibility gaps right at compile time. For a project requiring Java 14, use a solution available in the target release or raise the minimum version via an approved engineering decision; do not use internal APIs as a workaround.

Documentation: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html

## 7. Example 3 — API exists, but capability depends on the filesystem

`FileStore.supportsFileAttributeView("posix")` checks whether the current file store supports the POSIX file attribute view; the answer depends on the actual implementation and cannot be assumed solely from the OS name.

File `CapabilityCheck.java`:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

public class CapabilityCheck {
    public static void main(String[] args) throws IOException {
        FileStore store = Files.getFileStore(Path.of("."));
        boolean supported = store.supportsFileAttributeView("posix");
        System.out.println(supported);
    }
}
```

```bash
javac --release 17 CapabilityCheck.java
java CapabilityCheck
```

**Stdout may be `true` or `false`** depending on the filesystem/provider. Querying the file store can throw `IOException`; attribute view support also does not imply permission to perform operations. Do not assert a fixed stdout value for this example.

Similarly, when calling `Files.move` with `StandardCopyOption.ATOMIC_MOVE`, anticipate `AtomicMoveNotSupportedException` if the filesystem does not provide atomic guarantees. The right approach is to inspect each operation's contract and handle documented results and exceptions.

## 8. Avoid confusing Java SE, Android, Jakarta, and native platforms

**Java SE/JDK:** The Java SE API set resides in specified modules; JDK tools and APIs have their own scope. A runtime image built with `jlink` may omit certain modules even though the build machine has a full JDK.

**Android:** The compiler's Java version does not mean Android includes every Java SE class/method. Check the Android API level, `minSdk`, `compileSdk`, core library support, and per-API docs: https://developer.android.com/build/jdks.

**Jakarta EE/Spring/other dependencies:** Each framework/library has its own versions and contracts. Verify actual artifacts, dependency versions, and compatible runtime containers/servers rather than assuming the library comes with the JDK.

**OS/CPU/native:** Bytecode is generally portable, yet JDK binaries, JNI/native libraries, headless environments, filesystems, network ports, certificates, and permissions still differ. Conclude "supported" only for combinations backed by vendor documentation and corresponding tests.

## 9. Template for recording an API usage decision in code review

| Field | Example for `Path.of` |
| --- | --- |
| Purpose | Construct a relative path on the default filesystem. |
| API and module | `java.nio.file.Path.of(String, String...)` / `java.base`. |
| Contract | Joins path components; may throw `InvalidPathException`; does not create a file. |
| Release containing API | Java 11+; Java 14 docs confirm availability. |
| Deployment runtime | Record vendor, Java feature/update version, actual OS/CPU; use a still-maintained release. |
| Platform conditions | Separator/path format follows provider; file operations depend on permissions and filesystem. |
| Evidence | Release-matching Javadoc, `--release` compilation result, and tests on committed platforms. |

## 10. Common mistakes

1. **Checking the wrong Javadoc version:** search results may lead to Java 8, 14, or 27; always check the release header.
2. **Relying on `Since` to conclude universal support:** when an API was introduced says nothing about OS/CPU, permissions, or vendor.
3. **Reading only the signature:** missing `Throws`, `null` handling, deprecation status, and provider conditions.
4. **Using `--source`/`--target` instead of `--release`:** can accidentally call APIs introduced after the minimum Java version.
5. **Assuming "runs on my machine" is enough:** test on the target environment, especially filesystems, native code, and containers.
6. **Treating old preview/incubating APIs as stable contracts:** choose only public APIs guaranteed by the deployed release's documentation.
7. **Confusing Android/Jakarta with Java SE:** verify each SDK/framework/dependency against its own contract.
8. **Confusing "API exists" with "Java version still gets patches":** Java 14 serves as a compatibility baseline, not a maintenance choice for new projects.

## 11. Self-check

**Q1.** A product must support Java 14 APIs, and a PR adds `HexFormat.of()`. Should it be merged under current requirements?

**A:** No, because `HexFormat` only appeared in 17. Verify the Javadoc, compile with `--release 14`, and either adjust the API strategy or update the approved baseline.

**Q2.** `Files.move(..., ATOMIC_MOVE)` compiles but fails on a filesystem without atomic move support. Does this contradict Java SE?

**A:** No; `AtomicMoveNotSupportedException` is part of the contract. The application must handle it or propose an appropriate alternative.

**Q3.** The application runs on a full JDK but reports a missing module on a stripped-down runtime.

**A:** Check `java --list-modules`, `module-info.java`, `jlink` configuration, and application dependencies. Checking Javadoc is only one step; it does not prove the module exists in the runtime image.

**Q4.** JDK 25 has a class you need. Does that mean every Android device has it too?

**A:** No. Android has its own API levels and core libraries; consult Android documentation for your target API level and `minSdk`.

## 12. Official sources

- [Java 14 API Specification](https://docs.oracle.com/en/java/javase/14/docs/api/index.html), [Java 25 API Specification](https://docs.oracle.com/en/java/javase/25/docs/api/index.html), [Java 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/index.html).
- [Java Language & VM Specifications](https://docs.oracle.com/javase/specs/).
- [JDK 27 javac command specification](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html), especially the `--release` section.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) for vendor maintenance timelines.
- [Oracle JDK 27 Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk27certconfig.html) to cross-check specific OS/CPU pairs.
- [Android: Java versions in Android builds](https://developer.android.com/build/jdks).

**Closing rule:** Every support conclusion must include **API + contract + Java version + platform/vendor + test evidence**. Clearly separate Java 14 compatibility from choosing a still-maintained Java version at deployment time.