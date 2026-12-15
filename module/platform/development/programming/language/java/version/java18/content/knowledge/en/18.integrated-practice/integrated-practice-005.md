# Step-by-Step Verification of Hostname, Connection Address, and HTTP Content to Isolate Cross-Component Failures

## 1. Objective: Pinpoint the Failing Layer Instead of Guessing

An HTTP request can fail at many different layers: the hostname fails to resolve, DNS returns the wrong address, the application connects to the wrong port, the server is not listening on that address, the HTTP request receives an error status, or the status is `200 OK` while the body is malformed or has invalid UTF-8 encoding.

For example, when calling:

~~~text
http://api.example.test:8080/health
~~~

you must separate at least three questions:

1. **Hostname:** Does `api.example.test` resolve to an appropriate network address?
2. **Connection address:** Can the process open a TCP connection to a chosen IP address and port `8080`?
3. **HTTP content:** Do the server's returned status, headers, and response bytes match the application contract?

This lesson belongs to the **Integrated Practice** chapter of module `JAVA_VERSION_JAVA18`. The techniques remain applicable on modern JDKs, covering `InetAddress`, `Socket`, `HttpClient`, explicit UTF-8 (JEP 400), and the simple HTTP tool introduced in JDK 18 (JEP 408). We combine them to isolate where failures occur using step-by-step evidence, without relying on deprecated mechanisms.

After this lesson, you will be able to:

- Extract `scheme`, `host`, `port`, and `path` fields accurately from a URI.
- Inspect the IP list returned by `InetAddress.getAllByName` without assuming there is only one address.
- Test direct TCP connectivity to each address/port, distinguishing it from the actual HTTP connection.
- Capture status, content type, content length, and the **raw bytes** of an HTTP response.
- Detect malformed UTF-8 bodies using `CharsetDecoder` with `CodingErrorAction.REPORT`.
- Distinguish DNS, TCP, TLS, HTTP status, content type, encoding, and business-data failures.
- Build a reproducible loopback lab and then transfer the diagnostic workflow to real services.

## 2. Request Path and Observation Points

~~~mermaid
flowchart TD
    A[URI: scheme, host, port, path] --> B[Resolve hostname into IP candidates]
    B --> C[Probe TCP to IP and port]
    C --> D{HTTPS scheme?}
    D -- Yes --> E[TLS handshake and certificate verification]
    D -- No --> F[Send HTTP request]
    E --> F
    F --> G[Receive HTTP status and response headers]
    G --> H[Receive body bytes]
    H --> I[Decode UTF-8 per content contract]
    I --> J[Validate JSON/schema/business values]
~~~

Classification table based on **collected evidence**:

| Layer | Verification Question | Example Evidence | What It Does Not Prove |
| --- | --- | --- | --- |
| URI | Which host/port/path does the URL contain? | `uri.getHost()`, `uri.getPort()` | Does not prove the host exists. |
| Resolver | Does the hostname resolve to an IP? | `InetAddress.getAllByName(host)` | Does not prove the port is open. |
| TCP | Can a connection open to IP:port? | `Socket.connect(...)` | Does not prove the server returns valid HTTP. |
| TLS (if HTTPS) | Does the server authenticate for the hostname? | HTTP client TLS handshake result | Does not prove status or body is valid. |
| HTTP | What are the status and headers? | `HttpResponse.statusCode()`, `headers()` | `200` alone does not prove the data is valid. |
| Encoding | Are the body bytes valid UTF-8? | Strict decoder | Does not prove JSON or schema is valid. |
| Application | Does content have the right fields, types, and meaning? | Parser/schema check, assertions | Does not replace lower-layer checks. |

Never skip a layer just because the previous one succeeded. Valid DNS does not guarantee TCP; valid TCP does not guarantee HTTP; HTTP `200` does not guarantee valid UTF-8 bytes or business data.

## 3. Distinguishing Hostname, IP, Bind Address, and HTTP `Host`

In the URI `http://localhost:8080/health`:

- `localhost` is the **host requested by the client**.
- `8080` is the **target port**; for HTTP without an explicit port the default is `80`, and for HTTPS it is `443`.
- `/health` is the **resource path** on the HTTP server.
- The resolver may return `127.0.0.1`, `::1`, or multiple other addresses depending on machine configuration.
- The server only accepts connections on the address and port it actually **binds/listens** on.

An application might bind `127.0.0.1` while the client tries connecting to `::1`. Both are loopback addresses, yet they belong to different address families. Never assume a server bound to IPv4 automatically accepts IPv6 connections.

### Hostname and IP Are Not Fully Interchangeable

When a client uses a hostname, that hostname may also be used at higher layers:

- HTTP/1.1 uses the `Host` header so the server can select a virtual host.
- HTTP/2 uses the corresponding authority mechanism.
- HTTPS also uses the hostname during server certificate verification; SNI can influence which certificate the server presents.

Connecting successfully to an IP **does not** prove that a request carrying the intended hostname will hit the right virtual host or pass TLS certificate checks.

### Be Careful with Bind Addresses

- `127.0.0.1`: IPv4 loopback, serving local machine connections only.
- `::1`: IPv6 loopback.
- `0.0.0.0`: wildcard address to **bind all IPv4 interfaces**, not a target hostname for a client to use as a service URL.
- A specific NIC IP address: listens only on that corresponding interface depending on configuration.

In this exercise, the server binds `127.0.0.1` to avoid accidentally exposing an HTTP port to external networks.

## 4. Lab Scenario: One Server, Four Response Behaviors

We will run a local HTTP server using `com.sun.net.httpserver.HttpServer` from module `jdk.httpserver` and a client using `java.net.http.HttpClient`. The simple server API is built into the JDK and fits testing without external frameworks.

The lab provides four endpoints:

| Endpoint | HTTP Status | Body | Goal |
| --- | ---: | --- | --- |
| `/health` | `200` | Valid UTF-8 JSON with Vietnamese text | Success path. |
| `/not-found` | `404` | Valid UTF-8 JSON | TCP and HTTP still work even when the resource is missing. |
| `/unready` | `503` | Valid UTF-8 JSON | Server responds, but the application is not ready. |
| `/bad-utf8` | `200` | Truncated bytes `E2 82` | HTTP succeeds, yet the content violates UTF-8. |

The purpose of the last endpoint is to demonstrate a cross-component failure: **good status, corrupted body**. If a client checks only the status or replaces invalid bytes with ``, it can miss real data corruption.

### Why Use Port 0?

In `new InetSocketAddress(bindAddress, 0)`, port `0` asks the OS to allocate an available port. After creating the server, retrieve the actual port via `server.getAddress().getPort()`. This makes the lab easy to re-run without trying to claim port `8080`, which might already be in use.

Never hard-code the port in the HTTP client step; pass the port the server is actually listening on.

## 5. Complete Java Program

Create `HttpPathLab.java`. The program runs on JDK 18 or newer; it only accesses loopback and requires no Internet connection.

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CoderResult;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HexFormat;
import java.util.Locale;

public final class HttpPathLab {
    private static final String EXPECTED_BODY =
            "{\"ok\":true,\"message\":\"Xin chào\"}";

    private HttpPathLab() {
    }

    public static void main(String[] args) throws Exception {
        // Bind IPv4 loopback explicitly.
        InetAddress bind = InetAddress.getByName("127.0.0.1");
        HttpServer server = HttpServer.create(
                new InetSocketAddress(bind, 0), 0);

        server.createContext("/health", exchange ->
                respond(exchange, 200,
                        EXPECTED_BODY.getBytes(StandardCharsets.UTF_8)));

        server.createContext("/not-found", exchange ->
                respond(exchange, 404,
                        "{\"error\":\"not_found\"}"
                                .getBytes(StandardCharsets.UTF_8)));

        server.createContext("/unready", exchange ->
                respond(exchange, 503,
                        "{\"error\":\"not_ready\"}"
                                .getBytes(StandardCharsets.UTF_8)));

        server.createContext("/bad-utf8", exchange ->
                respond(exchange, 200,
                        new byte[] { (byte) 0xE2, (byte) 0x82 }));

        server.start();

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .version(HttpClient.Version.HTTP_1_1)
                .build();

        try {
            int port = server.getAddress().getPort();
            String base = "http://127.0.0.1:" + port;

            // Inspect hostname resolution separately; never assume localhost is IPv4-only.
            System.out.println("Resolution of localhost:");
            try {
                for (InetAddress address :
                        InetAddress.getAllByName("localhost")) {
                    System.out.println("  " + address.getHostAddress());
                }
            } catch (UnknownHostException ex) {
                System.out.println("  localhost resolution failed; "
                        + "IP-literal tests still run: " + ex.getMessage());
            }

            diagnose(client, URI.create(base + "/health"),
                    200, true, EXPECTED_BODY);
            diagnose(client, URI.create(base + "/not-found"),
                    404, true, null);
            diagnose(client, URI.create(base + "/unready"),
                    503, true, null);
            diagnose(client, URI.create(base + "/bad-utf8"),
                    200, false, null);
        } finally {
            server.stop(0);
        }
    }

    private static void diagnose(
            HttpClient client,
            URI uri,
            int expectedStatus,
            boolean expectedValidUtf8,
            String expectedBody) throws Exception {

        System.out.println();
        System.out.println("=== " + uri + " ===");

        // Step 1: inspect the URI; do not parse URLs with split(":").
        String scheme = uri.getScheme();
        String host = uri.getHost();
        int port = uri.getPort() != -1 ? uri.getPort()
                : "https".equalsIgnoreCase(scheme) ? 443 : 80;

        if (!"http".equalsIgnoreCase(scheme)
                && !"https".equalsIgnoreCase(scheme)) {
            throw new IllegalArgumentException("Unsupported scheme: " + scheme);
        }
        if (host == null || host.isBlank()) {
            throw new IllegalArgumentException("Missing URI host: " + uri);
        }

        System.out.printf(
                "URI: scheme=%s, host=%s, port=%d, path=%s%n",
                scheme, host, port, uri.getRawPath());

        // Step 2: check addresses returned by the resolver.
        InetAddress[] candidates = InetAddress.getAllByName(host);
        for (InetAddress address : candidates) {
            System.out.println("Address candidate: "
                    + address.getHostAddress());
        }

        // Step 3: probe TCP directly against each IP.
        // This probe is independent of the connection HttpClient chooses.
        boolean tcpReachable = false;
        for (InetAddress address : candidates) {
            try (Socket socket = new Socket()) {
                socket.connect(
                        new InetSocketAddress(address, port),
                        1500);
                System.out.println("TCP probe connected to "
                        + socket.getRemoteSocketAddress());
                tcpReachable = true;
            } catch (IOException ex) {
                System.out.println("TCP probe failed for "
                        + address.getHostAddress() + ":" + port
                        + " (" + ex.getClass().getSimpleName() + ")");
            }
        }
        if (!tcpReachable) {
            throw new IOException(
                    "No candidate accepted a direct TCP connection");
        }

        // Step 4: send HTTP request without following redirects automatically.
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        String contentType = response.headers()
                .firstValue("Content-Type").orElse("<missing>");
        byte[] bytes = response.body();

        System.out.println("HTTP version: " + response.version());
        System.out.println("HTTP status: " + status);
        System.out.println("Content-Type: " + contentType);
        System.out.println("Body bytes: " + bytes.length);
        System.out.println("Body prefix (hex): "
                + HexFormat.of().formatHex(
                        bytes, 0, Math.min(bytes.length, 24)));

        if (!contentType.toLowerCase(Locale.ROOT)
                .contains("charset=utf-8")) {
            System.out.println(
                    "WARNING: response does not explicitly declare UTF-8");
        }

        // Step 5: decode strictly and preserve invalid-byte evidence.
        boolean validUtf8;
        String decoded = null;

        try {
            decoded = decodeUtf8Strict(bytes);
            validUtf8 = true;
            System.out.println("Decoded UTF-8: " + decoded);
        } catch (CharacterCodingException ex) {
            validUtf8 = false;
            System.out.println("Invalid UTF-8: "
                    + ex.getClass().getSimpleName());
        }

        // Step 6: verify the lab contract, not just the status code.
        if (status != expectedStatus) {
            throw new AssertionError("Unexpected HTTP status: " + status);
        }
        if (validUtf8 != expectedValidUtf8) {
            throw new AssertionError("Unexpected UTF-8 validity");
        }
        if (expectedBody != null && !expectedBody.equals(decoded)) {
            throw new AssertionError("Unexpected application body");
        }

        System.out.println("Expected lab result verified");
    }

    private static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {

        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        ByteBuffer input = ByteBuffer.wrap(bytes);
        CharBuffer output = CharBuffer.allocate(Math.max(1, bytes.length));

        CoderResult result = decoder.decode(input, output, true);
        if (result.isError()) {
            System.out.printf(
                    "UTF-8 error at byte offset %d, length %d%n",
                    input.position(), result.length());
            result.throwException();
        }
        if (result.isOverflow()) {
            throw new AssertionError("Unexpected UTF-8 output overflow");
        }

        result = decoder.flush(output);
        if (result.isError()) {
            result.throwException();
        }
        if (result.isOverflow()) {
            throw new AssertionError("Unexpected decoder flush overflow");
        }

        output.flip();
        return output.toString();
    }

    private static void respond(
            HttpExchange exchange, int status, byte[] bytes)
            throws IOException {

        try {
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json; charset=utf-8");
            exchange.sendResponseHeaders(status, bytes.length);

            try (OutputStream body = exchange.getResponseBody()) {
                body.write(bytes);
            }
        } finally {
            exchange.close();
        }
    }
}
~~~

### Compiling and Running

From the directory containing `HttpPathLab.java`:

~~~sh
javac --add-modules jdk.httpserver,java.net.http HttpPathLab.java
java --add-modules jdk.httpserver,java.net.http HttpPathLab
~~~

`jdk.httpserver` provides `HttpServer`, and `java.net.http` provides `HttpClient`. Specifying the modules in the commands lets learners see exactly which modules own these APIs.

The server is created, binds a port, serves the test requests, and stops inside `finally`. No hosts file edits, public DNS configuration, or external network permissions are needed.

### Notes on the Sample Code

- Each response sends a body with a known byte count; `sendResponseHeaders(status, bytes.length)` takes **the number of bytes**, not Java character length.
- The client captures `byte[]` before decoding, so transport or encoding errors can be separated from altered content.
- The example buffers `String`, `CharBuffer`, and `byte[]` in memory, which is suitable only for small/medium responses. Use streaming for large responses.
- The code checks `/health` body accuracy via string equality; real applications should validate JSON structure with an appropriate parser and schema.
- `HttpClient` can reuse connections; do not assume the TCP probe shares the same connection used by the HTTP client.
- Checking `contains("charset=utf-8")` is tailored to the lab's fixed header. Real applications must parse `Content-Type` parameters syntactically (including quotes and whitespace) and apply the media type's charset rules.
- If the machine's resolver cannot resolve `localhost`, the lab logs a warning and continues using the IP literal `127.0.0.1`. If the environment enforces an HTTP proxy, verify loopback bypass rules before blaming the server for request failures.

## 6. Reading the Results Step by Step

A successful run outputs the following sections; `localhost` addresses and the OS-assigned port vary across machines:

~~~text
Resolution of localhost:
  127.0.0.1
  ...

=== http://127.0.0.1:<port>/health ===
URI: scheme=http, host=127.0.0.1, port=<port>, path=/health
Address candidate: 127.0.0.1
TCP probe connected to /127.0.0.1:<port>
HTTP version: HTTP_1_1
HTTP status: 200
Content-Type: application/json; charset=utf-8
Body bytes: ...
Body prefix (hex): ...
Decoded UTF-8: {"ok":true,"message":"Xin chào"}
Expected lab result verified
~~~

`Resolution of localhost` may include `::1` before or after `127.0.0.1`. That is not an error. In the lab, URLs use the IP literal `127.0.0.1` to avoid depending on whether `localhost` prefers IPv4 or IPv6.

Interpretation of the remaining three endpoints:

| Endpoint | Correct Conclusion |
| --- | --- |
| `/not-found` → `404` with valid UTF-8 | DNS/TCP/HTTP succeeded, but the requested resource does not exist. |
| `/unready` → `503` with valid UTF-8 | Server can return HTTP, but the application layer is not ready. |
| `/bad-utf8` → `200` and `MalformedInputException` | HTTP status does not guarantee a valid body; the bug lies in encoding/content. |

Notice that `200` on `/bad-utf8` is still a successful HTTP status. The program actively concludes it **failed the content contract** because the bytes `E2 82` were incomplete when the body ended.

## 7. Checking Real Hostnames and Address Lists

For a real service, the first step is parsing the URI and listing current addresses:

~~~java
URI uri = URI.create("https://service.example.com/health");

String host = uri.getHost();
int port = uri.getPort() == -1 ? 443 : uri.getPort();

InetAddress[] addresses = InetAddress.getAllByName(host);
for (InetAddress address : addresses) {
    System.out.println(address.getHostAddress());
}
~~~

For a hostname, `InetAddress.getAllByName` uses the JVM's active resolver. Results may be influenced by:

- IPv4/IPv6 records and the order returned by the resolver.
- The machine's hosts file and DNS settings.
- `InetAddress` resolution caching.
- Custom resolver providers via `InetAddressResolverProvider` if configured by the application.
- OS and network infrastructure configuration where the program runs.

Do not conclude "DNS is right" merely because the IP list is non-empty. Compare it against the expected address/infrastructure; a **syntactically valid** DNS record can still point to the wrong server.

### Resolution Results Can Be Cached

`InetAddress` caches both successful and failed resolutions. Security properties such as `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl` affect cache lifetimes depending on the JVM and configuration.

If a DNS record changed recently yet the Java process still sees the old result, check caching and the actual environment. Never assume every call to `getAllByName` queries network DNS.

### URI Hostname and Reverse Lookup Are Separate Things

`InetAddress.getHostName()` or `getCanonicalHostName()` cannot replace verifying target IPs. Reverse lookups may fail or return a name different from the original hostname. For request verification, prefer recording **the URI hostname** and **the IP candidates** supplied by the resolver; reverse DNS is only supplementary info.

## 8. A TCP Probe Narrows Down Failures, but Does Not Replace HTTP

TCP connectivity probe code:

~~~java
InetAddress target = InetAddress.getByName("127.0.0.1");

try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress(target, 8080), 1500);
    System.out.println(socket.getRemoteSocketAddress());
}
~~~

Success means **the probe's direct TCP connection** to that IP and port was established. It does not prove:

- The HTTP server reads and processes requests properly.
- The HTTP server selects the right virtual host.
- The TLS handshake and certificate are valid for HTTPS.
- `HttpClient` used the same IP that the probe used.
- Response content has the expected status, encoding, or schema.

### Why Can a TCP Probe Differ from `HttpClient`'s Connection?

`HttpClient` may have:

- A proxy selector or configured proxy.
- Different IP selection, retry, or reconnect logic than the probe.
- An existing pooled connection from a previous request.
- TLS handshake, SNI, and certificate verification for HTTPS.
- Redirects if the client is configured to follow them.

The `Socket` probe in this lesson creates a **direct connection** to the chosen IP address. It is an auxiliary observation; do not label `socket.getRemoteSocketAddress()` as "the remote address of the `HttpClient` request" without evidence linking the two connections.

When you need the actual peer address of a request, use server-side logs, network logging, client/transport tracing, or appropriate connection inspection tools. The standard `HttpResponse` API does not guarantee a simple property exposing the underlying socket peer across all implementations.

## 9. Checking HTTP Status, Headers, and Body as Three Distinct Contracts

After `HttpClient.send(...)` succeeds, the application has:

~~~java
int status = response.statusCode();
String contentType = response.headers()
        .firstValue("Content-Type").orElse("<missing>");
byte[] body = response.body();
~~~

All three must be checked:

### 9.1. Status

- `200`: request succeeded according to endpoint semantics, yet **does not** prove the body is valid.
- `301`, `302`, `307`, `308`: redirects; inspect `Location` and client redirect policy.
- `400`: invalid request per server contract.
- `401`: valid authentication required.
- `403`: server refused authorization/access.
- `404`: no matching resource at this URL.
- `429`: rate limiting.
- `500`: server encountered a processing error.
- `502` or `504`: gateway/proxy failed communicating with upstream.
- `503`: service unavailable, overloaded, or under maintenance.

Not every `5xx` proves DNS or the client is wrong. Conversely, receiving `404` means an HTTP server did respond, though you may still be hitting the wrong hostname, virtual host, or path.

### 9.2. Headers

For UTF-8 JSON, typical headers look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 33
~~~

This is an **example header block** for the body `{"ok":true,"message":"Xin chào"}` with 33 UTF-8 bytes; do not treat `Content-Length: 33` as a fixed byte count for every response. Always verify against actual byte length, since multi-byte characters make `String.length()` differ from byte length.

Questions to ask:

- Does `Content-Type` match the expected media type?
- If the header declares a `charset`, does it match the contract?
- Is `Content-Encoding: gzip` or another compression present? If so, decompress per HTTP semantics before decoding characters.
- Is there a `Location` header due to a redirect?
- Are there proxy, cache, or gateway headers showing the request traversed an intermediary?
- If `Content-Length` is absent, the body may be framed via chunked transfer encoding; **its absence is not automatically an error**.

### 9.3. Body Bytes

When encoding needs verification, capture bytes first:

~~~java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

byte[] bytes = response.body();
System.out.println(HexFormat.of().formatHex(
        bytes, 0, Math.min(bytes.length, 24)));
~~~

Advantages:

- Lets you log a bounded hex prefix for diagnosis.
- Lets you detect truncated or invalid UTF-8 bytes.
- Prevents silent replacement of invalid bytes with `U+FFFD` via lenient decoding.
- Distinguishes transport/content-length truncation from JSON parser failures.

`BodyHandlers.ofString()` is convenient for normal cases, but it is not the right first tool for verifying byte-level integrity. For diagnostics, `ofByteArray()` plus a `REPORT` decoder preserves the evidence.

## 10. Verifying UTF-8 Does Not Mean Verifying JSON

For JSON responses, checks can be separated into layers:

| Check | Example | Bugs Detected |
| --- | --- | --- |
| Byte length / body presence | `response.body().length` | Empty or truncated body relative to contract. |
| Strict UTF-8 decode | `CharsetDecoder.onMalformedInput(REPORT)` | Invalid byte sequences. |
| JSON parse | Appropriate JSON parser | Braces, commas, malformed strings/numbers. |
| Schema validation | `ok` must be boolean, `message` must be string | Valid JSON with wrong structure. |
| Business validation | `ok=true` and expected message | Valid structure with wrong data. |

In the lab, `/health` is verified by comparing against the exact JSON string produced by the server itself. For real APIs, never compare raw JSON strings to infer semantic equivalence: property order, whitespace, and escaping can differ while representing the same data.

Dedicated JSON libraries handle parsing and schema validation; Java SE does not ship a general-purpose JSON parser comparable to dedicated libraries. Never treat `String.contains("ok")` as a reliable JSON contract check.

### Default Charset Does Not Dictate HTTP Encoding

JEP 400 makes UTF-8 the default charset for many Java SE APIs starting in JDK 18, yet that **does not** mean every HTTP endpoint on the Internet sends UTF-8. The HTTP contract is governed by the server, media type, and headers.

If an application requires UTF-8, specify it in the protocol and use `StandardCharsets.UTF_8`. If a server sends headers declaring another charset, do not label it "valid UTF-8" before inspecting the data and contract; it may be a content negotiation or server configuration bug.

## 11. Timeouts, Proxies, Redirects, and TLS: Additional Diagnostic Variables

### Connect Timeout vs. Request Timeout

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://service.example.com/health"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
~~~

- `connectTimeout` applies to **establishing a new connection**; if a pooled connection is reused, this timeout does not apply in the same way.
- `HttpRequest.timeout` bounds total request completion time under the HTTP client contract.
- `HttpConnectTimeoutException` indicates connection setup did not finish within the limit.
- `HttpTimeoutException` indicates the request did not finish in time; it does not prove DNS failed.
- `ConnectException`, `UnknownHostException`, and nested causes must be read in context.

Never lump every "slow wait" together as a DNS timeout. Record the failing phase and all relevant exceptions/causes.

### Proxies Can Alter the Network Path

If an HTTP client uses a proxy, it may open a TCP connection to **the proxy** rather than directly to the target hostname's IP. The client machine's resolver and the proxy's resolver can differ. Therefore, `InetAddress.getAllByName(host)` on the client only evidences **that machine's** resolution, not what IP the proxy uses.

When comparing results with `curl` or a browser, record proxy settings, VPNs, DNS, and container namespaces. Two tools taking different network paths can produce different results without contradiction.

### HTTPS Requires Separate Verification

For HTTPS:

1. The URI provides a hostname and target port.
2. The client may resolve the name and open a TCP connection.
3. The TLS handshake executes, including hostname-based certificate verification.
4. Only then does the application-layer HTTP request/response occur.

If you encounter `SSLHandshakeException`, never fix it by disabling hostname verification or trusting all certificates. Inspect the URL hostname, certificate SANs, trust store, validity dates, certificate chain, and the actual TLS endpoint reached.

A successful TCP connection to `443` is **not** proof that HTTPS succeeded.

## 12. JDK 18 Simple Web Server: A Minimal Option for Verifying HTTP Files

JDK 18 introduced `jwebserver` (JEP 408) to launch a static HTTP file server for testing. When you do not need dynamic endpoints returning `503` or corrupted bytes, you can use it to verify hostname, bind address, port, and static file content.

Example on a Linux/macOS terminal:

~~~sh
mkdir -p webroot
printf 'Xin chào Java 18!\n' > webroot/hello.txt
jwebserver -b 127.0.0.1 -p 8000 -d webroot
~~~

In another terminal:

~~~sh
curl -i http://127.0.0.1:8000/hello.txt
curl -v http://127.0.0.1:8000/missing.txt
~~~

On Windows PowerShell, create the directory/file with the corresponding commands and invoke `curl.exe` to avoid hitting PowerShell's alias in some versions.

Notes:

- `jwebserver` serves static content within the tool's capabilities; it does not replace a full HTTP application.
- Supports GET/HEAD for testing; do not use it to infer dynamic API semantics.
- Binds loopback by default; change the bind address only when genuinely necessary and after reviewing network access permissions.
- To reproduce `503` responses or invalid body bytes in a controlled manner, use `HttpServer` as shown in the lab program.

## 13. Workflow for Diagnosing a Real Failure

Suppose an application reports:

~~~text
Cannot fetch health information from https://service.example.com/health
~~~

Instead of randomly changing URLs or configurations, proceed in order:

1. **Capture input state:** hostname, scheme, port, path, runtime environment, JDK, timestamp, and proxy settings. Never log tokens or passwords.
2. **Check the URI:** was `http` mistyped as `https`, is a port missing, is the path wrong, or is there an unexpected redirect?
3. **Check the resolver:** which IPv4/IPv6 addresses does `InetAddress.getAllByName(host)` return? Do they belong to the expected infrastructure?
4. **Probe TCP directly when appropriate:** try each IP/port and record which address the probe actually reached. Do not equate this with a proxied path.
5. **Check TLS:** for HTTPS, record exact handshake/certificate errors without disabling validation.
6. **Check HTTP:** send a GET with an explicit timeout, temporarily without auto-redirects, and log status, `Content-Type`, and `Location` if present.
7. **Check body bytes:** byte length, bounded hex prefix, and `Content-Encoding`. Never print full bodies containing private information.
8. **Decode with the right charset:** for UTF-8 APIs, use a strict decoder; on failure, report the byte offset and error byte count.
9. **Check data:** parse JSON and validate schema/business values; do not treat `200` as sufficient.
10. **Isolate the component:** client resolver, network, proxy/LB, server, content encoder, or application logic. Support your hypothesis with evidence before changing settings.
11. **Re-run after fixing:** verify status, body, and business conditions; correlate with server logs or correlation IDs where available.

## 14. Cross-Component Fault Isolation Table

| Symptom | Suspected Layer | Evidence to Gather | Next Action |
| --- | --- | --- | --- |
| `uri.getHost() == null` | URI syntax | URI/scheme/authority | Fix URI syntax before network diagnosis. |
| `UnknownHostException` | Resolver/hostname | Hostname, DNS/hosts config, resolver context | Check name, records, cache, and internal network. |
| Have IP, but TCP `Connection refused` | TCP/port/service bind | Specific IP:port, listening process | Check port, bind address, and service readiness. |
| TCP timeout | Route/firewall/filter/service | IP, port, timeout, network path | Inspect network path; do not jump to DNS conclusions. |
| TCP probe succeeds, HTTP client fails | HTTP client/proxy/TLS/different route | Proxy, TLS errors, request URI, HTTP logs | Compare actual paths; do not assume identical connections. |
| HTTPS throws `SSLHandshakeException` | TLS/trust/hostname | Certificate chain, SAN, trust store | Fix certificate/trust config; never disable validation. |
| HTTP `301/302/307/308` | Redirect | `Location` and follow policy | Check final endpoint, scheme, and target host. |
| HTTP `401/403` | Authentication/authorization | Status, auth scope, policy | Check permissions without logging secrets. |
| HTTP `404` | Route/virtual host/path | URL, `Host`/authority, server routing | Verify exact endpoint; TCP is not the primary issue. |
| HTTP `502/504` | Gateway/upstream | Gateway trace, upstream address/status | Diagnose gateway-to-backend connectivity. |
| HTTP `503` | Service readiness/capacity | Server logs/health checks | Check application health and downstream dependencies. |
| HTTP `200` with invalid UTF-8 bytes | Content encoding/generation | Body hex, strict decoder byte offset | Fix encoder or byte chunking/concatenation. |
| HTTP `200`, valid UTF-8, invalid JSON | Serialization/content schema | JSON parser errors, schema | Fix payload generation or client/server contract. |
| Works on some machines, fails on others | DNS cache/IPv4-IPv6/proxy/load balancer | IP candidates and route per machine | Compare environments before editing application code. |

## 15. Verification in CI and Deployment Environments

A thorough cross-component test does more than hit an endpoint and assert `statusCode() == 200`. It checks the core invariants:

~~~text
[ ] URI has expected scheme/host/path/port
[ ] Service binds and client connects using matching address family
[ ] TCP reaches expected address/port
[ ] Status falls within contract-allowed set
[ ] Content-Type/Content-Encoding headers are valid
[ ] Response bytes are not truncated, misframed, or misencoded
[ ] Body decodes cleanly under the specified charset
[ ] Parsed content/schema/business values are valid
[ ] 404/503/malformed-byte errors are caught at the right layer
[ ] No tokens, cookies, or secret payloads leak into diagnostic logs
~~~

With the `HttpPathLab` lab, four endpoints verify three distinct situations: HTTP success, HTTP application error, and HTTP success with an encoding error.

In CI:

- Use loopback and dynamic ports to prevent collisions between test jobs.
- Set timeouts for both connections and requests.
- Always stop the server and close resources when tests finish.
- Distinguish local network tests from integration tests traversing real DNS/proxies/load balancers.
- Record the JDK version under test, since resolvers, network policies, and HTTP implementations may be configured differently.
- Never hard-code production service IPs in unit tests; deployed environments can change addresses.

## 16. Security and Boundaries of Diagnostic Tools

An automated tool accepting user-supplied URLs can be abused to send requests to internal networks (*server-side request forgery*, SSRF). If you deploy a hostname/HTTP checker as a service, restrict URL origins, allowed hostnames/IPs, redirects, proxies, and egress policies.

In the lab, we fix `127.0.0.1`, run an in-process test server, and send nothing externally. When moving to real environments:

- Probe only endpoints you are authorized to test.
- Never open a listener on `0.0.0.0` just for quick testing.
- Never log `Authorization` headers, cookies, token-bearing query strings, or full sensitive payloads.
- Print only a bounded hex prefix sufficient for diagnosis, paired with masking and proper retention policies.
- Never disable TLS verification "just to make the request work".
- Never treat a successful TCP port connection as verification of server identity.

## 17. Practice Exercises

### Exercise 1: Parse Hostname and Port Accurately

Given these URIs:

~~~text
http://localhost:8000/index.html
https://service.example.com/health
http://127.0.0.1:9000/api/status
~~~

Determine `scheme`, `host`, actual `port`, and `path`. For URIs without an explicit port, apply the proper HTTP/HTTPS defaults. Use `URI`, never `String.split(":")`, because IPv6 literals and schemes contain colons.

### Exercise 2: Distinguish `localhost` from Loopback IP

Run `InetAddress.getAllByName("localhost")` and record the returned IPv4/IPv6 addresses. Keep the server bound to `127.0.0.1` and try changing the request to hostname `localhost`. If IPv4 and IPv6 behavior differs, explain the impact of address family and bind address.

### Exercise 3: Wrong Port

Start the lab, record the allocated dynamic port, and send a request to another port where you know no service is running. Record the exact exception. Never assume an arbitrary port is always closed: another process on the system might be listening on it.

### Exercise 4: Status vs. Encoding

Run all four endpoints and create a three-column table: HTTP status, whether body bytes are valid UTF-8, and whether business content is valid. Explain why `/bad-utf8` returns `200` yet is still a data failure.

### Exercise 5: Wrong Header with Valid Bytes

Modify `/health` to return `text/plain` while keeping the body as UTF-8 JSON. Add a `Content-Type` check on the client. Conclude that HTTP can succeed while violating the media-type contract.

### Exercise 6: Simulate Invalid JSON

Return a valid UTF-8 body such as `{"ok": tru}`. Keep status `200` and `Content-Type: application/json`. Use a project JSON parser to detect the syntax error. Clearly distinguish UTF-8 errors from JSON parsing errors.

### Exercise 7: Try `jwebserver`

Create `hello.txt` containing Vietnamese text in a static directory and run `jwebserver` on loopback. Use `curl -i` to inspect status, headers, and body, then request a missing path. Compare the static file server's capabilities with the `HttpServer` lab returning dynamic statuses.

### Exercise 8: Diagnose HTTPS

In an authorized test environment, call one HTTPS endpoint with a valid certificate and one team-controlled endpoint with a broken certificate. Record the TLS handshake cause; do not disable hostname/certificate verification. Explain why TCP success does not imply HTTPS success.

### Exercise 9: Write an Incident Report

Produce a brief report containing: URI, timestamp, JVM environment, hostname, IP candidates, TCP probe result, HTTP status, `Content-Type`, body length, UTF-8 validity, and failing-layer conclusion. Distinguish **measured facts** from hypotheses requiring further verification.

## 18. Takeaways

- **Start from the URI:** hostname, IP address, port, and path are distinct components.
- **DNS success does not guarantee TCP success.** `InetAddress.getAllByName` yields IP candidates, not connection outcomes.
- **TCP success does not guarantee HTTP success.** Bind address, proxies, virtual hosts, TLS, and routing can still differ.
- **A TCP probe is not guaranteed to share `HttpClient`'s peer.** Both operations may take different network paths.
- **HTTP status does not guarantee valid content.** `200` can still deliver invalid UTF-8 bytes, invalid JSON, or wrong business values.
- **Preserve raw bytes when diagnosing encoding.** Use `BodyHandlers.ofByteArray()` and `CharsetDecoder` with `REPORT`.
- **UTF-8 by default in JDK 18 does not replace the HTTP contract.** Payload charset must be determined explicitly by API/media type.
- **JDK 18 includes `jwebserver` for static file testing.** For dynamic endpoints and intentional error injection, `HttpServer` is more suitable.
- **Measure layer by layer and record evidence.** Conclude which component is at fault only after separating resolver, TCP, TLS, HTTP, and content/application layers.

## Official References

- [Oracle Java SE 27 — InetAddress: Host Name Resolution, getAllByName, and Caching](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html).
- [Oracle Java SE 27 — Socket.connect and InetSocketAddress](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/Socket.html).
- [Oracle Java SE 27 — HttpClient and Connection Timeouts](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Oracle Java SE 27 — HttpResponse.BodyHandlers.ofByteArray](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [Oracle Java SE 27 — HttpRequest and Timeouts](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.html).
- [Oracle Java SE 27 — HttpServer API (module jdk.httpserver)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html).
- [Oracle Java SE 27 — CharsetDecoder and CodingErrorAction.REPORT](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [OpenJDK — JEP 408: Simple Web Server](https://openjdk.org/jeps/408).
- [Oracle Java SE 18 — jwebserver Command](https://docs.oracle.com/en/java/javase/18/docs/specs/man/jwebserver.html).
