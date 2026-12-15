# Stopping the Server, Releasing the Port, and Practicing Previewing Local HTML Documents or Fixtures

> **Chapter:** The jwebserver Command  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Objective:** Run `jwebserver` on loopback to preview HTML and static fixtures; stop the server with `Ctrl+C`, verify the port no longer has a listener, handle port conflicts, and avoid stopping another process by mistake. These instructions use JDK behavior documented since Java 18 and remain useful on modern JDKs.

## 1. When Should You Use `jwebserver`?

When you need to view a set of HTML documents, test CSS, JavaScript, or static JSON files, you may need an HTTP URL instead of opening `file:///...` directly in the browser. Some mechanisms such as JavaScript `fetch()`, relative paths, and HTTP status checks require a real server.

JEP 408 added Simple Web Server in Java 18. The `jwebserver` tool belongs to the `jdk.httpserver` module, serving a static file directory tree over HTTP/1.1 for development, testing, and debugging. It is a documented JDK tool; it is not a production web application.

This lesson walks through a complete cycle:

1. Create a directory containing only test data.
2. Run the foreground server with a defined address and port.
3. Preview HTML in a browser, and use GET/HEAD to inspect fixtures.
4. Stop the server with `Ctrl+C`.
5. Verify the listener is gone and reuse the port.
6. Handle cases where the port is occupied by another process.

## 2. Process and Port Lifecycle

By default `jwebserver` runs in the foreground: the launching terminal keeps the process alive until stopped. A browser is only a client; closing the browser tab does not stop the server process.

~~~text
Create public/index.html and fixtures/example.json
                    |
                    v
jwebserver -b 127.0.0.1 -p 8765 -d public
                    |
                    v
Server LISTENING on 127.0.0.1:8765
                    |
                    v
Browser/curl sends GET or HEAD
                    |
                    v
Ctrl+C in the terminal running the server
                    |
                    v
Process exits, socket listener closes
                    |
                    v
Verify port then restart if needed
~~~

Port `8765` is chosen as an example to keep separate from the default port `8000`; it can still be occupied. Use `127.0.0.1` to restrict access to the IPv4 loopback of the practice machine.

## 3. Verifying the JDK and Options

First:

~~~shell
java --version
jwebserver --version
jwebserver --help
~~~

Check that the runtime image has `jdk.httpserver` with:

~~~shell
java --list-modules
~~~

Look for the line `jdk.httpserver@...`. A custom runtime image may lack the module or launcher even though a full JDK includes them. If the command does not exist, check your PATH/active JDK before concluding the feature was removed.

Key options:

| Option | Meaning | Example |
|---|---|---|
| `-b`, `--bind-address` | Bind address | `127.0.0.1` |
| `-p`, `--port` | TCP port | `8765` |
| `-d`, `--directory` | Root directory | `public` |
| `-o`, `--output` | Log `none`, `info`, `verbose` | `info` |
| `-h`, `--help` | Print help and exit | `jwebserver --help` |
| `-version`, `--version` | Print version and exit | `jwebserver --version` |

When options are omitted, the tool typically binds loopback and port `8000`, serving the working directory. Commands in this lesson will always specify address, port, and directory explicitly for reproducibility.

## 4. Creating Local Fixtures

Prepare the structure:

~~~text
local-preview/
└── public/
    ├── index.html
    ├── assets/
    │   └── site.css
    └── fixtures/
        └── example.json
~~~

On Linux/macOS:

~~~shell
mkdir -p local-preview/public/assets local-preview/public/fixtures
cd local-preview
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path .\local-preview\public\assets, .\local-preview\public\fixtures | Out-Null
Set-Location .\local-preview
~~~

Next, use an editor to save the files below in UTF-8.

### 4.1. public/index.html

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Document Preview</title>
  <link rel="stylesheet" href="./assets/site.css">
</head>
<body>
  <main>
    <h1>Simple Web Server Active</h1>
    <p>HTML page served over local HTTP.</p>
    <p id="result">Loading fixture...</p>
    <a href="./fixtures/example.json">View raw JSON</a>
  </main>
  <script>
    fetch("./fixtures/example.json")
      .then(response => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(data => {
        document.getElementById("result").textContent = data.message;
      })
      .catch(error => {
        document.getElementById("result").textContent =
            "Fixture error: " + error.message;
      });
  </script>
</body>
</html>
~~~

### 4.2. public/assets/site.css

~~~css
body {
  font-family: system-ui, sans-serif;
  line-height: 1.6;
  max-width: 48rem;
  margin: 2rem auto;
  padding: 0 1rem;
}
main {
  border: 1px solid #aaa;
  border-radius: 0.5rem;
  padding: 1.5rem;
}
~~~

### 4.3. public/fixtures/example.json

~~~json
{
  "message": "JSON fixture loaded: Hello!",
  "active": true,
  "items": ["java", "html", "json"]
}
~~~

The `fetch()` code only reads static JSON. `jwebserver` does not execute backend JavaScript, does not update files, and does not provide a POST API.

## 5. Starting the Foreground Server

Stand inside the `local-preview` directory and run:

~~~shell
jwebserver -b 127.0.0.1 -p 8765 -d public -o info
~~~

Upon successful startup, the console prints the served directory and URL, possibly similar to:

~~~text
Serving .../local-preview/public and subdirectories on 127.0.0.1 port 8765
URL http://127.0.0.1:8765/
~~~

The exact full output depends on JDK version and environment; do not assert the entire log verbatim. Confirm address `127.0.0.1`, port `8765`, and the root directory path.

The terminal will not return to the prompt because the process is still running. Open a browser or a second terminal to send requests.

**Note on `-d`:** `public` is a relative path from the process's working directory. If run from a different folder, `-d public` can point to the wrong place. Use the right folder or pass an absolute path.

## 6. Previewing HTML and Fixtures

Open in a browser:

~~~text
http://127.0.0.1:8765/
~~~

When `public/index.html` exists, GET `/` serves the index page. You will see the heading, CSS, and the message from `example.json` if `fetch()` succeeds.

Use Developer Tools → Network to check the three requests:

~~~text
GET /
GET /assets/site.css
GET /fixtures/example.json
~~~

Open the direct URL:

~~~text
http://127.0.0.1:8765/fixtures/example.json
~~~

If JSON does not appear on the page, check the response status, `-d` path, and browser console. A `404` request for the fixture usually means the URL does not map to a file inside the serve root.

Opening HTML via `file://` can produce different behavior for `fetch()` and origin security policies. A loopback HTTP server lets you test under conditions close to how browsers load resources from a website.

## 7. Checking GET and HEAD from the Terminal

### 7.1. GET HTML content

On Linux/macOS:

~~~shell
curl -i http://127.0.0.1:8765/index.html
~~~

On Windows PowerShell, use `curl.exe` to avoid the alias present in some PowerShell versions:

~~~powershell
curl.exe -i http://127.0.0.1:8765/index.html
~~~

Expected output when the file is readable is a successful HTTP status such as `200 OK` and an HTML body matching the fixture.

### 7.2. HEAD for headers only

~~~shell
curl -I http://127.0.0.1:8765/fixtures/example.json
~~~

On Windows:

~~~powershell
curl.exe -I http://127.0.0.1:8765/fixtures/example.json
~~~

HEAD returns no body, yet provides the resource's status and metadata. Do not treat HEAD's empty response body as a JSON file error.

### 7.3. GET JSON and test a bad path

~~~shell
curl -i http://127.0.0.1:8765/fixtures/example.json
curl -i http://127.0.0.1:8765/fixtures/missing.json
~~~

The first request is expected to succeed with a body containing the message. The second request normally receives `404 Not Found`. This is still an **HTTP response returned by a running server**, unlike failing to connect because the server stopped.

`jwebserver` serves only GET and HEAD per documentation. For other methods such as POST, the tool may return `405` or `501`; do not use it to test dynamic API processing.

Do not match all headers verbatim such as `Date`, timestamps, or header order; they can vary. Focus on status, method, URL, and verified fixture content.

## 8. Stopping the Server with Ctrl+C

When finished previewing:

1. Return to the terminal running `jwebserver`.
2. Press `Ctrl+C`.
3. Observe the process terminate and the terminal return to its prompt.
4. Verify new requests no longer receive responses from the old server.

Per the JDK tool specification, `Ctrl+C` is the way to stop the server. On Unix, this keystroke sends `SIGINT` to the foreground process. On Windows, the console supports the corresponding process interrupt combination.

After the server terminates, the OS closes the process's listening socket. Closing a browser tab is not equivalent: a tab is a client and does not own the listener.

### 8.1. Checking with curl

After stopping:

~~~shell
curl --connect-timeout 2 -I http://127.0.0.1:8765/index.html
~~~

On PowerShell:

~~~powershell
curl.exe --connect-timeout 2 -I http://127.0.0.1:8765/index.html
~~~

When no listener exists at this endpoint, `curl` typically reports a connection error and returns a non-zero exit code. The exact error message depends on the OS and client.

**Distinguish three cases:**

- `404`: a server still returned an HTTP response, but the URL did not map to a file.
- `Connection refused` or connection setup error: the client received no HTTP response from that endpoint.
- `200` after stopping the server: another process may already be using the port, or you stopped the wrong terminal; inspect the listener and PID.

A failing request is one sign. To verify the port is released, check listening sockets using OS tools.

## 9. Checking Port 8765 on Windows

In PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
~~~

If there is no output, there is generally no observable TCP listener on port `8765`. If present, inspect the local address and owning PID:

~~~powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

To view details of a verified PID:

~~~powershell
Get-Process -Id 12345
~~~

Replace `12345` with the actual observed PID. Never use an illustrative PID to stop a process.

Another way:

~~~powershell
netstat -ano | findstr :8765
~~~

In this output, look for the `LISTENING` state and local address. A `TIME_WAIT` line from an old connection does not prove a server is still listening on that port.

## 10. Checking the Port on Linux and macOS

On Linux, you can use:

~~~shell
ss -ltnp | grep ':8765'
~~~

If `ss` is unavailable or you need another tool, try `lsof` if installed:

~~~shell
lsof -nP -iTCP:8765 -sTCP:LISTEN
~~~

On macOS, the `lsof` command above also works. It reports the process name and PID when permissions allow viewing.

Read the output based on `LISTEN` state, local address, local port, and PID. Process details owned by other users may be restricted by OS permissions.

### 10.1. `LISTEN` differs from `TIME_WAIT`

After stopping the server, closed TCP connections may leave `TIME_WAIT` entries for a short duration. This does not mean a process still holds a listening socket accepting new requests.

To determine whether a port is occupied by another server, prioritize `LISTEN`/`LISTENING` lines and the owning PID, rather than merely spotting the port number on any `netstat` line.

## 11. Handling Port Conflicts

Suppose you run:

~~~shell
jwebserver -b 127.0.0.1 -p 8765 -d public
~~~

but encounter a bind error, such as a message equivalent to `Address already in use`. Another process may already be listening on the same address/port.

Procedure:

1. Check whether an old `jwebserver` terminal is still running.
2. Use the tools in section 9 or 10 to inspect listeners.
3. Verify the PID and process name to identify who owns it.
4. If it is your own foreground server, switch to that terminal and press `Ctrl+C`.
5. If you need to keep the running process, choose another port, e.g., `8766`.
6. Restart, then verify the URL and serve root.

Running on another port:

~~~shell
jwebserver -b 127.0.0.1 -p 8766 -d public
~~~

Open:

~~~text
http://127.0.0.1:8766/
~~~

Do not mass-kill `java` or `jwebserver` processes by program name. The machine may be running multiple distinct Java applications; stop only the exact process you identified.

### 11.1. When the server runs in the background and no terminal remains

If an IDE or task runner started the server, use the Stop command of that management tool first.

On Linux/macOS, after confirming the PID genuinely belongs to your server, you can send `SIGINT`:

~~~shell
kill -INT 12345
~~~

On Windows PowerShell, after verifying the exact PID owned by you:

~~~powershell
Stop-Process -Id 12345
~~~

Both examples use the illustrative PID `12345`; replace it with the observed PID. Stopping a process by PID is a fallback step, unlike `Ctrl+C` used for foreground servers. Always recheck the listener afterward.

## 12. Practicing Reusing a Port After Stopping

### Round A: preview fixtures

In terminal A:

~~~shell
jwebserver -b 127.0.0.1 -p 8765 -d public -o info
~~~

In terminal B:

~~~shell
curl -I http://127.0.0.1:8765/index.html
curl -i http://127.0.0.1:8765/fixtures/example.json
~~~

After checking, return to terminal A and press `Ctrl+C`. Retry a request and confirm no `8765` listener belonging to this server remains.

### Round B: reuse the port for another document set

Suppose you already have a `docs` directory containing `index.html`. From the parent directory of `docs`:

~~~shell
jwebserver -b 127.0.0.1 -p 8765 -d docs -o info
~~~

Reopen `http://127.0.0.1:8765/`. The content now comes from `docs` instead of `public`, even though the endpoint is identical.

If you do not have `docs` yet, you can create a new directory containing an `index.html` page to test. After Round B, stop again with `Ctrl+C` and check the port.

## 13. Previewing Generated Javadoc Documentation

A Java 18-related use case is viewing HTML generated by `javadoc`, including pages with `{@snippet}` tags when using an appropriate standard doclet.

Suppose the project has `src/Example.java` containing valid Javadoc. Generate docs:

~~~shell
javadoc -encoding UTF-8 -d docs src/Example.java
~~~

Verify `docs/index.html` exists, then run:

~~~shell
jwebserver -b 127.0.0.1 -p 8765 -d docs
~~~

Open a browser to `http://127.0.0.1:8765/`. You can test links, stylesheets, and scripts generated in the documentation over the same HTTP origin.

`jwebserver` only serves the generated HTML files. A rendered Javadoc snippet does not mean the code inside the snippet was compiled or executed; to verify Java behavior, separate source/tests are required.

When finished viewing, press `Ctrl+C` to free the port. If updating docs while the server is still running, refresh the browser and check browser cache before concluding the file was not updated.

## 14. Quick Diagnostic Table

| Symptom | What to check | Resolution |
|---|---|---|
| Missing `jwebserver` command | PATH/JDK launcher, `jdk.httpserver` module | Use a JDK containing the tool and module |
| Bind error | Another listener already holds the port | Inspect PID, stop your own server, or change port |
| Browser cannot connect | Server not started, stopped, or wrong URL | Check terminal and bind URL |
| `404` on `index.html` | `-d` points wrong, file missing | Check working directory and serve root |
| HTML page lacks CSS | Wrong relative URL, missing asset | Use Network tab to inspect GET CSS |
| `fetch()` errors | Invalid/missing JSON or unsuccessful status | Open fixture URL directly and check body |
| `405`/`501` on POST | Method not supported by server | Use only GET/HEAD for static files |
| Vietnamese text displays garbled | File encoding, meta charset, or renderer | Save fixture as UTF-8, check bytes and browser |
| Still receives responses after `Ctrl+C` | Another process is serving | Check listener/PID and the terminal stopped |
| `TIME_WAIT` remains after stopping | Old TCP connection finishing | Check `LISTEN` rather than merely searching port |

`404` is an HTTP response issued by a server, whereas a connection failure after stopping is usually the expected outcome. Do not lump them into the same error category.

## 15. Usage Scope and Limitations

`jwebserver` is suitable for:

- Previewing static HTML/CSS/JavaScript.
- Opening generated Javadoc documentation.
- Serving local JSON/text fixtures for browsers or clients.
- Observing GET/HEAD requests, statuses, and response headers.
- Quickly re-testing a static resource set.

The tool does not provide HTTPS, HTTP/2, authentication, backend POST, uploads, or dynamic routing. It does not replace a security-configured web server for production.

In this lesson, `-b 127.0.0.1` is used. If switched to `-b 0.0.0.0`, the server can listen from other machines on the network depending on firewalls and routing. For local practice, there is no reason to broaden access.

Because the server can serve files under the `-d` tree and expose directory listings when no index exists, use only a dedicated, inspected fixture directory. Never put secrets, tokens, private keys, user profiles, or production files inside the serve root.

## 16. Practice Exercises

### Exercise 1 — Preview HTML

Create `public/index.html` and run the server at `127.0.0.1:8765`.

**Passing criteria:** Page opens in a browser; URL and serve root match the tool's message.

### Exercise 2 — Load fixture with fetch

Create `fixtures/example.json`, call `fetch()` in HTML, and test with `curl`.

**Passing criteria:** GET returns valid JSON, browser displays the message from the fixture.

### Exercise 3 — Stop server and verify listener

Press `Ctrl+C`, try a new request, and inspect sockets on the OS.

**Passing criteria:** Server no longer accepts requests and the old listener on port `8765` is closed.

### Exercise 4 — Create a port conflict

Keep the first server running on `8765` and try starting a second server on the same endpoint.

**Passing criteria:** Analyze the bind error, identify the process holding the port, and choose to stop your own server or use `8766`.

### Exercise 5 — Reuse the port

After stopping the server from `public`, launch the server from `docs` using the same port.

**Passing criteria:** Port is reused and content changes according to the serve root.

### Exercise 6 — Compare 404 with connection error

While the server is running, request a non-existent file. After stopping the server, request that same URL again.

**Passing criteria:** Distinguish HTTP `404` from receiving no HTTP response due to no listener.

## 17. End-of-Practice Checklist

- [ ] Verified `jwebserver` and `jdk.httpserver` are present in the JDK.
- [ ] The `-d` directory contains only documents and fixtures permitted to be served.
- [ ] Bound `127.0.0.1` and chose an explicit port.
- [ ] Confirmed URL and serve root at server startup.
- [ ] Verified GET/HEAD and fixture contents.
- [ ] Distinguished `404` from connection error.
- [ ] Stopped the foreground server with `Ctrl+C`.
- [ ] Checked the listener using appropriate OS tools.
- [ ] Distinguished `LISTEN` from `TIME_WAIT`.
- [ ] Did not mistakenly stop other Java processes.
- [ ] Verified the port can be reused after stopping the server.
- [ ] Left no test server still listening after the practice session.

## 18. Official Documentation

1. [The jwebserver Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): options, serve root, GET/HEAD, logging, default address, and how to stop the server.
2. [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): goal of bringing Simple Web Server into Java 18.
3. [SimpleFileServer — JDK 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): API corresponding to the tool.
4. [The javadoc Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): how to generate Javadoc HTML for local serving.
5. [MDN — GET](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/GET) and [HEAD](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/HEAD): semantics of the two HTTP methods.
6. [Microsoft Learn — Get-NetTCPConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection): checking TCP listeners on Windows.
7. [Microsoft Learn — Stop-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/stop-process): stopping the exact process identified by PID.

**Expected outcome:** You can create an HTML page and JSON fixture, launch `jwebserver` on loopback, test GET/HEAD, stop the server with `Ctrl+C`, confirm the port is released, and resolve bind conflicts without affecting other processes. This workflow remains useful on modern JDKs when previewing documentation and testing static content.
