# Adjusting `none`, `info`, and `verbose` Log Levels with `-o` or `--output`

## 1. Why Choose a Log Level?

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command to serve static resources during development, testing, and debugging. This tool continues to be supported on modern JDKs, including JDK 27.

While the server runs, logs let you observe requests sent by browsers or HTTP tools to the server. `jwebserver` lets you choose the output level via the option:

- `-o`: short form.
- `--output`: long form.

Both accept three values:

| Value | Meaning |
| --- | --- |
| `none` | Does not log individual HTTP requests. |
| `info` | Logs basic information for each request. This is the default. |
| `verbose` | Logs in more detail, adding request headers, response headers, and the absolute path of the requested resource. |

Example:

```sh
jwebserver -o info
```

Equivalent:

```sh
jwebserver --output info
```

**Note:** this is the output level of **Simple Web Server**, primarily controlling request logging. It is not an option to toggle all output of the Java process or the JVM's logging system.

> **Scope:** Simple Web Server only serves static resources over HTTP/1.1, suitable for development, testing, and debugging. The tool does not provide HTTPS, HTTP/2, authentication, or dynamic web business logic processing; do not use it as a production server.

## 2. Syntax and Default Value

Option syntax:

```text
jwebserver [-o none|info|verbose]
jwebserver [--output none|info|verbose]
```

If `-o` is omitted, the default level is **`info`**. Therefore, the following two commands have the same log level:

```sh
# Omit -o: defaults to info
jwebserver

# Explicitly specify the default level
jwebserver -o info
```

You can combine the log level with other options:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o verbose
```

The command above binds to IPv4 loopback, uses port `8080`, serves the `./public` directory, and logs requests in verbose detail.

Equivalent long form:

```sh
jwebserver --bind-address 127.0.0.1 --port 8080 --directory ./public --output verbose
```

Long option names are often easier to read in scripts; short forms are convenient when typing directly in a terminal.

## 3. `info` Level: Monitoring Requests at a Basic Level

`info` is the default level. Each request is printed to the console in a simple log format, helping identify:

- The client address observed by the server.
- The timestamp of the request.
- The HTTP method and requested path.
- The HTTP version in the request line.
- The response status code.

Example of an illustrative log line matching the format described in Oracle's documentation:

```text
127.0.0.1 - - [10/Feb/2021:14:34:11 +0000] "GET /some/subdirectory/ HTTP/1.1" 200 -
```

This is only a format illustration; actual address, timestamp, URL, and status code depend on your requests.

You can read this line as follows:

| Component | Example | Meaning |
| --- | --- | --- |
| Client address | `127.0.0.1` | Client address recorded by the server. |
| Timestamp | `[10/Feb/2021:14:34:11 +0000]` | Time of the request. |
| Request line | `"GET /some/subdirectory/ HTTP/1.1"` | Method, URL path, and HTTP version. |
| Status | `200` | Response status code. |
| Trailing field | `-` | Auxiliary field in the example log format. |

### When to use `info`?

- When you need to know whether the browser actually sent a request to the server.
- When a page loads missing CSS, JavaScript, or images and you want to find the failing request.
- When you want to observe status codes like `200` or `404` without viewing all headers.
- When running the server during routine daily development.

Example run:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

Open the page in a browser or send requests with curl. The server terminal will show corresponding logs. If a CSS request returns `404`, you can inspect the URL and path under the document root.

## 4. `verbose` Level: Viewing Headers and Resource Paths

When deeper diagnosis is needed, choose:

```sh
jwebserver -o verbose -p 8080 -d ./public
```

The `verbose` level retains basic request info and **adds**:

- Request headers sent by the client.
- Response headers returned by the server.
- The absolute path of the requested resource on the server machine.

For example, when a browser loads `/assets/app.css`, verbose logs help inspect the headers involved in the request and response, while showing the exact absolute file the server mapped to. This is helpful when suspecting a wrong document root, MIME type, or header behavior.

### Request inspection example

Start:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o verbose
```

From a second terminal:

```sh
curl -i http://127.0.0.1:8080/assets/app.css
```

Observe the log in the first terminal. Compared to `info`, `verbose` adds headers and the absolute resource path. Depending on the client, headers may include `Host`, `User-Agent`, `Accept`, and other headers.

### When to use `verbose`?

- When you need to know what headers the client sent.
- When checking response headers such as `Content-Type` or response metadata.
- When confirming that a URL maps to the exact right file in the document root.
- When debugging an unusual request where `info` logs lack sufficient detail.

**Do not keep `verbose` enabled continuously if unnecessary.** Verbose logs produce much more output and can make the terminal harder to follow when a page loads many resources. Absolute paths can reveal usernames or directory structures on the development machine. Request headers may also contain sensitive info if sent by clients, such as cookies or tokens. Review logs before sharing them with others.

## 5. `none` Level: Disabling Per-Request Logs

If you do not need to monitor requests on the console, use:

```sh
jwebserver -o none
```

Or:

```sh
jwebserver --output none
```

The `none` level turns off **per-HTTP-request logging**. This is helpful when you just need the server to serve static files and do not want the console flooded by automatic browser requests, such as favicon, CSS, JavaScript, or images.

### `none` does not mean the process is completely silent

Upon successful startup, the server still prints the startup message to `System.out`, including the address, absolute path of the served directory, and access URL. `none` controls request log output; it should not be misunderstood as disabling all startup messages or all process errors.

Example:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o none
```

You still read the URL printed when the server starts, while subsequent requests are not printed as request logs to the console as in `info`/`verbose`.

### When to use `none`?

- When request logs are no longer needed during a static UI preview session.
- When the browser triggers many background requests cluttering the console with too many lines.
- When you want to reduce request information appearing on the terminal.
- When paths have already been verified and you only need the server to keep serving test content.

Do not use `none` as a substitute for access control or data protection. It only changes the log level; it does **not** make the server more private, nor does it alter the bind address, document root, access permissions, or HTTP responses.

## 6. Comparing the Three Log Levels

| Criterion | `none` | `info` | `verbose` |
| --- | --- | --- | --- |
| Per-request logging | No | Yes | Yes |
| Request line / status | Not logged per request | Yes | Yes |
| Request headers | Not logged per request | No extra headers | Yes |
| Response headers | Not logged per request | No extra headers | Yes |
| Absolute resource path | Not logged per request | No detailed path | Yes |
| Default value | No | **Yes** | No |
| Purpose | Reduce request logs | Basic monitoring | Detailed diagnosis |

You can pick the log level according to the question you need to answer:

- **Not sure if requests are reaching the server?** Use `info`.
- **Need to inspect headers or absolute file paths?** Use `verbose`.
- **Finished debugging and don't want per-request logs?** Use `none`.

The three levels only change the information printed to the console. They do not change which resources are served, the port, bind address, HTTP status, or response contents.

## 7. Practice: Observing the Same Request at All Three Levels

### 7.1. Prepare the directory

Create the structure:

```text
demo/
└── public/
    ├── index.html
    └── assets/
        └── app.css
```

File `demo/public/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Test jwebserver Logging</title>
  <link rel="stylesheet" href="/assets/app.css">
</head>
<body>
  <h1>Testing Three Log Levels</h1>
  <p>Load the page and observe the server terminal.</p>
</body>
</html>
```

File `demo/public/assets/app.css`:

```css
body {
  font-family: system-ui, sans-serif;
  max-width: 48rem;
  margin: 3rem auto;
}
```

### 7.2. Run at `info` level

From the `demo` directory:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

Open a second terminal and send:

```sh
curl -i http://127.0.0.1:8080/
curl -I http://127.0.0.1:8080/assets/app.css
curl -i http://127.0.0.1:8080/missing.css
```

Observe the server terminal. You will see basic request logs and corresponding status codes, such as an existing page returning `200` and a missing resource returning `404`.

### 7.3. Run at `verbose` level

Stop the server with Ctrl+C, then restart with the same configuration but change the level:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o verbose
```

Resend the same three requests as in the previous section. Observe the request headers, response headers, and absolute resource paths in the verbose logs.

Compare with the `info` session: HTTP requests and responses do not change just because you chose `verbose`; more information is visible on the console.

### 7.4. Run at `none` level

Stop the server, then run:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o none
```

Resend the same requests from the second terminal. The browser/curl still receives HTTP responses, while the server terminal prints no logs for individual requests. The startup message still appears when the server begins.

### 7.5. Observation results table

| Observed item | none | info | verbose |
| --- | --- | --- | --- |
| Startup message | Yes | Yes | Yes |
| Log for `GET /` | No | Yes | Yes |
| Log for `HEAD /assets/app.css` | No | Yes | Yes |
| Status log for error requests | No | Yes | Yes |
| Request/response headers | Not logged per request | No extra headers | Yes |
| Absolute resource path | Not logged per request | No detailed path | Yes |
| Client HTTP response | Still sent | Still sent | Still sent |

These results separate **logging** from **HTTP handling**: the log option only affects terminal observation.

## 8. Saving Logs to a File with Shell Redirection

The `-o` option selects the log detail level; it is **not** a parameter specifying a log filename. According to the tool documentation, logs are written to the console by default. If you want to save the process output, you can use shell output redirection.

Linux/macOS example:

```sh
jwebserver -p 8080 -d ./public -o verbose > jwebserver.log 2>&1
```

PowerShell example:

```powershell
jwebserver -p 8080 -d .\public -o verbose *> jwebserver.log
```

Command Prompt example:

```bat
jwebserver -p 8080 -d .\public -o verbose > jwebserver.log 2>&1
```

The examples above redirect process output according to shell rules; they do not create a separate log management feature in `jwebserver`. When the process runs in the foreground and output is redirected to a file, the current terminal may no longer display startup/log messages as before. Stop the server with Ctrl+C in the terminal holding the process.

Notes:

- Choose `info` if you only need the request line and status.
- Choose `verbose` when deep diagnosis is needed, then protect the log file as data that may contain sensitive info.
- Use `none` if request logs are not needed; redirection then will not produce useful request logs.
- Check the log destination path and file permissions before sharing.
- Do not publish verbose logs containing tokens, cookies, internal details, or private paths to public places.

## 9. Distinguishing `jwebserver` Logs from JVM Logs

A common misconception is thinking `-o verbose` is equivalent to the `-verbose` option of the `java` command. These two belong to **different layers**:

| Option | Belongs to | Purpose |
| --- | --- | --- |
| `jwebserver -o verbose` | Simple Web Server | Additionally logs request/response headers and the resource's absolute path. |
| `java -verbose:class` | Java launcher/JVM | Displays information about loaded classes. |
| `java -Xlog:...` | JVM Unified Logging | Configures internal JVM logging by tag, level, and output. |

If running the server via module:

```sh
java -m jdk.httpserver -o verbose -p 8080
```

`-o verbose` is placed **after the module name** so it is passed to Simple Web Server. JVM options like `-Xlog:...` are placed **before** `-m`:

```sh
java -Xlog:class+load=info -m jdk.httpserver -o info -p 8080
```

There is no need to enable JVM logging just to view HTTP requests; use `-o info` or `-o verbose` for the right purpose.

## 10. Troubleshooting Common Issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| No request logs appear | Server is running with `-o none` or client has not sent requests to the right server. | Check startup command, URL, bind address, and port; switch to `-o info` to observe. |
| No headers appear | Current level is `info`, not `verbose`. | Stop the server and restart with `-o verbose`. |
| No absolute path appears | Detailed paths are only added in `verbose`. | Use `-o verbose` when checking URL mappings. |
| Terminal has too many lines | `info` logs every request; browsers may send many background requests. | Use `none` when logs are not needed, or filter output with appropriate shell tools. |
| Verbose logs contain sensitive info | Request headers or absolute paths may contain info that should not be shared. | Do not post raw logs publicly; review and redact sensitive data. |
| Cannot find log file after redirection | Redirection path is resolved from the shell's CWD, or the process hasn't written redirected output. | Check CWD, target path, and process status. |
| `java -o verbose -m jdk.httpserver` errors | `-o` is a Simple Web Server parameter, not a launcher option. | Place after the module: `java -m jdk.httpserver -o verbose`. |
| HTTP response unchanged when changing log level | Logging does not control request handling behavior. | This is expected behavior; inspect status/body with curl rather than relying on log volume. |

## 11. Self-Check Exercises

1. Run `jwebserver` without `-o`. Determine the default level and observe a GET request.
2. Run again with `-o info` and then `--output info`. Explain why both produce the same result.
3. Send GET, HEAD, and a non-existent URL request across three sessions: `none`, `info`, and `verbose`. Compare the logs and HTTP responses.
4. Select `verbose`, inspect request headers, response headers, and absolute paths. Explain why logs must be reviewed before sharing.
5. Select `none` and confirm that startup messages can still appear while per-request logs are omitted.
6. Use shell redirection to save output to a file. Identify the CWD, file location, and how to stop the process.
7. Explain the difference between `jwebserver -o verbose` and `java -verbose:class`.

**Completion criteria:** you choose `none`, `info`, or `verbose` properly according to your needs, understand what extra logs are added at the verbose level, know that none only turns off request logs, distinguish server logs from JVM logs, and protect log files containing sensitive info.

## 12. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): `-o`/`--output` option, default `info` level, request log format, and additional details at `verbose` level.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): launcher options and JVM logging, helping distinguish JVM logs from Simple Web Server logs.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): context of Simple Web Server introduced in Java 18.
