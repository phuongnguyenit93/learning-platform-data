# Practice: Documenting a UTF-8 Reader and Fixture Server Using Verified Snippets

## 1. Goal: Javadoc Examples Must Match Real Runtime Behavior

API documentation frequently contains examples for reading files, processing data, or starting a small service. Examples can look right on the page yet still fail when copied because of missing imports, APIs unavailable in the target JDK, unclosed resources, or assumptions about the machine's default charset.

Java 18 added two capabilities helpful for documentation workflows:

- **JEP 413 — Code Snippets in Java API Documentation:** the Standard Doclet supports the `{@snippet}` tag for presenting structured code excerpts from comments or external source files.
- **JEP 408 — Simple Web Server:** the JDK provides `SimpleFileServer` and the `jwebserver` tool for serving static files, useful for creating fixtures in HTTP tests.

This lesson combines them into a repeatable workflow:

1. Build a UTF-8 reading API with an explicit contract.
2. Write usage examples in standalone source files.
3. Include a code region from that file in Javadoc via `{@snippet}`.
4. Compile and run tests directly against that example file.
5. Start a fixture server on loopback and verify the response with an HTTP client.
6. Generate Javadoc and inspect the resulting HTML to confirm the snippet extracted properly.

`javadoc` renders and processes snippet tags, yet **does not automatically compile or run code inside snippets**. Testing must be performed separately by the compiler, test framework, or dedicated tools.

## 2. Separating Three Steps: Writing Code, Testing, and Presenting

A clean documentation workflow keeps three activities connected yet independent:

| Activity | Tooling | What to verify |
| --- | --- | --- |
| Write sample code | Java source and Javadoc comments | Example has proper context, imports, and contract |
| Test sample code | `javac`, JUnit, or test runner | Code compiles, runs, and produces expected results |
| Generate docs | `javadoc` Standard Doclet | Snippets resolve, format, and link accurately |

```text
Utf8Text.java + Utf8TextExample.java
              |
              +----> javac / test compile
              |              |
              |              v
              |        JUnit verification
              |
              +----> javadoc --snippet-path
                             |
                             v
                      HTML API docs
                             |
                             v
                  Review rendered snippets
```

Do not treat Javadoc HTML generation succeeding as proof that code runs. Conversely, passing tests do not prove Javadoc located the right file, right region, or rendered as expected. Verify both.

## 3. Contract of the UTF-8 Reader

Before writing snippets, define the behavior the API promises. A simple UTF-8 file reader can guarantee:

- Files are decoded explicitly as UTF-8.
- Malformed or unmappable byte sequences throw `IOException` when read.
- Content and line separators are preserved intact when reading the whole file into a `String`.
- A UTF-8 BOM, if present, is decoded as character `U+FEFF`; the API does not silently strip BOMs.
- When returning a `Reader` to callers, the caller is responsible for closing it.
- When returning a `String`, the entire content is held in memory; do not use for very large files.

Starting in Java 18, the JVM's standard default charset is UTF-8 per JEP 400. Even so, APIs should state UTF-8 explicitly in their contracts and call `Files.newBufferedReader(path, StandardCharsets.UTF_8)`. This keeps behavior consistent even in compatibility modes or when the process default charset is overridden.

## 4. Implementing the UTF-8 Reader API

A small API can provide two methods: opening a reader for streaming processing, and reading the entire file when size permits.

```java
package com.example.docs;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Utf8Text {
    private Utf8Text() {
    }

    public static BufferedReader open(Path path) throws IOException {
        return Files.newBufferedReader(path, StandardCharsets.UTF_8);
    }

    public static String read(Path path) throws IOException {
        try (BufferedReader reader = open(path)) {
            StringWriter result = new StringWriter();
            reader.transferTo(result);
            return result.toString();
        }
    }
}
```

`Files.newBufferedReader(path, charset)` returns a `BufferedReader` configured with the supplied charset. Read operations report `IOException` upon encountering malformed or unmappable byte sequences.

`Reader.transferTo(Writer)` has existed since Java 10. It copies all remaining characters to the target writer without stripping `\n`, `\r\n`, or trailing line terminators. Thus `read` introduces no unintended newline normalization.

### 4.1. Why Provide Both `open` and `read`?

`open(Path)` fits when callers want to process line-by-line or handle large files without loading the whole content onto the heap:

```java
try (BufferedReader reader = Utf8Text.open(path)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

`read(Path)` is convenient for small files like test fixtures or short configs. It builds a `String` holding the full content, so memory usage grows with file size.

Do not use `read(Path)` on unbounded files or files too large to fit cleanly in a `String`.

### 4.2. BOM Policy Must Be Stated Explicitly

UTF-8 does not require a BOM. If a file starts with bytes `EF BB BF`, a standard UTF-8 decoder turns those three bytes into `U+FEFF` at the beginning of the `String`. `Files.newBufferedReader` does not strip BOMs automatically.

If a fixture format permits and requires stripping a BOM, add deliberate handling at the byte or character layer and test it separately. Never silently delete `U+FEFF` from arbitrary inputs because that code point can also be legitimate data.

## 5. Writing Javadoc with Snippet Tags

JEP 413 added `{@snippet}` to the Standard Doclet starting in Java 18. For short examples, code can live inside the comment. Place this tag inside a method's Javadoc comment:

```java
{@snippet lang="java" :
try (BufferedReader reader = Utf8Text.open(path)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
}
```

`lang="java"` tells the Standard Doclet and other tools what type of content is shown. Inline snippets suit tiny examples, yet carry several limits:

- Cannot contain the closing delimiter of a Java comment.
- Braces must be balanced and properly nested.
- Unicode escapes inside source comments are processed by Java before Javadoc reads the snippet.
- Snippets are purely presentational; they do not acquire imports, variables, or method context unless provided.

For longer or testable examples, place code in an external source file and extract a region.

## 6. External Snippets and Named Regions

External snippets let Javadoc pull content from a separate source file. Place the file inside `snippet-files` alongside the package or specify `--snippet-path` to point to a root directory holding snippets.

Example project layout:

```text
project/
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/docs/
│   │           └── Utf8Text.java
│   └── test/
│       └── java/
│           └── com/example/docs/
│               ├── Utf8TextExample.java
│               └── Utf8TextTest.java
└── target/
```

In `Utf8Text.open`'s Javadoc, reference a region using:

```java
{@snippet file="com/example/docs/Utf8TextExample.java"
          region="read-with-reader"}
```

`Utf8TextExample.java` contains complete code with region markers:

```java
package com.example.docs;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringWriter;
import java.nio.file.Path;

public final class Utf8TextExample {
    private Utf8TextExample() {
    }

    public static String read(Path path) throws IOException {
        // @start region=read-with-reader
        try (BufferedReader reader = Utf8Text.open(path)) {
            StringWriter result = new StringWriter();
            reader.transferTo(result);
            return result.toString();
        }
        // @end region=read-with-reader
    }
}
```

The `@start region=...` and `@end region=...` lines are snippet markup comments. The Standard Doclet extracts what sits between the two markers without displaying the markers in the rendered code.

Because the example file lives in test sources, the build compiles it alongside tests. Javadoc reads it via `--snippet-path src/test/java`.

### 6.1. Regions Should Be Stable and Have Sufficient Context

A region should form a meaningful standalone illustration. If a region contains just `Utf8Text.open(path)`, readers may not see where to close the reader.

For lifecycle-managed resources, include `try-with-resources` inside the region. When examples need imports, put imports in the external snippet file so the file compiles; imports do not have to appear in HTML if Javadoc extracts only a method-body region.

Name regions after behavior, such as `read-with-reader`, `read-malformed-input`, or `start-fixture-server`. Stable names let tests and documentation point to the exact same excerpt.

## 7. Compiling Snippets as Ordinary Source Code

`javadoc` does not compile snippets. A straightforward way to verify external snippets is keeping them in the test source set so `javac` and the test runner compile them.

Illustrative compile commands:

```bash
javac -d target/classes \
  src/main/java/com/example/docs/Utf8Text.java

javac --add-modules jdk.httpserver -cp "target/classes:${TEST_CLASSPATH}" \
  -d target/test-classes \
  src/test/java/com/example/docs/Utf8TextExample.java \
  src/test/java/com/example/docs/Utf8TextTest.java \
  src/test/java/com/example/docs/FixtureServerExample.java \
  src/test/java/com/example/docs/FixtureServerTest.java
```

The command above uses POSIX shell environment variable syntax; `TEST_CLASSPATH` must include JUnit and test dependencies. On Windows, the classpath separator is `;` and variable syntax depends on the shell. With Maven or Gradle, placing example sources in `src/test/java` lets the build tool manage test classpaths and dependencies automatically.

If a snippet is a fragment rather than a full Java file, wrap the fragment in a test harness or extract the code into a method with a clear signature. The goal is verifying the exact displayed content rather than maintaining a separate copy edited independently.

## 8. Testing the UTF-8 Reader with JUnit

Tests should verify fixture bytes, Unicode content, and malformed-input errors. Example:

```java
package com.example.docs;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class Utf8TextTest {
    @TempDir
    Path tempDir;

    @Test
    void readsUtf8AndPreservesLineTerminators() throws Exception {
        Path file = tempDir.resolve("greeting.txt");
        byte[] expectedBytes =
                "Tiếng Việt 🌍\r\nSecond line\n".getBytes(StandardCharsets.UTF_8);
        Files.write(file, expectedBytes);

        assertArrayEquals(expectedBytes, Files.readAllBytes(file));
        assertEquals(
                "Tiếng Việt 🌍\r\nSecond line\n",
                Utf8Text.read(file));
        assertEquals(
                "Tiếng Việt 🌍\r\nSecond line\n",
                Utf8TextExample.read(file));
    }

    @Test
    void rejectsMalformedUtf8() throws Exception {
        Path file = tempDir.resolve("malformed.txt");
        Files.write(file, new byte[] {(byte) 0xC3, 0x28});

        assertThrows(IOException.class, () -> Utf8Text.read(file));
    }

    @Test
    void preservesUtf8BomAsCharacter() throws Exception {
        Path file = tempDir.resolve("with-bom.txt");
        Files.write(file, new byte[] {
                (byte) 0xEF, (byte) 0xBB, (byte) 0xBF, 0x41
        });

        assertTrue(Utf8Text.read(file).startsWith("\uFEFF"));
    }
}
```

These tests verify distinct contracts:

- Valid UTF-8 bytes decode into exact Unicode strings.
- Line terminators stay intact when reading the whole file.
- Malformed bytes trigger errors rather than silent replacement.
- BOMs are preserved per the sample API's policy.

Do not rely solely on `assertEquals` over strings encoded and decoded with the same default charset. Pin expected bytes to fixtures or verify them independently.

## 9. Building Javadoc with `--snippet-path`

When using external snippets, point `javadoc` to the snippet directory:

```bash
javadoc \
  --snippet-path src/test/java \
  -d target/apidocs \
  -sourcepath src/main/java \
  com.example.docs
```

Adjust `-sourcepath` and package names if your layout differs. Paths in `file="..."` resolve relative to the snippet path.

After running, inspect `Utf8Text`'s HTML page:

- Does the snippet display the exact region content?
- Did any `@start`/`@end` markers leak into HTML?
- Are indentation and highlighting easy to read?
- Do `{@link ...}` links point to the right APIs?
- Are there any Javadoc warnings for comments, tags, or broken references?

Pass `-Xdoclint:all` for stricter documentation checking. DocLint checks documentation and references; it does not replace compiling or testing snippets.

## 10. `SimpleFileServer` in Java 18

JEP 408 added Simple Web Server to JDK 18 in module `jdk.httpserver`. The `com.sun.net.httpserver.SimpleFileServer` API creates a small HTTP server serving static files from a directory.

Three primary factory methods:

| Method | Purpose |
| --- | --- |
| `createFileServer(addr, root, outputLevel)` | Creates an `HttpServer` with a file-serving handler |
| `createFileHandler(root)` | Creates an `HttpHandler` serving files and directory listings |
| `createOutputFilter(out, outputLevel)` | Creates a logging filter for HTTP exchanges |

`createFileServer` returns an unstarted server. The application calls `start()` to begin accepting requests. `rootDirectory` must be an absolute path to an existing, readable directory.

Minimal example:

```java
import com.sun.net.httpserver.SimpleFileServer;
import java.net.InetSocketAddress;
import java.nio.file.Path;

var server = SimpleFileServer.createFileServer(
        new InetSocketAddress("127.0.0.1", 8000),
        Path.of("build/fixtures").toAbsolutePath(),
        SimpleFileServer.OutputLevel.INFO);

server.start();
```

Binding `127.0.0.1` restricts the server to IPv4 loopback. Port `8000` is illustrative; in automated tests, use port `0` so the OS assigns an available ephemeral port.

### 10.1. The `jwebserver` CLI Tool

The JDK also ships `jwebserver` to serve directories without writing a Java class:

```bash
jwebserver --bind-address 127.0.0.1 \
           --port 8000 \
           --directory build/fixtures \
           --output info
```

View options with:

```bash
jwebserver --help
```

This tool is handy for serving fixtures or static files quickly during development. `SimpleFileServer` fits when tests need to start and stop servers inside test lifecycles.

## 11. Fixture Servers Should Only Serve Temporary Directories

A test fixture server should use a dedicated root holding only the required test files. Never point the root at a home folder, repository workspace, or directory with secrets.

A test can create a UTF-8 file inside `@TempDir`, start the server on loopback, and read the response with `HttpClient`:

```java
package com.example.docs;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FixtureServerTest {
    @TempDir
    Path tempDir;

    @Test
    void servesUtf8FixtureBytesOverHttp() throws Exception {
        Path root = Files.createDirectory(tempDir.resolve("fixtures"));
        byte[] expected =
                "fixture: Tiếng Việt 🌍\n".getBytes(StandardCharsets.UTF_8);
        Files.write(root.resolve("greeting.txt"), expected);

        HttpServer server = FixtureServerExample.create(root);

        try {
            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/greeting.txt");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpResponse<byte[]> response = HttpClient.newHttpClient().send(
                    request,
                    HttpResponse.BodyHandlers.ofByteArray());

            assertEquals(200, response.statusCode());
            assertArrayEquals(expected, response.body());
            assertEquals(
                    "fixture: Tiếng Việt 🌍\n",
                    new String(response.body(), StandardCharsets.UTF_8));
        } finally {
            server.stop(0);
        }
    }
}
```

The test verifies that response bytes match the original fixture. It then decodes bytes as UTF-8 per the defined contract. This avoids depending on terminal default charsets or charsets inferred from headers by HTTP clients.

### 11.1. Why Use Port 0?

Port `0` asks the operating system to allocate an available port upon binding. After starting, retrieve the actual port via `server.getAddress().getPort()`.

Never hardcode shared ports across test suites. Parallel tests can collide over fixed ports; port `0` minimizes collisions and keeps CI runs stable.

### 11.2. Cleaning Up the Server with `finally`

The server must be stopped even if the request fails or an assertion triggers. `finally` ensures `server.stop(0)` runs when the test finishes.

If a server is managed by a JUnit extension fixture, place start/stop calls in lifecycle callbacks. Either way, network resources must not leak past the test.

## 12. Limitations of `SimpleFileServer`

`SimpleFileServer` is designed for testing, development, and debugging. It serves static files from a directory tree and handles `GET`/`HEAD` requests; directories can return file listings if no index file exists.

Do not use it as a production web server. It lacks features typically needed in production deployments, such as user authentication, business-level authorization, production-configured TLS/HTTPS, dynamic routing, business rate limiting, or supervised deployment operations.

Safety principles for fixture servers:

- Bind to `127.0.0.1` or the appropriate loopback address.
- Serve only a temporary fixture folder, never sensitive directories.
- Use `OutputLevel.NONE` when tests do not need logs.
- Stop servers inside `finally` or lifecycle callbacks.
- Never treat directory listings as an application API.
- Never expose servers on `0.0.0.0` in ordinary tests.

## 13. Modules and Classpath

`SimpleFileServer` lives in module `jdk.httpserver`. For projects using named modules, declare dependencies:

```java
module com.example.docs {
    requires jdk.httpserver;
    requires java.net.http;
}
```

`java.net.http` is needed by tests using `HttpClient`; if the production module does not use an HTTP client, place that module requirement in test configuration instead of adding an unneeded dependency to the production module.

For applications on the classpath, you may need to add the JDK module during compilation or execution:

```bash
javac --add-modules jdk.httpserver -d target/classes ...
java --add-modules jdk.httpserver -cp target/classes ...
```

When running test frameworks, ensure the test JVM also resolves `jdk.httpserver`. If compilation passes yet runtime throws `NoClassDefFoundError` or `ClassNotFoundException` for `com.sun.net.httpserver`, inspect module path and `--add-modules`.

## 14. Testing Both HTTP Content and Headers

`SimpleFileServer` picks `Content-Type` from a built-in MIME table and filename. Do not assume every text response includes a `charset=UTF-8` parameter. To verify fixture encoding, test body bytes independently of headers:

```java
assertArrayEquals(expectedUtf8Bytes, response.body());

String text = new String(response.body(), StandardCharsets.UTF_8);
assertEquals(expectedText, text);
```

If an application must verify a specific HTTP header contract, configure the server/handler to match that contract and assert the header separately. Do not tie charset tests to unguaranteed MIME guesses.

For JSON, XML, or formats with their own encoding rules, tests should check media type, metadata, and body bytes per that format's specification.

## 15. Embedding the Fixture Server in Javadoc

You can write the server example in an external snippet file so it can be both extracted into Javadoc and compiled in test sources.

Example region `start-fixture-server` in `FixtureServerExample.java`:

```java
package com.example.docs;

import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import java.net.InetSocketAddress;
import java.nio.file.Path;

public final class FixtureServerExample {
    private FixtureServerExample() {
    }

    public static HttpServer create(Path fixtureRoot) {
        // @start region=start-fixture-server
        HttpServer server = SimpleFileServer.createFileServer(
                new InetSocketAddress("127.0.0.1", 0),
                fixtureRoot.toAbsolutePath(),
                SimpleFileServer.OutputLevel.NONE);
        server.start();
        // @end region=start-fixture-server
        return server;
    }
}
```

Javadoc can reference the region:

```java
{@snippet file="com/example/docs/FixtureServerExample.java"
          region="start-fixture-server"}
```

This region only creates and starts the server; callers must still call `stop(0)` when finished. In API docs, state server ownership and lifecycle clearly. For shorter examples, include `try/finally` in the region so readers see resource cleanup.

## 16. Testing the Server Snippet Rather Than Just Inspecting Rendering

External snippet files can be compiled alongside test sources. `FixtureServerTest` in Section 11 directly invokes `FixtureServerExample.create(root)`, sends an HTTP request, and asserts response bytes. Thus the exact source file holding the Javadoc-extracted region is compiled and run by the test suite.

A workflow you can adopt:

1. Store complete examples in `src/test/java`.
2. Mark named regions with `// @start region=...` and `// @end region=...`.
3. Extract regions via `{@snippet file=... region=...}`.
4. Compile example files with test sources.
5. Call example methods from JUnit, verify responses, and shut down the server.
6. Run Javadoc with `--snippet-path`.
7. Open HTML and verify the exact region displays.

To ensure snippet files remain tested sources, never maintain a separate copy solely for Javadoc. A single shared source file reduces the chance of documentation and tests drifting apart.

## 17. Inspecting Generated Javadoc Content

After running `javadoc`, review the HTML instead of checking only for exit code 0.

Errors that can occur:

- `file` path mismatches `--snippet-path`.
- Region name differs between the Javadoc tag and markers.
- Misplaced markers or missing `@end`.
- Snippet relies on imports/context omitted from the extracted part.
- Snippet compiles yet misrepresents the API contract.
- Snippet renders properly while the source file is omitted from test compilation.

When snippets include markup such as `@highlight`, `@replace`, or `@link`, check HTML to verify emphasis, replacements, and links match intent. Avoid decorative markup that misleads readers about what code actually executes.

## 18. Common Errors and Fixes

| Problem | Cause | Fix |
| --- | --- | --- |
| Vietnamese text becomes mojibake when reading fixtures | Used default charset or mismatched charset | Use explicit UTF-8 per contract and independent byte fixtures |
| Reader does not fail on malformed bytes | Used replacement-mode API or test did not read full input | Use `Files.newBufferedReader(..., UTF_8)` and consume full input in tests |
| Large files spike heap memory | Read entire file into a `String` | Use `open(Path)` and process line-by-line or in chunks |
| Javadoc cannot find snippet | Wrong `--snippet-path` or file path | Check relative paths and filenames |
| Region missing from output | `region` name mismatches markers | Align `region=...`, `@start`, and `@end` |
| Snippet renders yet code does not run | Javadoc does not compile snippets | Place external sources in test source sets and run compiler/JUnit |
| Test server hits port conflicts | Hardcoded port | Use port `0`, read assigned port after start |
| Tests hang or leak servers | Server not stopped when assertions fail | Use `finally` or test lifecycle hooks |
| HTTP body renders wrongly | Decoded body with charset guessed from terminal/headers | Compare raw bytes and decode per contract |
| Fixture files exposed beyond localhost | Bound all network interfaces or overly broad root | Bind loopback and serve a temporary directory |

## 19. Checklist Before Merging Documentation

- [ ] Fixture file charset is stated explicitly in API docs and examples.
- [ ] UTF-8 readers pass explicit charsets.
- [ ] Malformed/unmappable input contract is documented accurately.
- [ ] BOM and newline policies are stated.
- [ ] Returned readers state caller close responsibilities.
- [ ] External snippet example files compile.
- [ ] Named regions have matching marker pairs and match Javadoc tags.
- [ ] Tests verify fixture bytes and Unicode text.
- [ ] Tests cover malformed UTF-8 bytes.
- [ ] Server tests use `@TempDir`, loopback, and port `0`.
- [ ] HTTP responses are asserted on status and body bytes.
- [ ] Server is always stopped even when tests fail.
- [ ] Javadoc builds with `--snippet-path`.
- [ ] HTML is reviewed; Javadoc build is not treated as runtime testing.
- [ ] Build runs on target JDK with module `jdk.httpserver` resolved.

## 20. Common Misconceptions

- **"Javadoc `{@snippet}` automatically compiles code."** False. The Standard Doclet extracts and renders; compilers or test runners must check the code.
- **"JEP 413 exists from Java 18, so all older JDKs understand `{@snippet}`."** False. Requires JDK 18+ Standard Doclet or a doclet supporting the tag.
- **"`Files.newBufferedReader(path, UTF_8)` automatically strips BOMs."** False. A UTF-8 BOM decodes to `U+FEFF`; applications decide whether to strip or retain it per format.
- **"JEP 400 makes every file automatically UTF-8."** False. The JVM's default charset does not override file-format or protocol encoding contracts.
- **"`SimpleFileServer` is a lightweight production server."** False. It is designed for testing, development, and debugging.
- **"Fixture servers should bind `0.0.0.0` so tests reach them easily."** Unnecessary in local tests. Bind loopback to limit exposure.
- **"Fixed ports make tests predictable."** False. Parallel tests collide; use port `0`.
- **"Checking `Content-Type` suffices to prove UTF-8 bytes."** False. Compare body bytes and decode per contract charset.
- **"Code displaying cleanly in Javadoc means the example is tested."** False. Compile and run the external snippet file itself.

## 21. Official References

- [Programmer's Guide to Snippets — JDK 18](https://docs.oracle.com/en/java/javase/18/code-snippet/index.html): inline snippets, external snippets, regions, `--snippet-path`, and testing snippets.
- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): adding `{@snippet}` to the Standard Doclet in Java 18.
- [SimpleFileServer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): factory methods, file handler, and output filter.
- [SimpleFileServer — Java SE 18](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): API added in JDK 18.
- [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): purpose and scope of the simple file server.
- [The jwebserver Command — JDK 18](https://docs.oracle.com/en/java/javase/18/docs/specs/man/jwebserver.html): bind address, port, directory, and output options.
- [Files — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `newBufferedReader`, UTF-8, malformed input, and `readString`.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope of the default charset since Java 18.
