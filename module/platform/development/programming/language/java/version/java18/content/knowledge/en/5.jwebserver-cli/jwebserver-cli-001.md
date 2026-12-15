# Simple Web Server for Development, Testing, and Debugging Static Resources

## 1. Why `jwebserver`?

When developing an HTML page, testing CSS/JavaScript, or trying out a sample JSON dataset, we often just need an HTTP server so the browser can load resources over `http://` instead of opening individual files with `file://`. Starting in **JDK 18**, Java provides the **`jwebserver`** command-line tool per JEP 408. This tool remains present in modern JDKs, including JDK 27, and belongs to the **`jdk.httpserver`** module.

`jwebserver` quickly starts a **Simple Web Server** to serve **static files** in a directory and its subdirectories. Learners do not need to create a Maven/Gradle project, write a `main` class, install a servlet container, or configure a framework just to view a sample web page.

Suitable scenarios:

- Previewing and testing HTML/CSS/JavaScript interfaces on a development machine.
- Verifying paths to images, stylesheets, JavaScript modules, and JSON files.
- Serving `GET` responses from sample JSON files for UI development when the real API is not ready yet.
- Sending manual HTTP requests to observe status codes, headers, and logs while debugging.
- Temporarily sharing a resource directory in a **trusted test network**, after considering the access scope.

**Scope:** this is a minimal HTTP server for development, testing, and debugging; it is not designed as a production server. It **only supports HTTP/1.1 over HTTP**, and does not provide HTTPS/HTTP/2, dynamic business logic processing, authentication systems, or full web application deployment mechanisms. Do not confuse it with a Java web framework.

## 2. How It Works

```text
Browser or curl
       |
       | GET /assets/site.css  (HTTP/1.1)
       v
  jwebserver :8080
       |
       | Read from root directory chosen with -d
       v
  ./site/assets/site.css
       |
       +----> HTTP response: status + headers + file content
```

For example, with root directory `./site`, the URL `http://127.0.0.1:8080/assets/site.css` corresponds to the file `./site/assets/site.css`. URL paths are mapped to the **served directory**, not a Java source code directory and not an application-defined endpoint.

Resource handling rules:

| Request | Behavior to understand |
| --- | --- |
| `GET` an existing file | Returns the file content along with a `Content-Type` inferred from the built-in MIME table. |
| `HEAD` an existing file | Returns the corresponding response metadata, without sending the file body. |
| `GET` a directory with an index file | Serves the index page, for example `index.html`. |
| `GET` a directory without an index file | Returns an HTML page listing accessible files and subdirectories. |
| `GET` a non-existent path | Typically returns `404 Not Found`. |
| `POST`, `PUT`, `DELETE`, ... | Not served by this CLI; depending on the request, may receive `405 Method Not Allowed` or `501 Not Implemented`. |

According to the tool documentation, **hidden files and symbolic links are neither listed nor served**. However, this property does not replace choosing the right public directory and reviewing sensitive data before running the server.

## 3. Prerequisites and CLI Options

Requires **JDK 18 or later** with the `jdk.httpserver` module and the `jwebserver` command in the JDK's `bin` directory. Check in a terminal:

```sh
java --version
jwebserver --help
jwebserver --version
```

If using multiple JDKs, check that `java` and `jwebserver` point to the desired version. Some environments with only a minimal runtime installed or without the JDK's `bin` directory added to `PATH` will not recognize the command.

Main syntax:

```text
jwebserver [-b <address>] [-p <port>] [-d <directory>]
           [-o none|info|verbose] [-h] [-version]
```

| Option | Default | Meaning |
| --- | --- | --- |
| `-b`, `--bind-address` | Loopback address (`127.0.0.1` or `::1`) | Selects the network address to listen on. `-b 127.0.0.1` only accepts IPv4 connections on the current machine. |
| `-p`, `--port` | `8000` | Selects the HTTP port, for example `8080`. |
| `-d`, `--directory` | Current working directory | Selects the root directory containing the files to serve. |
| `-o`, `--output` | `info` | Selects the request logging level: `none`, `info`, or `verbose`. |
| `-h`, `-?`, `--help` | — | Displays usage help and exits. |
| `-version`, `--version` | — | Displays version information and exits. |

Both startup forms are supported by the JDK documentation:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./site -o info

# Equivalent, via the jdk.httpserver module entry point:
java -m jdk.httpserver -b 127.0.0.1 -p 8080 -d ./site -o info
```

`-d ./site` is resolved relative to the **terminal's working directory when running the command**. If the directory name contains spaces, enclose the path in quotes, such as `-d "./my static site"`. The tool runs in the foreground; press **Ctrl+C** in the terminal running the server to stop it.

## 4. Practice: Serving Sample HTML, CSS, and JSON

Suppose you want to quickly spin up a page that reads a product list from a JSON file without needing a backend yet. Create the following directory structure (using a file manager or terminal):

```text
site/
├── index.html
├── assets/
│   └── site.css
└── api/
    └── products.json
```

**File `site/index.html`:**

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Static Data Test</title>
  <link rel="stylesheet" href="/assets/site.css">
</head>
<body>
  <h1>Product List</h1>
  <pre id="result">Loading data...</pre>

  <script>
    fetch("/api/products.json")
      .then(response => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json();
      })
      .then(data => {
        document.querySelector("#result").textContent =
          JSON.stringify(data, null, 2);
      })
      .catch(error => {
        document.querySelector("#result").textContent =
          `Failed to load data: ${error.message}`;
      });
  </script>
</body>
</html>
```

**File `site/assets/site.css`:**

```css
body {
  font-family: system-ui, sans-serif;
  max-width: 720px;
  margin: 2rem auto;
  padding: 0 1rem;
}
pre {
  padding: 1rem;
  background: #f2f4f7;
  white-space: pre-wrap;
}
```

**File `site/api/products.json`:**

```json
{
  "products": [
    { "id": 101, "name": "Ballpoint Pen", "price": 5000 },
    { "id": 102, "name": "Notebook", "price": 25000 }
  ]
}
```

From the **parent** directory of `site`, open the first terminal:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./site -o info
```

Upon successful startup, the terminal will show the directory being served, the address, and the port. Open a browser at **`http://127.0.0.1:8080/`**. The server returns `index.html`; the browser loads CSS and JavaScript calls `GET /api/products.json` to display the JSON. Note that the URL must be `http://127.0.0.1:8080/`, not a file path like `file://.../index.html`. In this example, HTML and JSON share the same origin, so no cross-origin access issue arises.

Modify the contents of `products.json`, save the file, and reload the page to test the UI with different data. No Java compilation is needed. If the HTML uses an incorrect path, such as `/api/product.json` instead of `/api/products.json`, the request will fail; the `.catch(...)` block displays the error message directly on the page.

> **Note about mock APIs:** this is a static JSON file read via `GET`, not a REST API processing business logic. `jwebserver` does not dynamically generate data, persist changes, or handle `POST` requests to add products.

## 5. Testing Directly with `curl`

Keep the server running in the first terminal. Open a second terminal and run sequentially:

```sh
# View HTTP status, headers, and body of the home page.
curl -i http://127.0.0.1:8080/

# Request headers only, verifying HTTP HEAD.
curl -I http://127.0.0.1:8080/api/products.json

# View response when the resource does not exist.
curl -i http://127.0.0.1:8080/api/missing.json

# Verify HTTP method limitations.
curl -i -X POST http://127.0.0.1:8080/api/products.json
```

On **Windows PowerShell 5.1**, if `curl` is aliased to `Invoke-WebRequest`, use **`curl.exe`** in the examples above to invoke the actual curl program.

Expected observations:

| Action | Typical result | Takeaway |
| --- | --- | --- |
| `GET /` | `200 OK` and HTML | The home page is found in the root directory. |
| `HEAD /api/products.json` | `200 OK`, with headers, no body | `HEAD` checks metadata without downloading the body. |
| `GET /api/missing.json` | `404 Not Found` | Recheck the filename and path relative to `-d`. |
| `POST /api/products.json` | `405` or `501` | The tool does not accept write requests or provide dynamic API logic. |

`jwebserver` automatically infers the MIME type from a built-in table, such as `text/html` for HTML. When diagnosing issues, inspect the actual `Content-Type` in the response headers rather than assuming all files are served as HTML.

### Checking directory serving behavior

- `GET /`: `site/index.html` exists, so the browser receives the home page.
- `GET /assets/`: the `assets` directory in the example has no index page; the server may return an HTML **directory listing**.
- `GET /assets/site.css`: receives the CSS content directly.

Automatic directory listing is convenient for testing, which is also why you should limit what files exist under the served directory. Do not place configuration files, access keys, or private data in this directory.

## 6. Debugging with Bind Address and Logs

### Allow access only on the development machine

```sh
jwebserver -b 127.0.0.1 -p 9000 -d ./site -o verbose
```

`127.0.0.1` is the IPv4 loopback address: only programs on the same machine can reach it via this address. Explicitly setting `-b` avoids confusion when a machine has both IPv4 and IPv6. If `-b` is omitted, the tool defaults to binding to loopback (`127.0.0.1` **or** `::1` depending on the environment), and does not open to the entire network automatically.

If you genuinely need **another device on a test network** to connect, you can bind to an appropriate network address, for example:

```sh
jwebserver -b 0.0.0.0 -p 8080 -d ./site -o info
```

`0.0.0.0` means listening on **all IPv4 interfaces**. Other machines must use the **actual IP address of the machine running the server**, not `0.0.0.0` or their own `127.0.0.1`. Reachability also depends on firewalls and network configuration. Only do this in a trusted test environment with an inspected directory: this is unencrypted HTTP with no user authentication mechanism.

### Choosing the right log level

| `-o` level | When to use |
| --- | --- |
| `info` (default) | View a summary of each request, including method, URL, and response code. |
| `verbose` | Deep debugging: also view request/response headers and the absolute path to the resource. |
| `none` | Reduce or disable per-request logging when you do not need to observe them. |

Example of an illustrative `info` log line (actual timestamp and address will differ):

```text
127.0.0.1 - - [10/Feb/2021:14:34:11 +0000] "GET /assets/site.css HTTP/1.1" 200 -
```

If CSS fails to load, check three things in sequence: **URL in the browser → path under `-d` → status code in the log**. Use `-o verbose` when you need to inspect headers, but note that verbose logs can display local file paths and request header contents.

## 7. Common Confusing Limitations

| Symptom | Cause or resolution |
| --- | --- |
| Terminal reports `jwebserver` not found | Check that you are using an appropriate JDK 18+, `PATH` points to `bin`, and try `java --version` and `jwebserver --help`. |
| Server fails to start because the port is already in use | Choose a different port with `-p`, e.g., `-p 8181`, or stop the process holding the port. |
| Browser shows a directory listing instead of an HTML page | Check for an index file in the accessed directory and verify `-d` points to the right root directory. |
| A path returns `404` | Check filename, subdirectories, case sensitivity on the OS, and the URL mapped from `-d`. |
| `GET` succeeds but `POST`/`PUT` fails | This is an intentional limitation of the Simple Web Server CLI; use an appropriate backend/handler if write processing is needed. |
| SPA opens at `/` but loading `/products/101` directly fails | The CLI looks up files/directories by URL and does not provide a rule to redirect all paths to `index.html`. Use a dev server with fallback if the app relies on client-side routing. |
| Cannot access from another device | By default it only binds to loopback. Only consider `-b` on an appropriate network interface when sharing is needed and access scope is safe. |
| Trying `https://` or HTTP/2 fails | `jwebserver` serves HTTP/1.1 and does not support HTTPS or HTTP/2. |

### When do you need a different tool?

If you need to run Java endpoints with business logic, perform authentication checks, accept `POST` payloads, configure HTTPS, complex CORS, proxying, or serve an SPA frontend with routing fallbacks, choose a server/framework with those features. At the Java programming level, the `jdk.httpserver` module also provides `SimpleFileServer` and the `HttpServer`/`HttpHandler` APIs to build more flexible behavior; **that is a different problem from the static file serving CLI command**.

## 8. Self-Practice and Completion Criteria

1. Run the example in section 4 on port `8080` and verify that HTML and JSON load via both a browser and `curl`.
2. Rename `products.json` to `items.json` while keeping the URL in `fetch` unchanged. Observe the `404`, then fix the URL so the page works again.
3. Try `-o info`, then `-o verbose`, and compare the log output when calling `GET /api/products.json`.
4. Create a `site/docs` directory without an index file, add `guide.txt`, then access `/docs/` and `/docs/guide.txt` to distinguish a directory listing from a file response.
5. Send `HEAD` and `POST` to the same path, and explain why only one of the two methods is suitable for this server.

You have mastered this topic when you can **choose the right served directory, restrict the bind address, proactively test requests, and read logs**, while clearly distinguishing static mock data from a real API.

## 9. References

- [Oracle Java SE 27 — `jwebserver` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): syntax, HTTP behavior, and current options.
- [Oracle Java SE 27 — module `jdk.httpserver`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): location of the CLI and role of HTTP server APIs in the JDK.
- [dev.java — JWebserver](https://dev.java/learn/jvm/tool/jwebserver/): usage examples and development/testing contexts.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): origin of the feature introduced in Java 18.
