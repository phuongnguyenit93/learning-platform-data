# Launching with `jwebserver` or `java -m jdk.httpserver` and Checking Help for the Right JDK

## 1. Objectives and Scope

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command to quickly serve static resources during development, testing, and debugging. The feature was introduced through **JEP 408** and remains documented in Java SE 27. There are **two official ways to launch it**:

```sh
jwebserver
```

or:

```sh
java -m jdk.httpserver
```

Both approaches use the Simple Web Server belonging to the **`jdk.httpserver`** module. This lesson focuses on **selecting the right JDK, reading help and version info, running the server with both commands, understanding argument placement, and verifying results**. The examples prioritize binding to loopback for use on a development machine.

> **Usage limitation:** this is a server for static resources, supporting only HTTP/1.1 over HTTP for GET and HEAD requests. It does not provide HTTPS, HTTP/2, authentication, dynamic web business logic processing, or a production deployment solution.

## 2. Verifying the JDK Actually Being Used

The prerequisite is **JDK 18 or later** containing the `jdk.httpserver` module. Before typing the startup command, check:

```sh
java --version
java --list-modules
java --describe-module jdk.httpserver
```

- `java --version` prints the version of **the java command selected by the shell**.
- `java --list-modules` lists the observable modules of the runtime image; look for the line starting with `jdk.httpserver`, such as `jdk.httpserver@27` on a JDK 27 installation with version metadata.
- `java --describe-module jdk.httpserver` describes that specific module without starting the server. If the system reports that the module is not found, the invoked runtime may be missing the module or belong to an unsuitable JDK.

**Note when multiple JDKs are installed:** the `JAVA_HOME` variable may point to one version while the `java` and `jwebserver` executables on `PATH` belong to another version. The shell resolves commands based on its command lookup rules, rather than automatically using `JAVA_HOME`.

### 2.1. Windows PowerShell

```powershell
Get-Command java -All
Get-Command jwebserver -All

# Use where.exe, do not confuse with PowerShell's 'where' alias.
where.exe java
where.exe jwebserver

java --version
jwebserver --version
```

The first two lookup commands help identify multiple Java installations appearing on `PATH`. To pin a version, invoke the executable under the specific JDK directory you identified:

```powershell
# Use when JAVA_HOME already points accurately to the desired JDK.
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\jwebserver.exe" --version
& "$env:JAVA_HOME\bin\java.exe" -m jdk.httpserver --help
```

In PowerShell, the `&` operator invokes the executable at the quoted path, even when the path contains spaces.

### 2.2. Linux/macOS

```sh
command -v java
command -v jwebserver

java --version
jwebserver --version

# If JAVA_HOME is properly set:
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/jwebserver" --version
"$JAVA_HOME/bin/java" -m jdk.httpserver --help
```

The `command -v` command shows how the shell resolves an executable. Right after modifying `PATH`, open a new terminal or refresh the shell's command cache to be sure you are using the new installation.

### 2.3. If the runtime does not contain the module

A minimally built runtime image might not include the `jdk.httpserver` module even though `java` runs normally. In that case, running `java -m jdk.httpserver` will not work. Check `java --list-modules`, then choose a JDK that contains the module rather than assuming every Java runtime ships with it.

## 3. Java Launcher Help and Simple Web Server Help Are Two Different Things

The following commands **only display information and exit**, without starting an HTTP server:

```sh
# Help and version of the jwebserver tool:
jwebserver --help
jwebserver --version

# Help and version of the server invoked via module:
java -m jdk.httpserver --help
java -m jdk.httpserver --version

# Help and version of the Java launcher:
java --help
java --version
```

| Command | Target queried |
| --- | --- |
| `jwebserver --help` | Syntax and parameters of the Simple Web Server tool found on `PATH`. |
| `java -m jdk.httpserver --help` | Syntax of Simple Web Server in **the JDK selected by the java command**. |
| `java --help` | Syntax of the **Java launcher**, including `-m`, `--module`, and JVM options. |
| `jwebserver --version` | Version information for `jwebserver`. |
| `java -m jdk.httpserver --version` | Version information for Simple Web Server when invoked via module. |
| `java --version` | Version of the selected Java launcher/runtime. |

If the two ways of invoking Simple Web Server display different versions or options, recheck the executable paths. In many cases, the JDK selected via `jwebserver` differs from the one selected via `java`.

### 3.1. `jwebserver` options still applicable on modern JDKs

According to the Oracle Java SE 27 documentation:

```text
jwebserver [-b bind-address] [-p port] [-d directory]
           [-o none|info|verbose] [-h] [-version]
```

| Option | Effect | Default |
| --- | --- | --- |
| `-h`, `-?`, `--help` | Displays help and exits. | — |
| `-version`, `--version` | Displays version information and exits. | — |
| `-b`, `--bind-address` | Selects the address to listen on. | Loopback: `127.0.0.1` or `::1`. |
| `-p`, `--port` | Selects the HTTP port. | `8000`. |
| `-d`, `--directory` | Selects the root resource directory. | Current working directory. |
| `-o`, `--output` | Log level: `none`, `info`, `verbose`. | `info`. |

You should inspect `--help` of the JDK actually being executed because command-line syntax is a contract of **the actual tool and version**, rather than mechanically applying examples read from another Java version.

## 4. First Method: Running Directly with `jwebserver`

Create a sample directory:

```text
demo/
└── public/
    ├── index.html
    └── style.css
```

In `demo/public/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Test jwebserver</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <h1>Simple Web Server is running!</h1>
</body>
</html>
```

In `demo/public/style.css`:

```css
body {
  font-family: system-ui, sans-serif;
  margin: 2rem;
}
```

From the `demo` directory in your terminal, run:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

Explanation:

- `-b 127.0.0.1` listens only on the IPv4 loopback address, suitable for learning and testing on a single machine.
- `-p 8080` changes the port from the default `8000`.
- `-d ./public` serves only the `public` directory and its subdirectories, resolved from the **current working directory of the terminal**.
- `-o info` prints HTTP request logs to the terminal when accessed.

After starting successfully, the tool prints information about the served directory, address, port, and URL. Example message format (actual path varies per machine):

```text
Serving /path/to/demo/public and subdirectories on 127.0.0.1 port 8080
URL http://127.0.0.1:8080/
```

Open **http://127.0.0.1:8080/** in a browser. The `index.html` file is served, and the `/style.css` path is mapped to `demo/public/style.css`. The server runs in the foreground in the terminal; press **Ctrl+C** to stop it.

If no arguments are passed:

```sh
jwebserver
```

The server uses the **current working directory**, listens on **loopback**, on port **8000**. This command is quick to test, but may accidentally serve files from a broader directory than intended; it is best to specify `-d` explicitly during practice.

## 5. Second Method: Running with `java -m jdk.httpserver`

After stopping the server from section 4, stay in the same `demo` directory and run:

```sh
java -m jdk.httpserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

Equivalent long form:

```sh
java --module jdk.httpserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

`-m` is a **Java launcher** option used to launch the main class of a module that has a program entry point. In this case, the `jdk.httpserver` module contains the Simple Web Server entry point. **There is no need to write, compile Java classes, or package a separate JAR**.

### 5.1. Argument order determines which component receives the option

```text
java [JVM/launcher options] -m jdk.httpserver [Simple Web Server options]
```

For the Java launcher, `-p` is shorthand for **`--module-path`**, whereas for Simple Web Server, `-p` is the **HTTP port**. Therefore:

```sh
# CORRECT: server receives port 8080:
java -m jdk.httpserver -p 8080

# UNINTENDED: Java launcher interprets -p as module path:
java -p 8080 -m jdk.httpserver

# CORRECT: server help:
java -m jdk.httpserver --help

# Java launcher help, not server help:
java --help
```

Similarly, `java --version -m jdk.httpserver` does **not** check the server version: the launcher processes `--version` and exits. Use `java -m jdk.httpserver --version` to query the right program.

### 5.2. Pinning the same JDK for both invocation methods

Windows PowerShell example, when `JAVA_HOME` points to the desired JDK:

```powershell
& "$env:JAVA_HOME\bin\jwebserver.exe" --help
& "$env:JAVA_HOME\bin\java.exe" -m jdk.httpserver --help

# Run each command separately, stopping the first before running the second:
& "$env:JAVA_HOME\bin\jwebserver.exe" -p 8080 -d "./public"
& "$env:JAVA_HOME\bin\java.exe" -m jdk.httpserver -p 8080 -d "./public"
```

Similar example on Linux/macOS:

```sh
"$JAVA_HOME/bin/jwebserver" -p 8080 -d "./public"
# Stop the previous command with Ctrl+C, then:
"$JAVA_HOME/bin/java" -m jdk.httpserver -p 8080 -d "./public"
```

Two servers binding to the same address and port **cannot run simultaneously**. When testing, start and stop them one after another to avoid port-already-in-use errors.

## 6. Verifying HTTP Responses and Comparing Both Launch Methods

Keep one terminal running the server, and open a second terminal:

```sh
# View HTTP status, headers, and HTML:
curl -i http://127.0.0.1:8080/

# Verify HEAD returns no body:
curl -I http://127.0.0.1:8080/style.css

# Test a missing resource:
curl -i http://127.0.0.1:8080/unknown.html
```

If using **Windows PowerShell 5.1**, type `curl.exe` instead of `curl` to invoke the curl program (since `curl` may be an alias for `Invoke-WebRequest`).

| Test | Expected result |
| --- | --- |
| `GET /` | `200 OK`, body is the HTML page content. |
| `HEAD /style.css` | `200 OK`, returns headers without a body. |
| `GET /unknown.html` | `404 Not Found`. |
| Sending HTTP requests with `-o info` | Server terminal prints request logs. |
| Pressing `Ctrl+C` | Server stops; if no other process takes over, the port no longer serves HTTP. |

For a fair comparison, use the same JDK version, working directory, `-b`, `-p`, `-d`, `-o`, and file contents. Stop one launch method, start the other, and send the same three requests again. The HTML/CSS results will be identical because both methods invoke the exact same Simple Web Server.

## 7. Troubleshooting When Commands Do Not Behave as Expected

| Symptom | Cause and resolution |
| --- | --- |
| `jwebserver` not found | Check `PATH`, `Get-Command`, or `command -v`; try the executable under `bin` of the target JDK. |
| `java --version` differs from the expected JDK | Check which directory the `java` command is resolved from; fix `PATH` or use an absolute path. |
| `java -m jdk.httpserver` reports module not found | Confirm JDK 18+ and run `java --list-modules`; a minimal runtime image may lack the module. |
| The two invocations report different versions | `java` and `jwebserver` may point to two different JDKs; check the executable path of each command. |
| `java -p 8080 -m jdk.httpserver` errors | Place `-p` after the module: `java -m jdk.httpserver -p 8080`. |
| `java --help` lacks server options | That is launcher help; use `java -m jdk.httpserver --help`. |
| Unable to bind port `8080` | Stop the process occupying the port or choose another port such as `8181`. |
| Receiving `404` or seeing a directory listing | Check the path after `-d`, the current terminal directory, and the `index.html` file. |
| Cannot access from another machine | By default it only listens on loopback; determine whether binding to another network interface is actually needed. |

### Note on network scope

When developing on a single machine, use `-b 127.0.0.1`. The `-b 0.0.0.0` option makes the server listen on **all IPv4 interfaces**, allowing other machines on the network to connect if the firewall permits. Only use this in a trusted test network and inspect the entire contents of the `-d` directory, as the tool does not provide HTTPS or authentication. If a directory lacks an index file, Simple Web Server can also display a file listing for testing convenience.

## 8. Self-Check Exercises

1. Record the outputs of `java --version`, `jwebserver --version`, and `java -m jdk.httpserver --version`. Explain when they can differ.
2. Open `jwebserver --help` and then `java -m jdk.httpserver --help`, and verify the `-b`, `-p`, `-d`, and `-o` options.
3. Create a `public/index.html` page and run both commands sequentially with the same port. Use `curl -i` to compare HTTP status and response content.
4. Run `java -m jdk.httpserver -p 8181 -d ./public`, then explain why you should not use `java -p 8181 -m jdk.httpserver`.
5. Find the actual paths of both executables on your operating system. When multiple JDKs are present, propose a way to pin both commands to the same installation.

**Passing criteria:** you know how to invoke the right executable, verify the presence of `jdk.httpserver`, distinguish launcher help from tool help, run both methods with the same options, and verify the server via HTTP.

## 9. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): CLI and module launch methods, official parameters, HTTP behavior.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): meaning of `-m`/`--module`, `-p`/`--module-path`, `--list-modules`, `--describe-module`.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): introduction of the feature in Java 18.
