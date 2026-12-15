# Finalizing an Application Example with Deterministic Cleanup, Tested Documentation, and Reproducible Acceptance Criteria

## 1. What Makes a Java Example Acceptance-Ready?

A small application is not complete merely because it ran once on the author's machine. Readers of the documentation need to know **how to run it**, **what is verified**, **which resources must be released**, and **how to re-run it without depending on fixed TCP ports or temporary directories**.

This **Integrated Practice** lesson in module **JAVA_VERSION_JAVA18** combines Java 18 capabilities that remain valuable on modern JDKs:

- **JEP 400 / UTF-8:** pass `StandardCharsets.UTF_8` explicitly when reading properties and writing HTML; remember that `Properties.load(InputStream)` still uses ISO-8859-1, whereas `load(Reader)` uses characters decoded by the `Reader`.
- **JEP 408 / Simple Web Server:** use `SimpleFileServer` from module `jdk.httpserver` to preview static content on loopback. This API is strictly for testing, development, and debugging—**never for a production Internet server**.
- **JEP 413 / Javadoc snippets:** extract code from a real Java file; compile and run that exact example file, then generate Javadoc with DocLint enabled.
- **API contracts:** define clear resource ownership, exceptions, cleanup, tests, and acceptance criteria. Extending with Reflection or MethodHandle never removes cleanup obligations.

The deliverable for this exercise is a **temporary HTML preview session**. The application reads a Vietnamese title from a UTF-8 file, creates a temporary directory and `index.html`, starts an HTTP server on `127.0.0.1` with a dynamic port, verifies the content, and then stops the server and deletes the data.

### Specific Objectives

1. Main source, external snippet, and tests all compile targeting the intended release.
2. Smoke test sends a real HTTP GET, receives HTTP 200, and verifies Vietnamese text.
3. Server stops and temporary files are deleted upon completion.
4. Cleanup still runs if an exception occurs mid-execution.
5. Invalid configuration fails with a clear error message.
6. Javadoc builds cleanly from the tested snippet with no policy-violating warnings.
7. Multiple re-runs continue to PASS even though port numbers and temp directory names change.

## 2. Reproducing by Contract, Not Random Values

| Factor | Handling | Proper Assertion |
| --- | --- | --- |
| HTTP port | Bind port `0` so the OS picks an available port | Actual port `> 0`, HTTP 200 |
| Temp directory | `Files.createTempDirectory` | Exists during use; gone after cleanup |
| HTML output | Write UTF-8 with content from config | Match expected text/tags |
| Network calls | Loopback, connect/read timeouts | Never hangs indefinitely; errors return non-zero exit code |
| Build/Javadoc | Fixed toolchain, DocLint | Exit code 0, non-empty HTML page |
| Repeated runs | Re-run across multiple rounds | Same PASS criteria without requiring identical ports |

"Reproducible" here means **semantic invariants** hold on every run. Never compare all HTML emitted by different Javadoc versions byte-for-byte or require temp directories to share the same name.

```mermaid
flowchart TD
    A["Read UTF-8 properties"] --> B{"Valid title?"}
    B -- "No" --> X["FAIL, no server created"]
    B -- "Yes" --> C["Create temp dir + write HTML"]
    C --> D["Bind loopback:0, start server"]
    D --> E["HTTP GET /index.html"]
    E --> F["Assert HTTP, charset, content"]
    F --> G["Exit try-with-resources"]
    G --> H["stop server -> delete directory"]
    H --> I{"Cleanup PASS?"}
    I -- "Yes" --> J["ACCEPTANCE PASS"]
    I -- "No" --> X
    C --> K["If init fails: rollback"]
    K --> X
```

## 3. Project Layout

Create a standalone example requiring no Maven or Gradle:

```text
preview-demo/
├── site.properties
└── src/
    ├── main/java/com/example/preview/
    │   ├── PreviewApp.java
    │   └── snippet-files/
    │       └── PreviewExample.java
    └── test/java/com/example/preview/
        └── PreviewAcceptance.java
```

All three Java files declare `package com.example.preview;`; the external snippet file is placed inside `snippet-files` so Javadoc discovers it. During compilation, we list the snippet file path explicitly, because Javadoc generation alone does not guarantee type-checking.

Prerequisites: a modern JDK with module `jdk.httpserver` and tools `javac`, `java`, `javadoc`; permissions to create/delete temp files and connect on loopback. The lesson uses `--release 18` to illustrate the minimum Java 18 bytecode/API contract; JDK 18 itself is no longer an LTS release. In real products, choose a supported LTS JDK and set `--release` according to your project's support matrix.

File `site.properties`, saved as UTF-8:

```properties
title=Xin chào Java 18!
```

There is no need to convert Vietnamese characters into Unicode escapes here: the code calls `Properties.load(Reader)` using a UTF-8 `Reader`. That does not alter the ISO-8859-1 contract of the `load(InputStream)` overload.

## 4. Complete Application Code: `PreviewApp.java`

File `src/main/java/com/example/preview/PreviewApp.java`:

```java
package com.example.preview;

import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Properties;
import java.util.stream.Stream;

/**
 * Temporary HTML preview session over loopback.
 *
 * <p>The session owns both the HTTP server and the temporary directory;
 * callers must close the session after use to release resources.</p>
 *
 * <p>Usage example:</p>
 * {@snippet class=PreviewExample region=usage}
 *
 * @since 1.0
 */
public final class PreviewApp implements AutoCloseable {
    private final Path directory;
    private HttpServer server;
    private boolean closed;

    private PreviewApp(Path directory) {
        this.directory = directory;
    }

    /**
     * Reads UTF-8 configuration and starts an HTML preview session.
     *
     * @param config properties file containing title
     * @return active preview session that must be closed
     * @throws IOException if reading, writing, or resource creation fails
     * @throws NullPointerException if config is null
     * @throws IllegalArgumentException if title is missing or blank
     */
    public static PreviewApp start(Path config) throws IOException {
        Objects.requireNonNull(config, "config");
        Properties props = new Properties();
        try (Reader reader = Files.newBufferedReader(
                config, StandardCharsets.UTF_8)) {
            props.load(reader);
        }

        String title = props.getProperty("title");
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException(
                    "title is required and must not be blank");
        }

        Path root = Files.createTempDirectory(
                "java18-preview-").toAbsolutePath();
        PreviewApp app = new PreviewApp(root);
        try {
            try (Writer writer = Files.newBufferedWriter(
                    root.resolve("index.html"), StandardCharsets.UTF_8)) {
                writer.write(renderHtml(title));
            }

            app.server = SimpleFileServer.createFileServer(
                    new InetSocketAddress("127.0.0.1", 0),
                    root,
                    SimpleFileServer.OutputLevel.NONE
            );
            app.server.start();
            return app;
        } catch (IOException | RuntimeException | Error failure) {
            // Factory has not returned a session yet: roll back created state.
            try {
                app.close();
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }

    /**
     * Returns the URI to the served page while the session is open.
     *
     * @return loopback URI with OS-assigned port
     * @throws IllegalStateException if the session is already closed
     */
    public URI uri() {
        if (closed || server == null) {
            throw new IllegalStateException("Preview is closed");
        }
        return URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort()
                        + "/index.html");
    }

    // Package-private: used by tests in the same package to verify cleanup.
    Path temporaryDirectory() {
        return directory;
    }

    private static String renderHtml(String title) {
        return """
                <!doctype html>
                <html lang="vi">
                <head><meta charset="UTF-8"><title>Preview</title></head>
                <body><h1>%s</h1></body>
                </html>
                """.formatted(escapeHtml(title));
    }

    private static String escapeHtml(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }

    /**
     * Stops the server and deletes all temporary files owned by the session.
     *
     * @throws IOException if temporary files cannot be listed or deleted
     */
    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        closed = true;

        if (server != null) {
            server.stop(0);
        }

        // Close walking stream BEFORE deleting files to avoid holding
        // an open directory handle on some operating systems.
        List<Path> paths;
        try (Stream<Path> stream = Files.walk(directory)) {
            paths = stream.sorted(Comparator.reverseOrder()).toList();
        }
        for (Path file : paths) {
            Files.deleteIfExists(file);
        }
    }
}
```

### 4.1. Key Design Decisions

| Decision | Rationale |
| --- | --- |
| `load(Reader)` with UTF-8 | Preserves Vietnamese text and avoids `load(InputStream)` pitfalls |
| `Files.newBufferedWriter(..., UTF_8)` | Explicit charset; closes writer immediately after writing |
| `createTempDirectory` | Prevents name collisions across runs or CI jobs |
| Absolute root path | `SimpleFileServer.createFileServer` requires an absolute directory |
| `127.0.0.1` and port `0` | Avoids exposing the server externally and prevents port conflicts |
| `OutputLevel.NONE` | Keeps request logs from polluting inspected output |
| `AutoCloseable` | Caller manages lifecycle via `try-with-resources` |
| `stop(0)` before deletion | Stops serving before removing the served files |
| Closing `Files.walk` before deleting | Avoids holding directory handles open during deletion |
| `addSuppressed` | Preserves original initialization error if cleanup also fails |

`SimpleFileServer.createFileServer` returns an `HttpServer` that is bound but not yet started; `start()` must be called explicitly. The root directory must exist, be readable, and be an absolute path. `HttpServer.stop(0)` closes the listener, stops accepting new exchanges, and terminates the server; a stopped instance cannot be restarted.

### 4.2. Cleanup Boundaries

`close()` throws `IOException` if file deletion fails; the program **does not pretend cleanup succeeded** merely because a `finally` block ran. On failure paths, `try-with-resources` preserves the primary exception and attaches exceptions from `close()` as *suppressed*. The `start` factory also rolls back partially created resources because the caller has not yet received a session to close.

`Files.walk` returns a `Stream` holding filesystem resources. In the example, paths are collected first, the stream is closed, and then files are deleted in reverse order (children before parent). Never enable `FOLLOW_LINKS` when cleaning untrusted directories. Here, the directory is freshly created by the application and contains only `index.html`.

`escapeHtml` protects **text content** placed inside `<h1>` by encoding `&`, `<`, and `>`. It is not a general-purpose encoder for HTML attributes, JavaScript, or URLs; those contexts have distinct escaping rules. Never pass secrets or sensitive data into this preview application.

## 5. Runnable Snippet File: `PreviewExample.java`

File `src/main/java/com/example/preview/snippet-files/PreviewExample.java`:

```java
package com.example.preview;

import java.io.InputStream;
import java.net.HttpURLConnection;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

public final class PreviewExample {
    private PreviewExample() {
    }

    public static void main(String[] args) throws Exception {
        // @start region=usage
        try (PreviewApp preview = PreviewApp.start(Path.of("site.properties"))) {
            HttpURLConnection connection = (HttpURLConnection)
                    preview.uri().toURL().openConnection();
            connection.setConnectTimeout(2_000);
            connection.setReadTimeout(2_000);
            try {
                if (connection.getResponseCode() != 200) {
                    throw new AssertionError("HTTP status is not 200");
                }
                try (InputStream response = connection.getInputStream()) {
                    String html = new String(
                            response.readAllBytes(), StandardCharsets.UTF_8);
                    if (!html.contains("Xin chào Java 18!")) {
                        throw new AssertionError("UTF-8 text was not served");
                    }
                }
                System.out.println("EXAMPLE PASS");
            } finally {
                connection.disconnect();
            }
        }
        // @end region=usage
    }
}
```

Success output:

```text
EXAMPLE PASS
```

The ordering is intentional: the HTTP GET happens **inside** the `try (PreviewApp ...)` block while the server is running. Do not print a URL, immediately close the server, and tell learners to open that URL after the program exits. After `EXAMPLE PASS`, the old URL is no longer a live endpoint.

The `@start region=usage` and `@end region=usage` markers mark the region extracted by `{@snippet class=PreviewExample region=usage}`. This file is real Java with a `main` method, so it can be compiled and executed independently. Javadoc only extracts and formats the snippet; it **does not compile or execute** its contents to verify behavior.

## 6. Standalone Acceptance Test Suite: `PreviewAcceptance.java`

This test suite uses only the JDK, requiring no JUnit download. In a real project, the same assertions can be expressed in JUnit Jupiter. What matters is that the tests **send real HTTP requests**, **verify cleanup**, and exit with a non-zero status on failure.

File `src/test/java/com/example/preview/PreviewAcceptance.java`:

```java
package com.example.preview;

import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class PreviewAcceptance {
    private PreviewAcceptance() {
    }

    private static void check(boolean pass, String message) {
        if (!pass) {
            throw new AssertionError(message);
        }
    }

    private static String fetchHtml(URI uri) throws IOException {
        HttpURLConnection connection = (HttpURLConnection)
                uri.toURL().openConnection();
        connection.setConnectTimeout(2_000);
        connection.setReadTimeout(2_000);
        try {
            int status = connection.getResponseCode();
            check(status == 200, "Expected HTTP 200, got " + status);
            try (InputStream stream = connection.getInputStream()) {
                return new String(
                        stream.readAllBytes(), StandardCharsets.UTF_8);
            }
        } finally {
            connection.disconnect();
        }
    }

    public static void main(String[] args) throws Exception {
        Path fixtures = Files.createTempDirectory("preview-fixtures-");
        Path config = fixtures.resolve("site.properties");
        Path invalid = fixtures.resolve("invalid.properties");
        Path unsafe = fixtures.resolve("unsafe.properties");

        try {
            Files.writeString(config,
                    "title=Xin chào Java 18!\n", StandardCharsets.UTF_8);

            Path root;
            try (PreviewApp preview = PreviewApp.start(config)) {
                root = preview.temporaryDirectory();
                URI address = preview.uri();
                check("127.0.0.1".equals(address.getHost()),
                        "Server must bind loopback");
                check(address.getPort() > 0, "Port must be assigned");
                check(Files.exists(root.resolve("index.html")),
                        "Missing generated index.html");

                String html = fetchHtml(address);
                check(html.contains("<meta charset=\"UTF-8\">"),
                        "UTF-8 declaration missing");
                check(html.contains("<h1>Xin chào Java 18!</h1>"),
                        "Vietnamese text is wrong");
            }
            check(!Files.exists(root), "Temp directory remains after close");

            // If try body throws, AutoCloseable must still run.
            Path interruptedRoot = null;
            try {
                try (PreviewApp preview = PreviewApp.start(config)) {
                    interruptedRoot = preview.temporaryDirectory();
                    throw new IllegalStateException("injected failure");
                }
            } catch (IllegalStateException expected) {
                check("injected failure".equals(expected.getMessage()),
                        "Unexpected exception");
            }
            check(interruptedRoot != null && !Files.exists(interruptedRoot),
                    "Temp directory remains after exception");

            // Invalid configuration must be rejected.
            Files.writeString(invalid,
                    "other=value\n", StandardCharsets.UTF_8);
            try {
                try (PreviewApp ignored = PreviewApp.start(invalid)) {
                    throw new AssertionError("Missing title accepted");
                }
            } catch (IllegalArgumentException expected) {
                // PASS: start() does not create a session from config lacking title.
            }

            // HTML must escape input from configuration.
            Files.writeString(unsafe,
                    "title=<script>alert(1)</script>\n",
                    StandardCharsets.UTF_8);
            try (PreviewApp preview = PreviewApp.start(unsafe)) {
                String html = fetchHtml(preview.uri());
                check(html.contains("&lt;script&gt;"),
                        "Expected escaped text");
                check(!html.contains("<script>"),
                        "Unexpected raw script element");
            }
        } finally {
            Files.deleteIfExists(config);
            Files.deleteIfExists(invalid);
            Files.deleteIfExists(unsafe);
            Files.deleteIfExists(fixtures);
        }

        System.out.println("ACCEPTANCE PASS");
    }
}
```

Success output:

```text
ACCEPTANCE PASS
```

The test throws `AssertionError` instead of using the `assert` keyword because `assert` is disabled by default unless `-ea` is passed. Failures exit the process with a non-zero code so CI reliably detects them.

### Scope of Proof

| Assertion | What Is Proven |
| --- | --- |
| URI host is `127.0.0.1` and port `> 0` | Server binds loopback and OS assigns port |
| HTTP 200 and Vietnamese text present | Server handles GET and serves file with correct encoding |
| `index.html` exists inside `try` | Output was generated before the request |
| `!Files.exists(root)` after `try` | Session cleans up files on normal completion |
| Path throwing `injected failure` | `try-with-resources` calls `close` even when `try` body throws |
| Configuration missing `title` | API rejects invalid state |
| `<script>` input is escaped | Config content cannot inject raw HTML elements |

This test does **not** prove that `SimpleFileServer` is production-safe, nor does it replace load testing or security review. It verifies the application's own small contract in a CI environment permitting loopback networking.

## 7. Compiling, Running, and Checking Javadoc

Run all following commands from `preview-demo/`. Module `jdk.httpserver` provides `SimpleFileServer`; pass `--add-modules jdk.httpserver` explicitly to avoid relying on implicit root-module resolution across launch modes.

### 7.1. Compiling Source and Snippet File

```bash
set -eu
mkdir -p build/classes build/test-classes build/docs

javac --release 18 --add-modules jdk.httpserver \
  -encoding UTF-8 -d build/classes \
  src/main/java/com/example/preview/PreviewApp.java \
  src/main/java/com/example/preview/snippet-files/PreviewExample.java
```

If you rename `PreviewApp.start` in the application and forget to update the snippet, the compile step fails. Never treat Javadoc rendering a code block as proof that the code compiles.

### 7.2. Running the Exact Example Shown in Documentation

```bash
java --add-modules jdk.httpserver \
  -cp build/classes com.example.preview.PreviewExample
```

Expected output: `EXAMPLE PASS` with exit code 0. The test sends HTTP while the server is running; it never relies on `sleep` or fixed ports.

### 7.3. Compiling and Running Acceptance Tests

```bash
javac --release 18 --add-modules jdk.httpserver \
  -encoding UTF-8 -cp build/classes -d build/test-classes \
  src/test/java/com/example/preview/PreviewAcceptance.java

java --add-modules jdk.httpserver \
  -cp build/classes:build/test-classes \
  com.example.preview.PreviewAcceptance
```

On Windows PowerShell, the classpath separator is `;`:

```powershell
java --add-modules jdk.httpserver -cp "build/classes;build/test-classes" com.example.preview.PreviewAcceptance
if ($LASTEXITCODE -ne 0) {
    throw "Acceptance tests failed"
}
```

### 7.4. Generating Javadoc with DocLint

```bash
javadoc --release 18 --add-modules jdk.httpserver \
  -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  --source-path src/main/java \
  -d build/docs \
  com.example.preview

test -s build/docs/com/example/preview/PreviewApp.html
```

`PreviewApp` Javadoc must extract region `usage` from `snippet-files/PreviewExample.java`. If the `@end` marker is malformed or the snippet file is missing, Javadoc must emit a diagnostic. `-Werror` promotes tool-policy warnings to build failures.

**Two separate assertions:** `javadoc` returns exit code 0, and `PreviewApp.html` exists and is non-empty. HTML may be partially written before Javadoc detects an error; seeing a docs directory alone is insufficient for PASS.

## 8. Deterministic Cleanup Across Every Execution Path

### 8.1. Success Path

```java
try (PreviewApp preview = PreviewApp.start(config)) {
    // Send requests and use resources inside this scope.
}
// Java calls preview.close() upon exiting the try block.
```

### 8.2. Exception Inside the `try` Body

```java
try (PreviewApp preview = PreviewApp.start(config)) {
    throw new IllegalStateException("injected failure");
}
// Place this inside a method with appropriate catch/throws.
```

In practice, `PreviewAcceptance` uses an outer `catch` to verify the primary error and confirm the temp directory is gone. If `close` also throws, `try-with-resources` attaches `close`'s exception to the primary exception's `getSuppressed()`.

### 8.3. Initialization Failure Before Returning Session

If the directory was already created, yet writing the file or starting the server fails, the caller has not received a `PreviewApp` to close. Therefore, the `start` factory rolls back in `catch`, preserving the primary error and adding any cleanup failure as suppressed.

Never assume `try (PreviewApp x = PreviewApp.start(...))` automatically cleans up resources partially created by the factory before it threw. **The factory owns rollback responsibility until it returns a valid object.**

### 8.4. Exceptions in the HTTP Client

`HttpURLConnection` does not implement `AutoCloseable`. Wrapping `InputStream` in try-with-resources and calling `connection.disconnect()` inside `finally` ensures connections are not leaked when reading fails, status is not 200, or content assertions fail.

`connectTimeout` and `readTimeout` prevent hanging indefinitely. Never use `Thread.sleep` with guessed durations to paper over race conditions.

### 8.5. Cleanup Order

1. Finish reading response, close `InputStream`, and disconnect the HTTP client.
2. Exit the session's `try-with-resources` block.
3. `HttpServer.stop(0)` stops accepting new connections, closes sockets, and waits for background threads per API contract.
4. `Files.walk` lists the file tree; its stream is closed.
5. `Files.deleteIfExists` deletes child files first, then parent directories.

`stop(0)` is appropriate for small tests once requests have completed. Services needing graceful drain require dedicated timeouts and request policies; never treat `SimpleFileServer` as a production HTTP server.

## 9. Reproducible Acceptance Matrix

| ID | Condition | Command / Evidence | PASS When |
| --- | --- | --- | --- |
| AC-01 | Source compatible with target release | `javac --release 18` | Exit code 0 |
| AC-02 | Snippet matches API | Compile `PreviewExample.java` | Exit code 0 |
| AC-03 | Snippet actually runs | Run `PreviewExample` | `EXAMPLE PASS` |
| AC-04 | No fixed port collisions | URI from server | Loopback, port `> 0` |
| AC-05 | HTTP and Unicode correct | `PreviewAcceptance` sends GET | Status 200, Vietnamese title matches |
| AC-06 | Cleanup after success | Root after `close` | Directory no longer exists |
| AC-07 | Cleanup after exception | Intentional failure | Directory no longer exists |
| AC-08 | Config validation | Properties missing `title` | Rejected |
| AC-09 | HTML escaping | `<script>` input | No raw tag appears |
| AC-10 | Valid Javadoc | `javadoc -Xdoclint:all -Werror` | Exit code 0 |
| AC-11 | Documentation page exists | `PreviewApp.html` | Exists and non-empty |
| AC-12 | Repeatable execution | Loop smoke + acceptance 3 times | Every round PASSes |

A helpful acceptance report:

```text
JDK: <version actually used>
compile main + snippet: PASS
example: EXAMPLE PASS
acceptance: ACCEPTANCE PASS
javadoc + doclint: PASS
PreviewApp.html: exists, nonempty
cleanup on success/failure: PASS
overall: PASS
```

This is a **template**, not executed results. Only write PASS from real logs and exit codes; attach JDK version, OS, commit, and commands so others can verify.

## 10. Integrating the Workflow into CI

The GitHub Actions example below runs on Linux with JDK 25, compiles with `--release 18`, and verifies compilation, example execution, acceptance tests, and Javadoc. The workflow assumes the three Java sources and `site.properties` exist at root as laid out in Section 3.

```yaml
name: Java integrated practice

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Set up JDK
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '25'

      - name: Tool versions
        run: |
          java -version
          javac -version
          javadoc --version

      - name: Compile app, snippet and test
        run: |
          set -eu
          mkdir -p build/classes build/test-classes build/docs
          javac --release 18 --add-modules jdk.httpserver \
            -encoding UTF-8 -d build/classes \
            src/main/java/com/example/preview/PreviewApp.java \
            src/main/java/com/example/preview/snippet-files/PreviewExample.java
          javac --release 18 --add-modules jdk.httpserver \
            -encoding UTF-8 -cp build/classes -d build/test-classes \
            src/test/java/com/example/preview/PreviewAcceptance.java

      - name: Smoke-test snippet
        run: |
          java --add-modules jdk.httpserver \
            -cp build/classes com.example.preview.PreviewExample

      - name: Acceptance tests
        run: |
          java --add-modules jdk.httpserver \
            -cp build/classes:build/test-classes \
            com.example.preview.PreviewAcceptance

      - name: Checked Javadoc
        run: |
          javadoc --release 18 --add-modules jdk.httpserver \
            -encoding UTF-8 -docencoding UTF-8 \
            -Xdoclint:all -Werror \
            --source-path src/main/java \
            -d build/docs com.example.preview
          test -s build/docs/com/example/preview/PreviewApp.html

      - name: Upload Javadoc for review
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: checked-javadoc
          path: build/docs/
          if-no-files-found: warn
```

Avoid `continue-on-error: true` on compile, smoke test, acceptance, or Javadoc steps. Artifact upload can run even when the job fails so reviewers can inspect partial output; artifacts **never replace exit codes** and must not turn a failed build into PASS.

Declaring a workflow alone does not block merges: repository settings must enable branch protection/rulesets requiring this check to succeed. If the project lives in a subdirectory, set `working-directory` or adjust paths; never copy a workflow into another repository assuming all paths still match.

Maven or Gradle can run equivalent steps, provided external snippets are actually included in compile/test sources or compiled separately, and the Javadoc task/goal **is actually invoked**. Never assume `mvn verify` or `gradle check` builds Javadoc by default.

## 11. Verifying Reproducibility and Intentional Faults

### 11.1. Running Multiple Rounds

After compilation, in Bash:

```bash
set -eu
for round in 1 2 3; do
  java --add-modules jdk.httpserver \
    -cp build/classes com.example.preview.PreviewExample
  java --add-modules jdk.httpserver \
    -cp build/classes:build/test-classes \
    com.example.preview.PreviewAcceptance
done
```

Each round must print `EXAMPLE PASS` and `ACCEPTANCE PASS`. TCP ports and temporary directories may differ per round; tests must inspect responses and resource state rather than hard-coding paths or ports.

### 11.2. Do Not Be Fooled by Stale Build Outputs

In formal verification, ensure `build` contains only classes and Javadoc from the current commit. Clean the **example project's** `build` directory after verifying the working directory, or use your build tool's `clean` task. Never rely on a stale `PreviewApp.class` to claim new source compiled.

When upgrading JDKs, re-run the full acceptance suite. `--release 18` validates compile-time APIs and bytecode level, **and does not replace runtime testing** on the JDKs/OSes in your support matrix.

### 11.3. Fault Injection to Prove Tests Have Value

Introduce **one** fault at a time and then revert it:

| Intentional Change | Step That Must Fail | What Is Proven |
| --- | --- | --- |
| Rename `PreviewApp.start` without updating snippet | `javac` on `PreviewExample` | Documentation code is compiled |
| Change `@end region=usage` to another region name | `javadoc` | Javadoc markers are verified |
| Replace `127.0.0.1` constant with another host | Acceptance host assertion | Loopback binding requirement is tested |
| Alter `<h1>` content | HTTP content assertion | More than just HTTP status is checked |
| Remove `escapeHtml` | `<script>` assertion | Config input cannot inject arbitrary markup |
| Remove delete loop in `close` | Cleanup assertion | Temporary directory leaks are caught |
| Hard-code an already-occupied port | Bind/start failure | No dependence on static ports |
| Remove `try-with-resources` holding session | Error-path test (if adapted to catch leaks) | Cleanup is not left to garbage collection |

A `BindException`, for instance, is no excuse to swallow exceptions and report PASS. A build whose cleanup fails or leaves a server listening afterward must be marked FAIL. If a CI runner forbids loopback sockets, document the **unmet environment requirement** and switch to a suitable runner; never disable assertions to greenwash results.

### 11.4. Filesystem Errors Must Be Reported Clearly

When another process locks a file, `Files.deleteIfExists` can throw `IOException`. In the example, cleanup exceptions are never swallowed. Real products may need bounded retry policies or dedicated cleanup jobs, yet acceptance status must still distinguish "cleaned up" from "attempted cleanup and failed".

## 12. Connection to Reflection and `MethodHandle`

This module also highlights Reflection and `MethodHandle`. An extension shows that **dynamic invocation mechanics do not change resource-closing duties**. From `MethodHandles.publicLookup()`, we can look up the public factory `PreviewApp.start(Path)`:

```java
import com.example.preview.PreviewApp;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.file.Path;

public final class DynamicPreviewExample {
    public static void main(String[] args) throws Throwable {
        MethodHandle start = MethodHandles.publicLookup().findStatic(
                PreviewApp.class,
                "start",
                MethodType.methodType(PreviewApp.class, Path.class)
        );

        try (PreviewApp preview =
                (PreviewApp) start.invokeExact(Path.of("site.properties"))) {
            System.out.println("Port: " + preview.uri().getPort());
        }
    }
}
```

This is an **optional extension**, not one of the three required source files listed earlier. To run it, save it as a corresponding Java file and compile/run with `PreviewApp` on the classpath and module `jdk.httpserver` added per project config.

`invokeExact` requires a call-site signature taking `Path` and returning `PreviewApp`. The cast at the invocation expression selects the right return type; if wrong, `WrongMethodTypeException` is thrown before the target runs. Once the target runs, `MethodHandle` can propagate exceptions per its `throws Throwable` contract. Whether invoked directly or via a handle, **the caller must still wrap the session in `try-with-resources`**.

Never introduce Reflection or `MethodHandle` just to complicate straightforward code. Use dynamic invocation when genuinely needed for integration, and test its type, access, and exception contracts separately.

## 13. Common Misconceptions

| Misconception | Reality | Fix |
| --- | --- | --- |
| "If Javadoc builds, the snippet runs" | Standard Doclet extracts code; it never runs examples | Compile and smoke-test the snippet file |
| "JEP 400 makes all `.properties` UTF-8" | `load(InputStream)` still uses ISO-8859-1 | Use `load(Reader)` with explicit charset |
| "Picking port 8080 is good enough" | Another job may occupy the port | Bind `127.0.0.1:0` and read the actual port |
| "Printing the URL lets readers open it anytime" | Server stops at the end of `try` | Send GET within the session lifetime |
| "No error means cleanup succeeded" | File deletion can fail | Assert root is gone; never swallow `IOException` |
| "Caller `finally` cleans up failed factory calls" | Caller has no object when factory throws | Factory rolls back partially created resources |
| "`Files.walk` doesn't need closing" | Stream can hold open directory handles | Use try-with-resources; close before deleting |
| "Loopback means tests need no timeouts" | HTTP can still hang due to environment issues | Set connect/read timeouts |
| "Report PASS if HTML files exist" | Tool may emit partial files before failing | Check exit code and artifact |
| "Having a workflow blocks merges" | Depends on branch protection/rulesets | Require the check to pass in repository settings |

## 14. Submission Checklist

- [ ] Properties file is saved in UTF-8 and loaded via `load(Reader)`.
- [ ] Writer, HTTP response stream, and `Files.walk` stream are all closed.
- [ ] Server binds `127.0.0.1`, port `0`, and never serves production Internet traffic.
- [ ] Factory rolls back on initialization failure.
- [ ] `close()` stops the server before deleting files and does not hide cleanup errors.
- [ ] External snippet is real Java and compiled alongside main source.
- [ ] Smoke test executes snippet code and verifies HTTP 200 with expected content.
- [ ] Acceptance tests verify cleanup on both success and failure paths.
- [ ] Raw HTML tags from configuration are never accepted unescaped.
- [ ] Javadoc runs with DocLint/`-Werror` and the API page exists.
- [ ] Tests repeat for at least three rounds without depending on fixed ports or directories.
- [ ] Acceptance log records JDK, OS, source version, commands, exit codes, and results.

## 15. Official References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change from Java 18; does not alter `Properties.load(InputStream)`'s contract.
- [Properties — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Properties.html): `load(Reader)` and `load(InputStream)` rules.
- [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): motivation and intended scope of the file server.
- [SimpleFileServer — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): `createFileServer`, absolute directory, `OutputLevel.NONE`.
- [HttpServer — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `start()`, `getAddress()`, `stop(delay)`.
- [Files — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `newBufferedReader`, `newBufferedWriter`, `createTempDirectory`, `walk`.
- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippet foundation since Java 18.
- [Javadoc Snippets Guide — JDK 25](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html): external snippets and named regions.
- [The javadoc Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `--release`, encoding, DocLint, and `-Werror`.
- [MethodHandle — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact` verification in the extension.
- [GitHub actions/checkout](https://github.com/actions/checkout): checking out source in workflows, v7.
- [GitHub actions/setup-java](https://github.com/actions/setup-java): controlled JDK setup, Temurin distribution.

**Takeaway:** An acceptance-ready example requires **compilable code, an actually executed snippet, explicit HTTP/Unicode assertions, cleanup on both success and exception paths, and tool-verified Javadoc**. Use dynamic ports and temporary directories, explicit charsets, bounded timeouts, and try-with-resources. Mark PASS only when every quality gate truly succeeds.
