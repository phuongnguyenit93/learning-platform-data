# Running a Verification Matrix Across Selected Modern JDKs and Documenting Version-Dependent Behavior

## 1. Exercise Objective

A program running successfully on one JDK does not prove it behaves identically across all modern JDKs. Some characteristics are **guaranteed by API contracts**, while others depend on JDK version, vendor, operating system, module configuration, class loader, network, or startup flags.

In the **Integrated Practice** chapter of the Java 18 module, we build a **reproducible verification matrix** for topics that remain relevant: UTF-8 by default, Simple Web Server, Javadoc snippets, `InetAddress` resolver SPI, reflection, and `MethodHandle`. The focus is on **executing across selected JDKs, preserving evidence, and writing properly scoped conclusions**.

After this lesson, you will be able to:

1. Select at least two modern JDKs and accurately record each JDK's version, vendor, and invocation path.
2. Separate **contractual expectations** from **actually measured results**.
3. Run identical tests in a fresh JVM per version while controlling environment variables.
4. Diagnose differences caused by APIs, modules, OS, class loaders, caches, or JDK policies.
5. Produce a report table with `PASS`, `FAIL`, `SKIP` statuses and explicitly document which behaviors are **version- or configuration-dependent**.

**Note on evidence:** Outputs shown in this lesson are illustrative or expected patterns for comparison. This guide does not claim to have executed commands on your machine. Only mark `PASS` after collecting real results from the corresponding JDK.

## 2. Selecting the JDK Matrix and Fixing Test Conditions

A manageable pairing is **JDK 21** and **JDK 25**; you may add any newer JDK installed in your environment. These two JDKs let you verify Java 18-era APIs across distinct modern runtimes.

| Comparison Axis | Configuration A | Configuration B | Configuration C (if available) |
| --- | --- | --- | --- |
| Runtime | JDK 21 | JDK 25 | Another installed modern JDK |
| Vendor | Record from `java -version` | Record from `java -version` | Record from `java -version` |
| Operating system | Keep identical if possible | Keep identical if possible | Note difference if any |
| `JAVA_HOME` / `java` path | Absolute path A | Absolute path B | Absolute path C |
| `javadoc` / `jwebserver` | Tools from A | Tools from B | Tools from C |
| JVM flags | Record verbatim | Keep equivalent or note differences | Record verbatim |
| Module/class path | Same fixture | Same fixture | Same fixture |

JDK 21 and JDK 25 are **illustrative selections**, not rigid requirements. If only one JDK is installed, you can still run the tests, though you cannot draw cross-version conclusions. Mark the remaining column as `SKIP: JDK_NOT_INSTALLED`.

For a valid comparison, hold these constant:

- **Same source code and input data**, including test file encoding.
- **Same libraries and packaging**; avoid accidentally putting a provider on one run's classpath and omitting it from another.
- **Same execution mode**: classpath or module path, HTTP configuration, with or without proxy.
- **Fresh JVM** for tests observing resolver initialization or caches; never assume mid-run config changes take effect.
- **Exact version details**: record not just "Java 21", but vendor, build, and flags whenever they could affect results.

For environment-sensitive tests, observing different outputs on two JDKs is **not enough** to claim an API change. Inspect the remaining variables first.

### Collecting Metadata Before Running

Linux/macOS example—replace the illustrative paths with your actual JDK paths:

~~~bash
/opt/jdks/jdk-21/bin/java -version
/opt/jdks/jdk-25/bin/java -version

/opt/jdks/jdk-21/bin/java -XshowSettings:properties -version
/opt/jdks/jdk-25/bin/java -XshowSettings:properties -version
~~~

On Windows PowerShell:

~~~powershell
& 'C:\jdks\jdk-21\bin\java.exe' -version
& 'C:\jdks\jdk-25\bin\java.exe' -version

& 'C:\jdks\jdk-21\bin\java.exe' -XshowSettings:properties -version
& 'C:\jdks\jdk-25\bin\java.exe' -XshowSettings:properties -version
~~~

From the output, record at least `java.version`, `java.vendor`, `java.vm.name`, `os.name`, and `file.encoding`. `-XshowSettings:properties` is for inspecting JVM settings; do not dump every system property into public reports, as some properties may contain internal paths.

**Tool alignment check:** When testing `javadoc` or `jwebserver`, invoke the executable from **the same JDK directory** as that matrix row's `java`. Using `java` from JDK 25 while `javadoc` on `PATH` comes from JDK 21 invalidates the comparison.

## 3. Designing the Matrix: Stable Contracts vs. Environment-Dependent Variables

Before running, classify expectations:

| Verification ID | Topic | Applicable Contract Expectation | Potential Variations to Record |
| --- | --- | --- | --- |
| E01 | UTF-8 by default | On JDK 18+, default is UTF-8 under standard config | Encoding flags, compatibility settings, environment, source encoding |
| E02 | Reading Unicode | Explicit read/write with `StandardCharsets.UTF_8` is stable | Input files, default charset if default decoder is used |
| E03 | Simple Web Server | `jwebserver` can serve local static files | Port in use, missing tool/module in distribution, network policy |
| E04 | Javadoc snippets | `{@snippet}` is supported by modern doclets | HTML layout, Javadoc options, build warnings |
| E05 | `InetAddress` | Name lookup API remains available | IPv4/IPv6, DNS, hosts file, caching, network |
| E06 | Resolver SPI | Discovers `InetAddressResolverProvider` via JDK service mechanism | Class path, module resolution, system loader, initialization timing |
| E07 | Reflection: non-writable fields | `static final` and record `final` fields cannot be written via deep reflection | Access/module rules may change which stage reports failure |
| E08 | Reflection: ordinary instance `final` | Verify observed behavior under the active JDK's contract | Final-field mutation policy, flags, warnings, modules |
| E09 | MethodHandle `asCollector` | Collector type accepts a fixed element count | Mismatched `MethodType` or call-site types cause errors |
| E10 | Target method exceptions | `Method.invoke` wraps target exceptions; `invokeExact` propagates directly | Custom application adapters or handlers |

Rows listing "variations" do not imply the two JDKs will definitely differ. They are **variables to observe** before drawing conclusions. If results match, record "no difference observed under tested configuration" rather than generalizing to "all JDKs behave identically".

## 4. Writing a Self-Contained Java Probe Program

`MatrixProbe.java` below uses only public JDK APIs and requires no external libraries. It checks encoding, local name resolution, reflective field write boundaries, collector types, and exception propagation differences from a target method.

~~~java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.net.InetAddress;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class MatrixProbe {

    private static final int FIXED = 7;

    private record Snapshot(int value) {}

    private static final class OrdinaryFinal {
        private final int value;
        OrdinaryFinal(int value) {
            this.value = value;
        }
    }

    @FunctionalInterface
    interface CheckedTest {
        void execute() throws Throwable;
    }

    static void test(String id, CheckedTest action) {
        try {
            action.execute();
            System.out.println(id + "=PASS");
        } catch (VirtualMachineError | ThreadDeath fatal) {
            throw fatal;
        } catch (Throwable error) {
            System.out.println(id + "=FAIL "
                    + error.getClass().getName()
                    + ": " + error.getMessage());
        }
    }

    public static void main(String[] args) {
        System.out.println("java.version="
                + System.getProperty("java.version"));
        System.out.println("java.vendor="
                + System.getProperty("java.vendor"));
        System.out.println("java.vm.name="
                + System.getProperty("java.vm.name"));
        System.out.println("os.name="
                + System.getProperty("os.name"));
        System.out.println("file.encoding="
                + System.getProperty("file.encoding"));
        System.out.println("native.encoding="
                + System.getProperty("native.encoding"));
        System.out.println("defaultCharset="
                + Charset.defaultCharset());

        test("E01_E02_ENCODING", MatrixProbe::checkEncoding);
        test("E05_LOCALHOST", MatrixProbe::checkLocalhost);
        test("E07_STATIC_FINAL", MatrixProbe::checkStaticFinal);
        test("E07_RECORD_FINAL", MatrixProbe::checkRecordFinal);
        test("E08_ORDINARY_FINAL", MatrixProbe::observeOrdinaryFinal);
        test("E09_COLLECTOR", MatrixProbe::checkCollector);
        test("E10_EXCEPTION_PATH", MatrixProbe::checkExceptionPath);
    }

    static void checkEncoding() throws Exception {
        String expected = "Tiếng Việt: học Java";
        byte[] utf8 = expected.getBytes(StandardCharsets.UTF_8);

        try (InputStreamReader reader = new InputStreamReader(
                new ByteArrayInputStream(utf8))) {
            char[] buffer = new char[expected.length() + 8];
            int count = reader.read(buffer);
            String decoded = new String(buffer, 0, count);
            System.out.println("decodedWithDefault=" + decoded);
            System.out.println("roundTripWithDefault="
                    + expected.equals(decoded));
        }

        String explicit = new String(utf8, StandardCharsets.UTF_8);
        if (!expected.equals(explicit)) {
            throw new AssertionError("Explicit UTF-8 roundtrip failed");
        }
    }

    static void checkLocalhost() throws Exception {
        InetAddress[] addresses = InetAddress.getAllByName("localhost");
        if (addresses.length == 0) {
            throw new AssertionError("localhost returned no addresses");
        }
        System.out.println("localhost=" + Arrays.toString(addresses));
    }

    static void checkStaticFinal() throws Exception {
        Field field = MatrixProbe.class.getDeclaredField("FIXED");
        field.trySetAccessible();
        try {
            field.setInt(null, 8);
            throw new AssertionError("static final unexpectedly writable");
        } catch (IllegalAccessException expected) {
            System.out.println("staticFinal=WRITE_DENIED");
        }
    }

    static void checkRecordFinal() throws Exception {
        Field field = Snapshot.class.getDeclaredField("value");
        field.trySetAccessible();
        try {
            field.setInt(new Snapshot(3), 4);
            throw new AssertionError("record final unexpectedly writable");
        } catch (IllegalAccessException expected) {
            System.out.println("recordFinal=WRITE_DENIED");
        }
    }

    static void observeOrdinaryFinal() throws Exception {
        // Compatibility observation only, NOT a technique for mutating
        // object state in production code.
        Field field = OrdinaryFinal.class.getDeclaredField("value");
        OrdinaryFinal item = new OrdinaryFinal(1);
        boolean opened = field.trySetAccessible();
        System.out.println("ordinaryFinal.accessOpened=" + opened);

        if (!opened) {
            System.out.println("ordinaryFinal.result=ACCESS_DENIED");
            return;
        }

        try {
            field.setInt(item, 2);
            System.out.println("ordinaryFinal.result=WRITE_ACCEPTED");
        } catch (IllegalAccessException ex) {
            System.out.println("ordinaryFinal.result=WRITE_DENIED");
        }
    }

    static int sum(int[] values) {
        return Arrays.stream(values).sum();
    }

    static void checkCollector() throws Throwable {
        MethodHandle target = MethodHandles.lookup().findStatic(
                MatrixProbe.class, "sum",
                MethodType.methodType(int.class, int[].class));

        MethodHandle collect3 = target.asCollector(int[].class, 3);
        System.out.println("collector.type=" + collect3.type());

        int result = (int) collect3.invokeExact(1, 2, 3);
        if (result != 6) {
            throw new AssertionError("Wrong collected result: " + result);
        }

        try {
            int unexpected = (int) collect3.invokeExact(1, 2);
            throw new AssertionError("Wrong arity accepted: " + unexpected);
        } catch (WrongMethodTypeException expected) {
            System.out.println("collector.wrongArity=REJECTED");
        }
    }

    public static String fail(String value) throws IOException {
        throw new IOException("target-marker");
    }

    static void checkExceptionPath() throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findStatic(
                MatrixProbe.class, "fail",
                MethodType.methodType(String.class, String.class));

        try {
            String unexpected = (String) handle.invokeExact("x");
            throw new AssertionError("Target did not throw: " + unexpected);
        } catch (IOException expected) {
            System.out.println("handle.exception="
                    + expected.getClass().getSimpleName());
        }

        Method reflection = MatrixProbe.class.getMethod(
                "fail", String.class);
        try {
            reflection.invoke(null, "x");
            throw new AssertionError("Target did not throw");
        } catch (InvocationTargetException wrapper) {
            if (!(wrapper.getCause() instanceof IOException)) {
                throw new AssertionError(
                        "Wrong reflective cause", wrapper);
            }
            System.out.println("reflection.exception="
                    + wrapper.getClass().getSimpleName());
            System.out.println("reflection.cause="
                    + wrapper.getCause().getClass().getSimpleName());
        }
    }
}
~~~

### Why Is the Probe Written This Way?

- `checkEncoding()` contrasts the **default** decoder against explicit `StandardCharsets.UTF_8`.
- `checkLocalhost()` records actual addresses without **forcing** identical IPv4/IPv6 ordering across machines.
- Both `E07` checks verify write restrictions on **`static final`** and **record component fields** via `Field.setInt`.
- `E08` merely **observes** mutating an ordinary class's `final` instance field; the outcome can depend on JDK policy. It does not read the field afterward to test JIT constant folding, because mutating `final` fields post-construction is not a sound basis for stable logic.
- `E09` checks that `asCollector` gathers exactly three elements into `int[]`, and tests a call site with the wrong arity.
- `E10` demonstrates that target exceptions propagate directly through `MethodHandle.invokeExact` and are wrapped by `Method.invoke`.

A printed `PASS` only means **the sub-test completed without an unexpected exception**. For example, `E08_ORDINARY_FINAL=PASS` still requires reading `ordinaryFinal.result=...` to know which policy was observed. Likewise, `roundTripWithDefault=false` is an observation requiring flag/charset inspection rather than failing `checkEncoding` automatically.

Do not use this code to mutate `final` fields in production; it is a diagnostic fixture running on a freshly constructed test object.

## 5. Running the Same Source on Each JDK

You can use the Java launcher's **source-file mode** so each JDK compiles the source for its own run, avoiding accidentally executing class files compiled by a newer JDK.

Linux/macOS example:

~~~bash
/opt/jdks/jdk-21/bin/java MatrixProbe.java
/opt/jdks/jdk-25/bin/java MatrixProbe.java
~~~

Windows PowerShell example:

~~~powershell
& 'C:\jdks\jdk-21\bin\java.exe' .\MatrixProbe.java
& 'C:\jdks\jdk-25\bin\java.exe' .\MatrixProbe.java
~~~

These paths are **illustrative**. Replace them with real paths and run the commands inside the directory containing `MatrixProbe.java`. Never select one JDK with `JAVA_HOME` while unknowingly invoking a different `java` on `PATH`.

Save both **stdout** and **stderr** separately for each run. Stderr may contain important warnings, especially for tests touching reflection policies on newer JDKs. If a JDK is not installed or an environment blocks a test, record `SKIP` with the reason rather than guessing `PASS`.

### Interpreting Results Responsibly

Structured **expected output shape**, not a measured transcript:

~~~text
defaultCharset=...
decodedWithDefault=...
roundTripWithDefault=...
E01_E02_ENCODING=PASS
localhost=[...]
E05_LOCALHOST=PASS
staticFinal=WRITE_DENIED
E07_STATIC_FINAL=PASS
recordFinal=WRITE_DENIED
E07_RECORD_FINAL=PASS
ordinaryFinal.accessOpened=...
ordinaryFinal.result=WRITE_ACCEPTED or WRITE_DENIED
E08_ORDINARY_FINAL=PASS
collector.type=(int,int,int)int
collector.wrongArity=REJECTED
E09_COLLECTOR=PASS
handle.exception=IOException
reflection.exception=InvocationTargetException
reflection.cause=IOException
E10_EXCEPTION_PATH=PASS
~~~

On a JDK with standard default-charset configuration from Java 18 onward, `Charset.defaultCharset()` is expected to be UTF-8. If you observe something else, first inspect startup flags, environment, and compatibility settings of that JDK build before concluding the JDK lacks JEP 400 support.

## 6. Verifying the Simple Web Server Tool Separately

`jwebserver` serves **static files** for development and testing. To compare across JDKs, create a single `public` directory with simple content:

~~~text
public/
└── index.html
~~~

Contents of `public/index.html`:

~~~html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Matrix probe</title></head>
<body>jdk-web-test</body>
</html>
~~~

Using one JDK's `jwebserver` executable, start the server in **a separate terminal**:

~~~bash
/opt/jdks/jdk-21/bin/jwebserver -b 127.0.0.1 -p 18080 -d public
~~~

In another terminal, send a GET request:

~~~bash
curl -i http://127.0.0.1:18080/index.html
~~~

After collecting results, stop the server with `Ctrl+C` and **only then** repeat the exact same test with the other JDK's `jwebserver`, using the same directory and port:

~~~bash
/opt/jdks/jdk-25/bin/jwebserver -b 127.0.0.1 -p 18080 -d public
~~~

On Windows, substitute the corresponding executable path such as `C:\jdks\jdk-21\bin\jwebserver.exe`; `-b`, `-p`, and `-d` work identically. If the tool cannot run because the port is busy or the tool is absent from a specific JDK distribution, record **`SKIP/ENVIRONMENT_BLOCKED`**, inspect `jwebserver --help` for that JDK, and choose an appropriate option.

For each run, observe:

1. Does the tool start and bind `127.0.0.1:18080` cleanly?
2. Does GET `/index.html` return a body containing `jdk-web-test`?
3. What are the actual headers and `Content-Type`? Log them for diagnosis, and **do not hard-code tests** on full header strings, header ordering, or log messages.
4. Are there differences between JDKs? If so, separate implementation changes from configuration differences.

Never use Simple Web Server as a reverse proxy or production HTTPS application server; the scope here is local static file serving. Bind loopback `127.0.0.1` to avoid exposing test services to the network.

## 7. Verifying Javadoc Snippets Separately

`{@snippet}` since Java 18 supports structured code blocks in Javadoc. Create `SnippetProbe.java`:

~~~java
/**
 * Illustrative calculation example:
 *
 * {@snippet :
 * int answer = Math.addExact(20, 22);
 * System.out.println(answer);
 * }
 */
public class SnippetProbe {
    public int answer() {
        return 42;
    }
}
~~~

Run **each JDK's `javadoc`** into distinct output directories:

~~~bash
/opt/jdks/jdk-21/bin/javadoc -d docs-21 SnippetProbe.java
/opt/jdks/jdk-25/bin/javadoc -d docs-25 SnippetProbe.java
~~~

Compare the generated `SnippetProbe.html` pages across JDKs. The stable invariant is that the code renders as a valid snippet containing `int answer = ...` and `System.out.println(answer);`.

**Never treat the entire generated HTML as a strict golden file** across two JDKs: DOM structure, CSS classes, formatting, or doclet assets can change across versions. For automated checks, verify semantically that the snippet is present with no doclet errors, and save warnings separately.

Snippets are documentation content; `javadoc` does not prove the snippet code executes successfully. If a snippet must stay synchronized with runnable code, maintain an independent Java test; never mark `PASS` just because Javadoc rendered and assume the snippet logic works.

## 8. Verifying the Resolver SPI Separately in a Fresh JVM

`InetAddress.getAllByName("localhost")` exercises a resolution path, yet **it does not prove a custom provider was selected**. To verify `InetAddressResolverProvider`, implement a provider with observable output and package it properly as a service.

Example fixture `src/demo/MatrixResolverProvider.java`:

~~~java
package demo;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.stream.Stream;

public final class MatrixResolverProvider
        extends InetAddressResolverProvider {

    public MatrixResolverProvider() {}

    @Override
    public String name() {
        return "matrix-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host,
                    InetAddressResolver.LookupPolicy policy)
                    throws UnknownHostException {

                if (host.equalsIgnoreCase("matrix.test")) {
                    System.err.println("[matrix-resolver] " + host);
                    return Stream.of(InetAddress.getByAddress(
                            "matrix.test",
                            new byte[] {127, 0, 0, 1}));
                }
                return builtin.lookupByName(host, policy);
            }

            @Override
            public String lookupByAddress(byte[] address)
                    throws UnknownHostException {
                return builtin.lookupByAddress(address);
            }
        };
    }
}
~~~

This fixture is **intended strictly for a controlled local IPv4 test**. A general-purpose resolver must respect `LookupPolicy`, IPv4/IPv6 selection, reverse lookups, and thread safety under concurrent calls. For non-fixture hostnames, the example delegates to the built-in resolver via `configuration.builtinResolver()`.

Place the service descriptor at:

~~~text
resources/META-INF/services/java.net.spi.InetAddressResolverProvider
~~~

Contents:

~~~text
demo.MatrixResolverProvider
~~~

Create the probe application `DnsProbe.java`:

~~~java
import java.net.InetAddress;
import java.util.Arrays;

public class DnsProbe {
    public static void main(String[] args) throws Exception {
        System.out.println(Arrays.toString(
                InetAddress.getAllByName("matrix.test")));
    }
}
~~~

For a chosen JDK, compile, build a JAR containing both class and service descriptor, and run in a **fresh JVM**. Example commands on Linux/macOS (create the `src` and `resources` folders above first):

~~~bash
mkdir -p build/classes

/opt/jdks/jdk-21/bin/javac \
    -d build/classes src/demo/MatrixResolverProvider.java

/opt/jdks/jdk-21/bin/jar --create \
    --file build/matrix-resolver.jar \
    -C build/classes . \
    -C resources META-INF/services/java.net.spi.InetAddressResolverProvider

/opt/jdks/jdk-21/bin/java \
    -cp build/matrix-resolver.jar DnsProbe.java
~~~

Repeat using the `javac`, `jar`, and `java` tools of the second JDK, preferably in a separate build directory or after cleaning **only the test fixture artifacts** so you never accidentally reuse the previous run's JAR. On Windows, multiple classpath entries use `;` instead of `:`; this example has only one JAR and is unaffected.

Expected output when the provider is discovered and used:

~~~text
[matrix-resolver] matrix.test
[matrix.test/127.0.0.1]     # Reference display format
~~~

The address output line is **illustrative**; never hard-code `toString()` output in tests. Compare the loopback address bytes and verify the provider log appears. If the log is missing, check the JAR service descriptor, classpath, provider class, resolver initialization timing, and whether another provider was discovered first.

`InetAddress` uses `ServiceLoader` via the **system class loader** to discover providers. Seeing the provider class from a custom class loader or TCCL does not prove `InetAddress` will use it. In particular, calling `ServiceLoader.load(...)` manually and printing the provider class only tests **discovery** at that call site; an end-to-end `InetAddress` lookup is required.

Do not attempt to swap providers by loading a JAR in a separate loader after the JVM has initialized its resolver and treat that as equivalent. Launch a fresh JVM for each configuration to control lifecycle and caching.

## 9. Classifying Version- and Configuration-Dependent Behavior

Once results are gathered, classify each finding into one of three levels:

**Level A — Stable API contract.** For example: `MethodHandle.asCollector(int[].class, 3)` yields an adapter taking three `int` arguments; `Method.invoke` wraps target exceptions in `InvocationTargetException`. If a test fails here, inspect your code and configuration before blaming a version change.

**Level B — Known conditional behavior.** For example: UTF-8 is the default from Java 18 under standard configurations, though compatibility flags/modes can alter the default charset; `InetAddress` results depend on DNS/hosts/cache; Javadoc HTML varies by doclet. Conclusions must state the conditions.

**Level C — Actual policy or runtime behavior to verify on the running JDK.** For example: mutating ordinary `final` instance fields via deep reflection may be restricted, warned about, or denied depending on JDK and flags. State a specific policy only after observing the result **and** checking official documentation for that target JDK.

To avoid overclaiming, use scoped statements:

> "On JDK [vendor/build] on [OS], launched with [flags], `ordinaryFinal.result` was [value]; stderr showed [warning/no warning]. This test does not establish `final`-instance mutability across all JDKs."

Never write:

> "Java always allows mutating `final` via reflection," or "Starting in Java X, all `final` mutations are forbidden," without verifying the exact policy and exceptions of that JDK release.

Similarly, one `InetAddress.getAllByName("localhost")` run returning IPv6 before IPv4 does not prove "the new JDK changed DNS ordering" unless network config, `hosts`, and flags were held identical.

## 10. Results Table Template to Fill After Execution

The cells below are **intentionally left blank**. Fill them with actual measured data rather than copying illustrative outputs as real results.

| Test ID | JDK 21: Measured | JDK 25: Measured | Other JDK: Measured | Dependency Level to Evaluate |
| --- | --- | --- | --- | --- |
| E01 Default charset | _Not run_ | _Not run_ | _Not run_ | Flags/runtime |
| E02 Unicode roundtrip | _Not run_ | _Not run_ | _Not run_ | Charset and data |
| E03 `jwebserver` GET | _Not run_ | _Not run_ | _Not run_ | Environment/CLI |
| E04 `javadoc` snippet | _Not run_ | _Not run_ | _Not run_ | Doclet/HTML |
| E05 `localhost` | _Not run_ | _Not run_ | _Not run_ | OS/DNS/cache |
| E06 Resolver SPI provider | _Not run_ | _Not run_ | _Not run_ | Discovery/config |
| E07 `static final`/record field | _Not run_ | _Not run_ | _Not run_ | Reflection/access contract |
| E08 Instance `final` field | _Not run_ | _Not run_ | _Not run_ | JDK policy/flags |
| E09 `asCollector` | _Not run_ | _Not run_ | _Not run_ | MethodType/call site |
| E10 Target exception | _Not run_ | _Not run_ | _Not run_ | Invocation API/adapter |

For each row, record at minimum: `status`, `observedValue` or exception, `stderrWarning` (if any), `JDK build`, and `evidence`. If not executed yet, put `NOT_RUN`; if the JDK is missing, put `SKIP:JDK_NOT_INSTALLED`; if blocked by an occupied port, put `BLOCKED:PORT_IN_USE`. Avoid forcing every outcome into a binary pass/fail.

Example evidence record structure—bracketed placeholders are replaced by the practitioner after running:

~~~yaml
testId: E08
jdk: "[java.version + java.vendor + build]"
os: "[os.name + os.arch]"
command: "[executed command, including flags]"
modulePath: "[configuration if any]"
expectedContract: "Observe final instance write policy"
observedResult: "[WRITE_ACCEPTED | WRITE_DENIED | ACCESS_DENIED]"
stderrWarning: "[verbatim relevant warning, if any]"
status: "[PASS | FAIL | SKIP | BLOCKED]"
evidence: "[log path/notes]"
conclusion: "[state conditions and scope of conclusion]"
~~~

This structure is solely a report presentation template; do not edit lesson YAML metadata to store results. In real projects, store experiment evidence in an appropriate test management location.

## 11. Investigating When Two JDKs Produce Different Results

Follow this investigation order:

1. **Verify exact executables** for `java`, `javac`, `javadoc`, and `jwebserver`. Record build and vendor.
2. **Verify source/bytecode/fixtures** are identical. Compiling with a newer JDK and running on an older JDK yields `UnsupportedClassVersionError`, which does not prove a business API changed.
3. **Check flags and environment**, especially `file.encoding`, module path, class path, proxy, IPv4/IPv6, and reflection policies.
4. **Isolate the failing stage**: compilation, startup, lookup, adaptation, target method, or network. Record full exceptions and cause chains rather than only the last line.
5. **Re-run in a fresh JVM** with fixed settings if resolver, cache, class loading, or static state is involved.
6. **Check official docs for that exact JDK version** before declaring a specified behavior change. When evidence is insufficient, mark `UNRESOLVED` instead of guessing.

Diagnostic hint table:

| Symptom | Clues to Inspect | Unwarranted Conclusion |
| --- | --- | --- |
| `Charset.defaultCharset()` differs | Flags, vendor, runtime config | "Default UTF-8 was removed" |
| `jwebserver` fails to bind | Port, firewall, executable, loopback | "HTTP API changed between JDKs" |
| Javadoc HTML differs | Doclet version and output styling | "Snippet code meaning changed" |
| Resolver provider produces no log | System loader, service descriptor, module resolution, cache | "JDK dropped resolver SPI support" |
| `localhost` changes IP order | IPv4/IPv6, hosts, network, lookup policy | "Java changed DNS algorithm" |
| Reflection on `final` warns or fails | Module access, final-field mutation policy | "All `final` fields behave identically" |
| `WrongMethodTypeException` | `handle.type()`, call-site types | "Target method ran and threw" |
| `InvocationTargetException` appears only in reflection | `Method.invoke` mechanics | "MethodHandle swallowed the exception" |

## 12. Exercise Completion Criteria

A sufficiently verified report must include:

- **At least two JDK environments with exact identifying metadata**, or explicit documentation of which requirement is missing for comparison.
- **Every matrix row populated with measured results** or a justified `SKIP/BLOCKED/NOT_RUN` label.
- **Separation of contract expectations from observations**; document differences in errors, warnings, and return values if any.
- **Evidence matching each test type**: stdout/stderr, HTTP responses, Javadoc output, provider logs, or exception/cause chains.
- **Notes on version/configuration dependence** for encoding, resolver, reflection, and tooling rows.
- **Scoped conclusions**: state JDK, flags, OS, fixtures, and test details without extrapolating to all runtimes.
- **No unsupported workarounds introduced into production code** just to make a test pass: never disable TLS/JPMS, rely on post-construction `final` mutation, or use internal APIs as shortcuts.

### Self-Assessment Questions

1. Why is "running on JDK 21 and JDK 25" insufficient if `javac`, `java`, or flags across the two runs do not correspond?
2. When `E01` reports a charset other than UTF-8, which conditions should be checked before concluding?
3. Why is `localhost` returning IPv4/IPv6 in a different order not standalone proof that the `InetAddress` API changed?
4. Does `trySetAccessible() == true` imply `static final` or record fields can be written?
5. Why does `E08_ORDINARY_FINAL=PASS` still require recording `ordinaryFinal.result`?
6. Why should `WrongMethodTypeException` from a collector not be treated as an exception from the target method?
7. When comparing Javadoc generated by two JDKs, why check semantic presence of snippets rather than comparing full HTML?
8. Why must the resolver SPI be tested in a fresh JVM while observing both provider logs and `InetAddress` calls?
9. When a run cannot execute due to a missing JDK or missing tool, what status should be recorded?
10. What constitutes an adequately evidenced "version-dependent" conclusion?

## 13. Takeaways

A verification matrix is valuable when **each test has an explicit contract, runs on the intended JDK, and captures measured evidence**. Across Java 18 and modern JDKs, continue using supported public APIs: UTF-8 by default and explicit charsets, `jwebserver` for local static serving, `{@snippet}` in Javadoc, the resolver SPI, module-respecting reflection, and `MethodHandle` with exact `MethodType`.

When results differ, record **JDK version/vendor, flags, environment, and test conditions**. Label something a version-dependent behavioral difference only after ruling out configuration or fixture causes and cross-checking the corresponding JDK specification.
