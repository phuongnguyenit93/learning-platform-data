# Linking External Documentation and Checking Access Errors in Javadoc

*Java 10 — Javadoc topic. This lesson explains how to create links from API documentation to classes/methods of external libraries, to another module's Javadoc site, and to HTTP(S) web pages, while checking reference errors, unreadable metadata, broken links, access permissions, and publishing issues. Only mechanisms still suitable in Java 17+, Java 21, and JDK 25 are used. Sample programs compile with `--release 17` and were run on HotSpot JDK 24.*

## 1. Understand “External Links” Properly Before Writing Javadoc

On a Javadoc page, readers may encounter three types of links:

| Type | Example | Responsible Mechanism |
| --- | --- | --- |
| **Java element** reference | `{@link demo.api.Part}`, `{@link java.util.List}` | Javadoc parser, name/type resolution, DocLint |
| Link to **another Javadoc site** | `-link URL` or `-linkoffline URL DIR` | Standard doclet and `element-list` file |
| **Regular webpage** link | `<a href="https://openjdk.org/jeps/286">JEP 286</a>` | HTML; requires a separate HTTP/access checker |

**Important point:** a Javadoc build returning exit code `0` does not guarantee that every URL opened in a browser returns HTTP `200`. Javadoc can emit an `href` pointing to a nonexistent host without ever connecting to that host, especially when using `-linkoffline`.

Conversely, a website returning `403 Forbidden` is an HTTP access-permission issue, **not the same meaning** as Javadoc's `reference not found` error. And DocLint's `accessibility` group checks **web accessibility**, not HTTP 403.

### 1.1. Four Layers to Verify Separately

~~~text
Java source and dependency symbols
       │
       ▼
Javadoc comment reference resolution
       │
       ▼
Generated HTML href + matching module/package/member fragment
       │
       ▼
Website/publication HTTP status, TLS, authentication, redirects
~~~

For a link in published documentation to work, all four relevant layers must be right. Fix errors at the layer where they occur; never disable DocLint or TLS certificate validation just to turn the pipeline green.

## 2. Current Javadoc Mechanics

The JDK has two distinct tools:

~~~bash
javac --release 17 ...
javadoc -d docs ...
~~~

- `javac` compiles Java sources and enforces Java language/type rules.
- `javadoc` reads source declarations, documentation comments, and dependencies to generate HTML API documentation pages.
- The standard doclet creates type/member pages, index/navigation, and metadata such as `element-list`.
- `javac` can PASS even when a documentation comment names a nonexistent class; `javadoc` can FAIL when processing a bad reference.
- `javadoc`'s `-Werror` promotes warnings to build errors; severe reference errors can already cause `javadoc` to exit nonzero **without** `-Werror`.

Java 10 was not the first release to have `@see` or `{@link}`. Those techniques existed prior to Java 10 and **remain in use** in modern JDKs, fitting the Java 10 module's goal of avoiding obsolete content.

## 3. `{@link}`, `{@linkplain}`, `@see`, and HTML Links

### 3.1. Inline Link to a Java Type

~~~java
/**
 * Builds a label from {@link demo.api.Part}.
 * See also {@link java.util.List}.
 */
public final class Catalog { }
~~~

`{@link demo.api.Part}` makes Javadoc attempt to resolve `demo.api.Part` as a **Java program element**. If `Part` is in an external dependency, the tool needs the type on the classpath/module path and can use external docs metadata to construct the URL to `Part.html`.

Syntax with a label:

~~~java
/** Uses {@link demo.api.Part#code() identifier}. */
~~~

`demo.api.Part#code()` is the method reference; `identifier` is the label the reader sees. For overloaded methods, specify a signature matching the actual API. A wrong method name or parameter type can trigger `reference not found`.

### 3.2. `{@linkplain}` and Sentence Readability

~~~java
/** Returns the {@linkplain java.util.List list of elements}. */
~~~

`{@linkplain}` uses the same Java-element referencing mechanism, yet renders the label in regular text font rather than the default code font. Use it when a natural prose sentence needs a link rather than intentionally formatting an API name as code.

### 3.3. `@see` Is a Block Tag

~~~java
/**
 * Processes a Part object.
 *
 * @see demo.api.Part
 * @see demo.api.Part#code()
 */
public final class Catalog { }
~~~

`@see` belongs in the block tags section, producing the "See Also" section in the standard doclet. `{@link}` is an inline tag appearing inside prose. Do not swap the positions of the two tag types arbitrarily.

### 3.4. External Websites Are Not Java Elements

~~~java
/**
 * Read <a href="https://openjdk.org/jeps/286">JEP 286</a>.
 *
 * @see <a href="https://openjdk.org/jeps/286">Official JEP</a>
 */
public final class Catalog { }
~~~

For an arbitrary HTTP URL, use an HTML anchor. Do not write:

~~~java
/** Incorrect: {@link https://openjdk.org/jeps/286} */
~~~

The last snippet is **intentionally wrong** because `{@link}` is not a mechanism to convert arbitrary URL strings into web links. Distinguish a symbol like `java.util.List` from a web page like `https://openjdk.org/jeps/286`.

### 3.5. Choose Clear Link Labels

Use meaningful link text, such as "JDK 25 Javadoc Documentation" instead of "click here". This helps readers and screen readers. Avoid placing overly long raw URLs as visible link text when you can describe the destination concisely and accurately.

If opening a new tab is needed, check security/accessibility policies before adding `target="_blank"`; consider `rel="noopener noreferrer"`. For normal API docs, a standard link with descriptive text is usually best.

## 4. `-link` — Linking to a Readable Javadoc Site

Still-supported option:

~~~bash
javadoc -d docs \
  -link https://docs.oracle.com/en/java/javase/25/docs/api/ \
  -sourcepath src some.package
~~~

`some.package` here is an illustrative package name that must exist in your project's source tree.

`-link URL` tells Javadoc to read **external Javadoc metadata** at that directory URL to map external Java elements to their corresponding links. The URL should point to the **root of the API docs site**, not directly to `Part.html` or an individual `index.html`.

Requirements:

1. The external docs site was generated by a compatible Javadoc and includes metadata such as `element-list`.
2. The build machine can read metadata at that URL if using `-link` directly.
3. Symbols must still resolve via appropriate source/classpath/module path.
4. The base URL embedded into `href` must match the final published path.
5. The metadata and HTML on the server must match the **exact dependency version**.

**Do not** mistake `-link` for a command that downloads an entire external website/docs archive. It may read index metadata at build time, while browsers still have to reach the target HTML after publishing.

### 4.1. Multiple Documentation Sets

You can pass multiple `-link` or `-linkoffline` options when your API touches multiple libraries. When packages overlap, modules differ, or versions differ, inspect the actual generated targets. Never assume a type automatically binds to the right base URL if two docs sets claim the same package name.

### 4.2. Relative URLs

If two API docs sets are published side by side:

~~~text
site/
  library-api/
  client-api/
~~~

you can use relative links instead of absolute URLs. However, relative URLs must be resolved from the **published HTML page location**, not inferred from source directory layout. If CI/CD later moves one docs set to a new prefix or CDN, relative links can break.

## 5. `-linkoffline` — Reader URL and Build-Machine Metadata Directory

Syntax:

~~~bash
javadoc -linkoffline PUBLIC_BASE_URL LOCAL_EXTERNAL_DOC_DIR ...
~~~

The two arguments have separate roles:

- `PUBLIC_BASE_URL`: the address embedded in `href` inside generated HTML.
- `LOCAL_EXTERNAL_DOC_DIR`: the location where the build machine reads external API docs `element-list` metadata.

Example:

~~~text
Metadata available on build machine:
  /ci/cache/library-docs/element-list
  /ci/cache/library-docs/demo/api/Part.html

Intended URL after publishing:
  https://docs.example.invalid/api/

Javadoc:
  -linkoffline https://docs.example.invalid/api/ /ci/cache/library-docs
~~~

**`docs.example.invalid` is a dummy domain**, used to demonstrate that Javadoc can generate HTML hyperlinks without Internet access. It must **not** be claimed as a live site. For real releases, replace it with the actual published base URL and run HTTP link validation separately.

### 5.1. The Second Argument Is a Directory, Not a File Path

Correct:

~~~bash
javadoc -linkoffline https://example.invalid/api/ ./libdocs ...
~~~

Wrong:

~~~bash
javadoc -linkoffline https://example.invalid/api/ ./libdocs/element-list ...
~~~

In the valid usage, `libdocs` is the **directory containing `element-list`**. The standard doclet reads the index file from it automatically. Do not pass a path pointing directly at `element-list`.

### 5.2. Offline Builds Do Not Mean Offline Browsing

`-linkoffline` avoids depending on external websites **while building Javadoc**. However, the generated HTML can still contain `https://...` links; readers still need network access/permissions to that host to open them.

If an application must ship docs viewable completely offline, distribute the external HTML docs as well and use matching relative links/layout, not just `element-list`.

### 5.3. Never Fabricate an Element List

The `element-list` file is generated by Javadoc for the corresponding API docs, containing package and (where relevant) module metadata. Do not hand-edit or invent it to silence errors; obtain the real artifact or regenerate docs from the real dependency.

### 5.4. Version Mismatch Can Produce “Plausible-Looking” Links

Suppose `element-list` is from library v2 while the URL points to v1 HTML. Javadoc can emit an `href` whose target page or member does not exist. When releasing, pin the **exact same version** for binary dependencies, Javadoc metadata, and published docs.

## 6. Three Configuration Paths That Cannot Substitute for Each Other

| Option | What Is It For? |
| --- | --- |
| `-classpath classes` | Finds Java type/member definitions needed to resolve signatures and references in non-modular apps |
| `-sourcepath clisrc` | Finds Java sources/packages currently being documented |
| `-linkoffline URL libdocs` | Maps external Java types to hyperlinks using metadata |
| `-d clientdocs` | Output directory for HTML/metadata |
| `--module-path ...` | Resolves module dependencies in JPMS projects |
| `--module-source-path ...` | Locates modular Java source trees |
| `-Xdoclint:all` | Checks doc comments, Java refs, markup, and related error groups |
| `-Werror` | Lets warnings affect build status |

`-linkoffline` **does not** supply dependency classes to the compiler or Javadoc's type resolver. If `Part` is absent from the classpath/module path, link metadata may exist yet `{@link Part#code()}` will still fail to resolve.

## 7. Hands-On Example: Creating Two Cross-Linked Javadoc Sets

This example was verified on **HotSpot JDK 24**, using Java sources compatible with `--release 17`.

### 7.1. Directory Structure

~~~text
project/
  libsrc/
    demo/api/Part.java
  clisrc/
    demo/client/Catalog.java
  classes/
  libdocs/
    element-list
    demo/api/Part.html
  clientdocs/
    demo/client/Catalog.html
    index.html
~~~

The `classes`, `libdocs`, and `clientdocs` directories are outputs; in clean build workflows, generate them via build scripts rather than committing unmanaged generated HTML into the source tree.

### 7.2. `libsrc/demo/api/Part.java`

~~~java
package demo.api;

/** Public demo API for local Javadoc cross-links. */
public final class Part {
    private final String code;

    /**
     * Creates a part.
     *
     * @param code text of the identifier
     */
    public Part(String code) {
        this.code = code;
    }

    /**
     * Returns its identifier.
     *
     * @return identifier string
     */
    public String code() {
        return code;
    }
}
~~~

This class belongs to an external library **from the consumer's perspective**. In the demo we have its source to generate an external Javadoc set serving as a valid `element-list` source.

### 7.3. `clisrc/demo/client/Catalog.java`

~~~java
package demo.client;

import demo.api.Part;

/**
 * Client links to {@link demo.api.Part}, its
 * {@link demo.api.Part#code()},
 * and a standard {@link java.util.List}.
 * Read the <a href="https://openjdk.org/jeps/286">official JEP page</a>.
 *
 * @see demo.api.Part
 * @see <a href="https://openjdk.org/jeps/286">JEP 286</a>
 */
public final class Catalog {
    private Catalog() { }

    /**
     * Builds a safe display label.
     *
     * @param part supplied part
     * @return the part code
     * @throws IllegalArgumentException when part is null
     */
    public static String label(Part part) {
        if (part == null) {
            throw new IllegalArgumentException("part");
        }
        return part.code();
    }
}
~~~

This program **has no `main`**; it is an API library class to compile and generate Javadoc for, not a Java app to invoke directly via `java demo.client.Catalog`. The source code compiled cleanly.

### 7.4. Compile in Dependency Order

Inside `project`:

~~~bash
mkdir -p classes

javac --release 17 -d classes \
  libsrc/demo/api/Part.java

javac --release 17 -cp classes -d classes \
  clisrc/demo/client/Catalog.java
~~~

`javac` needs the external `Part.class` built first; having `element-list` does not satisfy Java compiler dependencies.

### 7.5. Generate Library Javadoc

~~~bash
javadoc -quiet -Xdoclint:all -Werror --no-platform-links \
  -d libdocs \
  -sourcepath libsrc \
  demo.api
~~~

`--no-platform-links` is a **double-hyphen** option verified on JDK 24. In this demo it disables network access/links to platform docs so the test isolates local external library links. It is not required for production docs.

After running:

~~~bash
cat libdocs/element-list
~~~

Exact content in our test:

~~~text
demo.api
~~~

### 7.6. Generate Consumer Javadoc with Local Metadata

~~~bash
javadoc -quiet -Xdoclint:all -Werror --no-platform-links \
  -d clientdocs \
  -sourcepath clisrc \
  -classpath classes \
  -linkoffline https://example.invalid/api/ libdocs \
  demo.client
~~~

Test run outcome: **both Javadoc commands exited with code 0**. The generated HTML at `clientdocs/demo/client/Catalog.html` contained:

- `https://example.invalid/api/` as the external API `href` prefix.
- `Part.html` for the external Java class.
- Anchor `#code()` for method `Part#code()`.
- `https://openjdk.org/jeps/286` from the raw HTML link in source.
- `index.html` for the consumer docs set.

### 7.7. Script Verification Output in Test Environment

~~~text
generated element-list = True
external API href prefix present = True
external Part link present = True
external Part method member present = True
raw external page href present = True
index.html generated = True
~~~

These are **boolean checks from a verification script**, not stdout from Java code. Because `example.invalid` does not resolve on the Internet, this test verifies only **Javadoc link generation** and **HTML structure**, not HTTP reachability.

### 7.8. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Path classes -Force | Out-Null

javac --release 17 -d classes libsrc/demo/api/Part.java

javac --release 17 -cp classes -d classes clisrc/demo/client/Catalog.java

javadoc -quiet -Xdoclint:all -Werror --no-platform-links -d libdocs -sourcepath libsrc demo.api

javadoc -quiet -Xdoclint:all -Werror --no-platform-links -d clientdocs -sourcepath clisrc -classpath classes -linkoffline https://example.invalid/api/ libdocs demo.client

Test-Path libdocs/element-list
Test-Path clientdocs/demo/client/Catalog.html
Get-Content libdocs/element-list
~~~

Check `$LASTEXITCODE` immediately after each `javac`/`javadoc` call. Seeing an HTML file on disk does not prove the job succeeded, because Javadoc may write partial output before reporting an error.

## 8. What About `{@link}` Pointing to a Nonexistent Symbol?

### 8.1. DocLint Reference Checking

Use:

~~~bash
javadoc -Xdoclint:reference -d docs ...
~~~

or enable all checks:

~~~bash
javadoc -Xdoclint:all -Werror -d docs ...
~~~

Current Javadoc has these DocLint groups:

| Group | What It Checks | Examples |
| --- | --- | --- |
| `reference` | References to Java elements, parameters | Nonexistent method, wrong `@param` |
| `syntax` | Javadoc comment/tag syntax | Unescaped characters, malformed tags |
| `html` | HTML markup | Unclosed tags, invalid nesting |
| `accessibility` | Web content accessibility | Images missing `alt`, unclear table structure |
| `missing` | Missing comments/tags | Missing doc, missing `@return` on public method |

`-Xdoclint:all` catches many issues, yet **does not replace a comprehensive HTML/accessibility link crawler**. In particular, it does not follow HTTP responses for arbitrary `href="https://..."` links.

### 8.2. Program Intentionally Containing a Broken Link

~~~java
// File: Broken.java — documentation error illustration
package demo.client;

/**
 * Invalid Java doc reference:
 * {@link java.util.List#methodThatDoesNotExist()}.
 */
public final class Broken {
    private Broken() { }
}
~~~

That `{@link ...}` sits inside a comment; Java source compiles cleanly, yet Javadoc tries to look up that member and fails.

~~~bash
javadoc -quiet -Xdoclint:all -Werror --no-platform-links \
  -d broken-docs Broken.java
~~~

In our JDK 24 test, the output included:

~~~text
error: reference not found
1 error
~~~

The command returned a **nonzero exit code**. **`-Werror` was not the sole cause**: the broken reference was already treated as an error by Javadoc in the test.

### 8.3. Fixing References Properly

- Verify the class/package actually exists.
- Check method name, overloads, and parameter types.
- Check whether the method was removed or renamed in the dependency version being built.
- Check the Javadoc process's classpath/module path.
- Check element access level and doclet release config.
- Check that external metadata matches the exact version to generate valid `href`s.
- Do not just swap the link for a random URL or disable all of DocLint to hide the error.

## 9. Missing `element-list` Causes a Distinct Build Error

With:

~~~bash
javadoc -quiet -Xdoclint:all -Werror --no-platform-links \
  -d docs \
  -linkoffline https://example.invalid/api/ ./missing-index \
  Valid.java
~~~

if `missing-index` lacks metadata, Javadoc 24 reports something like:

~~~text
error: Error reading file: .../missing-index/element-list
1 error
~~~

with a nonzero exit code. `...` represents a filesystem path varying per machine.

This is an **unreadable metadata error** on the build machine, not evidence that host `example.invalid` returned HTTP 404: the public URL never needs to be contacted when running `-linkoffline`.

### 9.1. Handling Unreadable Metadata

1. Verify the second argument is truly a **directory**.
2. Verify the directory contains `element-list` generated by Javadoc.
3. Check read/mount permissions in the runner or container.
4. Check working directory and relative paths.
5. Verify metadata version matches the dependency.
6. If the library is modular, check module/package entries.
7. Never hand-craft `element-list` or replace it by pointing at an HTML page.

### 9.2. When Using `-link` Directly

Network errors such as DNS, TLS, proxy, HTTP status, or a host denying metadata reads can make Javadoc report "fetch/reading URL" errors. With `-link`, verify the real base URL and whether the server allows reading `element-list`. For network-restricted CI, consider `-linkoffline` with a version-pinned metadata artifact.

## 10. Why Does a Build PASS Yet Web Links Still Break?

A doc source:

~~~java
/**
 * Read the <a href="https://example.invalid/deleted">external guide</a>.
 */
public final class ReferenceGuide { /* ... */ }
~~~

is valid HTML to Javadoc even though `example.invalid` does not exist. **DocLint does not send HTTP GET/HEAD requests to every webpage** to verify they open.

The distinction must stay clear:

| Check | PASS Proves | PASS Does Not Prove |
| --- | --- | --- |
| `javac --release 17` | Valid Java source | Accurate Javadoc comments |
| Javadoc + DocLint | Comments/references valid within checked scope | External URLs actually reachable |
| Static HTML `href` check | `href` exists and matches metadata | Website online / right version |
| HTTP GET status 200 | That specific request returned 200 | Fragment, content, other users' permissions |
| Developer browser opens it | Developer has access in that session | Anonymous/CI/user B can read it too |

### 10.1. Fragments Are Not Sent in HTTP Requests

A method URL:

~~~text
https://docs.example.invalid/api/demo/api/Part.html#code()
~~~

consists of the path to `Part.html` and the fragment `#code()`. Browsers handle fragments client-side; HTTP requests sent to the server **do not include the fragment**.

Thus Javadoc might emit a wrong fragment; an HTTP checker gets 200 for `Part.html` while readers still fail to jump to the method. Complete verification requires parsing the target HTML and checking matching `id`/anchor elements.

### 10.2. Wrong Version Can Still Return HTTP 200

A website may serve v1 `Part.html` lacking a v2 method. Or a page returns 200 while displaying a different API altogether. To verify documentation integrity, pin versions and inspect actual titles/member signatures/anchors, not just status codes.

## 11. HTTP Statuses and Access Errors Readers Encounter

| Status | Common Meaning | Do Not Over-Conclude |
| --- | --- | --- |
| `200 OK` | Server returned content for request | Fragment, content, and ACLs work for every user |
| `301/308` | Permanent redirect | Original URL never needs updating |
| `302/307` | Temporary redirect | Final destination is definitely API docs |
| `401 Unauthorized` | Valid authentication required | URL was deleted |
| `403 Forbidden` | Access denied by ACL/WAF/SSO | Link definitely does not exist |
| `404 Not Found` | Path not found | No newer page or replacement redirect exists |
| `410 Gone` | Server explicitly marked resource removed | No need to update docs |
| `429 Too Many Requests` | Being rate-limited | Server is permanently broken |
| `500/502/503/504` | Backend/upstream error or temporarily unavailable | Wrong Javadoc symbol |
| No HTTP response | DNS, TLS, proxy, TCP, timeout | Automatically a 404 |

When testing public docs, use **anonymous requests** instead of a developer's cookies/SSO session. When testing internal docs, use an authorized service account/role rather than bypassing auth. A URL may work for internal staff while returning HTTP 403 to external audiences.

### 11.1. HTTP 200 Does Not Guarantee the Page Is Real Docs

A site may return HTTP 200 with a login screen, a soft-404 "page not found", an empty SPA shell failing to load API docs, or a redirect to the homepage. Check titles/headings/content when documentation quality matters.

### 11.2. Redirects Need Limits

HTTP redirect chains can be long, loop, point to the wrong API version, downgrade HTTPS to HTTP, or cross origins demanding credentials. Link checkers should cap redirect counts and avoid forwarding sensitive tokens/headers to new origins.

## 12. Example HTTP Checker Verifying 200/403/404/302 Without Calling the Internet

To accurately demonstrate "access errors", we can use Java's `HttpClient` against a **loopback** HTTP server. The test server comes from JDK module `jdk.httpserver`, not a Java SE module mandatory for production runtimes, so this section targets environments with a full JDK.

### 12.1. File `DocLinkStatusDemo.java`

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class DocLinkStatusDemo {
    private static void respond(
            HttpExchange exchange, int code, String body)
            throws java.io.IOException {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(code, data.length);
        try (var out = exchange.getResponseBody()) {
            out.write(data);
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/ok",
                ex -> respond(ex, 200, "API documentation"));
        server.createContext("/forbidden",
                ex -> respond(ex, 403, "Access denied"));
        server.createContext("/missing",
                ex -> respond(ex, 404, "Not found"));
        server.createContext("/redirect", ex -> {
            ex.getResponseHeaders().set("Location", "/ok");
            ex.sendResponseHeaders(302, -1);
            ex.close();
        });

        server.start();
        try {
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .build();

            URI root = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");

            for (String path : new String[] {
                    "ok", "forbidden", "missing", "redirect"
            }) {
                HttpRequest request = HttpRequest.newBuilder(
                                root.resolve(path))
                        .timeout(Duration.ofSeconds(3))
                        .GET()
                        .build();

                HttpResponse<Void> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.discarding());

                System.out.println(path + " status = "
                        + response.statusCode());
            }
        } finally {
            server.stop(0);
        }
    }
}
~~~

### 12.2. Compile and Run Commands

~~~bash
javac --release 17 --add-modules jdk.httpserver \
  DocLinkStatusDemo.java

java --add-modules jdk.httpserver DocLinkStatusDemo
~~~

**Verified exact stdout on HotSpot JDK 24:**

~~~text
ok status = 200
forbidden status = 403
missing status = 404
redirect status = 200
~~~

- `/ok` serves HTTP 200.
- `/forbidden` returns HTTP 403 for the request (simulating denied permissions).
- `/missing` returns HTTP 404.
- `/redirect` returns 302 with header `Location: /ok`; `HttpClient.Redirect.NORMAL` follows the redirect and sees **final status = 200**.

The program connects only to `127.0.0.1`, uses an ephemeral port, and stops the server in `finally`. Do not read its output as proof of the live status of any real website.

### 12.3. What Is Missing from a Production HTTP Crawler

The demo is only a status smoke test. A production checker needs:

- Host/scheme allowlists to reduce SSRF risk.
- Timeouts, max redirects, concurrency caps, and bounded retries with backoff.
- Preventing automatic forwarding of `Authorization`/cookies across cross-origin redirects.
- Distinguishing DNS exceptions, TLS exceptions, timeouts, and HTTP statuses.
- Checking content-type, version/headings, and fragments when required.
- Avoiding logging private HTML documents or credentials.
- Avoiding hammering external websites with thousands of concurrent requests.
- Respecting authentication, permissions, and crawling policies.

## 13. Checking External Links with `curl`

When public network access is permitted, you can run:

~~~bash
curl --head --location --max-time 10 \
  --silent --show-error \
  https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html
~~~

Or test with GET:

~~~bash
curl --location --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out '%{http_code} %{url_effective}\n' \
  https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html
~~~

The GET command is an **investigative guide**, not JDK test output in this lesson. `curl` by default can exit 0 even when HTTP status is 404 unless flags dictate otherwise; check **both tool exit code and HTTP status**.

### 13.1. HEAD 405 Does Not Necessarily Mean a Broken Link

Many servers support GET while rejecting HEAD with `405 Method Not Allowed`. If HEAD fails, try a safe GET with timeouts and size limits. Do not delete or rewrite a link solely because HEAD returned 405.

### 13.2. Auth, Proxy, and TLS

If Javadoc metadata via `-link` or an HTTP link checker cannot reach a web host:

- HTTP 401/403: check ACLs, SSO, service-account roles.
- HTTPS certificate error: check JDK/system truststore, certificate chain, proxy.
- DNS/timeout: check CI runner egress, DNS, corporate proxy.
- Rate-limit 429: lower concurrency / add bounded backoff.
- URL 404: check path/version/moved docs.

Never disable TLS verification via `curl -k` or a "trust all" `TrustManager` to force a check green. That introduces MITM risks and masks CA misconfiguration.

## 14. DocLint `accessibility` Is Not “HTTP Access Denied”

This is a common confusion because English shares the root word "access":

~~~text
DocLint accessibility
   → Web accessibility: do images have alt? are tables structured properly?

Java private/protected accessibility
   → Visibility and public API checks when generating links

HTTP 403 accessibility/authorization
   → Caller is not authorized by the server

Network reachability
   → DNS, TCP, proxy, TLS, timeout
~~~

These four are distinct. Each issue belongs to its proper owner: the Javadoc author, library API maintainer, docs server/IAM administrator, or network operator.

### 14.1. Linking to Private Methods

If a library method is `private`, normal public docs do not publish it. A reference such as `{@link SomeClass#hidden()}` cannot generate a suitable external public link. Check element visibility and doclet exposure:

~~~text
-public
-protected
-package
-private
~~~

These options pick which Java elements enter generated API docs. Never blindly enable `-private` on public docs just to silence a broken reference, as it can expose internal implementation details or unsupported APIs.

### 14.2. Public API Links Should Stay Stable

Aim to link to supported public APIs, not private methods or internal classes. If implementation details need explaining, use prose and respect publication scope; never pretend internals are a public contract.

## 15. Java Modules (JPMS) and Javadoc Linking

In Java 9+ modular projects, external docs can have module layouts with `element-list` recording module names. Here:

~~~java
module demo.library {
    exports demo.api;
}
~~~

is an **illustrative `module-info` snippet**, not standalone compilable without a modular source tree. Javadoc may require `--module-source-path`, `--module-path`, and `--module`.

Verify:

1. Dependency modules resolve properly.
2. Packages to document are exported/in scope.
3. External docs `element-list` matches the right module/version.
4. Generated URLs include module prefixes when target docs use a modular layout.
5. Modular vs. non-modular library docs do not mismatch.

The `--link-modularity-mismatch warn|info` option adjusts reporting level for modularity mismatches. Do not use it merely to hide configuration errors; fix metadata/dependency structure first.

## 16. JDK Platform Docs and Target Release

Modern JDK standard doclets can generate links to the appropriate Java platform API docs. In the demo, we used:

~~~text
--no-platform-links
~~~

to isolate networking and test links to the external demo library alone. In real public docs, you usually want links to platform APIs matching your library's Java baseline.

If your library targets Java 17, the appropriate platform URL might be:

~~~text
https://docs.oracle.com/en/java/javase/17/docs/api/
~~~

When documenting APIs built for Java 25, pick Java 25-compatible platform docs. Do not link to a method added in JDK 25 and mislead Java 17 users into thinking it exists on their runtime.

The standard doclet also supports `--link-platform-properties` on matching JDK releases to map releases to platform doc URLs; consult the manual of your active JDK rather than guessing a custom file format and expecting every JDK to parse it.

## 17. Newer JDKs Have Markdown Documentation Comments, Not Used in the Java 17 Demo

JEP 467 added **Markdown Documentation Comments** in JDK 23. In supporting toolchains you can write:

~~~java
/// See [java.util.List] for the Java API.
/// Refer to [OpenJDK](https://openjdk.org/).
public final class Notes { }
~~~

This example targets **JDK 23+** and **is not part of the `javac --release 17` demo**. On Java 17, use `/** ... */` with `{@link}` and HTML anchors as shown earlier.

The two link categories still hold: `[java.util.List]` is a Java-element link in Markdown Javadoc syntax, while `[OpenJDK](https://openjdk.org/)` is an external URL. DocLint and HTTP access validation remain separate checks.

## 18. Standard CI/CD Workflow for Quality Docs

Separate the stages:

~~~text
Step A: javac --release 17 compile + dependency resolution
   ↓
Step B: javadoc -Xdoclint:all -Werror
        (source docs + local external element-list)
   ↓
Step C: verify generated HTML, relative links, member fragments
   ↓
Step D: publish docs to staging
   ↓
Step E: HTTP link checking with proper audience, timeout/auth
   ↓
Step F: review, promote release, with rollback ready
~~~

### 18.1. When to Fail the Pipeline?

- Bad Java reference or missing pinned `element-list`: **fail the docs build**.
- Internal doc returns HTTP 403 to anonymous requests when policy restricts it to internal users: do not label it "broken" out of context; test using an authorized identity.
- Public URL consistently returns HTTP 404: **fail publication validation** or file an issue to fix the link pre-release per policy.
- Transient HTTP 429/503: bounded retry/backoff, distinguishing flaky failures from real broken links.
- Missing member fragment: check symbol/signature/metadata version, not just web status.
- Link to private endpoint embedded in public docs: **review security/publication scope**.

### 18.2. Pin External Docs Versions

A client build compiling against `Part.class` from library v2 should consume `element-list` metadata from v2 docs and embed a base URL pointing to v2 docs. Never pair v2 metadata with v1 HTML, as links to newer members can 404 or land on wrong code.

### 18.3. Never Embed Credentials in Javadoc Comments

Do not put long-lived signed URLs, API keys, bearer tokens, session cookies, or unapproved internal share links in comments. Generated HTML may be published publicly and cached on CDNs, exposing sensitive data.

### 18.4. External URLs from Untrusted Input

If a CI link checker accepts user-supplied URL lists, guard against SSRF before fetching. Redirects must also be checked so network-reachable CI runners cannot be tricked into probing unauthorized internal services.

## 19. Diagnostic Matrix

| Symptom | First Source to Check | Resolution |
| --- | --- | --- |
| `reference not found` | Java element, signature, classpath/module path | Fix symbol/typo/version |
| `cannot find symbol` in `javac` | Java source/dependency | Supply proper class/module |
| `Error reading file .../element-list` | `-linkoffline` metadata path | Point to directory containing index, check permissions |
| Error fetching URL metadata | `-link` to server/network | Check doc root URL, HTTP/DNS/TLS/proxy |
| Java type rendered as plain text instead of link | Missing metadata/visibility/option | Check generated HTML and link map |
| Class page HTTP 200, method anchor broken | Member fragment/version | Inspect actual HTML element IDs |
| Public link returns 404 | Website/path/version | Locate updated URL/base |
| Internal link returns 403 | Identity/ACL/SSO | Verify role and publication audience |
| Link returns 401 | Authentication | Use validly issued credentials |
| Link returns 429 | Rate limit | Limit concurrency/backoff |
| Link returns 503 | Service outage | Check status, bounded retry |
| `curl` HEAD returns 405 | HTTP method support | Try safe GET, do not delete link |
| Browser works, CI fails | Egress, proxy, SSO, IP | Compare environment/identity |
| Docs build PASSES yet page missing | Missing published artifact | Check deploy/CDN/layout |
| Relative links break after site move | Base path changed | Fix publish layout/relative URL |
| DocLint accessibility warning | Accessibility markup | Fix HTML semantics, not HTTP |
| JDK platform API link wrong release | Platform doc version | Pin compatible URL/release |
| Module mismatch warning | JPMS docs/library metadata | Fix module resolution/metadata |
| Public docs contain private link | Publication/security | Replace with public source or clear policy |

**Never read a single exception and generalize to the whole system.** Javadoc reference errors and HTTP access failures are independent layers that can happen simultaneously.

## 20. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| “`{@link https://...}` is standard syntax for URLs.” | `{@link}` targets Java elements; web URLs use HTML anchors. |
| “`@see` goes everywhere just like `{@link}`.” | `@see` is a block tag; `{@link}` is inline. |
| “`-link` takes a URL to `Part.html`.” | It needs the base docs directory containing metadata. |
| “`-linkoffline` takes two URLs with identical roles.” | Arg 1 is public `href`; arg 2 is local metadata directory. |
| “Having `element-list` guarantees every class doc returns HTTP 200.” | No; the index does not test the live website. |
| “`-linkoffline` downloads all external HTML locally.” | No, it only maps links during the build. |
| “`-linkoffline` supplies the compiler classpath.” | No; Java symbols require dependency classes/sources. |
| “Javadoc exit 0 means every URL opens.” | No; raw HTTP links are not live-checked automatically. |
| “HTTP 200 means fragment `#code()` still exists.” | No; fragments are not sent in HTTP requests. |
| “HTTP 403 = URL was deleted.” | May be IAM, SSO, WAF, or IP policy. |
| “DocLint `accessibility` catches 403.” | It checks web accessibility, not HTTP authorization. |
| “`-Werror` sends requests to check links.” | It only promotes Javadoc warnings to build errors. |
| “`javac` passing means docs have no reference errors.” | Doc comments can still reference invalid symbols. |
| “Just use `-Xdoclint:none` to keep things simple.” | Hides real doc errors; avoid as a default. |
| “Java private members always get public Javadoc links.” | Visibility and publish scope differ. |
| “HTTP HEAD 405 means GET also fails.” | Many sites disallow HEAD. |
| “HTTP 302 always means the link is fine.” | Inspect the final URL and page content. |
| “One `element-list` version works for every library release.” | Metadata/HTML mismatches can break anchors. |
| “`--no-platform-links` is mandatory when publishing API docs.” | Use only when appropriate; the demo uses it to avoid network calls. |
| “`///` Markdown docs existed since Java 10.” | That support arrived in JDK 23+. |
| “Changing Javadoc flags grants access to private websites.” | Fix IAM/ACL or use proper audience; never bypass auth. |
| “Disabling TLS verification fixes links.” | Creates MITM risks and masks CA/proxy errors. |

## 21. Exercises with Answers

### Exercise 1. Distinguishing Syntax

**Prompt:** For `java.util.List` and `https://openjdk.org/jeps/286`, what should you use?

**Answer:** `{@link java.util.List}` for the Java type; `<a href="https://openjdk.org/jeps/286">JEP 286</a>` for the web page.

### Exercise 2. Method Reference

**Prompt:** What conditions must `{@link demo.api.Part#code()}` satisfy?

**Answer:** Type/method must resolve, signature must match, external metadata/docs must map properly, and the method must be published under the matching version.

### Exercise 3. Offline CI

**Prompt:** CI cannot reach the docs host yet has `libdocs/element-list`. What should you use?

**Answer:** `-linkoffline PUBLIC_URL libdocs`, separating the final browser URL from the CI metadata directory.

### Exercise 4. Directory or File?

**Prompt:** In `-linkoffline URL DIR`, should `DIR` be `libdocs` or `libdocs/element-list`?

**Answer:** `libdocs` (the directory containing the index).

### Exercise 5. Dummy Domain

**Prompt:** Javadoc links to `https://example.invalid/api/` and exits 0. Does that mean the host exists?

**Answer:** No. The domain is a dummy placeholder; Javadoc generates `href` without verifying host reachability.

### Exercise 6. Bad Java Reference

**Prompt:** What happens to `{@link java.util.List#methodThatDoesNotExist()}`?

**Answer:** In the JDK 24 test, Javadoc reports `reference not found` and exits nonzero.

### Exercise 7. Missing Index

**Prompt:** Does a missing `element-list` in `-linkoffline` prove the target URL returned HTTP 404?

**Answer:** No. That is a local metadata read error; the online URL is not contacted.

### Exercise 8. `-Werror`

**Prompt:** Why add `-Werror`?

**Answer:** To make Javadoc warnings affect build status; Java reference errors may already fail Javadoc without it.

### Exercise 9. HTTP 403

**Prompt:** A public docs link returns 403 in CI. Should you automatically swap the link to another URL?

**Answer:** Not without investigation; check identity, SSO, proxy/WAF, allowlists, and audience first.

### Exercise 10. HTTP 404

**Prompt:** `/api/v1/Part.html` returns 404 while `/api/v2/Part.html` returns 200. What should you do?

**Answer:** Verify the dependency/version, use matching v2 metadata, update the public URL, or provide migration guidance.

### Exercise 11. HTTP 200 Yet Method Missing

**Prompt:** Why can GET `Part.html` return 200 while `#code()` is still broken?

**Answer:** Fragments are client-side and not checked by the HTTP server; inspect HTML IDs.

### Exercise 12. Local Redirect

**Prompt:** The demo outputs `redirect status = 200` yet `/redirect` sends 302; why?

**Answer:** `HttpClient.Redirect.NORMAL` follows `Location` to `/ok`, which returns 200.

### Exercise 13. HEAD 405

**Prompt:** Does `curl` HEAD returning 405 mean the external docs are definitely broken?

**Answer:** No; try a controlled GET because the server may not support HEAD.

### Exercise 14. Accessibility

**Prompt:** Does `-Xdoclint:accessibility` detect HTTP 401/403 errors?

**Answer:** No, it checks HTML accessibility.

### Exercise 15. Dependencies

**Prompt:** Passing only `libdocs` to `-linkoffline` without `Part.class` — does that guarantee compilation/Javadoc type resolution?

**Answer:** No. Proper classpath/module path or sources are still needed.

### Exercise 16. Version Pinning

**Prompt:** Is it safe to pair v3 library metadata with a v2 published docs URL?

**Answer:** Not reliable; methods/fragments/package paths may mismatch. Synchronize versions.

### Exercise 17. Platform Docs

**Prompt:** What does `--no-platform-links` do in the demo?

**Answer:** Avoids generating Java platform links to reduce network dependency; not recommended as a default for production docs.

### Exercise 18. Javadoc vs. Java Compile

**Prompt:** Is there a contradiction if `javac --release 17` PASSES while `javadoc -Xdoclint:all` FAILS?

**Answer:** No. The Java compiler checks code; Javadoc checks comments/references/HTML.

### Exercise 19. Private Java API

**Prompt:** Is linking to a private method in public API docs an HTTP 403 error?

**Answer:** No; it is a Java visibility/publish-scope issue, not server authorization.

### Exercise 20. Markdown Documentation

**Prompt:** Can `/// See [java.util.List]` be used in the Java 17 demo?

**Answer:** Do not use it in the demo; Markdown Javadoc comments are supported in JDK 23+.

### Exercise 21. HTTP Link Checker Security

**Prompt:** Why not let external users supply arbitrary URLs for the CI server to check?

**Answer:** SSRF could let attackers probe internal services through the runner; use host/scheme allowlists and handle redirects carefully.

### Exercise 22. Release Workflow

**Prompt:** Is Javadoc exit 0 alone enough to publish API docs?

**Answer:** No. Check generated HTML, relative links/fragments, staging publication, and HTTP access under the intended user role.

## 22. Review and Publish Checklist

- [ ] Identified which links are Java symbols, docs-site bases, and arbitrary URLs?
- [ ] Used `{@link}`/`{@linkplain}` for Java elements and `<a href>` for web pages?
- [ ] Java type/method references have accurate fully qualified names/signatures?
- [ ] Distinguished `@see` block tags from `{@link}` inline tags?
- [ ] Compiled dependencies placed on the Javadoc process's classpath/module path?
- [ ] Correct `-sourcepath` / `--module-source-path` per build mode?
- [ ] `-link`/`-linkoffline` both point to docs roots, not individual class HTML pages?
- [ ] Second argument to `-linkoffline` is the directory containing `element-list`?
- [ ] Metadata was generated by Javadoc and matches the external dependency version?
- [ ] Ran `-Xdoclint:all -Werror` or an equally strict docs policy?
- [ ] Avoided disabling all of DocLint just to hide warnings?
- [ ] Did not confuse DocLint accessibility with HTTP access?
- [ ] Separated `reference not found` from `element-list` I/O failures?
- [ ] Verified actual generated HTML `href`s, not only `javadoc` exit 0?
- [ ] Checked local relative links, public version paths, and redirects?
- [ ] Checked member fragments/DOM IDs, not just HTTP 200?
- [ ] Tested anonymously for public docs?
- [ ] Verified SSO/service-account roles for internal docs?
- [ ] Did not embed secrets/signed URLs in generated docs?
- [ ] Link checker caps redirects/timeouts/concurrency/backoff?
- [ ] Did not lump HTTP 403 and HTTP 404 together as "dead links"?
- [ ] Did not treat HEAD 405 as GET failure?
- [ ] Protected against SSRF and credential leakage across redirects?
- [ ] Verified CA/TLS/proxy rather than disabling certificate verification?
- [ ] Checked modularity/layout when using JPMS?
- [ ] Pinned JDK platform API docs to match Java baseline?
- [ ] Distinguished JDK 23+ `///` syntax from Java 17 Javadoc comments?
- [ ] Separate staging link validation run before promotion?
- [ ] Assigned owner, logging, schedule, and rollback plan for broken external links?

## 23. Official References Still Applicable

- [JDK 25 — The javadoc Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `-link`, `-linkoffline`, `--no-platform-links`, `-Werror`, `-Xdoclint`, and current standard doclet options.
- [JDK 17 — The javadoc Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html): flags and mechanisms compatible with a Java 17 baseline.
- [JDK 25 — Documentation Comment Specification for Standard Doclet](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): `@see`, `{@link}`, `{@linkplain}`, Java references, and HTML anchors.
- [JDK 25 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/25/javadoc/javadoc-tool.html): Standard doclet, DocLint, and emphasizing proofreading generated documentation.
- [Java SE 25 — `HttpClient`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP requests, redirects, and connection timeouts.
- [Java SE 25 — `HttpRequest`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.html): HTTP methods and per-request timeouts.
- [JDK 25 — `HttpServer`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): JDK module `jdk.httpserver` used as a loopback test server.
- [JEP 467 — Markdown Documentation Comments (JDK 23)](https://openjdk.org/jeps/467): `///` and new Markdown links still valid in current JDKs.
- [JDK 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): Java-element vs. URL links in Markdown Javadoc.
- [JDK 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` and DocLint differences between compiler and Javadoc.
- [JDK 25 — Package com.sun.source.doctree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/doctree/package-summary.html): if building tooling to parse doc comments at the AST level.

**Remember:** an external Javadoc link can be **generated accurately** yet remain **inaccessible**. `-link` reads metadata from a docs URL; `-linkoffline` reads local metadata without proving the public URL works. `-Xdoclint:all -Werror` checks Java references and markup; HTTP/access checks must run as a separate step after build/publish, classifying 401/403/404, redirects, page versions, and method fragments. Never disable DocLint/TLS or open private docs indiscriminately just to "fix a link".
