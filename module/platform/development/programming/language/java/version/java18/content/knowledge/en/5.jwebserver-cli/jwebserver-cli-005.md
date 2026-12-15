# Selecting the Port with `-p` or `--port` and Diagnosing Port-Already-in-Use Errors

## 1. HTTP Port of Simple Web Server

Starting from **Java 18**, the JDK provides the **Simple Web Server** tool via the `jwebserver` command to serve static resources during development, testing, and debugging. This feature continues to be supported on modern JDKs, including JDK 27.

Every HTTP server needs an address and a port to accept connections. With `jwebserver`, the default port is **`8000`**. You can change it using the short option **`-p`** or the long option **`--port`**:

```sh
jwebserver -p 8080
```

Equivalent:

```sh
jwebserver --port 8080
```

Both commands instruct Simple Web Server to listen on TCP port `8080`, while the other options keep their default values. When the server starts successfully, the terminal prints the actual address and port along with the URL to access.

> **Scope:** `jwebserver` serves static files over HTTP/1.1, suitable for development, testing, and debugging. The tool does not provide HTTPS, HTTP/2, authentication, or dynamic web business logic processing; do not use it as a production server.

## 2. Syntax and How to Choose a Port

Main syntax of the tool:

```text
jwebserver [-b bind-address] [-p port] [-d directory]
           [-o none|info|verbose] [-h] [-version]
```

| Option | Meaning | Default |
| --- | --- | --- |
| `-p`, `--port` | TCP port that the HTTP server listens on. | `8000` |
| `-b`, `--bind-address` | Network address the server binds to. | Loopback: `127.0.0.1` or `::1` |
| `-d`, `--directory` | Root directory for serving static resources. | Current working directory |
| `-o`, `--output` | Request logging level. | `info` |

The port value is passed immediately after the option, typically as a decimal integer. Examples:

```sh
# Port 8080:
jwebserver -p 8080

# Port 8181 with long option name:
jwebserver --port 8181

# Specify bind address, port, and served directory:
jwebserver -b 127.0.0.1 -p 8080 -d ./public
```

Port `8000` is not the browser's default HTTP port. When a URL omits the port, HTTP normally defaults to port `80`; therefore, you must use a URL with the chosen port, such as `http://127.0.0.1:8080/`.

### 2.1. Choosing an appropriate port

When developing on a personal machine, ports such as `8000`, `8080`, or `8181` are usually easy to use and do not require special privileges on common operating systems. Check whether another application is already using the intended port.

Some practical guidelines:

- Use an easily recognizable port and document it in your run command, docs, or dev script.
- If running multiple servers simultaneously, assign a different port to each server.
- Avoid low-numbered ports that require special privileges on the OS, unless you clearly understand the requirements and necessary permissions.
- Do not assume a port is always free just because a previous run succeeded; another application may have started listening since then.
- If the desired port is in use, pick another port or stop the exact process occupying it.

TCP ports range from `0` to `65535`; the value `0` is often used at the socket layer to ask the OS to pick an ephemeral port. For this CLI practice, choose a specific port such as `8000`, `8080`, or `8181` for readable URLs and easy testing. Do not habitually reuse another service's port number without checking for conflicts.

### 2.2. Distinguishing server port from client port

When a browser accesses `http://127.0.0.1:8080/`:

- `8080` is the port the server is listening on.
- The browser automatically uses a temporary source port for the TCP connection.
- That temporary source port is not the port you pass via `-p`.

Therefore, you do not need to—and should not—fix the browser's client port to configure `jwebserver`. The `-p` option controls the **server-side** port.

## 3. Running the Server with a Chosen Port

### 3.1. Example with port 8080

Suppose you have the directory:

```text
demo/
└── public/
    ├── index.html
    └── style.css
```

From the parent directory of `public`, run:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

If successful, the server displays information similar to:

```text
Serving /path/to/demo/public and subdirectories on 127.0.0.1 port 8080
URL http://127.0.0.1:8080/
```

The actual absolute path and log output may differ depending on the OS and JDK version. Use the URL printed by the terminal. Open `http://127.0.0.1:8080/` in your browser.

Verify from a second terminal:

```sh
# View HTTP status, headers, and body:
curl -i http://127.0.0.1:8080/

# Check a sub-resource:
curl -I http://127.0.0.1:8080/style.css
```

While the server is running, the first terminal logs requests at the `info` level. Press **Ctrl+C** in that terminal to stop the server.

### 3.2. Using another port when running side by side

If another server is already using port `8080`, you can pick `8181`:

```sh
jwebserver -b 127.0.0.1 -p 8181 -d ./public
```

Access:

```text
http://127.0.0.1:8181/
```

Two processes can serve different websites on the same machine if they bind to non-conflicting addresses/ports. When using the same bind address and port, typically only one process can listen on that endpoint.

### 3.3. Using long option names

The following command has the same meaning as the first example:

```sh
jwebserver --bind-address 127.0.0.1 --port 8080 --directory ./public --output info
```

The long form is helpful when reading scripts because the option names describe their intent more clearly. The short form is usually convenient when typing directly in a terminal.

### 3.4. When running via the Java module

Simple Web Server can also be launched via the `jdk.httpserver` module:

```sh
java -m jdk.httpserver -p 8080
```

Place `-p 8080` **after the module name** so the argument is passed to the Simple Web Server program. If you write `java -p 8080 -m jdk.httpserver`, the Java launcher interprets `-p` as the `--module-path` option, not the HTTP port.

## 4. Understanding Port-Already-in-Use Errors

A common scenario is running:

```sh
jwebserver -p 8080
```

but the server cannot bind the port. The error message may contain text such as:

```text
java.net.BindException: Address already in use
```

The core message is that **the address/port the server wants to listen on could not be bound**. Common causes:

1. Another `jwebserver` session is still running on the same address and port.
2. Another application such as a web server, IDE, container, or frontend dev process already occupies the port.
3. Another process bound to a wildcard address, causing a conflict with the specific address the server wants to use.
4. You restarted the server in another terminal and forgot to stop the previous session.

### 4.1. Why can two servers on the same port conflict?

A TCP endpoint is identified by an IP address and a port. If two processes try to listen on the same endpoint simultaneously, the OS usually rejects the later bind attempt. A case where a process binds a wildcard like `0.0.0.0` can affect binding on a specific IPv4 address of the same machine.

Example:

```text
Server A: 127.0.0.1:8080  -> listening
Server B: 127.0.0.1:8080  -> conflict
```

If Server A is running on port `8080`, you can let A continue and run B on port `8181`:

```sh
jwebserver -p 8181
```

Binding to a different IP address can create a separate endpoint in some configurations, though it requires understanding network interfaces and wildcard binds. For ordinary practice, choosing a different port is the simplest approach.

## 5. Finding the Process Occupying the Port

First, identify the exact port causing the error. The examples below inspect port `8080`. These commands only read socket states and process info; they do not stop any application.

### 5.1. Windows PowerShell

You can use `Get-NetTCPConnection` to find connections in the listening state:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

The `OwningProcess` column is the PID of the process owning the socket. Look up the process name using the PID found:

```powershell
Get-Process -Id 1234
```

Replace `1234` with the actual PID. If the `Get-NetTCPConnection` cmdlet is unavailable in your environment, you can use:

```powershell
netstat -ano -p TCP | findstr ":8080" | findstr "LISTENING"
```

The last column of `netstat -ano` output is the PID. Inspect the PID with `Get-Process` before deciding what action to take.

### 5.2. Linux

Use `ss` to view TCP sockets listening on the port:

```sh
sudo ss -ltnp 'sport = :8080'
```

The columns show state, local address/port, and process info (if current permissions allow viewing it). You can omit `sudo` if process info is already fully displayed for the current account:

```sh
ss -ltnp 'sport = :8080'
```

If the system lacks `ss`, you can inspect with `lsof` if installed:

```sh
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

### 5.3. macOS

On macOS, `lsof` is usually available:

```sh
lsof -nP -iTCP:8080 -sTCP:LISTEN
```

If process info is missing due to permission restrictions, try running with appropriate privileges:

```sh
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

The output typically shows the process name, PID, and listening socket.

### 5.4. Reading the output before acting

| Information | What to determine |
| --- | --- |
| Local address | Is the process bound to `127.0.0.1`, `::1`, a specific IP, or a wildcard? |
| Local port | Is it indeed port `8080` that you want to use? |
| PID | Which process owns the socket? |
| Process name | Is it an old `jwebserver` session, IDE, web server, or another service? |
| State | Is it `LISTEN`/`LISTENING`? |

From the port number alone, you cannot conclude which process is safe to stop. Identify the PID and application name, then verify whether you have permission and actually intend to stop that application.

## 6. Resolving Port-Already-in-Use Errors

After identifying the process, pick the appropriate resolution:

### Case A: an old jwebserver session is still running

If it is in a terminal you opened earlier, switch to that terminal and press **Ctrl+C**. Then run your desired command again:

```sh
jwebserver -p 8080
```

This is the proper way to stop a server session you started interactively.

### Case B: the process belongs to another application you need to keep

There is no need to stop that application. Choose a different port for Simple Web Server:

```sh
jwebserver -p 8181
```

Use the new URL, e.g., `http://127.0.0.1:8181/`. If port `8181` is also busy, inspect it with the same procedure or pick another unused port.

### Case C: the process belongs to a service you manage

Use the normal stop mechanism of that application/service itself, such as the Stop button in your IDE, the project's server stop command, or the OS service manager. After stopping it, recheck the LISTEN state before running `jwebserver`.

Do not terminate a PID solely because it occupies a port. The PID might belong to a system service, another one of your apps, or a shared process. Only stop a process after confirming its owner and understanding the impact of the action.

### Case D: cannot free the port

If you lack permission to stop the process, or the port is managed by a shared service, choose another port within your allowed range. There is no need to alter system configuration just to complete a static file test.

## 7. Distinguishing Common Network Messages

Not every startup failure means the port is occupied.

| Message/symptom | Possible meaning | How to check |
| --- | --- | --- |
| `Address already in use` | The address/port to bind is conflicting. | Find the LISTEN socket and PID using OS tools. |
| `Cannot assign requested address` | The specified bind address does not belong to an existing network interface or cannot currently be assigned to the machine. | Check the machine's IP addresses; try an appropriate loopback address or an address assigned to a network interface. |
| `Permission denied` or `Access is denied` | The process lacks permission to bind the address/port or is blocked by system policy. | Check port, permissions, and policies; try a typical dev port like `8080`. |
| `UnknownHostException` or name resolution error | Hostname-style bind address cannot be resolved. | Check the name/address and try an explicit loopback address. |
| Server starts but browser fails to connect | URL has wrong host/port, server bound to a different address, or server stopped. | Read the URL in the log, verify LISTEN, and use the exact address. |
| HTTP `404 Not Found` | Connection to server succeeds, but the resource is not in the document root. | Check `-d` and URL path; this is not a port conflict error. |
| HTTP `405` or `501` on write methods | That method is not supported by Simple Web Server as a data-writing API. | Use `GET`/`HEAD` or an appropriate backend for dynamic business logic. |

Distinguishing **startup bind errors** from **post-connection HTTP errors** helps narrow down causes faster. `Address already in use` occurs before the server is ready to serve; `404` is a response from a server that has already received the request.

## 8. Verifying After Resolution

After picking a new port or freeing the old port, run again:

```sh
jwebserver -b 127.0.0.1 -p 8181 -d ./public -o info
```

Confirm the terminal displays the address and port `8181`. In a second terminal:

```sh
curl -i http://127.0.0.1:8181/
```

On Windows PowerShell, you can test TCP connectivity before sending HTTP:

```powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8181
```

When `TcpTestSucceeded` is `True`, a TCP connection to that address/port succeeds. This does not yet prove the HTTP content is right; continue using a browser or `curl -i` to verify status and body.

If you want to verify the old port has been freed, rerun the OS command to list LISTEN sockets. Do not rely solely on the old terminal being closed; another process might have started using that port.

## 9. Self-Check Exercises

1. Run `jwebserver` without arguments and note the default port. Then run with `-p 8080` and compare the URLs.
2. Rewrite the same command using `--port`. Explain why both forms have the same effect.
3. Launch a `jwebserver -p 8080` session, leave it running, then open a second terminal and run the same command again. Observe the bind error.
4. Use the appropriate OS tool to find the PID listening (LISTEN) on port `8080`. Identify the process name without stopping it.
5. Keep the first server running on `8080` and run a second server on `8181`. Access both URLs and explain why both servers can operate simultaneously.
6. Compare the `Address already in use` message with the HTTP `404 Not Found` response. At what stage does each error occur?

**Completion criteria:** you can choose a port with `-p`/`--port`, read URLs with ports, recognize bind errors, find LISTEN processes using OS tools, verify PIDs before taking action, and re-verify the server after changing the port.

## 10. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): `-p`/`--port` syntax, default values, and launching Simple Web Server.
- [Oracle Java SE 27 — Module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module providing the simple HTTP server tool in the JDK.
- [Java SE 27 API — BindException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/BindException.html): meaning of the error when a socket cannot bind to an address/port due to conflict.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): origin of Simple Web Server from Java 18.
