# Organizing Source Code, Resources, Sample Data, and Run Commands

> **Chapter:** Practice Environment — module **JAVA_VERSION_JAVA23**. This lesson sets up a cleanly structured Java project separating source code, resources, test data, compilation outputs, and JAR files. The focus is on Java 23 tooling and conventions that continue to work well on modern JDKs—especially `javac --release`, classpaths, Markdown Javadoc, and build/packaging workflows.

**Currency note (29/11/2026):** The APIs and tools practiced here are **stable and remain valid across JDK 23–27**; `///` Markdown Javadoc was standardized in Java 23 (JEP 467). This lesson uses no preview features or legacy APIs. When creating new applications, prefer a vendor-supported JDK; set `--release 23` **only when you genuinely need to maintain Java 23's language and API floor**. Do not treat JDK 23—which has ended its regular public update cycle—as a default production choice.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish Java sources, compiled classes, main resources, test sources, test fixtures, and build artifacts.
2. Structure a project following the `src/main/java`, `src/main/resources`, `src/test/java`, `src/test/resources` conventions.
3. Align Java packages with file paths and run classes by fully qualified name.
4. Compile with `javac --release 23 -d ...` and verify the class-file version.
5. Run applications via `java -cp ...` on Linux/macOS and Windows using the proper classpath separator.
6. Read UTF-8 CSV data from the classpath and inside a JAR using `Class.getResourceAsStream`.
7. Create sample datasets, validate schemas, and report clear errors when resources are missing.
8. Write dependency-free smoke tests using fixtures isolated from production data.
9. Package an executable JAR containing the main class and required resources without bundling test fixtures.
10. Generate Markdown Javadoc with JDK 23+ `javadoc`.
11. Contrast running a single source file directly with building a multi-file project.
12. Design CI checks, verify the minimum runtime, and troubleshoot classpath, encoding, and JDK version errors.

**Prerequisites:** JDK 23 or newer with `java`, `javac`, `jar`, and `javadoc`; Bash or PowerShell. Examples use finalized Java 23 APIs and require neither `--enable-preview` nor third-party dependencies.

## 2. How Sources, Resources, and External Data Differ

| Component | Example Path | Purpose |
|---|---|---|
| Production source | `src/main/java/lab/Main.java` | Application Java code, compiled to `.class` |
| Main resource | `src/main/resources/data/orders.csv` | Placed on classpath/JAR for the program to read |
| Test source | `src/test/java/lab/SmokeTest.java` | Test code, never shipped with the product |
| Test resource | `src/test/resources/data/orders-small.csv` | Fixture used only during tests/CI |
| Build output | `build/classes/main`, `build/classes/test` | Regenerable outputs, never committed |
| Executable JAR | `build/java23-lab.jar` | Packaged artifact with manifest, classes, and main resources |
| External input | Uploaded files, mounted files, or databases | Independent lifecycle and access permissions outside the JAR |

A classic bug is `new File("src/main/resources/data/orders.csv")`, which works inside an IDE yet breaks when shipped as a JAR: the working directory may differ and the source tree no longer exists. For data bundled in a JAR, use a **resource stream**, never an assumed filesystem path.

~~~mermaid
flowchart TD
    A["src/main/java"] --> B["javac --release 23 -d"]
    B --> C["build/classes/main"]
    R["src/main/resources"] --> D["Classpath / JAR"]
    C --> D
    D --> E["java -cp or java -jar"]
    T["src/test/java"] --> U["build/classes/test"]
    V["src/test/resources"] --> W["Test classpath"]
    U --> W
    C --> W
    W --> X["lab.SmokeTest"]
~~~

## 3. Practice Directory Tree

~~~text
java23-lab/
├── README.md
├── .gitignore
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── lab/
│   │   │       └── Main.java
│   │   └── resources/
│   │       └── data/
│   │           └── orders.csv
│   └── test/
│       ├── java/
│       │   └── lab/
│       │       └── SmokeTest.java
│       └── resources/
│           └── data/
│               └── orders-small.csv
└── build/                     # Generated during build
    ├── classes/
    │   ├── main/
    │   └── test/
    ├── docs/
    └── java23-lab.jar
~~~

This follows the standard Maven/Gradle layout, yet works equally well when learning with plain `javac`. `src/main/java/lab/Main.java` declares `package lab;`, producing `build/classes/main/lab/Main.class` and running under the name **`lab.Main`**.

**Never merge test fixtures into main resources.** Test data belongs only on the test runtime classpath, whereas the deliverable should include only genuine application resources. The `build` directory should always be safely deletable and regenerable.

### Note on Packages

In real projects, you may split packages into `lab.model`, `lab.service`, and `lab.io` as needed. Do not create empty classes or packages just to look tidy. Package names govern how Java locates classes; resource lookup follows its own rules, explained in Section 6.

## 4. End-to-End Task: Reading Orders from CSV

Build a program that prints the order count and the total amount of orders whose status is `PAID`. The data is synthetic; use `BigDecimal` for exact decimal addition.

| ID | Amount | Status |
|---|---:|---|
| O-1001 | 125.50 | PAID |
| O-1002 | 20.00 | PENDING |
| O-1003 | 49.25 | PAID |
| O-1004 | 231.00 | PAID |

Expected output:

~~~text
records=4
paid=3
paid_total=405.75
~~~

Data flow structure:

~~~mermaid
flowchart LR
    A["orders.csv"] --> B["getResourceAsStream"]
    B --> C["UTF-8 BufferedReader"]
    C --> D["Schema validation"]
    D --> E["Order record"]
    E --> F["Filter PAID"]
    F --> G["BigDecimal total"]
~~~

**Intentional scope limit:** The CSV here has three simple columns with no quoted fields containing commas. The parser uses `split(",", -1)` to keep the focus on the Java environment. For complex CSVs, use a dedicated parser library and test quoting, escaping, and embedded newlines.

## 5. Main Resource: src/main/resources/data/orders.csv

Create a UTF-8 file without BOM:

~~~csv
order_id,amount,status
O-1001,125.50,PAID
O-1002,20.00,PENDING
O-1003,49.25,PAID
O-1004,231.00,PAID
~~~

Contract:

- Header must match `order_id,amount,status`.
- `order_id` must be non-blank.
- `amount` parses as a non-negative `BigDecimal` using `.` as the decimal separator.
- `status` is `PAID` or `PENDING`.
- Blank lines are skipped; wrong column counts or malformed values throw `IOException` with the line number.
- The file is saved as UTF-8; do not rely on the OS default encoding.
- Never commit sensitive data or secrets into resources, because anyone receiving the JAR can extract them.

## 6. Complete Code: src/main/java/lab/Main.java

~~~java
package lab;

import java.io.BufferedReader;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/// **Java 23** practice application.
///
/// - Reads CSV from the *classpath*.
/// - Validates the schema.
/// - Computes totals using BigDecimal.
public final class Main {

    private Main() {
    }

    enum Status {
        PAID, PENDING
    }

    record Order(String id, BigDecimal amount, Status status) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(status, "status");
            if (id.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException(
                        "Invalid order id or amount");
            }
        }
    }

    /// Reads a UTF-8 resource from the classpath root.
    ///
    /// @param resource resource path starting with a forward slash
    /// @return validated orders
    /// @throws IOException if the resource is missing or data is invalid
    static List<Order> readOrders(String resource) throws IOException {
        if (resource == null || !resource.startsWith("/")) {
            throw new IllegalArgumentException(
                    "Resource must start with /");
        }

        InputStream input = Main.class.getResourceAsStream(resource);
        if (input == null) {
            throw new FileNotFoundException(
                    "Missing classpath resource: " + resource);
        }

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(input, StandardCharsets.UTF_8))) {

            if (!"order_id,amount,status".equals(reader.readLine())) {
                throw new IOException(
                        "Unexpected CSV header in " + resource);
            }

            List<Order> orders = new ArrayList<>();
            String line;
            int lineNumber = 1;

            while ((line = reader.readLine()) != null) {
                lineNumber++;
                if (line.isBlank()) {
                    continue;
                }

                String[] cells = line.split(",", -1);
                if (cells.length != 3) {
                    throw new IOException(
                            "Expected three columns at line " + lineNumber);
                }

                try {
                    orders.add(new Order(
                            cells[0].strip(),
                            new BigDecimal(cells[1].strip()),
                            Status.valueOf(cells[2].strip())));
                } catch (IllegalArgumentException ex) {
                    throw new IOException(
                            "Invalid CSV data at line " + lineNumber, ex);
                }
            }

            return List.copyOf(orders);
        }
    }

    static BigDecimal paidTotal(List<Order> orders) {
        return orders.stream()
                .filter(order -> order.status() == Status.PAID)
                .map(Order::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) throws IOException {
        List<Order> orders = readOrders("/data/orders.csv");
        long paid = orders.stream()
                .filter(order -> order.status() == Status.PAID)
                .count();

        System.out.println("records=" + orders.size());
        System.out.println("paid=" + paid);
        System.out.println("paid_total="
                + paidTotal(orders).toPlainString());
    }
}
~~~

### Key Points to Understand

1. `package lab` determines both the class name `lab.Main` and the `lab/` directory in the output.
2. `record` has been standard since Java 16; `BigDecimal` and `try-with-resources` are stable APIs.
3. `Class.getResourceAsStream("/data/orders.csv")` searches from the classpath root, not the working directory.
4. The API returns `null` when a resource is missing; the code converts that into a diagnostic `FileNotFoundException`.
5. `StandardCharsets.UTF_8` specifies the CSV file's encoding; `javac -encoding UTF-8` specifies the Java source file's encoding.
6. The reader is closed by try-with-resources even if parsing throws an exception.
7. `List.copyOf` returns an unmodifiable list to prevent post-parse mutation bugs.
8. `///` is Markdown Javadoc syntax **standardized in Java 23** (JEP 467).
9. No preview feature is used here, so `--enable-preview` is unnecessary.

**Do not treat this parser as a production payment system.** Production data needs uniqueness checks, decimal scale/rounding rules, max row limits, currency validation, and error-handling policies.

## 7. Resource Names and Filesystem Paths Are Not the Same

~~~text
In the repository:
src/main/resources/data/orders.csv

Name on the classpath:
data/orders.csv

When reading via Class:
Main.class.getResourceAsStream("/data/orders.csv")
~~~

| Access Pattern | Meaning |
|---|---|
| `Main.class.getResourceAsStream("/data/orders.csv")` | Resolves from the classpath root |
| `Main.class.getResourceAsStream("data/orders.csv")` | Resolves relative to the package: `lab/data/orders.csv` |
| `new File("src/main/resources/data/orders.csv")` | Reads relative to the **working directory**; unsafe when packaged in a JAR |
| `Files.newBufferedReader(Path, UTF_8)` | Reads an external file outside the JAR |

When a resource lives inside a JAR, its URL typically starts with `jar:`. Never assume `Path.of(url.toURI())` turns it into a normal OS file. **Read via `InputStream`** whenever it is a bundled resource.

In a **named module**, resource lookup is also subject to module encapsulation rules. This example intentionally uses the **classpath (unnamed module)** to keep the initial environment focused.

## 8. Test Data: src/test/resources/data/orders-small.csv

Create the file:

~~~csv
order_id,amount,status
T-001,10.00,PAID
T-002,2.50,PENDING
~~~

Expected totals: **2 records**, **1 PAID**, PAID total **10.00**. The test dataset intentionally differs from the main resource so a misconfigured test classpath stands out immediately.

Never copy real user data or sensitive information into test fixtures. In production systems, add fixtures covering malformed headers, negative amounts, invalid statuses, BOMs, Unicode, and oversized files.

## 9. Test Code: src/test/java/lab/SmokeTest.java

This is a standalone test using `main` and `AssertionError`, without needing JUnit:

~~~java
package lab;

import java.io.FileNotFoundException;
import java.io.IOException;
import java.math.BigDecimal;
import java.util.List;

public final class SmokeTest {
    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws IOException {
        List<Main.Order> orders =
                Main.readOrders("/data/orders-small.csv");

        check(orders.size() == 2, "Expected two orders");
        check(orders.getFirst().id().equals("T-001"),
                "Unexpected first test order");
        check(Main.paidTotal(orders)
                        .compareTo(new BigDecimal("10.00")) == 0,
                "Expected paid total 10.00");

        try {
            Main.readOrders("/data/missing.csv");
            throw new AssertionError(
                    "Missing resource must fail");
        } catch (FileNotFoundException expected) {
            check(expected.getMessage()
                            .contains("Missing classpath resource"),
                    "Missing-resource message not useful");
        }

        System.out.println("SMOKE TEST PASSED");
    }
}
~~~

Output:

~~~text
SMOKE TEST PASSED
~~~

`Main.readOrders`, `Main.paidTotal`, and `Main.Order` are package-private, so tests in the same `package lab` can call them directly. As a project grows, extract the parser into a dedicated service class and adopt a testing framework.

**Do not rely solely on Java's `assert` keyword** unless you are certain `-ea` is enabled on the JVM. `assert` is disabled by default, whereas `throw new AssertionError` in the example above always runs.

## 10. Build and Run Commands on Bash/Linux/macOS

From the `java23-lab/` directory:

~~~bash
java --version
javac --version
javac --help

mkdir -p build/classes/main build/classes/test
~~~

### Compiling Production Source

~~~bash
javac --release 23 -encoding UTF-8 \
  -d build/classes/main \
  src/main/java/lab/Main.java
~~~

`javac -d` writes class files into package folders, **but does not automatically copy CSV files** from `src/main/resources`. Therefore, you must add the resource root to the classpath when running.

### Running the Application

~~~bash
java -cp "build/classes/main:src/main/resources" lab.Main
~~~

Expected:

~~~text
records=4
paid=3
paid_total=405.75
~~~

The colon `:` separates classpath entries on Linux/macOS.

### Compiling and Running the Smoke Test

~~~bash
javac --release 23 -encoding UTF-8 \
  -cp "build/classes/main:src/main/resources" \
  -d build/classes/test \
  src/test/java/lab/SmokeTest.java

java -cp "build/classes/test:build/classes/main:src/test/resources:src/main/resources" \
  lab.SmokeTest
~~~

`src/test/resources` appears only on the test runtime classpath. Every `Stream`, resource reader, and file handle in the program has its own lifecycle; never copy test fixtures into the main JAR.

## 11. Equivalent Commands on Windows PowerShell

On Windows, classpath entries are separated by **`;`**, never `:`.

~~~powershell
java --version
javac --version

New-Item -ItemType Directory -Force -Path "build/classes/main","build/classes/test" | Out-Null

javac --release 23 -encoding UTF-8 -d build/classes/main src/main/java/lab/Main.java
if ($LASTEXITCODE -ne 0) { throw "Main compile failed" }

java -cp "build/classes/main;src/main/resources" lab.Main
if ($LASTEXITCODE -ne 0) { throw "Main execution failed" }

javac --release 23 -encoding UTF-8 -cp "build/classes/main;src/main/resources" -d build/classes/test src/test/java/lab/SmokeTest.java
if ($LASTEXITCODE -ne 0) { throw "Test compile failed" }

java -cp "build/classes/test;build/classes/main;src/test/resources;src/main/resources" lab.SmokeTest
if ($LASTEXITCODE -ne 0) { throw "Smoke test failed" }
~~~

Commands are written on single lines to avoid PowerShell line-continuation syntax errors. Checking `$LASTEXITCODE` inspects the exit status of external Java tools; when the test throws `AssertionError`, the command exits non-zero so CI stops.

## 12. Packaging an Executable JAR with Resources

When running compiled classes directly, the examples put `src/main/resources` on the classpath. When distributing an application, however, you need a single artifact holding **both bytecode and default data** so it no longer depends on the source tree.

### 12.1. Creating the JAR

On Bash:

~~~bash
jar --create --file build/java23-lab.jar --main-class lab.Main \
  -C build/classes/main . \
  -C src/main/resources .
~~~

On PowerShell (single line):

~~~powershell
jar --create --file build/java23-lab.jar --main-class lab.Main -C build/classes/main . -C src/main/resources .
~~~

Options explained:

| Option | Role |
|---|---|
| `--create` | Create a new JAR |
| `--file build/java23-lab.jar` | Specify the output file path |
| `--main-class lab.Main` | Generate manifest with the entry point |
| `-C build/classes/main .` | Package all compiled main classes into the JAR |
| `-C src/main/resources .` | Place resources at the **root** of the archive |
| No test paths | Exclude test classes and fixtures from the production JAR |

**Do not package only `Main.class`:** `Main.java` declares a nested record and enum, so the compiler also emits `Main$Order.class` and `Main$Status.class`. Packaging the entire `build/classes/main` tree preserves all internal class dependencies.

### 12.2. Inspecting the Archive

~~~shell
jar --list --file build/java23-lab.jar
~~~

Expected entries (order may vary):

~~~text
META-INF/
META-INF/MANIFEST.MF
lab/
lab/Main.class
lab/Main$Order.class
lab/Main$Status.class
data/
data/orders.csv
~~~

**Do not** expect `data/orders-small.csv` or `lab/SmokeTest.class` inside the production JAR. If they appear, your build process included test inputs in the wrong artifact scope.

### 12.3. Running the Packaged Artifact

~~~shell
java -jar build/java23-lab.jar
~~~

Expected output:

~~~text
records=4
paid=3
paid_total=405.75
~~~

The program now reads `data/orders.csv` **from inside the JAR** via `getResourceAsStream`. There is no need to copy `src/main/resources` to the deployment host alongside the JAR.

### 12.4. Difference Between -jar and -cp

| Command | Meaning |
|---|---|
| `java -cp "build/classes/main:src/main/resources" lab.Main` | Reads classes and resources from two directories on Linux/macOS |
| `java -cp "build/classes/main;src/main/resources" lab.Main` | Equivalent command on Windows |
| `java -jar build/java23-lab.jar` | Launcher reads the entry point from the JAR manifest |
| `java lab.Main` | Works only if the default classpath happens to contain `lab/Main.class` |

When `-jar` is specified, the launcher treats that JAR as the source of user classes; do not assume `java -cp helper.jar -jar app.jar` automatically adds external dependencies to the classpath. If your project relies on third-party libraries, use proper distribution/manifest/build packaging and test the **real** JAR.

## 13. Running from a Different Working Directory

A key benefit of bundled resources is that **classpath lookup does not depend on the current working directory**.

Example invocation from another directory (path is illustrative):

~~~text
java -jar /home/developer/java23-lab/build/java23-lab.jar
~~~

The program still finds `/data/orders.csv` inside the archive. By contrast, files opened via `Path.of("orders.csv")` still depend on the working directory; never conflate the two access modes.

### Handling Duplicate Resource Names

If two classpath entries both contain `data/orders.csv`, lookup typically resolves the copy appearing **earlier** in the search order. Reduce collision risk:

- Use distinct namespaces such as `data/orders.csv` and `fixtures/orders-small.csv`.
- Never place `src/test/resources` on the production classpath.
- Inspect JAR contents with `jar --list`.
- During diagnostics, `Main.class.getResource("/data/orders.csv")` reveals the resolved URL, though avoid logging sensitive file paths or URLs publicly.

### JAR Resources Are Read-Only

Treat JAR resources as **read-only inputs** at runtime. If business logic must write, update, or persist state, use an external directory, database, or object storage. Never treat `src/main/resources` as a mutable write location in deployment.

## 14. Reading External Files with Files, Not the Classpath

If a CSV file comes from an operator or is mounted into a container, it is **not a bundled resource**.

Example snippet placed inside a method receiving `String fileName`:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of(fileName).toAbsolutePath().normalize();

try (BufferedReader reader =
        Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    String header = reader.readLine();
    System.out.println("Header=" + header);
}
~~~

This snippet **does not compile standalone** outside a class/method; it illustrates reading external input.

| Data Source | API to Use | Characteristics |
|---|---|---|
| Resource inside JAR | `Class.getResourceAsStream` | Bundled with app, classpath-relative name |
| File on OS | `Files.newBufferedReader(Path, UTF_8)` | OS permissions, absolute/relative path |
| User-uploaded data | Storage API with validation | Never trust supplied filename or contents |
| Database/queue | Dedicated client/API | Connections, transactions, and timeouts |

**Security note:** `Path.normalize()` alone does not prevent symlink escapes or path traversal outside an allowed directory. For untrusted input, enforce a canonical root directory check, validate permissions, apply quotas, and validate content types. Never put secrets, private keys, tokens, or real PII into `src/main/resources` or fixtures.

## 15. Source-File Mode: Handy, Not a Replacement for Project Builds

The JDK lets you run a small single-file program directly. Create `Hello.java`:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println(
                "Java feature=" + Runtime.version().feature());
    }
}
~~~

Run it:

~~~shell
java Hello.java
~~~

This is a supported shortcut that avoids invoking `javac` manually first. However:

- Distinguish **source-file launch** from running compiled classes via `java lab.Main`.
- Do not assume source-file mode packages resources, test fixtures, or JARs.
- With multiple packages, dependencies, and annotation processors, an explicit build pipeline is required.
- Do not assume `java src/main/java/lab/Main.java` automatically includes `src/main/resources` on the classpath when no resource root is configured.
- Do not project newer post-Java 23 source-file mode enhancements onto JDK 23 expectations.

**Rule:** `java Hello.java` fits small single-file experiments; `javac -d` + `java -cp` + `jar` fits organizing sources, resources, tests, and packaged artifacts.

## 16. Markdown Javadoc: Stable Feature Since Java 23

**JEP 467** brought triple-slash documentation comments into the Javadoc tool:

~~~java
/// Normalizes a string using a **simple rule**.
///
/// - Trims leading whitespace.
/// - Trims trailing whitespace.
///
/// @param value the string to normalize
/// @return the normalized string
public static String normalize(String value) {
    return value.strip();
}
~~~

This is an illustrative method to place inside a class, not a standalone executable file.

In `Main.java`, `///` comments precede the class and method. Use **JDK 23 or newer** to render them:

~~~bash
javadoc -encoding UTF-8 -d build/docs -sourcepath src/main/java lab
~~~

PowerShell uses the same single-line command:

~~~powershell
javadoc -encoding UTF-8 -d build/docs -sourcepath src/main/java lab
~~~

The output is HTML in `build/docs`, **not a classpath resource**. Markdown Javadoc supports CommonMark inside documentation comments; it is not a preview feature and requires no `--enable-preview`.

### Javadoc Output Is Not a Runtime Resource

| Item | Example | Role |
|---|---|---|
| Markdown Javadoc | `///` in source | API documentation |
| README | `README.md` | Usage/build guide |
| Generated docs | `build/docs` | HTML for viewing/publishing |
| Bundled resource | `src/main/resources/data/orders.csv` | File read by the app at runtime |
| Test fixture | `src/test/resources/data/orders-small.csv` | Test input |

When using `package-info.java` or `doc-files/*.md` to expand package documentation, follow Javadoc tool conventions and never mix them into runtime resources.

### --release Differs from javadoc Version

`javac --release 23` restricts syntax, classfiles, and APIs at compile time. It **does not change** the `javadoc` binary used to render documentation. If a build runs a JDK 25 compiler alongside an older doclet, documentation output can differ from expectations; verify both `javac --version` and `javadoc --version`.

## 17. Maven and Gradle: Automating as the Project Grows

Build tools adopt the same `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources` conventions shown here.

| Task | Pure JDK Commands | Maven/Gradle |
|---|---|---|
| Compile | `javac --release -d` | Compiler plugin/task |
| Copy resources | Add roots to classpath/JAR | Process resources phase/task |
| Test | Build test classpath manually | Test framework/tasks |
| Package JAR | `jar --create` | Packaging task/plugin |
| Javadoc | `javadoc -d` | Documentation task |
| Dependencies | Declare classpath JARs manually | Dependency management |

### Maven

A `pom.xml` snippet:

~~~xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Under Maven's Standard Directory Layout, resources are processed by convention during the lifecycle. However, `mvn package` **does not automatically ensure** the JAR embeds transitive dependencies or a `Main-Class` manifest attribute for `java -jar`. Configure packaging plugins appropriately and test the resulting artifact.

### Gradle Kotlin DSL

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
    options.encoding = "UTF-8"
}
~~~

Here a **JDK 25 compiler toolchain** compiles for **Java 23**. `options.release` sets the language/API/class target, not the JDK used by tests or production. If a new application targets only JDK 25 LTS, set target 25 rather than keeping release 23 just because of the course module name.

## 18. Environment Reproducibility: README and .gitignore

The README should document:

1. Minimum JDK, compiler JDK, and how to check versions.
2. Source/resource/test layout and entry point `lab.Main`.
3. Bash/PowerShell commands to compile, run main, run smoke test, and package the JAR.
4. Expected outputs: `records=4`, `paid_total=405.75`, `SMOKE TEST PASSED`.
5. CSV parser limitations and resource path conventions.
6. Policy against placing secrets or production data into JARs.
7. How to inspect archive entries, Javadoc, and runtime versions.
8. Reminder that Java 23 Markdown Javadoc is **final** and needs no preview flag.

Suggested `.gitignore`:

~~~gitignore
/build/
/target/
/.gradle/
*.class
*.log
.DS_Store
~~~

**Never ignore `src/main/resources` or `src/test/resources`**: they contain version-controlled inputs required so every machine and CI runner shares identical test data. Avoid accidentally deleting sources when cleaning build outputs: verify your working directory and target paths, or use the build tool's `clean` task.

## 19. Java 23–27 Compatibility Verification Matrix

~~~shell
java --version
javac --version
javac --help
javap -verbose build/classes/main/lab/Main.class
~~~

When compiled with `--release 23`, `Main.class` metadata must show:

~~~text
major version: 67
~~~

| Java Target | Class-File Major |
|---|---:|
| Java 17 | 61 |
| Java 21 | 65 |
| **Java 23** | **67** |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 27 | 71 |

**What `--release` does:** constrains the syntax, class-file target, and Java platform APIs available to source code. **What it does not do:** automatically guarantee third-party dependencies, JNI/native libraries, custom runtime images, reflection, or security providers work on the minimum JDK.

A project required to run on JDK 21 should set `--release 21`; if targeting only JDK 25 or 27, match the true compatibility floor. For production deployments in 2026, avoid committing to JDK 23 support if you cannot patch and test that release.

## 20. CI: From Source to Verifiable Artifact

~~~mermaid
flowchart TD
    A["Checkout exact commit"] --> B["Select and verify JDK"]
    B --> C["Compile main --release 23"]
    C --> D["Run main + resource root"]
    D --> E["Compile/run SmokeTest + fixture"]
    E --> F["Package JAR with main resources"]
    F --> G["jar --list and java -jar"]
    G --> H["Check exit code, output, artifact"]
    H --> I["Test on committed supported runtimes"]
    I --> J["Publish if all gates pass"]
~~~

| Gate | What Must Be Verified |
|---|---|
| Compilation | `javac --release 23` succeeds and class-file major matches |
| Main smoke | Outputs `records=4`, `paid=3`, `paid_total=405.75` |
| Test smoke | `SMOKE TEST PASSED`; missing resource is detected |
| Packaging | Manifest has main class; `data/orders.csv` exists inside JAR |
| Test isolation | `orders-small.csv` and `SmokeTest.class` are absent from the production JAR |
| Artifact smoke | `java -jar` succeeds without access to the source tree |
| Runtime compatibility | Artifact and dependencies run cleanly on every supported JDK |
| Security | No secrets, PII, sensitive logs, or test credentials inside the archive |

**Never run only `java -cp` and declare the JAR valid.** Omitted resources frequently show up only under `java -jar`, because IDEs and dev commands add `src/main/resources` to the classpath directly.

In CI reports, log the **JDK vendor/build**, OS, architecture, `--release` target, artifact checksum/provenance, and test status. Never dump the full environment if tokens or passwords are present.

## 21. Common Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `error: release version 23 not supported` | Compiler older than Java 23 or lacks target support | Check `javac --version` and `javac --help`; pick a suitable toolchain |
| `Could not find or load main class lab.Main` | Wrong classpath, package, or uncompiled | Use `-d` and the fully qualified name `lab.Main` |
| `ClassNotFoundException` | Class or dependency missing from classpath | Verify directories/JARs and command flags |
| `Missing classpath resource: /data/orders.csv` | Omitted `src/main/resources` root | Add resource root to classpath or package into JAR |
| Main works in IDE, fails in JAR | IDE adds resource path automatically; JAR missed file | Inspect with `jar --list`; fix `-C` option |
| `no main manifest attribute` | JAR lacks an entry point | Package with `--main-class lab.Main` |
| `NoClassDefFoundError: Main$Order` | JAR missing nested record class | Package the entire `build/classes/main` directory |
| Test cannot find `orders-small.csv` | Missing test resource root on test classpath | Add `src/test/resources` |
| CSV header invalid despite looking right | BOM, encoding mismatch, or hidden whitespace | Save as UTF-8 without BOM matching the exact schema |
| `Invalid CSV data at line ...` | Amount or status violates contract | Inspect reported line; fix fixture or parser |
| `NoSuchMethodError` on older JDK | API/dependency incompatible with runtime | Check `--release` and dependencies |
| `UnsupportedClassVersionError` | Bytecode newer than JVM | Compile for a lower target or upgrade the JVM |
| Colon `:` in Windows classpath | Wrong OS separator | Use semicolon `;` |
| Semicolon `;` in Unix classpath | Wrong OS separator | Use colon `:` |
| Wrong version of resource loaded | Multiple classpath entries share the same resource name | Avoid collisions; inspect lookup URL |
| `javadoc` fails to parse `///` | `javadoc` tool is too old | Use JDK 23+ |
| Works locally, fails on server | Relative path into `src` used | Use classpath resource or properly configured external file |
| Data inside JAR cannot be updated | Bundled JAR resources are immutable | Use external storage for mutable data |

## 22. Practice Exercises

1. **Recreate the directory tree** from Section 3 and explain why main and test resources are kept separate.
2. **Rename package** `lab` to `demo.orders`, updating directory paths and the runtime class name.
3. **Modify dataset:** add another `PAID` order and calculate the expected count and total before running.
4. **Schema check:** deliberately alter the CSV header, observe the error, and confirm a clear diagnostic is returned.
5. **Validation:** add a negative amount, an unknown status, and a short row; verify reported line numbers.
6. **Unicode:** use an ID with Vietnamese characters, save as UTF-8, and explain the difference between source and data encodings.
7. **Classpath:** run Main without the resource root; explain why the class loads while the CSV cannot be found.
8. **Cross-OS:** write valid `java -cp` commands for both Bash and PowerShell.
9. **Test fixture:** expand `orders-small.csv`, update assertions, and avoid real user data.
10. **Packaging:** build a JAR omitting main resources, observe the failure, then fix it and confirm `data/orders.csv`.
11. **Nested classes:** verify `Main$Order.class` and `Main$Status.class` are inside the JAR.
12. **Exclude tests:** prove `orders-small.csv` and `SmokeTest.class` do not appear in the production archive.
13. **Change working directory:** run the JAR by absolute path from another folder and explain why resource lookup still works.
14. **Resource collision:** place two colliding resources on the test classpath and describe the classpath-order risk.
15. **Javadoc:** add a `///` Markdown comment and generate HTML with JDK 23+ `javadoc`.
16. **Source-file mode:** run `java Hello.java` and compare it against the compile + package workflow.
17. **External input:** write a method reading a `Path` that enforces an allowed root directory and UTF-8 encoding.
18. **Maven:** configure `maven.compiler.release=23` to mirror the structure and inspect packaged resources.
19. **Gradle:** use a current JDK toolchain with `options.release=23` and explain why compile target differs from runtime.
20. **Classfile:** use `javap -verbose` to verify Java 23's major 67.
21. **CI:** build a pipeline checking compile, main run, test run, JAR contents, and standalone artifact execution.
22. **Security:** analyze why secrets/PII must never be committed and why `Path.normalize()` alone does not block symlink traversal.
23. **Currency:** classify Markdown Javadoc (final since 23) versus Java 23 preview features, and explain why this lesson needs no `--enable-preview`.

**Completion criteria:** You have a Java 23 project separating sources, resources, and fixtures, compiled with `--release 23`, running cleanly via both `java -cp` and `java -jar`, with a verified JAR containing only main classes/resources, passing fixture checks, and clear understanding that Markdown Javadoc is a stable feature.

## 23. Official and Valuable References

1. Oracle, [`javac` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release`, `-d`, `--class-path`.
2. Oracle, [`javac` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — compiler still supports compiling for earlier releases within compiler limits.
3. Oracle, [`java` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html) — `-cp`, `-jar`, and source-file mode.
4. Oracle, [`java` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — OS-specific classpath separators and launcher.
5. Oracle, [`jar` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/jar.html) — `--create`, `--main-class`, `--list`, and `-C`.
6. Oracle, [`Class.getResourceAsStream` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/Class.html) — relative and absolute resource lookup.
7. Oracle, [`Module.getResourceAsStream` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/Module.html) — resource encapsulation rules in named modules.
8. OpenJDK, [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — Markdown Javadoc final since JDK 23.
9. Oracle, [Markdown in Documentation Comments — JDK 24](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — `///` syntax and CommonMark.
10. Oracle, [`javadoc` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — generating HTML API docs.
11. Apache Maven, [Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout) — `src/main/java`, `src/main/resources`, `src/test/java`, `src/test/resources` layout.
12. OpenJDK, [JEP 247: Compile for Older Platform Versions](https://openjdk.org/jeps/247) — design of `--release`.
13. Oracle, [`BigDecimal` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/math/BigDecimal.html) — exact decimal arithmetic.
14. Oracle, [`Files` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/nio/file/Files.html) — reading external files with explicit encoding.
15. Oracle, [`javap` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javap.html) — checking class-file version.

> **Remember:** Java sources live in `src/main/java`; runtime resources in `src/main/resources`; tests and fixtures in `src/test/java` and `src/test/resources`. `javac -d` **creates only class files** and does not copy CSV files automatically. When running, include **both the classes root and resource root** on the classpath, or package both into an executable JAR via `jar -C`. `Class.getResourceAsStream` reads bundled resources even from inside a JAR. **`///` Markdown Javadoc is a standard feature since Java 23** and remains applicable on modern JDKs.
