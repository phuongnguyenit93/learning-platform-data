# Verifying `IllegalArgumentException`, `NullPointerException`, and I/O Errors When Creating a Server

> **Chapter:** SimpleFileServer API  
> **Learning module:** JAVA_VERSION_JAVA18 — SimpleFileServer was added in Java 18; the factories, parameter validation rules, and HttpServer bind mechanisms still apply on modern JDKs.  
> **Goal:** Distinguish invalid argument errors, null argument errors, and I/O errors when creating/binding `HttpServer` or `SimpleFileServer`; know which APIs throw checked exceptions and which wrap I/O errors in `UncheckedIOException`.

## 1. Creating a server involves multiple steps that can fail

A simple file server typically requires:

1. Selecting an IP address and port.
2. Selecting an allowed root directory to serve.
3. Creating `HttpServer` and binding the socket.
4. Creating file handlers, contexts, and filters if needed.
5. Configuring an executor and calling `start()`.

The Javadoc positions `SimpleFileServer` as a simple tool for testing, development, and debugging. This lesson focuses on the factories and exception contracts when setting up a local server.

Each API checks different conditions. Therefore, when server creation fails, identify which step raised the error:

| Stage | Representative API | Errors to distinguish |
| --- | --- | --- |
| Validate root directory | `SimpleFileServer.createFileHandler(root)` | `IllegalArgumentException`, `NullPointerException` |
| Create complete file server | `SimpleFileServer.createFileServer(addr, root, level)` | `IllegalArgumentException`, `NullPointerException`, `UncheckedIOException` |
| Create/bind HttpServer | `HttpServer.create(addr, backlog)` | `BindException`, `IOException` |
| Create server with initial context | `HttpServer.create(addr, backlog, path, handler, filters)` | `IllegalArgumentException`, `NullPointerException`, `BindException`, `IOException` |
| Create context after creating server | `server.createContext(path, handler)` | `IllegalArgumentException`, `NullPointerException` |

Key point to remember: these errors do not have the same exception type. `IllegalArgumentException` and `NullPointerException` are unchecked exceptions; `IOException` is a checked exception; `UncheckedIOException` is a runtime exception wrapping an `IOException`.

## 2. IllegalArgumentException: argument has an invalid value or state

`IllegalArgumentException` typically means an argument is non-null but violates the API's contract.

### 2.1. Invalid root directory

`SimpleFileServer.createFileHandler(rootDirectory)` requires root to:

- Exist.
- Be an absolute path.
- Point to a directory.
- Be readable.

If any of these conditions is violated, the factory throws `IllegalArgumentException`.

Example:

~~~java
Path relative = Path.of("public");
SimpleFileServer.createFileHandler(relative); // IllegalArgumentException
~~~

A relative path is invalid even if the `public` directory exists in the working directory. Convert it to an absolute path:

~~~java
Path root = Path.of("public").toAbsolutePath().normalize();
HttpHandler handler = SimpleFileServer.createFileHandler(root);
~~~

A regular file cannot be used as a root directory either:

~~~java
Path file = Files.createTempFile("not-a-directory-", ".txt");
SimpleFileServer.createFileHandler(file); // IllegalArgumentException
~~~

Similarly, a non-existent path is rejected. Do not treat creating a `Path` object as proof that the file or directory exists; `Path.of(...)` merely represents a path.

### 2.2. Invalid HttpContext path

The overload:

~~~java
HttpServer.create(
        InetSocketAddress addr,
        int backlog,
        String path,
        HttpHandler handler,
        Filter... filters)
~~~

requires `path` to be an absolute URI path starting with `/`. For example, `"/"` and `"/assets/"` are valid; `"assets/"` is invalid.

If `path` is invalid, the API throws `IllegalArgumentException`. `server.createContext(path, handler)` also throws this exception if `path` is invalid or a context with the same path already exists.

### 2.3. OutputLevel.NONE: distinguishing the two factories

The two APIs have different contracts:

| API | Passing `OutputLevel.NONE` |
| --- | --- |
| `SimpleFileServer.createFileServer(addr, root, OutputLevel.NONE)` | **Valid**: creates a file server with logging disabled. |
| `SimpleFileServer.createOutputFilter(out, OutputLevel.NONE)` | **Invalid**: throws `IllegalArgumentException`. |

If you do not want logging for a context, the recommended approach is simply not to attach an output filter. Do not pass `NONE` to create a filter expecting it to stay silent.

### 2.4. Backlog does not cause IllegalArgumentException

For `HttpServer.create(addr, backlog)` and `server.bind(addr, backlog)`:

- `backlog > 0`: specifies the limit on the queue of pending TCP connections waiting to be accepted.
- `backlog <= 0`: uses the system default value.

Thus, `backlog = 0` and even negative numbers do not automatically cause `IllegalArgumentException` under the API contract. Backlog is the TCP connection queue size, not the Executor's worker thread count.

## 3. NullPointerException: required parameter is null

`NullPointerException` occurs when a parameter required by the API to have a value receives `null`.

### 3.1. SimpleFileServer factories

By contract:

| API | Null parameter causing error |
| --- | --- |
| `SimpleFileServer.createFileHandler(rootDirectory)` | `rootDirectory` |
| `SimpleFileServer.createFileServer(addr, rootDirectory, outputLevel)` | Any parameter: `addr`, `rootDirectory`, `outputLevel` |
| `SimpleFileServer.createOutputFilter(out, outputLevel)` | Any parameter: `out`, `outputLevel` |

Example:

~~~java
SimpleFileServer.createFileHandler(null); // NullPointerException
~~~

### 3.2. HttpServer overload with initial context

`HttpServer.create(addr, backlog)` has a special rule: if `addr == null`, the API creates an unbound server; the application must call `bind(...)` later. Therefore, do not conclude that every `addr == null` parameter in HttpServer causes `NullPointerException`.

Conversely, the overload creating a server with an initial context requires:

- `path` is non-null.
- `handler` is non-null.
- The `filters` array is non-null.
- Every element in `filters` is non-null.

If any condition is violated, the API throws `NullPointerException`.

Example:

~~~java
HttpServer.create(
        null,  // Allowed: creates an unbound server
        0,
        null,  // path is null: NullPointerException
        exchange -> {},
        new Filter[0]);
~~~

The example above illustrates that `addr == null` is not the cause; `path == null` is the invalid parameter in the called overload.

### 3.3. `bind(null, backlog)` differs from `create(null, backlog)`

These two calls have different meanings:

~~~java
HttpServer unbound = HttpServer.create(null, 0); // Creates unbound server
unbound.bind(address, 0);                       // Bind later
~~~

~~~java
HttpServer unbound = HttpServer.create();
unbound.bind(null, 0); // NullPointerException
~~~

`bind(...)` needs a concrete address to bind, so `addr == null` is invalid.

## 4. IOException and BindException when binding sockets

`HttpServer.create(addr, backlog)` creates and binds the server to the specified address. The API declares `throws IOException`; a specific subclass is `BindException` when the requested address/port cannot be bound or the server is already bound.

Common causes:

- Another process is already using that port.
- The IP address does not belong to an active network interface.
- The OS denies binding due to permissions or network policy.
- An I/O error occurs at the socket/provider layer.

`BindException` extends `IOException`, so you can catch bind failures specifically first and then catch general `IOException`:

~~~java
try {
    HttpServer server = HttpServer.create(address, 0);
    // Configure contexts and start server.
} catch (BindException e) {
    System.err.println("Cannot bind address/port: " + e.getMessage());
} catch (IOException e) {
    System.err.println("I/O error creating server: " + e.getMessage());
}
~~~

Do not catch generic `Exception` and ignore it. Exception details help distinguish an occupied port from other I/O failures.

### 4.1. Creating an unbound server and binding later

If you want to separate instance creation from address selection:

~~~java
HttpServer server = HttpServer.create();
try {
    server.bind(address, 0);
    server.createContext("/", handler);
    server.start();
} catch (IOException e) {
    System.err.println("Cannot bind server: " + e.getMessage());
    throw e;
}
~~~

`HttpServer.create()` also declares `IOException`. `bind(...)` declares `IOException`, throws `BindException` if the address cannot be bound or the server is already bound, and throws `NullPointerException` if the address is null.

## 5. UncheckedIOException when using SimpleFileServer.createFileServer()

An important difference between the two factories:

~~~java
HttpServer server = HttpServer.create(address, 0);
~~~

This method declares checked `IOException`.

Meanwhile:

~~~java
HttpServer server = SimpleFileServer.createFileServer(
        address, root, SimpleFileServer.OutputLevel.NONE);
~~~

`createFileServer(...)` does not declare checked `IOException`. According to the Javadoc, if an I/O error occurs while creating the file server, the factory throws `UncheckedIOException`.

The factory returns an `HttpServer` that is already bound and has a file-serving context, but **has not called `start()` yet**. The application must still call `server.start()` after finishing configuration.

`UncheckedIOException` preserves the underlying I/O cause in `getCause()`:

~~~java
try {
    HttpServer server = SimpleFileServer.createFileServer(
            address, root, SimpleFileServer.OutputLevel.INFO);
} catch (IllegalArgumentException e) {
    System.err.println("Invalid root directory: " + e.getMessage());
} catch (NullPointerException e) {
    System.err.println("Missing required parameter: " + e.getMessage());
} catch (UncheckedIOException e) {
    IOException cause = e.getCause();
    System.err.println("I/O error creating file server: " + cause.getMessage());
}
~~~

Do not catch `IOException` directly around a `createFileServer(...)` call because the method signature does not throw that checked exception. If you need to handle it at the checked-exception level, extract `e.getCause()` after catching `UncheckedIOException`.

## 6. Exception summary table by API

| API | `IllegalArgumentException` | `NullPointerException` | I/O error |
| --- | --- | --- | --- |
| `SimpleFileServer.createFileHandler(root)` | Root does not exist, is not absolute, is not a directory, or is not readable | `root == null` | Factory declares no checked I/O error |
| `SimpleFileServer.createFileServer(addr, root, level)` | Root does not exist, is not absolute, is not a directory, or is not readable | Any parameter is null | `UncheckedIOException` |
| `SimpleFileServer.createOutputFilter(out, level)` | `level == NONE` | `out` or `level` is null | Stream write errors can occur when the filter processes an exchange, not as a server bind error |
| `HttpServer.create(addr, backlog)` | Negative backlog is not an error condition; `backlog <= 0` uses default | `addr == null` is allowed to create an unbound server | `BindException` or `IOException` when binding/creating |
| `HttpServer.create(addr, backlog, path, handler, filters)` | Invalid `path` | `path`, `handler`, `filters`, or a filter element is null | `BindException` or `IOException` |
| `server.bind(addr, backlog)` | Negative backlog is not an error condition; `backlog <= 0` uses default | `addr == null` | `BindException` or `IOException` |
| `server.createContext(path, handler)` | Invalid path or duplicate context path | `path` or `handler` is null | Not a socket-binding API |

The table above focuses on the core contracts used when initializing a file server. Errors arising after the server runs — such as deleted files, failing log streams, or client disconnects — belong to the exchange-handling phase and should be diagnosed separately.

## 7. Example verifying parameter validation errors

The following code demonstrates cases that can be reproduced deterministically without occupying a port:

~~~java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;

import java.nio.file.Files;
import java.nio.file.Path;

public class ServerArgumentChecks {
    public static void main(String[] args) throws Exception {
        // 1. Null root -> NullPointerException.
        try {
            SimpleFileServer.createFileHandler(null);
        } catch (NullPointerException e) {
            System.out.println("Null root: " + e.getClass().getSimpleName());
        }

        // 2. File instead of directory -> IllegalArgumentException.
        Path file = Files.createTempFile("not-a-root-", ".txt");
        try {
            SimpleFileServer.createFileHandler(file);
        } catch (IllegalArgumentException e) {
            System.out.println("File as root: "
                    + e.getClass().getSimpleName());
        } finally {
            Files.deleteIfExists(file);
        }

        // 3. Relative root -> IllegalArgumentException.
        try {
            SimpleFileServer.createFileHandler(Path.of("."));
        } catch (IllegalArgumentException e) {
            System.out.println("Relative root: "
                    + e.getClass().getSimpleName());
        }

        // 4. OutputLevel.NONE is valid for createFileServer,
        // but invalid for createOutputFilter.
        try {
            SimpleFileServer.createOutputFilter(
                    System.out, SimpleFileServer.OutputLevel.NONE);
        } catch (IllegalArgumentException e) {
            System.out.println("NONE filter: "
                    + e.getClass().getSimpleName());
        }

        // 5. addr=null is allowed when creating an unbound server.
        HttpServer unbound = HttpServer.create(null, 0);
        System.out.println("Unbound server created: "
                + (unbound.getAddress() == null));

        // 6. Relative context path -> IllegalArgumentException.
        try {
            HttpServer.create(
                    null,
                    0,
                    "relative",
                    exchange -> {},
                    new Filter[0]);
        } catch (IllegalArgumentException e) {
            System.out.println("Relative context: "
                    + e.getClass().getSimpleName());
        }

        // 7. path=null -> NullPointerException; addr=null remains valid.
        try {
            HttpServer.create(
                    null,
                    0,
                    null,
                    exchange -> {},
                    new Filter[0]);
        } catch (NullPointerException e) {
            System.out.println("Null context path: "
                    + e.getClass().getSimpleName());
        }

        // 8. bind(null, ...) -> NullPointerException.
        try {
            unbound.bind(null, 0);
        } catch (NullPointerException e) {
            System.out.println("Null bind address: "
                    + e.getClass().getSimpleName());
        }
    }
}
~~~

Compile and run with JDK 18 or later:

~~~bash
javac ServerArgumentChecks.java
java ServerArgumentChecks
~~~

Output looks like:

~~~text
Null root: NullPointerException
File as root: IllegalArgumentException
Relative root: IllegalArgumentException
NONE filter: IllegalArgumentException
Unbound server created: true
Relative context: IllegalArgumentException
Null context path: NullPointerException
Null bind address: NullPointerException
~~~

`createOutputFilter(..., NONE)` is called solely to verify the factory contract; no filter is created so nothing needs to be attached to a context. `createFileServer(..., NONE)` is the valid way to create a server with logging turned off.

## 8. Example verifying BindException

To reproduce a port-already-in-use failure, open a `ServerSocket` on loopback and then ask `HttpServer` to bind the same address/port:

~~~java
import com.sun.net.httpserver.HttpServer;

import java.net.BindException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;

public class BindFailureCheck {
    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();

        try (ServerSocket occupied = new ServerSocket()) {
            occupied.bind(new InetSocketAddress(loopback, 0));
            InetSocketAddress sameAddress = new InetSocketAddress(
                    loopback, occupied.getLocalPort());

            try {
                HttpServer.create(sameAddress, 0);
                throw new AssertionError(
                        "Expected BindException because port is in use");
            } catch (BindException e) {
                System.out.println("Bind failed as expected: "
                        + e.getClass().getSimpleName());
            }
        }
    }
}
~~~

Compile and run:

~~~bash
javac BindFailureCheck.java
java BindFailureCheck
~~~

On typical systems, the output is:

~~~text
Bind failed as expected: BindException
~~~

This example depends on OS and socket provider bind behavior. If an environment allows address/port sharing under special socket policies, use a port owned by another process or test `BindException` in an isolated environment.

## 9. Preparing inputs before creating the server

To produce clear error messages and avoid binding a socket before catching an invalid root, validate root first:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

static Path validateRoot(Path root) {
    Objects.requireNonNull(root, "root must not be null");

    Path absolute = root.toAbsolutePath().normalize();
    if (!Files.isDirectory(absolute) || !Files.isReadable(absolute)) {
        throw new IllegalArgumentException(
                "Root must exist, be a directory, and be readable: " + absolute);
    }
    return absolute;
}
~~~

Then create the file handler and only afterwards bind:

~~~java
Path root = validateRoot(Path.of("public"));
HttpHandler files = SimpleFileServer.createFileHandler(root);

HttpServer server = HttpServer.create(
        new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
server.createContext("/", files);
server.start();
~~~

This splits errors by stage: the root argument is checked first, and bind errors are reported during HttpServer creation. Still, preflight validation does not completely eliminate filesystem race conditions; permissions or directory state can still change after the check.

If using the one-step factory `SimpleFileServer.createFileServer(...)`, the factory already validates the root and creates the server. When handling I/O failures, catch `UncheckedIOException` per the API signature.

## 10. Common diagnostic pitfalls

| Symptom | Common cause | Troubleshooting direction |
| --- | --- | --- |
| `IllegalArgumentException` from `createFileHandler` | Root missing, relative, not a directory, or unreadable. | Use an absolute root and verify directory/readability. |
| `NullPointerException` from `createFileServer` | `addr`, `rootDirectory`, or `outputLevel` is null. | Check each argument before calling the factory. |
| `UncheckedIOException` from `createFileServer` | I/O error creating the file server. | Inspect `getCause()` to obtain the underlying `IOException`. |
| `BindException` from `HttpServer.create` | Address/port cannot be bound or server already bound. | Use an available port, a valid local address, and bind only once. |
| Other `IOException` from `HttpServer.create` | Socket/provider-level I/O failure. | Record cause, address, port, and runtime environment. |
| `IllegalArgumentException` from path overload | Invalid context path. | Use a URI path starting with `/`. |
| `NullPointerException` from context overload | `path`, `handler`, `filters`, or a filter element is null. | Supply all arguments and do not pass null inside varargs. |
| Assuming negative backlog is an error | Confusing backlog with a strictly positive count. | Remember `backlog <= 0` requests the system default. |
| Assuming `addr == null` is always an error | Confusing `create` overload with `bind`. | `create(null, backlog)` creates an unbound server; `bind(null, backlog)` throws NPE. |
| Assuming `OutputLevel.NONE` always fails | Confusing `createFileServer` with `createOutputFilter`. | `NONE` is valid for `createFileServer`, but invalid for `createOutputFilter`. |

## 11. Exception-handling principles

1. **Read the exact API signature:** identify checked and unchecked exceptions before writing `catch` blocks.
2. **Catch more specific errors first:** catch `BindException` before `IOException`.
3. **Never turn failures into null:** if server creation fails, report the error clearly or propagate the exception to the caller.
4. **Preserve the underlying cause:** for `UncheckedIOException`, inspect `getCause()` rather than logging only the outer message.
5. **Validate root before binding:** avoid occupying a port while detecting an invalid directory.
6. **Distinguish overloads:** `create(null, backlog)` can create an unbound server; `bind(null, backlog)` is invalid.
7. **Do not infer errors from parameter names:** negative backlog is not an IAE; `OutputLevel.NONE` has different contracts across the two factories.
8. **Do not treat server-creation errors as HTTP response errors:** if the factory has not created a server, there is no request to return 4xx/5xx for.
9. **Rely only on currently applicable contracts:** focus on modern Javadoc; do not rely on legacy Security Manager branches that are no longer the active security model.

## 12. Self-check questions

1. When does `SimpleFileServer.createFileHandler(root)` throw `IllegalArgumentException`?
2. Why can `Path.of("public")` be invalid even when the directory exists?
3. Which parameters of `SimpleFileServer.createFileServer(...)` must not be null?
4. Why does `createFileServer(...)` throw `UncheckedIOException` instead of declaring `IOException`?
5. For which factory is `OutputLevel.NONE` valid, and for which is it invalid?
6. Does `HttpServer.create(null, 0)` throw `NullPointerException`? Why?
7. Which exception does `HttpServer.bind(null, 0)` throw?
8. What do `backlog = 0` or negative values mean?
9. How does `BindException` relate by inheritance to `IOException`?
10. Under what conditions can the `HttpServer.create(addr, backlog, path, handler, filters)` overload throw IAE and NPE?
11. Why should root be validated before binding a socket?
12. When catching `UncheckedIOException`, how do you retrieve the original `IOException`?

**Hands-on exercise:** run `ServerArgumentChecks` to observe IAE/NPE, then run `BindFailureCheck` to reproduce `BindException`. Try replacing `OutputLevel.NONE` with `INFO` in `createFileServer`, and compare with `createOutputFilter`. Finally, test `HttpServer.create(null, 0)` and `bind(null, 0)` to record the difference between an unbound server and an invalid bind address.

## Official references

- [Oracle JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): root directory contract, `createFileServer`, `createFileHandler`, `createOutputFilter`, and exceptions.
- [Oracle JDK 18 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): cross-reference for factories introduced in Java 18.
- [Oracle JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `create` overloads, `bind`, backlog, contexts, and bind errors.
- [Oracle JDK 18 — `HttpServer`](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): cross-reference for server creation and binding contracts from Java 18.
- [Oracle JDK 27 — `BindException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/BindException.html): socket bind failure and inheritance relationship with `IOException`.
- [Oracle JDK 27 — `UncheckedIOException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/UncheckedIOException.html): runtime wrapper for `IOException`.
