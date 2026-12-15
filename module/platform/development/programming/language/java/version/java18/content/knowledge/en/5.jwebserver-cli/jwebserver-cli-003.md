# Default Current Directory, Port 8000, and Loopback Address on Server Startup

## 1. Three Default Values to Master

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command for developing, testing, and debugging **static resources** such as HTML, CSS, JavaScript, images, and JSON. This feature continues to be supported in modern JDKs; the **Oracle Java SE 27** documentation confirms the three default values when you simply type:

```sh
jwebserver
```

| Property | Default value | Override option |
| --- | --- | --- |
| **Served directory** | **Current working directory (CWD)** at launch time. | `-d`, `--directory` |
| **HTTP port** | **`8000`**. | `-p`, `--port` |
| **Bind address** | **Loopback: `127.0.0.1` or `::1`**, depending on the system. | `-b`, `--bind-address` |

The tool also has two related defaults: **running in the foreground** in the terminal and logging requests at the **`info`** level. Use **Ctrl+C** to stop it.

**Scope:** `jwebserver` serves static files over HTTP/1.1 and handles `GET`/`HEAD` requests. The tool does not provide HTTPS, HTTP/2, authentication, or a backend for dynamic data processing. Do not use it as a production server.

## 2. Which Directory Is Exactly the "Current Directory"?

### 2.1. CWD is taken from the terminal or launching process

The **current working directory** is the directory the process is in at the time of startup. By default, it is not the JDK installation directory, the directory containing the `jwebserver` executable, the directory containing `.java` files, or the project root directory in an IDE.

Example structure:

```text
workspace/
├── notes.txt
├── private-config.txt
└── website/
    ├── index.html
    ├── assets/
    │   └── style.css
    └── data/
        └── products.json
```

If the terminal is inside `workspace/website`, running `jwebserver` serves the `website` directory. If the terminal is inside `workspace`, **`workspace`** itself is chosen; in that case, other files in its directory tree risk being served unintentionally.

Check your location on **Windows PowerShell**:

```powershell
Get-Location
Set-Location .\website
Get-Location
jwebserver
```

Check your location on **Linux/macOS (sh, bash, zsh)**:

```sh
pwd
cd ./website
pwd
jwebserver
```

The commands above assume you start in a `workspace` directory that already contains `website`. When the server is launched from a script, IDE, integrated terminal, or automation tool, check the **working directory of that tool**. The script file's location is not necessarily the CWD.

### 2.2. CWD is the root of URL paths

If the CWD is `workspace/website`, picture the mapping as follows:

```text
HTTP request URL              Corresponding resource under document root
-----------------------------------------------------------------------
/                             ./index.html (if an index page exists)
/assets/style.css             ./assets/style.css
/data/products.json           ./data/products.json
/khong-co.html                no corresponding file -> HTTP 404
```

The leading `/` in the URL represents the **root of the served directory tree**, not the drive or the root directory of the operating system. If a request points to a directory that has an index file, the server serves that index page. If there is no index page, the server may return an HTML **directory listing** enumerating files and subdirectories.

The `jwebserver` documentation states that hidden files and symbolic links are neither listed nor served. Even so, this is not a complete access control solution: you should choose a CWD that contains only public resources for your test.

## 3. Default Port 8000

A typical HTTP URL consists of a scheme, address, port, and path:

```text
http://127.0.0.1:8000/assets/style.css
       ^^^^^^^^^ ^^^^ ^^^^^^^^^^^^^^^^^
        address  port       path
```

When `jwebserver` runs with defaults on IPv4 loopback, you access:

```text
http://127.0.0.1:8000/
```

**You must specify `:8000`.** If you enter `http://127.0.0.1/` without a port, the browser uses the default HTTP port `80`; that is a **different destination** and does not verify the server running on `8000`.

If port `8000` already has a process listening on the address to be bound, the server may report an error and fail to start. You can change the port:

```sh
jwebserver -p 8181
```

In this case, if the other options remain at their defaults, the server still uses the CWD and loopback, but the port changes to `8181`. The access URL must include `:8181`. On a machine with multiple interfaces and address families, determining whether a port is occupied requires checking the exact **bind address and port** together, not just the port number.

## 4. Default Loopback: 127.0.0.1 or ::1

**Loopback** is an address used by an application to connect back to the same machine it is running on. Two common addresses:

| Address | Address family | Meaning |
| --- | --- | --- |
| `127.0.0.1` | IPv4 | Connects back to the current machine over IPv4 loopback. |
| `::1` | IPv6 | Connects back to the current machine over IPv6 loopback. |
| `localhost` | Hostname | May resolve to IPv4 or IPv6 loopback, depending on the OS. |
| `0.0.0.0` | IPv4 wildcard | When used as a **bind** address, listens on IPv4 interfaces; **not loopback**. |

According to Oracle's documentation, **the default bind address is `127.0.0.1` or `::1`**. This does not mean the server always listens on **both** address families simultaneously. If the system resolves `localhost` to an address in a different family from the bound address, `http://localhost:8000/` may fail to connect, while the exact URL printed by the server still works.

For IPv6 loopback, the URL uses **square brackets** around the address:

```text
http://[::1]:8000/
```

Do not guess the address. **Read the URL printed when the server starts** and use that exact URL in your browser or HTTP tool.

### Why can't other machines connect by default?

If you run the server on machine A, the address `127.0.0.1` on **machine B** still points to **machine B**. The same applies to `::1`. Therefore, the loopback default allows HTTP testing on the same machine and **does not expose the server to other devices on the LAN**.

This configuration is suitable for learning and debugging on a personal machine. If you intentionally expose the server to a test network, you must choose another bind address and consider the risk of exposing resources; this is explained in section 7.

## 5. Hands-On Example from a Clean Directory

### 5.1. Prepare resources

Create a `demo-site` directory with the structure:

```text
demo-site/
├── index.html
└── assets/
    └── app.css
```

File `demo-site/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Test jwebserver Defaults</title>
  <link rel="stylesheet" href="/assets/app.css">
</head>
<body>
  <h1>Simple Web Server has started</h1>
  <p>This page is being served from the current working directory.</p>
</body>
</html>
```

File `demo-site/assets/app.css`:

```css
body {
  font-family: system-ui, sans-serif;
  max-width: 44rem;
  margin: 3rem auto;
}
```

### 5.2. Start without passing options

Open a terminal, navigate to the **`demo-site` directory**, verify with `pwd` (Linux/macOS) or `Get-Location` (PowerShell), then run:

```sh
jwebserver
```

If successful, the server prints the **absolute path**, **address**, and **port**. Example output on an IPv4 system:

```text
Binding to loopback by default. For all interfaces use "-b 0.0.0.0" or "-b ::".
Serving /path/to/demo-site and subdirectories on 127.0.0.1 port 8000
URL http://127.0.0.1:8000/
```

This is an **illustrative example**, not fixed output. Your path will differ; on another system the URL might use the IPv6 address `[::1]`. Verify that **Serving** points to the `demo-site` directory, **port 8000** is displayed, and the URL uses a loopback address.

### 5.3. Verify in browser and with curl

Open the **URL printed by the server**. If it is `http://127.0.0.1:8000/`, open a second terminal and run:

```sh
# View status, headers, and body of the home page:
curl -i http://127.0.0.1:8000/

# Request only headers of the CSS file:
curl -I http://127.0.0.1:8000/assets/app.css

# Test a non-existent file:
curl -i http://127.0.0.1:8000/khong-co.html
```

If the server prints IPv6 `::1`, substitute the address part in the URL; for example:

```sh
curl -i "http://[::1]:8000/"
```

On **Windows PowerShell 5.1**, invoke `curl.exe` instead of `curl` to avoid the `Invoke-WebRequest` alias.

| Test | Typical result | Meaning |
| --- | --- | --- |
| `GET /` | `200 OK` and HTML | `index.html` is retrieved from the CWD. |
| `HEAD /assets/app.css` | `200 OK`, with headers, no body | The CSS file is under the CWD and the server supports HEAD. |
| `GET /khong-co.html` | `404 Not Found` | The URL has no matching resource. |
| Accessing the exact printed URL | Connects from the machine running the server | Using the right bind address and port. |
| Logs appear in the server terminal | Shows HTTP request details | Default `info` log level is active. |

After testing, press **Ctrl+C** to stop the server. If you want to retry with new options, stop the old process before reusing the same address and port.

## 6. Overriding Each Default to Understand Its Effect

Suppose the terminal is currently in the **parent directory of `demo-site`**, not inside the website directory. The following table shows the effect of each command:

| Command | Served root | Port | Bind |
| --- | --- | --- | --- |
| `jwebserver` | Current parent directory | `8000` | Default loopback |
| `jwebserver -d ./demo-site` | `demo-site` | `8000` | Default loopback |
| `jwebserver -p 8181` | Current parent directory | `8181` | Default loopback |
| `jwebserver -b 127.0.0.1` | Current parent directory | `8000` | Explicit IPv4 loopback |
| `jwebserver -d ./demo-site -p 8181 -b 127.0.0.1` | `demo-site` | `8181` | Explicit IPv4 loopback |

Run this example from the parent directory:

```sh
jwebserver -d ./demo-site -p 8181 -b 127.0.0.1
```

When successful, the URL is `http://127.0.0.1:8181/`. The path `./demo-site` is interpreted **relative to the CWD at command execution time**. For a script or automated task executed from various directories, use an absolute path for consistent results.

### The second invocation method preserves all three defaults

The tool is also provided via the entry point of the **`jdk.httpserver`** module:

```sh
java -m jdk.httpserver
```

When using the same JDK and CWD, this method also defaults to the **current directory**, **port 8000**, and **loopback address**. If you want to change them, place `-d`, `-p`, `-b` **after the module name**:

```sh
java -m jdk.httpserver -d ./demo-site -p 8181 -b 127.0.0.1
```

These are options of Simple Web Server; distinguish them from launcher options, for example `-p` before `-m` means module path, not HTTP port.

## 7. When Should You Change the Bind Address to Expose on the Network?

If you truly need to test from another device on a **trusted test network**, you can choose a specific IP address of a network interface or use:

```sh
jwebserver -b 0.0.0.0 -p 8000 -d ./demo-site
```

`0.0.0.0` means listening on **all IPv4 interfaces**. Remote clients must enter the **actual network IP address of the machine running the server**, such as a local network-assigned address, rather than entering `0.0.0.0` or loopback. Connectivity also depends on firewalls and network configuration.

This broadens access scope; you must review the contents of the served directory because **`jwebserver` has no HTTPS or authentication**, and a directory missing an index file can expose a directory listing. For single-machine testing, **keeping loopback is the right choice**.

## 8. Troubleshooting Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Page `/` shows a list of unfamiliar files | Wrong CWD or no index file in the served directory. | Check the path after **Serving**, verify `pwd`/`Get-Location`, or use `-d`. |
| `http://127.0.0.1/` does not open the page | URL is missing `:8000`, usually going to port 80. | Use the exact port from the startup message. |
| `localhost:8000` fails while the printed URL works | `localhost` may resolve to a different address family than the bind address. | Use the exact `127.0.0.1` or `[::1]` printed. |
| Another machine cannot connect via `127.0.0.1:8000` | Loopback on another machine points to that machine itself. | Understand loopback limits; only bind to the network if needed and verified safe. |
| Server reports port unavailable | Requested address/port is already in use by another process or cannot be bound. | Stop the relevant process or try `-p 8181`. |
| File exists on disk but URL returns `404` | File is not under document root or URL path is wrong. | Match URL against CWD or `-d` and its subdirectories. |
| Opening HTML with `file://` still shows the page | Browser reads the file directly, which does not prove the server is running. | Test via `http://...:8000/` and inspect HTTP status/logs. |
| `jwebserver` command not recognized | Shell cannot find the executable in `PATH`, or JDK is unsuitable. | Run `java --version`, `jwebserver --help`; use JDK 18+ with the `jdk.httpserver` module. |

## 9. Self-Check Exercises

1. Stand inside the `demo-site` directory, run `jwebserver` without arguments, and record the **document root, port, and bind address** from the output.
2. Stop the server, move up to the parent directory, and run `jwebserver` again without arguments. Explain why the root URL may display different content.
3. Keep the CWD at the parent directory and run `jwebserver -d ./demo-site`. Compare the result with step 1.
4. Switch to `-p 8181` and test URLs with both port `8000` and `8181`. Note that port 8000 might be used by another process.
5. Observe whether the server binds `127.0.0.1` or `::1`, write the corresponding URL, and explain why loopback cannot be used to connect from another machine.
6. Run `java -m jdk.httpserver` in the same CWD and compare the three defaults with `jwebserver`.

**Completion criteria:** you can distinguish CWD from the JDK installation directory, recognize the role of port `8000`, identify the actual loopback address, match the startup message with HTTP requests, and choose the right `-d`, `-p`, and `-b` when needed.

## 10. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): defaults table, startup messages, configuration, and HTTP scope.
- [Oracle Java SE 27 — Module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module providing the tool and its development/testing purpose.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): origin of the feature in Java 18.
