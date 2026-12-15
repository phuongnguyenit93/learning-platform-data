# `ofFile`, `ofFileDownload`, and Output Paths for HTTP Responses (Java 11 and later)

## 1. Why is downloading an HTTP Response to a file more than choosing a filename?

In the standard HTTP Client introduced in Java 11 (`java.net.http`), an HTTP response body may contain text, images, PDF documents, ZIP archives, or any sequence of bytes. When content is relatively large or must be stored persistently, a convenient approach is to instruct the HTTP Client to **write the body directly to a file**, rather than collecting it all into a `String` or `byte[]` in memory.

Two common APIs:

```java
HttpResponse.BodyHandlers.ofFile(path);

HttpResponse.BodyHandlers.ofFileDownload(directory, options);
```

Both produce `HttpResponse<Path>`, but how they decide the **output path** differs:

- **`ofFile(Path file)`:** the application **specifies the complete destination file path**, including the filename.
- **`ofFileDownload(Path directory, OpenOption... options)`:** the application specifies a **directory**; the filename is taken from the HTTP response's `Content-Disposition` header according to JDK-supported rules.

This difference directly affects trusting server metadata, avoiding file overwrites, checking HTTP status, `Path` rules, and responsibility for cleaning up files when a download fails.

**Lesson scope:** Java 11+ and APIs that remain supported in current JDKs. Do not use the old `com.sun.*` HTTP Client or examples depending on JavaFX or third-party download managers. Do not rely on `SecurityManager` as a modern protection mechanism: applications should enforce path validation, OS permissions, network rules, and downloaded-data checks themselves.

## 2. Data model: `BodyHandler<Path>` and `HttpResponse<Path>`

The HTTP Client uses the generic type of `BodyHandler<T>` to determine the type `T` of the response body in the application.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/report.bin"))
        .GET()
        .build();

Path destination = Path.of("downloads", "report.bin");

// Illustrative snippet: requires a real URL and an existing directory.
HttpResponse<Path> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(destination));

Path savedFile = response.body();
```

Steps:

1. `HttpRequest` defines the request; `GET()` does not imply naming a file.
2. `BodyHandlers.ofFile(destination)` creates a handler knowing **which file** will receive the response body.
3. `HttpClient.send(request, handler)` sends the request and consumes the response per the handler.
4. When `send` returns **successfully** with a file handler, the body has been completely written to the file per the API contract; `response.body()` is the `Path` of the written file.
5. `response.statusCode()` and `response.headers()` remain accessible. **Do not treat having a `Path` as meaning the HTTP status is 200.**

`HttpResponse<Path>` does not hold the payload bytes as a `String`; `response.body()` is neither the file contents nor a "download URL", but a **path object** pointing to the local file. If you want to read the contents afterward, use `Files` or an appropriate binary-processing API.

### Comparison table

| Property | `BodyHandlers.ofFile(file)` | `BodyHandlers.ofFileDownload(directory, options)` |
| --- | --- | --- |
| Path provided by caller | **Complete file path** | **Directory path** |
| Who chooses the filename? | Application | Server via `Content-Disposition` |
| Return type of `response.body()` | `Path` | `Path` |
| Requires `Content-Disposition` header? | **No** | **Yes**: `attachment` and `filename` |
| Parent directory exists? | Should create/verify beforehand | **Must** be an existing, writable directory |
| Allows setting `OpenOption`? | Has two-argument overload | Has varargs parameter |
| When download header is wrong/missing | Independent of naming header | Cannot determine filename; request may fail |
| File overwrite risk | Depends on target and open options | Depends on server-supplied name and open options |
| Use when | You need an **application-controlled** filename | You accept a server-supplied name in a trusted/controlled environment |

**Practical choice:** By default, use `ofFile` with an application-controlled target path. Choose `ofFileDownload` when the download protocol requires taking the name from the server and you already have policies for handling names, collisions, and write permissions.

## 3. `ofFile(Path file)`: choosing the exact destination file

### 3.1. Basic usage

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.net.http.HttpResponse;

Path directory = Path.of("downloads").toAbsolutePath().normalize();
Files.createDirectories(directory);

Path file = directory.resolve("manual.pdf");

HttpResponse.BodyHandler<Path> handler =
        HttpResponse.BodyHandlers.ofFile(file);
```

This is a **code snippet inside a method declaring `throws IOException`**, without sending a request yet. `Files.createDirectories` ensures the directory exists; it does not create the PDF file itself. When sending an HTTP request succeeds, the file is opened/created by the body subscriber per the open options.

If the response is `404 Not Found`, an `ofFile(file)` handler **can still write the error body** (such as an HTML page) into `manual.pdf`. Reason: predefined body handlers **do not check HTTP status codes**. A later section shows how to block unwanted statuses before writing.

### 3.2. Critical trap: default does **not** truncate an existing file

Per the Java SE 11 Javadoc:

```java
BodyHandlers.ofFile(file)
```

is equivalent to:

```java
BodyHandlers.ofFile(
        file,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)
```

These default options **do not include `TRUNCATE_EXISTING`**. When the file already exists and the new body is shorter than the old data, writing from the beginning does not chop off old trailing bytes at the end of the file.

Example:

```text
Old file:     OLD_LONG_DATA
New body:     FILE

Using default ofFile(file):
Result:       FILELONG_DATA

Using TRUNCATE_EXISTING:
Result:       FILE
```

This is not merely cosmetic: leftover old bytes can corrupt PDFs, ZIPs, JSON, digital signatures, or binary data. When you want to **replace an entire** destination file, specify options explicitly:

```java
import static java.nio.file.StandardOpenOption.CREATE;
import static java.nio.file.StandardOpenOption.TRUNCATE_EXISTING;
import static java.nio.file.StandardOpenOption.WRITE;

HttpResponse.BodyHandler<Path> replaceHandler =
        HttpResponse.BodyHandlers.ofFile(
                file, CREATE, WRITE, TRUNCATE_EXISTING);
```

And when you **do not want to overwrite** an existing file:

```java
import static java.nio.file.StandardOpenOption.CREATE_NEW;
import static java.nio.file.StandardOpenOption.WRITE;

HttpResponse.BodyHandler<Path> newFileOnly =
        HttpResponse.BodyHandlers.ofFile(
                file, CREATE_NEW, WRITE);
```

`CREATE_NEW` requires creating a new file and fails if the file already exists. This is usually a safe choice for a new download's filename; however, it **does not replace** path and permission validation.

### 3.3. `StandardOpenOption` values to know

| Option | Effect | When appropriate? |
| --- | --- | --- |
| `CREATE` | Creates file if missing; opens existing file if present | Application allows reusing target |
| `CREATE_NEW` | Creates only if missing; fails if already present | Avoid accidental overwrite |
| `WRITE` | Opens for writing bytes | Almost always needed for downloads |
| `TRUNCATE_EXISTING` | If file exists, truncates length to 0 before writing | Want to completely replace old file content |
| `APPEND` | Appends at the end of the file | Usually **inappropriate** for a normal HTTP response download |
| `READ` | Opens for reading | Not a normal choice for file body output |

Do not combine incompatible options or ones rejected by the implementation: the API may throw `IllegalArgumentException`; file-opening errors may also be reported via `IOException` while handling the body. Do not rely on simply adding `APPEND` to "resume a download": HTTP resume requires managing `Range`, `Content-Range`, `ETag`/`If-Range`, offsets, and integrity separately; blind appending can corrupt the file.

Note that `CREATE_NEW` is not an alias for `CREATE + TRUNCATE_EXISTING`: one **rejects an existing file**, while the other **can erase old content**.

## 4. `ofFileDownload(Path directory, OpenOption...)`: getting the filename from the server

### 4.1. Difference from ofFile

```java
Path downloads = Path.of("downloads")
        .toAbsolutePath()
        .normalize();

Files.createDirectories(downloads);

HttpResponse.BodyHandler<Path> handler =
        HttpResponse.BodyHandlers.ofFileDownload(
                downloads,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);
```

`ofFileDownload` takes a **directory path**, not a file path. The JDK determines the filename from the HTTP response header, for example:

```http
HTTP/1.1 200 OK
Content-Disposition: attachment; filename="report-2026.csv"
Content-Type: text/csv
```

After a successful download:

```java
HttpResponse<Path> response = client.send(request, handler);
Path actualFile = response.body();

// actualFile points to report-2026.csv in the downloads directory
```

`response.body()` is the source of truth for the actual path used. Do not assume all servers return filenames matching the URL. For instance, URL `/download?id=42` may return `filename="statement.pdf"`.

### 4.2. What does `Content-Disposition` need to contain?

The contract of `ofFileDownload` in Java 11 requires the `Content-Disposition` header:

1. Has disposition type **`attachment`**.
2. Has a **`filename`** parameter.
3. If the filename contains multiple path components, the implementation uses only the **final component** combined with the caller-specified directory.

Typical valid example:

```http
Content-Disposition: attachment; filename="report.txt"
```

Examples insufficient per contract:

```http
Content-Disposition: inline; filename="report.txt"
```

```http
Content-Disposition: attachment
```

If the required header is missing or unsuitable, download processing will fail rather than falling back to the last URL segment. In the test program, a response lacking `Content-Disposition` causes `IOException`. **Do not write applications assuming the JDK will default to `download.bin` or derive a name from the URL.**

### 4.3. Directory must exist and be writable

For `ofFileDownload`, `directory` must point to a valid directory belonging to an appropriate file system for the implementation and be writable; the Javadoc specifies `IllegalArgumentException` for invalid/nonexistent/non-writable directories right when creating the handler, as well as `IOException` if saving the file fails.

Therefore, create the directory in your own application **before** calling:

```java
Path downloads = Path.of("downloads")
        .toAbsolutePath()
        .normalize();
Files.createDirectories(downloads);
```

Do not pass `downloads.resolve("file.pdf")` to `ofFileDownload` — that is a **file path**, not a directory. Conversely, `ofFile` takes a file path.

### 4.4. Security notes when trusting filenames from HTTP headers

The filename in `Content-Disposition` is **server-supplied metadata**; it may differ from expectations, collide with existing files, contain invalid OS characters, or deliberately cause conflicts. The Javadoc has a rule to use only the final component if a name has multiple path components, yet this is **not a comprehensive validation mechanism** for untrusted files.

Appropriate safeguards:

- Download only from endpoints/sources trusted and controlled by the application.
- Use a dedicated download directory, avoiding directories with configuration files or critical executables.
- Prefer `CREATE_NEW` so identically named files are not silently overwritten.
- After receiving `response.body()`, check the path, filename, extension, size limits, and content per business rules **before using it**.
- If you require absolute control over filenames, **do not use `ofFileDownload`**; choose a safe name yourself and use `ofFile`.
- Do not treat an extension from a header as proof a file is safe; `.pdf`, `.csv`, or `.jpg` can still contain malformed or malicious data.
- Across platforms, slashes and backslashes may be interpreted differently; do not rely on hand-rolled regexes to "guarantee" how every file system handles names.

## 5. `Path`: relative, absolute, parent directory, and resulting file

`java.nio.file.Path` is solely a **path representation object**; creating a `Path` does not create a file or directory.

Example:

```java
Path relative = Path.of("downloads", "report.pdf");
Path absolute = relative.toAbsolutePath().normalize();

System.out.println(relative.isAbsolute()); // false
System.out.println(absolute.isAbsolute()); // true
```

For relative paths, meaning depends on the JVM process's **working directory** in the runtime environment. Across IDEs, CI, services, containers, or operating systems, `downloads/report.pdf` can point somewhere unexpected.

If the application has a controlled storage directory:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path storageRoot = Path.of("app-data", "downloads")
        .toAbsolutePath()
        .normalize();

Files.createDirectories(storageRoot);

String safeName = "invoice-42.pdf";
Path file = storageRoot.resolve(safeName).normalize();

if (!file.getParent().equals(storageRoot)) {
    throw new IllegalArgumentException("Invalid destination");
}
```

This example applies when `safeName` is a **simple filename chosen by the application**. If `safeName` comes from user input, validate much more strictly before `resolve`: disallow separators, dot segments, empty names, illegal characters, OS-reserved names, etc. Checking `normalize()`/`startsWith(root)` only handles **path syntax** and does not exclude symbolic links or concurrent filesystem changes (TOCTOU).

Use `response.body()` to inspect the saved file:

```java
Path saved = response.body();

System.out.println(saved.getFileName());   // file name
System.out.println(saved.getParent());     // parent directory
System.out.println(saved.toAbsolutePath().normalize());
```

Do not assume `response.body()` is always automatically an absolute path; it reflects the path used by the body handler. `Path.getFileName()` returns the **final segment** according to the current provider, which differs from parsing HTTP URI queries or segments.

### Filename from URL is not the filename on disk

Three concepts should be kept separate:

| Kind | Example | Decided by |
| --- | --- | --- |
| Remote resource URI | `https://api.example.com/export?id=42` | Server API / HTTP request |
| `Content-Disposition filename` | `statement-42.csv` | HTTP response metadata |
| Local output path | `/safe/downloads/statement-42.csv` | Caller chooses directory and body handler chooses filename |

Even if the remote URI ends with `/report`, `ofFileDownload` still relies on `Content-Disposition` per contract. Even if `Content-Disposition` suggests `report.csv`, `ofFile(customPath)` still writes to the caller-specified `customPath`.

## 6. HTTP status: why can 404 still be written to a file?

An important misconception: `BodyHandlers.ofFile` and `ofFileDownload` by default **do not check `statusCode()`**. They decide how to consume the body, not how to interpret "200 is good, 404 is an error" for the application.

If the server returns:

```http
HTTP/1.1 404 Not Found
Content-Type: text/plain

NOT_FOUND
```

and the caller uses:

```java
HttpResponse<Path> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(errorPath));
```

then `response.statusCode() == 404`, yet the file at `errorPath` **may already contain `NOT_FOUND`**. Checking status only **after** `send` cannot prevent error bytes from already being written to disk.

The right solution when you want to **write files only for allowed statuses** is a custom `HttpResponse.BodyHandler<Path>`; the handler receives `ResponseInfo` **after headers/status arrive but before the body is processed**:

```java
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

// Placed inside a method; destination is a validated Path.
HttpResponse.BodyHandler<Path> onlySuccess = info ->
        info.statusCode() == 200
                ? HttpResponse.BodyHandlers.ofFile(
                        destination,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE).apply(info)
                : HttpResponse.BodySubscribers.replacing(
                        (Path) null);
```

- When status is **200**, the handler uses the file subscriber to write.
- When status is not 200, `replacing((Path)null)` consumes/discards the body and the response body is `null`; **no destination file is created** via this branch.
- After `send`, the caller **must still check the status code** and report an error per the API contract.
- If the endpoint validly returns `201` or `206`, replace `== 200` with an appropriate predicate. Do not assume `206 Partial Content` is a complete file; that is a resume/range case requiring separate handling.

Do not use `response.body() != null` instead of checking status in flows with other handlers. HTTP status, media type, and file validity are separate verification steps.

## 7. Complete Java 11+ program, running offline with an internal HTTP server

The example uses `com.sun.net.httpserver.HttpServer` to spin up a **local** HTTP server requiring no Internet connection. This is a test-fixture tool in the standard JDK module `jdk.httpserver`, not an external library, and not a recommendation to use it as a production web server.

The program reproduces:

1. Default `ofFile` leaving trailing bytes from an older file.
2. Adding `TRUNCATE_EXISTING` so the file matches the new body exactly.
3. `ofFileDownload` taking the filename from `Content-Disposition: attachment; filename="report.txt"`.
4. Missing filename header causing an error.
5. Default handler still saving the body of a `404` response.
6. Custom handler checking status to refuse saving a `404` body.

Save the following as **`ResponseToFileDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Comparator;
import java.util.stream.Stream;

public class ResponseToFileDemo {
    static void respond(HttpExchange exchange, int status,
                        String text, String contentDisposition)
            throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        if (contentDisposition != null) {
            exchange.getResponseHeaders().add(
                    "Content-Disposition", contentDisposition);
        }
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("response-file-demo-");
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        server.createContext("/fixed",
                e -> respond(e, 200, "FILE", null));
        server.createContext("/download",
                e -> respond(e, 200, "REPORT",
                        "attachment; filename=\"report.txt\""));
        server.createContext("/missing",
                e -> respond(e, 200, "NO_HEADER", null));
        server.createContext("/error",
                e -> respond(e, 404, "NOT_FOUND", null));
        server.start();

        try {
            URI base = URI.create("http://" +
                    server.getAddress().getHostString() + ":" +
                    server.getAddress().getPort());
            HttpClient client = HttpClient.newHttpClient();
            HttpRequest fixed = HttpRequest.newBuilder(
                    base.resolve("/fixed")).GET().build();

            Path output = dir.resolve("fixed.txt");
            Files.writeString(
                    output, "OLD_LONG_DATA", StandardCharsets.UTF_8);

            HttpResponse<Path> first = client.send(
                    fixed, HttpResponse.BodyHandlers.ofFile(output));
            System.out.println("ofFileStatus=" + first.statusCode());
            System.out.println("pathMatched=" + first.body().equals(output));
            System.out.println("defaultContent=" +
                    Files.readString(output, StandardCharsets.UTF_8));

            client.send(fixed, HttpResponse.BodyHandlers.ofFile(
                    output, StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING));
            System.out.println("truncatedContent=" +
                    Files.readString(output, StandardCharsets.UTF_8));

            HttpResponse<Path> downloaded = client.send(
                    HttpRequest.newBuilder(
                            base.resolve("/download")).GET().build(),
                    HttpResponse.BodyHandlers.ofFileDownload(
                            dir, StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE));
            System.out.println("downloadName=" +
                    downloaded.body().getFileName());
            System.out.println("downloadContent=" +
                    Files.readString(
                            downloaded.body(), StandardCharsets.UTF_8));

            try {
                client.send(
                        HttpRequest.newBuilder(
                                base.resolve("/missing")).GET().build(),
                        HttpResponse.BodyHandlers.ofFileDownload(
                                dir, StandardOpenOption.CREATE_NEW,
                                StandardOpenOption.WRITE));
            } catch (IOException ex) {
                System.out.println("missingFilename=IOException");
            }

            Path errorPath = dir.resolve("error.txt");
            HttpResponse<Path> error = client.send(
                    HttpRequest.newBuilder(
                            base.resolve("/error")).GET().build(),
                    HttpResponse.BodyHandlers.ofFile(errorPath));
            System.out.println("errorStatus=" + error.statusCode());
            System.out.println("errorFileContent=" +
                    Files.readString(errorPath, StandardCharsets.UTF_8));

            Path guardedPath = dir.resolve("guarded.txt");
            HttpResponse.BodyHandler<Path> only200 = info ->
                    info.statusCode() == 200
                            ? HttpResponse.BodyHandlers.ofFile(
                                    guardedPath,
                                    StandardOpenOption.CREATE_NEW,
                                    StandardOpenOption.WRITE).apply(info)
                            : HttpResponse.BodySubscribers.replacing(
                                    (Path) null);

            HttpResponse<Path> guarded = client.send(
                    HttpRequest.newBuilder(
                            base.resolve("/error")).GET().build(),
                    only200);
            System.out.println("guardedStatus=" + guarded.statusCode());
            System.out.println("guardedFileExists=" +
                    Files.exists(guardedPath));
        } finally {
            server.stop(0);
            try (Stream<Path> paths = Files.walk(dir)) {
                paths.sorted(Comparator.reverseOrder()).forEach(p -> {
                    try {
                        Files.deleteIfExists(p);
                    } catch (IOException ex) {
                        throw new java.io.UncheckedIOException(ex);
                    }
                });
            }
        }
    }
}
```

Compile and run with JDK 11 or later, enabling the `jdk.httpserver` module used for the fixture:

```bash
javac --release 11 --add-modules jdk.httpserver ResponseToFileDemo.java
java --add-modules jdk.httpserver ResponseToFileDemo
```

**Verified stdout:**

```text
ofFileStatus=200
pathMatched=true
defaultContent=FILELONG_DATA
truncatedContent=FILE
downloadName=report.txt
downloadContent=REPORT
missingFilename=IOException
errorStatus=404
errorFileContent=NOT_FOUND
guardedStatus=404
guardedFileExists=false
```

### Result analysis

- The file contained old data `OLD_LONG_DATA`; the new response contained `FILE`. With default `ofFile(output)`, the output is `FILELONG_DATA` because it **does not truncate automatically**.
- Adding `TRUNCATE_EXISTING` leaves only `FILE`; that is the right choice for full-file replacement behavior.
- `downloadName=report.txt` proves `ofFileDownload` takes the name from `Content-Disposition` rather than from URL `/download`.
- `missingFilename=IOException` occurs because the response lacks the required `attachment; filename=...` metadata.
- `errorStatus=404` yet `errorFileContent=NOT_FOUND`: predefined `ofFile` can save error bodies too.
- `guardedFileExists=false`: the custom `BodyHandler` inspects status before selecting a subscriber, so on `404` no file is created.

The example uses a **temporary** directory and deletes it after running, leaving no data behind in the project. Output avoids printing absolute paths or random server ports, making stdout deterministic on systems with an appropriate JDK.

## 8. Practical pattern: application-chosen file, no overwrite, and status check

In real software, you often want to download a specific file to a controlled name. The following pattern is meant for **a method declaring `throws IOException, InterruptedException`**. The URL is illustrative: replace it with a valid endpoint in your system.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;

Path storage = Path.of("app-data", "downloads")
        .toAbsolutePath()
        .normalize();
Files.createDirectories(storage);

Path target = storage.resolve("invoice-42.pdf");
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/invoices/42/pdf"))
        .timeout(Duration.ofSeconds(30))
        .GET()
        .build();

HttpResponse.BodyHandler<Path> handler = info ->
        info.statusCode() == 200
                ? HttpResponse.BodyHandlers.ofFile(
                        target,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE).apply(info)
                : HttpResponse.BodySubscribers.replacing((Path) null);

HttpResponse<Path> response =
        HttpClient.newHttpClient().send(request, handler);

if (response.statusCode() != 200) {
    throw new IOException("Download failed: HTTP " +
            response.statusCode());
}

Path savedFile = response.body();
// File has been completely written when send returns successfully.
```

**This is not a standalone program** because it is written as a snippet inside a method and requires a real endpoint. Safety steps already present:

- Destination file is determined by the application: `invoice-42.pdf`.
- Directory is proactively created.
- `CREATE_NEW` rejects an existing file.
- Only status `200` responses are selected to write the file.
- After `send`, status is still checked before treating the request as successful.
- The actual `Path` is read from `response.body()`.

However, this pattern does not replace **content validation**, size limits, checksum verification, or atomic file completion. Those responsibilities must be added when data trustworthiness/importance is high.

### If you want to replace an existing file

You can use:

```java
HttpResponse.BodyHandlers.ofFile(
        target,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING);
```

Note, however, that the old file is truncated **before** the new body finishes downloading. If the network fails midway, you can lose the old data and leave an incomplete new file behind.

**Safer solution for important data:** create a temporary file in the same directory, write the response into the temporary file, validate size/checksum/format, and then move the temporary file to the final name with `Files.move`. If atomic replacement is required, use `ATOMIC_MOVE` when supported by the file system; handle `AtomicMoveNotSupportedException` with an appropriate fallback policy. Clean up the temporary file in failure paths. Using an atomic move alone does not prove downloaded content is trustworthy; validation is still required.

## 9. Files are not necessarily text: the handler writes body bytes

`BodyHandlers.ofFile` and `ofFileDownload` are suitable choices for **binary output** such as PDFs, images, and archives; they do not require knowing a charset.

```text
HTTP response bytes
     |
     v
BodyHandler<Path> → filesystem file
     |
     +-- handle PDF/ZIP/image with appropriate APIs
     |
     +-- if genuinely text: read with a known Charset
```

Example only when the file is **truly UTF-8 text**:

```java
String text = Files.readString(
        response.body(), java.nio.charset.StandardCharsets.UTF_8);
```

Do not call `Files.readString` on a PDF/ZIP, and do not infer from the extension that a file is text. `ofFile` **does not automatically** convert text to UTF-8; it is not equivalent to `BodyHandlers.ofString(charset)` followed by `Files.writeString`. It transfers the response body's bytes into the file.

Also distinguish:

- **`Content-Type`**: media type declared by the server; used to choose parsers/validation, does not rename the file in `ofFile`.
- **`Content-Disposition`**: hints presentation/download behavior and filename; `ofFileDownload` relies on it.
- **`Content-Length`**: body length info if provided by the server; may be absent or untrustworthy when dealing with untrusted sources.
- **`Content-Encoding`**: if the response carries a protocol-compressed payload, decoding/decompression requirements may depend on application and HTTP client design. Do not assume the file is already in its final form solely because of its extension.

If size limits are needed, treat `Content-Length` strictly as an **initial check**. A peer may omit the header or transmit data differing from that claim. For strict byte limits, you need a subscriber/streaming pipeline enforcing actual limits; the default file handlers do not provide a global download quota out of the box.

## 10. I/O errors, partial files, and request lifecycle

### 10.1. `send` success and file completion

For file-writing handlers, the Javadoc confirms: when `HttpResponse<Path>` returns **normally**, the body has been completely written to the file, and `response.body()` is that file's path.

For `sendAsync`:

```java
java.util.concurrent.CompletableFuture<HttpResponse<Path>> future =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofFile(file));
```

When the future completes normally and supplies `HttpResponse<Path>`, the handler's file-completion rules are the same. While the future **has not yet completed**, do not treat a file appearing on disk as a finished download.

### 10.2. Failures before or mid-write

Common issues:

- DNS/network/TLS/timeouts, connection resets, early server close.
- Missing write permissions or nonexistent parent directory.
- `CREATE_NEW` hitting an existing file; `TRUNCATE_EXISTING` destroying old data if the download fails.
- Disk full, file system error, or target modified by another process.
- `ofFileDownload` unable to extract a filename from `Content-Disposition`.
- The file may have been **created or partially written** before an `IOException`/completion failure occurs.

Therefore, this code is **unsafe if it merely trusts that a file exists on disk**:

```java
// DO NOT use file existence as proof of a successful download.
if (Files.exists(target)) {
    process(target);
}
```

Replace that with checking completion status (response/future succeeded), HTTP status, content validation, size/checksum, and cleanup policy. For critical files, use a dedicated temp file and rename only after verification.

### 10.3. Write permissions and paths

`Files.createDirectories(directory)` can create a directory, yet does not guarantee the program will always have permission to write files inside it. Filesystem permissions, antivirus software, quotas, and symlinks can affect the moment the file is actually opened.

Do not take an absolute path from an HTTP response header to join directly into the filesystem without a policy. Even though `ofFileDownload` uses the final filename component, the application still needs to restrict where files are written and what objects may be created. To reduce path traversal/overwrite risks, prefer server-side or app-side **allowlisted** filenames with `ofFile`; use `CREATE_NEW` inside an isolated directory.

## 11. Combining status, headers, and content for safe downloads

A maintainable download flow can be divided into four layers:

1. **Request policy:** allowed URL/host/scheme, sensible timeouts, controlled redirects.
2. **Response policy:** is the status valid? Appropriate `Content-Type`? Is `Content-Disposition` required?
3. **Storage policy:** safe output directory, trusted filename, whether overwriting is allowed, size/file-type limits, filesystem permissions.
4. **Completion policy:** response/future completed, valid file, matching checksum/byte count, move temp file to final target, cleanup on error.

A custom `BodyHandler` allows **step 2** to run before the body is written to file:

```java
HttpResponse.BodyHandler<Path> guarded = info -> {
    int status = info.statusCode();
    String mediaType = info.headers()
            .firstValue("Content-Type")
            .orElse("");

    if (status != 200 || !mediaType.startsWith("application/pdf")) {
        return HttpResponse.BodySubscribers.replacing((Path) null);
    }

    return HttpResponse.BodyHandlers.ofFile(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE).apply(info);
};
```

This is an **illustrative skeleton inside a method**, assuming `target` has already been validated. In real systems, `Content-Type` checks should parse the full media type rather than just `startsWith` when strictness is needed; peer-declared content types also **do not replace** checking the actual bytes. For responses with multiple valid statuses (e.g., 201), the policy must match the API protocol.

### Post-write validations

After success and before releasing the file:

- Check `Files.size(path)` against business limits; for large files, enforce limits during download rather than waiting until the end.
- If a trusted checksum/hash from an independent source exists, compare it against the saved file. Do not treat a checksum provided by the same untrusted source as sole proof of authenticity.
- Verify binary format/signature or PDF/ZIP/JSON structure per intended use.
- Never automatically execute or open downloaded files with untrusted programs.
- Clean up failed/temporary files and log sufficient details (status, destination, cause). Avoid logging URLs containing tokens or sensitive data.

**No API automatically turns an unvalidated response body into a safe file just by using `Path`.**

## 12. `ofFile`/`ofFileDownload` compared to other BodyHandlers

| API | Result | Advantages | Limits / when to use? |
| --- | --- | --- | --- |
| `ofFile(path)` | `HttpResponse<Path>` | Streams bytes to an app-named file | Must manage path, overwrite, status, cleanup |
| `ofFileDownload(directory, opts)` | `HttpResponse<Path>` | Automatically gets name from `Content-Disposition` | Depends on `attachment; filename` header and server-supplied name |
| `ofByteArray()` | `HttpResponse<byte[]>` | Easy to inspect/parse bytes in RAM | Holds entire body in memory |
| `ofString(charset)` | `HttpResponse<String>` | Convenient for text responses | Charset must match; unsuitable for binary |
| `ofInputStream()` | `HttpResponse<InputStream>` | Caller can read as a stream and enforce limits | Must close `InputStream`; response may return before body arrives |
| `discarding()` | `HttpResponse<Void>` | Discards body when not needed | No file or body result |

If reading a small JSON file, `ofString(UTF_8)` can be simple. If the server sends a multi-MB ZIP, `ofFile` avoids allocating a large `byte[]` on the heap. If you need incremental byte control, header sniffing, stream-time size limits, or complex decoding, `ofInputStream` or a custom body subscriber may fit better.

**Do not confuse** `HttpRequest.BodyPublishers.ofFile(path)` with `HttpResponse.BodyHandlers.ofFile(path)`:

- `BodyPublishers.ofFile(path)` reads a **local file to send in an HTTP request** (upload).
- `BodyHandlers.ofFile(path)` writes the body of an **HTTP response to a local file** (download).

Similar names, **opposite data-transfer directions**.

## 13. Common mistakes and fixes

| Symptom | Common cause | Solution |
| --- | --- | --- |
| New file has leftover trailing bytes | `ofFile(file)` defaults to `CREATE, WRITE` without truncate | Add `TRUNCATE_EXISTING` or download to a new file with `CREATE_NEW` |
| File contains HTML error content but is named `.pdf` | Predefined handler still saves 404/500 body | Check status in a custom `BodyHandler` before writing |
| `ofFileDownload` creates no file | Header missing `attachment` or `filename`, invalid directory, write permission error | Verify HTTP headers, directory, permissions; use `ofFile` if app-side naming is needed |
| Destination file overwritten unexpectedly | Used `CREATE`/`TRUNCATE_EXISTING` with colliding name | Use `CREATE_NEW` or assign unique app-generated names |
| `FileAlreadyExistsException` / `IOException` | `CREATE_NEW` hit existing file or filesystem rejected | Do not overwrite silently; pick a new name or notify the user |
| Saved to wrong directory | Used relative `Path` under an unexpected working directory | Anchor to an application directory using `toAbsolutePath().normalize()` |
| `IllegalArgumentException` creating handler | Invalid options or invalid directory for `ofFileDownload` | Check option combinations and `Files.isDirectory`/writability |
| File exists on disk yet app cannot read it | Download failed mid-transfer, leaving partial file | Use only after response/future succeeds and file is validated |
| `response.body()` does not look like the file URL | `Path` is a **local** file, not a remote URI | Use `Path` and `Files`; do not call `URI.resolve` on it |
| Server returns strange filename | `ofFileDownload` trusts `Content-Disposition` | Isolate in dedicated directory, validate name/format, use `ofFile` if fixed name needed |
| Large file download fills disk | No output quota/limit | Enforce byte limits and filesystem quotas, monitor while streaming |
| Using `ofFile` to upload | Confused `BodyHandler` and `BodyPublisher` | Upload: `HttpRequest.BodyPublishers.ofFile`; download: `HttpResponse.BodyHandlers.ofFile` |
| Returned `HttpResponse<Path>` but code expects text content | Confused result type with payload | `response.body()` is `Path`; read text only when media type/charset match |
| Download retry leaves corrupted file | Appending/truncating without managing resume | Use temp filename + retry from scratch or implement `Range`/`ETag` per protocol |

## 14. Self-check questions (with answers)

**1.** Does `BodyHandlers.ofFile(Path.of("a.txt"))` automatically name the file from the `Content-Disposition` header?

**Answer:** No. The target file is `a.txt` specified by the caller, regardless of any name suggested by the server. `ofFileDownload` is the one that uses the header name.

**2.** Which open options does `ofFile(file)` use by default?

**Answer:** `CREATE` and `WRITE`. By default, it does **not** include `TRUNCATE_EXISTING`. If the existing file is longer than the new body, extra trailing bytes may remain.

**3.** When using `CREATE_NEW, WRITE`, what happens if the file already exists?

**Answer:** Creating the new file fails; the caller must handle the error rather than accidentally overwriting existing data.

**4.** `ofFileDownload(dir, CREATE_NEW, WRITE)` receives response `Content-Disposition: inline; filename="x.csv"`. Does it satisfy the contract?

**Answer:** No. The Javadoc requires disposition type `attachment` together with the `filename` parameter. Do not assume it will fall back to the URL filename.

**5.** The server returns `404` with body `NOT_FOUND`. Does `BodyHandlers.ofFile(errorPath)` prevent writing because the status is not 200?

**Answer:** No. Predefined body handlers do not check status; the error body can still be saved. Use a custom `BodyHandler` to inspect status before choosing the file subscriber.

**6.** With `HttpResponse<Path>`, what is `response.body()`?

**Answer:** A `Path` pointing to the file written on the local machine per the handler, not a `String` containing the payload or a remote URI.

**7.** If the file has appeared on the filesystem while `client.send` is still running or threw `IOException`, should you process it right away?

**Answer:** No. The file may be incomplete. Only release it after the request completes, status is valid, and data passes validation.

**8.** If you want to save to `downloads/report-42.zip` regardless of how the server names it, which API do you choose?

**Answer:** `BodyHandlers.ofFile(Path.of("downloads", "report-42.zip"), ...)`. Create/verify the directory beforehand, and pick `CREATE_NEW` or truncate per policy.

**9.** If the `Content-Disposition` header specifies `attachment; filename="report.csv"`, what path does `ofFileDownload` save to?

**Answer:** A `Path` combining the **caller-provided directory** with the name `report.csv`. Obtain the exact path from `response.body()` upon completion.

**10.** By default, does `ofFile` write the body to the file as UTF-8 text?

**Answer:** No. It writes the bytes of the HTTP response body; it does not turn PDF/ZIP into text or transcode charsets.

**11.** Do `BodyPublishers.ofFile` and `BodyHandlers.ofFile` have the same function?

**Answer:** No. One is the data source **sent out** in a request, while the other is the destination **received** from a response.

**12.** When you want to replace an important file and cannot tolerate a partial file, should you write directly using `TRUNCATE_EXISTING`?

**Answer:** Usually no. Downloading to a separate temp file, validating, and moving to the destination is safer; handle atomic-move support and cleanup according to the filesystem.

## Current standard documentation

- [Oracle Java SE 11 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofFile`, `ofFileDownload`, `Content-Disposition` requirements, `Path` return type, and the rule that default handlers do not check status.
- [Oracle Java SE 27 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): confirms the file-download APIs remain current.
- [Oracle Java SE 11 — `HttpResponse.BodyHandler`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html): `ResponseInfo`, selecting a `BodySubscriber` based on status/headers before reading the body.
- [Oracle Java SE 11 — `StandardOpenOption`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE`, `CREATE_NEW`, `WRITE`, `TRUNCATE_EXISTING`, and `APPEND`.
- [Oracle Java SE 11 — `Path`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Path.html): path representation, `resolve`, `getFileName`, and normalization.
- [Oracle Java SE 11 — `Files`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `createDirectories`, `size`, `move`, `exists`, and I/O operations.
- [RFC 6266 — Use of the Content-Disposition Header Field in HTTP](https://www.rfc-editor.org/rfc/rfc6266): meaning of `attachment`, `filename`, and precautions when applying sender-suggested names.

**Key takeaway:** `ofFile` gives the application **control over the entire file path**, whereas `ofFileDownload` uses **the application's directory + the filename from `Content-Disposition`**. Both return `HttpResponse<Path>` once the file has been completely written if response handling succeeds. Always specify open options deliberately, check status before writing when needed, keep outputs in a trusted directory, and validate the file before use.