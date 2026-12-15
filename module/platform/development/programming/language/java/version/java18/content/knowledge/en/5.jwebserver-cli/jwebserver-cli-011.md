# Index Files, Directory Path Redirects, and Directory Listings When Index Is Missing

## 1. Overview

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command to serve static resources during development, testing, and debugging. This feature remains present in modern JDKs, including JDK 27.

When an HTTP request points to a directory under the document root, Simple Web Server processes it in three steps:

1. If the URL path points to a directory but lacks a trailing `/`, the server returns a **301 Moved Permanently** redirect to the URL with `/` appended.
2. If the directory has an index file, the server returns the index file content.
3. If the directory has no index file, the server returns an HTML page listing accessible files and subdirectories (directory listing).

Example:

```text
public/
├── index.html
├── docs/
│   ├── index.html
│   └── guide.html
└── downloads/
    ├── report.pdf
    └── sample.csv
```

| URL path | Result |
| --- | --- |
| `/docs` | `301` redirect to `/docs/`. |
| `/docs/` | Returns content of `docs/index.html`. |
| `/downloads` | `301` redirect to `/downloads/`. |
| `/downloads/` | Returns directory listing because there is no index file. |
| `/downloads/report.pdf` | Directly returns file content. |

> **Scope:** Simple Web Server serves static files over HTTP/1.1, suitable for development, testing, and debugging. The tool does not provide HTTPS, HTTP/2, authentication, or dynamic web business logic processing; do not use it as a production server.

## 2. 301 Redirect for Directory Paths Missing a Trailing /

### 2.1. Why does the server add a /?

A URL ending with a directory name should have a trailing slash to explicitly represent a directory path. When a client sends:

```http
GET /docs HTTP/1.1
Host: 127.0.0.1:8080
```

and `/docs` maps to an existing directory, the server returns:

```http
HTTP/1.1 301 Moved Permanently
Location: /docs/
```

The client uses the `Location` header to send the follow-up request to `/docs/`. Browsers normally follow redirects automatically so users see the final page without manually editing the URL.

This redirect **only normalizes the directory URL**. It does not redirect directly to `index.html`. Only after the client requests `/docs/` does the server look for an index file or generate a directory listing.

### 2.2. Trailing / affects relative URLs

Suppose an HTML page contains:

```html
<link rel="stylesheet" href="assets/site.css">
<a href="guide.html">Guide</a>
```

If the page is opened at `http://127.0.0.1:8080/docs/`, the browser resolves relative URLs to:

```text
/docs/assets/site.css
/docs/guide.html
```

If the URL lacked the trailing `/`, such as `http://127.0.0.1:8080/docs`, the browser would treat `docs` as the final resource segment and resolve relative URLs to:

```text
/assets/site.css
/guide.html
```

This could cause CSS, JavaScript, or child links to load from the wrong location. Redirecting to the URL with a trailing `/` ensures the browser resolves relative paths against the right directory.

### 2.3. Query strings are preserved during redirect

If the request is:

```text
/docs?lang=vi&version=2
```

the redirect URL will preserve the query:

```text
/docs/?lang=vi&version=2
```

The query does not become a directory name or filename. It is kept in the target URL for the client to send next after redirecting.

### 2.4. Distinguishing redirects from other cases

| Request | Typical result |
| --- | --- |
| `/docs` where docs is a directory | `301`, Location appends `/`. |
| `/docs/` where docs is a directory | Serves index or directory listing. |
| `/guide.html` where it is a file | Returns file content, no redirect just for lacking a trailing `/`. |
| `/missing` does not exist | `404 Not Found`, not a directory redirect. |

## 3. Testing Redirects with curl

Suppose the server is running at `127.0.0.1:8080`.

### 3.1. View the initial redirect response

```sh
curl -i http://127.0.0.1:8080/docs
```

The `-i` option shows headers and body. Expected output looks like:

```http
HTTP/1.1 301 Moved Permanently
Location: /docs/
```

The `Location` header tells the client the target URL to request next.

### 3.2. Let curl follow redirects automatically

```sh
curl -i -L http://127.0.0.1:8080/docs
```

The `-L` option instructs curl to follow redirects. The first request to `/docs` receives 301; the subsequent request to `/docs/` receives the index content or directory listing depending on the directory structure.

Without `-L`, curl normally displays only the initial redirect response. Browsers typically follow redirects automatically when navigating.

### 3.3. Checking with HEAD

```sh
curl -I http://127.0.0.1:8080/docs
curl -I -L http://127.0.0.1:8080/docs
```

HEAD lets you view status and headers without downloading the response body. It can be used to verify the 301 code and `Location` header, and then inspect the headers of the redirected request.

On Windows PowerShell 5.1, invoke `curl.exe` instead of `curl` if `curl` is aliased to `Invoke-WebRequest`.

## 4. Index Files: Serving Page Content Instead of a Directory List

### 4.1. Creating an index file in a directory

Example:

```text
public/
└── docs/
    ├── index.html
    ├── guide.html
    └── faq.html
```

When a client requests `/docs/`, the server looks for an index file in the `docs` directory. If found, the index content is returned; no directory listing is generated for that request.

Example content of `public/docs/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Project Documentation</title>
</head>
<body>
  <h1>Project Documentation</h1>
  <ul>
    <li><a href="guide.html">Guide</a></li>
    <li><a href="faq.html">Frequently Asked Questions</a></li>
  </ul>
</body>
</html>
```

The browser displays the index page. Relative links `guide.html` and `faq.html` resolve under `/docs/`.

### 4.2. Supported index filenames

The CLI documentation refers generally to "index file". In the current OpenJDK implementation, two filenames are checked:

1. `index.html`
2. `index.htm`

`index.html` takes precedence. If both exist, `index.html` is chosen first; if `index.html` is absent, the server then checks `index.htm`.

| Files in directory | Result |
| --- | --- |
| Only `index.html` | Serves `index.html`. |
| Only `index.htm` | Serves `index.htm`. |
| Both present | Prioritizes `index.html`. |
| Neither present | Generates a directory listing. |
| Only `home.html` | Not recognized as an index; directory listing is still generated. |

Do not assume `Index.html`, `INDEX.HTML`, or custom names will be selected as the index page.

### 4.3. Index filename does not need to appear in the URL

When `/docs/` is handled via `docs/index.html`, the browser URL remains:

```text
http://127.0.0.1:8080/docs/
```

The server returns the index content without requiring the client to change the URL to `/docs/index.html`. Clients can still access the file directly using:

```text
http://127.0.0.1:8080/docs/index.html
```

Both URLs can return the same content while representing two access styles: a directory URL using the default index, and a URL pointing straight to the file.

### 4.4. Each directory has its own index

```text
public/
├── index.html
├── docs/
│   ├── index.html
│   └── guide.html
└── products/
    ├── index.htm
    └── catalog.json
```

| URL | Served file |
| --- | --- |
| `/` | `public/index.html`. |
| `/docs/` | `public/docs/index.html`. |
| `/products/` | `public/products/index.htm`. |
| `/products/catalog.json` | `public/products/catalog.json`. |

The index file is searched inside the exact directory matching the URL, rather than always falling back to the document root's index.

## 5. Directory Listing When a Directory Has No Index

### 5.1. Automatically generated content list

If a directory has neither `index.html` nor `index.htm`, `jwebserver` returns an HTML page listing accessible files and subdirectories.

Example:

```text
public/
└── downloads/
    ├── report.pdf
    ├── sample.csv
    ├── images/
    │   └── chart.png
    └── notes.txt
```

Request:

```http
GET /downloads/ HTTP/1.1
```

can return:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
```

The response body is HTML with a directory heading and a list of links to the listed entries. Clients can click links or send requests directly to individual resources.

### 5.2. Directory listing is not a custom index page

Directory listing is generated automatically by the server. It does not read a README or arbitrary text file to turn its contents into a homepage.

For example, if the directory only contains:

```text
downloads/
├── README.txt
├── report.pdf
└── sample.csv
```

`README.txt` is not treated as an index. The server still generates a directory listing; users can open the README via its direct URL if the file is served.

To have a custom directory interface, create `index.html` or `index.htm` with the desired links.

### 5.3. Entries that do not appear in the listing

According to the tool documentation, **hidden files and symbolic links are neither listed nor served**. A directory listing includes only entries that are readable and allowed to be displayed per server rules.

Example:

```text
downloads/
├── report.pdf
├── sample.csv
├── .private-notes
├── .git/
└── external-link -> /other/location
```

Hidden entries like `.private-notes`, `.git`, and symbolic links do not appear in the directory listing and are not served per the documented behavior.

This is not a full authorization mechanism. Do not leave passwords, tokens, private keys, backups, or personal data inside the document root assuming hidden files will always be safe.

### 5.4. Directory listing is an HTTP response with content

A directory listing typically returns a success status and `Content-Type: text/html; charset=UTF-8`. Therefore, when testing with curl, you will see HTML rather than JSON or an API-formatted file list.

```sh
curl -i http://127.0.0.1:8080/downloads/
```

To inspect headers only:

```sh
curl -I http://127.0.0.1:8080/downloads/
```

## 6. Practice: Comparing Redirect, Index, and Directory Listing

### 6.1. Prepare directory structure

```text
demo/
└── public/
    ├── index.html
    ├── docs/
    │   ├── index.html
    │   ├── guide.html
    │   └── faq.html
    └── downloads/
        ├── report.txt
        └── sample.csv
```

Content of `public/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Demo jwebserver</title>
</head>
<body>
  <h1>Home Page</h1>
  <a href="/docs/">Documentation</a>
  <a href="/downloads/">Downloads</a>
</body>
</html>
```

Content of `public/docs/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Docs</title>
</head>
<body>
  <h1>Docs Index Page</h1>
  <a href="guide.html">Guide</a>
  <a href="faq.html">FAQ</a>
</body>
</html>
```

Content of `public/docs/guide.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="UTF-8"><title>Guide</title></head>
<body><h1>Guide</h1></body>
</html>
```

Content of `public/docs/faq.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="UTF-8"><title>FAQ</title></head>
<body><h1>Frequently Asked Questions</h1></body>
</html>
```

Content of `public/downloads/report.txt`:

```text
Sample document for testing directory listing.
```

Content of `public/downloads/sample.csv`:

```csv
id,name
1,Notebook
2,Pen
```

### 6.2. Start the server

From the `demo` directory, run:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

Open the URL:

```text
http://127.0.0.1:8080/
```

### 6.3. Test directory URL without trailing /

```sh
curl -i http://127.0.0.1:8080/docs
```

Expected result is `301 Moved Permanently` with `Location: /docs/`.

Next:

```sh
curl -i -L http://127.0.0.1:8080/docs
```

Curl follows the redirect and receives the content of `docs/index.html`.

### 6.4. Test index file

```sh
curl -i http://127.0.0.1:8080/docs/
```

Expected result is `200 OK` with the HTML content of the index page. The URL remains `/docs/`, without needing to change to `/docs/index.html`.

### 6.5. Test directory listing

```sh
curl -i http://127.0.0.1:8080/downloads/
```

Because `downloads` has no index file, the response body is an HTML directory listing containing links to `report.txt` and `sample.csv`.

### 6.6. Test direct access to a file

```sh
curl -i http://127.0.0.1:8080/downloads/report.txt
```

This request points to a file, so the server returns the file content without generating a directory listing.

### 6.7. Expected results table

| Request | Typical status | Result |
| --- | --- | --- |
| `GET /docs` | `301` | Redirect to `/docs/`. |
| `GET /docs/` | `200` | Content of `docs/index.html`. |
| `GET /docs/guide.html` | `200` | Content of `guide.html`. |
| `GET /downloads` | `301` | Redirect to `/downloads/`. |
| `GET /downloads/` | `200` | HTML directory listing. |
| `GET /downloads/report.txt` | `200` | Text file content. |
| `GET /not-found/` | `404` | Directory does not exist. |

When finished, press **Ctrl+C** in the server terminal to stop.

## 7. Limitations to Understand

### 7.1. No CLI option to configure custom index filenames

The Simple Web Server CLI uses built-in index behavior. There is no command-line option to declare custom homepage names such as `home.html`, `default.html`, or `welcome.html`.

If you need another name, you can:
- create `index.html` or `index.htm` as the index page;
- access the custom file directly via its URL;
- use another server/framework or build your own handler when custom routing rules are required.

### 7.2. No CLI option to disable directory listing

When a directory lacks an index file, the tool generates a directory listing. The CLI does not provide a dedicated parameter to disable that behavior or replace it with a custom error page.

If you do not want users to see a content listing, place an appropriate index file inside the directory and recheck the document root. An index file only alters the response when requesting the directory; child files remain directly accessible via URL if they are in the served tree.

For authorization, access restriction, or directory listing control, use a web server/application with proper security configuration.

### 7.3. Redirects are not authentication or resource protection

Redirecting `/docs` to `/docs/` only normalizes the URL. It does not hide files, verify user identity, or restrict access permissions.

Similarly, having an index file so the server does not show a listing in the `/docs/` response does not make `guide.html` or `faq.html` private. Clients can still request those URLs directly.

### 7.4. Only GET and HEAD are supported

Simple Web Server only serves `GET` and `HEAD`. Other methods may receive `405 Method Not Allowed` or `501 Not Implemented`. You cannot use directory listings as a file management API capable of uploading, deleting, or modifying data.

## 8. Troubleshooting Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `/docs` returns `301` | This is the URL normalization redirect for a directory missing a trailing `/`. | Follow `Location` or use `/docs/` from the start. |
| Curl only shows `301`, no HTML | Curl was not instructed to follow redirects. | Use `curl -L` to follow redirects. |
| `/docs/` returns listing instead of index | Neither `index.html` nor `index.htm` exists in the exact served directory. | Check the index filename and location under the document root. |
| Both `index.html` and `index.htm` exist, but content is unexpected | `index.html` takes precedence. | Check the contents of `index.html` or keep only the intended index file. |
| `home.html` is not chosen as default page | That name is not among the built-in index names. | Create `index.html`/`index.htm` or access `home.html` directly. |
| Directory listing does not show hidden files | Hidden files are neither listed nor served. | Do not rely on this to protect data; move sensitive data outside the document root. |
| CSS/JS links break after opening directory | Directory URL lacks trailing `/` or relative paths are written incorrectly. | Use directory URLs with a trailing `/` and check the link base path. |
| `/docs` returns `404` instead of `301` | `docs` does not exist under the document root or is not served. | Check `-d`, path, and directory name. |
| `/docs/` returns `404` | Directory or path does not exist, is unreadable, or is excluded from serving scope. | Check document root, read permissions, and path. |

## 9. Self-Check Exercises

1. Create a `docs` directory containing `index.html` and `guide.html`. Send GET to `/docs` and then `/docs/`; record the statuses and explain why a redirect occurs.
2. Use `curl -i` and `curl -i -L` on the same URL `/docs`. Compare the output when curl does not follow vs. follows redirects.
3. Replace `index.html` with `index.htm`. Verify that the index page is still served.
4. Create both `index.html` and `index.htm` simultaneously with different content. Determine which file takes precedence.
5. Rename the index file to `home.html`. Send requests `/docs/` and `/docs/home.html`; explain the difference.
6. Create a `downloads` directory without an index. Observe the directory listing and open a child file from the generated link.
7. Add a hidden file and a symbolic link to the directory. Verify they do not appear in the listing and are not served.
8. Create an index page containing a relative link `guide.html`. Compare the URL `/docs` with `/docs/` and explain the role of the trailing `/`.
9. Explain why having an index file does not mean files in the directory are protected from direct access.

**Completion criteria:** you can predict when the server returns 301, when it serves an index file, and when it generates a directory listing; know how to inspect `Location` with curl; understand the `index.html`/`index.htm` precedence order; and recognize that index/redirect are not authorization mechanisms.

## 10. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): describes GET mapping to files, directories with index files, directory listings when index is missing, and hidden files/symbolic links rules.
- [Oracle Java SE 27 — SimpleFileServer API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): describes the file handler and file/directory listing serving behavior in the API.
- [OpenJDK — FileServerHandler.java](https://github.com/openjdk/jdk/blob/master/src/jdk.httpserver/share/classes/sun/net/httpserver/simpleserver/FileServerHandler.java): current implementation of 301 redirects for directories missing trailing `/`, `index.html`/`index.htm` lookup order, and directory listing generation.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): context of Simple Web Server introduced in Java 18.
