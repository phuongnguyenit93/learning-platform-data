# Selecting the Served Directory with `-d` or `--directory` and Handling Paths with Spaces

## 1. Why Specify the Served Directory?

Starting from **Java 18**, the JDK provides the **`jwebserver`** command (Simple Web Server) to serve static resources during development, testing, and debugging. On modern JDKs, including JDK 27, you can choose the root directory that the server is allowed to serve using two equivalent option names:

```sh
jwebserver -d ./public
```

or:

```sh
jwebserver --directory ./public
```

This directory is often called the **document root** or root served directory. URL paths are mapped into that directory tree. Choosing the right directory ensures the server only serves the HTML, CSS, JavaScript, images, and sample data you intend to test.

If `-d`/`--directory` is omitted, the server defaults to the **current working directory (CWD)** of the process at the time the command is run. The CWD is not necessarily the project directory or the JDK installation location. This lesson focuses on explicitly selecting the directory, understanding relative/absolute paths, and passing paths containing spaces correctly across different shells.

> **Scope:** `jwebserver` serves static files over HTTP/1.1 for development, testing, and debugging. The tool does not provide HTTPS, user authentication, or dynamic web business logic processing; do not use it as a production server.

## 2. Directory Structure and URL Mapping

Suppose a project has the following structure:

```text
web-project/
├── README.md
├── private-notes.txt
├── build/
└── site/
    ├── index.html
    ├── css/
    │   └── app.css
    ├── js/
    │   └── app.js
    └── data/
        └── products.json
```

When `web-project/site` is chosen as the document root, URLs are mapped as follows:

| URL | Corresponding file under document root |
| --- | --- |
| `/` | `index.html` if an index page exists |
| `/css/app.css` | `css/app.css` |
| `/js/app.js` | `js/app.js` |
| `/data/products.json` | `data/products.json` |
| `/missing.txt` | No matching file, typically receives `404 Not Found` |

The files `README.md`, `private-notes.txt`, and the `build` directory sit outside the document root, so they are not included in the resource tree of this example. This is a practical reason to specify the `site` directory rather than running the server from `web-project`.

If a URL requests a directory that contains an index page, the server serves that page. If there is no index page, Simple Web Server can return an HTML directory listing. Therefore, choosing the document root determines both the scope of accessible files and what content can be listed.

## 3. Using the -d or --directory Option

Relevant syntax:

```text
jwebserver [-d directory] [other options]
jwebserver [--directory directory] [other options]
```

The short and long forms have the same meaning:

- `-d`: short form, convenient to type in a terminal.
- `--directory`: long form, easier to read when writing scripts or documentation.
- The following value is the path of the directory to serve.

For example, if the terminal is inside the `web-project` directory:

```sh
jwebserver -d ./site -p 8080 -b 127.0.0.1
```

The command above selects `web-project/site` as the document root, uses port `8080`, and listens only on IPv4 loopback. Equivalent long form:

```sh
jwebserver --directory ./site --port 8080 --bind-address 127.0.0.1
```

The `-d` option does not change the terminal's CWD; it only specifies the directory the server serves. A relative path after `-d` is still resolved from the **CWD at startup**, not from the directory containing the `jwebserver` executable.

## 4. Relative and Absolute Paths

### 4.1. Relative paths

Relative paths are resolved from the process's CWD. Common forms:

| Path | Meaning if CWD is `web-project` |
| --- | --- |
| `site` | The `web-project/site` directory. |
| `./site` | Same `web-project/site` directory; `./` makes the relative path from CWD explicit. |
| `./site/data` | The `web-project/site/data` directory. |
| `../shared-site` | The `shared-site` directory next to `web-project`, i.e., go up one level then enter that directory. |

Example:

```sh
# Terminal is currently in web-project:
pwd
jwebserver -d ./site
```

If the terminal is actually in the parent directory, the `-d ./site` command will point to a different location. When errors occur, check the CWD before concluding the server cannot find the directory.

### 4.2. Absolute paths

An absolute path describes a location from the root of the filesystem, independent of the CWD. Examples:

**Windows:**

```powershell
jwebserver -d 'C:\Projects\web-project\site'
```

**Linux/macOS:**

```sh
jwebserver -d '/home/linh/projects/web-project/site'
```

Absolute paths are useful when:

- running the server from an IDE, script, or non-fixed terminal directory;
- writing commands in team guides where each person has a different CWD;
- wanting to unambiguously specify the served directory when multiple directories share the same name;
- investigating bugs caused by relative paths resolving from an unexpected location.

On Windows, avoid confusing **`C:\Projects\site`** with **`C:Projects\site`**. The second form is a drive-relative path from the current directory of drive C, not an absolute path starting from the drive root.

## 5. Handling Paths with Spaces

A path such as `My Web Project/site files` contains spaces. If you do not enclose the entire path value in quotes or escape spaces according to shell syntax, the shell may split it into multiple arguments. Then `jwebserver` will not receive a single directory value.

**Rule:** place the entire path inside a pair of quotes. Quotes tell the shell to pass the path as **a single argument**; they are not part of the directory name.

Suppose the structure on Windows is:

```text
C:\
└── Dev Workspace\
    └── My Web Project\
        └── site files\
            └── index.html
```

### 5.1. Windows PowerShell

PowerShell supports single-quoted and double-quoted strings. For static paths, single quotes are often easier to read because PowerShell does not interpolate variables inside them:

```powershell
jwebserver -d 'C:\Dev Workspace\My Web Project\site files' -p 8080
```

Double quotes are also valid:

```powershell
jwebserver --directory "C:\Dev Workspace\My Web Project\site files" --port 8080
```

In PowerShell, the backslash `\` in Windows paths does not need to be doubled as in some programming languages. Double quotes perform variable interpolation; for example, to use the current user's directory:

```powershell
jwebserver -d "$env:USERPROFILE\Dev Workspace\My Web Project\site files"
```

You can verify the directory before starting:

```powershell
$site = 'C:\Dev Workspace\My Web Project\site files'
Test-Path -LiteralPath $site -PathType Container
Get-Item -LiteralPath $site
jwebserver -d $site -p 8080
```

`Test-Path -PathType Container` confirms that the path exists and is a directory. `-LiteralPath` avoids interpreting characters like `[` or `]` in names as wildcards. In the example, if the check returns `False`, fix the path before running the server.

### 5.2. Windows Command Prompt (cmd.exe)

In Command Prompt, enclose the path in double quotes:

```bat
jwebserver -d "C:\Dev Workspace\My Web Project\site files" -p 8080
```

If you want to use an environment variable:

```bat
jwebserver -d "%USERPROFILE%\Dev Workspace\My Web Project\site files" -p 8080
```

Command Prompt uses the `%USERPROFILE%` syntax to expand environment variables. This is CMD syntax; do not use it as-is in PowerShell. If the path contains spaces, you must still wrap the entire path expression in a pair of double quotes.

### 5.3. Linux/macOS (sh, bash, zsh)

With POSIX-style shells, use single quotes to preserve the literal path:

```sh
jwebserver -d '/home/linh/Dev Workspace/My Web Project/site files' -p 8080
```

Double quotes also work and allow the shell to expand variables:

```sh
jwebserver --directory "$HOME/Dev Workspace/My Web Project/site files" --port 8080
```

You can use backslashes to escape each space when not quoting the entire path:

```sh
jwebserver -d /home/linh/Dev\ Workspace/My\ Web\ Project/site\ files
```

This is valid in POSIX shells but harder to read when paths are long. Wrapping the entire path in single or double quotes is usually clearer and less error-prone.

### 5.4. Comparing syntax across shells

| Environment | Path with spaces | Notes |
| --- | --- | --- |
| PowerShell | `'C:\Dev Workspace\site files'` | Single quotes keep the string literal; double quotes expand variables. |
| Command Prompt | `"C:\Dev Workspace\site files"` | Environment variables use the `%NAME%` form. |
| POSIX shell | `'/home/user/Dev Workspace/site files'` | Single quotes keep literal; double quotes allow `$VARIABLE` expansion. |

Do not apply one shell's variable expansion syntax to another shell. When writing documentation or scripts for a team, state clearly which terminal is used and provide examples for the right environment.

## 6. Practice: Serving a Directory with Spaces

### 6.1. Create sample data

Create a directory with the structure:

```text
My Web Project/
└── site files/
    ├── index.html
    └── assets/
        └── app.css
```

Content of `My Web Project/site files/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Test Path with Spaces</title>
  <link rel="stylesheet" href="/assets/app.css">
</head>
<body>
  <h1>Path with spaces handled properly</h1>
  <p>This page is served from the site files directory.</p>
</body>
</html>
```

Content of `My Web Project/site files/assets/app.css`:

```css
body {
  font-family: system-ui, sans-serif;
  margin: 2rem auto;
  max-width: 48rem;
}
```

### 6.2. Run from the parent directory using a relative path

Stand inside the `My Web Project` directory, confirm CWD, and run:

**PowerShell:**

```powershell
Get-Location
jwebserver -d '.\site files' -p 8080 -b 127.0.0.1
```

**Command Prompt:**

```bat
cd
jwebserver -d ".\site files" -p 8080 -b 127.0.0.1
```

**Linux/macOS:**

```sh
pwd
jwebserver -d './site files' -p 8080 -b 127.0.0.1
```

All three examples select the `site files` subdirectory inside the CWD. Quotes ensure spaces do not split the path into multiple arguments.

### 6.3. Run from another location using an absolute path

You can run the terminal from any directory and use the absolute path to `site files`. Windows PowerShell example:

```powershell
jwebserver --directory 'C:\Dev Workspace\My Web Project\site files' --port 8080 --bind-address 127.0.0.1
```

Linux/macOS example:

```sh
jwebserver --directory '/home/linh/Dev Workspace/My Web Project/site files' --port 8080 --bind-address 127.0.0.1
```

If startup succeeds, the server message will display the selected path and URL. Match the absolute path in the **Serving ...** message against the `site files` directory you intended.

### 6.4. Verify with a browser and curl

With IPv4 bind and port `8080`, open:

```text
http://127.0.0.1:8080/
```

In a second terminal:

```sh
# Fetch the home page:
curl -i http://127.0.0.1:8080/

# Check the CSS file in the subdirectory:
curl -I http://127.0.0.1:8080/assets/app.css

# Test a non-existent path:
curl -i http://127.0.0.1:8080/missing.html
```

Typical results: the home page and CSS return `200 OK`, and the non-existent path returns `404 Not Found`. On Windows PowerShell 5.1, use `curl.exe` instead of `curl` if `curl` is aliased to `Invoke-WebRequest`.

Press **Ctrl+C** in the server terminal to stop it.

## 7. Inspecting the Directory and Diagnosing Errors

Before running the server, you can verify the path and read permissions using OS tools.

**PowerShell:**

```powershell
$site = 'C:\Dev Workspace\My Web Project\site files'
Test-Path -LiteralPath $site -PathType Container
Get-ChildItem -LiteralPath $site
```

**Linux/macOS:**

```sh
site='/home/linh/Dev Workspace/My Web Project/site files'
test -d "$site" && ls -la "$site"
```

If the path does not exist or is not a directory, check the directory name, drive, separators, and CWD. If the directory exists but the process lacks read permissions, adjust permissions appropriately or choose a readable directory. There is no need to grant broad permissions to the entire project just to run the web server.

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Shell reports path not found or extra arguments | Path with spaces was not quoted; the shell split it into multiple arguments. | Enclose the entire value after `-d`/`--directory` in a pair of quotes. |
| Server reports invalid directory or fails to start | Wrong path, does not exist, points to a file instead of a directory, or inaccessible. | Use `Test-Path -PathType Container` or `test -d`; verify read permissions. |
| Server serves the wrong directory tree | Relative path was resolved from an unexpected CWD. | Check `Get-Location`/`pwd` or switch to an absolute path. |
| Server runs but URL returns `404` | File is not under document root or URL is mistyped. | Read the **Serving ...** path and match the URL path from the root of the chosen directory. |
| Home page displays a directory listing | The served directory has no suitable index file. | Select the right directory or add an index file for test content. |
| PowerShell errors when using CMD variable syntax | Used `%USERPROFILE%` in PowerShell. | Use `$env:USERPROFILE` in PowerShell. |
| Windows path points to the wrong location | Used `C:folder` mistaking it for an absolute path. | Use `C:\folder` or a proper full path. |
| Server reports port already in use | Another process is listening on that address/port. | Stop the old process or pick another port with `-p`. |

## 8. Guidelines When Choosing the Document Root

- Only choose a directory containing the resources to test, such as `public`, `site`, or `dist`, after reviewing its contents.
- Do not choose a parent directory that is too broad if it contains config files, backups, credentials, private keys, or personal data.
- Do not assume a relative path is resolved from the location of the `jwebserver` command; it is resolved from the CWD.
- Use absolute paths in scripts executed from multiple different working directories.
- For paths with spaces, quote the entire value appropriately for your shell; do not mix environment variable syntax across PowerShell, CMD, and POSIX.
- If sharing the server over the network, remember this is unauthenticated HTTP; only do so in a trusted test environment.

## 9. Self-Check Exercises

1. Create a project with structure `web-project/site/index.html`. Stand in `web-project` and run `jwebserver -d ./site`. Explain why the server does not serve `README.md` located outside `site`.
2. Rename the directory to `site files`, then write the correct command for PowerShell, CMD, and Linux/macOS. Explain why quotes are needed.
3. Run the command from the parent directory using a relative path, then from another directory using an absolute path. Compare the results.
4. Intentionally omit quotes in a path with spaces, observe the shell/CLI error, and then fix it.
5. Use `Test-Path -LiteralPath` or `test -d` to check the directory before starting. Explain the difference between a directory existing and the process having read permission on it.
6. Verify the document root via the `Serving ...` message, then use `curl` to check the home page and a sub-resource.

**Completion criteria:** you know how to use `-d`/`--directory`, distinguish relative and absolute paths, pass paths containing spaces correctly in your active shell, verify the actual document root, and expose only a directory tree with appropriate resources.

## 10. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): `-d`/`--directory` syntax, default directory, bind address, port, and Simple Web Server limitations.
- [Oracle Java SE 27 — Module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module providing the tool and its development/testing purpose.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): origin of the feature introduced in Java 18.
