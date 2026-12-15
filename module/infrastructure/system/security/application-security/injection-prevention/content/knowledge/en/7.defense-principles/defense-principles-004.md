# Contextual Encoding: Preventing Injection by Handling Data According to Context

## 1. Why encode according to context?

A user-supplied string can be completely valid for business purposes yet become dangerous when the program **places it into a position with syntactic meaning**. For example, the display name `<img src=x onerror=alert(1)>` may simply be text data. If inserted raw into HTML via `innerHTML`, the browser can interpret it as part of the document; if assigned to `textContent`, it is displayed as literal text.

**Contextual encoding (context-aware encoding/escaping)** is the process of converting characters that carry special meaning at the *destination position* into representations that can no longer control syntax at that position. This method is especially critical for **Cross-Site Scripting (XSS)** and injection into HTML, URLs, attributes, JavaScript, CSS, or XML. There is no single `escape()` function safe for every position.

In the **Injection Prevention** module, untrusted data can travel from API clients, query strings, cookies, databases, files, partner APIs, or language model outputs to various sinks such as SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. This lesson focuses on the **principle of contextual handling**: at browser/rendering positions, use output encoding or safe DOM APIs; in SQL, use parameterization; for OS commands, separate arguments; for prompts, separate data from authoritative instructions.

After this lesson, readers will be able to:

- Identify the destination (*sink*) and final syntactic context into which data is placed.
- Choose HTML text encoding, HTML attribute encoding, URL component encoding, or safe DOM APIs as appropriate.
- Recognize positions where escaping characters alone is **not enough**, such as `href="javascript:..."`, event handlers, or dynamic scripts.
- Distinguish encoding, validation, sanitization, parameterization, and supplementary risk-reduction measures.
- Write tests ensuring dangerous data is rendered as data and is not executed.

## 2. Same value, many different contexts

Consider a client-controlled input string:

```text
Tom & Jerry <script>alert(1)</script> "test"
```

If it is displayed inside an HTML paragraph, characters like `&`, `<`, and `>` must be safely represented so the browser does not create a `<script>` element. One encoded representation in HTML text is:

```html
<p>Tom &amp; Jerry &lt;script&gt;alert(1)&lt;/script&gt; "test"</p>
```

However, when the string is inserted into a quoted HTML attribute, the corresponding quote must also be encoded; if the string is used as part of a URL, it must be encoded as a **URL component** and have its scheme/destination validated; if it appears inside JavaScript, HTML entity encoding does not have the same meaning as escaping a JavaScript string.

| Destination receiving data | Position example | Safety principle |
| --- | --- | --- |
| HTML text node | `<p>DATA</p>` | HTML text encoding or auto-escaping text rendering APIs. |
| Quoted HTML attribute | `<input value="DATA">` | HTML attribute encoding, **always quoted**; attribute name must be fixed/allowlisted. |
| URL path/query component | `/search?q=DATA` | `encodeURIComponent` for a single component; restrict protocol/origin of the full URL. |
| URL inside an HTML attribute | `<a href="URL">` | Construct URL properly, **validate scheme**, then encode for HTML attribute at render time. |
| JavaScript string / script block | `<script> ... DATA ... </script>` | Avoid inline insertion; pass data via a channel separate from scripts; if required, use a serializer safe for HTML script contexts. |
| CSS value / stylesheet | `style="color: DATA"` | Choose values from an allowlist or use CSSOM with type validation; avoid generating arbitrary CSS. |
| DOM text | `element.textContent` | Assign as text; avoid `innerHTML` for text content. |
| XML text/attribute | XML element/attribute | XML escaping or XML node creation APIs; XPath expressions require separate protection. |
| SQL value | `WHERE name = ?` | Placeholders and bind values; do not use HTML escaping. |
| OS command argument | `execFile(file, args)` | Separate executable and `argv`, plus validation/option allowlist; do not use shell strings. |

**The deciding factor is where the value is used in the final step**, not the data source or whether it was encoded in an earlier step. A string encoded for display in HTML text is not automatically safe when moved to a URL, SQL, or a shell.

## 3. HTML text and HTML attributes

### 3.1. Data inside HTML content (text nodes)

When an application genuinely needs to generate HTML strings, use a template system with **auto-escaping** or a maintained output encoding library. For example, in EJS, `<%= displayName %>` escapes HTML data by default, whereas `<%- displayName %>` inserts raw content and should not be used with untrusted data.

```ejs
<h1>Hello, <%= displayName %></h1>
<p>Bio: <%= biography %></p>
```

If `displayName` contains `<script>`, the template engine escapes the content so the browser displays it as text. Correct behavior must be verified for the actual template engine version; do not assume every template engine auto-escapes in all template modes.

When manipulating the DOM with JavaScript, a clearer approach is using APIs that preserve text semantics:

```js
const nameFromApi = "<img src=x onerror=alert(1)>";
const heading = document.querySelector("#profile-name");

// Displayed as text, does not become an HTML element.
heading.textContent = nameFromApi;

// Unsafe with untrusted data:
// heading.innerHTML = nameFromApi;
```

Note that `textContent` handles *text*; if rich formatted HTML entered by users must be displayed, you cannot simply switch to `textContent` because markup would be lost. When a subset of HTML is permitted, use a **dedicated HTML sanitizer** with an allowlist of tags/attributes kept up to date with browser behavior, and continue applying safe rendering policies.

### 3.2. Data inside HTML attributes

Inside a quoted attribute, data containing quotes can prematurely terminate the attribute value if concatenated directly into markup. Dangerous example:

```js
// Unsafe: building HTML by concatenating client data.
const html = '<input value="' + userValue + '">';
container.innerHTML = html;
```

A better design passes the value through an auto-escaping template into a **fixed-name, quoted attribute**, or uses a DOM property:

```js
const input = document.createElement("input");
input.value = userValue;
container.replaceChildren(input);
```

In HTML attributes, HTML escaping handles quote/markup syntax; however, it does not prevent **attributes with executable semantics**. For example, inserting strings into `onclick`, `onerror`, or `srcdoc` is dangerous even after HTML escaping because the browser interprets the value itself as script or HTML. Never allow untrusted data to serve as an attribute name or construct inline event handlers; use `addEventListener` with application-authored callbacks.

### 3.3. HTML text is not the same as attributes, JavaScript, or CSS

Do not use a single `escapeHtml` function everywhere merely because the data ends up "inside an HTML page". HTML structure involves multiple nested parsers: the browser first parses HTML, and may subsequently parse URLs, JavaScript, or CSS in specific positions. Escaping at the outer layer **does not replace** the rules of inner layers.

## 4. URLs: component encoding and scheme/destination validation

When building a URL from user data, separate two tasks:

1. **Encode individual components** that the client is allowed to control, such as a path segment or a query parameter.
2. **Validate the full URL** when the caller is allowed to choose paths, hosts, or schemes, in order to block `javascript:`, out-of-policy origins, or disallowed schemes/resources.

Node/Browser JavaScript example:

```js
const keyword = "ô tô & xe đạp";
const url = "/search?q=" + encodeURIComponent(keyword);
// /search?q=%C3%B4%20t%C3%B4%20%26%20xe%20%C4%91%E1%BA%A1p

// You can also use URLSearchParams to build query strings properly:
const query = new URLSearchParams({ q: keyword }).toString();
const searchLink = "/search?" + query;
```

Do not encode an **entire URL** with `encodeURIComponent` and expect it to keep its structure. Do not use `encodeURI` instead of `encodeURIComponent` for a query value, because delimiters like `&` and `=` may retain unintended syntactic meaning.

If a user-supplied link must be accepted:

```js
function permittedInternalUrl(rawUrl) {
  const candidate = new URL(rawUrl, window.location.origin);
  if (!["https:", "http:"].includes(candidate.protocol)) {
    throw new Error("Unsupported scheme");
  }
  if (candidate.origin !== window.location.origin) {
    throw new Error("External origin is not allowed");
  }
  return candidate.href;
}

const link = document.createElement("a");
link.href = permittedInternalUrl(urlFromApi);
link.textContent = "Open page";
```

This example intentionally restricts URLs to the same origin. If the product supports external links, a dedicated protocol/origin/hostname policy is needed. When the server itself fetches content from a URL, SSRF risks exist alongside injection; destination validation and network restrictions are required, not just URL encoding.

When placing a validated URL into markup via a template, **HTML attribute escaping** is still needed:

```ejs
<a href="<%= safeHref %>">Open link</a>
```

If you only escape HTML characters without checking the scheme, `javascript:alert(1)` can still act as an executable URL when clicked. **HTML encoding and URL validation are two distinct layers.**

## 5. JavaScript and CSS: prefer avoiding inserting data into syntax

### 5.1. Inline scripts are a dangerous context

An XSS-prone pattern is concatenating untrusted values directly into JavaScript:

```html
<!-- UNSAFE: userName is inserted without a specialized mechanism -->
<script>
  const userName = "USER_INPUT";
</script>
```

If you only HTML-escape this string, the parser inside a `<script>` element **does not** behave like an ordinary text node; HTML entities do not automatically become properly escaped JavaScript characters. Even `JSON.stringify(data)` is not sufficient on its own for embedding arbitrary JSON directly inside an HTML inline script: strings like `</script>` can terminate the script element at the HTML layer before the JavaScript parser runs.

**Preferred approach:** serve data from a JSON endpoint with `Content-Type: application/json` and retrieve it via `fetch`, or place data via DOM APIs / template HTML-attribute-escaped `data-*` attributes and read it via `dataset`. From JavaScript, use `textContent`, `value`, and safe properties instead of constructing scripts or HTML strings.

If embedding JSON inside an HTML document is unavoidable, use a serializer specifically designed for **HTML embedding contexts**, ensuring characters dangerous to HTML script parsing (especially `<`, script-closing sequences, and other required escapes) are handled properly. Never write a naive string-replacement helper and reuse it everywhere.

### 5.2. Dynamic CSS requires allowlists and type validation

CSS values have their own structure: properties, functions, URLs, selectors, or stylesheet rules. HTML attribute encoding does not stop CSS values from carrying unintended semantics. When only picking colors or display styles, use a fixed mapping:

```js
const colorClass = new Map([
  ["success", "notice-success"],
  ["warning", "notice-warning"],
  ["error", "notice-error"],
]);

const selected = colorClass.get(severityFromApi) ?? "notice-warning";
const badge = document.querySelector("#status-badge");
badge.className = selected;
```

If dynamic values must be assigned, use CSSOM/style properties with validation for the exact value type, such as a valid numeric dimension. Never concatenate user data into `style`, selectors, or an entire `<style>` block. For `url(...)`, apply an appropriate URL policy as well.

## 6. How contextual encoding differs from input validation, sanitization, and parameterization

| Technique | Where it applies | Example | Limitations |
| --- | --- | --- | --- |
| **Input validation** | On data receipt, per field contract | `sort` only accepts `name`/`newest`; character length limits | Cannot anticipate every target context; valid strings can still cause XSS if rendered unsafely. |
| **Canonicalization** | When normalizing per data contract | Unicode NFC, decoding URLs exactly once | Does not strip dangerous syntax; transformations after validation can change meaning. |
| **Output encoding** | At or right next to the rendering sink | HTML text/attribute escaping | Meaningful only in a specific context; does not verify URL schemes or access permissions. |
| **HTML sanitization** | When intentionally allowing a subset of untrusted HTML | Tag/attribute allowlist sanitizer | Requires a dedicated sanitizer; does not replace other defenses. |
| **SQL parameterization** | SQL query execution | `WHERE id = $1` with separated values | Cannot bind column names or `ORDER BY` directions: use an allowlist. |
| **NoSQL schema/filter construction** | NoSQL APIs | Accept validated scalars, build filters server-side | Never pass arbitrary client objects/filters/operators. |
| **OS argument separation** | Subprocesses | `execFile(binary, ["-e", term])` | Does not automatically stop option injection or inputs meaningful as scripts to the target program. |
| **Least privilege** | Services and execution permissions | DB account granted only needed privileges | Reduces impact when a defense layer fails; does not replace sink protection. |

For example, "sanitizing" a string by stripping single quotes before putting it into SQL is nowhere near as reliable as **bind parameters**. Likewise, SQL bind parameters do not make stored data safe when inserted directly into `innerHTML` on an admin page. Each point of use has its own context and defense mechanism.

### Other sinks in the injection prevention module

- **SQL:** use prepared statements/placeholders and bind values; structural parts such as table/column names and `ORDER BY` must be selected via fixed mappings. HTML-encoding SQL data can corrupt values without stopping SQL injection.
- **NoSQL:** validate real types at runtime and avoid accepting arbitrary client-defined filter objects/operators. An object like `{"$ne": null}` must be handled by the field schema, not automatically become a query condition.
- **OS commands:** choose a trusted executable and invoke via an argument vector without a shell; guard against option/argument injection, paths, and filesystem permissions.
- **LDAP filters:** use escaping matching LDAP filter syntax, not HTML entities. Per filter rules, characters such as `*`, `(`, `)`, `\`, and NUL have specific escape representations; the parser and specific library determine the proper API.
- **XPath:** prefer APIs supporting variables/binding rather than concatenating input into XPath expressions. If the library lacks support, construct string literals properly with XPath quote and structure handling; HTML escaping does not replace XPath handling.
- **XML/templates:** use XML node-building libraries / context-appropriate auto-escaping; do not build XML or template code by concatenating data into executable syntax.
- **Prompt injection:** there is no universal "prompt escape" that guarantees a model will ignore malicious instructions. Keep lower-trust data sources separate from authoritative instructions, restrict tool permissions, verify actions, and enforce data authorization.

## 7. End-to-end example with Express and EJS

Suppose an API serves profile data `displayName`, `bio`, and a resource ID. Strings may contain quotes, angle brackets, or HTML characters; do not strip those characters merely because they look special.

### Backend producing safe structured data

```ts
import express from "express";
import { z } from "zod";

const app = express();

const profileIdSchema = z.string().regex(/^[A-Za-z0-9_-]{1,40}$/);
const themeSchema = z.enum(["light", "dark"]);

app.get("/profiles/:id", async (req, res, next) => {
  const parsedId = profileIdSchema.safeParse(req.params.id);
  const parsedTheme = themeSchema.safeParse(req.query.theme ?? "light");

  if (!parsedId.success || !parsedTheme.success) {
    return res.status(400).send("Invalid request");
  }

  try {
    // Assumed service function already checks profile read authorization on the backend.
    const profile = await getAuthorizedProfile(req, parsedId.data);
    if (!profile) return res.sendStatus(404);

    // Encode only the ID as a URL path segment, with a server-controlled prefix.
    const profileHref = "/profiles/" + encodeURIComponent(parsedId.data);

    return res.render("profile", {
      displayName: profile.displayName,
      bio: profile.bio,
      profileHref,
      theme: parsedTheme.data,
    });
  } catch (error) {
    return next(error);
  }
});
```

### HTML template with auto-escaping and allowlist

```ejs
<section class="profile theme-<%= theme %>">
  <h1><%= displayName %></h1>
  <p><%= bio %></p>
  <a href="<%= profileHref %>">View profile</a>
</section>
```

Protective points in this design:

1. `displayName` and `bio` may contain HTML characters, yet are escaped by EJS in the **HTML text context**, preventing them from becoming tags or scripts.
2. `theme` is a server-validated enum, then encoded by EJS when placed inside an attribute. Callers cannot supply arbitrary `class`, `style`, or attribute names.
3. `profileHref` is built by the server from a fixed prefix and validated ID, encoded as a URL component; EJS encodes it again when placed in an HTML attribute.
4. `getAuthorizedProfile` must enforce authorization for the caller and specific resource; output encoding does not replace authorization.
5. When the profile is read from a database, the data source can still be untrusted. Having been stored or validated previously does not replace output encoding at render time.

**Do not use** raw output syntax like `<%- bio %>` for user data. If a feature requires rich text, design an HTML sanitizer pipeline with an appropriate allowlist, check the template's rendering mode, and use CSP/Trusted Types as defense-in-depth layers when deployable.

## 8. Common mistakes when encoding by context

### 8.1. Encoding too early and using in the wrong place

If a product stores `&lt;hello&gt;` in the database instead of the original `<hello>`, later rendering may suffer **double encoding** (displaying `&amp;lt;`) or another layer may decode it and re-expose unprotected syntax. A useful default for ordinary text is to **store data according to the business contract**, then encode near each sink. When storing sanitized rich HTML is required, define the format, policy, and permitted usage sites explicitly.

### 8.2. Confusing output encoding with URL validation

`<a href="<%= rawUrl %>">` can be completely escaped as an HTML attribute while still pointing to `javascript:` or a spoofed domain. Validate the protocol/origin/destination according to purpose first; then render with attribute encoding.

### 8.3. Assuming frameworks auto-escape across every API

React escapes data in text nodes by default, yet `dangerouslySetInnerHTML` opens a raw HTML path. Vue has `v-html`, Angular has sanitizer-bypass APIs, and many template engines provide raw output operators. Do not use those shortcuts for data not processed by a specialized mechanism. Framework auto-escaping also does not verify authorization or URL contents.

### 8.4. Letting user data choose code structure

Even when every value is HTML-escaped, letting the client pick arbitrary tag names, attribute names, event handlers, script fragments, or CSS selectors can lead to injection. **Structure must be controlled by the server/application**, while the client only fills values within a defined schema.

### 8.5. Decoding or normalizing after checks

Another processing layer may decode entities, percent-encoding, or normalize Unicode and feed the result into a new sink. If this changes the meaning of the data, re-validate after transformation and protect at the final sink. There is no single "cleaned input" that stays safe everywhere forever.

## 9. Contextual encoding test matrix

| Case | Input or point of use | Expected behavior |
| --- | --- | --- |
| HTML markup | `<b>Admin</b>` as display name | Displays exact characters; no `b` tag created by input. |
| Ampersand character | `Tom & Jerry` | Displays a single `&`; no double-encoding. |
| Quotes in attributes | `" autofocus onfocus="...` | Does not break out of quoted attribute; creates no new attributes. |
| HTML script payload | `<script>alert(1)</script>` | Does not create/execute script when rendered as text. |
| HTML event handler | Strings containing `onerror` / `onclick` | Does not become an executed attribute/event handler. |
| URL query value | `a&b=c` | Encoded as **one** query value; creates no unintended parameters. |
| Dangerous URL protocol | `javascript:alert(1)` | Rejected at scheme check; does not turn `href` into JavaScript navigation. |
| Out-of-policy URL origin | HTTP(S) URL to another domain | Rejected or handled per external-link policy. |
| Inline script | String `</script>` inside data | Not embedded raw into script; uses JSON endpoint or HTML-safe serializer. |
| CSS value | Client-sent CSS string | Does not create arbitrary CSS rules; replaced by enum/validated value. |
| SQL value | `' OR 1=1 --` | Does not alter query structure due to bind parameters, regardless of HTML escaping. |
| NoSQL operator | Object containing `$ne` instead of string | Rejected by schema or not passed as an arbitrary operator. |
| Stored XSS | Save an HTML string then read from database | Subsequent render still escapes per display context. |
| Template raw output | A view using raw/unescaped interpolation | Tests detect the unescaped render path; fix template. |
| Unicode/entity encoding | Data with `&lt;`, combining Unicode characters | Decoded/normalized per contract; encoded correctly at final sink without display bugs or markup execution. |

Tests can run against a real DOM or browser test environment to verify **no unexpected elements/event handlers exist**, rather than merely searching for `&lt;` in HTTP responses. For URLs, inspect parsed properties like `protocol` and `origin`, as well as query parameter counts. For SQL and OS commands, verify data is passed via binding/`argv`, not merely by checking HTTP status codes.

## 10. Checklist when designing a data flow

1. Which lower-trust data sources enter the feature: request bodies, URLs, cookies, stored data, files, third-party APIs, or model outputs?
2. Which destination does the value reach: HTML text, HTML attribute, URL, JavaScript, CSS, SQL, NoSQL, LDAP, XPath, shell, template, or LLM?
3. Are tag names, attribute names, SQL identifiers, executables, options, or authoritative instructions kept fixed or chosen via an allowlist?
4. Can safe structure-building APIs—such as `textContent`, `setAttribute` for permitted attributes, `URLSearchParams`, parameterized queries, or `execFile`—be used instead of string concatenation?
5. If using a template engine, where does it auto-escape and where does it allow raw output? Is there any untrusted path to raw HTML, inline event handlers, or scripts?
6. Are URLs component-encoded and validated for protocol/origin according to business logic before rendering?
7. Are HTML/CSS/JS handled according to the **exact final context**? Could decoding, normalization, or data reuse change the context?
8. Does rich text require a dedicated HTML sanitizer? Are tag, attribute, URL, and sanitizer update policies clear?
9. Have you tested `< > & " '`, event handler payloads, dangerous URL schemes, stored-then-re-rendered data, and double encoding?
10. Have CSP, Trusted Types (if supported by the platform), authorization, and least privilege for services been applied as supplementary defense layers for high-risk areas?

**Core principle:** decide how to handle data only when you know **the exact syntax and context where it is used**. Data placed into HTML text needs HTML text escaping; URLs must be constructed and validated per URL rules; SQL needs bind parameters; shells need argument separation; other sinks need their own mechanisms. Input validation against contracts and safe sink-level handling must coexist so untrusted data never becomes commands or execution syntax.
