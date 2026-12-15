# Using a Browser, curl, or curl.exe to Check 200, 404, HEAD, and Filenames with Unicode Characters

## 1. Practice Objectives

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command to serve a static directory tree during development, testing, and debugging. The tool remains present on modern JDKs, including JDK 27.

This lesson guides you in checking a static resource in three ways:

- **Browser:** open the URL and observe statuses in the Network panel.
- **curl on Linux/macOS:** send GET, HEAD, and inspect response headers.
- **curl.exe on Windows:** perform equivalent tests in PowerShell or Command Prompt.

You will test four scenarios:

1. An existing file returns `200 OK`.
2. A non-existent file returns `404 Not Found`.
3. HEAD returns status and headers without a response body.
4. Filenames with Vietnamese diacritics and spaces are properly represented in URLs via UTF-8 percent-encoding.

> **Scope:** `jwebserver` only serves static files over HTTP/1.1 and supports GET/HEAD. The tool is designed for development, testing, and debugging; it is not a production server.

## 2. Understanding the Statuses to Check

### 2.1. 200 OK

`200 OK` indicates the server processed the request successfully. When GETting an existing file inside the document root, the response typically looks like:

```http
HTTP/1.1 200 OK
Content-type: text/plain
Content-length: 28

Tệp mẫu đang được phục vụ.
```

Actual headers and body depend on the file, MIME mapping, and JDK. What to verify is status 200 and whether the content matches the file created.

### 2.2. 404 Not Found

`404 Not Found` indicates the server did not find a resource matching the URL or does not serve that resource.

Example:

```http
HTTP/1.1 404 Not Found
```

With GET, the response may contain an error description body. Do not rely on the error body text since the primary check target is the status code.

Some common causes:

- Filename mistyped.
- File not located under the document root.
- Wrong uppercase/lowercase on a case-sensitive filesystem.
- URL contains spaces or improperly encoded Unicode characters.
- Path points to a hidden file or symbolic link excluded from serving scope by Simple Web Server.

### 2.3. HEAD

HEAD requests the resource metadata similarly to GET, except the server does not send a response body.

Example:

```http
HEAD /sample.txt HTTP/1.1
Host: 127.0.0.1:8000
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-type: text/plain
Content-length: 28
```

For the same resource and request conditions, HEAD typically returns the status corresponding to GET. If the file does not exist, HEAD also typically returns 404, with no response body.

**HEAD is not GET with the body hidden in the terminal.** HEAD is a distinct HTTP method. The client sends HEAD and the server does not send response content.

## 3. Preparing the Document Root

Create a test directory:

```text
jwebserver-demo/
└── public/
    ├── index.html
    ├── sample.txt
    └── tai-lieu.txt
```

File `index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Test jwebserver</title>
</head>
<body>
  <h1>Simple Web Server</h1>
  <p>This page is used to test GET, HEAD, and HTTP statuses.</p>
  <a href="/sample.txt">Open sample file</a>
</body>
</html>
```

File `sample.txt`:

```text
Tệp mẫu đang được phục vụ.
```

File `tai-lieu.txt`:

```text
Tai lieu khong dau de kiem tra duong dan co ban.
```

You can create the files using an editor or terminal. What matters is keeping the exact filenames and saving them under the `public` directory.

### 3.1. Creating files on Linux/macOS

From the `jwebserver-demo` directory:

```sh
mkdir -p public
printf '%s\n' '<!doctype html><html lang="en"><head><meta charset="UTF-8"><title>jwebserver</title></head><body><h1>Simple Web Server</h1></body></html>' > public/index.html
printf '%s\n' 'Tệp mẫu đang được phục vụ.' > public/sample.txt
printf '%s\n' 'Tai lieu khong dau de kiem tra duong dan co ban.' > public/tai-lieu.txt
```

### 3.2. Creating files on Windows PowerShell

From the `jwebserver-demo` directory:

```powershell
New-Item -ItemType Directory -Force -Path '.\public' | Out-Null

$html = @'
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Test jwebserver</title>
</head>
<body>
  <h1>Simple Web Server</h1>
</body>
</html>
'@

[System.IO.File]::WriteAllText(
    (Join-Path $PWD 'public\index.html'),
    $html,
    [System.Text.UTF8Encoding]::new($false)
)

[System.IO.File]::WriteAllText(
    (Join-Path $PWD 'public\sample.txt'),
    'Tệp mẫu đang được phục vụ.',
    [System.Text.UTF8Encoding]::new($false)
)
```

The PowerShell snippet uses `UTF8Encoding($false)` to write UTF-8 without a BOM. This makes the test content more predictable.

## 4. Starting `jwebserver`

From the parent directory containing `public`, run:

```sh
jwebserver -b 127.0.0.1 -p 8000 -d ./public -o info
```

Meaning:

| Option | Meaning |
| --- | --- |
| `-b 127.0.0.1` | Listen only on loopback of the current machine. |
| `-p 8000` | Listen on port 8000. |
| `-d ./public` | Select the document root. |
| `-o info` | Print requests and statuses to the terminal. |

Upon successful startup, the server prints the address and served directory. Base URL:

```text
http://127.0.0.1:8000/
```

Keep the server terminal open. Open a second terminal or a browser to send requests.

If the `jwebserver` command is not recognized, check your active JDK and PATH:

```sh
java -version
jwebserver -version
```

Do not confuse failure to connect with HTTP 404. If the server is not running or the port is wrong, the client does not receive an HTTP response status.

## 5. Checking with a Browser

### 5.1. Open an existing file

Open:

```text
http://127.0.0.1:8000/
```

The `index.html` page is served. Next, open directly:

```text
http://127.0.0.1:8000/sample.txt
```

You will see the text file's content.

### 5.2. Open a non-existent file

Open the URL:

```text
http://127.0.0.1:8000/not-found.txt
```

The server returns `404 Not Found`. The browser may display an error page or error body sent by the server; visual rendering is not the sole way to confirm status.

### 5.3. View status in the Network panel

In Chrome or Edge:

1. Open Developer Tools with `F12` or `Ctrl+Shift+I`.
2. Select the **Network** tab.
3. Enable **Disable cache** while DevTools is open to avoid using cached old responses.
4. Reload the page or enter the URL to test.
5. Select the corresponding request in the list.
6. Check the **Status** column or **Headers → General → Status Code**.

The Network panel shows request URL, method, status code, and response headers. For GET requests, select the **Response** tab to see the content returned by the server.

### 5.4. Distinguishing HTTP 404 from connection errors

The two situations exhibit different signs:

| Symptom in browser | Meaning |
| --- | --- |
| Request has status `404` | Connected to the server and the server returned HTTP response 404. |
| Request has status `200` | Server returned a successful response. |
| `(failed)`, `ERR_CONNECTION_REFUSED` | Could not establish a connection to the server; no HTTP status from server. |
| Request redirects then succeeds | Received a redirect response, after which the browser sent a follow-up request. |

Do not conclude the server returned 404 simply because the browser shows a "This site can't be reached" page. A connection error is not an HTTP 404 response.
## 6. Checking with curl on Linux/macOS

### 6.1. GET an existing file and view both headers/body

```sh
curl -i http://127.0.0.1:8000/sample.txt
```

The `-i` option shows response headers along with the response body.

Expected result:

- Status `200 OK`.
- `Content-Type` header describing data type.
- Body containing `Tệp mẫu đang được phục vụ.`.

### 6.2. GET a non-existent file

```sh
curl -i http://127.0.0.1:8000/not-found.txt
```

Expected result is `404 Not Found`. If there is an error body, curl prints it after the headers.

### 6.3. Send HEAD

```sh
curl -I http://127.0.0.1:8000/sample.txt
```

`-I` (or `--head`) causes curl to send HTTP HEAD. The output contains status and headers, with no response body.

Check HEAD on a non-existent file:

```sh
curl -I http://127.0.0.1:8000/not-found.txt
```

Expected result is status `404`, with no body.

### 6.4. Print only the status code

When scripting checks across many URLs, you can extract just the status:

```sh
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8000/sample.txt
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8000/not-found.txt
```

In this example:

- `-sS` hides the progress meter while still showing curl error messages.
- `-o /dev/null` discards the body client-side.
- `-w` prints the HTTP code after the request completes.

The command above still sends GET. Discarding the body via `-o` does not turn the request into HEAD.

### 6.5. Use verbose mode to see the request line

```sh
curl -v http://127.0.0.1:8000/sample.txt
```

In verbose output:

- Lines beginning with `&gt;` are request data curl sends out.
- Lines beginning with `&lt;` are the status line and headers the server sends back.

You can confirm the request line is GET and the response line is `HTTP/1.1 200 OK`.

## 7. Checking with curl.exe on Windows

### 7.1. Why invoke curl.exe?

Windows PowerShell 5.1 defines an alias named `curl` pointing to `Invoke-WebRequest`. That alias has different parameter syntax from real curl.

To use the actual curl, invoke:

```powershell
curl.exe -i http://127.0.0.1:8000/sample.txt
```

You can inspect how PowerShell resolves the command name:

```powershell
Get-Command curl -All
Get-Command curl.exe
```

PowerShell 7+ does not define a default `curl` alias, yet calling `curl.exe` explicitly keeps examples consistent across versions.

### 7.2. GET an existing file

```powershell
curl.exe -i http://127.0.0.1:8000/sample.txt
```

Confirm status `200 OK` and body content.

### 7.3. GET a non-existent file

```powershell
curl.exe -i http://127.0.0.1:8000/not-found.txt
```

Confirm status `404 Not Found`.

### 7.4. HEAD an existing file

```powershell
curl.exe -I http://127.0.0.1:8000/sample.txt
```

Confirm status and headers are returned, without file content.

### 7.5. HEAD a non-existent file

```powershell
curl.exe -I http://127.0.0.1:8000/not-found.txt
```

Confirm status `404`. No response body.

### 7.6. Print only the status code in PowerShell

```powershell
curl.exe -sS -o NUL -w "HTTP %{http_code}\n" http://127.0.0.1:8000/sample.txt
curl.exe -sS -o NUL -w "HTTP %{http_code}\n" http://127.0.0.1:8000/not-found.txt
```

On Windows, `NUL` is the null device for discarding output, similar to `/dev/null` on Unix-like systems.

## 8. Accurately Understanding GET, HEAD, and curl Options

Options often confused:

| Command | HTTP method | Result on curl's side |
| --- | --- | --- |
| `curl -i URL` | GET | Prints headers and body. |
| `curl -I URL` | HEAD | Prints headers, receives no body. |
| `curl -v URL` | GET | Prints request/response info for debugging; body is still printed unless output is redirected. |
| `curl -sS -o /dev/null URL` | GET | Sends GET but discards body on the client side. |
| `curl -X HEAD URL` | Custom method string HEAD | Only changes the method string; not fully equivalent to curl's dedicated HEAD option. |

Use `-I` when you want to test HEAD. There is no need to combine `-X HEAD` with `-I`.

HEAD sends no body yet may still include `Content-Length`. If this header appears, it describes the body length that the corresponding GET would send, not a HEAD body length.
## 9. Checking Filenames with Vietnamese Diacritics and Spaces

Filenames can contain Unicode. Example:

```text
public/
└── tài liệu.txt
```

File content:

```text
Nội dung tiếng Việt trong tệp có tên Unicode.
```

When constructing a URL for this resource, the UTF-8 bytes of the filename must be represented using percent-encoding.

### 9.1. Creating a Unicode file on Linux/macOS

From the `jwebserver-demo` directory:

```sh
printf '%s\n' 'Nội dung tiếng Việt trong tệp có tên Unicode.' > 'public/tài liệu.txt'
```

Quotes make the shell treat the entire filename containing spaces as a single argument.

### 9.2. Creating a Unicode file on Windows PowerShell

```powershell
[System.IO.File]::WriteAllText(
    (Join-Path $PWD 'public\tài liệu.txt'),
    'Nội dung tiếng Việt trong tệp có tên Unicode.',
    [System.Text.UTF8Encoding]::new($false)
)
```

Verify the filename:

```powershell
Get-ChildItem -LiteralPath '.\public' | Select-Object Name
```

On Windows, use `-LiteralPath` when inspecting paths with special characters to avoid unintended wildcard parsing.

### 9.3. Why don't URLs preserve spaces and Unicode literally?

URIs use a constrained character set. Characters not allowed to appear directly in a URI must be represented using percent-encoding.

For Unicode names, the interoperable approach is:

1. Encode characters into UTF-8 bytes.
2. For each byte needing escaping, write a percent sign `%` followed by two hexadecimal digits.

The name:

```text
tài liệu.txt
```

becomes represented in the URL path as:

```text
t%C3%A0i%20li%E1%BB%87u.txt
```

Where:

- `%C3%A0` represents the character `à` in UTF-8.
- `%20` represents a space.
- `%E1%BB%87` represents the character `ệ` in UTF-8.

Thus the full URL is:

```text
http://127.0.0.1:8000/t%C3%A0i%20li%E1%BB%87u.txt
```

Browsers may display the readable Unicode name in the address bar, while the actual request URL sent over HTTP uses the percent-encoded representation.

### 9.4. Testing Unicode in a browser

Type the following URL into the address bar:

```text
http://127.0.0.1:8000/tài%20liệu.txt
```

The browser normalizes Unicode characters in the URL. Open the Network panel and select the request to view Request URL, status, and response.

Expected results:

- Status `200 OK`.
- Response content is the text inside the file.
- Request URL represents Unicode bytes using percent-encoding.

If you get 404, check the filename on the filesystem and ensure the URL is constructed from that exact name.

### 9.5. Testing Unicode with curl on Linux/macOS

Use the percent-encoded URL:

```sh
curl -i 'http://127.0.0.1:8000/t%C3%A0i%20li%E1%BB%87u.txt'
```

Test HEAD:

```sh
curl -I 'http://127.0.0.1:8000/t%C3%A0i%20li%E1%BB%87u.txt'
```

Expected results are GET 200 with body and HEAD 200 without body, respectively.

curl can automatically percent-encode non-ASCII bytes in a provided URL. However, spaces still must be URL-encoded. Using an explicit percent-encoded URL avoids depending on terminal or shell encoding.

### 9.6. Testing Unicode with curl.exe in PowerShell

PowerShell can generate an encoded path segment using `Uri.EscapeDataString`:

```powershell
$segment = [Uri]::EscapeDataString('tài liệu.txt')
$url = "http://127.0.0.1:8000/$segment"

$segment
curl.exe -i $url
curl.exe -I $url
```

Expected value of `$segment`:

```text
t%C3%A0i%20li%E1%BB%87u.txt
```

`EscapeDataString` is suitable for encoding a single path segment. Do not use `URLEncoder` to encode path segments: `URLEncoder` is meant for HTML form encoding and represents spaces with `+`, whereas in a URI path spaces are represented by `%20`.

### 9.7. Avoiding double percent-encoding

If the name is already encoded:

```text
t%C3%A0i%20li%E1%BB%87u.txt
```

do not pass that same string into `EscapeDataString` a second time. Each `%` character will be encoded as `%25`, leading to a URL like:

```text
t%25C3%25A0i%2520li%25E1%25BB%2587u.txt
```

When decoded once by the server, it receives a string containing literal `%C3` characters instead of the original Unicode name, causing a 404.

Practical rules:

- If the input is an unencoded Unicode filename, encode it exactly once.
- If the input is already a percent-encoded URL path, keep it as is.
- Do not mix encoded strings and unencoded Unicode strings in the same step.
## 10. Other Special Characters in Filenames

Besides Vietnamese diacritics and spaces, several characters carry special meaning in URIs:

| Character | Meaning in URI | How to handle when part of filename data |
| --- | --- | --- |
| Space | Cannot be used literally in a curl URL. | Encode as `%20`. |
| `#` | Starts fragment; fragments are not sent as paths to the server. | Encode as `%23`. |
| `?` | Starts query string. | Encode as `%3F`. |
| `%` | Starts percent-encoding. | Encode as `%25` if literal character. |
| `+` | Valid character in path; does not automatically mean space. | Keep literal or percent-encode consistently with URL generation. |

If a file is named `report#1.txt` and the sent URL is:

```text
http://127.0.0.1:8000/report#1.txt
```

then `#1.txt` is a fragment and is not sent in the request path. You must use:

```text
http://127.0.0.1:8000/report%231.txt
```

Similarly, a name with a literal question mark needs `?` encoded as `%3F` so the server does not mistake it for a query delimiter.

## 11. Unicode Filenames and Filesystem Differences

A Unicode URL succeeds only when the decoded name matches the name on the filesystem used by the server.

Reasons names may look alike yet fail to match:

- Different uppercase/lowercase on a case-sensitive filesystem.
- Filename contains a regular space while URL uses another whitespace character.
- Vietnamese diacritics in composed vs. decomposed Unicode form.
- Shell or terminal passes the string in the wrong encoding.
- Filename contains special characters not percent-encoded or double-encoded.

Some filesystems have their own Unicode normalization rules. If names look identical yet requests return 404, copy the exact name from the filesystem or generate the URL by encoding the exact string read back from disk rather than retyping it manually.

Do not assume every filesystem treats two visually equivalent Unicode strings as the same name.

## 12. Quick Testing with a Test Matrix

Suppose `index.html`, `sample.txt`, and `tài liệu.txt` all reside under the document root.

| Request | Method | Expected result | Body |
| --- | --- | --- | --- |
| `/` | GET | `200` | Index content. |
| `/sample.txt` | GET | `200` | File content. |
| `/not-found.txt` | GET | `404` | May have error body. |
| `/sample.txt` | HEAD | `200` | No body. |
| `/not-found.txt` | HEAD | `404` | No body. |
| `/t%C3%A0i%20li%E1%BB%87u.txt` | GET | `200` | Unicode file content. |
| `/t%C3%A0i%20li%E1%BB%87u.txt` | HEAD | `200` | No body. |
| `/wrong-name.txt` | GET | `404` | May have error body. |

Actual statuses must be verified on the running server. If a directory URL lacks a trailing `/`, the server may return `301` to normalize the URL before handling index or directory listing.

## 13. Comparing the Three Testing Methods

| Need | Browser | curl / curl.exe |
| --- | --- | --- |
| View HTML/txt content | Open URL. | GET with `-i`. |
| Check 200/404 | Network panel. | `-i` or `-w "%{http_code}"`. |
| Check HEAD | Use same-origin Console fetch or request tool. | `-I`. |
| View response headers | Network → Headers. | `-i`, `-I`, or `-v`. |
| Check Unicode URL | Enter Unicode name in address bar and inspect Request URL. | UTF-8 percent-encode or generate segment via `Uri.EscapeDataString`. |
| Repeat tests in scripts | Hard to automate via manual interaction. | Easy to script commands and assert statuses. |

### 13.1. Sending HEAD via Browser Console

If the page is open on the same origin `http://127.0.0.1:8000`, you can open DevTools → Console and run:

```javascript
fetch("/sample.txt", { method: "HEAD" })
  .then(response => {
    console.log("status:", response.status);
    console.log("content-type:", response.headers.get("content-type"));
    console.log("content-length:", response.headers.get("content-length"));
  });
```

The output displays status and certain response headers. HEAD provides no content to read from the response body.

To test a non-existent URL:

```javascript
fetch("/not-found.txt", { method: "HEAD" })
  .then(response => console.log("status:", response.status));
```

Expected result is 404.

## 14. Reading `jwebserver` Request Logs

With the default `info` log level, the server terminal records method, request path, and status. Illustrative example:

```text
127.0.0.1 - - [27/Nov/2026:05:00:00 +0000] "GET /sample.txt HTTP/1.1" 200 -
127.0.0.1 - - [27/Nov/2026:05:00:01 +0000] "HEAD /sample.txt HTTP/1.1" 200 -
127.0.0.1 - - [27/Nov/2026:05:00:02 +0000] "GET /not-found.txt HTTP/1.1" 404 -
127.0.0.1 - - [27/Nov/2026:05:00:03 +0000] "GET /t%C3%A0i%20li%E1%BB%87u.txt HTTP/1.1" 200 -
```

This is an illustrative log format example; timestamps, paths, and statuses depend on actual requests. Use logs to cross-check the method and status observed by the browser or curl.

If you also need headers and the resource's absolute path, start with:

```sh
jwebserver -b 127.0.0.1 -p 8000 -d ./public -o verbose
```

The `verbose` level is helpful when debugging, though it prints extra request info. Review logs before sharing.

## 15. Troubleshooting Common Issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Browser reports unable to connect | Server not running or wrong port/bind address. | Check startup banner and loopback URL. |
| Existing file URL returns 404 | File is outside document root or path name is wrong. | Check directory tree and request path. |
| GET returns 200 but body is unexpected | Accessing the wrong file or file content was not saved/updated. | View Response tab or `curl -i` output. |
| HEAD returns 200 with no body | Expected HEAD behavior. | Use GET if you need to read content. |
| HEAD returns 404 | Resource not found or not served. | Test the same URL with GET and inspect the document root. |
| curl reports invalid URL with spaces | Spaces were not percent-encoded. | Use `%20` or `Uri.EscapeDataString`. |
| Unicode file returns 404 | Filename or percent-encoding mismatch. | UTF-8 encode once and verify filename on filesystem. |
| Unicode URL turns into `%25C3...` | Percent-encoding was applied twice. | Use the original name string or already-encoded URL; do not re-encode. |
| URL with `#` fails to find file | Everything after `#` is a fragment and not sent in path. | Encode the literal character as `%23`. |
| URL with `?` is handled wrongly | Question mark starts a query string. | Encode the literal character as `%3F`. |
| PowerShell `curl` gives different results | Windows PowerShell 5.1 has a `curl` alias. | Invoke `curl.exe`. |
| DevTools does not show new requests | Cache or Network panel opened after request finished. | Open DevTools first, enable Disable cache, and reload. |
| Directory request returns 301 | Directory URL lacks trailing `/`. | Follow redirect or use URL with trailing `/`. |
| Logs show no requests | `none` log level selected or requests did not reach this server. | Use `-o info`, check port and URL. |

## 16. Self-Check Exercises

1. Open `http://127.0.0.1:8000/` in a browser. Find the document status in the Network panel.
2. Open an existing file and record status, Content-Type, and body content.
3. Open a non-existent URL. Confirm the Network panel shows 404.
4. Use `curl -i` to send GET to an existing file and a non-existent file. Compare responses.
5. Use `curl -I` to send HEAD to the same two URLs. Confirm status and absence of response body.
6. Use `curl -v` to identify the request line and response status line.
7. Create `tài liệu.txt` and access it from a browser.
8. Use `/t%C3%A0i%20li%E1%BB%87u.txt` to GET and HEAD the Unicode file.
9. In PowerShell, use `Uri.EscapeDataString` to create a path segment and send requests with `curl.exe`.
10. Create a filename containing `#`. Access it using a `%23`-encoded URL and explain why the unencoded URL fails.
11. Construct a double percent-encoded URL and observe why the server fails to find the file.
12. Read the request log and match method, path, and status with curl output.

**Completion criteria:** you can use a browser, curl, and curl.exe to check 200/404; distinguish GET from HEAD; inspect status, headers, and body; construct proper URLs for Unicode filenames via UTF-8 percent-encoding; handle spaces and special characters; and recognize that connection errors differ from HTTP 404.

## 17. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): static file serving scope, HTTP/1.1, GET/HEAD, document root, and request logging.
- [RFC 9110 — HTTP Semantics, Section 9.3.2 HEAD](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2): HEAD semantics and the rule against sending response content.
- [RFC 9110 — Section 15.3.1 200 OK](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.1): meaning of status 200.
- [RFC 9110 — Section 15.5.5 404 Not Found](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.5): meaning of status 404.
- [RFC 3986 — URI Generic Syntax, Sections 2.1, 2.4 and 2.5](https://www.rfc-editor.org/rfc/rfc3986.html): percent-encoding, when to encode/decode, and representing Unicode data in UTF-8.
- [curl URL syntax](https://curl.se/docs/url-syntax.html): curl URL rules, spaces requiring encoding, and non-ASCII bytes being percent-encoded.
- [curl man page](https://curl.se/docs/manpage.html): `-i`, `-I`, `-v`, `-o`, and `-w` options.
- [Microsoft Learn — curl on Windows](https://learn.microsoft.com/en-us/windows/curl/): using curl on Windows and note on the `curl` alias in Windows PowerShell 5.1.
- [Chrome DevTools — Network features reference](https://developer.chrome.com/docs/devtools/network/reference): viewing status, request URL, method, and request/response headers in the Network panel.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): percent-encoding rules and special character handling in URLs.
