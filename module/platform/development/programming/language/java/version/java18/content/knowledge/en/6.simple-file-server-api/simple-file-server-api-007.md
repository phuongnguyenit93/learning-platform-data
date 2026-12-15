# `OutputLevel.NONE`, `INFO`, and `VERBOSE`: Balancing Observability with Data Logged

> **Chapter:** SimpleFileServer API  
> **Learning module:** `JAVA_VERSION_JAVA18` — `SimpleFileServer` was added in Java 18 and remains in modern JDKs.  
> **Goal:** Choose the right logging level, distinguish the built-in logging of `createFileServer` from `createOutputFilter`, understand what is logged at `INFO`/`VERBOSE`, and avoid exposing sensitive information in logs.

## 1. What is SimpleFileServer logging used for?

`SimpleFileServer` is a minimal HTTP file server designed for **testing, development, and debugging**. During testing, logs help answer questions such as:

- Which client just sent a request to the server?
- Which path did the client request, and with which HTTP method?
- Which status code did the server return?
- When verbose output is enabled, which request/response headers and actual file were served?

Java 18 provides the `SimpleFileServer.OutputLevel` enum with three values:

```java
SimpleFileServer.OutputLevel.NONE
SimpleFileServer.OutputLevel.INFO
SimpleFileServer.OutputLevel.VERBOSE
```

These are **output selection levels**, not a general-purpose logging framework like SLF4J or JUL. `SimpleFileServer` does not provide built-in rolling file configuration, retention, structured JSON, header-name redaction, or arbitrary log-level filtering. If an application requires those operational features, you must build an appropriate logging mechanism yourself.

## 2. The three levels: `NONE`, `INFO`, `VERBOSE`

### 2.1. `OutputLevel.NONE`: no logging

`NONE` instructs the file server not to print HTTP exchange logs:

```java
HttpServer server = SimpleFileServer.createFileServer(
        address, root, SimpleFileServer.OutputLevel.NONE);
server.start();
```

This is the right choice when tests do not need to observe every request or when you want to keep terminal output clean. It **does not turn off the HTTP server**, does not block requests, and does not alter response status or body. The server still serves content normally.

With the `createOutputFilter(...)` factory, there is one difference: `OutputLevel.NONE` is **invalid**. If you do not want logging, **do not attach an output filter**. Passing `NONE` to `createOutputFilter` throws `IllegalArgumentException`.

### 2.2. `OutputLevel.INFO`: basic request information

`INFO` writes a log line in a format based on the **Common Logfile Format (CLF)**. The log line has these fields:

```text
remotehost rfc931 authuser [date] "request" status bytes
```

Illustrative example from the Javadoc:

```text
127.0.0.1 - - [22/Jun/2000:13:55:36 -0700] "GET /example.txt HTTP/1.1" 200 -
```

Meaning:

| Field | Meaning |
| --- | --- |
| `remotehost` | Client address observed by the server. |
| `rfc931` | Identifier field per CLF. |
| `authuser` | Authenticated username per CLF format. |
| `[date]` | Timestamp when the request was processed. |
| `"request"` | Request line, including method, request target, and HTTP version. |
| `status` | HTTP status code returned by the server. |
| `bytes` | Response byte count field per CLF. |

**Note from the Javadoc implementation note:** the current JDK implementation does not collect the `rfc931`, `authuser`, and `bytes` fields; they are always represented by a hyphen (`-`). Therefore, do not use the `bytes` field in this log to measure response size or compute traffic.

`INFO` is suitable for observing requests and statuses during development. However, the request line can contain a query string; if an application places tokens, emails, identifiers, or personal data in the URL, that information can appear in the log even without `VERBOSE` enabled.

### 2.3. `OutputLevel.VERBOSE`: adds headers and resource path

`VERBOSE` includes the `INFO` information and also logs:

- Request headers.
- Response headers.
- The absolute path of the served resource.

For example, when a client sends:

```http
GET /report.csv HTTP/1.1
Host: 127.0.0.1:8080
Authorization: Bearer example-token
Cookie: session=example-session
```

The `VERBOSE` level can cause headers like `Authorization` or `Cookie` to appear in the log. On the response side, headers like `Set-Cookie` or custom headers containing tokens can also be logged. The absolute path can reveal the directory structure of the machine running the server.

Therefore, **do not enable `VERBOSE` by default on real data**. Enable it only when diagnosing issues, for a short duration, and with non-sensitive test data. If detailed logging is necessary in an environment with private information, intentional redaction is required; the built-in output filter does not offer configuration for masking headers.

### 2.4. Comparison table

| Level | Primary content | Output destination of `createFileServer` | Suitable when no logs are wanted? |
| --- | --- | --- | --- |
| `NONE` | No logs | Does not print to `System.out` | Yes |
| `INFO` | CLF: remote host, timestamp, request line, status; some fields are always `-` | `System.out` | No |
| `VERBOSE` | INFO + request/response headers + absolute path of resource | `System.out` | No |

The more detailed the level, the larger the volume of logged data and the higher the risk of information exposure. Do not treat `VERBOSE` as "better" in all cases.

## 3. Built-in logging in `createFileServer(...)`

Factory:

```java
HttpServer createFileServer(
        InetSocketAddress addr,
        Path rootDirectory,
        SimpleFileServer.OutputLevel outputLevel)
```

When using this factory, the log level is chosen directly in the third parameter. If `INFO` or `VERBOSE` is chosen, information is written to **`System.out`**. If `NONE` is chosen, the server does not print HTTP exchange logs.

Example:

```java
Path root = Path.of("public").toAbsolutePath().normalize();
InetSocketAddress address = new InetSocketAddress(
        InetAddress.getLoopbackAddress(), 0);

HttpServer server = SimpleFileServer.createFileServer(
        address, root, SimpleFileServer.OutputLevel.INFO);

int port = server.getAddress().getPort();
server.start();
System.out.println("File server port: " + port);
```

In the example, request logs are written by the file server to stdout. The final `System.out.println` also writes to stdout, but that is a message printed by the application itself, not a `SimpleFileServer` log line.

To control verbosity, simply change the enum value:

```java
SimpleFileServer.OutputLevel.NONE
SimpleFileServer.OutputLevel.INFO
SimpleFileServer.OutputLevel.VERBOSE
```

There is no need to create an extra `Filter` if you only use `createFileServer`'s built-in logging. Avoid attaching an output filter with the same purpose to the same context unless you want each exchange logged twice.

## 4. Using `createOutputFilter(...)` to choose the log destination

When the application already has an `HttpServer` and wants to choose where logs are written, use the factory:

```java
Filter createOutputFilter(
        OutputStream out,
        SimpleFileServer.OutputLevel outputLevel)
```

The created filter is a **post-processing filter**: it logs information about exchanges that have passed through the context's handler/filter chain. Logs are written to the passed `OutputStream` using **UTF-8**. The factory accepts `INFO` and `VERBOSE`; passing `NONE` throws `IllegalArgumentException`. If no logging is desired, do not attach the filter.

### 4.1. Logging to `System.out`

```java
Path root = Path.of("public").toAbsolutePath().normalize();
InetSocketAddress address = new InetSocketAddress(
        InetAddress.getLoopbackAddress(), 0);

HttpServer server = HttpServer.create(address, 0);
HttpContext files = server.createContext(
        "/files", SimpleFileServer.createFileHandler(root));

Filter output = SimpleFileServer.createOutputFilter(
        System.out, SimpleFileServer.OutputLevel.INFO);
files.getFilters().add(output);

server.start();
```

Use this pattern when creating a server manually, attaching the file handler to a custom context, and choosing filters. Logging applies only to the `/files` context because the filter was added to `files.getFilters()`; it does not automatically apply to every context on the server.

### 4.2. Logging to a UTF-8 file

The following example creates a separate log file in append mode and places it **outside the root directory being served**:

```java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class FileServerWithLogFile {
    public static void main(String[] args) throws IOException {
        Path root = Path.of("public").toAbsolutePath().normalize();
        if (!Files.isDirectory(root) || !Files.isReadable(root)) {
            throw new IllegalArgumentException("Invalid public directory: " + root);
        }

        Path logPath = Path.of("logs", "simple-file-server.log")
                .toAbsolutePath().normalize();
        if (logPath.startsWith(root)) {
            throw new IllegalArgumentException(
                    "Log must reside outside the served directory: " + logPath);
        }
        Files.createDirectories(logPath.getParent());

        try (OutputStream logStream = Files.newOutputStream(
                logPath, StandardOpenOption.CREATE, StandardOpenOption.APPEND)) {
            HttpServer server = HttpServer.create(
                    new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
            try {
                HttpContext files = server.createContext(
                        "/files", SimpleFileServer.createFileHandler(root));
                Filter output = SimpleFileServer.createOutputFilter(
                        logStream, OutputLevel.INFO);
                files.getFilters().add(output);

                server.start();
                System.out.println(
                        "File server port: " + server.getAddress().getPort());
                System.in.read();
            } finally {
                server.stop(1);
            }
        }
    }
}
```

Compile and run on JDK 18 or later after creating the `public` directory:

```bash
javac FileServerWithLogFile.java
java FileServerWithLogFile
```

`try-with-resources` closes the log stream after the block finishes; `finally` stops the server first. Do not close `System.out` when passing it to a filter.

**Why keep the log outside the root?** The file handler serves files under the root directory. If the log file is placed inside `public`, clients can request the log path directly and read what was logged. Writing logs to disk does not automatically make them private; file location and filesystem permissions matter.

## 5. Choosing a log level by goal

| Scenario | Recommended choice | Reason |
| --- | --- | --- |
| Automated tests that only check status/body | `NONE` | Keeps test output clean, avoids unnecessary logs. |
| Local development needing request and status visibility | `INFO` | Enough basic information to observe HTTP exchanges. |
| Temporary debugging needing headers or served file path | `VERBOSE` | Provides finer details; must control content and duration enabled. |
| Logging to an application-managed file or stream | `createOutputFilter(out, INFO/VERBOSE)` | Allows choosing the target `OutputStream` instead of defaulting to stdout. |
| No logging desired on a specific context | Do not attach an output filter to that context | `createOutputFilter(..., NONE)` is invalid. |
| Need JSON logs, token masking, log rotation, retention, or centralized shipping | Custom logger/filter | Built-in output filter does not offer these options. |

A practical workflow can be:

1. Use `NONE` for tests that do not need observation.
2. Use `INFO` during development to see which requests return unexpected statuses.
3. Switch to `VERBOSE` only when headers/paths are needed, using test data, and turn it off right after finding the cause.
4. For long-term log retention or sensitive data, define your own log fields and masking policy instead of logging all headers.

## 6. How can sensitive data leak into logs?

### 6.1. Data in URLs

The `INFO` level logs the request line, so the request target can appear in the log:

```text
GET /download?token=example-secret HTTP/1.1
```

Avoid putting passwords, access tokens, session IDs, emails, or personal data in query strings whenever possible. URLs commonly appear in many places such as browser history, proxies, analytics, and server logs.

### 6.2. Data in headers

`VERBOSE` logs request/response headers. Headers requiring special attention:

| Header | Risk when logged |
| --- | --- |
| `Authorization` | May contain bearer tokens or credentials. |
| `Cookie` | May contain session identifiers or login state. |
| `Set-Cookie` | Response may issue session cookies or session authentication details. |
| Custom headers like `X-Api-Key` | May contain API keys or private credentials. |
| Internal identity headers | May reveal user IDs, tenants, or system metadata. |

Additionally, the resource's absolute path can expose the OS username, drive names, directory structure, or internal project names.

### 6.3. Ways to reduce risk

- Do not enable `VERBOSE` on requests containing real data without first evaluating what will be logged.
- Do not put credentials in query strings or URL paths.
- Write logs only to locations with restricted permissions; avoid directories served by the file server.
- If logs are sent to CI artifacts, log aggregation, or support tickets, treat them as a data copy requiring access control and retention limits.
- When redaction is needed, use a custom filter/logger to write only selected fields. `createOutputFilter` has no API for configuring allowlisted or masked headers.
- Do not assume `INFO` logs are completely non-sensitive: the request line can still contain data placed in the URL by the application.

## 7. Distinguishing file server logs from application logs

`SimpleFileServer` only logs fields defined by its output level. It is not a general-purpose logger for the entire application:

- `createFileServer(..., INFO/VERBOSE)` writes file server logs to `System.out`.
- `createOutputFilter(out, level)` writes logs for exchanges passing through the filter's context to the specified `OutputStream`.
- `createFileHandler(root)` by itself does not add any logging filter.
- Logs for other endpoints, business exceptions, detailed latency, correlation IDs, or audit events must be recorded separately by the application.

Do not attach the same output filter twice to the same context, or enable built-in logging while also adding an equivalent filter, unless you want duplicate log entries. If a server has multiple contexts, each context has its own filter list; to observe multiple routes, attach appropriate filters to each context.

For finer control, you can write a custom `Filter` using `beforeHandler`, `afterHandler`, or implementing `doFilter`. In doing so, log only the necessary data, avoid logging bodies or credentials, and handle concurrency and stream closing consistently with the server lifecycle.

## 8. Common errors

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `createOutputFilter(System.out, NONE)` throws `IllegalArgumentException` | `NONE` is invalid for the output filter. | Omit the filter if no logging is needed. |
| Selected `INFO` but no request/response headers appear | Headers appear only at `VERBOSE`. | Enable `VERBOSE` temporarily only with safe data. |
| Selected `VERBOSE` and logs contain tokens/cookies | The filter logs all request/response headers. | Disable verbose; use a custom filter with redaction if needed. |
| No logs appear for an endpoint | Filter was attached only to another context. | Attach the filter to the context handling that endpoint. |
| Log file is empty despite creating the filter | Server not started, requests do not hit the context, or stream not flushed/closed properly in lifecycle. | Check start, route, filter, and stream close after stop. |
| Client can download the log file | Log resides under the served `rootDirectory`. | Move log outside root and restrict read permissions. |
| Hyphen appears in the `bytes` field | JDK implementation does not collect this field in CLF output. | Do not use that field for bandwidth metrics; measure separately if needed. |

## 9. Exercises and self-check questions

**Hands-on exercise:** run the file server three times with `NONE`, `INFO`, and `VERBOSE`; send `GET /hello.txt` and `HEAD /hello.txt` in turn. Compare the outputs. Then use `createOutputFilter` with a log file outside `rootDirectory`, verify that the content is written as UTF-8, and confirm clients cannot request the log file through the file server.

1. Does `OutputLevel.NONE` stop the file server from serving requests?
2. Why is `NONE` valid for `createFileServer` but invalid for `createOutputFilter`?
3. What log format is `INFO` based on? Which fields does the current JDK implementation always write as `-`?
4. What information does `VERBOSE` add compared to `INFO`?
5. Why can `INFO` still leak tokens if the application places tokens in the query string?
6. Which headers commonly hold sensitive data and can appear in `VERBOSE`?
7. Where does `createFileServer(..., INFO)` write logs? Where does `createOutputFilter(out, INFO)` write logs, and with what encoding?
8. Why does an output filter not automatically apply to all contexts on the server?
9. Why should the log file be placed outside `rootDirectory`?
10. When redaction, JSON logs, or retention are needed, why should you write a custom filter/logger?

## Official references

- [Oracle JDK 27 — `SimpleFileServer.OutputLevel`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.OutputLevel.html): meanings of `NONE`, `INFO`, `VERBOSE`; Common Logfile Format; uncollected fields; headers and absolute path in verbose mode.
- [Oracle JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): `createFileServer`, `createOutputFilter`, stdout, UTF-8, post-processing, and exceptions when using `NONE`.
- [Oracle JDK 27 — `Filter`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.html): filter position in the HTTP processing chain.
- [Oracle JDK 27 — `HttpContext`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): per-context filter list.
- [Oracle JDK 18 — `SimpleFileServer.OutputLevel`](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.OutputLevel.html): cross-reference for enum and log levels from the introducing release.
