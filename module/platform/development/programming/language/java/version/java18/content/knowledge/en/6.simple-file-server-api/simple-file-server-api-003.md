# `createFileServer()`: Creating the Server and Calling `start()` Explicitly

> **Chapter:** SimpleFileServer API  
> **Learning module:** `JAVA_VERSION_JAVA18` — changes from Java 18 that remain useful on modern JDKs.  
> **Lesson scope:** Understand the `SimpleFileServer.createFileServer(...)` contract, the meaning of a server that is **created but not yet started**, how to call `start()` in the right order, and `HttpServer` lifecycle management. `SimpleFileServer` was introduced in Java 18; foundational APIs like `HttpServer.start()` existed earlier and remain in use on modern JDKs.

## 1. Why are `createFileServer()` and `start()` two steps?

During Java application development, you may need to quickly expose a directory containing HTML, CSS, or sample files for HTTP testing. Starting in Java 18, `SimpleFileServer` lets you create a file-serving server directly with a single factory method. However, **creating the server object does not mean the server is already processing requests**.

```java
HttpServer server = SimpleFileServer.createFileServer(
        address, rootDirectory, OutputLevel.INFO); // Step 1: create and configure

server.start();                                     // Step 2: start serving
```

Between these two statements lies an important lifecycle boundary:

- `createFileServer(...)` creates and **binds** an `HttpServer` to the given address, and pre-registers an `HttpContext` at `/` with the file handler. The port may already be reserved for this server, but the HTTP processing thread has **not started yet**.
- `start()` starts the server in a background thread, accepting and dispatching requests to the configured handler.
- The window before `start()` is the right time to perform customizations that must be completed prior to running, such as setting an `Executor` or registering additional contexts.

**Key takeaway:** The `SimpleFileServer.createFileServer` Javadoc explicitly states that the returned object is **not started**. If you forget to call `start()`, the program may create the server successfully, yet clients still will not receive file contents.

## 2. Current API contract

The method resides in the `com.sun.net.httpserver` package, `jdk.httpserver` module:

```java
public static HttpServer createFileServer(
        InetSocketAddress addr,
        Path rootDirectory,
        SimpleFileServer.OutputLevel outputLevel)
```

| Parameter | Type | Meaning and requirements |
| --- | --- | --- |
| `addr` | `InetSocketAddress` | IP and port to which the HTTP server binds; specify loopback when only local access is needed. |
| `rootDirectory` | `Path` | Root directory being shared; must be an **absolute path** that exists, is a directory, and is readable. |
| `outputLevel` | `SimpleFileServer.OutputLevel` | Selects the log level sent to `System.out`: `NONE`, `INFO`, or `VERBOSE`. |
| **Result** | `HttpServer` | Server configured with a file handler at context `/` that is **not yet running**. |

When requests are handled after `start()`, the file handler maps URLs to resources under the root directory and its subdirectories. It supports `GET`/`HEAD`; other HTTP methods receive a `405 Method Not Allowed` response. If the path points to a directory, the handler can return an HTML listing of files.

### Exceptions defined in the Javadoc

| Case | Exception |
| --- | --- |
| `rootDirectory` is relative, does not exist, is not a directory, or is not readable | `IllegalArgumentException` |
| Any parameter is `null` | `NullPointerException` |
| I/O error when creating or binding the server (e.g., port unavailable) | `UncheckedIOException` |

Because the factory can bind to the port immediately when called, **an already-occupied port can cause initialization to fail** before the program ever reaches `start()`. Do not assume every connection error is caused by a missing `start()`; check which stage raised the failure.

For applications with `module-info.java`, declare:

```java
module demo.file.server {
    requires jdk.httpserver;
}
```

Both `com.sun.net.httpserver` and `com.sun.net.httpserver.spi` are public packages exported by the `jdk.httpserver` module. They are JDK-specific APIs, unlike unexported internal classes. In an application running on the classpath, the corresponding imports work normally if the JDK/runtime image includes `jdk.httpserver`.

## 3. Lifecycle diagram and configuration timing

```text
No server yet
      │
      ▼
SimpleFileServer.createFileServer(addr, root, level)
      │  • binds address/port
      │  • attaches HttpContext("/") with file handler
      ▼
CREATED — NOT STARTED
      │  • can register additional contexts
      │  • can call setExecutor(...) if needed
      ▼
server.start()                     ← must be called explicitly
      │
      ▼
RUNNING
      │  • accepts and processes HTTP exchanges
      │  • can GET/HEAD allowed files
      ▼
server.stop(delay)                 ← explicitly stopped
      │
      ▼
STOPPED — cannot start() the same instance again
```

**Binding and starting are not the same.** Binding attaches a socket to a network address; starting launches the thread that serves connections. By configuring before `start()`, you can catch directory/port errors early, register any additional handlers needed, and choose the request execution mechanism.

`HttpServer.setExecutor(Executor)` must be called **before** `start()`. If called after the server is already running, the method throws `IllegalStateException`. If no executor is set, the server uses `HttpServer`'s default execution mechanism; do not assume this is a thread pool automatically sized for heavy load.

## 4. Complete example: create, start, access, and stop

The following example focuses specifically on the lifecycle of `createFileServer()`. It uses loopback `127.0.0.1` for local testing, checks the root directory before creating the server, calls `start()` at the right point, and then stops with `stop(2)` when the runner presses Enter.

**Preparation step:** in the directory where Java runs, create a `public` directory with a `hello.txt` file, for example containing `Hello from Java HTTP server!`. Perform this step first because `createFileServer()` does not create missing directories for you.

Save the code as `StartFileServerDemo.java`:

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;

public class StartFileServerDemo {
    public static void main(String[] args) throws IOException {
        // 1. Convert relative path to absolute path.
        Path root = Path.of("public").toAbsolutePath().normalize();
        if (!Files.isDirectory(root) || !Files.isReadable(root)) {
            throw new IllegalArgumentException(
                    "public directory does not exist or is not readable: " + root);
        }

        // 2. Listen only on the local machine, port 8000.
        InetSocketAddress address = new InetSocketAddress("127.0.0.1", 8000);

        // 3. Create server: bound and handler attached at "/", NOT yet started.
        HttpServer server = SimpleFileServer.createFileServer(
                address, root, OutputLevel.INFO);
        System.out.println("Server initialized at: " + server.getAddress());

        // 4. Begin accepting and handling HTTP requests.
        server.start();
        System.out.println("Serving: http://127.0.0.1:8000/hello.txt");
        System.out.println("Press Enter to stop the server...");

        try {
            System.in.read();
        } finally {
            // 5. Stop accepting new connections and wait up to 2 seconds for active requests.
            server.stop(2);
            System.out.println("Server stopped.");
        }
    }
}
```

This is plain Java—no Gradle/Maven or third-party HTTP server libraries required. Compile and run with **JDK 18 or later**:

```bash
javac StartFileServerDemo.java
java StartFileServerDemo
```

Keep the program running. Open another terminal to test HTTP requests:

```bash
curl -i http://127.0.0.1:8000/hello.txt
curl -I http://127.0.0.1:8000/hello.txt
curl -i -X POST http://127.0.0.1:8000/hello.txt
curl -i http://127.0.0.1:8000/not-found.txt
```

On **Windows PowerShell 5.1**, use `curl.exe` instead of `curl` to invoke the actual curl executable (since `curl` may be a PowerShell alias). For example:

```powershell
curl.exe -i http://127.0.0.1:8000/hello.txt
curl.exe -I http://127.0.0.1:8000/hello.txt
```

| Request | Expected result | What to observe |
| --- | --- | --- |
| `GET /hello.txt` | `200 OK` if the file exists and is readable | File content appears in the response body. |
| `HEAD /hello.txt` | `200 OK` if the file exists and is readable | Response headers are present, **no body sent**. |
| `POST /hello.txt` | `405 Method Not Allowed` | The file handler does not process uploads or file modifications. |
| `GET /not-found.txt` | Usually `404 Not Found` | File does not exist under the root directory. |
| `GET /` | HTML directory listing | The file handler can return a directory listing. |

After testing the requests, return to the terminal running Java and **press Enter**. `System.in.read()` returns, `finally` calls `server.stop(2)`, and the program exits. The example relies on interactive stdin; if run in an environment with stdin closed, it may exit immediately. For long-running service applications, use an appropriate lifecycle management mechanism instead of waiting for Enter.

## 5. How does `OutputLevel` affect the running server?

The factory accepts one of three enum values:

| Value | Behavior when used with `createFileServer()` |
| --- | --- |
| `OutputLevel.NONE` | Does not print automatic HTTP exchange logs. |
| `OutputLevel.INFO` | Prints basic information in Common Logfile Format style: client, timestamp, request, status; some fields are not collected. |
| `OutputLevel.VERBOSE` | In addition to INFO details, prints request/response headers and the absolute path of the served resource. |

Example changing only the log level while keeping the lifecycle identical:

```java
HttpServer server = SimpleFileServer.createFileServer(
        address, root, OutputLevel.NONE);
server.start();
```

Choose `NONE` when no file server logs are needed, `INFO` to inspect requests during testing, and `VERBOSE` when troubleshooting errors. With `VERBOSE`, headers or absolute paths can contain sensitive information; avoid logging real data or sharing logs broadly.

`OutputLevel.NONE` is **valid** with `createFileServer()`. However, it is **invalid** with `SimpleFileServer.createOutputFilter(out, OutputLevel.NONE)`: the filter factory throws `IllegalArgumentException`. The two factories have different contracts; when no output filter is needed, simply do not add one.

## 6. Configurations you can add before `start()`

### 6.1. Adding a custom HTTP endpoint

The returned object is a real `HttpServer`, so you can add an `HttpContext` before starting. For example, insert this block **after `createFileServer(...)` but before `server.start()`**:

```java
server.createContext("/health", exchange -> {
    byte[] body = "OK".getBytes(java.nio.charset.StandardCharsets.UTF_8);
    exchange.getResponseHeaders()
            .set("Content-Type", "text/plain; charset=utf-8");
    exchange.sendResponseHeaders(200, body.length);
    try (var output = exchange.getResponseBody()) {
        output.write(body);
    }
});
```

When the server runs, `GET /health` is handled by the newly added handler; the `/` context continues serving files for matching paths. This is a minimal example of combining the file server with the public HTTP server API. To build a real endpoint, the handler should check the HTTP method and permissions if needed.

### 6.2. Attaching an executor for concurrent handling

For applications that need explicit control over the number of request-handling threads, you can configure an `ExecutorService` **before `start()`**. In this snippet, `server` is the object created by `createFileServer(...)`:

```java
java.util.concurrent.ExecutorService pool =
        java.util.concurrent.Executors.newFixedThreadPool(4);
server.setExecutor(pool); // Must be before server.start().
server.start();

try {
    System.in.read();
} finally {
    server.stop(2);
    pool.shutdown();
}
```

This is a **replacement snippet** for the `start()` and `stop()` section in the full example, not code to call afterward once the server has started. `pool.shutdown()` stops the application-created executor from accepting new tasks; `server.stop(2)` releases HTTP server resources. When no customization is needed, omitting `setExecutor` is valid.

### 6.3. Letting the OS assign a free port

In automated tests, do not assume port `8000` is always free. `InetSocketAddress` with port `0` lets the operating system choose an available port at bind time:

```java
InetSocketAddress address = new InetSocketAddress("127.0.0.1", 0);
HttpServer server = SimpleFileServer.createFileServer(
        address, root, OutputLevel.NONE);
int actualPort = server.getAddress().getPort(); // Read the assigned port.
server.start();
System.out.println("http://127.0.0.1:" + actualPort + "/hello.txt");
```

You should retrieve the actual port via `server.getAddress().getPort()` **after the factory has bound**; do not construct URLs using port `0`. You must also explicitly stop the server when the test finishes.

## 7. Common pitfalls and root-cause diagnosis

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| Program prints "server created" but does not serve requests | Forgot `server.start()` | Place `start()` after all configuration steps and before sending test requests. |
| `IllegalArgumentException` when creating server | Relative path, directory missing or unreadable | Print `root.toAbsolutePath()`; check `Files.isDirectory`, `Files.isReadable`. |
| `UncheckedIOException` when creating server | I/O/bind failure, possibly port already in use | Inspect the root cause of the exception; try a free port or port `0`. |
| `NullPointerException` at factory | One of the three arguments is `null` | Check `addr`, `rootDirectory`, and `outputLevel`. |
| `IllegalStateException` when setting executor | `server.setExecutor` called after `start()` | Move `setExecutor` before `start()`. |
| Server runs but `GET` returns `404` | URL does not point to an existing file under root directory | Check the file and working directory at launch time. |
| `POST` returns `405` | File handler contract supports only `GET` and `HEAD` | Write a custom `HttpHandler` if business logic requires other methods. |
| Cannot restart after `stop(delay)` | A stopped `HttpServer` cannot be reused | Create a new `HttpServer` if you need to keep serving. |

Do not confuse `start()` with readiness of a production application: the API handles only a minimal HTTP server lifecycle. If an application requires complex state control, you must explicitly build health/readiness checks and shutdown handling.

## 8. Usage boundaries and safety

- **Use for the intended purpose:** The Javadoc specifies `SimpleFileServer` for **testing, development, and debugging**. It does not out-of-the-box provide authentication, authorization, HTTPS, or advanced operational features for production.
- **Limit access scope:** bind to `127.0.0.1` for local testing. Do not change to `0.0.0.0` without determining who can reach the service over the network.
- **Share only an intentionally chosen directory:** the file handler can display directory listings; never point `rootDirectory` to a directory containing passwords, API keys, proprietary source code, or customer data.
- **Do not use as a file-writing API:** the file handler only reads files via `GET`/`HEAD`. Supporting `POST`, `PUT`, or `DELETE` requires a custom handler with proper input validation and access control.
- **Manage lifecycle:** call `start()` once, provide a way to stop the process, and call `stop(delay)` during shutdown; avoid leaving servers running unintentionally.

When you only want to serve a directory without writing Java, the `jwebserver` tool bundled with modern JDKs is an alternative. However, when writing Java to configure an `HttpServer`, **you must call `start()` on the created object**.

## 9. Self-check questions and exercises

1. What type does `createFileServer()` return? Has it already bound the address/port, and which context has it registered?
2. Why does code that only calls `createFileServer(...)` still not serve HTTP requests?
3. When `setExecutor` is needed, must it be called before or after `start()`? What happens if called at the wrong time?
4. Why might `rootDirectory = Path.of("public")` fail, while `Path.of("public").toAbsolutePath().normalize()` is usually appropriate?
5. When `GET /hello.txt` succeeds but `POST /hello.txt` receives `405`, is that a bug in `start()`?
6. What are the differences between `OutputLevel.NONE`, `INFO`, and `VERBOSE`? Which level can print headers?
7. How does `server.stop(2)` work, and does it allow calling `start()` again on the same object?
8. If configured with port `0`, how do you get the right URL to use with `curl`?

**Hands-on exercise:** run `StartFileServerDemo`, try `GET`/`HEAD`/`POST`, observe the `INFO` logs, and stop with Enter. Then try changing `INFO` to `NONE`, changing port `8000` to `0` (remember to print the actual port), and adding a `/health` endpoint before `start()`. Record the observed differences in each run.

## Official documentation

- [Oracle JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): `createFileServer()` contract, unstarted state, exceptions, and file handler.
- [Oracle JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `start()`, `stop(delay)`, `setExecutor`, `getAddress()`, and `createContext()`.
- [Oracle JDK 27 — `SimpleFileServer.OutputLevel`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.OutputLevel.html): logging levels and recorded information.
- [Oracle JDK 27 — `jdk.httpserver` module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module and exported HTTP Server API packages.
- [Oracle JDK 18 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): cross-reference for the API introduced in Java 18.
