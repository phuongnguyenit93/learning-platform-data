# Requirement that `rootDirectory` Must Be Absolute, Existing, a Directory, and Readable

> **Chapter:** SimpleFileServer API  
> **Learning module:** `JAVA_VERSION_JAVA18` — exploring APIs added in Java 18 that remain useful on modern JDKs.  
> **Focus:** Input contract of `SimpleFileServer.createFileServer(...)` and `SimpleFileServer.createFileHandler(...)`, how to use `Path`/`Files` to prepare the directory, how to diagnose errors, and security boundaries. Content is based on APIs still supported in JDK 27.

## 1. What role does `rootDirectory` play?

Starting in Java 18, `SimpleFileServer` in the `com.sun.net.httpserver` package (`jdk.httpserver` module) provides a way to serve files over HTTP using the JDK. Unlike a hand-written `HttpHandler`, the built-in file handler takes a **root directory** (`rootDirectory`) so it knows which files belong to the served content area.

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;
import java.net.InetSocketAddress;
import java.nio.file.Path;

// Snippet inside main; the public directory must exist and be readable:
Path rootDirectory = Path.of("public").toAbsolutePath().normalize();
InetSocketAddress address = new InetSocketAddress("127.0.0.1", 8000);
HttpServer server = SimpleFileServer.createFileServer(
        address, rootDirectory, OutputLevel.INFO);
server.start();
```

`rootDirectory` is a **path on the filesystem of the machine running the JVM**, such as a `public` directory containing HTML, CSS, images, or test files. It is **not** a URL path: the URL `/hello.txt` can map to a `hello.txt` file under `rootDirectory`.

Two related factory methods enforce this same contract:

```java
// Assuming address and rootDirectory are declared as in the snippet above:
// Create an HttpServer preconfigured with context "/" and the file handler:
HttpServer server = SimpleFileServer.createFileServer(
        address, rootDirectory, SimpleFileServer.OutputLevel.INFO);

// Or create only a handler to attach to another HttpContext:
HttpHandler handler = SimpleFileServer.createFileHandler(rootDirectory);
```

These are **two alternative ways** to use the factories, not two statements to write sequentially in the same method (since the first statement already creates a server). `createFileServer` returns `HttpServer`; `createFileHandler` returns `HttpHandler`. A complete runnable example appears in Section 4.

## 2. The four mandatory conditions on `rootDirectory`

According to the Javadoc for both factory methods, the `rootDirectory` argument must simultaneously satisfy:

| Condition | Meaning | Check or prepare in Java |
| --- | --- | --- |
| **1. Absolute** | The path specifies a location anchored at the filesystem root rather than depending on the current working directory. | `root.isAbsolute()` and `root.toAbsolutePath()`. |
| **2. Existing** | The resource must exist on the filesystem when the factory checks it; the API **does not create the directory automatically**. | `Files.exists(root)`. |
| **3. A directory** | A single regular file (`hello.txt`) cannot serve as a root directory; a directory containing the served resources is required. | `Files.isDirectory(root)`. |
| **4. Readable** | The running JVM must have read permission on the root directory. | `Files.isReadable(root)`. |

When **any** of these four conditions is violated, both `createFileServer(...)` and `createFileHandler(...)` can throw `IllegalArgumentException`. For `rootDirectory = null`, the error is `NullPointerException`. Do not assume the error is `403` or `404`: this is a **configuration-time exception on the handler/server**, before any HTTP response exists.

### 2.1. Absolute path: `isAbsolute()`

```java
import java.nio.file.Path;

Path relative = Path.of("public");
System.out.println(relative.isAbsolute()); // Typically: false

Path absolute = relative.toAbsolutePath().normalize();
System.out.println(absolute.isAbsolute()); // true
System.out.println(absolute);             // Depends on the working directory
```

`Path.of("public")` is normally **relative**. It only becomes absolute after prepending the process's working location via `toAbsolutePath()`. `normalize()` removes redundant components such as `.` and `..` based on **path syntax**.

For example, if an application runs with working directory `C:/dev/demo` on Windows, `Path.of("public").toAbsolutePath().normalize()` takes the form `C:\dev\demo\public`. On Linux/macOS, if the working directory is `/home/dev/demo`, the result looks like `/home/dev/demo/public`. These are only illustrative location examples, not required directory paths.

**Remember:** `toAbsolutePath().normalize()` only normalizes the **path name**. It does not guarantee that the directory exists, is readable, or does not traverse a symbolic link. You must verify the remaining three conditions separately.

### 2.2. Existence: `Files.exists(root)`

```java
Path root = Path.of("public").toAbsolutePath().normalize();
if (!Files.exists(root)) {
    throw new IllegalArgumentException("Directory not found: " + root);
}
```

If the directory has not been created yet, the factory will not create it for you. For a **new test directory intentionally owned by the application**, you can create it beforehand:

```java
Path root = Path.of("public").toAbsolutePath().normalize();
java.nio.file.Files.createDirectories(root); // May throw IOException.
```

`Files.createDirectories(...)` creates missing parent directories when permissions allow; if the path already exists as a regular file, the operation will not turn it into a directory either. For user-supplied paths or locations of uncertain origin, **verify the choice** instead of silently creating an unintended directory.

### 2.3. Is a directory: `Files.isDirectory(root)`

```java
Path root = Path.of("hello.txt").toAbsolutePath();
System.out.println(Files.isDirectory(root)); // false if it is a regular file
```

Even an existing, readable single file **does not** satisfy the contract. Specify the parent directory containing the files allowed to be served, such as `public/`, rather than a direct path to `public/hello.txt`.

`Files.isDirectory(path)` **follows symbolic links** by default when determining the file type. Therefore, a symbolic link pointing to a directory can return `true`; that alone says nothing about whether choosing that link fits the scope of data you intend to expose. For directories controlled by others, inspect the **real path** and access policy before exposing them over HTTP.

### 2.4. Readable: `Files.isReadable(root)`

```java
Path root = Path.of("public").toAbsolutePath().normalize();
if (!Files.isReadable(root)) {
    throw new IllegalArgumentException(
            "JVM cannot read directory: " + root);
}
```

`Files.isReadable` checks readability **under the permissions of the JVM process itself**; the check inspects permissions and state only at the **moment of the call**. On Windows this can involve ACLs; on other operating systems it can depend on user/group permissions and traversal permissions on parent directories. The fact that a user can open a file in another program does not guarantee that a JVM running under another account has the same permissions.

The `Files.isReadable` Javadoc also warns that the check result can become **stale immediately afterward**: permissions, links, or the underlying target can change before the file is opened. Therefore, **preflight checks with `Files` help produce clear error messages, but they do not replace the factory's exception handling** and do not guarantee that every child file remains readable throughout the server's lifetime.

## 3. From `Path.of(...)` to a valid `rootDirectory`

Typical sequence:

```text
Configured path, e.g. "public"
             |
             v
Path.of("public")                  -> relative
             |
             v
.toAbsolutePath().normalize()     -> absolute, syntactically clean
             |
             v
Files.exists(root)?               -> is the directory on disk?
             |
             v
Files.isDirectory(root)?          -> is it actually a directory?
             |
             v
Files.isReadable(root)?           -> does the JVM have read permission?
             |
             v
createFileServer(..., root, ...)  -> factory validates the contract
             |
             v
server.start()                    -> begins serving HTTP
```

Separately checking `exists`, `isDirectory`, and `isReadable` in order is useful when you want **specific error messages**; technically, `Files.isDirectory(root) == true` also implies it was verified as an existing directory at check time. Do not rely on this checklist as a sole security control if the filesystem can change concurrently.

### Differences between `toAbsolutePath()`, `normalize()`, and `toRealPath()`

| `Path` API | Accesses filesystem to verify? | Purpose |
| --- | --- | --- |
| `toAbsolutePath()` | Does not necessarily verify target existence | Converts a relative path into an absolute location using the filesystem/working directory. |
| `normalize()` | No; operates primarily on name elements | Removes redundant syntactic `.` and `..` elements. |
| `toRealPath()` | **Yes**; normally requires target existence and can throw `IOException` | Determines the real path, resolves symbolic links by default, and returns a normalized absolute path. |

Example when you want to know the **actual directory selected**:

```java
Path configured = Path.of("public").toAbsolutePath().normalize();
Path actual = configured.toRealPath(); // throws IOException if it cannot be resolved
System.out.println("Configured: " + configured);
System.out.println("Actual: " + actual);
```

You do not need to call `toRealPath()` just to satisfy `isAbsolute()`: `toAbsolutePath()` already handles that. However, `toRealPath()` is helpful when inspecting symbolic links or the resolved location after normalization. If the real path does not lie inside the data area you intended to share, **stop** and pick another directory; knowing the real path does not automatically create safe authorization.

## 4. Complete Java example: validating `rootDirectory` before start

This example accepts a directory from the command-line arguments, defaulting to `public`, and clearly reports when any of the four conditions is missing. It binds to `127.0.0.1` with port `0` so the OS picks an available port, then prints the actual port. Run it in a terminal with interactive stdin because the program waits for Enter to stop.

Save as `RootDirectoryDemo.java`:

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;

public class RootDirectoryDemo {
    private static Path checkedRoot(String configured) {
        // Software may receive "public" from config; it must be normalized.
        Path root = Path.of(configured).toAbsolutePath().normalize();

        if (!root.isAbsolute()) {
            throw new IllegalArgumentException(
                    "rootDirectory must be an absolute path: " + root);
        }
        if (!Files.exists(root)) {
            throw new IllegalArgumentException(
                    "rootDirectory does not exist: " + root);
        }
        if (!Files.isDirectory(root)) {
            throw new IllegalArgumentException(
                    "rootDirectory is not a directory: " + root);
        }
        if (!Files.isReadable(root)) {
            throw new IllegalArgumentException(
                    "rootDirectory is not readable: " + root);
        }
        return root;
    }

    public static void main(String[] args) throws IOException {
        String configured = args.length > 0 ? args[0] : "public";
        Path root = checkedRoot(configured);
        InetSocketAddress address = new InetSocketAddress("127.0.0.1", 0);

        // Factory still re-checks the conditions; server is not yet started.
        HttpServer server = SimpleFileServer.createFileServer(
                address, root, OutputLevel.INFO);

        server.start();
        int port = server.getAddress().getPort();
        System.out.println("Serving directory: " + root);
        System.out.println("Address: http://127.0.0.1:" + port + "/");
        System.out.println("Press Enter to stop...");

        try {
            System.in.read();
        } finally {
            server.stop(0);
        }
    }
}
```

### Preparation and execution

Create a `public` directory containing `hello.txt` in the **working directory**. If you are writing a demo program that actively creates test data, you can create the directory/file in Java:

```java
Path root = Files.createDirectories(Path.of("public"));
Files.writeString(root.resolve("hello.txt"), "Hello from Java!");
```

This is a **standalone preparation snippet**; create the directory and file before running `RootDirectoryDemo`. Do not place this snippet inside `checkedRoot`, because `checkedRoot`'s job is to detect and report misconfigured paths.

Compile and run on JDK 18 or later:

```bash
javac RootDirectoryDemo.java
java RootDirectoryDemo
```

For a different path, pass it to the program:

```bash
java RootDirectoryDemo public
```

If the printed port is, say, `51234` (the actual value is chosen by the OS and may differ), use:

```bash
curl -i http://127.0.0.1:51234/hello.txt
curl -I http://127.0.0.1:51234/hello.txt
```

`GET` reads the file contents; `HEAD` returns headers without sending a body. When the URL path points to a directory, the handler can output an HTML directory listing. For methods other than `GET` and `HEAD`, the file handler returns `405 Method Not Allowed`. Press Enter in the Java terminal to run `server.stop(0)`. If stdin is already closed (as in some automated runners), the program may exit immediately; when writing automated tests, use another lifecycle control mechanism.

There are two layers of validation here: `checkedRoot` reports a clear message, while `SimpleFileServer.createFileServer` enforces the contract when the factory creates the server. The second check cannot be bypassed.

## 5. Diagnosing `rootDirectory` errors by symptom

| Input or symptom | Cause | How to handle |
| --- | --- | --- |
| `Path.of("public")` passed straight to factory | Usually a **relative path**. | Use `toAbsolutePath().normalize()` and verify the resulting location. |
| `Path.of("missing").toAbsolutePath()` | Absolute path, but directory does not exist yet. | Create the test directory in the right place or fix the config value; do not assume the factory creates it. |
| `Path.of("hello.txt").toAbsolutePath()` | Path exists but is a regular file. | Choose the parent directory containing the files to be served. |
| Directory exists on disk but `Files.isReadable(root) == false` | JVM process lacks read permission, or access cannot be determined. | Verify the account running Java, ACLs/permissions, and parent directory permissions. |
| `rootDirectory == null` | Violates non-null contract. | Configure an actual value; the factory throws `NullPointerException`. |
| Valid directory, but `createFileServer(...)` fails binding port | I/O error initializing HTTP server, not a path error. | Inspect `UncheckedIOException` and its root cause; choose an unused port, e.g. `0`. |
| Server initializes fine, but `GET /hello.txt` cannot be read | Subfile missing/permissions changed, URL points to wrong file, or filesystem state changed. | Check actual contents under root and access permissions at request time. |

The Javadoc specifies `IllegalArgumentException` for **the four directory conditions**, `NullPointerException` for null arguments, and `createFileServer(...)` can also throw `UncheckedIOException` on I/O errors. Do not catch all exceptions and print a generic "invalid directory" message, as that hides port or network resource errors.

### The working directory trap

Suppose `hello.txt` actually resides in `D:/project/site/public`, but the Java program is launched from `D:/project`. When you write:

```java
Path root = Path.of("public").toAbsolutePath().normalize();
```

the result is `D:/project/public`, **not** `D:/project/site/public`. If the application runs from an IDE, the working directory may be determined by the Run/Debug configuration.

To find out which directory the JVM is using, the application can print:

```java
System.out.println("Working directory = " + Path.of("").toAbsolutePath());
System.out.println("Configured root    = " + root);
```

Do not fix this by blindly adding `../` until it works. Confirm the working directory, then choose an explicit path or use an environment-specific path configuration.

## 6. Safety rules when choosing a root directory

`SimpleFileServer` is designed **solely for testing, development, and debugging**. The four root conditions are API requirements for initialization, **not a check that the data is safe to expose publicly**. An absolute, existing, readable directory can still contain private documents.

1. **Choose only a directory dedicated to test content**, such as `public` with a few sample files. Avoid choosing a home directory, drive root, source code, config files, private keys, tokens, or customer data.
2. **Restrict binding to loopback** such as `127.0.0.1` when only local execution is needed. Binding to `0.0.0.0` can allow other machines to connect if network and firewall rules permit.
3. **Inspect symbolic links, junctions, or mount points** if the directory might be controlled by others. `toAbsolutePath().normalize()` does not verify the real target; you can inspect `toRealPath()` and evaluate the target data area. Never assume a clean path string guarantees safe data.
4. **Data and permissions can change while the server is running.** `Files.exists`/`Files.isReadable` checks are valid only at the time of the call. Do not treat their results as long-term security proof or permanent access guarantees.
5. **Distinguish reading the directory from reading individual files:** having read permission on the root does not guarantee every subfile is readable; when testing, verify actual requests you intend to serve.

For programs requiring HTTPS, authentication, authorization, and production operations, design an appropriate HTTP server and enforce access control at the application/system layers. `SimpleFileServer` is a minimal tool for sharing static files in controlled environments.

## 7. Hands-on exercises and self-check questions

**Practice:** create a `public` directory and a `public/hello.txt` file, then test each of the following paths in `RootDirectoryDemo`. Observe at which step `checkedRoot` catches the error and why.

| Test | Configured value | Expected result |
| --- | --- | --- |
| A | `public` when directory exists and is readable | Converts to absolute path, creates server, and runs. |
| B | `missing` when directory does not exist | Reports that it does not exist. |
| C | `public/hello.txt` | Reports that it is not a directory. |
| D | `public/./sub/..` when `public` exists | `normalize()` syntactically resolves it to `public`'s path. |
| E | A directory intentionally denied read permission to the JVM | Reports unreadable when the check detects it; permission behavior depends on OS and user account. |

Then intentionally pass `Path.of("public")` **directly** into `SimpleFileServer.createFileHandler(...)` in a standalone snippet; compare the exception with passing `Path.of("public").toAbsolutePath().normalize()` when the directory exists. Use test directories and files only; do not alter permissions on important directories on your machine.

Questions:

1. Why does `Path.of("public")` fail to meet the requirements to be passed directly into `createFileServer()`?
2. Which two different conditions do `isAbsolute()` and `Files.exists()` check?
3. If a path points to a readable regular file, will the factory accept it? Why?
4. Why does `Files.isReadable(root) == true` not guarantee that future HTTP requests will always succeed?
5. Does `toAbsolutePath().normalize()` make a directory appear on disk? How does `toRealPath()` differ?
6. With the exact same configuration string `public`, why might running the program from an IDE and from a terminal pick two different directories?
7. Which exceptions are documented for an invalid root, a null argument, and an I/O error during server creation?
8. Why is choosing a readable directory still insufficient for evaluating safety when sharing over HTTP?

## Official references

- [Oracle JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): the two factory methods taking `rootDirectory`, the four conditions, exceptions, and file-serving scope.
- [Oracle JDK 27 — `Path`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html): `isAbsolute`, `toAbsolutePath`, `normalize`, `toRealPath`.
- [Oracle JDK 27 — `Files`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): `exists`, `isDirectory`, `isReadable`, `createDirectories`, and limitations of permission checks.
- [Oracle JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): address, port, start/stop, and server configuration.
- [Oracle JDK 18 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): comparison with the original contract of the API introduced in Java 18.
