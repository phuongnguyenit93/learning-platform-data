# Mapping URIs to Files and Directories in the Static Resource Tree

## 1. From URI to Resource on Disk

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command to serve static resources during development, testing, and debugging. This feature continues to be supported on modern JDKs, including JDK 27.

When a browser sends a request such as:

```http
GET /assets/app.css HTTP/1.1
Host: 127.0.0.1:8080
```

Simple Web Server determines which resource to serve by mapping **the path in the URI** into the directory tree chosen as the document root. If the document root is `/workspace/site`, the path `/assets/app.css` corresponds to the file:

```text
/workspace/site/assets/app.css
```

Overall flow:

```text
HTTP request
GET /assets/app.css
        |
        v
Extract URI path: /assets/app.css
        |
        v
Join/resolve path inside document root
/workspace/site
        |
        v
/workspace/site/assets/app.css
        |
        v
Check resource
   |            |
   | file       | directory
   v            v
Return body   Look for index file
                  |
             +----+----+
             |         |
         Has index   No index
             |         |
             v         v
       Return index  Directory listing
```

This is a useful model for understanding why a URL path is not an OS absolute path, and why selecting the right document root with `-d` matters so much.

> **Scope:** Simple Web Server serves static files over HTTP/1.1, suitable for development, testing, and debugging. The tool does not provide HTTPS, HTTP/2, authentication, or dynamic web business logic processing; do not use it as a production server.

## 2. URI Structure and the Part Used to Locate Files

An HTTP URI can have the form:

```text
http://127.0.0.1:8080/products/item.html?lang=vi#details
\___/   \____________/ \__/ \____________/ \______/ \_____/
scheme      authority   port     path        query  fragment
```

Components to distinguish:

| Component | Example | Role |
| --- | --- | --- |
| Scheme | `http` | Specifies the protocol. |
| Authority/host | `127.0.0.1` | Specifies the target host. |
| Port | `8080` | Specifies the HTTP server port. |
| Path | `/products/item.html` | Path segment mapped to a resource under the document root. |
| Query | `?lang=vi` | Query data attached to the URI; not a directory/filename. |
| Fragment | `#details` | Client-side anchor; browsers do not send fragments in HTTP requests. |

For Simple Web Server, the **URI path** determines the requested file or directory. The query string does not become part of a filename. For example:

```text
http://127.0.0.1:8080/products/item.html?lang=vi
```

still requests the resource path `/products/item.html`. The `lang=vi` part does not make the server look for a file named `item.html?lang=vi`.

Similarly, the fragment `#details` only has meaning on the client side and is not sent in the HTTP request line. The server does not look for a file whose name includes `#details`.

## 3. Mapping Paths into the Document Root

Suppose the directory structure is:

```text
web-root/
├── index.html
├── about.html
├── css/
│   └── app.css
├── js/
│   └── app.js
├── images/
│   └── logo.png
└── data/
    └── products.json
```

Run the server from the parent directory of `web-root`:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./web-root
```

The document root is now the `web-root` directory. URL paths are mapped as follows:

| Request path | Resource looked up under document root |
| --- | --- |
| `/` | Root directory `web-root/`; if an index file exists, serves the index. |
| `/about.html` | `web-root/about.html`. |
| `/css/app.css` | `web-root/css/app.css`. |
| `/js/app.js` | `web-root/js/app.js`. |
| `/images/logo.png` | `web-root/images/logo.png`. |
| `/data/products.json` | `web-root/data/products.json`. |
| `/missing.html` | No corresponding resource; request typically receives `404 Not Found`. |

**The leading `/` in the URL denotes the root of the served resource tree**, not a drive root like `C:\` or the OS root directory `/`.

If you change the document root, the same URI path maps to a different physical location. For example:

```sh
# Root is web-root:
jwebserver -d ./web-root -p 8080

# Root is web-root/public:
jwebserver -d ./web-root/public -p 8080
```

With the second command, the URL `/css/app.css` looks for the file in `web-root/public/css/app.css`, not `web-root/css/app.css`. Always cross-check the URI path against the actual document root.

## 4. How Does the Server Handle Files and Directories?

According to the tool's documentation, `GET` requests are mapped into three main cases.

### 4.1. URI points to a file

If the requested resource is a file, the server returns that file's content.

Example:

```text
GET /about.html
       |
       v
web-root/about.html
       |
       v
HTTP response containing HTML content
```

Test with:

```sh
curl -i http://127.0.0.1:8080/about.html
```

If the file exists and can be served, the client receives a successful response with its content. The `Content-Type` header indicates the content type inferred by the server from its built-in MIME table.

### 4.2. URI points to a directory with an index file

If the requested resource is a directory and that directory contains an index file, the server returns the content of the index file.

Example:

```text
web-root/
└── docs/
    ├── index.html
    └── guide.html
```

Request:

```http
GET /docs/ HTTP/1.1
```

is handled using the index content inside the `docs` directory (e.g., `docs/index.html`). Users can access the directory page via the URL `http://127.0.0.1:8080/docs/`.

A file named `index.html` is a common example. Place the index file in the right location and test the actual behavior of the JDK you are using; do not assume any arbitrary filename automatically becomes a default page.

### 4.3. URI points to a directory without an index file

If the directory lacks an index file, Simple Web Server returns an HTML page listing the names of accessible files and subdirectories inside that directory.

Example:

```text
web-root/
└── downloads/
    ├── report.pdf
    ├── sample.csv
    └── images/
        └── chart.png
```

A request to:

```text
http://127.0.0.1:8080/downloads/
```

can display a directory listing containing `report.pdf`, `sample.csv`, and the `images` directory. Users can click links to access child resources.

**Directory listing is a built-in behavior of the tool**, not a search API or an authorized data catalog. Do not leave private documents or sensitive files in the served directory tree assuming users will not find them.

### 4.4. Behavior summary table

| Resource type | Behavior for GET |
| --- | --- |
| Existing and servable file | Returns file content. |
| Directory with an index file | Returns index file content. |
| Directory without an index file | Returns an HTML directory listing. |
| Non-existent or unservable path | Typically returns `404 Not Found`. |
| Hidden file or symbolic link | Neither listed nor served. |

## 5. MIME Types Are Determined Automatically

Simple Web Server uses a **built-in MIME table** to determine the `Content-Type` matching the file extension. Examples mentioned in Oracle's documentation:

| Extension | Example MIME type |
| --- | --- |
| `.html` | `text/html` |
| `.java` | `text/plain` |

This means the server does not execute Java files or treat Java source code as a web application; `.java` files are served as plain text according to the corresponding MIME type.

For other file types such as CSS, JavaScript, SVG, JSON, PNG, or PDF, the content type is inferred from the JDK's MIME table. If a browser renders incorrectly or downloads instead of rendering as expected, inspect the `Content-Type` header rather than guessing from the filename.

Using curl:

```sh
curl -I http://127.0.0.1:8080/index.html
curl -I http://127.0.0.1:8080/css/app.css
curl -I http://127.0.0.1:8080/data/products.json
```

Look for the header:

```text
Content-Type: text/html
```

Actual values depend on the file and the JDK's MIME table. Do not assert a specific MIME type without inspecting the response headers in your running environment.

## 6. URI Encoding: Spaces and Special Characters in Filenames

URLs cannot represent every character typed directly into a path. Characters requiring encoding are represented using **percent-encoding**, consisting of a percent sign followed by two hexadecimal digits.

For example, a directory containing spaces:

```text
web-root/
└── user guides/
    └── getting started.html
```

In a URL, a space is represented by `%20`:

```text
http://127.0.0.1:8080/user%20guides/getting%20started.html
```

Verification example:

```sh
curl -i "http://127.0.0.1:8080/user%20guides/getting%20started.html"
```

Notes:

- URLs use percent-encoding for characters that cannot or should not appear directly in a URI.
- Do not arbitrarily encode path separators `/`.
- `?` introduces a query string; if a filename contains this character, handle encoding properly so it is not interpreted as a query.
- `#` introduces a fragment; fragments are not sent to the server.
- When filenames contain non-ASCII characters, use proper URL encoding and test the actual URL in a browser/curl.

Do not confuse URI percent-encoding with how the shell handles quotes. Quotes in the curl example help the shell keep the URL as one argument; `%20` is how a space is represented inside the URI.

## 7. Query Strings Are Not Filenames

Consider two URLs:

```text
http://127.0.0.1:8080/products.json
http://127.0.0.1:8080/products.json?category=books
```

Both have the URI path `/products.json`. The query `category=books` does not make Simple Web Server look for a different file named `products.json?category=books`.

Simple Web Server is a static server; it does not interpret queries to filter JSON content or run search logic. If you want to mock different URLs using static data, organize files/directories into matching paths, for example:

```text
web-root/
└── products/
    ├── books.json
    ├── electronics.json
    └── all.json
```

The URLs:

```text
/products/books.json
/products/electronics.json
/products/all.json
```

each map to a different file. Selecting content based on query strings requires a backend or a handler with custom logic.

## 8. GET and HEAD During Resource Mapping

Simple Web Server serves idempotent `GET` and `HEAD` requests. These two methods allow inspecting resources in different ways:

- **GET:** requests the resource content; the server returns the response body when a file is found or generates a directory listing.
- **HEAD:** requests the corresponding metadata/headers without sending a response body.

Example:

```sh
# Fetch file content:
curl -i http://127.0.0.1:8080/about.html

# Inspect headers only:
curl -I http://127.0.0.1:8080/about.html
```

If the file does not exist, both GET and HEAD receive the corresponding error status, such as `404`. HEAD is useful for checking `Content-Type` or metadata without downloading the entire content.

Write methods like `POST`, `PUT`, or `DELETE` do not turn Simple Web Server into an API capable of updating data. Requests outside GET/HEAD receive `501 Not Implemented` or `405 Method Not Allowed` depending on the case/implementation.

## 9. Hidden Files and Symbolic Links

According to the tool documentation, **hidden files and symbolic links are neither listed nor served**.

Example:

```text
web-root/
├── index.html
├── .env
├── .git/
├── public.txt
└── external-link -> /some/other/location
```

When a directory listing is generated, hidden entries like `.env`, `.git`, and symbolic links are excluded from the list; they are also not served per the documented behavior.

However, do not rely on this rule as your sole security layer:

- Do not put secrets, tokens, private keys, or personal data inside the document root.
- Do not use symlinks to intentionally bring data outside the resource tree in.
- Only select a reviewed public directory via `-d`.
- Inspect directory contents before binding to a LAN or wildcard address.
- Remember that directory listing can reveal filenames and subdirectory structures.

## 10. Practice: Mapping URIs to a Small Website

### 10.1. Create the directory tree

Create the structure:

```text
demo/
└── public/
    ├── index.html
    ├── about.html
    ├── assets/
    │   └── site.css
    ├── docs/
    │   ├── index.html
    │   └── guide.html
    ├── files/
    │   ├── sample.txt
    │   └── user guides/
    │       └── start here.html
    └── data/
        └── products.json
```

Content of `demo/public/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>URI mapping demo</title>
  <link rel="stylesheet" href="/assets/site.css">
</head>
<body>
  <h1>URIs Mapped to Document Root</h1>
  <ul>
    <li><a href="/about.html">About</a></li>
    <li><a href="/docs/">Documentation</a></li>
    <li><a href="/files/">Sample Files</a></li>
    <li><a href="/data/products.json">JSON</a></li>
  </ul>
</body>
</html>
```

Content of `demo/public/assets/site.css`:

```css
body {
  font-family: system-ui, sans-serif;
  max-width: 48rem;
  margin: 2rem auto;
  line-height: 1.6;
}
```

Content of `demo/public/docs/index.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="UTF-8"><title>Docs index</title></head>
<body><h1>Index page of the docs directory</h1></body>
</html>
```

Content of `demo/public/docs/guide.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="UTF-8"><title>Guide</title></head>
<body><h1>Detailed Guide</h1></body>
</html>
```

Content of `demo/public/files/sample.txt`:

```text
This is a static text file.
```

Content of `demo/public/data/products.json`:

```json
{
  "products": [
    { "id": 1, "name": "Notebook" },
    { "id": 2, "name": "Pen" }
  ]
}
```

### 10.2. Start the server

From the `demo` directory:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

Open the URL:

```text
http://127.0.0.1:8080/
```

### 10.3. Test different URIs

```sh
# Direct file:
curl -i http://127.0.0.1:8080/about.html

# Directory with index:
curl -i http://127.0.0.1:8080/docs/

# Directory without index:
curl -i http://127.0.0.1:8080/files/

# File in a subdirectory:
curl -i http://127.0.0.1:8080/data/products.json

# Filename containing spaces:
curl -i "http://127.0.0.1:8080/files/user%20guides/start%20here.html"

# Non-existent resource:
curl -i http://127.0.0.1:8080/not-found.html
```

Expected results:

| URI | Behavior |
| --- | --- |
| `/about.html` | Returns content of `about.html`. |
| `/docs/` | Returns content of `docs/index.html`. |
| `/files/` | Directory listing because there is no index file. |
| `/data/products.json` | Returns static JSON content. |
| `/files/user%20guides/start%20here.html` | Returns the file with spaces in its name after URI processing. |
| `/not-found.html` | `404 Not Found`. |

After testing, press Ctrl+C to stop the server.

## 11. Diagnosing URI Mapping Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Root URL shows a directory listing instead of home page | Document root lacks an index file. | Check the path after `-d` and the location of `index.html`. |
| Directory URL shows a listing even though an index page exists elsewhere | The index file is outside the exact requested directory. | Place the index file inside the exact mapped directory. |
| File request returns `404` | Wrong URI path, file is outside document root, or name mismatch. | Match URL path against the directory tree from root `-d`. |
| Path with spaces returns an error | URL is not percent-encoded or shell split the URL into multiple arguments. | Use `%20` in the URI and quote the URL when calling curl. |
| File downloads or renders incorrectly | Inferred MIME type differs from expectations. | Use `curl -I` to inspect `Content-Type`. |
| Query string does not filter JSON content | Simple Web Server only serves static files and runs no query logic. | Organize resources into separate URI paths or use a backend. |
| Hidden file does not appear | The tool does not list/serve hidden files. | Do not rely on this behavior to protect data; move secrets outside the document root. |
| Symbolic link is unreachable | Symbolic links are neither listed nor served. | Use actual files/directories located under the document root. |
| POST request does not update file | CLI only serves GET and HEAD. | Use a suitable backend/API if write handling is needed. |

## 12. Self-Check Exercises

1. Create a document root containing `index.html`, `about.html`, and a `docs` directory. Predict which file is returned when sending GET to `/`, `/about.html`, and `/docs/`.
2. Delete or rename the index file in `docs`, and send GET to `/docs/` again. Explain why the result turns into a directory listing.
3. Create a `user guides` directory and a `start here.html` file. Write the correct URL using percent-encoding.
4. Send two requests `/products.json` and `/products.json?category=books`. Explain why they still map to the same path.
5. Check the `Content-Type` of HTML, CSS, and JSON with `curl -I`. Record the output from your actual JDK.
6. Create a hidden file and a symbolic link inside the document root, and observe that they are neither listed nor served per tool behavior.
7. Send HEAD and GET requests to the same file. Compare headers and response body.
8. Send POST to a static resource. Explain why Simple Web Server is not a writable backend API.

**Completion criteria:** you can explain how URI paths map into the document root, predict outcomes for file/directory/index/listing, understand the roles of MIME types and percent-encoding, distinguish path from query/fragment, and recognize GET/HEAD limits and hidden file/symbolic link rules.

## 13. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): describes how GET maps to served directories, index files, directory listings when index is missing, hidden file/symlink rules, and MIME types.
- [Oracle Java SE 27 — SimpleFileServer API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): API for creating a file handler, mapping request URIs into a root directory, and serving file/directory contents.
- [Oracle Java SE 27 — Module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module providing `jwebserver` and HTTP server APIs.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): origin of the feature introduced in Java 18.
