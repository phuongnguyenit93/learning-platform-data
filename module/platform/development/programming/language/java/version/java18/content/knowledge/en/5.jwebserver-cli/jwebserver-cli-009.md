# Reading the Startup Message to Confirm the Served Address, Port, and Absolute Path

## 1. Why Read the Startup Message?

Starting from **Java 18**, the JDK provides the **Simple Web Server** tool via the `jwebserver` command to serve static resources during development, testing, and debugging. This tool remains supported on modern JDKs, including JDK 27.

Upon successful startup, `jwebserver` prints a message to **`System.out`**. The message tells you:

- The local address the server is listening on.
- The absolute path of the directory being served.
- The port the server uses.
- The URL to access the server.

Example when running with defaults:

```sh
jwebserver
```

Illustrative message per the Oracle Java SE 27 documentation:

```text
Binding to loopback by default. For all interfaces use "-b 0.0.0.0" or "-b ::".
Serving /cwd and subdirectories on 127.0.0.1 port 8000
URL http://127.0.0.1:8000/
```

Do not treat these lines as decorative messages. They are immediate proof to verify that the server has started and **is serving the exact address, port, and directory you intended**.

> **Scope:** Simple Web Server only serves static files over HTTP/1.1, suitable for development, testing, and debugging. The tool does not provide HTTPS, HTTP/2, authentication, or dynamic web business logic processing; do not use it as a production server.

## 2. Reading Each Line in the Startup Banner

The startup message typically has three key lines. Each line carries its own meaning.

### 2.1. The Binding line: info about default loopback

```text
Binding to loopback by default. For all interfaces use "-b 0.0.0.0" or "-b ::".
```

This line appears in the default startup example and explains that the server uses **loopback** if you do not specify a bind address:

- IPv4 loopback: `127.0.0.1`.
- IPv6 loopback: `::1`.
- `0.0.0.0` and `::` are wildcard addresses, used when you want to listen on the corresponding interfaces.

This is an explanation of the default configuration and how to broaden the bind. Read the next **Serving** line to find out the actual address the process bound to. If you pass `-b` explicitly, the message content may differ or omit the default loopback reminder.

### 2.2. The Serving line: actual directory, address, and port

```text
Serving /cwd and subdirectories on 127.0.0.1 port 8000
```

This line is the most important part for verifying configuration. It can be broken into three components:

| Component | Example | Interpretation |
| --- | --- | --- |
| Absolute path | `/cwd` | Root directory the server is serving. |
| Local address | `127.0.0.1` | Bind address the server is listening on. |
| Port | `8000` | TCP port the server uses to accept connections. |

The phrase **`and subdirectories`** indicates that the server serves that directory tree along with its subdirectories. For example, if the root is `/workspace/site`, the file `/workspace/site/assets/app.css` can be requested via the URL path `/assets/app.css`.

The path in the `Serving` line is an **absolute path**, no longer dependent on how you wrote a relative path on the command line. This is a direct way to catch when the server is running from the wrong CWD or was passed the wrong `-d` value.

On Windows, the path may look like:

```text
Serving C:\Projects\demo\public and subdirectories on 127.0.0.1 port 8080
```

On Linux/macOS, the path usually looks like:

```text
Serving /home/dev/demo/public and subdirectories on 127.0.0.1 port 8080
```

The example paths only illustrate the format. Your machine will show the actual location.

### 2.3. The URL line: suggested address to open with a client

```text
URL http://127.0.0.1:8000/
```

This line provides the URL for you to open in a browser or send HTTP requests to. Its structure includes:

- `http://`: HTTP protocol.
- `127.0.0.1`: host/address the client uses to connect.
- `:8000`: server port.
- `/`: root path of the document root.

If you change the port with `-p 8080`, the URL reflects the new port. If bound to IPv6 loopback, the URL may take the form `http://[::1]:8000/`; IPv6 addresses in URLs must be enclosed in square brackets.

**Use the printed URL as your starting point**, then append resource paths as needed, such as `/assets/app.css` or `/data/sample.json`.

## 3. Reading the Message When Passing Custom Options

The message is not only useful for the default configuration. You can use it to verify the arguments you passed.

Suppose the project structure is:

```text
demo/
└── public/
    ├── index.html
    ├── assets/
    │   └── app.css
    └── data/
        └── sample.json
```

Run from the `demo` directory:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

If startup succeeds, the message will look similar to:

```text
Serving /absolute/path/to/demo/public and subdirectories on 127.0.0.1 port 8080
URL http://127.0.0.1:8080/
```

Match each value:

| Parameter | What to verify in the output |
| --- | --- |
| `-d ./public` | The path after `Serving` must point to the desired `public` directory. |
| `-b 127.0.0.1` | The address after `on` must be `127.0.0.1`. |
| `-p 8080` | The `port` part must be `8080`. |
| `-o info` | Controls request logs after the server runs; does not change document root, bind address, or port. |

If any of the three values—path, address, or port—differs from what you expected, stop the server with Ctrl+C and check the command before continuing tests.

## 4. Distinguishing the Entered Path from the Printed Absolute Path

### 4.1. Relative paths are resolved from the CWD

Example:

```sh
jwebserver -d ./public
```

If the terminal is at `/workspace/demo`, the path resolves to `/workspace/demo/public`. The `Serving` line shows the absolute path after resolution.

On Windows PowerShell, check CWD with:

```powershell
Get-Location
```

On Linux/macOS:

```sh
pwd
```

Do not assume `./public` is resolved from the JDK installation directory, the `jwebserver` executable location, or the source code directory. It is resolved from the process's working directory at launch time.

### 4.2. Absolute paths eliminate ambiguity

You can specify directly:

**Windows PowerShell:**

```powershell
jwebserver -d 'C:\Projects\demo\public' -p 8080
```

**Linux/macOS:**

```sh
jwebserver -d '/workspace/demo/public' -p 8080
```

After startup, compare the absolute path printed after `Serving` with the directory you intend to share. If the two paths differ, stop the server and fix the command.

### 4.3. Paths containing spaces

Example:

```sh
jwebserver -d "./My Web Project/site files" -p 8080
```

Or in PowerShell:

```powershell
jwebserver -d 'C:\Dev Workspace\My Web Project\site files' -p 8080
```

The shell needs to pass the entire path as **one argument**. When the server starts, the `Serving` line confirms that the directory name with spaces was parsed properly and the absolute path points to the right location.

## 5. Reading the Message When Binding All Interfaces

If you run:

```sh
jwebserver -b 0.0.0.0 -p 8080 -d ./public
```

The message in the documentation takes the form:

```text
Serving /cwd and subdirectories on 0.0.0.0 (all interfaces) port 8080
URL http://123.456.7.891:8080/
```

How to read it:

- `/cwd`: absolute path of the document root in the example.
- `0.0.0.0 (all interfaces)`: server bound to IPv4 wildcard, listening on eligible IPv4 interfaces.
- `8080`: server port.
- `URL` line: suggested URL printed in the documentation example.

The address `123.456.7.891` in the Oracle documentation is an **illustrative placeholder**, not a real IP to copy. When binding a wildcard, remote clients must use a **real, routable IP address of the server machine**. Do not use `0.0.0.0` as the destination host in a browser.

If you need IPv6, `-b ::` is the IPv6 wildcard; whether IPv4 is also accepted depends on the OS/socket dual-stack mode. The `Serving` line tells you the bind address, whereas reachability from another device still depends on firewalls, routing, and network configuration.

**Note:** binding all interfaces can make the server reachable from more networks. Only use it after inspecting the document root and ensuring no sensitive data is exposed.

## 6. Verifying All Three Components with HTTP Requests

The startup message shows the server's intended configuration. You can verify further by sending requests to that URL.

Suppose the output is:

```text
Serving /workspace/demo/public and subdirectories on 127.0.0.1 port 8080
URL http://127.0.0.1:8080/
```

Open a second terminal:

```sh
# Check home page:
curl -i http://127.0.0.1:8080/

# Check resource in a subdirectory:
curl -I http://127.0.0.1:8080/assets/app.css

# Check a non-existent path:
curl -i http://127.0.0.1:8080/missing.html
```

Typical results:

| Request | Result | Verification |
| --- | --- | --- |
| `GET /` | `200 OK` if an index page exists | Server returns the resource from the document root. |
| `HEAD /assets/app.css` | `200 OK` if file exists, no body | URL path maps into the subdirectory. |
| `GET /missing.html` | `404 Not Found` if file does not exist | Request reached the server, but the resource was not found. |

If the output states port `8080` and you access `8000`, that URL uses the wrong port. If the output states `127.0.0.1` and you use a LAN address from another device, the loopback listener will not accept connections from that device.

On Windows PowerShell 5.1, invoke `curl.exe` instead of `curl` if `curl` is aliased to `Invoke-WebRequest`.

## 7. Matching the Message Against the OS Listener

Sometimes you need to confirm which address/port the process is actually listening on. You can inspect LISTEN sockets using OS tools.

### Windows PowerShell

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

### Linux

```sh
ss -ltnp 'sport = :8080'
```

### macOS

```sh
lsof -nP -iTCP:8080 -sTCP:LISTEN
```

Compare results:

| Startup banner | OS listener | Interpretation |
| --- | --- | --- |
| `on 127.0.0.1 port 8080` | `127.0.0.1:8080` | IPv4 loopback on port 8080. |
| `on ::1 port 8080` | `[::1]:8080` | IPv6 loopback on port 8080. |
| `on 192.168.1.25 port 8080` | `192.168.1.25:8080` | Specific local IPv4 address. |
| `on 0.0.0.0 (all interfaces) port 8080` | `0.0.0.0:8080` | IPv4 wildcard. |
| `on :: (all interfaces) port 8080` | `[::]:8080` | IPv6 wildcard; dual-stack depends on configuration. |

OS tools may format IPv6 using square brackets or different shortened notations. Compare the address, port, and PID; if multiple listeners exist, identify the exact process running `jwebserver`.

## 8. When the Expected Startup Message Does Not Appear

If the server starts successfully, Oracle's documentation states that the local address and absolute path are printed to `System.out`. When you do not see the `Serving` or `URL` line, check the following possibilities:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Command reports `Address already in use` | Address/port already has another process listening. | Check listeners/PIDs or pick another port with `-p`. |
| Command reports `Cannot assign requested address` | Address passed via `-b` does not belong to the machine or the interface is currently unavailable. | Check local IPs and use a valid address. |
| Command reports invalid directory | `-d` value is wrong, does not exist, or is not an accessible directory. | Check CWD, path, and read permissions. |
| Only error logs appear, no Serving line | Server has not started successfully. | Read the first exception and resolve the cause before trying HTTP. |
| Output was redirected to a file | `System.out` no longer displays directly in the terminal. | Check the target file of your shell redirection. |
| Banner appears, but requests fail to connect | Client uses wrong host/port or firewall/network blocks it. | Use the URL from the banner, check the listener and TCP connectivity. |
| Request connects but returns `404` | File is not under document root or URL path is wrong. | Re-read the path after Serving and check the resource tree. |

### 8.1. Log level `none` does not suppress the startup banner

The `-o none` option controls logging for individual HTTP requests. It does not mean all startup messages are disabled. Upon successful startup, the banner showing the local address, served directory, and URL is still printed according to the tool specification.

Example:

```sh
jwebserver -o none -p 8080 -d ./public
```

You still need to read the banner to confirm configuration; afterward, requests will not be logged as they are at `info`/`verbose` levels.

### 8.2. Output redirection can keep the banner off the screen

On Linux/macOS or Command Prompt:

```sh
jwebserver -p 8080 -d ./public > jwebserver.log 2>&1
```

In PowerShell:

```powershell
jwebserver -p 8080 -d .\public *> jwebserver.log
```

These commands redirect process output to a file. If the terminal does not show the banner, read the exact log file in the shell's CWD. This is shell redirection behavior, not a change in how `jwebserver` starts.

## 9. Checklist for Reading the Banner Before Proceeding

After each server startup, verify:

- [ ] There is a successful startup message and a `Serving` line.
- [ ] The absolute path after `Serving` matches the directory you intend to share.
- [ ] The address after `on` matches the desired bind configuration.
- [ ] The displayed port matches the `-p` option or default `8000`.
- [ ] The URL has the right host, port, and IPv6 format if needed.
- [ ] If binding wildcard, clients use the server machine's real IP instead of `0.0.0.0` or `::`.
- [ ] Sent an HTTP request to verify the actual page/resource.
- [ ] Checked document root scope so no sensitive files are accidentally shared.

## 10. Self-Check Exercises

1. Run `jwebserver` without arguments. Copy the three message lines and explain the roles of `Binding`, `Serving`, and `URL`.
2. Run `jwebserver -d ./public -p 8080 -b 127.0.0.1`. Compare the path, address, and port in the banner against the parameters passed.
3. Change CWD to the parent directory and rerun with a relative path. Explain why the absolute path after `Serving` changes.
4. Use a path with spaces. Verify the shell passed the argument properly by reading the `Serving` line.
5. Bind `0.0.0.0`. Explain why the address in the Serving line is not the host to enter in a browser and why the machine's real IP must be used.
6. Use `curl -i` to send a request to the printed URL. Distinguish a connection error from HTTP `404`.
7. Run with `-o none` and confirm the startup banner can still appear even though request logs are disabled.
8. Redirect output to a file, then locate and read the banner inside that file.

**Completion criteria:** you can read the banner to accurately identify the served absolute directory, bind address, port, and URL; distinguish wildcard bind addresses from client hosts; and verify configuration using HTTP requests and OS listeners.

## 11. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): confirms startup messages, local address, absolute path, port, URL, and wildcard bind examples.
- [Oracle Java SE 27 — Module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module providing the `jwebserver` tool and its development/testing purpose.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): origin of the feature introduced in Java 18.
