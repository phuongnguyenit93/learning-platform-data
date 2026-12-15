# Building a Console Utility with Simple Source Files and Module Import Preview

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Java 24 Integrated Practice.
>
> **Objective:** Create a console utility running from **a single Java file** without declaring a `public class`, using **instance `main`** and **module import**; parse a UTF-8 log file, aggregate statistics and report data errors, optionally read content over HTTPS; practice enabling preview in **JDK 24**, verifying output, and migrating to **JDK 25+** once both features are standardized.

**Technical status as of 29/11/2026:** On **JDK 24**, **JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)** and **JEP 494 — Module Import Declarations (Second Preview)** are **two preview language features**, so `--enable-preview` must be enabled with version 24. Starting from **JDK 25**, both have become **standard features**: **JEP 512 — Compact Source Files and Instance Main Methods** and **JEP 511 — Module Import Declarations**. Therefore, this lesson uses **JDK 24 preview to understand the syntax history**, while writing the program in a way that **can be recompiled on JDK 25/26/27 without preview**.

**One change not to miss:** JDK 24 automatically static-imports methods of `java.io.IO` such as `println(...)` in simple source files; **JDK 25 moves `IO` to `java.lang.IO` and no longer automatically static-imports those methods**. Therefore, the main program uses `System.out.println` / `System.err.println` to maintain compatibility across JDKs. If you encounter JDK 24 sample code using `println("Hi")`, change it to `IO.println("Hi")` or `System.out.println("Hi")` when moving to JDK 25+.

## 1. Practical Problem Statement: The `EventReport` Utility

An operations team has events from multiple services. Each line in a text file has the form:

`YYYY-MM-DD|LEVEL|SERVICE|MESSAGE`

Example:

~~~text
# events.txt — leading # indicates a comment
2026-11-29|INFO|billing|invoice created
2026-11-29|WARN|billing|retry queued
2026-11-29|ERROR|checkout|gateway timeout
2026-11-29|INFO|checkout|request recovered
~~~

Requirements for **version 1**:

1. Run from **a single file `EventReport.java`**, with **no enclosing class declaration** and **no Maven/Gradle required**.
2. Have `void main(String[] args)` as an **instance main method**.
3. Use `import module java.net.http;` to use `HttpClient`, `HttpRequest`, and `HttpResponse`, without writing individual imports for each HTTP class.
4. Read the file from `--file events.txt` as UTF-8, or read data over HTTPS with `--url https://...` when the learner has a trusted endpoint.
5. Ignore blank lines and lines starting with `#`; validate the ISO date, level, service, and message.
6. Aggregate **total valid lines**, **total invalid lines**, **counts by level**, and **counts by service**. The group ordering must be **deterministic** for easy comparison.
7. Report errors with line numbers, never silently accepting invalid input. If there are malformed lines, still print the report, but **the process must return exit code 3**.
8. Return **exit code 2** on invalid arguments, missing file, HTTP failure, or interruption.
9. Provide `--help` and instructions for running on JDK 24/newer JDKs.
10. Require no third-party libraries, database, external build tool, Security Manager, or native access permissions.

**Exercise boundary:** This is a **simple delimited file** reader, not an RFC 4180 CSV parser. Quoting/escaped delimiters are not supported in the first three columns. `MESSAGE` content is allowed to contain `|` because the parser splits into **at most four parts**. Service names allow only `A–Z`, `a–z`, digits, `_`, `-`, length 1–40 for predictable testing.

### 1.1. Expected Output Example

With the four valid data lines above:

~~~text
Valid events: 4
Invalid lines: 0
By level:
  ERROR: 1
  INFO: 2
  WARN: 1
By service:
  billing: 2
  checkout: 2
~~~

The report is sorted in **alphabetical order by key**, independent of `HashMap` iteration order or whether the JVM changes its implementation.

## 2. Essential Background Before Writing Code

### 2.1. Simple Source Files in JDK 24

Minimal example:

~~~java
void main() {
    System.out.println("Xin chao Java 24");
}
~~~

No need for:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Xin chao Java 24");
    }
}
~~~

With a **simple compilation unit**, the compiler automatically declares an **implicitly declared class** enclosing the fields/methods in the file. This is still **Java**, not a separate DSL or shell script.

Key points to remember:

- `void main()` and `void main(String[] args)` can be **instance methods**, requiring neither `static` nor `public`.
- If `main(String[] args)` is present, the launcher prefers that signature to pass arguments.
- Helper methods and nested types can be placed **directly in the same file**, without declaring an enclosing class.
- The implicitly declared class is a `final` top-level class in the unnamed package; **its name cannot be referenced directly in Java source code**.
- Suitable for small utilities, exercises, and prototypes; do not create a public library API for large software from an implicitly declared class.
- The launcher's source-file mode has existed since JDK 11; **what is new in JDK 24 is the preview of simple source and instance main syntax**, not the first time `java File.java` has existed.

### 2.2. Module Import Declarations in JDK 24

Syntax:

~~~java
import module java.net.http;
~~~

It brings all **public top-level types** from the packages exported by module `java.net.http` into **on-demand import scope**. When writing code, you can use:

~~~java
HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.org/")).GET().build();
~~~

Without needing:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
~~~

**Do not confuse:** `import module java.net.http;` is **not** `requires java.net.http;` in `module-info.java`. An import statement makes **type names convenient to use in source code**; it does **not** create a named module for the program and does **not** replace module dependencies/module resolution when packaging a runtime with `jlink`.

### 2.3. Why Does the Example Use `java.net.http` Instead of Only `java.base`?

JDK 24 **simple source files already automatically import module `java.base`**. Therefore:

~~~java
// PLACED in a JDK 24 simple source file:
// This is a redundant import, used only to illustrate the syntax.
import module java.base;

void main() {
    List<String> values = List.of("a", "b");
    System.out.println(values);
}
~~~

You do not need the declaration above to use `List`, `Map`, `Path`, `Files`, `LocalDate`, or `Collectors` in a simple source file. If an exercise only uses `java.base`, it is easy to think you are testing module import when in fact **that import is completely redundant**.

Therefore, the project will use `import module java.net.http;`, a module **outside `java.base`**, and **actually invoke `HttpClient`** in `--url` mode. This clearly demonstrates the purpose of JEP 494.

### 2.4. Versions and Differences in Execution

| Feature | JDK 24 | JDK 25+ |
| --- | --- | --- |
| Source without outer class declaration | **JEP 495, fourth preview** | **JEP 512, standard; new name: compact source files** |
| Instance main | Preview | Standard |
| `import module M;` | **JEP 494, second preview** | **JEP 511, standard** |
| Enable flag | `--enable-preview` | **Not required** for these two features |
| Console `println("...")` in simple source | Yes, auto-imports `java.io.IO.*` | **No longer auto-imports static methods** |
| `IO.println("...")` | `java.io.IO` is a preview API | `java.lang.IO`, must explicitly qualify class `IO` |
| `System.out.println("...")` | Works consistently | Works consistently |

The details above are documented in Oracle JDK 24/25 documentation and JEPs 495/494/512/511. This is why **you should not develop new code on JDK 25+ using old preview flags just to "mimic Java 24"**.

## 3. Creating Input Data

Create a file named `events.txt` in the same directory as `EventReport.java`, **UTF-8** encoded, and copy the exact content:

~~~text
# Demo event log
2026-11-29|INFO|billing|invoice created
2026-11-29|WARN|billing|retry queued
2026-11-29|ERROR|checkout|gateway timeout
2026-11-29|INFO|checkout|request recovered
~~~

Accepted format:

| Field | Rule | Example |
| --- | --- | --- |
| Date | `LocalDate.parse` with ISO-8601 yyyy-MM-dd, must be a valid calendar date | `2026-11-29` |
| Level | `INFO`, `WARN`, `ERROR`; case-insensitive in input | `WARN` |
| Service | Only `[A-Za-z0-9_-]`, length 1–40 | `checkout` |
| Message | Must not be empty; may contain `|` | `retry|backoff` |

`# comment` lines or blank lines are **skipped** and not counted as error lines. The program **does not expand `~` and does not pass paths to a shell**; it only reads the file's bytes at the user-supplied path.

**Note for Windows:** Save the file as UTF-8 without BOM to avoid an unexpected BOM at the start of the date column. The examples in this lesson use ASCII characters so output remains consistent across environments.

## 4. Complete Solution: Single File `EventReport.java`

The program below **targets JDK 24** when run with preview enabled. It avoids `java.io.IO.println` so it does not depend on the import behavior changed in JDK 25. The Java code uses **`record`, `switch expression`, `Streams`, `java.time`, and `HttpClient`** — all APIs/syntax supported in JDK 24.

~~~java
import module java.net.http;

// No public class EventReport declaration.
// The methods/records below belong to the implicitly declared class.

record Event(LocalDate date, String level,
             String service, String message) { }

record Report(List<Event> events, List<String> errors) { }

void main(String[] args) {
    if (args.length == 1 && args[0].equals("--help")) {
        usage();
        return;
    }

    try {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Expected --file PATH or --url HTTPS_URL");
        }

        String input = switch (args[0]) {
            case "--file" -> Files.readString(
                    Path.of(args[1]), StandardCharsets.UTF_8);
            case "--url" -> fetch(URI.create(args[1]));
            default -> throw new IllegalArgumentException(
                    "Unknown option: " + args[0]);
        };

        Report report = analyze(input);
        printReport(report);

        if (!report.errors().isEmpty()) {
            // Data has errors: the report is still printed for investigation.
            System.exit(3);
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        System.err.println("Interrupted while fetching input");
        System.exit(2);
    } catch (IOException | IllegalArgumentException ex) {
        System.err.println("Input error: " + ex.getMessage());
        usage();
        System.exit(2);
    }
}

void usage() {
    System.out.println("Usage:");
    System.out.println("  EventReport.java --file events.txt");
    System.out.println("  EventReport.java --url https://trusted.example/events.txt");
    System.out.println("  EventReport.java --help");
}

String fetch(URI uri) throws IOException, InterruptedException {
    // Only use HTTPS with an explicitly trusted endpoint.
    if (!"https".equalsIgnoreCase(uri.getScheme())) {
        throw new IllegalArgumentException("Only HTTPS URLs are allowed");
    }

    HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

    if (response.statusCode() != 200) {
        throw new IOException("HTTP status: " + response.statusCode());
    }
    if (response.body().length() > 200_000) {
        throw new IOException("Response is too large for this demo");
    }
    return response.body();
}

Report analyze(String text) {
    List<Event> accepted = new ArrayList<>();
    List<String> rejected = new ArrayList<>();
    Set<String> levels = Set.of("INFO", "WARN", "ERROR");

    // -1 keeps trailing empty segments; blank lines are still skipped.
    String[] lines = text.split("\\R", -1);

    for (int i = 0; i < lines.length; i++) {
        String line = lines[i].strip();
        if (line.isEmpty() || line.startsWith("#")) {
            continue;
        }

        // Split into at most 4 columns so MESSAGE may contain |.
        String[] columns = line.split("\\|", 4);
        if (columns.length != 4) {
            rejected.add("line " + (i + 1) + ": expected 4 columns");
            continue;
        }

        try {
            LocalDate date = LocalDate.parse(columns[0].strip());
            String level = columns[1].strip()
                    .toUpperCase(Locale.ROOT);
            String service = columns[2].strip();
            String message = columns[3].strip();

            if (!levels.contains(level)) {
                throw new IllegalArgumentException("unknown level");
            }
            if (!service.matches("[A-Za-z0-9_-]{1,40}")) {
                throw new IllegalArgumentException("invalid service");
            }
            if (message.isEmpty()) {
                throw new IllegalArgumentException("empty message");
            }

            accepted.add(new Event(date, level, service, message));
        } catch (DateTimeParseException | IllegalArgumentException ex) {
            rejected.add("line " + (i + 1) + ": " + ex.getMessage());
        }
    }

    return new Report(List.copyOf(accepted), List.copyOf(rejected));
}

void printReport(Report report) {
    Map<String, Long> byLevel = report.events().stream()
            .collect(Collectors.groupingBy(
                    Event::level, TreeMap::new, Collectors.counting()));
    Map<String, Long> byService = report.events().stream()
            .collect(Collectors.groupingBy(
                    Event::service, TreeMap::new, Collectors.counting()));

    System.out.println("Valid events: " + report.events().size());
    System.out.println("Invalid lines: " + report.errors().size());

    System.out.println("By level:");
    byLevel.forEach((key, count) ->
            System.out.println("  " + key + ": " + count));

    System.out.println("By service:");
    byService.forEach((key, count) ->
            System.out.println("  " + key + ": " + count));

    // Error details go to stderr so CI tools can easily distinguish them.
    report.errors().forEach(error ->
            System.err.println("Rejected " + error));
}
~~~

**Important limitation of the HTTPS part:** `BodyHandlers.ofString` buffers the entire body in memory **before** the code checks the `200_000`-character limit. Therefore, this is **not a defense against malicious large payloads**. It is only suitable for **trusted endpoints in an exercise**. A production tool must enforce a **byte limit while streaming**, specify redirect/content-type policies, protect against SSRF if run on a server, and manage credentials without logging sensitive data.

## 5. Explaining the Java Mechanisms Behind the Solution

### 5.1. Why Is `import java.util.List;` Not Needed?

Even with only the line:

~~~java
import module java.net.http;
~~~

the program can still use `List`, `ArrayList`, `Set`, `TreeMap`, `Collectors`, `LocalDate`, `Files`, `Path`, `Duration`, and `StandardCharsets` because **simple source files automatically import-on-demand all public types in the exported packages of `java.base`**. Not all regular Java source files share this behavior.

If you convert the code into a regular `public class EventReport`, you must add the appropriate imports or write `import module java.base;` when using JDK 25+ where module imports are standard; on JDK 24, module imports are still preview.

### 5.2. `void main(String[] args)` Does Not Need `static`

This is an **instance main**; the launcher automatically instantiates the implicitly declared class and calls `main`. The `String[] args` parameter allows passing `--file`/`--url`/`--help`. If you only need to greet the user, `void main()` also works.

**Do not misunderstand:** `main` no longer requires `public static` in the entry-point forms described by JEP 495/512, but classes belonging to an API/library need appropriate types and access modifiers. **Do not strip `public class` from every class in a large application** just because of this concise console style.

### 5.3. `record` as a Nested Type Inside the Implicit Class

~~~java
record Event(LocalDate date, String level,
             String service, String message) { }
~~~

In a simple source file, `Event` is a member type of the implicit class. It provides an immutable data carrier and accessor methods such as `level()` or `service()`, eliminating getter boilerplate. `record` has been a standard Java feature since JDK 16 and is **not part of Java 24 preview**.

### 5.4. Why Use `Locale.ROOT` When Uppercasing LEVEL?

~~~java
String level = input.toUpperCase(Locale.ROOT);
~~~

Machine values like `INFO`/`WARN`/`ERROR` must be normalized using locale-independent rules. Using the default locale can cause case-conversion rules to vary by region. For user-facing display names, pass the user's actual locale instead.

### 5.5. `TreeMap` for Deterministic Report Ordering

`Collectors.groupingBy(Event::level)` does not guarantee the output order of keys. Using the overload:

~~~java
Collectors.groupingBy(
        Event::level, TreeMap::new, Collectors.counting())
~~~

produces results with keys sorted in natural order, making CI snapshots easier to read and less flaky. The input record order is still preserved in `List<Event>`, while the summary does not depend on it.

### 5.6. Why Do Data Errors Have a Different Exit Code?

Console tools are often invoked from shells and CI; separating statuses:

| Exit code | Meaning in this exercise | Example |
| --- | --- | --- |
| `0` | Data read successfully with no malformed lines; `--help` also completes | Valid file |
| `2` | Invalid arguments or data source error | Missing file, HTTPS error, invalid URL |
| `3` | One or more malformed lines; partial statistics printed | Invalid date, missing column, invalid level |

This is **a convention of this custom utility**, not a universal mandatory Java rule. CI can inspect the exit code instead of matching fragile log strings.

## 6. Running on JDK 24: Enabling Preview Properly

### 6.1. Running the Source File Directly

Using **`java` from JDK 24**, from the directory containing `EventReport.java` and `events.txt`:

~~~bash
java --version
java --enable-preview --source 24 EventReport.java --file events.txt
~~~

`--source 24` selects **source level 24**; `--enable-preview` enables the two preview syntax features. The arguments `--file events.txt` are placed **after the source file name**, so they are passed into the program's `String[] args`, **not** treated as JVM options.

In source-file mode, the launcher **compiles in memory and runs**, without requiring a separate `javac` invocation for a single-file tool. The Java launcher has supported source-file mode since JDK 11; JDK 24 expands the accepted source and entry-point forms. Do not write `java --release 24`: `--release` is a **`javac`** option, whereas the launcher uses `--source`.

### 6.2. Compiling to Class Files First and Running

~~~bash
javac --enable-preview --release 24 EventReport.java
java --enable-preview EventReport --file events.txt
~~~

JDK 24's `javac` may choose `EventReport` as the generated class name from the file name, but an **implicitly generated class name is an implementation detail**; other Java code must not rely on importing or referencing it as a public API. For this practice exercise, **source-file launch** is least likely to confuse learners about the class name.

**Do not** run Java 24 preview class files on JDK 25/26/27 merely by adding `--enable-preview`. Preview class files are tied to **the exact Java release** that produced them. To use a newer runtime, **recompile from source** with the appropriate compiler.

### 6.3. No Native Flags, Module Exports, or JVM Internals Needed

This application uses only **public Java SE APIs**. It does not need:

- `--add-exports` or `--add-opens`.
- `--enable-native-access`.
- `--enable-preview` for `record` or `HttpClient` themselves (the flag only serves the two **JDK 24 preview syntax features**).
- `-Djava.security.manager=allow`; the Security Manager is permanently disabled as of JDK 24.
- Any external libraries outside the JDK.

If the tool reports `java.net.http` is missing due to a custom `jlink` image, include the module in the runtime or run on a full JDK—do **not** use flags opening JDK internals as a workaround.

## 7. Running on JDK 25/26/27: No Preview Required

On JDK 25 and later, **JEP 511 and JEP 512 have standardized** the two features, so you can run:

~~~bash
java --version
java EventReport.java --file events.txt
~~~

Or compile with that runtime's compiler:

~~~bash
javac EventReport.java
java EventReport --file events.txt
~~~

The main program uses `System.out.println`, so it is unaffected by JDK 25 removing the **implicit static import of `println`/`readln`**. Short demos using JDK 24's `java.io.IO` must be updated to `java.lang.IO` on JDK 25+; do not carry old imports into new builds.

**Do not use `javac --enable-preview --release 24` on JDK 25+** to compile preview features **of an older release**. On a newer JDK, recompile using the standardized syntax without enabling preview. If your code also uses **another preview feature** of the newer JDK, that is a separate concern requiring that release's preview setting.

## 8. Step-by-Step Verification Practice

### Step 1 — Valid Input

~~~bash
java --enable-preview --source 24 EventReport.java --file events.txt
~~~

On JDK 24, expected output matches Section 1: `Valid events: 4`, `Invalid lines: 0`, `INFO: 2`, `WARN: 1`, `ERROR: 1`, `billing: 2`, `checkout: 2`.

### Step 2 — Malformed Input

Create `events-bad.txt` with content:

~~~text
2026-11-29|INFO|billing|created
2026-02-30|INFO|billing|invalid date
2026-11-29|DEBUG|checkout|unknown level
bad-row
2026-11-29|ERROR|checkout|
~~~

Run:

~~~bash
java --enable-preview --source 24 EventReport.java --file events-bad.txt
~~~

Expected:

- `Valid events: 1`.
- `Invalid lines: 4`.
- Messages `Rejected line 2`, `line 3`, `line 4`, and `line 5` on **stderr**.
- Process exit code is **3**.

**Linux/macOS (bash)**:

~~~bash
echo $?
~~~

**Windows PowerShell**:

~~~powershell
$LASTEXITCODE
~~~

The line `2026-02-30` is a non-existent date; `LocalDate.parse` must reject it. Do not automatically "adjust" an invalid date to another date without a business rule.

### Step 3 — Invalid Arguments

~~~bash
java --enable-preview --source 24 EventReport.java --file missing.txt
java --enable-preview --source 24 EventReport.java --wrong anything
java --enable-preview --source 24 EventReport.java --help
~~~

Expected:

| Command | Result |
| --- | --- |
| Non-existent file | Input error message, exit `2` |
| Unknown option | Argument error message, exit `2` |
| `--help` | Usage instructions, exit `0` |

### Step 4 — Verifying Module Import via HTTPS Mode

Use only **your own HTTPS endpoint or a trusted test source** returning `200 OK` with valid log-formatted content. Sample command:

~~~bash
java --enable-preview --source 24 EventReport.java --url https://your-domain.example/events.txt
~~~

`your-domain.example` is a **placeholder**, not an endpoint with pre-hosted data. If you do not have a server yet, you **can still complete the entire core exercise** using `--file`; the HTTPS step is an enhancement demonstrating that the module import is genuinely used.

Reading the code:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

The `HttpClient` class comes from `java.net.http` via **`import module java.net.http;`**. A module import does not initiate network connections on its own; a connection only happens when the user selects `--url` and the program calls `client.send(...)`.

**Security:** Do not pass untrusted user-supplied `--url` values into a backend service as a URL-fetching API without SSRF/egress controls. In this console exercise, use only trusted HTTPS endpoints; if extending into a production tool, cap size **before/during download**, block unwanted redirects, configure auth, and explicitly configure proxy/egress rules.

## 9. Test Matrix Ready for CI

| Case | Input/action | Expected | Test type |
| --- | --- | --- | --- |
| T01 | `--file events.txt` | 4 valid, 0 errors; exit `0` | Happy path |
| T02 | Empty file | 0 valid, 0 errors; exit `0` | Edge |
| T03 | Only comments/blank lines | 0 valid, 0 errors | Edge |
| T04 | Date `2026-02-30` | 1 invalid | Validation |
| T05 | Level `debug` | 1 invalid | Validation |
| T06 | Level `warn` | Normalized to `WARN` | Normalization |
| T07 | Service empty, >40 chars, contains `/` | Invalid | Validation |
| T08 | Message `foo|bar` | Still accepted as 1 message | Delimiter limit |
| T09 | Line missing columns | Invalid | Validation |
| T10 | Non-existent file | Exit `2` | Input error |
| T11 | `--help` | Exit `0` | CLI |
| T12 | `--url http://...` | Exit `2` because only HTTPS is accepted | Scheme restriction |
| T13 | HTTPS endpoint returns 404 | Exit `2` | Network error |
| T14 | Data has 1 bad line and 3 good lines | Prints partial summary, exit `3` | Exit semantics |
| T15 | JDK 24 without `--enable-preview` | Compiler reports preview feature not enabled | Compile negative |
| T16 | Rerun source with JDK 25+ without preview | Compiles/runs on newer JDK | Portability |
| T17 | Explicit `java.io.IO` from JDK 24 code on JDK 25 | Error or requires code update per JEP 512 | Migration awareness |
| T18 | Reorder lines with identical data | Group totals and key ordering remain stable | Determinism |

These expectations apply to **this exercise's code**, not as universal rules for every CLI.

### 9.1. Why Not Only Snapshot Raw Console Output?

- `stdout` holds report data; `stderr` holds errors. The interleaving between **the two streams** can differ when external tools merge them.
- Test data files should use fixed UTF-8 encoding and not depend on the current OS locale/date.
- The program prints counts via `String` concatenation rather than locale-sensitive `NumberFormat`, so numeric formatting is unaffected by CLDR.
- Verify the **exit code** and key report fields rather than checking a single substring and treating it as sufficient.

### 9.2. Testing Whether Preview Is Actually Required

On **JDK 24**, try running without preview:

~~~bash
java --source 24 EventReport.java --file events.txt
~~~

Because the source uses **two JDK 24 preview features**, the compiler/launcher must reject it. Do not infer from `java.io.IO` being auto-imported that module imports are already standard; **JDK 24** is still a preview release for both JEPs.

## 10. Why Not Use `java.io.IO` Directly in the Main Solution?

A very short example on **JDK 24**:

~~~java
void main() {
    println("Hello, Java 24!");
}
~~~

On JDK 24, this works because simple source files **implicitly static-import methods of `java.io.IO`**. However, **JDK 25 / JEP 512**:

1. Changed the terminology to **compact source files**.
2. Moved `IO` from `java.io` to **`java.lang.IO`**.
3. **Removed implicit static imports**. You must call `IO.println("...")` or explicitly write `import static java.lang.IO.*;` if you want the unprefixed form.

Therefore, for an exercise meant to be **portable to current JDKs**, using:

~~~java
System.out.println("Hello");
~~~

is the simplest and most stable choice. This clearly illustrates a key goal of the Java 24 module: **distinguishing preview syntax tied to a specific release from standardized APIs/syntax that remain supported going forward**.

## 11. Module Imports Are Not the Answer for Every Program

Module import is import-on-demand; if you import multiple modules exporting classes with the same simple names, ambiguity can occur.

Conflicting example on JDK 24:

~~~java
import module java.base;
import module java.desktop;

void main() {
    // List could be java.util.List or java.awt.List:
    // List<String> names = List.of("A", "B");
}
~~~

To disambiguate, use a **single-type import** or a fully qualified name:

~~~java
import module java.desktop;
import java.util.List; // Specific import takes precedence over module import-on-demand.

void main() {
    List<String> names = List.of("A", "B");
    System.out.println(names);
}
~~~

This is a short example to **explain resolution**, not a recommendation to bring the entire `java.desktop` module into a CLI that only uses collections. Oracle also notes the conflict between `java.lang.classfile.Label` and `java.awt.Label` when importing both `java.base` and `java.desktop`.

**Usage rule:** Module imports are ideal when you need many public types from the same module and face few name collisions. When a public API needs stability or a team wants exact dependency visibility, explicit imports remain a strong choice. Do not blindly write `import module java.se;` just to "get every class": it increases ambiguity and obscures dependencies.

## 12. Tiered Extensions to the Exercise

### Level A — Basic Console

- Add `--count-only` to print only the total number of valid lines.
- Add `--level ERROR` to filter the report by severity.
- Add `--service billing` to filter by a known service.
- On duplicate options or missing values, return exit `2` with a clear message.
- Extract `parseOptions` from `main`; add a validated `Options` record.

**Completion criteria:** The program remains a single file, runs in JDK 24 source-file mode with preview, and recompiles on JDK 25+.

### Level B — Predictable I/O

- Stream large files line-by-line with `Files.lines(path, UTF_8)` and `try-with-resources` instead of loading the entire file into RAM.
- Cap line length or total record count before allocating.
- Support `--output result.txt` to write to a valid path without accidental overwrite.
- Handle UTF-8 BOM inputs with an explicit rule, rather than **blindly stripping arbitrary leading Unicode characters**.
- Write tests for CRLF/LF and a final line without a trailing newline.

### Level C — Advanced Statistics with Streams

- Aggregate by `LocalDate` and `service`.
- Find **top N services** with a tie-breaker by service name.
- Compute `ERROR` ratio over total events; guard against division by zero.
- Add a JSON summary **properly escaped** using a standard library or restricted output fields; never concatenate untrusted messages into JSON without escaping.
- JDK 24 has **Stream Gatherers (JEP 485) standardized**, so you can try `Gatherers.windowFixed(5)` to group records into batches; no preview is needed for Gatherers. This is an **optional extension**, not required for the core CLI.

### Level D — HTTP and Security

- Switch from `BodyHandlers.ofString` to streaming body handling with a **byte limit enforced during reads**.
- Restrict host/port or enforce an endpoint allowlist if the utility is invoked from a web service.
- Ensure redirects cannot accidentally reach localhost, cloud metadata, or internal networks.
- Add appropriate authentication and never log tokens/passwords.
- Configure bounded retry with backoff, avoiding infinite retries and duplicate results.
- Log timestamps and non-sensitive response metadata without dumping raw production data.

### Level E — Transitioning to a Long-Term Maintainable Application

- Split `Event`, `Report`, parser, CLI, and HTTP reader into separate classes/packages.
- Factor aggregation logic into **unit-testable pure functions**.
- Use `module-info.java` if named-module packaging is genuinely needed, declaring `requires java.net.http;` per JPMS.
- Choose a maintained JDK and lock the Java toolchain version in CI.
- Build a runtime image with `jlink` containing only required modules and locale data.
- Run `jdeps --jdk-internals` and `jdeprscan` to check dependencies before migration; run integration tests on the target runtime.

## 13. Self-Assessment Questions and Guided Answers

**Question 1.** Why does the program not need `import java.util.List;` yet does need `import module java.net.http;`?

*Guide:* Simple source files automatically import module `java.base`; `HttpClient` resides in module `java.net.http`, outside `java.base`.

**Question 2.** Why is `--enable-preview` needed on JDK 24 but not for these two features starting in JDK 25?

*Guide:* JEP 495/494 were preview in JDK 24; JEP 512/511 standardized them in JDK 25.

**Question 3.** When running `java --enable-preview --source 24 EventReport.java --file events.txt`, which parts are VM/launcher options and which parts are received by the program?

*Guide:* Options before `EventReport.java` are handled by the Java launcher; `--file events.txt` after the file name goes into `main(String[] args)`.

**Question 4.** Why is JDK 24-style `println("...")` discouraged in code intended to be recompiled on JDK 25?

*Guide:* JDK 25 moved `IO` and removed the auto-import of static methods; use `System.out.println` or `IO.println` as appropriate.

**Question 5.** When encountering a line `2026-02-30|INFO|billing|test`, why should you not automatically adjust it to the last day of the month?

*Guide:* `LocalDate.parse` catches non-existent dates; adjusting without a business rule masks corrupt data.

**Question 6.** Why is `TreeMap` better than `HashMap` when deterministic output is needed for CI comparisons?

*Guide:* Deterministic key ordering reduces non-deterministic test output.

**Question 7.** Why does `record Event(...)` in the file not require adding a public class?

*Guide:* It is a member record of the implicitly declared class; a simple source file still has a single entry point.

**Question 8.** Why are accepting only HTTPS and disabling redirects in `--url` still insufficient to serve as a backend URL fetcher?

*Guide:* Remote payloads, SSRF, DNS rebinding, memory limits before/during download, and network permissions require dedicated controls.

**Question 9.** If `java EventReport.java ...` runs on JDK 25, why won't a preview class file built on JDK 24 run on JDK 25?

*Guide:* Preview class files are tied to VM release compatibility; you must recompile from source on the newer JDK.

**Question 10.** When migrating to a modular JPMS application, why are `import module java.net.http;` and `requires java.net.http;` not the same?

*Guide:* `import` resolves type names in source code; `requires` declares module dependencies/readability in a named module.

## 14. Common Errors and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `... is a preview feature and is disabled by default` | Running/building on JDK 24 without `--enable-preview` | Supply both `--enable-preview` and source/release 24 |
| `invalid flag: --release` when running `java` | Confusing compiler and launcher options | `java --source 24`; `javac --release 24` |
| `release version 24 not supported` | Using an older JDK | Check `java --version` and `javac --version` |
| `cannot find symbol: HttpClient` | Missing `import module java.net.http;` or missing module | Add module import; verify full JDK/custom image |
| `import module ... is a preview feature` | Preview not enabled on JDK 24 | Enable proper flags; do not use `--add-opens` |
| `cannot find symbol: println` on JDK 25 | Relying on old implicit IO static imports | Use `System.out.println` or `IO.println` |
| `NoSuchFileException` | Wrong relative path | Check current working directory and file path |
| `Invalid value for ...`, exit 3 | Invalid log data | Fix input file; do not ignore errors |
| HTTP status other than 200 | Endpoint failure or auth/redirect | Check HTTP status; keep HTTPS/trusted host |
| `OutOfMemoryError` when reading a large URL | Entire body buffered in memory | Stream body with a real size cap |
| Level output order varies | Unordered map used | Use `TreeMap` or sort keys |
| Ambiguous `List`/`Label` import error | Module imports share simple names | Use explicit single-type import or fully qualified name |
| Using `--enable-preview` on JDK 25 to run JDK 24 class files | Preview class files bind to major version | Recompile with the target JDK |
| Program output garbled in console | Unexpected charset/terminal | Use UTF-8 explicitly; verify terminal/CI |
| Other preview JEPs like Structured Concurrency | Those APIs remain preview depending on JDK | Do not confuse with standardized JEP 511/512 |

## 15. Practical Deliverable Grading Rubric

| Category | Points | Criteria |
| --- | ---: | --- |
| Java 24 syntax | 20 | Single simple source file, `void main(String[] args)`, runs with preview flags |
| Module imports | 15 | `import module java.net.http;` and genuinely uses `HttpClient` |
| I/O / validation | 20 | UTF-8 file, validates date/level/service/message, reports invalid line numbers |
| Accurate aggregation | 15 | Accurate totals + per-level/per-service counts, deterministic output |
| CLI/exit status | 10 | `--help`, exit 0/2/3 per specification |
| Safety and errors | 10 | HTTPS-only, no redirects, timeouts configured; explains body size limitation |
| Newer JDK compatibility | 10 | Recompiles on JDK 25+ without preview, does not rely on old `java.io.IO` |
| **Total** | **100** | Exercise quality target |

Learners without their own HTTPS endpoint **should not be forced to hit an arbitrary website** to complete the exercise. They can review the `--url` branch syntactically and run the file/CLI tests, then test HTTPS in an organization-provided sandbox environment.

## 16. Conclusions on Using These Features Today

- **Simple source / compact source files** are well suited for **single-file scripts, teaching, small utilities, API experiments, and short tasks**.
- **Module import** reduces import clutter when a module exports many packages; **it does not turn the program into a named module**.
- On **JDK 24**, both features remain **preview**; to practice this exact version, enable `--enable-preview` at both compile time and runtime.
- On **JDK 25/26/27**, both are **standardized** and can be used without preview flags for these syntax features.
- The difference between **JDK 24's `java.io.IO`** and **JDK 25+'s `java.lang.IO`** is an important example showing that old preview code may need adjustment when finalized.
- Do not force every Java application into a single-file CLI; as scale grows, split classes, tests, and dependencies, and choose a build tool and a maintained JDK.
- Other components in the Java 24 module (Stream Gatherers, Class-File API, virtual threads, AOT, ML-KEM) are independent areas; add them when solving **real requirements**, rather than forcing multiple JEPs into one console tool.

## 17. Official Sources for Version Verification

1. [OpenJDK JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): changes in JDK 24, implicit class, instance main, and automatic imports.
2. [OpenJDK JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): `import module M;` syntax and semantics/import ambiguities.
3. [Oracle JDK 24 — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): `void main`, implicit `java.base`, and static methods of `java.io.IO`.
4. [Oracle JDK 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): usage, class name conflicts, and relationship to module exports.
5. [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): `javac --enable-preview --release 24` and `java --enable-preview`.
6. [Oracle JDK 24 — The java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): source-file mode, order of options and program arguments, `--source`.
7. [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): finalized in JDK 25.
8. [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): finalized in JDK 25, relocated `IO` and updated import semantics.
9. [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms standard JEP 511/512 and removal of automatic static IO import.
10. [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): standard guide for JDK 25+.
11. [Oracle JDK 24 — HttpClient API](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpClient.html): timeouts, redirect policy, and HTTP client.
12. [Oracle JDK 24 — Files API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/file/Files.html) and [LocalDate API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/LocalDate.html): UTF-8 I/O and date validation.
13. [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): Stream Gatherers API finalized in JDK 24, for the optional extension exercise.

**Key takeaway:** This lesson demonstrates **two specific JDK 24 preview syntax features**, yet the programming approach **remains applicable today** because both were standardized in JDK 25. `EventReport.java` both exercises implicit class/instance main and `import module java.net.http;` and delivers practical value: reading data, validating, aggregating with streams, handling errors, and returning CI-friendly exit codes. Use **JDK 24 + `--enable-preview`** when studying that specific release, and **recompile on JDK 25+ without preview** for new applications; in particular, do not rely on the old `java.io.IO` automatic static `println` behavior that has changed.
