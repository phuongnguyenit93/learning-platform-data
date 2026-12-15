# Using `HttpClient` to Inspect Headers, Status, and Response Bytes Without Relying on a Browser

## 1. Why verify HTTP with Java instead of just opening a browser?

When using **Simple Web Server** from JDK 18 to share HTML, CSS, text, or sample data files, opening the URL in a browser is a quick way to inspect things visually. However, browsers automatically render HTML, fetch images, guess/interpret charsets, follow redirects, and hide many response details. A page displaying nicely **does not prove** the server sent the exact bytes, status, or headers that another application requires.

With `java.net.http.HttpClient`, a test program can verify separately:

- **Status:** which code did the server actually return, e.g., `200`, `404`, `405`, or `501`?
- **Headers:** do `Content-Type`, `Content-Length`, `Location`, or other headers match the contract?
- **Body bytes:** does the `byte[]` array match the source file or expected byte sequence?
- **Methods:** does `GET` return content while `HEAD` returns response metadata with no response body?
- **Error cases:** how are non-existent resources or unsupported request methods answered?

This lesson belongs to the **SimpleFileServer API** chapter of module `JAVA_VERSION_JAVA18`. Simple Web Server was introduced by **JEP 408 in JDK 18**; the HTTP Client API has been available since Java 11 and continues to be supported on modern JDKs. The lesson focuses on repeatable Java-based checks that do not depend on how a browser renders results.

## 2. Background: what does Simple Web Server serve?

`jwebserver` belongs to the `jdk.httpserver` module. It is a minimal HTTP/1.1 server for **testing, development, and debugging**, serving static files in a directory tree. It does not provide a full production web application system.

Core behaviors that still apply on modern JDKs:

| Request | Typical Simple Web Server behavior |
| --- | --- |
| `GET /xin-chao.txt`, file exists | Returns file contents, typically `200 OK` |
| `HEAD /xin-chao.txt`, file exists | Returns corresponding headers/status; **no body** |
| `GET /khong-ton-tai.txt` | Returns resource-not-found error, typically `404 Not Found` |
| `POST` to file handler | Unsupported; `jwebserver` may return `405` or `501` depending on case |
| `GET /subdir/` | Serves an index file if an appropriate one exists; otherwise returns a directory listing |
| `GET` to files like `.html`, `.txt` | Server picks `Content-Type` using a built-in MIME table based on file-type guessing |

`SimpleFileServer.createFileHandler(rootDirectory)` in JDK 24 supports **GET and HEAD**; the file handler's API documentation specifies **405** for other methods. The `jwebserver` command documentation states unsupported methods can receive **405 or 501**. Therefore, when testing the command-line server, do not assert that every unsupported method returns one single fixed code.

The server is not a browser: it returns status, headers, and bytes over HTTP. The client is responsible for interpreting the result.

## 3. Preparing a sample file with verifiable bytes

Suppose you want to serve `public/xin-chao.txt` as UTF-8. Create test data with an API that specifies the charset explicitly, avoiding file-writing tools that pick encodings from shell defaults.

You can use JDK's `jshell` to prepare the fixture in your working directory:

```java
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

Files.createDirectories(Path.of("public"));

Files.writeString(
        Path.of("public", "xin-chao.txt"),
        "Xin chào Việt Nam 🌿\n",
        StandardCharsets.UTF_8);
```

These are commands entered in `jshell`; after creating the file, use `/exit` to return to the shell. `Files.writeString` with `StandardCharsets.UTF_8` writes UTF-8 bytes; the sample data includes Vietnamese accented characters, an emoji, and a trailing LF character.

Start Simple Web Server from the directory containing `public`:

```shell
jwebserver -b 127.0.0.1 -p 8000 -d public
```

The server runs in the foreground. Open another terminal to run the verification client. The expected URL is:

```text
http://127.0.0.1:8000/xin-chao.txt
```

Using `127.0.0.1` keeps the test local to the machine. Serve only a dedicated fixture directory, never a directory containing secret keys or personal data. `jwebserver` is not meant for public production deployment.

### 3.1. Why does a UTF-8 fixture still need verification?

JEP 400 made UTF-8 the standard default charset for Java SE APIs that depend on the default charset starting in JDK 18, but that **does not automatically convert legacy file bytes**. When a file was written in another charset, an HTTP file server still serves the raw file bytes it reads. Using `Files.writeString(..., UTF_8)` in the example keeps the fixture contract explicit.

Do not assume the server automatically appends `charset=UTF-8` to `Content-Type` just because the file is UTF-8. Media type and actual charset are two separate things to verify.

## 4. The `HttpClient` API toolkit

| API | Purpose |
| --- | --- |
| `HttpClient.newBuilder()` | Creates an HTTP client with shared configuration |
| `HttpClient.Redirect.NEVER` | Preserves 3xx responses for inspection instead of following redirects automatically |
| `HttpClient.Version.HTTP_1_1` | Requests HTTP/1.1, matching `jwebserver` |
| `HttpRequest.newBuilder(uri)` | Builds a request targeting a specific URI |
| `GET()` or `method("HEAD", BodyPublishers.noBody())` | Chooses the request method |
| `timeout(Duration)` | Sets a time limit for the request |
| `client.send(request, handler)` | Sends synchronously and receives an `HttpResponse` |
| `response.statusCode()` | Retrieves the HTTP status code |
| `response.headers()` | Retrieves `HttpHeaders` |
| `response.body()` | Retrieves the body in the type chosen by `BodyHandler` |
| `BodyHandlers.ofByteArray()` | Receives the body as `byte[]` for exact comparison |

Example basic GET request:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(5))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("http://127.0.0.1:8000/xin-chao.txt"))
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();

HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

System.out.println("Status = " + response.statusCode());
System.out.println("HTTP version = " + response.version());
System.out.println("Body bytes = " + response.body().length);
```

`HttpClient` does not follow redirects automatically by default, but setting `Redirect.NEVER` explicitly makes test intent clear. Setting `HTTP_1_1` is also helpful because `jwebserver` serves HTTP/1.1 only.

A single `HttpClient` can be reused across many requests; there is no need to create a new client for every file check.

## 5. Checking status before interpreting the body

The HTTP status code tells you how the server handled the request. A browser can render an error page nicely; a test program should check the status independently.

```java
int status = response.statusCode();

if (status != 200) {
    throw new AssertionError(
            "Expected HTTP 200, got " + status);
}
```

Do not check only `response.body().length > 0`. A 404 error page can also contain plenty of HTML bytes. Conversely, a successful response can have an empty body depending on the endpoint.

Key status groups to know:

| Code / group | Meaning in tests |
| --- | --- |
| `200` | GET resource served successfully |
| `3xx` | Redirect; inspect `Location`, request URL, and redirect-following policy |
| `404` | Resource does not exist |
| `405` | Method not allowed for the resource/handler |
| `501` | Server does not support the requested method or capability |
| `5xx` | Server-side error; do not treat body contents as the expected file |

`client.send(...)` normally returns an `HttpResponse` even for 404 or 500; it does not throw `IOException` merely because the status is not 200. Network, DNS, connection-refused, or timeout failures are what raise exceptions.

### 5.1. Checking status for a missing resource

```java
HttpRequest missingRequest = HttpRequest.newBuilder()
        .uri(URI.create(
                "http://127.0.0.1:8000/khong-ton-tai-kiem-thu.txt"))
        .GET()
        .build();

HttpResponse<byte[]> missingResponse = client.send(
        missingRequest, HttpResponse.BodyHandlers.ofByteArray());

if (missingResponse.statusCode() != 404) {
    throw new AssertionError(
            "Expected 404, got " + missingResponse.statusCode());
}
```

Before running this example, ensure the fixture intentionally **does not contain** a file with that name. Never assert status values without controlling test resources.

### 5.2. Distinguishing redirects from successful content

If the server returns `301`, `302`, `307`, or `308`, `HttpClient.Redirect.NEVER` preserves the initial status. Then:

```java
int status = response.statusCode();

if (status >= 300 && status < 400) {
    String location = response.headers()
            .firstValue("Location")
            .orElse("<no Location>");
    System.out.println("Redirect to: " + location);
}
```

When `Redirect.NORMAL` is enabled, the client may follow redirects automatically; `response.uri()` can become the final target URI and status can be 200 even if the initial request hit a redirect. To verify what the origin server returned, pick `NEVER` in tests.

## 6. Reading `HttpHeaders` properly

`HttpHeaders` provides a read-only view of headers. HTTP header names are case-insensitive when queried through the API:

```java
String type = response.headers()
        .firstValue("Content-Type")
        .orElse("<absent>");

String lowerCaseLookup = response.headers()
        .firstValue("content-type")
        .orElse("<absent>");

System.out.println(type);
System.out.println(lowerCaseLookup);
```

Both lookups match the same header name according to HTTP rules. Commonly used methods:

- `firstValue("Content-Type")` returns `Optional<String>`, empty if the header is absent.
- `allValues("Set-Cookie")` returns all values for that header name without joining or splitting on commas automatically.
- `firstValueAsLong("Content-Length")` returns `OptionalLong`, empty if absent; if the value is not a valid number it can throw `NumberFormatException`.
- `map()` returns a multi-value map view for logging and debugging; do not depend on entry iteration order in the map.

A missing header and a header with an empty value are two distinct situations. When a header is required by the API contract, the test must fail clearly if it is absent.

### 6.1. `Content-Type` from SimpleFileServer is a guessed value

`SimpleFileServer.createFileHandler(...)` selects a file's `Content-Type` using its built-in MIME table. For instance, `.html` is commonly served as `text/html`, and `.txt` as `text/plain`.

That alone does not prove which encoding the file has. `Content-Type: text/plain` lacking a `charset` parameter does not turn a file into UTF-8; the application assumes UTF-8 **because the fixture's contract** defined it that way.

When writing a test:

```java
String type = response.headers()
        .firstValue("Content-Type")
        .orElseThrow(() -> new AssertionError(
                "GET response missing Content-Type"));

if (!type.toLowerCase(java.util.Locale.ROOT)
        .startsWith("text/plain")) {
    throw new AssertionError("Unexpected Content-Type: " + type);
}
```

The example serves only `.txt` files controlled by the lesson. Do not apply the same assertion to binary files or other media types. If a system requires exact `charset=UTF-8`, configure the server/handler accordingly and assert that parameter separately.

## 7. Comparing `Content-Length` against received bytes

`Content-Length` in HTTP is the length in **octets (bytes)**. `String.length()` counts UTF-16 code units, not UTF-8 byte count.

```java
String text = "Cà phê 🌿";

int units = text.length();
int byteLength = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8).length;

System.out.println("UTF-16 units = " + units);
System.out.println("UTF-8 bytes = " + byteLength);
```

After a successful GET on a static fixture without content coding, you can check the header when supplied by the server:

```java
byte[] bytes = response.body();

var declaredLength = response.headers()
        .firstValueAsLong("Content-Length");

if (declaredLength.isPresent()) {
    long advertised = declaredLength.getAsLong();
    if (advertised != bytes.length) {
        throw new AssertionError(
                "Content-Length=" + advertised
                + " but received " + bytes.length + " bytes");
    }
}
```

**Do not assume `Content-Length` is always present.** HTTP/1.1 can transmit bodies with other framing mechanisms, such as chunked transfer coding, in which case the header may be omitted. Even then, `response.body().length` still reports how many bytes `BodyHandler` collected.

Do not apply this comparison blindly to responses with `Content-Encoding` such as gzip: you need to understand how the length describes the encoded representation and how the client handles content coding. For uncompressed static fixtures, byte comparison is more direct.

## 8. Verifying raw bytes with `ofByteArray()`, `Arrays.equals`, and SHA-256

This is the most important part when you need to know the file server truly sent the exact file.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

byte[] expected = Files.readAllBytes(
        Path.of("public", "xin-chao.txt"));

byte[] actual = response.body();

if (!Arrays.equals(expected, actual)) {
    throw new AssertionError(
            "HTTP body does not match source file bytes");
}
```

Byte-level verification catches discrepancies that a browser may hide:

- Truncated file or extra trailing bytes.
- Altered CRLF/LF line endings.
- Present or missing UTF-8 BOM.
- Unintended charset conversion.
- Wrong file served even though displayed text looks similar.
- Altered bytes in images, PDFs, or binary payloads.

To log a compact byte summary without printing the entire file, use `MessageDigest` and `HexFormat`:

```java
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(actual);

System.out.println("SHA-256 = "
        + HexFormat.of().formatHex(digest));

System.out.println("First bytes = "
        + HexFormat.of()
                .withUpperCase()
                .formatHex(actual, 0, Math.min(actual.length, 24)));
```

Hashing alone is insufficient unless you know the expected hash; with a local fixture, you can hash both the source file and the body. `Arrays.equals` confirms full byte-for-byte equality when both arrays fit in memory.

### 8.1. Strict UTF-8 validation when the fixture is text

Suppose the fixture was created in UTF-8. Use `CharsetDecoder` to detect invalid byte sequences:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

String decoded = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(actual))
        .toString();

System.out.println(decoded);
```

`REPORT` detects malformed UTF-8 instead of silently substituting `U+FFFD` replacement characters. Still, a valid UTF-8 byte sequence does not prove the source was originally created in UTF-8; the fixture/file contract must still define the charset.

For images or binary files, never decode the body into a `String`. Compare bytes or hashes, and use a format-appropriate parser/decoder if needed.

## 9. Which charset does `BodyHandlers.ofString()` use?

This is a common point of confusion when comparing automated clients against byte-level tests.

According to the **Java SE 24** `HttpResponse.BodyHandlers` API:

| BodyHandler | Behavior |
| --- | --- |
| `ofString()` | Decodes the body using the charset specified in `Content-Type` if present and supported; falls back to UTF-8 when the header is missing or the charset is unsupported |
| `ofString(StandardCharsets.UTF_8)` | Decodes using the **specified** UTF-8 charset without inferring from headers |
| `ofByteArray()` | Keeps the body as `byte[]` without converting bytes into a `String` |
| `discarding()` | Discards the body, suitable when only status/headers matter |
| `ofInputStream()` | Streams the body; caller must close or drain the stream to release resources |

Example:

```java
HttpResponse<String> textResponse = client.send(
        request, HttpResponse.BodyHandlers.ofString());

HttpResponse<String> forcedUtf8 = client.send(
        request, HttpResponse.BodyHandlers.ofString(
                java.nio.charset.StandardCharsets.UTF_8));
```

These two calls can produce different results if the header declares a charset other than UTF-8. Both already convert bytes into a `String`, so neither is suitable for verifying whether the raw bytes were corrupted, gained a BOM, or changed line endings.

**For this kind of verification, prefer `ofByteArray()`.** It separates receiving bytes from interpreting charsets, allowing exact comparison of HTTP payloads against the source file.

This is the current API contract—do not assume `ofString()` always uses UTF-8 regardless of `Content-Type`.

## 10. Verifying `HEAD` without downloading file contents

`HEAD` asks the server to return resource metadata with `GET`-equivalent semantics, **without sending a response body**. This is how you verify status and headers without downloading a large file.

```java
HttpRequest headRequest = HttpRequest.newBuilder()
        .uri(URI.create(
                "http://127.0.0.1:8000/xin-chao.txt"))
        .method("HEAD", HttpRequest.BodyPublishers.noBody())
        .build();

HttpResponse<byte[]> headResponse = client.send(
        headRequest, HttpResponse.BodyHandlers.ofByteArray());

System.out.println("HEAD status = " + headResponse.statusCode());
System.out.println("HEAD Content-Type = "
        + headResponse.headers()
                .firstValue("Content-Type")
                .orElse("<absent>"));
System.out.println("HEAD body bytes = "
        + headResponse.body().length);
```

For an accessible resource, expect a success status and `headResponse.body().length == 0`. Headers such as `Content-Length` may describe the body size **that would have been sent for GET**, so **do not require HEAD's Content-Length to be 0**.

A server might not send every single GET metadata header in HEAD, so assert the headers required by contract rather than asserting all HEAD headers are identical to GET. To verify actual file bytes, you must still issue GET.

## 11. Complete example: testing GET and HEAD against a source file

Create `VerifySimpleFile.java` as shown below. The program takes two arguments: the served file URL and the path to the local source file. The source file is assumed to be UTF-8 like the fixture in Section 3.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Locale;

public class VerifySimpleFile {
    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                    "Usage: java VerifySimpleFile.java <url> <local-file>");
            System.exit(2);
        }

        URI uri = URI.create(args[0]);
        Path file = Path.of(args[1]);
        byte[] expected = Files.readAllBytes(file);

        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest get = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                get, HttpResponse.BodyHandlers.ofByteArray());

        require(response.statusCode() == 200,
                "GET status = " + response.statusCode());

        String contentType = response.headers()
                .firstValue("Content-Type")
                .orElseThrow(() -> new AssertionError(
                        "GET missing Content-Type"));

        require(contentType.toLowerCase(Locale.ROOT)
                        .startsWith("text/plain"),
                "Unexpected Content-Type: " + contentType);

        require(response.headers()
                        .firstValue("Content-Encoding").isEmpty(),
                "Fixture does not expect Content-Encoding");

        byte[] actual = response.body();
        require(Arrays.equals(expected, actual),
                "GET body differs from source file bytes");

        var declared = response.headers()
                .firstValueAsLong("Content-Length");

        if (declared.isPresent()) {
            require(declared.getAsLong() == actual.length,
                    "GET Content-Length does not match byte count");
        }

        String decoded = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(actual))
                .toString();

        System.out.println("GET status: " + response.statusCode());
        System.out.println("Content-Type: " + contentType);
        System.out.println("Body bytes: " + actual.length);
        System.out.println("Text: " + decoded);

        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(actual);
        System.out.println("SHA-256: "
                + HexFormat.of().formatHex(hash));

        HttpRequest head = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<byte[]> headResponse = client.send(
                head, HttpResponse.BodyHandlers.ofByteArray());

        require(headResponse.statusCode() == 200,
                "HEAD status = " + headResponse.statusCode());
        require(headResponse.body().length == 0,
                "HEAD must not have a response body");

        System.out.println("HEAD status: "
                + headResponse.statusCode());
        System.out.println("PASS: headers, status and bytes verified");
    }
}
```

Run the client in a different terminal from the one running `jwebserver`:

```shell
java VerifySimpleFile.java http://127.0.0.1:8000/xin-chao.txt public/xin-chao.txt
```

The program fails clearly if GET/HEAD does not return `200`, `Content-Type` does not suit a `.txt` file, an unexpected content coding appears, response bytes differ from source file bytes, `Content-Length` is present and mismatched, or bytes are invalid UTF-8.

### 11.1. What does a passing check mean?

When the program prints `PASS`, it proves **for this request**:

- GET and HEAD returned the expected statuses.
- The fixture's media type matches.
- The GET body matches the reference file byte-for-byte.
- The bytes pass strict UTF-8 decoding.
- HEAD has no body.

This is a repeatable HTTP verification independent of how a browser renders HTML or swaps display fonts/charsets. The result does not replace security, load, or server stability testing.

### 11.2. Why is `HttpClient` not closed in the example?

The example uses APIs available since Java 18 and exits the process once verification completes. On newer JDKs, `HttpClient` includes additional lifecycle management APIs; in long-running applications, reuse the client and release resources using the APIs of the JDK in use. The example itself opens no streaming body requiring closure because `ofByteArray()` consumes the entire response body before `send` returns.

## 12. Testing invalid requests or unsupported methods

A thorough test suite includes negative cases. With `jwebserver`, the file handler serves only GET and HEAD.

```java
HttpRequest post = HttpRequest.newBuilder()
        .uri(URI.create(
                "http://127.0.0.1:8000/xin-chao.txt"))
        .POST(HttpRequest.BodyPublishers.noBody())
        .build();

HttpResponse<byte[]> rejected = client.send(
        post, HttpResponse.BodyHandlers.ofByteArray());

int status = rejected.statusCode();

if (status != 405 && status != 501) {
    throw new AssertionError(
            "Unexpected status for unsupported method: " + status);
}
```

The `jwebserver` command docs permit either 405 or 501 for unsupported requests. When testing `SimpleFileServer.createFileHandler(...)` directly against its API contract, you can assert 405 specifically.

Do not use `HttpClient` to assume an arbitrary production server will return the exact same code. Expected statuses must come from the contract of the system under test.

## 13. When the response is a large or binary file

`BodyHandlers.ofByteArray()` holds the entire response in memory. This works well for small and medium fixtures, but is unsuitable for multi-gigabyte downloads.

Other options:

- `BodyHandlers.ofFile(path)` to write the body to a file and then compare bytes or compute a hash if needed.
- `BodyHandlers.ofInputStream()` to read as a stream, feeding `MessageDigest` and comparing bytes in chunks.
- `BodyHandlers.discarding()` when only status and headers are needed without verifying the body.
- `HEAD` when only metadata the server is willing to provide is needed.

With `ofInputStream()`, you must drain or close the `InputStream` to free HTTP resources. With `ofFile(path)`, clarify the destination path, write permissions, and how incomplete files are handled if the request fails.

Image, font, ZIP, or PDF data must be checked as bytes. Do not call `ofString()` or decode as UTF-8 just to print the body in a terminal.

### 13.1. Hashing does not replace HTTP contract checks

SHA-256 tells you whether response bytes match a reference copy; however, two files with identical content can still be sent with different metadata. Thus, the test suite must verify **status**, **headers**, and **body bytes** per the resource's requirements.

## 14. Situations that easily break tests

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Browser opens file fine, but byte test fails | BOM, newline, encoding, or source file differs from expected | Compare with `Arrays.equals` and hex to find differing bytes |
| GET returns 404 | Wrong URL, wrong `-d` directory, or fixture not created yet | Check server address and path relative to root |
| `ConnectException` | Server not running or wrong address/port | Check `jwebserver` and URL `127.0.0.1:8000` |
| GET returns 200 with unexpected `Content-Type` | MIME guessed by file extension | Verify extension or configure handler per contract |
| `Content-Length` is absent | Response uses another framing or server omitted header | Check header only when present; use `body.length` for received byte count |
| HEAD has positive `Content-Length` | Header reflects the size of the corresponding GET body | Do not require HEAD's `Content-Length` to be 0 |
| GET fails when printed as `String` | Body is not UTF-8 or is binary data | Keep `byte[]`, determine charset/media type first |
| 3xx turns into 200 automatically | Client configured to follow redirects | Use `Redirect.NEVER` to inspect the initial response |
| Error HTML treated as valid file | Checked only that body is non-empty | Check status and compare bytes with reference file |
| BodyHandler receives 404 and still has data | Body handler does not reject error status codes automatically | Check `statusCode()` before using payload |

## 15. Checklist for automating an HTTP verification test

Before marking a test passing, verify:

1. Correct JDK is used and server is running on loopback.
2. `jwebserver` serves the intended fixture directory.
3. File URL is properly encoded; resource exists.
4. HTTP status matches each GET, HEAD, or negative request.
5. `Content-Type` matches expected media type; do not infer charset from file extension.
6. Whether `Content-Encoding` is used; handle it if present.
7. `Content-Length` is understood as byte count and may be absent.
8. GET body is received via `ofByteArray()` when byte comparison is needed.
9. Bytes are compared to the reference source with `Arrays.equals` or hash.
10. For text fixtures, decoder uses the right charset and reports invalid bytes.
11. HEAD has no body, though metadata is not necessarily 0.
12. Redirects and 404, 405/501 cases are tested explicitly.
13. Suite can be re-run without opening a browser.

## 16. Self-check exercises

**Exercise 1.** A browser displays `xin-chao.txt` properly. Does that prove the server sent exact UTF-8 bytes?

*Answer:* No. The browser decoded and rendered the content. Use `BodyHandlers.ofByteArray()`, compare bytes against the source file, and use a strict UTF-8 decoder to verify.

**Exercise 2.** To check whether a file exists and inspect its metadata without downloading the body, should you use GET or HEAD?

*Answer:* Use HEAD. HEAD returns status and headers with the resource's semantics without a response body. To verify bytes, you must use GET.

**Exercise 3.** HEAD returns `Content-Length: 100` and a body of length 0. Is the server wrong?

*Answer:* Not necessarily. For HEAD, `Content-Length` can describe the size of the corresponding GET representation. HEAD still sends no response body.

**Exercise 4.** Does `BodyHandlers.ofString()` always decode as UTF-8 even if the `Content-Type` header specifies another charset?

*Answer:* No. Per Java SE 24, the no-arg overload uses the charset from `Content-Type` if present and supported; if missing or unsupported, it falls back to UTF-8. Only `ofString(StandardCharsets.UTF_8)` selects UTF-8 explicitly.

**Exercise 5.** When `GET` returns 404 yet the body contains HTML, why must it not be treated as a successful file download?

*Answer:* The body may contain an error page. You must verify `statusCode()` before using the body and compare bytes against the expected file.

**Exercise 6.** A `.txt` file has `Content-Type: text/plain` without `charset`. Can we conclude the server automatically converted the content to UTF-8?

*Answer:* No. SimpleFileServer chooses media types from a MIME table; it does not convert file bytes. Charset must be determined from the fixture contract or reliable metadata.

**Exercise 7.** Why can `Content-Length` be absent even when GET receives a body successfully?

*Answer:* HTTP supports framing mechanisms other than Content-Length, such as chunked transfer coding. You can use `response.body().length` to check how many bytes were received once the body is read into a `byte[]`.

**Exercise 8.** When testing large files, what should you use instead of `ofByteArray()`?

*Answer:* Use `ofInputStream()` to read in chunks or `ofFile(path)` to save the body, then hash/compare. With `InputStream`, make sure to close or drain it to free resources.

## 17. Key takeaways

`HttpClient` lets you verify Simple Web Server without relying on a browser. Separate three pieces of evidence: **status** indicates HTTP handling outcome, **headers** describe the representation, and **body bytes** confirm the exact data transmitted.

For static files, combine GET + `ofByteArray()` + byte comparison against the source file; use HEAD to inspect metadata without downloading the body. Use `HttpHeaders.firstValue`, `firstValueAsLong`, and `statusCode()` to assert the contract accurately. Remember that `ofString()` may decode using a charset from `Content-Type`, whereas `ofString(Charset)` uses the specified charset; neither replaces raw byte verification.

Simple Web Server from JDK 18 remains useful on modern JDKs for local testing, though it is meant strictly for development, testing, and debugging. A solid test suite should be repeatable and catch wrong status codes, headers, charsets, or bytes that a browser might mask.

### Official references

- [Oracle JDK 24 — jwebserver Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jwebserver.html).
- [Oracle Java SE 24 — SimpleFileServer](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html).
- [Oracle Java SE 24 — HttpClient](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Oracle Java SE 24 — HttpRequest](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpRequest.html).
- [Oracle Java SE 24 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [Oracle Java SE 24 — HttpHeaders](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpHeaders.html).
- [OpenJDK — JEP 408: Simple Web Server](https://openjdk.org/jeps/408).
