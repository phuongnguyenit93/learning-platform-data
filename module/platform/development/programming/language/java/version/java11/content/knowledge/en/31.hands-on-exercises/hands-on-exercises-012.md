# Capstone Exercise on a Supported JDK Using Still-Applicable Java 11 Knowledge

## 1. Problem Statement and Expected Deliverables

Build a **single-file Java** command-line utility `OpsAudit` to read UTF-8 operational logs, validate record structure, summarize event severity counts, write a deterministic report, and **optionally** check an HTTPS endpoint status using `HttpClient`. The exercise runs completely **offline** when no URL is supplied, allowing repeatable testing without depending on public services.

Key point of the title: **Java 11 is the API/language baseline being practiced; the runtime environment should be a JDK actively supported and security-patched by a vendor.** As of November 2026, you can choose **JDK 25 LTS**, or **JDK 21 LTS** if your organization receives updates on that release line from its vendor. Verify the exact patch level, support policy, license, and `JAVA_HOME`/`PATH` in your deployment environment. A release with a high version number that has reached end-of-updates does not meet operational requirements.

Verification sources: [Eclipse Temurin Support](https://adoptium.net/support/), [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html). Support lifecycles depend on the vendor and are subject to change.

**Deliverables:** `OpsAudit.java`, `events.log`, `report.txt`; use `javac --release 11` to verify the code calls only Java 11 features/APIs, then execute on an up-to-date LTS JDK. No dependencies outside Java SE are required.

## 2. Data Specification, Correctness, and Error Handling

Each record line in `events.log` has the form:

```text
<ISO-8601-UTC>|<LEVEL>|<SERVICE>|<MESSAGE>
```

Example:

```text
2026-11-07T08:02:00Z|ERROR|api|Hết hạn chờ | retry
```

Rules: timestamps must parse via `Instant.parse`; levels must be `INFO`, `WARN`, or `ERROR` (case-insensitive with `Locale.ROOT`); service and message must be non-blank. Any `|` inside the message is preserved by `split("\\|", 4)`. This is a minimal log format for the exercise, **not a general-purpose CSV/JSON parser** with quoting, escaping, or multiline records.

Skip blank lines and comment lines starting with `#` after `strip()`. On any malformed record, halt, print the **original physical line number** to `stderr`, exit with code 1, and do not create a report. Count events per level, group by service sorted by name, and determine the earliest/latest timestamps. If no usable records remain after filtering, report an error as well.

The output report path must **not already exist**; write with UTF-8 and `CREATE_NEW`. If `--health-url <URL>` is supplied, accept only a trusted HTTPS URI, apply timeouts, and do not follow redirects automatically. Print the HTTP status code into the report, without treating any status code as definitive proof that the application is healthy.

```mermaid
flowchart TD
    A["events.log UTF-8"] --> B["Files.readString + String.lines"]
    B --> C{"Validate each line"}
    C -->|Invalid| F["stderr + exit 1"]
    C -->|Valid| D["Stream, group, min/max"]
    D --> E{"Has --health-url?"}
    E -->|Yes| G["HttpClient HTTPS + timeout"]
    E -->|No| H["Health: skipped"]
    G --> I["Build report"]
    H --> I
    I --> J["writeString UTF-8, CREATE_NEW"]
```

## 3. Java 11 Knowledge That Remains Valuable

| Component | Reason for use | Notes |
| --- | --- | --- |
| `Path.of`, `Files.readString`, `Files.writeString` | Paths and charset-explicit text I/O | Specify `StandardCharsets.UTF_8`; `readString` holds content in RAM, suited for small/medium files. |
| `String.lines()` | Line splitting independent of CRLF/LF/CR | Strips line terminators; does not preserve original input byte layout. |
| `String.strip()`, `String.isBlank()` | Trim boundary whitespace, detect blank fields | Uses `Character.isWhitespace`, which does not cover every Unicode space character (e.g., NBSP). |
| `String.repeat(int)` | Report separator underline | Requires a non-negative repeat count. |
| `Optional.isEmpty()` | Handle absence of a first timestamp | Never call `get()` on an empty Optional. |
| `java.net.http.HttpClient` | Standard HTTPS client, timeouts, and status handling | Set both connect and request timeouts; never pass untrusted URLs. |
| `Stream`, `Collectors.groupingBy`, `TreeMap` | Aggregation and deterministic output | Streams arrived in Java 8 and **remain valuable**, though not a new Java 11 feature. |
| `Instant`, `List.copyOf` | UTC timeline instants and immutable snapshots | Both predate or align with Java 11; reusing them in modern Java apps is completely appropriate. |
| `javac --release 11` | Enforces Java 11 source/API/bytecode baseline | Does not replace security patches on the runtime JDK. |

The core code **avoids** `record` (Java 16), text blocks (Java 15), switch expressions (Java 14), or `Stream.toList()` (Java 16) because the target is `--release 11`. For projects running exclusively on newer JDKs, you may intentionally raise the language level if product requirements allow.

## 4. Complete Source Code: `OpsAudit.java`

Save the code below verbatim to `OpsAudit.java` encoded as UTF-8.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class OpsAudit {
    private enum Level {
        INFO, WARN, ERROR
    }

    // Conventional immutable class, Java 11 compatible.
    private static final class Entry {
        final Instant time;
        final Level level;
        final String service;
        final String message;

        Entry(Instant time, Level level, String service, String message) {
            this.time = time;
            this.level = level;
            this.service = service;
            this.message = message;
        }
    }

    private OpsAudit() {
    }

    public static void main(String[] args) {
        boolean valid = args.length == 2
                || (args.length == 4 && "--health-url".equals(args[2]));
        if (!valid) {
            System.err.println(
                    "Usage: java OpsAudit <events.log> <report.txt> "
                    + "[--health-url https://host/path]");
            System.exit(2);
            return;
        }

        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);

        try {
            List<Entry> entries = loadEntries(input);
            String health = args.length == 4
                    ? checkHttps(args[3])
                    : "skipped";

            String report = buildReport(entries, health);
            Files.writeString(
                    output,
                    report,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE);

            System.out.println("Saved: " + output);
            System.out.println("Records: " + entries.size());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Interrupted while checking HTTPS");
            System.exit(1);
        } catch (IOException | IllegalArgumentException e) {
            System.err.println("Error: " + e.getMessage());
            System.exit(1);
        }
    }

    private static List<Entry> loadEntries(Path input) throws IOException {
        // Suited for small/medium files; avoid using on multi-GB logs.
        List<String> lines = Files.readString(input, StandardCharsets.UTF_8)
                .lines()
                .collect(Collectors.toList());

        List<Entry> entries = new ArrayList<>();
        for (int i = 0; i < lines.size(); i++) {
            String line = lines.get(i).strip();
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }
            entries.add(parseEntry(line, i + 1));
        }
        return List.copyOf(entries);
    }

    private static Entry parseEntry(String line, int lineNumber) {
        String[] fields = line.split("\\|", 4);
        if (fields.length != 4) {
            throw new IllegalArgumentException(
                    "Line " + lineNumber + ": expected 4 fields");
        }

        for (int i = 0; i < fields.length; i++) {
            fields[i] = fields[i].strip();
            if (fields[i].isBlank()) {
                throw new IllegalArgumentException(
                        "Line " + lineNumber + ": blank field " + (i + 1));
            }
        }

        Instant time;
        try {
            time = Instant.parse(fields[0]);
        } catch (DateTimeParseException e) {
            throw new IllegalArgumentException(
                    "Line " + lineNumber + ": invalid ISO-8601 instant");
        }

        Level level;
        try {
            level = Level.valueOf(fields[1].toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException e) {
            throw new IllegalArgumentException(
                    "Line " + lineNumber + ": level must be INFO/WARN/ERROR");
        }

        return new Entry(time, level, fields[2], fields[3]);
    }

    private static String checkHttps(String rawUrl)
            throws IOException, InterruptedException {
        URI url = URI.create(rawUrl);
        if (!"https".equalsIgnoreCase(url.getScheme())
                || url.getHost() == null
                || url.getUserInfo() != null) {
            throw new IllegalArgumentException(
                    "Health URL must be a trusted HTTPS URL");
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        // Only need status; do not load body into memory.
        int status = client.send(
                request, HttpResponse.BodyHandlers.discarding()).statusCode();
        return "HTTP " + status;
    }

    private static String buildReport(List<Entry> entries, String health) {
        Optional<Instant> first = entries.stream()
                .map(e -> e.time)
                .min(Comparator.naturalOrder());

        if (first.isEmpty()) {
            throw new IllegalArgumentException(
                    "Input has no usable log records");
        }

        Instant last = entries.stream()
                .map(e -> e.time)
                .max(Comparator.naturalOrder())
                .orElseThrow();

        Map<String, Long> byService = entries.stream()
                .collect(Collectors.groupingBy(
                        e -> e.service,
                        TreeMap::new,
                        Collectors.counting()));

        StringBuilder report = new StringBuilder();
        report.append("LOG AUDIT\n");
        report.append("=".repeat(9)).append('\n');
        report.append("Records: ").append(entries.size()).append('\n');
        report.append("From: ").append(first.get()).append('\n');
        report.append("To: ").append(last).append('\n');
        report.append("Levels:\n");

        for (Level level : Level.values()) {
            long count = entries.stream()
                    .filter(e -> e.level == level)
                    .count();
            report.append(level).append(": ").append(count).append('\n');
        }

        report.append("Services:\n");
        byService.forEach((service, count) ->
                report.append(service).append(": ").append(count).append('\n'));
        report.append("Health: ").append(health).append('\n');
        return report.toString();
    }
}
```

### Understanding the Implementation

- `Files.readString(input, UTF_8)` ensures results are independent of the OS charset; `String.lines()` handles CR, LF, and CRLF and strips terminators. The loop retains physical line numbers to report errors accurately even with comments or blank lines.
- `split("\\|", 4)` splits on at most the first three delimiters; messages are allowed to contain `|`. Fields are stripped, without silently fixing malformed inputs.
- `Instant` represents a specific point on the UTC timeline. Do not replace it with an offset-less `LocalDateTime` and guess timezones when logs carry a `Z` suffix.
- `List.copyOf` returns an immutable `List` snapshot; `TreeMap` stabilizes service ordering. `Optional.isEmpty` makes empty-input handling explicit before calling `get()`.
- `HttpClient` issues a GET over HTTPS, **never follows redirects automatically**, and sets both connect and request timeouts. `BodyHandlers.discarding()` reads only the status, avoiding buffering large response bodies. Check only operator-trusted addresses; **never accept arbitrary URLs from untrusted sources** in a server service.
- `Health: HTTP 404` or `Health: HTTP 503` reflects the actual response rather than assuming "healthy". If business logic needs to evaluate 2xx/3xx/4xx/5xx, define an explicit policy before turning it into an error code.
- `CREATE_NEW` prevents overwriting an existing file; it **does not** guarantee atomic writes of the entire payload on power loss or disk full. High-durability workflows must use a temporary file, verification, and an appropriate filesystem move/rename.
- Exit code **2** on invalid arguments, **1** on file/parse/HTTP errors, and 0 on completion. `InterruptedException` is handled by restoring the interrupt flag before exiting.

## 5. Compiling, Running, and Packaging on a Supported JDK

First check which JDK is actually running:

```bash
java -version
javac -version
```

Update your JDK 25 LTS (or vendor-maintained 21 LTS) installation to an appropriate patch release. With the exercise code, run:

```bash
javac --release 11 OpsAudit.java
java OpsAudit events.log report.txt
```

`javac --release 11` verifies the code does not accidentally rely on post-Java 11 APIs or language features. Running on a JDK that **still receives patches** is a separate responsibility: control the distribution and runtime on the host executing the application.

Java 11 also supports launching a single source file directly; specify a different report path:

```bash
java OpsAudit.java events.log report-direct.txt
```

Source-file mode on a newer JDK compiles against the current environment; therefore, still run `javac --release 11` separately when you need a Java 11 compatibility contract.

Packaging a runnable JAR (optional):

```bash
mkdir out
javac --release 11 -d out OpsAudit.java
jar --create --file ops-audit.jar --main-class OpsAudit -C out .
java -jar ops-audit.jar events.log report-jar.txt
```

Each command must target a **nonexistent** report path because `CREATE_NEW` refuses to overwrite.

## 6. Sample Data and Exact Output

Create `events.log` in UTF-8 with the following contents:

```text
# Sự kiện ứng dụng
2026-11-07T08:00:00Z|INFO|api|Khởi động
2026-11-07T08:01:00Z|WARN|worker|Thử lại
2026-11-07T08:02:00Z|ERROR|api|Hết hạn chờ | retry
2026-11-07T08:03:00Z|INFO|worker|Hoàn tất
```

With `report.txt` not yet present, run:

```bash
java OpsAudit events.log report.txt
```

**Stdout:**

```text
Saved: report.txt
Records: 4
```

**Exact contents of `report.txt`** (every line ends with LF, including the final line):

```text
LOG AUDIT
=========
Records: 4
From: 2026-11-07T08:00:00Z
To: 2026-11-07T08:03:00Z
Levels:
INFO: 2
WARN: 1
ERROR: 1
Services:
api: 2
worker: 2
Health: skipped
```

Level ordering follows the `enum`; services are sorted by `TreeMap`. `From`/`To` reflect the actual earliest and latest timestamps regardless of line order in the file.

**HTTP option** (use only an HTTPS endpoint you are authorized to check):

```bash
java OpsAudit events.log report-health.txt --health-url https://example.com/
```

The `Health: HTTP <status>` line varies with time and server responses. Do not assert a fixed status or require learners to have Internet access to complete the exercise.

## 7. Mandatory Test Cases

| Test case | Expected behavior |
| --- | --- |
| Sample log, no URL | 4 records, INFO/WARN/ERROR = 2/1/1, services `api` and `worker` with 2 each; exact full report. |
| Reordered event lines | `From`/`To` unchanged; statistics unchanged. |
| Blank lines, comments, and CRLF | Non-data lines skipped; error line numbers still reflect physical lines. |
| Messages with Vietnamese or emoji | Decoded as UTF-8 without garbling encoding or merging records incorrectly. |
| Message containing `|` | Still parsed into four fields thanks to `split` limit of 4. |
| Bad timestamp, unknown level, or blank field | Exit 1, `stderr` shows exact line number, no report created. |
| File with comments only | Exit 1 with message indicating no usable records. |
| Input containing invalid UTF-8 bytes | Reports I/O error instead of treating corrupted data as success. |
| Re-running with same report path | Does not overwrite old file; command fails. |
| `--health-url` using plain HTTP or malformed URI | Rejected; never performs unencrypted HTTP call. |
| HTTPS timeout or connection failure | Reports error, exits 1, creates no success report. |
| HTTPS returns HTTP 404 or 503 | Reports exact HTTP code when communication succeeds; does not assume service health. |

For reliable CI testing, use dedicated log fixtures and compare both report contents and exit codes. When moving to a multi-file project, extract the parser/aggregator to add automated tests with **JUnit 5**. This exercise requires no external dependencies.

Self-practice:

1. Run `javac --release 11 OpsAudit.java` and confirm zero errors.
2. Run against the sample data, comparing stdout and all UTF-8 bytes of `report.txt` with the output above.
3. Re-run with the same output path, confirming an error is reported and the existing file remains untouched.
4. Change a line's level to `UNKNOWN`, run with a new output path, and confirm the error identifies that exact line.
5. Add blank lines/comments or switch to CRLF, verifying the parser still counts accurately.
6. If testing HTTP, use only an endpoint you control; test 2xx, non-2xx, and timeouts. Never rely on a public URL as an automated test oracle.

## 8. Common Conceptual Pitfalls and Valuable Extensions

- **Using a newer JDK and assuming APIs are Java 11 compatible.** Only `javac --release 11` explicitly verifies the Java 11 source/API/bytecode boundary in this build setup.
- **Treating "LTS" as proof of being up to date.** Check installed patch levels, vendor end-of-support dates, and licensing; an LTS release does not patch itself.
- **Relying on the default charset.** Different encodings across environments easily corrupt Vietnamese text; specify UTF-8 explicitly at all relevant I/O points.
- **Assuming `String.lines()` preserves CRLF/LF.** The API strips terminators; report generation explicitly writes LF. Never use it to copy raw input bytes verbatim.
- **Assuming `String.strip()` removes every Unicode whitespace character.** Its criterion is `Character.isWhitespace`; NBSP may remain.
- **Using `HashMap` and expecting deterministic report ordering.** When output is compared or consumed by other tools, sort keys before writing.
- **Assuming HTTP 200 proves the system is healthy and 404 is always a program bug.** Interpret HTTP status per the endpoint's contract; separate transport errors from application responses.
- **Accepting arbitrary URLs in a server context.** Untrusted URLs can lead to internal network access (SSRF); this CLI accepts URLs only when explicitly supplied by an operator.
- **Using `Files.readString` on multi-GB logs.** This is an intentional choice for small/medium files. For very large files, use `Files.lines(input, UTF_8)` or buffered I/O with `try-with-resources`, preserving error reporting and guaranteed stream closure.
- **Believing `CREATE_NEW` solves all data-safety concerns.** Preventing overwrites differs from durable/atomic writes; critical data requires temporary files, fsync/move, and failure handling.

**Exercise complete when:** running on an actively patched JDK, compiling cleanly with `--release 11`, passing both positive and negative test cases, preserving UTF-8, aggregating accurately, refusing to overwrite reports, and handling optional HTTPS checks with timeouts and clear status interpretation. The Java 11 skills practiced here remain directly valuable in modern Java applications.