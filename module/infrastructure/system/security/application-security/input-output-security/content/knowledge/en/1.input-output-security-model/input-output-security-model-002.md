# Which Context Is Outbound Data Interpreted In

When an application sends data to a browser, API, operating system, file, or logging system, the receiving component parses that data according to a specific syntax. The exact same string can be merely plain text in one location yet become HTML markup, JavaScript code, a URL, or a command argument in another. Therefore, output safety depends on **the context at the point where the data is used**.

Within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson explains how to identify output contexts and select the corresponding controls. The goal is to maintain the boundary between data and code, prevent injection and XSS, and avoid leaking sensitive data through APIs, exported files, shells, and logs.

## 1. What is an output context?

An output context is the syntactic position where data is inserted and the parser that will interpret that position. For example:

- Inside an HTML element's content, the browser parses the string according to HTML text rules.
- Inside an HTML attribute value, the browser parses according to attribute rules; if the attribute is `href`, the value is also interpreted as a URL.
- Inside a `<script>` block, data can be parsed by JavaScript as an expression or statement.
- Inside a URL query parameter, data must conform to URL component encoding rules.
- Inside a JSON API response, data must be serialized into valid JSON.
- Inside an operating system command, data can be interpreted as syntax by the shell or by the invoked program itself, depending on how the process is spawned.

Consequently, there is no single escape operation that is safe everywhere. HTML encoding does not replace JavaScript encoding; URL encoding does not verify that a URL has a safe protocol; JSON serialization does not make a string safe if it is subsequently inserted into HTML or JavaScript improperly.

A processing flow typically looks like this:

```mermaid
flowchart LR
    A["Untrusted source<br/>request, API, file, DB"] --> B["Canonicalization<br/>normalize representation"]
    B --> C["Validation<br/>check meaning and policy"]
    C --> D["Business processing<br/>store appropriate raw data"]
    D --> E{"Data output point"}
    E --> H["HTML / DOM"]
    E --> J["JavaScript / JSON"]
    E --> U["URL / CSS"]
    E --> S["Shell / file / log"]
    H --> X["Context-appropriate encoding or safe API"]
    J --> X
    U --> X
    S --> X
```

Canonicalization and validation are typically performed at the data ingestion boundary. Output encoding is performed right at the output point, after the application knows which context the data will enter. A value used in multiple output points must be handled separately for each point.

## 2. Distinguishing four commonly confused controls

| Control | Question to answer | Role | Example |
|---|---|---|---|
| Canonicalization | Do these different representations have the same meaning? | Convert data to a canonical form so subsequent steps evaluate it consistently. | URL-decode once, normalize Unicode, normalize paths. |
| Input validation | Is this value allowed by business rules? | Accept or reject based on type, value range, structure, and policy. | ID must be a positive integer; filename contains only supported extensions. |
| Sanitization | Should part of the structured content be kept while removing dangerous parts? | Transform structured input into a permitted subset. | Allow certain formatting HTML tags after processing with an allowlist-based sanitizer library. |
| Output encoding | How do we ensure the target parser treats this value as data? | Encode special characters according to the exact syntax at the output point. | HTML-encode text before rendering in HTML; use a JSON serializer for JSON responses. |

These controls complement each other rather than replacing one another. Validation does not guarantee that a string is safe for HTML, JavaScript, or a shell. Sanitization is appropriate when the product genuinely needs to accept structured content such as HTML; no sanitizer is needed for a plain-text display name. Output encoding protects syntactic boundaries but does not replace access control checks or business policies.

Normalization should happen before validation so that checks evaluate the exact form the system will use. Do not arbitrarily re-decode or re-normalize in later layers, as one layer might see a different value from the layer that validated it. After business processing, encode at the output point according to the actual context. Do not store an HTML-encoded value to reuse everywhere: that approach easily causes double encoding and still fails to protect other contexts.

## 3. Common contexts

| Output point | Parser / context | Appropriate handling | Mistakes to avoid |
|---|---|---|---|
| HTML text content | HTML text node | Use `textContent` or auto-escaping templates. | Concatenating strings and assigning to `innerHTML`. |
| HTML attribute | HTML attribute; may contain nested contexts like URL | Use auto-escaping templates, keep attribute names fixed; validate URLs separately if `href` or `src`. | Placing data into `on*`, `style`, or unvalidated URL attributes. |
| JavaScript | JavaScript syntax, often nested inside HTML | Avoid inserting data directly into scripts; pass via JSON API or safe data mechanisms. | Interpolating user strings into inline JavaScript code. |
| URL | Scheme, host, path, query, and fragment | Use URL construction APIs and encode individual components; allowlist scheme/host per business rules. | Encoding only and assuming a URL cannot be `javascript:` or a malicious redirect URL. |
| CSS | CSS syntax, which may contain URLs | Avoid building CSS from data; set properties via APIs with validated values. | Concatenating data into stylesheets, selectors, or arbitrary `url()`. |
| JSON / API | JSON syntax and API contract | Use the framework's serializer, correct `Content-Type`, and control which fields may be returned. | Manually concatenating JSON strings or returning excessive sensitive data. |
| Shell / OS program | Shell grammar or program argument parsing rules | Invoke a fixed executable with a separate argument list, disable shell; allowlist arguments. | Concatenating data into a command string and invoking a shell. |
| Logs / exported files | Log format, CSV, spreadsheet, or specific file format | Use structured logging, strip control characters per policy; export in proper format. | Allowing log line forging or creating spreadsheet cells with unintended formulas. |

### 3.1. HTML: distinguishing text nodes and attributes

In an HTML text node, data needs to be displayed as text. The DOM API `textContent` serves this exact purpose:

```js
const message = document.createElement("p");
message.textContent = profile.displayName;
container.append(message);
```

Avoid passing untrusted data into `innerHTML`, `outerHTML`, or `document.write`:

```js
// Unsafe: the string is parsed as HTML markup.
container.innerHTML = `<p>${profile.displayName}</p>`;
```

If using a template engine, prefer auto-escaping syntax. Use raw HTML output mode only after the content has been processed by a suitable sanitizer and the product genuinely needs to permit markup. The sanitizer must use an allowlist of tags, attributes, and protocols; it must be kept up to date and configured according to product policy. Regex or stripping a few suspicious strings is not a reliable HTML sanitizer.

HTML attributes are a different context. Attribute names should be constants controlled by the application. Do not place data into event attributes such as `onclick`, `onerror`, or the `style` attribute. For `href` and `src`, HTML escaping only protects attribute syntax; it does not decide whether the URL is permitted. Parse the URL, check the scheme and host against policy, and only then assign the value. For example:

```js
const allowedHosts = new Set(["docs.example.com"]);
const target = new URL(profile.documentationUrl);

if (target.protocol !== "https:" || !allowedHosts.has(target.hostname)) {
  throw new Error("Link address is not allowed");
}

const link = document.createElement("a");
link.href = target.href;
link.textContent = "Documentation";
container.append(link);
```

The snippet above illustrates validating an absolute URL against an allowlist. If business logic permits relative URLs or multiple hosts, explicitly specify the base URL and corresponding allowlist. Do not use simple string checks like `startsWith("https://trusted.example")`, as hostnames can contain misleading suffixes.

### 3.2. JavaScript: keeping data outside executable code

Inline JavaScript inside an HTML document creates a nested context: the HTML parser processes the `<script>` tag first, and then the JavaScript parser processes the script content. Therefore, escaping solely for JavaScript syntax is not guaranteed to be safe against the HTML parser. For instance, a closing script tag sequence can terminate the script element even if it appears inside a JavaScript literal.

A safer design is to load data via a JSON API and insert it into the DOM using appropriate APIs:

```js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Failed to load profile");
}

const profile = await response.json();
document.querySelector("#display-name").textContent = profile.name;
```

On the server side, use the framework's serializer instead of manually concatenating JSON strings:

```js
// Example with a framework providing a json() method.
res.status(200).json({
  name: user.displayName
});
```

If a system must embed JSON into HTML, use a serialization mechanism designed specifically for the HTML script data context and ensure characters that can open an HTML tag, especially `<`, are represented safely. Do not assume `JSON.stringify()` alone is sufficient for all embedding methods. Fetching JSON via a separate endpoint is usually easier to control.

### 3.3. URL: component encoding and destination checking

URLs consist of multiple components with different rules. When placing data into a query parameter, use `URLSearchParams` instead of manually concatenating `?`, `&`, and strings. When placing a value into a path segment, encode that segment individually; do not encode the entire URL because structural delimiters would also be altered.

```js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userQuery);
window.location.assign(url.href);
```

Encoding prevents data from breaking URL component structure, but it does not replace validation. For user-supplied URLs or URLs used for redirects, parse them with a URL API and enforce an allowlist for scheme, host, port, or path per business rules. Typically only `https:` should be allowed; if relative URLs are permitted, bind them to the expected origin. Validate the URL after parsing to avoid discrepancies between how the application checks it and how the browser interprets it.

For file paths, canonicalization must account for decoding, separators, and `.` / `..` segments. After normalization, verify that the real path remains inside the permitted root directory. Do not rely on replacing `../` strings or encoding dot characters to prevent path traversal.

### 3.4. CSS: restricting data that can form syntax

CSS has its own syntax and can load resources via `url()`. Do not concatenate untrusted data into stylesheets, selectors, property names, or CSS expressions. If styling must be adjusted dynamically from data, use APIs that set specific properties and validate values against an allowed domain—such as accepting only predefined colors, sizes, or alignments. Avoid letting users supply arbitrary values that could contain URLs or complex CSS syntax.

### 3.5. JSON and APIs: serialize properly, return only the right data

API responses must be generated using the framework's JSON serializer or a standard library. Set the appropriate `Content-Type: application/json`; for content that might be downloaded or interpreted by a browser, consider `X-Content-Type-Options: nosniff` according to deployment policy. Do not manually construct JSON by concatenating quotes and commas, as quotes, backslashes, and control characters can corrupt the structure.

JSON serialization only guarantees valid JSON syntax. It does not determine whether the caller has permission to view a field. The API must still enforce authorization, select only the necessary fields to return, and omit tokens, passwords, secret keys, or personal data without a legitimate purpose. When the client receives JSON, the data remains untrusted and must be handled safely at subsequent display or execution points.

## 4. Output points outside the browser

### 4.1. Shell and operating system programs

Command injection vulnerabilities typically arise when an application concatenates data into a command string and hands that string to a shell to parse. The preferred approach is to invoke a defined executable with a separate argument list and disable the shell:

```js
import { spawn } from "node:child_process";

// REPORT_TOOL is a fixed executable path in trusted configuration.
// reportId has been validated against the business ID format.
const child = spawn(REPORT_TOOL, [reportId], {
  shell: false,
  stdio: "ignore"
});
```

Do not accept arbitrary executable names, options, or command snippets from users. A separate argument list prevents the shell from interpreting semicolons, pipes, or control characters as shell syntax, but the target program still has its own argument-parsing rules. Therefore, you still need to allowlist values, restrict process privileges, and use an end-of-options marker like `--` when supported by the program and needed to prevent values starting with a dash from being treated as options. If a shell must be used, quoting must match the exact shell and operating system; there is no generic escape function that is safe across all environments.

For SQL, the same principle applies: keep data separate from query syntax using prepared statements or parameterized queries. Do not use HTML/URL encoding to prevent SQL injection. Table names, column names, or sort directions generally cannot be bound as regular values; if dynamic selection is needed, map user selections to a fixed list of identifiers defined by the application.

### 4.2. Logs and observability systems

Logs are often viewed as internal output yet can still contain untrusted data. If data contains CR/LF or control characters, an attacker can forge fake lines, mislead investigations, or break log collector parsers. Prefer structured loggers that record each event as separate data fields using the logger's serializer format. For line-based logging systems, handle control characters per policy so that one value cannot forge another record.

Do not log passwords, session tokens, access tokens, secret keys, or sensitive full request contents. Apply redaction at the logger or logging layer, and limit read permissions and retention periods. If logs are displayed in a web dashboard, the dashboard must still escape data for the HTML context; data that has passed through logs does not automatically become trustworthy.

### 4.3. Downloaded files and exported data

When returning files to the browser, determine the content type based on actual format and server policy rather than trusting client-supplied extensions or MIME types. Use an appropriate `Content-Type`, consider `Content-Disposition: attachment` for downloadable content, and set `X-Content-Type-Options: nosniff` to reduce browser MIME sniffing. Filenames in headers must be generated or encoded using dedicated APIs; strip CR/LF and never concatenate arbitrary strings directly into headers.

HTML, SVG, or formats capable of containing active content must be handled carefully if served from the same origin as the application. For uploads, enforce size limits, verify format using actual content, use safe parsers, scan for malware when appropriate, and store outside the web root or in isolated storage. Generate server-controlled storage filenames; never use the raw client-supplied filename as the destination path.

When exporting CSV for opening in spreadsheets, watch out for CSV formula injection. A cell beginning with characters such as `=`, `+`, `-`, or `@` can be interpreted as a formula by some spreadsheet applications. Standard CSV quoting alone is insufficient to prevent formula execution. Apply a safe spreadsheet export policy, such as exporting cells as text in a suitable spreadsheet format or neutralizing values that could be interpreted as formulas according to the target application's rules. Test the exported files in the exact spreadsheet applications used by target users.

## 5. Nested contexts and double encoding bugs

A value may pass through multiple parsers. For example, a URL placed in an `href` attribute must be valid under URL rules, and then the entire attribute value must still be HTML-encoded when rendered by a template. The processing order is:

1. Parse and validate the URL against the application's policy.
2. Construct the URL using an appropriate API, encoding the necessary components.
3. Insert the URL into the HTML attribute using an auto-escaping template engine or an appropriate HTML attribute encoder.

Similarly, JSON data embedded into HTML must satisfy both JSON serialization rules and the rules of the surrounding HTML context. Always identify every syntactic layer the data passes through; handle the inner layer with its corresponding API and then handle the outer layer at the output point.

Double encoding happens when an already-encoded value is encoded again, corrupting the displayed content or creating discrepancies between layers. Conversely, omitting encoding because you assume data was escaped in a previous layer is also dangerous: the same data may be reused in a different context. A maintainable design keeps business data in canonical form, explicitly represents data types within the application, and encodes right at the output point.

## 6. Design principles to uphold

- **Identify the sink before choosing an encoder.** Ask whether the data will be parsed by HTML, JavaScript, URL, CSS, JSON, shell, SQL, a logger, or a file format.
- **Prefer APIs that preserve the boundary between data and code.** Use `textContent`, auto-escaping templates, JSON serializers, URL APIs, parameterized queries, and process invocations with separate arguments.
- **Use allowlists for finite-domain values.** Examples include URL schemes, allowed hosts, executable names, file types, report formats, or sorting options.
- **Do not confuse encoding with authorization.** A perfectly serialized JSON response can still leak data if it returns fields the caller is not permitted to see.
- **Do not trust data merely because it comes from a database or internal service.** Data may have originated from a user, been modified by another process, or been imported from an external system.
- **Do not create a single generic `escape()` function for all outputs.** Choose the encoder or API matching the exact context and library in use.
- **Keep sanitizer libraries and template engines updated.** Configure allowlists, review changes, and re-test upon upgrades.
- **Limit blast radius when handling fails.** Run processes with least privilege; store files in isolated storage; ensure logs and APIs contain only necessary data.

## 7. Testing output safety

Testing must verify how data is interpreted at the receiving point, not just whether an input string passes validation. For each sink, prepare test data containing special characters, delimiters, Unicode characters, control strings, and appropriate boundary values. Then inspect the result in the exact target parser or application.

| Area | What to test | Expected outcome |
|---|---|---|
| HTML text and attributes | `<`, `>`, `&`, single/double quotes, and markup-like strings. | Content is displayed as data; no new elements or attributes are created. |
| URL | Disallowed schemes, hostnames resembling valid hosts, queries containing `&` and `=`. | URL is rejected if violating policy; query components remain intact. |
| JavaScript / JSON | Quotes, backslashes, newlines, and strings capable of closing a script tag. | Data is parsed properly; program structure or HTML document structure is unaltered. |
| Shell | Spaces, quotes, command separators, values starting with `-`. | Program receives a single argument as contracted; no unintended commands or options arise. |
| Logs | CR/LF, tabs, control characters, and very long values. | Records cannot forge other events; sensitive data is masked. |
| Files / CSV | Unusual filenames, malformed contents, CSV values with formula prefixes. | Paths stay within allowed areas; content types are handled properly; spreadsheets do not execute data as unintended formulas. |

Add regression tests for flows with multiple transformation layers, such as data coming from an external API into a database and then displayed on a dashboard, or an uploaded filename being logged and later used in a processing job. Tests must confirm both that valid cases are preserved intact and that invalid cases are rejected or displayed as plain text.

## 8. Checklist when reviewing an output point

1. What is the data source, and can it be controlled by users or external systems?
2. Which parser will receive the data, and in what syntactic position does the data sit?
3. Are there nested contexts such as a URL inside an HTML attribute or JSON inside HTML?
4. Has the value been canonicalized and validated according to business rules?
5. Is there a dedicated API or serializer to maintain the boundary between data and code?
6. If structured HTML content is required, does the sanitizer have an explicit, up-to-date allowlist?
7. Does the API return only permitted fields; do logs mask secrets and prevent line forging?
8. Do files, CSVs, and OS processes restrict permissions, paths, data types, and arguments?
9. Are there tests at the exact receiving point proving that data is not interpreted as unintended syntax?

When reviewing, trace data from source to specific sink. Identifying the exact output context is the decisive step in choosing the right control: validation decides whether the value is permitted, canonicalization makes representations consistent, sanitization restricts structured content, and output encoding or safe APIs keep data in its proper role as data when the target parser consumes it.
