# Behavior with Hidden Files, Symbolic Links, and Requests Escaping the Root Directory

## 1. Resource Scope Accessible via jwebserver

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command to serve static files during development, testing, and debugging. This feature continues to be supported on modern JDKs, including JDK 27.

The server serves a directory tree chosen as the **document root** via the `-d` or `--directory` option. Upon receiving a request, the server maps the URI path into this directory tree and validates the resource before returning content.

There are three path categories to note:

- **Hidden files:** are not listed in directory listings and are not served when requested directly.
- **Symbolic links:** are neither listed nor served. This rule also applies when a symbolic link appears at a parent directory along the requested path.
- **Paths escaping the document root:** after resolving and normalizing the path, the server verifies the resource still resides within the root tree. Requests going outside that tree are not served.

For example, with document root:

```text
demo/
├── public/
│   ├── index.html
│   ├── docs/
│   │   └── guide.html
│   ├── .env
│   ├── .private/
│   │   └── notes.txt
│   └── shared-link -> ../private-data.txt
├── private-data.txt
└── README.md
```

Server started with:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public
```

Valid URLs such as `/` or `/docs/guide.html` return their corresponding content. URLs pointing to `/.env`, `/.private/notes.txt`, or `/shared-link` are not served. A request attempting to traverse to the parent directory to read `private-data.txt` is likewise disallowed.

> **Usage scope:** Simple Web Server is a static HTTP tool for development, testing, and debugging. It lacks user authentication, application-level authorization, or HTTPS. Do not use it as a security boundary to share a directory tree containing sensitive data.

## 2. How Are Hidden Files Identified?

The Java SE documentation states that hidden files are neither listed nor served. How a file is considered hidden depends on the operating system and filesystem provider.

| Operating system | Common convention |
| --- | --- |
| Linux and macOS | Names beginning with a dot, e.g., `.env`, `.ssh`, `.git`. |
| Windows | File or directory with the DOS `hidden` attribute. |
| Other filesystem providers | According to the hidden definition supported by the provider. |

Java NIO provides `Files.isHidden(Path)` to check this status. The API does not define a single filename rule across all operating systems; results may depend on the provider.

### 2.1. Example on Linux and macOS

Create a hidden file:

```sh
cd demo/public
printf 'do-not-publish\n' > .env
mkdir .private
printf 'private note\n' > .private/notes.txt
```

If the server serves the `public` directory, the following URLs are not served:

```text
http://127.0.0.1:8080/.env
http://127.0.0.1:8080/.private/
http://127.0.0.1:8080/.private/notes.txt
```

Names starting with a dot are a common hidden convention on Unix systems. You should not rename a secret file to a normal name and assume the server will automatically recognize its contents as sensitive.

### 2.2. Example on Windows

Windows can mark files or directories with the hidden attribute. In PowerShell or Command Prompt, you can use:

```powershell
Set-Location .\demo\public
Set-Content -LiteralPath '.\internal-notes.txt' -Value 'do-not-publish'
attrib +h .\internal-notes.txt
Get-Item -Force .\internal-notes.txt | Format-List Name, Attributes
```

After setting the hidden attribute, try accessing:

```text
http://127.0.0.1:8080/internal-notes.txt
```

Per Simple Web Server's rules, a file recognized as hidden is not served. Note that the Windows hidden attribute is merely a filesystem attribute; it is not encryption or an access control mechanism.

### 2.3. Hidden entry in a parent component

Not only the final file is checked. If a URI path passes through a hidden directory, requests to child files inside are also rejected.

Example:

```text
public/
└── .private/
    └── notes.txt
```

All of these requests are not served:

```text
/.private
/.private/
/.private/notes.txt
```

This matters because if only the final filename were checked, users could access a normally named file inside a hidden directory. The Simple Web Server implementation checks every path segment below the document root; a hidden segment halts the mapping.

## 3. Symbolic Links Are Neither Listed Nor Served

### 3.1. What is a symbolic link?

A symbolic link (symlink) is a filesystem entry pointing to another path. The target can reside in the same directory tree or at a location outside the document root.

Example on Linux/macOS:

```sh
cd demo/public
ln -s ../private-data.txt private-link.txt
ln -s ../private-folder private-folder-link
```

Structure after creating links:

```text
demo/
├── public/
│   ├── index.html
│   ├── private-link.txt -> ../private-data.txt
│   └── private-folder-link -> ../private-folder
├── private-data.txt
└── private-folder/
    └── credentials.txt
```

Even though the target is readable via filesystem paths, Simple Web Server neither lists nor serves symbolic links.

### 3.2. Both file links and directory links are rejected

Suppose the server serves `demo/public`. The following requests are not served:

```text
/private-link.txt
/private-folder-link/
/private-folder-link/credentials.txt
```

It does not matter whether the target lies outside or inside the document root: the symbolic link entry itself is excluded from serving scope.

A directory link could cause many files outside the root tree to appear as subdirectories if the server followed links. Therefore, Simple Web Server rejects links rather than automatically following targets.

### 3.3. Symbolic links in intermediate segments are also rejected

Consider the structure:

```text
public/
└── docs-link -> ../external-docs/
    └── guide.html
```

The request:

```text
/docs-link/guide.html
```

is also rejected. The server checks segments along the path; if a segment is a symbolic link, the request is not mapped further to the target file.

This differs from merely hiding the link name in directory listings. Even if a client guesses the link name, direct requests are still not served.

### 3.4. Creating symbolic links on Windows

Symbolic links can be created with PowerShell:

```powershell
New-Item -ItemType SymbolicLink -Path '.\demo\public\private-link.txt' -Target '.\demo\private-data.txt'
```

Depending on Windows configuration, creating symbolic links may require appropriate privileges or Developer Mode. If the system lacks support or privileges, the command may fail; in that case inspect link attributes using:

```powershell
Get-Item -Force '.\demo\public\private-link.txt' |
  Format-List FullName, LinkType, Target, Attributes
```

Do not confuse a Windows shortcut (`.lnk`) with a filesystem symbolic link. A normal shortcut is a separate file, whereas a symbolic link is the link type filesystem APIs identify via `Files.isSymbolicLink(Path)`.

## 4. Requests Escaping the Document Root

### 4.1. What is path traversal?

Path traversal (directory traversal) is a situation where a client-supplied path causes the server to access files outside the root directory the application intends to serve. The `..` segment denotes a parent directory in filesystem paths.

Suppose:

```text
/srv/demo/
├── public/
│   └── index.html
└── secret.txt
```

The document root is `/srv/demo/public`. If a server concatenates URI paths without proper checks, a request containing `../` could cause the path to resolve to:

```text
/srv/demo/public/../secret.txt
```

After normalization, that path becomes:

```text
/srv/demo/secret.txt
```

The target file lies outside the document root. A file server must reject this request.

### 4.2. Path normalization and containment checking

The OpenJDK implementation of Simple Web Server performs these main steps when mapping a request:

1. Extract the URI path relative to the HTTP context.
2. Split the path into segments.
3. Resolve each segment sequentially under the root directory.
4. Check that the segment is supported, readable, not hidden, and not a symbolic link.
5. Normalize the path with `Path.normalize()`.
6. Confirm the normalized path still resides within root using segment-aware `Path.startsWith(root)`.
7. If the path is invalid or escapes root, handle it as resource not found.

Diagram:

```text
Document root: /srv/demo/public
Request path:  /../secret.txt
                 |
                 v
Resolve under root
/srv/demo/public/../secret.txt
                 |
                 v
Normalize
/srv/demo/secret.txt
                 |
                 v
Path startsWith(root)?
          /              \
        No                Yes
        |                  |
        v                  v
     Reject             Continue
      404               file checks
```

The crucial point is that containment checking must use `Path` objects and path-segment boundaries. You must not rely solely on `String.startsWith`: a path like `/srv/demo/public-backup` starts with the string `/srv/demo/public` yet is not inside the `public` directory.

### 4.3. Why do root-escaping requests receive 404?

When a path cannot be validly mapped into the document root, Simple Web Server returns a resource-not-found response, typically `404 Not Found`.

A uniform 404 response is also used for cases such as paths with hidden segments, symbolic links, or unreadable entries. This prevents clients from telling whether an entry exists while being excluded from the serving scope.

| Request path | Reason rejected |
| --- | --- |
| `/../secret.txt` | After normalize, path lies outside root. |
| `/docs/../../secret.txt` | Path ascends out of root. |
| `/.private/notes.txt` | Contains a hidden segment. |
| `/outside-link/secret.txt` | Contains a symbolic link segment. |
| `/missing.txt` | Resource does not exist. |

These cases can all return 404, so you cannot rely on status alone to pinpoint the exact cause. Check the directory structure and logs in your test environment.

### 4.4. Absolute-style paths and special characters

In addition to `..`, an unusual path may include characters interpreted specially by the filesystem. The JDK implementation checks for unsupported URI segments; for example on Windows, a segment resembling a drive letter like `C:` is rejected to prevent treating it as a drive path during resolution.

An HTTP path is a URI path, not an arbitrary OS pathname. Clients cannot ask the server to open arbitrary absolute paths by sending drive letters or root paths inside the URI.

When testing, observe both literal and percent-encoded forms. URI APIs may yield a decoded path, so you should not merely filter raw strings before filesystem mapping.

## 5. Checking Every Segment Along the Path

A request to:

```text
/docs/releases/v1/manual.pdf
```

is split into segments:

```text
docs
releases
v1
manual.pdf
```

The server checks the constructed path after each segment sequentially. This has three consequences:

- If `docs` is a hidden directory, every request beneath it is rejected.
- If `releases` is a symbolic link, the request cannot proceed to `v1/manual.pdf`.
- If the normalized path escapes root, the request is rejected even if the final filename is an ordinary, readable file.

Segment-by-segment checking prevents looking only at the final file's attributes while overlooking a hidden, unreadable, or symlink parent directory.

## 6. Practice: Testing Hidden Files and Symbolic Links

### 6.1. Create a sample directory tree

Create the structure:

```text
demo/
├── public/
│   ├── index.html
│   ├── visible.txt
│   ├── .hidden.txt
│   ├── .private/
│   │   └── note.txt
│   └── docs/
│       └── guide.txt
├── private-data.txt
└── private-folder/
    └── secret.txt
```

Sample content on Linux/macOS:

```sh
mkdir -p public/.private public/docs private-folder
printf '<h1>Public page</h1>\n' > public/index.html
printf 'Visible resource\n' > public/visible.txt
printf 'Hidden resource\n' > public/.hidden.txt
printf 'Hidden directory resource\n' > public/.private/note.txt
printf 'Documentation\n' > public/docs/guide.txt
printf 'Outside document root\n' > private-data.txt
printf 'Outside directory secret\n' > private-folder/secret.txt
```

### 6.2. Create symbolic links

On Linux/macOS:

```sh
ln -s ../private-data.txt public/private-link.txt
ln -s ../private-folder public/private-folder-link
```

Inspect links:

```sh
ls -la public
readlink public/private-link.txt
```

On Windows PowerShell, if symlink creation is permitted:

```powershell
New-Item -ItemType SymbolicLink -Path '.\public\private-link.txt' -Target '..\private-data.txt'
New-Item -ItemType SymbolicLink -Path '.\public\private-folder-link' -Target '..\private-folder'
```

### 6.3. Start the server

From the `demo` directory:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

The server serves only the `public` tree. Open a second terminal to send requests.

### 6.4. Test normal resources

```sh
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/visible.txt
curl -i http://127.0.0.1:8080/docs/guide.txt
```

Normal, readable resources under the document root will return a successful response, typically `200 OK`.

### 6.5. Test hidden files and hidden directories

```sh
curl -i http://127.0.0.1:8080/.hidden.txt
curl -i http://127.0.0.1:8080/.private/
curl -i http://127.0.0.1:8080/.private/note.txt
```

These requests must be rejected, typically receiving `404 Not Found`. Opening the directory listing of `/` will not show hidden entries either.

### 6.6. Test symbolic links

```sh
curl -i http://127.0.0.1:8080/private-link.txt
curl -i http://127.0.0.1:8080/private-folder-link/
curl -i http://127.0.0.1:8080/private-folder-link/secret.txt
```

Requests via symbolic links are not served. The root directory listing does not display those links either.

### 6.7. Test requests escaping root

Use curl's `--path-as-is` option to preserve dot segments in the request path. Otherwise, some clients normalize paths themselves before sending requests.

```sh
curl --path-as-is -i http://127.0.0.1:8080/../private-data.txt
curl --path-as-is -i http://127.0.0.1:8080/docs/../../private-data.txt
curl --path-as-is -i http://127.0.0.1:8080/%2e%2e/private-data.txt
```

Requests escaping the document root must be rejected, typically receiving `404 Not Found`. You must not receive the contents of `private-data.txt`.

On Windows, you can additionally test a percent-encoded separator form in a separate test environment:

```sh
curl --path-as-is -i "http://127.0.0.1:8080/%2e%2e%5cprivate-data.txt"
```

Actual results may vary by shell, HTTP client, and URI handling. The goal of the test is to verify that no content outside the document root is returned.

### 6.8. Table of results to observe

| Request | Expected result |
| --- | --- |
| `/visible.txt` | `200`, content of normal file. |
| `/.hidden.txt` | `404`, hidden file is not served. |
| `/.private/note.txt` | `404`, parent directory segment is hidden. |
| `/private-link.txt` | `404`, symbolic link is not served. |
| `/private-folder-link/secret.txt` | `404`, symbolic link at intermediate segment. |
| `/../private-data.txt` | `404`, path escapes root. |
| `/%2e%2e/private-data.txt` | `404`, testing traversal in percent-encoded form. |

When finished, stop the server with **Ctrl+C**.

## 7. Hidden Files Differ Between Windows and Unix

You should not test only dot-prefixed names and conclude all operating systems handle them identically.

| Name/attribute | Linux/macOS | Windows |
| --- | --- | --- |
| `.env` | Typically considered hidden due to leading dot. | Not inherently hidden without the DOS hidden attribute. |
| `settings.ini` with DOS hidden attribute | No common filename-based equivalent convention. | Considered hidden if the provider recognizes the attribute. |
| `.config/secret.txt` | Hidden directory segment causes request rejection. | Leading dot in name does not automatically imply hidden attribute. |

The Java `Files.isHidden` API delegates detection to the filesystem provider. Consequently, the same filename may be considered hidden on Unix yet not hidden on Windows, or vice versa if filesystem attributes differ.

## 8. Protection Limitations to Understand

### 8.1. Hidden is not encryption

A file not being listed or served via `jwebserver` does not mean its contents are encrypted or that other OS users cannot read it.

The hidden rule is a filter applied when the server maps requests. It does not alter filesystem permissions and does not protect files from other processes.

### 8.2. Symbolic links differ from hard links

Simple Web Server rejects symbolic links. A **hard link** is another directory entry pointing to the same file object, not a symbolic link. Excluding symbolic links does not mean the server detects every alias or every way a file can be referenced in the filesystem.

Do not create hard links to sensitive data inside the document root thinking that is a safe way to share a directory. Only place files authorized to be public inside the document root.

### 8.3. Readability check is not application authorization

The implementation checks readability via the process's filesystem access. OpenJDK review discussions note explicitly that Simple Web Server does not enforce an additional owner/group/other permission model as an application access-control layer.

If the Java process runs under an account with read access to extensive data, the files readable by that account may be broader than what the user intended to share. Run in an appropriate directory and account, and keep the document root small.

### 8.4. Do not use as a production security boundary

Simple Web Server is designed for prototyping, testing, and debugging. It does not provide authentication, per-user authorization, HTTPS, or complex data-sharing policies.

For sensitive data or real systems, use a server/application with explicit access control configuration, path validation, and proper filesystem controls.

## 9. Troubleshooting Common Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Dot-prefixed file returns `404` on Unix | File is treated as hidden. | Use `ls -la` and check the path. |
| Windows file without leading dot is not served | File has the DOS hidden attribute. | Use `attrib` or inspect attributes in PowerShell. |
| Symbolic link does not appear in listing | This is by design. | Use `ls -l` or `Get-Item` to confirm the link. |
| Child file inside hidden directory returns `404` | A parent segment of the path is hidden. | Check every directory along the path. |
| Request via symlink returns `404` even though target exists | Server does not follow symbolic links. | Check file/link type and request the target directly only if the target sits inside root. |
| `../` request returns `404` | After normalization, path is outside root. | Use `curl --path-as-is` to verify the client sent the unnormalized path. |
| Normal file returns `404` | File does not exist, is unreadable, or a parent segment was excluded. | Check document root, read permissions, and every segment of the path. |
| Cannot create symlink on Windows | Insufficient privileges, Developer Mode off, or unsupported filesystem. | Check link creation message and system permissions. |

## 10. Self-Check Exercises

1. Create a `.hidden.txt` file on Linux/macOS and a file with the DOS hidden attribute on Windows. Test both directory listing and direct requests.
2. Create a hidden directory containing a normally named file. Explain why requests to the child file are still rejected.
3. Create a symbolic link pointing to a file outside the document root. Test both the link name in the listing and direct requests.
4. Create a symbolic link pointing to another directory. Test requesting the link itself and a child file through the link.
5. Send `/../secret.txt` using `curl --path-as-is`. Explain the roles of the normalize step and containment check.
6. Test path traversal with percent-encoding, e.g., `/%2e%2e/secret.txt`. Compare the sent request with the server's response.
7. Create a sibling directory named `public-backup`. Explain why checking `Path.startsWith(root)` is safer than prefix string comparison.
8. Explain the difference between a symbolic link and a hard link, and why hard links to sensitive data should not be placed inside the document root.
9. Explain why a generic `404` does not tell you for certain that a resource does not exist.
10. State the limitations that make `jwebserver` unsuitable as a production data-protection layer.

**Completion criteria:** you can distinguish hidden files by OS, understand why symbolic links and all hidden segments are rejected, explain how paths are normalized and confirmed to remain within the document root, test traversal requests with curl, and accurately recognize Simple Web Server's security boundaries.

## 11. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): confirms hidden files and symbolic links are neither listed nor served; Simple Web Server limits for development, testing, and debugging.
- [Oracle Java SE 27 — Files.isHidden](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html#isHidden(java.nio.file.Path)): platform/provider-dependent hidden definition; e.g., Unix dot-prefixed names and Windows DOS hidden attribute.
- [Oracle Java SE 27 — Files.isSymbolicLink](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html#isSymbolicLink(java.nio.file.Path)): API checking whether a path is a symbolic link.
- [OpenJDK — Simple Web Server implementation review](https://www.mail-archive.com/search?f=1&l=core-libs-dev%40openjdk.java.net&o=newest&q=from%3A%22Julia+Boes%22): review discussions on checking each path segment, returning generic 404 for hidden/symlink/unreadable entries, and filesystem permission check limits.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): design intent of Simple Web Server introduced in Java 18.
