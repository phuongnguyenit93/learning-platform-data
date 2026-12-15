# Comprehensive Testing Across Currently Supported JDKs

> Hands-on cross-feature Java testing across multiple JDK releases using currently supported Java APIs, reproducible checks, honest PASS/FAIL/SKIP reporting, and a clear compatibility matrix. Version reference date: **2026-11-05**. This is a practical exercise, not a certification claim for any specific JDK distribution or operating system.

## 1. Why Run Comprehensive Tests on Current JDKs?

A Java program can **compile cleanly** and still fail on another JDK due to differences in library behavior, providers, XML parsers, module systems, JDBC drivers, locale settings, file encodings, security policies, or JIT/GC effects. In a learning module whose topics originate from Java 6, the critical requirement is to **retain APIs that remain valid today**, while verifying them on **vendor-supported JDKs** rather than treating JDK 6/7/8 as the default practice environment.

This lesson constructs a compact yet realistic test suite combining:

- `ArrayDeque` and both FIFO/LIFO semantics.
- Unicode NFC and UTF-8, avoiding reliance on the default charset.
- `ResourceBundle` and explicit locale fallback independent of the machine's default locale.
- `ServiceLoader` with a real provider JAR/classpath resource.
- StAX `XMLStreamReader` and `XMLEventReader` hardened against external XML resolution.
- JMX `ThreadMXBean` and the platform `MBeanServer`.
- Bounded `ExecutorService` + `ArrayBlockingQueue` with timeouts and cleanup.
- `java.time` with an explicit timezone offset.
- NIO `Files` UTF-8 read/write in a temporary file with cleanup.
- `javax.tools.JavaCompiler` compiling Java source in-process, then loading and executing the emitted class.
- Classfile magic/version check (Java 17 → major version 61).
- JDBC `java.sql` API presence; separating **real database integration tests** since they require a supplied driver, credentials, and environment.
- Optional **Java 21+ virtual threads** and **Java 24+ standard Class-File API** probes showing how to partition suites by feature floor.

This is a **smoke + integration harness** for APIs and JDKs; it does not replace real service integration tests, performance benchmarks, security audits, or full dependency migration testing.

## 2. JDK Lines to Consider as of 2026-11-05

Official Oracle sources updated **2026-10-20** confirm:

| Java Line | Status on 2026-11-05 | Role in This Lesson |
| --- | --- | --- |
| **JDK 27** | Latest feature release, GA 2026-09-15; non-LTS | Target runtime if org policy accepts rapid feature-release cadence |
| **JDK 25** | Latest LTS release, GA 2025-09 | Primary target for new LTS deployments |
| **JDK 21** | Earlier LTS, still within Oracle commercial support | Target runtime when projects remain on 21 |
| **JDK 17** | Older LTS; Oracle Premier Support ended 2026-09, Extended Support and vendor policies vary | Compatibility baseline **only if** org holds a supported distribution/patch entitlement |
| JDK 26 | Non-LTS, superseded on the feature track by JDK 27 | Do not adopt as a new support branch |
| JDK 24 | Non-LTS, superseded by newer releases | Local workstation test toolchain only if already installed; **not** a current production runtime |
| Java 6 | Historical runtime, not an operational target here | Module curriculum name only; **never** configure CI on JVM 6 |

**Important:** "Supported" refers to a **specific JDK distribution, vendor, security patch stream, OS/CPU, and support contract** — not merely a version number. LTS never automatically implies "every build since release day gets free patches forever." Check Oracle/Temurin/Azul/Red Hat/Microsoft support policies and current patch levels under your agreement.

Per Oracle's roadmap: JDK 21 Premier Support runs until at least **2028-09**, and JDK 25 until at least **2030-09**. For JDK 17, Premier Support ended **2026-09**, with Extended Support listed until at least **2029-09** subject to appropriate entitlement. Oracle JDK 21 updates from **2026-10** onward also introduce licensing changes; never assume all LTS lines share identical licensing.

To avoid relying on fast-aging build numbers, this lesson recommends CI **record exact current patch levels** on each run (`java -version`, `javac -version`, and JDK vendor in artifacts). For Java 27, Oracle published GA release notes in September 2026 and update notes in October 2026.

Sources:
- [Oracle Java SE Support Roadmap, 2026-10-20](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/)
- [Oracle JDK 27 Release Notes, 2026-09-15](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Oracle JDK 27 Consolidated Updates](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Oracle note on JDK 21 licensing, 2026-08-14](https://blogs.oracle.com/java/jdk-21-approaches-end-of-permissive-license)

## 3. Classifying Compatibility Levels Accurately

A bare claim like "PASS Java 25" is too vague. Distinguish:

| Level | What Must Be Checked? | Example |
| --- | --- | --- |
| **Source compatibility** | Does source compile against target toolchain/API? | `javac --release 17 ...` |
| **Binary compatibility** | Do compiled classfiles load and link on the target runtime? | `java -cp out JdkIntegratedSuite` on JDK 17/21/25/27 |
| **Behavioral compatibility** | Do semantics, stdout, assertions, and exceptions hold? | FIFO, locale, StAX/JMX, `ServiceLoader` |
| **Environmental compatibility** | OS, filesystem, timezone, locale, providers, classpath, modules, permissions | StAX provider, UTF-8, temp dir |
| **Integration compatibility** | Frameworks, DB/drivers, network, JMX agents, JDBC transactions | PostgreSQL/MySQL Testcontainers or real DB |
| **Performance/regression** | Throughput, latency, memory, GC vs real baseline | Workload benchmarks / JFR |
| **Security/support** | Patch level, licensing, CVE policy, agent/TLS access | Supported JDK build, SBOM, CVE process |

`javac --release 17` proves only that the compiler enforced **Java 17 syntax and public APIs** and emitted classfile major 61. It **does not prove** Java 17/21/25/27 runtimes actually executed the code or that JDBC drivers, frameworks, and containers are compatible.

### 3.1. Why Use a Java 17 Baseline?

All APIs in the main suite exist in Java 17. Compiling with `--release 17` yields **one binary artifact** runnable across compatible newer runtimes. Thus the core question becomes: "Do Java 17 sources/binaries behave accurately on the active LTS and feature JDKs?"

If your project already mandates Java 21+ or Java 25+, raise the build baseline to match project policy. Picking the newest target blindly does not automatically improve code; what matters is using valid features and testing real target runtimes.

### 3.2. Build JDK vs Runtime JDK

~~~text
Build machine:
  javac --release 17  ---> class files major 61
                                    |
        +---------------------------+----------------------+
        |                           |                      |
   Runtime JDK 17              Runtime JDK 21         Runtime JDK 25 / 27
   Java 17 API behavior        Java 21 behavior       LTS / latest behavior
        |                           |                      |
        +----------- RUN SAME INTEGRATION TESTS ----------+
                                    |
                         report independently per JDK
~~~

**Never** build with target release 27 expecting the resulting classes to run on 17. Higher classfile major versions are rejected by older JVMs (`UnsupportedClassVersionError`). Conversely, Java 17 binaries normally run on newer runtimes under backward compatibility, yet **still require semantic and integration testing**.

## 4. Principles of a Reproducible Test Suite

1. **No reliance on default locale.** Use `Locale.forLanguageTag("vi-VN")` and an explicit `ResourceBundle.Control`.
2. **No reliance on system timezone.** Use `Instant.parse(...)` and `ZoneOffset.ofHours(7)`.
3. **No reliance on default charset.** Specify `StandardCharsets.UTF_8` for encodings and file I/O.
4. **No reliance on wall-clock time.** Never assert `LocalDateTime.now()` against fixed outputs.
5. **No reliance on external network/DB** except in an explicitly configured integration tier.
6. **Enforce timeouts** on futures/executors so CI jobs never hang indefinitely.
7. **Clean temporary files** in `finally` without touching the repository.
8. **Run on a full JDK** containing `jdk.compiler` when testing `ToolProvider`; evaluate compiler-less custom JRE images separately.
9. **Never insert `null`** into `ArrayDeque`/`ArrayBlockingQueue`; never conflate their thread-safety guarantees.
10. **Block external XML resolution**; never fetch remote DTDs/schemas during smoke tests.
11. **Report `FAIL` clearly** and exit non-zero on failure; never print "OK" and exit 0.
12. **Report `SKIP` with an explicit reason**; never turn a missing DB into "JDBC integration PASS".
13. **Separate tests by version floor**: Java 17 baseline, Java 21 virtual threads, Java 24+ Class-File API.
14. **Execute the same binary on every real target runtime**; never treat a JDK 24 run as proof for JDK 25/27.
15. **Avoid internal JDK APIs** like `sun.misc.*` or `com.sun.tools.javac.*` when public APIs exist.

## 5. Sample Project Layout

Create an isolated directory for the exercise (never commit unreviewed lab files to a production repository):

~~~text
jdk-integrated-lab/
├── JdkIntegratedSuite.java
├── GreetingProvider.java
├── FriendlyGreetingProvider.java
├── Messages.properties
├── Messages_vi.properties
├── META-INF/
│   └── services/
│       └── GreetingProvider
├── VirtualThreadProbe.java
├── ClassFileApiProbe.java
├── Target.java
└── out/                         (generated by build command; do not commit)
~~~

Only the **Java 17 baseline** needs the three core sources (`JdkIntegratedSuite`, `GreetingProvider`, `FriendlyGreetingProvider`) and three resources (two bundles + one SPI descriptor).

The **two extra probes** target Java 21+ and Java 24+. Omit them from `javac --release 17` because their APIs did not exist in Java 17.

### 5.1. `GreetingProvider.java`

~~~java
public interface GreetingProvider {
    String greet();
}
~~~

### 5.2. `FriendlyGreetingProvider.java`

~~~java
public final class FriendlyGreetingProvider
        implements GreetingProvider {

    public FriendlyGreetingProvider() {}

    public String greet() {
        return "hello";
    }
}
~~~

The provider exposes a public no-arg constructor for classpath `ServiceLoader` instantiation. When packaged as a **named module**, `module-info.java` uses `uses`/`provides` instead of relying purely on classpath descriptors — a packaging difference, not an obsolete API.

### 5.3. `META-INF/services/GreetingProvider`

~~~text
FriendlyGreetingProvider
~~~

The filename must match the **binary name of the service interface**; its contents list the **binary name of the provider implementation**. The demo places classes in the unnamed package for brevity; real applications should use proper packages such as `com.example.spi.GreetingProvider` and `com.example.spi.FriendlyGreetingProvider`.

Ensure the service descriptor sits **on the runtime classpath** at `META-INF/services/GreetingProvider`.

### 5.4. `Messages.properties`

~~~properties
title=Default title
rootOnly=Root fallback
~~~

### 5.5. `Messages_vi.properties`

~~~properties
title=Vietnamese title
~~~

Because the test requests `Locale.forLanguageTag("vi-VN")`, Java loads `Messages_vi` when `Messages_vi_VN` is absent; `rootOnly` falls back to the base bundle. `ResourceBundle.Control.getNoFallbackControl(...)` prevents falling back to the **machine's default locale** when the candidate chain misses. This applies to classpath usage; named modules with custom `Control` have documented restrictions worth checking in the Javadoc.

ASCII strings keep `.properties` immune to shell copy-paste encoding issues; Unicode UTF-8 and `Normalizer` are verified directly in their own test. When storing real Vietnamese in `.properties`, save as UTF-8, test non-ASCII roundtrips, and verify `PropertyResourceBundle` defaults on your JDK.

## 6. Main Integrated Test Suite: `JdkIntegratedSuite.java`

The source below is a **complete runnable program**, not pseudocode. It uses Java 17 public APIs, prints stable ASCII labels, and requires zero network/DB access. It includes:

- A `Case` functional interface per check.
- `run(number,label,test)` catching exceptions/assertions and recording `PASS`/`FAIL`.
- `main` executing **13 checks** plus an explicit **`SKIP`** for live JDBC integration.
- Throwing `AssertionError` if `failed > 0` so CI sees a non-zero exit status.
- Isolated checks avoiding cross-test state coupling.
- Zero external dependencies.

### 6.1. Complete Source

~~~java
import java.io.DataInputStream;
import java.io.InputStream;
import java.io.StringReader;
import java.lang.management.ManagementFactory;
import java.net.URI;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Locale;
import java.util.Queue;
import java.util.ResourceBundle;
import java.util.ServiceLoader;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.management.ObjectName;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;
import javax.xml.namespace.QName;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLEventReader;

public final class JdkIntegratedSuite {
    @FunctionalInterface
    interface Case {
        void check() throws Exception;
    }

    private static int passed;
    private static int failed;

    private static final String XML =
        "<root xmlns='urn:demo'>"
        + "<item code='A'>2</item><item code='B'>5</item>"
        + "<other xmlns='urn:else'><item code='C'>99</item></other>"
        + "</root>";

    private static void require(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static void run(int number, String label, Case test) {
        try {
            test.check();
            passed++;
            System.out.printf("PASS %02d - %s%n", number, label);
        } catch (Exception | AssertionError ex) {
            failed++;
            System.out.printf("FAIL %02d - %s: %s%n",
                    number, label, ex.getClass().getSimpleName());
            ex.printStackTrace(System.err);
        }
    }

    private static void deque() {
        Queue<String> fifo = new ArrayDeque<>();
        fifo.offer("A");
        fifo.offer("B");
        require("A".equals(fifo.peek()) && fifo.size() == 2,
                "FIFO peek must not remove");
        require("A".equals(fifo.poll())
                && "B".equals(fifo.poll())
                && fifo.poll() == null, "FIFO order");

        Deque<Integer> lifo = new ArrayDeque<>();
        lifo.push(1);
        lifo.push(2);
        require(lifo.pop() == 2 && lifo.pop() == 1,
                "LIFO order");
    }

    private static void unicode() {
        String decomposed = "e\u0301";
        String composed = "\u00e9";
        String normalized = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);
        require(normalized.equals(composed), "NFC");

        byte[] bytes = composed.getBytes(StandardCharsets.UTF_8);
        require(new String(bytes, StandardCharsets.UTF_8)
                .equals(composed), "UTF-8 roundtrip");
    }

    private static void bundle() {
        ResourceBundle.Control control =
                ResourceBundle.Control.getNoFallbackControl(
                        ResourceBundle.Control.FORMAT_PROPERTIES);
        ResourceBundle rb = ResourceBundle.getBundle(
                "Messages",
                Locale.forLanguageTag("vi-VN"),
                ClassLoader.getSystemClassLoader(),
                control);
        require("Vietnamese title".equals(
                rb.getString("title")), "vi bundle");
        require("Root fallback".equals(
                rb.getString("rootOnly")), "root fallback");
    }

    private static void serviceLoader() {
        List<GreetingProvider> plugins = ServiceLoader
                .load(GreetingProvider.class)
                .stream()
                .map(ServiceLoader.Provider::get)
                .toList();
        require(plugins.size() == 1
                && "hello".equals(plugins.get(0).greet()),
                "SPI provider");
    }

    private static XMLInputFactory secureFactory() {
        XMLInputFactory factory =
                XMLInputFactory.newFactory();
        factory.setProperty(
                XMLInputFactory.SUPPORT_DTD,
                Boolean.FALSE);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
                Boolean.FALSE);
        factory.setXMLResolver(
                (publicID, systemID, baseURI, namespace) -> {
                    throw new javax.xml.stream.XMLStreamException(
                            "External XML resolution disabled");
                });
        return factory;
    }

    private static void xmlCursor() throws Exception {
        XMLStreamReader r = secureFactory()
                .createXMLStreamReader(
                        new StringReader(XML));
        int count = 0;
        int total = 0;
        try {
            while (r.hasNext()) {
                if (r.next() ==
                        XMLStreamConstants.START_ELEMENT
                        && new QName("urn:demo", "item")
                                .equals(r.getName())) {
                    String code =
                            r.getAttributeValue(null, "code");
                    require("A".equals(code) || "B".equals(code),
                            "XML id");
                    total += Integer.parseInt(r.getElementText());
                    count++;
                }
            }
        } finally {
            r.close();
        }
        require(count == 2 && total == 7,
                "StAX cursor sum");
    }

    private static void xmlEvents() throws Exception {
        XMLEventReader r = secureFactory()
                .createXMLEventReader(
                        new StringReader(XML));
        List<Integer> values = new ArrayList<>();
        try {
            while (r.hasNext()) {
                var e = r.nextEvent();
                if (e.isStartElement()
                        && new QName("urn:demo", "item")
                                .equals(
                                        e.asStartElement().getName())) {
                    values.add(Integer.parseInt(
                            r.getElementText()));
                }
            }
        } finally {
            r.close();
        }
        require(values.equals(List.of(2, 5)),
                "StAX event values");
    }

    private static void jmx() throws Exception {
        require(ManagementFactory.getThreadMXBean()
                .getThreadCount() >= 1, "thread count");
        require(ManagementFactory
                .getPlatformMBeanServer()
                .isRegistered(
                        new ObjectName("java.lang:type=Threading")),
                "Threading MXBean registration");
    }

    private static void concurrency() throws Exception {
        ArrayBlockingQueue<Integer> jobs =
                new ArrayBlockingQueue<>(2);
        require(jobs.offer(10) && jobs.offer(20),
                "two slots");
        require(!jobs.offer(30), "bounded offer");

        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            Future<Integer> result =
                    executor.submit(
                            () -> jobs.take() + jobs.take());
            require(result.get(3, TimeUnit.SECONDS) == 30,
                    "consumer result");
        } finally {
            executor.shutdownNow();
            require(executor.awaitTermination(
                    3, TimeUnit.SECONDS),
                    "executor shutdown");
        }
    }

    private static void dateTime() {
        Instant utc = Instant.parse(
                "2026-11-05T06:00:00Z");
        OffsetDateTime plusSeven =
                utc.atOffset(ZoneOffset.ofHours(7));
        require("2026-11-05T13:00:00+07:00"
                .equals(
                        DateTimeFormatter.ISO_OFFSET_DATE_TIME
                                .format(plusSeven)),
                "fixed offset date/time");
    }

    private static void nio() throws Exception {
        Path path = Files.createTempFile(
                "jdk379-", ".txt");
        try {
            String sample = "Hello \u00e9";
            Files.writeString(
                    path, sample, StandardCharsets.UTF_8);
            require(sample.equals(
                    Files.readString(
                            path, StandardCharsets.UTF_8)),
                    "NIO UTF-8");
        } finally {
            Files.deleteIfExists(path);
        }
    }

    private static void compiler() throws Exception {
        var javac = ToolProvider.getSystemJavaCompiler();
        require(javac != null, "JDK compiler required");
        Path dir = Files.createTempDirectory(
                "jdk379-compile-");
        try {
            JavaFileObject source = new SimpleJavaFileObject(
                    URI.create(
                            "string:///GeneratedCheck.java"),
                    JavaFileObject.Kind.SOURCE) {
                @Override
                public CharSequence getCharContent(
                        boolean ignoreEncodingErrors) {
                    return "public class GeneratedCheck { "
                            + "public static int value() { "
                            + "return 42; } }";
                }
            };

            var diagnostics =
                    new DiagnosticCollector<JavaFileObject>();
            try (StandardJavaFileManager fm =
                    javac.getStandardFileManager(
                            diagnostics,
                            Locale.ROOT,
                            StandardCharsets.UTF_8)) {
                var options = List.of(
                        "--release", "17",
                        "-d", dir.toString());
                Boolean okay = javac.getTask(
                        null, fm, diagnostics,
                        options, null,
                        List.of(source)).call();
                require(Boolean.TRUE.equals(okay),
                        "compiler diagnostics: "
                        + diagnostics.getDiagnostics());
            }

            try (URLClassLoader loader = new URLClassLoader(
                    new URL[]{dir.toUri().toURL()},
                    null)) {
                Class<?> type = Class.forName(
                        "GeneratedCheck", true, loader);
                Object result = type.getMethod("value")
                        .invoke(null);
                require(Integer.valueOf(42).equals(result),
                        "generated code executed");
            }
        } finally {
            try (var walk = Files.walk(dir)) {
                for (Path p : walk.sorted(
                        java.util.Comparator.reverseOrder())
                        .toList()) {
                    Files.deleteIfExists(p);
                }
            }
        }
    }

    private static void classfile() throws Exception {
        try (InputStream raw = JdkIntegratedSuite.class
                .getResourceAsStream(
                        "JdkIntegratedSuite.class")) {
            require(raw != null, "classfile resource");
            DataInputStream in = new DataInputStream(raw);
            require(in.readInt() == 0xCAFEBABE,
                    "classfile magic");
            in.readUnsignedShort(); // Minor version.
            require(in.readUnsignedShort() == 61,
                    "--release 17 must generate major 61");
            require(Runtime.version().feature() >= 17,
                    "requires JDK 17+ runtime");
        }
    }

    private static void jdbcApi() throws Exception {
        require(java.sql.Connection.class
                .getMethod("createSQLXML")
                .getReturnType()
                == java.sql.SQLXML.class,
                "JDBC SQLXML API");
        require(java.sql.DriverManager
                .getDrivers() != null,
                "JDBC DriverManager");
    }

    public static void main(String[] args) {
        run(1, "ArrayDeque FIFO/LIFO",
                JdkIntegratedSuite::deque);
        run(2, "Unicode NFC + UTF-8",
                JdkIntegratedSuite::unicode);
        run(3, "ResourceBundle locale fallback",
                JdkIntegratedSuite::bundle);
        run(4, "ServiceLoader SPI",
                JdkIntegratedSuite::serviceLoader);
        run(5, "StAX secure cursor",
                JdkIntegratedSuite::xmlCursor);
        run(6, "StAX secure event reader",
                JdkIntegratedSuite::xmlEvents);
        run(7, "JMX ThreadMXBean",
                JdkIntegratedSuite::jmx);
        run(8, "Bounded concurrency + shutdown",
                JdkIntegratedSuite::concurrency);
        run(9, "java.time explicit offset",
                JdkIntegratedSuite::dateTime);
        run(10, "NIO temporary UTF-8 roundtrip",
                JdkIntegratedSuite::nio);
        run(11, "JavaCompiler API compile and execute",
                JdkIntegratedSuite::compiler);
        run(12, "Classfile target release 17",
                JdkIntegratedSuite::classfile);
        run(13, "JDBC API presence only",
                JdkIntegratedSuite::jdbcApi);

        System.out.println(
                "SKIP 14 - Live JDBC integration (no driver/DB supplied)");
        System.out.printf(
                "RESULT: PASS=%d FAIL=%d SKIP=1%n",
                passed, failed);

        if (failed > 0) {
            throw new AssertionError(
                    "Integration checks failed");
        }
    }
}
~~~

### 6.2. Explaining the 13 Checks and Why Each Matters

| Test | Java Area | What Is Verified | What Is **Not** Verified |
| --- | --- | --- | --- |
| 01 | Collections | `Queue.offer/poll/peek` FIFO; `Deque.push/pop` LIFO | Multi-threaded `ArrayDeque` |
| 02 | Unicode/Charset | NFC "e + combining accent" → "é"; UTF-8 roundtrip | All scripts/fonts/collations |
| 03 | `ResourceBundle` | Lookup `vi-VN → vi → root` without default locale fallback | Named-module setups across all apps |
| 04 | `ServiceLoader` | Reads `META-INF/services` and instantiates provider | Real multi-module/plugin deployment |
| 05 | StAX cursor | Namespace `QName`, unprefixed attr, sum 2+5, external resolver deny | Every XML provider or arbitrary untrusted payload |
| 06 | StAX events | Event reader produces `[2,5]` on same input | Multi-GB streaming |
| 07 | JMX | `ThreadMXBean` and `java.lang:type=Threading` registered | Remote JMX, AuthN/TLS |
| 08 | Concurrency | Bounded queue rejects full; consumer `Future.get` timeout, pool shutdown | Stress/race/load tests |
| 09 | `java.time` | Maps `Instant` to fixed `+07` offset deterministically | Country-level IANA TZDB changes |
| 10 | NIO | UTF-8 temp file write/read and cleanup | Enterprise filesystem permissions |
| 11 | Compiler API | `JavaCompiler` available, compiles `--release 17`, loads/invokes class | External annotation processors, module layouts |
| 12 | Classfile | `CAFEBABE` magic and Java 17 major 61 | Deep bytecode verification and external deps |
| 13 | JDBC API | `Connection.createSQLXML` signature and `DriverManager` API present | Real DB connection/SQL/transaction/driver |
| SKIP 14 | Live JDBC | No DB environment supplied | **Never reported as PASS** |

Tests 05 and 06 invoke `XMLInputFactory.newFactory()`; providers vary by JDK, modules, and classpath. The suite sets `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, and a rejecting `XMLResolver`. No network calls occur during testing. Untrusted production XML still requires size/depth/time caps, schema policies, and provider-specific testing.

**Note on `ResourceBundle.Control`:** this example runs on the **classpath / unnamed module**. Applications packaged as named modules should follow module-aware resource lookup SPIs per Javadoc rather than assuming custom `Control` overrides behave identically in every module setup.

### 6.3. Why Does the `JavaCompiler` Test Create a Temp Directory?

`JavaCompiler` emits `.class` files so `URLClassLoader` can load and execute them. The test:

1. Wraps `GeneratedCheck` source in an in-memory `SimpleJavaFileObject`.
2. Calls `ToolProvider.getSystemJavaCompiler()`.
3. Compiles targeting `--release 17` into `-d temp`.
4. Opens a `URLClassLoader` pointing strictly at `temp` and loads `GeneratedCheck`.
5. Invokes `GeneratedCheck.value()` reflectively and asserts `42`.
6. Closes `StandardJavaFileManager` and the class loader.
7. Deletes all temporary files/directories in `finally`.

Nothing is written to the repository. On a **runtime image stripped of `jdk.compiler`**, Test 11 fails; that reflects a toolchain requirement of the **harness**, not necessarily a business runtime bug. You can separate the compiler check from runtime smoke checks when validating compiler-less `jlink` images.

### 6.4. Why Not Install a JDBC Driver in the Smoke Test?

`java.sql` is only the API, whereas a real DB check needs a driver/provider, running database, schema, credentials, and network. `DriverManager.getDrivers()` returns an enumeration (which may be **empty**); Test 13 verifies API presence only. Never fabricate a fake connection or mock and report "JDBC integration PASS."

When a test DB is available, add Test 14 separately with isolated data, transactional rollbacks, schema setup/teardown, timeouts, and vendor `SQLState` checks. Never place real credentials or URLs in source or logs.

## 7. Compiling and Running the Java 17 Baseline

### 7.1. Linux/macOS (POSIX shell)

From the directory containing Section 5's files:

~~~sh
mkdir -p out/META-INF/services
javac --release 17 -encoding UTF-8 -d out \
  JdkIntegratedSuite.java GreetingProvider.java FriendlyGreetingProvider.java

cp META-INF/services/GreetingProvider out/META-INF/services/GreetingProvider
cp Messages.properties Messages_vi.properties out/

java -cp out JdkIntegratedSuite
~~~

**Note:** trailing `\` is POSIX shell line continuation. Do not paste `\` directly into PowerShell expecting line continuation.

### 7.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force out/META-INF/services | Out-Null

javac --release 17 -encoding UTF-8 -d out JdkIntegratedSuite.java GreetingProvider.java FriendlyGreetingProvider.java

Copy-Item META-INF/services/GreetingProvider out/META-INF/services/GreetingProvider
Copy-Item Messages.properties out/
Copy-Item Messages_vi.properties out/

java -cp out JdkIntegratedSuite
~~~

If `javac` fails, **stop immediately** before running. In CI, never reuse a stale `out` directory from a previous build; clean or recreate the isolated job output directory safely before compiling.

### 7.3. Observed Actual Run Output

In the test environment, `javac 24.0.2` compiled cleanly with `--release 17`. The runtime was **Zulu OpenJDK 24.0.2**, an **installed local toolchain**, **not** the recommended production JDK target as of November 2026.

**Exact baseline stdout — 15 lines:**

~~~text
PASS 01 - ArrayDeque FIFO/LIFO
PASS 02 - Unicode NFC + UTF-8
PASS 03 - ResourceBundle locale fallback
PASS 04 - ServiceLoader SPI
PASS 05 - StAX secure cursor
PASS 06 - StAX secure event reader
PASS 07 - JMX ThreadMXBean
PASS 08 - Bounded concurrency + shutdown
PASS 09 - java.time explicit offset
PASS 10 - NIO temporary UTF-8 roundtrip
PASS 11 - JavaCompiler API compile and execute
PASS 12 - Classfile target release 17
PASS 13 - JDBC API presence only
SKIP 14 - Live JDBC integration (no driver/DB supplied)
RESULT: PASS=13 FAIL=0 SKIP=1
~~~

**This records a real run on JDK 24.0.2.** Never extrapolate it to mean "JDK 17, 21, 25, and 27 all passed"; each target runtime must be executed individually with saved evidence.

### 7.4. Exit Status Is Part of the Test Contract

When a case fails, the runner:

- Prints `FAIL NN - ...` with the exception type.
- Prints the stack trace to `System.err`.
- Increments `failed`.
- Prints the summary after remaining tests run.
- Throws `AssertionError` when `failed > 0`, ensuring a non-zero exit code.

If a test merely prints "FAIL" and exits 0, CI pipelines can mark broken runs green. That is why `main` checks `failed > 0` explicitly instead of relying on stdout parsing.

**Production improvement:** the example hardcodes one JDBC `SKIP`; in enterprise JUnit/TestNG suites, use native skip/assumption reporting and machine-readable XML/JSON reports instead of text scraping. Never hide meaningful skips inside aggregate pass counts.

## 8. Testing on *Each Real Runtime* in the Matrix

Keep a single `out` directory compiled with `--release 17` and all resource files. Invoke the **absolute path** to each target JDK's `java` binary instead of relying on system `PATH` when multiple JDKs coexist.

POSIX example (replace paths with real installations):

~~~sh
/path/to/jdk-17/bin/java -version
/path/to/jdk-17/bin/java -cp out JdkIntegratedSuite

/path/to/jdk-21/bin/java -version
/path/to/jdk-21/bin/java -cp out JdkIntegratedSuite

/path/to/jdk-25/bin/java -version
/path/to/jdk-25/bin/java -cp out JdkIntegratedSuite

/path/to/jdk-27/bin/java -version
/path/to/jdk-27/bin/java -cp out JdkIntegratedSuite
~~~

These paths are **placeholders**, not actual machine paths. Use up-to-date patched JDKs and confirm OS/CPU and support entitlements.

On Windows PowerShell, invoke via full executable path:

~~~powershell
& "C:\path\to\jdk-25\bin\java.exe" -version
& "C:\path\to\jdk-25\bin\java.exe" -cp out JdkIntegratedSuite
~~~

`C:\path\to\jdk-25` is a **placeholder** you must replace. When switching JDKs, **never** change `JAVA_HOME` alone while forgetting `PATH`; invoke the explicit binary and verify its `-version` output.

### 8.1. Evidence Matrix — Never Pre-Fill PASS

| Target Runtime | Build Target | Where Must It Run? | Result Observed in This Session? |
| --- | --- | --- | --- |
| Supported JDK 17 | Classfile 61, `--release 17` | Real JDK 17 runtime | **Not run** |
| JDK 21 LTS | Classfile 61 | Real JDK 21 runtime | **Not run** |
| JDK 25 LTS | Classfile 61 | Real JDK 25 runtime | **Not run** |
| JDK 27 latest feature | Classfile 61 | Real JDK 27 runtime | **Not run** |
| Local JDK 24.0.2 | Classfile 61 | Zulu OpenJDK 24.0.2 | **13 PASS / 1 SKIP / 0 FAIL** |
| JDK 26 non-LTS | Not prioritized | Superseded by newer feature release | **Not a recommended target** |

**Good reporting practice:** record vendor, full `java -version`, OS/arch, timestamp, commit ID, classpath dependency versions, per-case pass/fail/skip counts, and log/artifact evidence. Never stamp "Supported: PASS" solely from `java -version` printing the expected number.

### 8.2. "Build Once, Test Many" vs "Recompile on Each JDK"

Both strategies are valuable and test different risks.

**Build once:** compile one artifact with `javac --release 17` and run it unchanged on JDK 17/21/25/27. Tests **binary + behavioral** compatibility.

**Recompile per JDK:** compile from source on each JDK targeting `--release 17` (where supported by that compiler) and execute. Also exercises **compiler behavior**, build plugins, annotation processors, and toolchain compatibility.

A given `javac` release supports only a specific range of `--release` values; check `javac --help` on your compiler. Do not assume every future compiler supports every historical target. For JDK 17/21/25/27, you can produce a "canonical Java 17 artifact" on JDK 25 and execute that exact artifact on every target runtime.

### 8.3. Classfile Major Version vs Runtime Feature Version

- Java 17 classfile major = **61**.
- Java 21 classfile major = **65**.
- Java 24 classfile major = **68**.
- Java 25 classfile major = **69**.
- Java 27 classfile major = **71**.

Checking major 61 in the baseline confirms the bytecode target is Java 17; it **does not indicate** the active runtime is Java 17. `Runtime.version().feature()` or `java -version` identifies the runtime. Use these numbers to verify classfile targets rather than making ad-hoc dependency choices by raw version comparisons.

## 9. Optional Probe: Java 21+ Virtual Threads

**Virtual threads** became standard in Java 21 and run on JDK 21/25/27. They do **not** exist in Java 17, so keep this code in a separate source file compiled with `--release 21`, outside `JdkIntegratedSuite`.

### 9.1. `VirtualThreadProbe.java` — Standalone Source

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class VirtualThreadProbe {
    public static void main(String[] args)
            throws Exception {
        Thread one = Thread.ofVirtual()
                .name("probe-one")
                .start(() -> {
                    if (!Thread.currentThread().isVirtual()) {
                        throw new AssertionError(
                                "Expected virtual thread");
                    }
                });
        one.join();
        if (!one.isVirtual() || one.isAlive()) {
            throw new AssertionError(
                    "Virtual thread did not terminate");
        }
        System.out.println(
                "PASS - Java 21 virtual thread starts and joins");

        ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor();
        try {
            Future<Integer> left = executor.submit(() -> {
                if (!Thread.currentThread().isVirtual()) {
                    throw new AssertionError(
                            "Expected virtual executor task");
                }
                return 19;
            });
            Future<Integer> right =
                    executor.submit(() -> 23);
            if (left.get(3, TimeUnit.SECONDS)
                    + right.get(3, TimeUnit.SECONDS) != 42) {
                throw new AssertionError(
                        "Unexpected executor results");
            }
        } finally {
            executor.shutdownNow();
            if (!executor.awaitTermination(
                    3, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "Executor failed to terminate");
            }
        }
        System.out.println(
                "PASS - Java 21 virtual executor computes 42");
        System.out.println("RESULT: JAVA21_PROBE_PASS");
    }
}
~~~

### 9.2. Compile and Run

~~~sh
javac --release 21 VirtualThreadProbe.java
java VirtualThreadProbe
~~~

**Compiled with `javac --release 21` and run on JDK 24.0.2. Exact stdout:**

~~~text
PASS - Java 21 virtual thread starts and joins
PASS - Java 21 virtual executor computes 42
RESULT: JAVA21_PROBE_PASS
~~~

Do not infer from these 3 lines that JDK 21, 25, or 27 was executed. To verify those runtimes, run this Java 21 binary on **each real JDK 21/25/27**.

This is a smoke test of virtual-thread creation and executor APIs; it **does not** measure throughput/GC, verify pinning-free execution in any app, or test preview structured concurrency.

## 10. Optional Probe: Class-File API Since Java 24 (Usable on JDK 25/27)

Java 24 (JEP 484) finalized `java.lang.classfile` as a **standard API**. The feature remains current in JDK 25/27. It is the supported public API for reading/transforming classfiles without `jdk.internal.*` or `--enable-preview`.

We parse our Java 17 classfile and verify:

- `majorVersion` equals 61.
- `thisClass` internal name equals `Target`.

### 10.1. `Target.java`

~~~java
public final class Target {
    public static int answer() {
        return 42;
    }
}
~~~

### 10.2. `ClassFileApiProbe.java`

~~~java
import java.lang.classfile.ClassFile;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ClassFileApiProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Provide .class path");
        }
        var model = ClassFile.of().parse(
                Files.readAllBytes(Path.of(args[0])));
        if (model.majorVersion() != 61) {
            throw new AssertionError(
                    "Expected Java 17 classfile major 61");
        }
        if (!"Target".equals(
                model.thisClass().asInternalName())) {
            throw new AssertionError(
                    "Unexpected class name");
        }
        System.out.println(
                "PASS - Standard Class-File API parses major 61");
        System.out.println(
                "PASS - Class name is Target");
        System.out.println(
                "RESULT: CLASSFILE_PROBE_PASS");
    }
}
~~~

### 10.3. Running the Probe

From the directory holding both files on POSIX:

~~~sh
javac --release 17 Target.java
javac --release 24 ClassFileApiProbe.java
java ClassFileApiProbe Target.class
~~~

On JDK 25 or 27, `--release 24` can verify compatibility with the Java 24 Class-File API if the compiler accepts target 24. On JDK 17/21, code referencing `java.lang.classfile` **cannot compile or run**, so record `SKIP_NOT_APPLICABLE` rather than `FAIL` for out-of-floor features.

**Compiled `--release 24` and run on JDK 24.0.2; exact stdout:**

~~~text
PASS - Standard Class-File API parses major 61
PASS - Class name is Target
RESULT: CLASSFILE_PROBE_PASS
~~~

Note that `ClassFileApiProbe.class` targeting 24 **cannot run** on JDK 21 or JDK 17. To confirm behavior on JDK 25/27, run it on those runtimes and save the real output. This test verifies the finalized Java 24 public API without assuming arbitrary classfile transformation or redefinition is valid.

## 11. What Makes a Trustworthy CI Matrix?

### 11.1. Independent Dimensions to Exercise

| Axis | Recommended Values | Why |
| --- | --- | --- |
| JDK runtime | 21 LTS, 25 LTS, 27 latest; 17 only if supported/entitled | Do not conflate versions |
| JDK vendor | Primary production vendor; backup vendor if used | Implementation/patch differences |
| OS | Production Linux, plus Windows if supported | Paths, charsets, filesystems, native libs |
| CPU | x64/arm64 if deploying both | Native libraries, image compatibility |
| Build target | `--release 17` baseline, feature probes `21` and `24` | Prevents accidental newer-API leaks |
| XML provider | Runtime default plus real override if used | StAX security and parsing semantics |
| Database | Real DB engine/version + JDBC driver version | Prevents fake "API-only PASS" |
| Agent/instrumentation | Separate JVM with `-javaagent` if project uses one | `premain`/retransform/JPMS lifecycle |
| Security | Current JDK patches, TLS/cert chains | Avoid unpatched builds |
| Performance | Representative load, warmup, SLO metrics | Behavioral pass is not enough |

**Avoid** exploding into an expensive full Cartesian product if budgets are tight. Prioritize deployed runtimes × production OS × primary drivers/providers. Feature release JDK 27 fits canary/nightly lanes, while LTS 25 fits primary production once approved. Never claim JDK 27 belongs in production for every organization; support policy and release cadence dictate that.

### 11.2. Explicit Gating and Statuses

Use clear statuses:

- `PASS`: check executed, assertions passed, exit code 0.
- `FAIL`: test ran and assertion/execution failed.
- `SKIP_NOT_APPLICABLE`: API exists only on newer releases (e.g., `VirtualThreadProbe` on Java 17).
- `SKIP_ENVIRONMENT`: required DB/driver/fixture unavailable.
- `BLOCKED`: failed to obtain JDK image, credentials, OS runner, or source artifact.
- `NOT_RUN`: never executed; must never be marked `PASS`.

Maintain these distinctions strictly:

~~~text
Source compiled on JDK24 with --release17   => SOURCE_COMPATIBLE_17
Binary executed on installed JDK24          => RUNTIME_BEHAVIOR_PASS_JDK24
No actual JDK25/JDK27 test run              => NOT_RUN_JDK25/27
No DB driver/DB endpoint                    => SKIP_ENVIRONMENT_JDBC
~~~

Never award a "JDK 25-compatible" badge solely because `--release 17` compiled without running tests on a real JDK 25 runtime.

### 11.3. CI Workflow Pseudocode

~~~text
Stage 1 - validate baseline:
  verify manifest/resources
  compile with --release 17
  assert classfile major 61
  static check no JDK internal APIs

Stage 2 - supported runtime matrix:
  for each configured/supported JDK runtime:
    record java -version, vendor, OS, CPU, patch
    run JdkIntegratedSuite (same baseline artifact)
    record exit code/stdout/stderr
    assert 13 base tests PASS (or surface real provider differences)
    retain SKIP real JDBC until a test DB is supplied

Stage 3 - version-specific probes:
  if JDK >= 21: compile/run VirtualThreadProbe
  else: SKIP_NOT_APPLICABLE
  if JDK >= 24: compile/run ClassFileApiProbe
  else: SKIP_NOT_APPLICABLE

Stage 4 - integration resources:
  run DB transaction/isolation/SQLXML tests if driver+DB ready
  run agent/JMX remote integration if project explicitly uses them

Stage 5 - QA and release decision:
  do not turn FAIL into PASS
  classify skips / blockers
  compare logs against baseline
  gate release on required targets, not just one green job
~~~

This is **pipeline pseudocode**, not an executed CI config. When using Maven Surefire/JUnit/TestNG, use native per-test reporting, assumptions, and JUnit XML rather than rolling custom text runners everywhere.

### 11.4. Always Capture Actual Versions Executed

On each runner, record:

~~~sh
java -version
javac -version
java -XshowSettings:properties -version
~~~

`java -XshowSettings:properties` can print **sensitive system paths, machine details, or user settings**. Store it only in protected CI logs, redact as needed, and never publish full output publicly. Also record `git rev-parse HEAD` when operating inside a project repository. This lesson requires no repository changes, so no Git commands are executed here.

### 11.5. Are `java` and `javac` from the Same JDK?

On multi-JDK hosts:

~~~text
java -version       -> 25.0.x
javac -version      -> 21.0.x
~~~

signals a mismatched `PATH`/`JAVA_HOME`, which invalidates build and runtime assumptions. Invoke absolute binary paths or toolchains explicitly for reliable provenance. Never assume "the machine has Java 25" if `java` actually resolves to Java 21.

## 12. What Can Still Differ Between JDKs Even When APIs Exist?

### 12.1. Locale / `ResourceBundle`

`ResourceBundle` candidate lookup follows defined rules, yet default locales, locale providers/CLDR data, and translations evolve across releases. Test **fallback logic** using controlled project bundles instead of asserting exact localized month/country names across releases unnecessarily. When formatting user-facing output, test against the real locales, zones, and CLDR data of your target JDKs.

### 12.2. XML Parser Providers

`XMLInputFactory.newFactory()` picks a provider via JAXP/`ServiceLoader`; adding an XML parser dependency can swap the provider. Verify DTD and external entity restrictions **actually take effect** rather than trusting a pass on one JVM. Prevent SSRF, XXE, and unbounded entity expansion on untrusted XML.

### 12.3. JMX

`ManagementFactory.getThreadMXBean()` is a standard platform API, yet custom images lacking `java.management`, container security policies, `MBeanServer` agents, and virtual threads alter what you observe. Our baseline verifies only that **the platform Threading MBean is registered and thread count is positive**, without claiming to test `findDeadlockedThreads` or remote JMX. Under virtual threads, `ThreadMXBean` monitors platform threads only; do not rely on it to detect virtual-thread liveness bugs.

### 12.4. JDBC Drivers and `SQLXML`

`java.sql.Connection.createSQLXML` is a long-standing supported method, yet **driver-specific implementations** may lack support or behave differently. Real `SQLXML`/JDBC testing requires:

- A supported driver compatible with the runtime.
- A real database engine/version, test schema, and proper permissions.
- Connection lifecycle and pool behavior.
- `PreparedStatement`s, `ResultSet`s, and commit/rollback transactions.
- `SQLState`/vendor codes, network timeouts, and cancellation.
- Unicode SQL data and `SQLXML` tests if used by the app.
- Proper cleanup and credential protection.

Never accept a dynamic proxy or mock JDBC layer as proof a real database driver works.

### 12.5. `ServiceLoader` / Module Path

`META-INF/services` works in classpath tests, whereas **named modules** configure providers in `module-info.java` via `provides ... with ...`. When migrating packaging to the module path, write separate integration tests; classpath success does not guarantee modular deployment success.

### 12.6. Bytecode / Compiler and Removed APIs

`--release` blocks source references to public APIs absent from the target release, yet it does not catch runtime bytecode transformations, internal reflection, framework instrumentation, or native bindings. Run `jdeps --jdk-internals`, check migration notes and framework compatibility, and **avoid masking issues long-term with `--add-opens`** whenever supported public APIs exist.

### 12.7. Encoding and Time

NIO `Files.readString`/`writeString` in the suite pass `StandardCharsets.UTF_8` explicitly, eliminating default-charset drift. Date/time tests use fixed `Instant` and `ZoneOffset` rather than local timezones. In production using `ZoneId` such as `Asia/Ho_Chi_Minh`, IANA `tzdb` updates can revise historical or future regional rules; test against domain requirements rather than hardcoding distant future `ZonedDateTime` strings blindly.

## 13. Extra Tests When Projects Use Java Agents or Module Upgrades

In a curriculum covering `Instrumentation`, `ClassFileTransformer`, and MXBeans, the baseline test covers only lightweight stable checks. When a service actually uses a Java agent:

1. Launch a separate child JVM with the approved `-javaagent`.
2. Package `Premain-Class` properly and verify the agent runs before `main`.
3. Scope transformers by internal class name, loader, and module.
4. Check `isRetransformClassesSupported()` and `isModifiableClass()` before retransforming.
5. Parse/emit bytecode via the standard Class-File API on Java 24+ or a supported bytecode library on older releases.
6. Never mutate `classfileBuffer` in place; never depend on JDK-internal ASM.
7. Verify actual observable method behavior rather than only logging transformer callbacks.
8. Test cleanup, non-auto-rollback behavior on removal, and class-loader re-entrancy failures.
9. Test compatibility alongside other agents (APM/coverage/mocking) and JDK module boundaries.
10. Never dynamically attach to unmanaged JVMs; since JDK 21, dynamic agent loading is tightened under JEP 451.

The baseline suite attaches no external agents, modifies no JDK files, opens no remote JMX ports, and ships no bytecode over networks. Run only tests authorized for your environment and data.

## 14. Regression Investigation for "Fails Only on Newer JDK"

When a check fails on JDK 27 after passing on JDK 25, never jump to "JDK 27 has a bug." Gather evidence first:

1. Are **exact commit, dependencies, config, and test data** identical?
2. Are `java -version`, vendor, patch, OS, and CPU verified?
3. Does the test depend on default locale, timezone, charset, wall clock, or hash iteration order?
4. Do JDK 27 release notes or CSRs document an intentional compatibility change?
5. Does the framework or driver bytecode version support JDK 27?
6. Is code reflecting into internals or calling a removed deprecated API?
7. Does the test contain timing races or missing latches/timeouts/cleanup?
8. Did failure occur during compilation, loading/linking, initialization, or runtime execution?
9. Does the stack trace report `UnsupportedClassVersionError`, `IllegalAccessError`, `ServiceConfigurationError`, `FactoryConfigurationError`, or `SQLFeatureNotSupportedException`?
10. Can it be isolated into a minimal reproducer like this suite?

**Goal:** isolate the root cause rather than adding mystery flags or deleting failing tests. Fix business code if at fault, upgrade libraries to supported versions if incompatible, or file a minimal reproducer with exact flags/versions if a genuine JDK regression occurs.

## 15. Common Pitfalls Matrix

| Mistake | Why Dangerous | Fix |
| --- | --- | --- |
| Treating preinstalled JDK 24 as a current production target in Nov 2026 | Non-LTS JDK 24 is already superseded | Target 25 LTS / 27 latest or a vendor-supported JDK |
| Reporting JDK 25 PASS after compiling with `--release 17` | Never ran on JDK 25 runtime | Execute the binary on real JDK 25 |
| Omitting JDK vendor/patch | Bugs and CVEs depend on exact builds | Record full provenance |
| Calling JDK 21 "latest LTS" in 2026 | JDK 25 is the latest LTS | Update roadmap baseline |
| Assuming all JDK 17 builds still get Oracle Premier Support after 2026-09 | Premier Support ended 2026-09 | Verify Extended Support / vendor entitlement |
| Running tests under machine default locale/zone | Output drifts across hosts | Pass explicit locale and offset |
| Using default charset for file I/O | Encoding breaks across OSes | Pass explicit UTF-8 |
| Using arbitrary `Thread.sleep` in concurrency tests | Flaky timing | Use `Future` timeouts and latches |
| Failing to shut down executors | Hanging CI / leaked threads | `finally` shutdown and await |
| Omitting `META-INF/services` from artifacts | `ServiceLoader` finds nothing | Test packaging |
| Leaving `Messages.properties` off the classpath | `MissingResourceException` | Copy resources into runtime output |
| Assuming StAX blocks XXE by default | Provider defaults vary | Deny DTD/entities + resolver + budgets |
| Claiming JDBC PASS because `DriverManager` exists | Never tested driver/DB | Mark `SKIP` or run real integration test |
| Assuming checking JMX thread count checks deadlocks | Insufficient coverage | Test `ThreadMXBean` deadlock APIs explicitly |
| Putting virtual-thread source in `--release 17` | API does not exist | Isolate Java 21 probe |
| Using Class-File API on JDK 17 | Final API added in 24 | Isolate Java 24+ probe |
| Running major-68 classes on JVM 21 | `UnsupportedClassVersionError` | Match target `--release` |
| Depending on internal JDK packages | Breaks on newer runtimes | Use public APIs or supported libraries |
| Hiding `SKIP` inside total `PASS` | Misleading reporting | Report explicit `SKIP` reasons |
| Checking stdout only without exit code | CI reports green on failures | Throw/exit non-zero when failed |
| Comparing performance from one run | JIT/GC noise | Use proper benchmarks / JFR |
| Logging JDBC secrets | Credential leak | Secret managers and redaction |
| Bundling test suite into production startup | Slows startup and alters state | Run as an isolated harness |
| Leaving temp files behind | Fills CI disk and leaks state | `finally` cleanup |
| Editing unrelated trackers/progress files | Out of scope | Modify only assigned artifacts |

## 16. Extension Exercises

### Exercise 1 — Run One Binary Across Multiple Runtimes

Build with `--release 17`. Run on real JDK 21, 25, and 27 paths and record the table:

| JDK | Vendor/Build | PASS | FAIL | SKIP | Runtime Evidence |
| --- | --- | --- | --- | --- | --- |
| 21 | Fill after running | Do not pre-fill | | | |
| 25 | Fill after running | Do not pre-fill | | | |
| 27 | Fill after running | Do not pre-fill | | | |

**Submission requirements:** command lines, exit codes, logs, and screenshots/reports as applicable. Never copy JDK 24 results into unexecuted rows.

### Exercise 2 — Intentionally Trigger a Test `FAIL`

Temporarily alter the FIFO assertion to expect `"B"` first after offering `"A"` then `"B"`; compile, run, and observe `FAIL 01 ...`, the failure summary, and non-zero exit code. Then revert the code. This proves the harness catches real failures instead of printing hardcoded "PASS."

### Exercise 3 — Missing SPI Resource

Delete `out/META-INF/services/GreetingProvider` in an isolated test build. Re-run and observe Check 04 fail. Restore the resource. This highlights that **classpath resources are part of the deployable artifact**, not just Java source.

### Exercise 4 — `ResourceBundle` Fallback

Delete `Messages_vi.properties` and predict the lookup result: with only the base bundle left, `title` resolves to `Default title` instead of `Vietnamese title`, causing the assertion to fail. Explain the difference between **locale candidate fallback** and **falling back to the default system locale**.

### Exercise 5 — XML Namespaces

Change the `<other>` item's namespace to `urn:demo` while keeping `code='C'` and content `99`. The cursor test now matches a third item and fails. Explain why matching `QName` beats checking local names alone in multi-namespace documents.

### Exercise 6 — NIO and Encoding

Add non-ASCII Vietnamese text into `sample` and verify roundtrips on both Windows and Linux. Never assert with charset-less `new String(bytes)`; pass `StandardCharsets.UTF_8` explicitly.

### Exercise 7 — Concurrent Boundedness

In `ArrayBlockingQueue<>(2)`, verify two `offer`s succeed and the third returns `false` before the consumer runs. Use `take` in the consumer and `Future.get(timeout)`. Explain why this tests **queue boundedness** without testing races or throughput.

### Exercise 8 — `JavaCompiler` API

Change the dynamically generated method `value()` to return `99` and update the assertion. Introduce a syntax error to inspect diagnostics while preserving temp-dir cleanup. Extend to multiple `JavaFileObject`s with cross-file references.

### Exercise 9 — Optional Modern Features

Run `VirtualThreadProbe` on runtime 21+. Run `ClassFileApiProbe` (compiled targeting 24) on runtime 25/27. On Java 17, record `SKIP_NOT_APPLICABLE` rather than calling virtual-thread compilation failure a Java 17 regression.

### Exercise 10 — Real JDBC Integration

When granted a test database, implement a transactional test:

- Read URL/user/password **from a secret manager or protected environment**.
- Match the driver to the DB engine and runtime.
- Create an isolated test schema/table.
- Use `PreparedStatement` parameters, never string-concatenating user values into SQL.
- Verify commit/rollback contracts.
- Verify `ResultSet` mapping, encoding, and `SQLXML` if supported by the driver.
- Close `Connection`/`Statement`/`ResultSet` cleanly via try-with-resources.
- Clean up test rows/schema even on failure.
- Log driver and DB versions while redacting secrets.
- Never run destructive DDL against a production database.

This lesson supplies **no** database, so never fabricate DB pass results.

## 17. Self-Check Questions

**1. What is the latest JDK as of November 2026?** JDK 27 feature release, GA 2026-09-15.

**2. What is the latest LTS release?** JDK 25 LTS.

**3. Is JDK 21 still supported?** Yes, depending on vendor and updates; Oracle Premier runs until at least 2028-09.

**4. Does JDK 17 automatically retain Oracle Premier Support after 2026-09?** No. Check Extended Support or vendor entitlements.

**5. Can running tests on JDK 24 be reported as JDK 25 PASS?** No.

**6. What does `javac --release 17` prove?** Compilation against Java 17 language/public APIs and emission of matching classfiles.

**7. Is `--release 17` identical to bare `--target 17`?** No; `--release` also restricts visible APIs to that target release.

**8. What is Java 17's classfile major version?** 61.

**9. Can a JDK 25 compiler's major-69 classfile run on JVM 17?** No; JVM 17 rejects newer classfile versions.

**10. Does latest Java 27 automatically work with every old framework?** No; test compatibility with all dependencies.

**11. Why use `Locale.forLanguageTag` and no-default-fallback `Control`?** So test results never depend on the host's default locale.

**12. Why separate StAX cursor and event tests?** They use distinct APIs and consumption models that can expose different provider bugs.

**13. Why disable external entities when parsing untrusted XML?** To mitigate XXE, SSRF, and unauthorized reads alongside secure configs and resource limits.

**14. What does a `ServiceLoader` provider need on the classpath?** The provider class and descriptor at `META-INF/services/<binary-interface-name>`.

**15. Does the `JavaCompiler` check require a JDK or work on any custom runtime image?** It requires compiler APIs/modules from a JDK; stripped images lacking a compiler will fail.

**16. Does checking JDBC API presence prove a `SQLXML` provider works in practice?** No.

**17. What should be reported when a real DB is unavailable?** `SKIP_ENVIRONMENT` with the reason, never `PASS`.

**18. Why enforce a timeout on `Future.get`?** To prevent CI jobs from hanging indefinitely.

**19. Why shut down `ExecutorService` in `finally`?** To prevent leaked threads and non-exiting JVMs.

**20. What risk arises when a failed test still exits 0?** CI can falsely mark broken builds green.

**21. Which target does `VirtualThreadProbe` build for?** Java 21.

**22. Which target does `ClassFileApiProbe` build for?** Java 24+, standard API since 24.

**23. Can Java 21 run a `ClassFileApiProbe` built as major 68?** No.

**24. Why test UTF-8 roundtrips and NFC separately?** Character encoding and Unicode normalization are orthogonal concerns.

**25. Why not assert expected output using `System.currentTimeMillis`?** Wall-clock dependence makes tests flaky.

**26. Can stacktraces, JMX, or diagnostic tests leak sensitive data?** Yes; control retention and protect logs.

**27. Why record vendor, OS, and architecture?** Helps isolate dependency, runtime, and environment-specific regressions.

**28. Should `--add-opens` be added unconditionally on JDK upgrades?** No; prefer updating code/libraries to supported public APIs.

**29. Should a Java 21+-only test be marked `FAIL` on JDK 17?** No; if outside the Java 17 contract, mark `SKIP_NOT_APPLICABLE`.

**30. What does a valid `PASS` record mean?** The check actually executed in the stated environment, assertions passed, exit code matched, and logs are traceable.

## 18. Comprehensive Testing Completion Checklist

- [ ] Verified **exact JDK vendor, build, and version** with current patches.
- [ ] Verified JDK version aligns with organizational **support policy**.
- [ ] Verified compiler target via `--release` and classfile major version.
- [ ] Verified bundled resource files (`.properties`, `META-INF/services`).
- [ ] Tested FIFO/LIFO, Unicode/UTF-8, locale fallback, StAX cursor/event, and JMX.
- [ ] Tested bounded concurrency, timeouts, and shutdown.
- [ ] Tested `JavaCompiler` dynamic compilation if required by the application.
- [ ] Tested NIO file I/O and cleanup.
- [ ] Refused to mark JDBC integration `PASS` without a real DB.
- [ ] Separated baseline, Java 21 virtual-thread probe, and Java 24+ Class-File probe.
- [ ] Executed the artifact on **every runtime** in the support matrix, not just compiled.
- [ ] Archived stdout, stderr, exit codes, and provenance.
- [ ] Classified `PASS`/`FAIL`/`SKIP`/`NOT_RUN` accurately.
- [ ] Added DB, agent, or module-path tests where actually used by the app.
- [ ] Avoided internal/deprecated APIs whenever public replacements exist.
- [ ] Evaluated compatibility beyond APIs: libraries/frameworks/drivers, TLS/security, performance.
- [ ] Avoided hardcoded reliance on default locale, timezone, or charset.
- [ ] Prevented credentials, dumps, and sensitive paths from leaking into logs.
- [ ] Defined clear release gates for all critical supported JDKs.

## 19. Conclusion

**Comprehensive testing across currently supported JDKs** involves far more than running `java -version` or compiling a source file. A trustworthy report distinguishes **build target**, **executed runtime**, **public APIs**, **behavioral semantics**, **external providers**, **DB/agent integrations**, and **vendor patch/support entitlements**.

As of **2026-11-05**, JDK 27 is the latest feature release and JDK 25 is the latest LTS; JDK 21 remains a maintained LTS, while JDK 17 should only be targeted under valid extended/vendor support entitlements. JDK 24/26 are not targets for new production feature lanes. The sample suite ran locally on **Zulu JDK 24.0.2** for validation: the Java 17 baseline achieved **13 PASS, 0 FAIL, 1 SKIP**, and both the Java 21 virtual-thread probe and Java 24 Class-File API probe compiled and passed on the same runtime. **JDK 17, 21, 25, and 27 were not executed in this environment** and must be run directly to complete a real support matrix.

Core takeaway: **state accurately what was tested and what was not**; a smoke harness must never masquerade as a full production compatibility certification.

### Official Documentation for Operations

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — LTS releases, feature releases, timelines, and support terms.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/) — current JDK builds and updates.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — compatibility changes in the current feature release.
- [Oracle javac command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html) — `--release`, `-encoding`, `-d`, and cross-compilation APIs.
- [Oracle Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/index.html) — latest Java SE APIs.
- [Oracle Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/index.html) — latest LTS APIs.
- [Oracle Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/index.html) — LTS APIs, virtual threads.
- [Oracle Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/index.html) — Java 17 baseline.
- [Oracle Java SE 27 ArrayDeque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html) — FIFO/LIFO/deque.
- [Oracle Java SE 27 ResourceBundle](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ResourceBundle.html) — locale bundles and fallback.
- [Oracle Java SE 27 ServiceLoader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ServiceLoader.html) — SPI resource/module providers.
- [Oracle Java SE 27 XMLInputFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html) — StAX XML parser configuration.
- [Oracle Java SE 27 ThreadMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadMXBean.html) — platform thread management.
- [Oracle Java SE 27 JavaCompiler](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/tools/JavaCompiler.html) — dynamic compiler tests.
- [Oracle Java SE 27 JDBC Connection](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html) — `SQLXML` and JDBC integration semantics.
- [Oracle Java SE 27 Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — virtual threads concepts.
- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484) — standard API since Java 24.
