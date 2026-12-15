# Practice Building an Independent Fixture Server with Temp Directory, Dynamic Port, and Deterministic Cleanup

## 1. Objectives and scope

In the **JAVA_VERSION_JAVA18** module, the `com.sun.net.httpserver.SimpleFileServer` API was introduced in Java 18 (JEP 408) and remains useful on modern JDKs for serving static files during **testing, development, and debugging**. In the **SimpleFileServer API** chapter, this lesson focuses on building an HTTP fixture with a clear lifecycle so each test owns its own data and network resources.

After this lesson, you will know how to:

1. Create a **dedicated temporary directory** for each fixture and write the files to be served into it.
2. Bind the server only to the **loopback address** and ask the OS for a **dynamic port** using port `0`.
3. Read the actual port after the server binds and build URIs for client requests, without hard-coding `8080` or any fixed port.
4. Verify responses by HTTP status and **exact payload bytes**, including both UTF-8 text and binary data.
5. Stop the server and delete the entire temporary directory via `try-with-resources`, even when assertions throw exceptions.
6. Run two fixtures concurrently without sharing directories, ports, or data.

**Scope:** this lesson uses HTTP on the local machine. `SimpleFileServer` does not provide features needed for public servers such as authentication, authorization, or production security hardening; use it strictly as intended for fixtures/tests under its supported API contract.

## 2. Three sources of flakiness in HTTP tests

A test using a file server commonly encounters three issues:

| Source of error | Flaky example | How this lesson solves it |
| --- | --- | --- |
| **Port collision** | Multiple tests share port `8080`, causing `BindException` in parallel runs | Bind port `0`; read the actual port from `server.getAddress().getPort()` |
| **Data collision** | Tests share one `fixtures/` directory and overwrite `sample.txt` | Each fixture has its own `Files.createTempDirectory(...)` |
| **Resource leak** | Failing assertions leave the server running and temp files on disk | `AutoCloseable` fixture; stop server first, delete directory tree afterward |

Do not try to "reserve" a port with `ServerSocket(0)`, close that socket, and then bind the server to the retrieved port. There is a time window where another process can claim the port (race condition). Let **`SimpleFileServer` itself** bind directly to port `0`, then read the assigned port.

Similarly, `File.deleteOnExit()` runs only when the JVM exits and provides no deterministic cleanup point per test. For independent fixtures, release resources immediately upon leaving the `try-with-resources` scope.

## 3. APIs needed on modern JDKs

### 3.1. `SimpleFileServer.createFileServer`

Method:

```java
HttpServer server = SimpleFileServer.createFileServer(
        address,
        absoluteRootDirectory,
        SimpleFileServer.OutputLevel.NONE
);
```

- `address` is the `InetSocketAddress` used to bind. Port `0` means the OS selects an available port.
- `absoluteRootDirectory` must be an **absolute path** that exists, is a directory, and is readable. Otherwise, the method fails.
- `OutputLevel.NONE` turns off simple file server HTTP logging in tests, keeping output clean. You can use `INFO` or `VERBOSE` when investigating errors.
- The method returns an **unstarted `HttpServer`** whose address is already bound. Call `start()` to begin handling requests; read `getAddress().getPort()` to obtain the assigned port.

`SimpleFileServer` creates a default handler serving files and subdirectories under root. Its handler supports `GET`/`HEAD` and returns `405` for other methods; missing files typically return `404`. Do not assert that HTML directory listing contents or `Content-Type` headers are identical across every OS: MIME detection may depend on the environment's MIME table.

### 3.2. Binding to loopback instead of all interfaces

In the example, use:

```java
InetSocketAddress address = new InetSocketAddress("127.0.0.1", 0);
```

`127.0.0.1` restricts listening to local IPv4 loopback; port `0` lets the OS allocate a port. This is a simple choice for common Windows/Linux machines. In an IPv6-only environment, you can substitute the IPv6 loopback address and build URIs with proper IPv6 host syntax.

Avoid `new InetSocketAddress(0)` in fixtures when the goal is local-only access: the wildcard address can listen on multiple interfaces. A server serving temporary test files should limit its network scope right at bind time.

### 3.3. Stopping the server

`HttpServer.stop(int delay)` stops accepting new requests, waits for active exchanges to finish or until `delay` seconds elapse, and then closes connections and stops the server thread. `stop(0)` is suitable after the test has already received the full response. A stopped `HttpServer` cannot be started again; a new fixture needs a new server.

Use `try-with-resources` by wrapping `HttpServer` in a fixture class implementing `AutoCloseable`. Stopping the server must happen **before deleting temporary files**, especially on Windows where a file still in use by the server may fail to delete.

## 4. Fixture lifecycle to control

```text
Each test run
       |
       v
createTempDirectory()  -> dedicated fixture directory
       |
       v
Write UTF-8 text file + binary file
       |
       v
createFileServer(loopback, port 0, root, NONE)
       |
       v
server.start() -> read server.getAddress().getPort()
       |
       v
HTTP client: GET, check status/bytes, check 404/405
       |
       v
finally / try-with-resources
       |
       v
server.stop(0) -> close HTTP exchanges
       |
       v
Files.walk(root) -> delete children first, delete root last
       |
       v
No directory/port held by fixture
```

With two concurrent fixtures, this sequence executes independently for each fixture; A's data is never written into B's root. When a test fails midway, cleanup is still called. If cleanup fails, the test must see that error rather than hiding resource leaks.

## 5. Complete program: two independent fixtures

Save the following content as `SimpleFileServerFixtureLab.java` using UTF-8. The program uses APIs available since Java 18 and tests both text files and binary data.

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

public final class SimpleFileServerFixtureLab {
    private static final String A = "Fixture A | Xin chào 🚀\n";
    private static final String B = "Fixture B | Nội dung khác\n";
    private static final byte[] BINARY = {
            0x00, 0x01, (byte) 0x80, (byte) 0xFF
    };

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        Path oldRootA = null;
        Path oldRootB = null;

        try (Fixture first = Fixture.start(A);
             Fixture second = Fixture.start(B)) {
            oldRootA = first.root();
            oldRootB = second.root();

            check(!oldRootA.equals(oldRootB), "Fixtures share directory");
            check(first.port() != second.port(), "Fixtures share port");
            check(first.port() > 0 && second.port() > 0, "Invalid port");

            assertGetBytes(client, first.uri("message.txt"),
                    A.getBytes(StandardCharsets.UTF_8));
            assertGetBytes(client, second.uri("message.txt"),
                    B.getBytes(StandardCharsets.UTF_8));
            assertGetBytes(client, first.uri("assets/raw.bin"), BINARY);

            HttpResponse<byte[]> missing = client.send(
                    HttpRequest.newBuilder(first.uri("missing.txt"))
                            .timeout(Duration.ofSeconds(5))
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofByteArray());
            check(missing.statusCode() == 404, "Missing file must return 404");

            HttpResponse<byte[]> post = client.send(
                    HttpRequest.newBuilder(first.uri("message.txt"))
                            .timeout(Duration.ofSeconds(5))
                            .POST(HttpRequest.BodyPublishers.noBody()).build(),
                    HttpResponse.BodyHandlers.ofByteArray());
            check(post.statusCode() == 405, "File handler accepts GET/HEAD only");

            System.out.println("FIXTURE_A=" + first.baseUri());
            System.out.println("FIXTURE_B=" + second.baseUri());
            System.out.println("HTTP_ASSERTIONS=PASS");
        } // Automatically closes second, then first, even if assertions fail.

        check(oldRootA != null && Files.notExists(oldRootA),
                "Fixture A directory still exists");
        check(oldRootB != null && Files.notExists(oldRootB),
                "Fixture B directory still exists");
        System.out.println("CLEANUP=PASS");
    }

    private static void assertGetBytes(
            HttpClient client, URI uri, byte[] expected) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5)).GET().build();
        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        check(response.statusCode() == 200,
                "GET " + uri + " returned " + response.statusCode());
        check(Arrays.equals(expected, response.body()),
                "Byte content mismatch: " + uri);
    }

    private static void check(boolean valid, String message) {
        if (!valid) throw new AssertionError(message);
    }

    // Each instance owns its own root, HttpServer, and dynamic port.
    private static final class Fixture implements AutoCloseable {
        private final Path root;
        private final HttpServer server;
        private final URI baseUri;
        private boolean closed;

        private Fixture(Path root, HttpServer server, URI baseUri) {
            this.root = root;
            this.server = server;
            this.baseUri = baseUri;
        }

        static Fixture start(String content) throws IOException {
            Path root = Files.createTempDirectory("sfs-fixture-")
                    .toAbsolutePath().normalize();
            HttpServer server = null;
            try {
                Files.writeString(root.resolve("message.txt"),
                        content, StandardCharsets.UTF_8);
                Path assets = Files.createDirectories(root.resolve("assets"));
                Files.write(assets.resolve("raw.bin"), BINARY);

                // Port 0: let the server itself bind to an OS-assigned port.
                InetSocketAddress address =
                        new InetSocketAddress("127.0.0.1", 0);
                server = SimpleFileServer.createFileServer(
                        address, root, SimpleFileServer.OutputLevel.NONE);
                server.start();

                int port = server.getAddress().getPort();
                if (port <= 0) {
                    throw new IllegalStateException("Failed to obtain port");
                }
                URI base = URI.create("http://127.0.0.1:" + port + "/");
                return new Fixture(root, server, base);
            } catch (IOException | RuntimeException failure) {
                // Even on startup failure, leave no files/sockets behind.
                if (server != null) server.stop(0);
                try {
                    deleteTree(root);
                } catch (IOException cleanup) {
                    failure.addSuppressed(cleanup);
                }
                throw failure;
            }
        }

        Path root() {
            return root;
        }

        int port() {
            return server.getAddress().getPort();
        }

        URI baseUri() {
            return baseUri;
        }

        URI uri(String relativePath) {
            return baseUri.resolve(relativePath);
        }

        @Override
        public synchronized void close() throws IOException {
            if (closed) return;
            closed = true;
            server.stop(0);
            deleteTree(root);
        }

        private static void deleteTree(Path root) throws IOException {
            if (Files.notExists(root)) return;

            List<Path> paths;
            // Files.walk does not follow symbolic links by default.
            try (Stream<Path> stream = Files.walk(root)) {
                paths = stream.sorted(Comparator.reverseOrder()).toList();
            }

            IOException first = null;
            for (Path path : paths) {
                try {
                    Files.deleteIfExists(path);
                } catch (IOException e) {
                    if (first == null) first = e;
                    else first.addSuppressed(e);
                }
            }
            if (first != null) throw first;
        }
    }
}
```

### 5.1. Compiling and running on JDK 18+

```bash
javac -encoding UTF-8 --add-modules jdk.httpserver SimpleFileServerFixtureLab.java
java --add-modules jdk.httpserver SimpleFileServerFixtureLab
```

The example uses the classpath; `--add-modules jdk.httpserver` explicitly expresses the dependency on the module containing `SimpleFileServer`. If the application is a named module, declare `requires jdk.httpserver;` in `module-info.java`. These commands also run in PowerShell/Command Prompt when the JDK is in `PATH`.

Illustrative output (ports are OS-selected and not fixed):

```text
FIXTURE_A=http://127.0.0.1:51841/
FIXTURE_B=http://127.0.0.1:51842/
HTTP_ASSERTIONS=PASS
CLEANUP=PASS
```

Do not assert specific port numbers, port ordering, or that port numbers are consecutive. Tests only need the actual URI provided by the fixture and to verify the two servers operate independently.

### 5.2. Why are these assertions valuable?

- `first` and `second` have separate roots even though both serve `/message.txt`. Each GET is compared against the **UTF-8 bytes** of its own content; this catches accidental fixture data mix-ups.
- `assets/raw.bin` is checked using `Arrays.equals(byte[], byte[])`, not through a text decoder; bytes `80` and `FF` are not valid standalone UTF-8, yet are valid binary data.
- The `404` test relies only on status when the file is missing. The `405` test relies on the handler contract accepting only `GET`/`HEAD`. Avoid asserting verbatim HTML body text for errors or directory listings.
- `HttpClient.send` and `BodyHandlers.ofByteArray()` ensure the response body is fully received before stopping the server. Connect and request timeouts ensure network issues fail within bounded time.
- Upon leaving `try-with-resources`, Java closes B then A. If an assertion throws, `close()` is still called; if cleanup also fails, Java preserves the cleanup error as a suppressed exception.

The program does not use `Thread.sleep()` to guess when the server is ready. `createFileServer` binds the port before `start()`; after `start()`, the client uses the exact published URI. It avoids `try (HttpClient client = ...)` to stay compatible with Java 18 APIs: `HttpClient` closing via `AutoCloseable` was added in later JDKs.

## 6. Predictable cleanup: both success and failure paths

"Deterministic" cleanup means the test has an **explicitly programmed lifecycle endpoint**, independent of garbage collection or JVM exit timing.

### 6.1. Three key termination paths

| Scenario | Who cleans up? | What to verify |
| --- | --- | --- |
| Server created and test succeeds | `Fixture.close()` on leaving `try-with-resources` | Server stops accepting requests, temp directory deleted |
| Fixture created successfully but assertion fails | `try-with-resources` still calls `close()` | Assertion error preserved; no leaked server/root |
| Root created, but writing files or starting server fails | `catch` inside `Fixture.start()` | Stop server if created; delete root; preserve original error and attach cleanup errors |

On the success path, `Files.notExists(root)` after leaving the block proves the directory is gone. On the failure path, Java skips statements after the block if the exception is uncaught, yet `close()` still runs.

If you want to verify cleanup on an intentionally failing test, save the path and check it in a test harness `finally` block. There is no need to add a global "cleanup hook" when each fixture already manages its own resources.

### 6.2. Why stop the server before deleting?

The server may hold an HTTP socket or read files to send responses. Calling `stop(0)` after the client reads the full body stops accepting new requests; then temporary files and the root directory are deleted. On Windows, deleting a file with an open handle can fail, so cleanup ordering must be explicit.

Do not put `Thread.sleep` inside `close` to "wait a little longer." Instead, rely on completed synchronous requests and call `stop`. If tests use asynchronous requests, await `CompletableFuture` or exchange completion before cleanup. `stop(0)` is not an infinite wait for all background tasks to finish.

### 6.3. Why delete child files before parent directories?

`Files.delete(root)` fails if a directory is not empty. Collecting paths with `Files.walk(root)` and sorting in reverse order deletes child files and subdirectories before `root`. `Files.walk` does not follow symbolic links by default, so a symlink inside the fixture will not cause traversal outside root.

Do not change this to `FOLLOW_LINKS` just to "clean deeper"; that could traverse outside the fixture directory. Moreover, delete only the `root` created by the test itself—never run recursive cleanup on the project working directory or a user-supplied path.

### 6.4. Never swallow cleanup errors

If temporary files cannot be deleted, `close()` should throw `IOException`. If an assertion also failed, `try-with-resources` attaches the cleanup error as a suppressed exception; this gives the maintainer full information on both the primary failure and leftover resources.

Avoid `catch (Exception ignored) {}` in cleanup paths. File permission errors, open file handles, or antivirus scans can explain why a test fails only on a specific OS.

## 7. Integrating into JUnit or a test runner

In larger test suites, you can promote `Fixture` to a shared helper in the test source set. Each test creates a fresh fixture; with JUnit Jupiter, put the fixture in `try-with-resources` right inside the test method:

```java
@Test
void shouldServeFixtureFile() throws Exception {
    try (Fixture fixture = Fixture.start("Content for this test\n")) {
        URI target = fixture.uri("message.txt");
        // Send GET, assert status 200 and exact body bytes.
    }
} // Fixture.close() is called even if the assertion fails.
```

This illustrates usage placement; import `org.junit.jupiter.api.Test` when placed in a JUnit project. Without JUnit, the standalone program in Section 5 is sufficient for practice.

You can use JUnit's `@TempDir` to create temp directories and let JUnit clean them up, but pick **one clear owner** for the directory lifecycle. When the helper creates its own temp root and cleans it up as in the example, do not let JUnit delete it a second time. Any test runner must still ensure the server stops before the directory is deleted.

### 7.1. When running tests in parallel

Two fixtures are safe to live concurrently:

- Roots are created via `Files.createTempDirectory`, each with a distinct path.
- Each `SimpleFileServer` binds port `0` during server creation; the OS assigns an available port.
- URIs come from the fixture instance itself, not a "global test port" environment variable or shared mutable `static` field.
- Identical filenames are not an issue because roots are separate.
- Each test closes its own fixture at the end of the test rather than using global cleanup that could delete another test's root.

If a fixture must be shared across an entire test class, configure lifecycle via the test framework and ensure all requests complete before teardown. However, for exercises verifying independence, giving each test a fresh fixture minimizes unintended shared state.

## 8. Common mistakes when building fixtures

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `BindException: Address already in use` | Used fixed port, or wildcard bind collided with another server | Use loopback and port `0` |
| Client sends requests to port `0` or `8080` | Did not read actual port from `server.getAddress()` | Build URI from the server's bound port |
| `IllegalArgumentException` when creating server | Root missing, not absolute, not a directory, or unreadable | Create root with `Files.createTempDirectory` beforehand |
| `404` for a file that should exist | File written to another directory or wrong URI | Check `root.resolve(relativePath)` and `fixture.uri(relativePath)` |
| GET returns expected text yet test fails | Difference in newline, UTF-8, or character bytes | Compare `byte[]` instead of just eyeballing terminal output |
| Test fails only on Windows when deleting files | Client/server still holds file open or handler path unfinished | Read full response, `server.stop(0)` before deleting |
| Parallel tests interfere with each other | Shared root or shared configured port | One fixture instance per test |
| Failing assertion leaves temp files behind | Cleanup placed at end of method instead of `finally`/`close` | Wrap fixture in `try-with-resources` |
| Test passes on one machine, wrong Content-Type on another | MIME detected per environment | Assert status and bytes per contract; do not pin MIME unnecessarily |

### 8.1. When should SimpleFileServer NOT be used?

Simple file server fits testing static resources: HTML, JSON fixtures, small downloads, images, or binary bytes. If a test needs stateful endpoints, authentication, multipart uploads, conditional streaming, or custom responses, use `HttpServer` with appropriate `HttpHandler` implementations or a dedicated mock server.

Never put a directory containing sensitive information into root, even when binding loopback. This API is designed for testing/development, not as a public web server.

## 9. Checklist before finalizing a fixture

1. Root is created temporarily, is an absolute path, and contains only test data.
2. Server binds to loopback with port `0`; URI uses the port returned by `getAddress()`.
3. No fixed ports, `Thread.sleep` waits for server startup, or shared mutable state variables.
4. Test data specifies charset explicitly, e.g., `Files.writeString(..., StandardCharsets.UTF_8)`.
5. Client has connect and request timeouts; reads the full body before teardown.
6. Assertions compare status and bytes; avoid depending on HTML listings or environment-guessed MIME types.
7. `close()` stops the server first and then deletes child files → parent directories.
8. Cleanup runs even when setup fails or assertions fail.
9. Cleanup errors are reported, never silently ignored.
10. Run two fixtures concurrently to demonstrate isolation of roots, ports, and content.

## 10. Extended practice exercises

**Exercise A — data isolation:** change fixture A's content to `"Đơn hàng A"` and B's to `"Đơn hàng B"`. Send GET `/message.txt` to both URIs and verify returned bytes do not mix.

**Exercise B — intentional failure check:** modify an assertion to expect the wrong value. Confirm the test fails and observe that cleanup still runs; restore the right assertion afterward.

**Exercise C — binary data:** add `assets/payload.bin` containing all bytes from `00` to `FF`. Send GET and compare with `Arrays.equals`; do not convert binary bytes to a String for checking.

**Exercise D — cleanup on Windows/Linux:** run the program several times consecutively and verify no leftover `sfs-fixture-*` temp directories or old servers holding ports remain. Because ports are dynamic, consecutive runs do not need the same port number.

**Exercise E — teardown on setup failure:** trigger a file creation error or unreadable root in a copy of the test program. Compare the original exception and cleanup exception (if any), and confirm no server is left behind.

**Completion criteria:** ability to create independent fixtures, allocate dynamic ports properly, obtain URIs from bound servers, test HTTP by bytes and status, and reclaim servers + temp directories through a clear lifecycle even when tests fail.

### References

- [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): goals and API scope since JDK 18.
- [SimpleFileServer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): `createFileServer`, `OutputLevel`, GET/HEAD, serving files/directories.
- [HttpServer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `getAddress()`, `start()`, `stop(int)`.
- [Files — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `createTempDirectory`, `walk`, `deleteIfExists`.
- [HttpClient — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client and `BodyHandlers`.
