# Script MIME: content format and JavaScript execution boundaries

**Chapter:** Content type  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and empirical behavior verification.

A script's MIME type tells the browser what kind of content a response contains. For JavaScript, the MIME type is part of the decision on whether a resource is treated as executable code. If the server sends the wrong `Content-Type`, the browser may reject the script, apply MIME sniffing rules, or behave differently between classic scripts and module scripts.

Script MIME is a security boundary because JavaScript running in an origin can read the DOM, call APIs with the page's credentials, and access state permitted to same-origin scripts. If user-controlled content is served as JavaScript on a trusted origin, the flaw can become stored/reflected XSS. Conversely, if a legitimate script is served with the wrong MIME type, functionality can break on certain browsers or when strict MIME checking is enabled.

Setting the right MIME type does not by itself make JavaScript safe. A file with a JavaScript `Content-Type` will still execute malicious code if content has been injected. `X-Content-Type-Options: nosniff` prevents certain forms of improper MIME interpretation, but it does not replace output encoding, CSP, Trusted Types, upload controls, or authorization.

## 1. Learning Objectives

After this lesson, you can:

1. Explain MIME type, media type, essence, and the `Content-Type` response header.
2. Recognize JavaScript MIME types and choose `text/javascript` for scripts.
3. Distinguish classic scripts, module scripts, and data blocks inside `<script>` tags.
4. Explain strict MIME checking and the role of `X-Content-Type-Options: nosniff`.
5. Understand how browsers handle MIME sniffing differently by request destination and script kind.
6. Analyze how `type="module"` fetches dependencies and applies CORS.
7. Distinguish script MIME from MIME types for JSON, import maps, and embedded data.
8. Understand the risks when uploads/user content are served from the application origin.
9. Combine CSP, SRI, CORS, CORP, and `nosniff` to protect script resources.
10. Inspect `Content-Type`, response headers, and execution behavior in DevTools.

## 2. MIME types and Content-Type

### 2.1. What is a MIME type?

A MIME type (media type) describes the type of data in a representation. In HTTP, the server typically declares it via the `Content-Type` response header.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff

console.log("hello");
```

`text/javascript` is the media type; `charset=utf-8` is a parameter describing the character set. For modern JavaScript, UTF-8 is the standard choice. Avoid relying on other charsets or letting the server guess encodings inconsistently.

A MIME type has the general structure `type/subtype` and may include parameters. When comparing content types, browsers usually inspect the MIME essence (`type/subtype` after parsing), rather than comparing the entire header string by searching for an arbitrary substring. For example, `text/javascript; charset=utf-8` has the essence `text/javascript`.

### 2.2. Content-Type is determined on the server

Servers, frameworks, reverse proxies, or object storage can determine MIME types based on extensions, metadata, or configuration. These layers can disagree:

- A `.js` file is sent as `application/octet-stream`.
- An uploaded file named `.jpg` actually contains HTML/JavaScript.
- A CDN overwrites `Content-Type` based on the extension.
- The origin returns `text/plain` while a proxy changes it to `text/html`.
- A dynamic route returns JavaScript while the framework defaults to `application/json`.

Do not treat filenames as proof of content. For assets produced by a build pipeline, configure MIME types per artifact type and verify actual headers on responses passing through the CDN/proxy.

### 2.3. JavaScript MIME types

The recommended MIME type for JavaScript is:

```http
Content-Type: text/javascript; charset=utf-8
```

Several historical MIME types are also recognized by browsers as JavaScript MIME types, such as `application/javascript`, `application/ecmascript`, `text/ecmascript`, and legacy aliases. They exist due to web history; for new deployments, prefer `text/javascript` per the current standard.

Common essences in the JavaScript MIME type list include:

| MIME essence | Notes |
| --- | --- |
| `text/javascript` | Recommended for new deployments |
| `application/javascript` | Common alias, widely compatible |
| `application/ecmascript`, `text/ecmascript` | Historical aliases |
| `application/x-javascript`, `text/x-javascript` | Legacy aliases |
| `application/x-ecmascript`, `text/x-ecmascript` | Legacy aliases |
| `text/javascript1.0` through `text/javascript1.5` | Historical names |
| `text/jscript`, `text/livescript` | Historical names |

The complete list is defined in the MIME Sniffing Standard; the table above only lists common values. Compare the parsed MIME essence rather than inferring from extensions or substrings.

Never invent custom MIME types like `text/js`, `application/x-my-javascript`, or `text/javascriptx` expecting browsers to treat them as JavaScript MIME types. A string resembling the word JavaScript does not constitute a valid JavaScript MIME type.

### 2.4. Distinguishing JavaScript MIME from JSON

JSON is normally served with:

```http
Content-Type: application/json; charset=utf-8
```

JSON is data, not JavaScript source. When using `fetch()` to retrieve JSON, parse it with `response.json()` or `JSON.parse()` per the API contract. Do not change JSON's `Content-Type` to `text/javascript` to make responses "easier to run"; doing so expands the execution surface and can introduce JSON hijacking or script inclusion risks in legacy designs.

An API returning JSON should not be turned into a JSONP endpoint by wrapping data in an arbitrary callback. JSONP is a legacy cross-origin script execution pattern unsuitable for new APIs.

## 3. Classic scripts and module scripts

### 3.1. Classic scripts

A classic script is a traditional HTML script:

```html
<script src="/assets/app.js"></script>
<script type="text/javascript" src="/assets/legacy.js"></script>
```

When `type` is omitted or set to `type="text/javascript"` (or certain compatible aliases), the browser processes it as classic JavaScript. `async`, `defer`, loading order, and execution timing affect when the script runs, but do not turn its MIME type into another type.

For classic external scripts, browsers have a long history of MIME compatibility. Handling of non-JavaScript MIME responses can depend on the browser, request mode, and `nosniff`. Therefore, do not rely on MIME sniffing or browser permissiveness to make scripts work: the server must return an accurate JavaScript MIME type.

### 3.2. Module scripts

A module script is declared with:

```html
<script type="module" src="/assets/main.js"></script>
```

Module scripts enforce strict MIME type checking. The response must have a JavaScript MIME type; the browser does not apply the relaxed legacy rules of classic scripts to arbitrarily accept `text/plain` or `application/octet-stream`. If the MIME type is wrong, the module is rejected and an error typically appears in the Console.

Module scripts are deferred by default, run in strict mode, and have their own scope. `import`/`export` builds a dependency graph; every module dependency must also be fetched and pass MIME checks. An entry module with the right MIME type whose dependency returns the wrong MIME type will still cause the graph to fail loading.

### 3.3. Comparison table

| Property | Classic script | Module script |
| --- | --- | --- |
| Declaration | `<script src>` or `type="text/javascript"` | `type="module"` |
| MIME | Should return JavaScript MIME; varies in historical compatibility | Strict JavaScript MIME check |
| CORS | Cross-origin classic scripts default to no-CORS mode | Always uses CORS mode |
| Dependency import | No static module import syntax | Supports `import`/`export` and dependency graph |
| Scope | Usually shares global scope | Module scope |
| Strict mode | Depends on content | Always strict mode |
| Default timing | Parser-blocking unless `async`/`defer` | Deferred by default |

### 3.4. nosniff and strict MIME checking

Response header:

```http
X-Content-Type-Options: nosniff
```

This header instructs the browser not to MIME-sniff along certain processing paths and to block responses lacking an appropriate MIME type when the request destination is `script` or `stylesheet`. It prevents a `text/plain`/HTML response from being interpreted by the browser as script/style merely because the content looks like code.

`nosniff` does not fix a wrong `Content-Type`; it surfaces configuration bugs by having the browser block the resource. Fix the MIME type on the server. Furthermore, `nosniff` is not a JavaScript content filter and does not stop malicious scripts already served with a valid JavaScript MIME type.

## 4. MIME sniffing and how browsers interpret responses

### 4.1. What is MIME sniffing?

MIME sniffing is the process by which a browser infers the content type from response bytes and context when headers are missing, ambiguous, or in defined compatibility cases. It is a historical mechanism that kept the web working even when servers misconfigured MIME types.

Sniffing can create risk when the browser interprets content in a way the server did not intend. For example, an uploaded file the application considers `text/plain` might contain markup; if opened in a suitable execution context and sniffed by the browser as HTML, the content can run scripts. Actual behavior depends on the request destination, response headers, browser, and how the resource is navigated to or loaded.

### 4.2. Sniffing depends on request destination

Browsers do not treat every response with a single generic rule. A response loaded as a script, stylesheet, image, document, font, or download undergoes different algorithms and checks.

| Request destination | Example | What to check |
| --- | --- | --- |
| `script` | `<script src>`, module dependency | JavaScript MIME, `nosniff`, CORS if module/`crossorigin` |
| `style` | `<link rel="stylesheet">` | `text/css` and `nosniff` |
| `document` | top-level navigation, `<iframe>` | Document MIME, sniffing, `sandbox`, CSP |
| `image` | `<img src>` | Image MIME and image decoding |
| `fetch`/`XHR` | `fetch` API | Response MIME, app-invoked parser, CORS |
| `download` | file download link | `Content-Disposition`, `Content-Type`, and storage/opening context |

Do not assume that a single `nosniff` header prevents every form of MIME confusion across all destinations. Under Fetch, `nosniff`'s direct effect focuses on `script` and `style` request destinations. Document navigations and downloads require separate measures.

### 4.3. MIME essence and parameters

A MIME type is parsed into `type/subtype` and parameters. Parameters like `charset` do not turn an invalid media type into a valid JavaScript MIME type. For example:

- `text/javascript; charset=utf-8`: valid JavaScript MIME.
- `application/json; charset=utf-8`: JSON data.
- `text/plain; charset=utf-8`: plain text, not JavaScript MIME.
- `text/html; charset=utf-8`: HTML document, not JavaScript MIME.
- `application/octet-stream`: generic binary, not JavaScript MIME.

Do not validate the header by searching for a substring like `"javascript"` in the raw value. Parse the media type per standard, compare its essence against the recognized list of JavaScript MIME types, and handle missing/duplicate/malformed headers with a fail-closed policy.

### 4.4. nosniff is not a malware filter

If a response accurately declares `text/javascript` and contains malicious code, the browser can still execute it. `nosniff` does not analyze behavior, check content provenance, or verify the publisher.

Different protection layers address different issues:

- Accurate `Content-Type`: declares the representation type.
- `nosniff`: prevents certain MIME sniffing paths for scripts/styles.
- CSP: restricts allowed script sources and types.
- SRI: verifies script/style bytes match integrity metadata.
- CORS: controls cross-origin response read access and fetch conditions.
- Authorization: decides whether the user is permitted to retrieve the data.
- Output encoding/safe DOM: prevents inputs from becoming HTML/script inside the app.

### 4.5. Missing or overwritten headers

If the origin returns the right MIME type while a CDN, object storage, or reverse proxy overwrites the header, the browser only sees the final response. Therefore, test against production/staging URLs behind all intermediaries, not just against the localhost origin.

Duplicate or invalid headers can be merged, overwritten, or rejected differently by proxies. Emit a single clear `Content-Type` where the response is generated; avoid sending multiple `Content-Type` values and check gateway configs for header modifications.

## 5. Data blocks inside script tags

### 5.1. Non-JavaScript MIME types

A `<script>` tag can hold a data block instead of executable JavaScript. When the `type` attribute has a value that is neither a JavaScript MIME type nor a special script type like `module`, the browser treats the element according to HTML data-block behavior instead of executing its content as JavaScript.

Embedded JSON example:

```html
<script id="bootstrap-data" type="application/json">
{"theme":"light","pageSize":20}
</script>
```

JavaScript reads the text and parses it:

```javascript
const node = document.querySelector("#bootstrap-data");
const config = JSON.parse(node.textContent);
console.log(config.theme);
```

`type="application/json"` does not make JSON an executable script. However, the data still needs proper encoding when embedded into HTML.

### 5.2. Script element breakout risk

The HTML parser recognizes the closing `</script>` tag even when that sequence appears inside the text content of a script element. If untrusted data is serialized directly into a data block, a string containing the closing tag can terminate the element early and inject subsequent markup.

Unsafe example:

```html
<script type="application/json" id="data">
{"comment":"</script><img src=x onerror=alert(1)>"}
</script>
```

To embed JSON into HTML, serialize according to rules safe for HTML script data: escape `<` into the Unicode escape `\u003C` (and consider escaping `>`, `&`, and `U+2028`/`U+2029` depending on the serializer). Better yet, fetch JSON from an `application/json` endpoint and parse it with `fetch` if direct embedding is unnecessary.

Never use ad-hoc regexes to sanitize JSON. Use a serializer with an HTML-safe mode or escape characters that can alter HTML parser state.

### 5.3. Import maps and speculation rules

HTML uses special types to embed browser-control data:

```html
<script type="importmap">
{
  "imports": {
    "app/": "/assets/app/"
  }
}
</script>

<script type="speculationrules">
{
  "prefetch": [
    { "source": "list", "urls": ["/next-page"] }
  ]
}
</script>
```

These blocks are not ordinary JavaScript source. Import maps route module specifiers; speculation rules provide prefetch/prerender hints. They are still data that alters browser behavior, so never inject user-controlled content into them without validation and safe serialization.

When using import maps or script data blocks, do not set `type="text/javascript"` just to make the browser read the content. Use the accurate script/data block type per the HTML Standard and the right external file MIME if loaded from a URL.

### 5.4. Do not use JSONP for new APIs

JSONP loads responses via a classic script and executes a callback in the calling page. Because script inclusion works cross-origin and does not use the CORS response-read model like `fetch`, JSONP easily introduces execution surface and callback injection risks.

Use `fetch` with CORS when cross-origin API reading is genuinely required. Authenticate/authorize on the server; do not treat CORS as authentication. Never return private data as a JavaScript callback to any origin capable of embedding a script.

## 6. Cross-origin scripts, CORS, and SRI

### 6.1. Cross-origin classic scripts

Classic scripts from another origin can be embedded via `<script src>` without CORS response headers in standard no-CORS mode:

```html
<script src="https://cdn.example.test/library.js"></script>
```

This is a long-standing web capability for loading libraries from CDNs. However, the browser allowing download and execution does not grant the calling page permission to read the response body via `fetch` or access the DOM of the script-providing origin. Once executed, the script runs in the embedding page's environment, so if the CDN is compromised or script content is altered, the impact occurs in the application's origin.

Cross-origin classic scripts also receive limited error details unless CORS is enabled. The `crossorigin` attribute can request CORS mode so the browser receives detailed error information and supports SRI for cross-origin resources.

### 6.2. Module scripts always use CORS

Module script fetches use CORS mode, even when the module is same-origin. For cross-origin modules, the server must return an appropriate `Access-Control-Allow-Origin`:

```http
Access-Control-Allow-Origin: https://app.example.test
Content-Type: text/javascript; charset=utf-8
```

If the module server does not permit the calling origin, the browser blocks loading the module. Every cross-origin module dependency in the graph must also satisfy CORS. Configuring the entry module correctly while misconfiguring a dependency still breaks the module graph.

Do not use `Access-Control-Allow-Origin: *` with credentials. If credentials are required, the server must return the specific origin and `Access-Control-Allow-Credentials: true`; the request must also use the matching credentials mode.

### 6.3. crossorigin attribute

Example loading a cross-origin classic script in anonymous CORS mode:

```html
<script
  src="https://cdn.example.test/app-v4.js"
  crossorigin="anonymous">
</script>
```

Common values:

- `anonymous`: the CORS request sends no cross-origin credentials; same-origin credentials may still be sent under fetch rules.
- `use-credentials`: the request uses `include` credentials mode; the server must return a CORS response for the specific origin and allow credentials.

Do not add `crossorigin` arbitrarily without understanding its effect on cookies, CORS, and CDNs. For module scripts, CORS mode is the default; the `crossorigin` attribute adjusts credentials mode.

### 6.4. Subresource Integrity

SRI uses the `integrity` attribute so the browser verifies that resource bytes match the declared hash:

```html
<script
  src="https://cdn.example.test/library.min.js"
  integrity="sha384-BASE64_HASH_FROM_BUILD"
  crossorigin="anonymous">
</script>
```

If the bytes do not match, the browser refuses to execute the resource. The hash must be computed from the exact reviewed artifact and updated with each release. A placeholder hash will not work; the example above only illustrates the structure.

For cross-origin resources, SRI requires the CORS check to succeed; thus `crossorigin="anonymous"` and server permission for the application origin are typically needed. SRI protects against unexpected resource modification, though it cannot help if an attacker can modify both the file and the integrity hash in the HTML/build pipeline.

### 6.5. CORS is not execution permission or authorization

CORS is a browser mechanism controlling whether JavaScript can read cross-origin responses in CORS-enabled requests. It does not authenticate users, does not determine whether a script can execute when embedded via a no-CORS classic script, and does not stop requests from reaching the server.

For private APIs, always verify session/token authentication and authorization on the server. Do not rely on CORS to protect data if the endpoint still returns content to unauthorized requests. CORS allowlists must compare exact origins rather than using spoofable suffix matching.

## 7. Script MIME and pathways to XSS

### 7.1. User uploads served as JavaScript

If an application accepts file uploads and serves them from the application origin with a JavaScript MIME type, those files can be embedded as scripts and executed in the page's context. Checking file extensions or client-supplied `Content-Type` is insufficient.

Common mistakes:

- Trusting a `.js` filename or the MIME type sent by the uploading browser.
- Using extensions to assign `text/javascript` without verifying allowed asset types.
- Allowing users to upload HTML/JS files to the same origin as the logged-in application.
- Reflecting uploaded content inside the page without encoding.
- Exposing a public URL embeddable via `<script src>`.
- Allowing modification of assets trusted by SRI/CSP without updating release integrity.

### 7.2. Isolate origins for untrusted content

Serve user content from a separate origin/site that does not share session cookies with the main application. For example, the main app sits at `app.example.test` and user files at `user-content.example-cdn.test` or an organization-controlled independent domain.

The content domain should:

- Not receive the main app's session cookies; do not set broad `Domain` cookies.
- Not have a broad CORS allowlist to private APIs.
- Return accurate `Content-Type` or `application/octet-stream` for downloadable files.
- Use `Content-Disposition: attachment` when content should be downloaded rather than rendered.
- Use `X-Content-Type-Options: nosniff` for appropriate resources.
- Have a CSP `sandbox` or isolated viewer page if previewing is needed.
- Limit file types and size, scan for malware, and handle archives safely.

Isolating origins reduces the impact of executable content; links, redirects, previews, CORS, and how users open files still require control.

### 7.3. Content-Disposition and MIME

`Content-Disposition: attachment` tells the browser to handle the response as a downloaded file in appropriate cases:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
```

This is a common configuration for files not needing inline rendering. It is not an absolute guarantee that the file will never be opened by another application after download. Never serve untrusted files under the same origin as a sensitive application merely because `attachment` was added.

If the product needs previews, use a separate viewer origin, a strict sandboxed iframe, and enable only required capabilities. Treat HTML/SVG as potentially executable content; never embed them directly via `innerHTML` or a same-origin `iframe`.

### 7.4. Correct MIME can still cause XSS

An attacker does not need MIME sniffing if they can inject code into a file legitimately served as `text/javascript`. For instance, a script endpoint generating content from a query parameter and returning a JavaScript MIME type can be exploited even when `nosniff` is enabled.

Therefore, control both the content source and the response type. Never build JavaScript via string concatenation from user input; avoid `eval`/`new Function`; encode for the exact output context; use safe DOM APIs; restrict `script-src` with CSP; and apply Trusted Types to DOM sinks where appropriate.

### 7.5. JSON is not a script, yet can be embedded improperly

JSON APIs should return `application/json` and require appropriate authorization. Never turn JSON into a script by setting `text/javascript`. If JSON data is placed inside a script data block, serialize it safely for HTML so closing `</script>` strings cannot break out of the block.

Legacy systems used JSON arrays or JSONP to support cross-origin script inclusion. Never treat those techniques as security boundaries; use CORS `fetch`, CSRF defenses, and server-side authorization.

## 8. Server configuration and security headers

### 8.1. Return accurate MIME from the origin

Node.js can set explicit response headers:

```javascript
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const server = createServer(async (request, response) => {
  if (request.url === "/assets/app.js") {
    const body = await readFile("./public/app.js");
    response.writeHead(200, {
      "Content-Type": "text/javascript; charset=utf-8",
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": "public, max-age=31536000, immutable"
    });
    response.end(body);
    return;
  }

  response.writeHead(404);
  response.end("Not found");
});

server.listen(8080, "127.0.0.1");
```

This example assumes `app.js` is an immutable build asset with a suitable filename/version. If file contents can change at the same URL, do not set `immutable` with a long TTL; use versioned filenames or an appropriate freshness policy.

### 8.2. Nginx

Example configuration:

```nginx
http {
    include       mime.types;
    default_type  application/octet-stream;

    types {
        text/javascript  js mjs;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        add_header X-Content-Type-Options "nosniff" always;

        location /assets/ {
            try_files $uri =404;
            # A location-level add_header can stop inheriting server-level add_header directives.
            add_header X-Content-Type-Options "nosniff" always;
            add_header Cache-Control "public, max-age=31536000, immutable";
        }
    }
}
```

Inspect `mime.types` and configuration precedence in real deployments to avoid duplicate declarations or overrides by other `location`/`server` blocks. Ensure MIME mappings for `.js` and `.mjs` suit target browsers. Do not use `application/octet-stream` for all script files when browsers need a JavaScript MIME type.

### 8.3. Apache HTTP Server

Example MIME mapping configuration:

```apache
AddType text/javascript .js .mjs
Header always set X-Content-Type-Options "nosniff"
```

Enable `mod_headers` when using the `Header` directive and check `VirtualHost`/`Directory`/`.htaccess` for overriding rules. Verify the final response with `curl` or DevTools; file configuration alone does not prove actual headers.

### 8.4. CSP restricts script sources

CSP can restrict script sources and require nonces/hashes:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'
X-Content-Type-Options: nosniff
```

Nonces must be randomly generated per response, attached only to authorized scripts, and never reused across pages/sessions. For complex applications, consider `strict-dynamic` and hashes per threat model; avoid adding `unsafe-inline` or `unsafe-eval` just to make legacy code work without proper assessment.

CSP does not fix wrong MIME types and does not inspect file contents. A malicious script from a CSP-trusted source can still run; SRI, dependency pinning, and build pipeline security remain critical.

### 8.5. Trusted Types and DOM sinks

Trusted Types can require data to pass through a controlled policy before reaching dangerous DOM sinks such as `innerHTML`. Example CSP:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Trusted Types reduces several DOM XSS pathways, yet does not replace MIME validation, server-side output encoding, or CSP `script-src`. Never create a policy that passes through untrusted input unsanitized; a weak policy negates the protection.

### 8.6. CORP and resource isolation

`Cross-Origin-Resource-Policy` (CORP) lets servers declare which contexts may embed a resource in applicable no-CORS requests:

- `same-origin`: only same-origin contexts are allowed to use the resource per CORP.
- `same-site`: allows same-site usage per browser policy.
- `cross-origin`: allows cross-origin embedding.

For example, a private resource that should not be embedded outside its origin can return:

```http
Cross-Origin-Resource-Policy: same-origin
X-Content-Type-Options: nosniff
```

If an application needs to load classic scripts from a CDN in no-CORS mode, `CORP: same-origin` on the CDN can block the resource. Choose a policy fitting your architecture; module scripts and CORS resources have separate requirements. `COEP: require-corp` on a document further requires cross-origin resources to be loaded via CORS or permitted via CORP.

### 8.7. Script caching and deployment

Public versioned scripts can be cached long-term:

```http
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: public, max-age=31536000, immutable
```

Give filenames a content hash or release version. On deploy, HTML references the new asset; never overwrite content at an old immutable URL. If a CDN/proxy modifies `Content-Type`, check both cache HIT and MISS; purge when wrong metadata is cached.

## 9. Localhost lab: observing Script MIME in the browser

The lab runs two HTTP servers on loopback:

- Test page: `http://127.0.0.1:8080`
- Cross-origin scripts: `http://127.0.0.1:8081`

The two URLs have different origins. The second server allows CORS for the test page's origin so you can compare classic scripts and module scripts. The lab uses no Internet domains or real data.

### 9.1. Create script-mime-lab.mjs

```javascript
import { createServer } from "node:http";

function send(response, status, headers, body) {
  response.writeHead(status, headers);
  response.end(body);
}

const page = [
  "<!doctype html>",
  "<html lang='en'>",
  "<head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><title>Script MIME lab</title></head>",
  "<body>",
  "<h1>Script MIME lab</h1>",
  "<p>Open DevTools Console and compare which scripts execute.</p>",
  "<pre id='results'>Waiting for scripts...</pre>",
  "<script>",
  "window.labResults = [];",
  "window.record = (name, result) => {",
  "  window.labResults.push({ name, result });",
  "  document.querySelector('#results').textContent = JSON.stringify(window.labResults, null, 2);",
  "};",
  "</script>",
  "<script src='/good.js'></script>",
  "<script src='/wrong.js'></script>",
  "<script src='/wrong-nosniff.js'></script>",
  "<script src='/html-nosniff.js'></script>",
  "<script type='module' src='/module-good.js'></script>",
  "<script type='module' src='/module-wrong.js'></script>",
  "<script src='http://127.0.0.1:8081/classic-cors.js' crossorigin='anonymous'></script>",
  "<script src='http://127.0.0.1:8081/classic-no-cors.js'></script>",
  "<script type='module' src='http://127.0.0.1:8081/module-cors.js'></script>",
  "<script type='module' src='http://127.0.0.1:8081/module-no-cors.js'></script>",
  "<script id='json-data' type='application/json'>",
  '{"message":"This is data, not executable JavaScript","count":3}',
  "</script>",
  "<script>",
  "const data = JSON.parse(document.querySelector('#json-data').textContent);",
  "record('json-data-block', data.message);",
  "window.addEventListener('load', () => record('page-load', 'Inspect Console and Network for blocked resources'));",
  "</script>",
  "</body>",
  "</html>"
].join("\n");

const sameOriginRoutes = {
  "/good.js": {
    type: "text/javascript; charset=utf-8",
    nosniff: true,
    body: 'record("classic-good", "executed");'
  },
  "/wrong.js": {
    type: "text/plain; charset=utf-8",
    nosniff: false,
    body: 'record("classic-wrong-mime", "executed despite text/plain");'
  },
  "/wrong-nosniff.js": {
    type: "text/plain; charset=utf-8",
    nosniff: true,
    body: 'record("classic-wrong-nosniff", "should be blocked");'
  },
  "/html-nosniff.js": {
    type: "text/html; charset=utf-8",
    nosniff: true,
    body: '<script>record("html-response", "must not execute as script");</script>'
  },
  "/module-good.js": {
    type: "text/javascript; charset=utf-8",
    nosniff: true,
    body: 'record("module-good", "executed"); export const version = 1;'
  },
  "/module-wrong.js": {
    type: "text/plain; charset=utf-8",
    nosniff: false,
    body: 'record("module-wrong", "must be rejected by strict module MIME check");'
  }
};

const appServer = createServer((request, response) => {
  const url = new URL(request.url, "http://127.0.0.1:8080");

  if (request.method !== "GET") {
    send(response, 405, { "Content-Type": "text/plain; charset=utf-8" }, "Method not allowed");
    return;
  }

  if (url.pathname === "/") {
    send(response, 200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff"
    }, page);
    return;
  }

  if (url.pathname === "/data.json") {
    send(response, 200, {
      "Content-Type": "application/json; charset=utf-8",
      "X-Content-Type-Options": "nosniff"
    }, JSON.stringify({ message: "JSON data" }));
    return;
  }

  const route = sameOriginRoutes[url.pathname];
  if (route) {
    const headers = { "Content-Type": route.type };
    if (route.nosniff) headers["X-Content-Type-Options"] = "nosniff";
    send(response, 200, headers, route.body);
    return;
  }

  send(response, 404, { "Content-Type": "text/plain; charset=utf-8" }, "Not found");
});

const crossOriginRoutes = {
  "/classic-cors.js": 'record("classic-cross-cors", "executed");',
  "/classic-no-cors.js": 'record("classic-cross-no-cors", "executed in no-CORS mode");',
  "/module-cors.js": 'record("module-cross-cors", "executed"); export const cross = true;',
  "/module-no-cors.js": 'record("module-cross-no-cors", "must be blocked without ACAO");'
};

const crossServer = createServer((request, response) => {
  const url = new URL(request.url, "http://127.0.0.1:8081");
  const body = crossOriginRoutes[url.pathname];

  if (request.method !== "GET" || !body) {
    send(response, 404, { "Content-Type": "text/plain; charset=utf-8" }, "Not found");
    return;
  }

  const headers = {
    "Content-Type": "text/javascript; charset=utf-8",
    "X-Content-Type-Options": "nosniff"
  };

  if (url.pathname !== "/classic-no-cors.js" &&
      url.pathname !== "/module-no-cors.js") {
    headers["Access-Control-Allow-Origin"] = "http://127.0.0.1:8080";
  }

  send(response, 200, headers, body);
});

appServer.listen(8080, "127.0.0.1", () => {
  console.log("Test page: http://127.0.0.1:8080");
});

crossServer.listen(8081, "127.0.0.1", () => {
  console.log("Cross-origin scripts: http://127.0.0.1:8081");
});
```

### 9.2. Run the lab

In the directory containing the file:

```bash
node script-mime-lab.mjs
```

Open `http://127.0.0.1:8080` in a browser. Open DevTools → Console and Network. Reload the page after opening DevTools to observe all requests.

### 9.3. Results to observe

| Script | Content-Type | nosniff | CORS | Result to verify |
| --- | --- | --- | --- | --- |
| `good.js` | `text/javascript` | Yes | Same-origin | Classic script executes |
| `wrong.js` | `text/plain` | No | Same-origin | Observe whether browser rejects MIME |
| `wrong-nosniff.js` | `text/plain` | Yes | Same-origin | Blocked due to `nosniff` |
| `html-nosniff.js` | `text/html` | Yes | Same-origin | Does not execute as script |
| `module-good.js` | `text/javascript` | Yes | Same-origin | Module executes |
| `module-wrong.js` | `text/plain` | No | Same-origin | Module rejected by strict MIME check |
| `classic-cors.js` | `text/javascript` | Yes | ACAO for localhost | Classic script executes |
| `classic-no-cors.js` | `text/javascript` | Yes | No ACAO | Classic script can execute in no-CORS mode |
| `module-cors.js` | `text/javascript` | Yes | ACAO for localhost | Module executes |
| `module-no-cors.js` | `text/javascript` | Yes | No ACAO | Module blocked by CORS check |

Wrong-MIME classic scripts without `nosniff` have varying historical compatibility across browsers; record results for the tested browser/version. Never adopt permissive behavior as a production configuration. Module scripts always require a JavaScript MIME type and CORS for cross-origin module fetches.

### 9.4. Inspect the JSON data block

In Console, confirm the `json-data-block` result appears without any script executing from the JSON content. Open the `/data.json` endpoint directly or via `fetch` to see the `application/json` response `Content-Type`.

Try replacing the JSON in the page with data containing a closing `</script>` string; observe why HTML-safe JSON serialization is necessary. Never test executable payloads on external sites; the lab runs strictly on loopback.

### 9.5. Clean up the lab

Stop the Node processes with `Ctrl+C`. Close the tab and remove the lab file when no longer needed. The servers bind only to loopback; never expose ports 8080/8081 to a LAN or the Internet during testing.

## 10. Verifying MIME in pipelines and deployment environments

### 10.1. Inspect with curl

Use `HEAD` if the server supports the method properly, or `GET` to check response headers:

```bash
curl -I https://app.example.test/assets/app.js
curl -sS -D - -o /dev/null https://app.example.test/assets/app.js
```

Verify at a minimum:

- Status code is correct, not redirected to a login/HTML page.
- `Content-Type` is a JavaScript MIME type, typically `text/javascript; charset=utf-8`.
- `X-Content-Type-Options` is `nosniff`.
- `Cache-Control` matches versioned assets or dynamic responses.
- CORS headers are accurate if cross-origin modules/SRI require them.
- CORP does not accidentally block intended embedding.
- `Content-Length`/`Content-Encoding` match the response body.

`HEAD` and `GET` may pass through different middleware or cache rules. When investigating bugs, check the browser's actual `GET`, the redirect chain, and the final response.

### 10.2. Inspect responses via CDNs and reverse proxies

Compare direct responses from the origin with public responses through the CDN/proxy. If the origin returns `text/javascript` while the edge returns `application/octet-stream`, the fault lies in intermediary mappings/metadata or transformations. If HIT responses differ from MISS, check cache metadata and purge after fixing.

For module graphs, inspect every dependency URL. A module may load successfully while an internal import returns an HTML 404/login page or wrong MIME type. DevTools Network will show the failing URL and response `Content-Type`.

### 10.3. Build artifacts and filenames

Use an asset pipeline to generate `.js`/`.mjs` files from source and output them into a static directory. Never allow arbitrary uploads into the same `/assets/` namespace. Use hashed filenames for long-term caching; ensure MIME mappings exist for both `.js` and `.mjs` after build/deploy.

If the server maps `.js` while forgetting `.mjs`, modules may return `application/octet-stream`. Verify object storage/CDN MIME maps and test on the actual deployment target.

### 10.4. Distinguishing MIME errors from other JavaScript errors

Console can report various error categories:

| Indicator | Possible cause |
| --- | --- |
| `Refused to execute script because MIME type is not executable` | Wrong `Content-Type` or blocked by `nosniff`/strict check |
| `Failed to load module script` | Wrong MIME, CORS failure, network/404, or redirect |
| `CORS policy blocked` | Missing/mismatched ACAO/credentials |
| `Integrity check failed` | SRI hash does not match resource bytes |
| `Refused to load script due to CSP` | `script-src`/nonce/hash does not allow it |
| `SyntaxError` | Response loaded but source syntax is invalid |
| `404` returning HTML | Wrong URL or auth redirect; browser received a document instead of script |

Never fix MIME errors by relaxing CSP or disabling `nosniff`. Identify which layer rejected the resource and fix the header/route at the right place.

## 11. Script MIME test matrix

Run against browsers/versions in your support matrix. For each test, record the URL, request destination, status, `Content-Type`, `nosniff`, CORS, CSP/SRI if present, and execution outcome. Never store tokens or private responses in test reports.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| SM-01 | Classic script with `text/javascript` | Executes successfully |
| SM-02 | Classic script with `application/javascript` | Compatible by browser; still prefer `text/javascript` |
| SM-03 | Classic script `text/plain` and `nosniff` | Browser blocks execution |
| SM-04 | Classic script `text/plain` without `nosniff` | Record per-browser behavior; do not rely on permissive behavior |
| SM-05 | Classic script `application/octet-stream` and `nosniff` | Browser blocks as script |
| SM-06 | Classic script returning `text/html` and `nosniff` | Browser blocks as script |
| SM-07 | Module script `text/javascript` | Executes successfully |
| SM-08 | Module script `text/plain` | Strict MIME check rejects |
| SM-09 | Module dependency with wrong MIME | Module graph fails |
| SM-10 | Cross-origin module with valid ACAO | Loads successfully if other checks pass |
| SM-11 | Cross-origin module missing ACAO | Blocked by CORS check |
| SM-12 | Cross-origin classic no-CORS | Can load/execute; does not imply response read permission |
| SM-13 | Cross-origin classic with `crossorigin=anonymous` | CORS response must be valid |
| SM-14 | Matching SRI hash | Resource accepted |
| SM-15 | Mismatched SRI hash | Browser refuses execution |
| SM-16 | Cross-origin SRI missing CORS | Integrity fetch fails |
| SM-17 | Script blocked by CSP `script-src` | Browser does not execute |
| SM-18 | Script nonce matching response | Only scripts with valid nonces allowed by policy |
| SM-19 | JSON data block `application/json` | Does not execute as JavaScript |
| SM-20 | JSON data block containing unescaped closing script | Test confirms serializer prevents parser breakout |
| SM-21 | Import map with proper `type` | Browser parses map per HTML rules |
| SM-22 | Missing `Content-Type` response header | Behavior recorded; server fixed to declare explicitly |
| SM-23 | `Content-Type` with `charset=utf-8` parameter | Essence is still recognized properly |
| SM-24 | Custom MIME type containing `javascript` substring | Not treated as a valid JavaScript MIME type |
| SM-25 | `.mjs` file via CDN | Response has valid JavaScript MIME |
| SM-26 | User-uploaded HTML/SVG on app origin | Not served inline on the trusted origin |
| SM-27 | User upload with forged `Content-Type` | Server uses its own content policy, ignoring client headers |
| SM-28 | Downloadable file with `attachment`/`octet-stream`/`nosniff` | Browser follows download policy |
| SM-29 | 404/login redirect for script URL | Pipeline detects HTML/redirect instead of JS |
| SM-30 | CDN cache HIT and MISS | Both responses preserve valid MIME/security headers |

### 11.1. Regression testing when changing MIME mappings

When changing web servers, CDNs, object storage, or build pipelines, re-run at least classic scripts, module scripts, module dependencies, cross-origin modules, SRI, and file uploads. Verify in both staging and production canary if your release workflow permits.

## 12. Inspecting with DevTools

### 12.1. Network panel

1. Open DevTools → Network.
2. Enable **Preserve log** and **Disable cache** while testing.
3. Reload the page to re-fetch scripts.
4. Filter by JS or enter the script URL.
5. Select the request and inspect Request Headers, Response Headers, status, initiator, and timing.
6. Confirm `Content-Type`, `X-Content-Type-Options`, `Access-Control-Allow-Origin`, `Cross-Origin-Resource-Policy`, and `Cache-Control`.
7. Open **Response** to inspect the actual body; watch for HTML login/404 responses mistakenly returned under `.js` URLs.
8. Inspect every module dependency, not just the entry module.

### 12.2. Console

Console helps distinguish MIME, CORS, CSP, SRI, network, and syntax errors. Read the full URL of the rejected resource; the same generic message may originate from different responses. If a script is blocked, check Network for response status and headers.

### 12.3. Inspecting responses directly

You can use Console to fetch a same-origin script URL and inspect headers:

```javascript
const response = await fetch("/assets/app.js", { cache: "no-store" });
console.log({
  status: response.status,
  contentType: response.headers.get("content-type"),
  nosniff: response.headers.get("x-content-type-options")
});
```

Fetch can only read responses if same-origin or permitted by CORS. This request does not replace testing the `script` request destination: browsers can apply different MIME checks when loading resources via `<script>` elements or module loaders.

### 12.4. Checking server responses with curl

If DevTools shows a cached response, use a cache-buster query string only in staging or purge the URL per runbook to compare. Do not append arbitrary query strings in production if they alter routing or cache keys. Check redirects with `curl` both following and not following redirects to see what the server returns at each hop.

## 13. Common misconceptions

**“If a file ends in `.js`, the browser will run it.”** False. Browsers evaluate the response, request destination, script kind, and MIME policy; extensions do not override `Content-Type`.

**“`Content-Type: application/json` can be used for JavaScript because JSON is a subset of JavaScript.”** False. JSON is a data representation; APIs should return `application/json` and be parsed as data.

**“`nosniff` stops all malicious content from running.”** False. Malicious scripts with a valid JavaScript MIME type can still run if other policies allow them.

**“Module scripts and classic scripts have the same MIME behavior.”** False. Module scripts enforce strict MIME checking and CORS mode; classic scripts have a different compatibility history.

**“CORS blocks all cross-origin script execution.”** False. Classic scripts can be embedded cross-origin in no-CORS mode; CORS primarily governs response access and module fetches.

**“If a script loads from a CDN, the CDN's origin is trusted.”** False. Scripts execute in the embedding page's context; a CDN compromise or supply-chain attack impacts the application.

**“SRI replaces CSP.”** False. SRI verifies the bytes of specific resources; CSP restricts allowed sources and script execution policies. Both mechanisms complement each other.

**“`Content-Disposition: attachment` is enough to isolate uploads.”** False. Files can still be opened by applications outside the browser; separate origins, accurate MIME, `nosniff`, and preview/download policies are needed.

**“`nosniff` prevents MIME confusion for documents and downloads.”** False. `nosniff`'s direct effect targets `script`/`style` requests; documents and downloads require separate measures.

**“JSON inside `<script type="application/json">` carries no risk.”** False. The HTML parser still recognizes closing `</script>` tags; serialize data safely to prevent breaking out of the data block.

**“Right MIME means safe content.”** False. `Content-Type` classifies representations; it does not verify contents or publishers.

## 14. Script MIME deployment checklist

Before releasing, verify:

1. **JavaScript MIME:** script responses use `text/javascript; charset=utf-8`.
2. **MIME map:** `.js` and `.mjs` are mapped properly at origin, proxy, CDN, and object storage.
3. **nosniff:** return `X-Content-Type-Options: nosniff` on appropriate responses.
4. **Module graph:** the entry and all module dependencies have valid MIME types.
5. **CORS:** cross-origin modules are allowlisted; credentials are enabled only when genuinely needed.
6. **Classic scripts:** no-CORS behavior is understood and MIME sniffing is never relied upon.
7. **SRI:** pin hashes for critical CDN scripts and update them with releases.
8. **CSP:** `script-src` uses nonces/hashes/source allowlists; never relax `unsafe-inline`/`unsafe-eval` arbitrarily.
9. **Trusted Types:** protect appropriate DOM sinks and never create passthrough policies for untrusted inputs.
10. **JSON:** APIs return `application/json`; never use JSONP for new APIs.
11. **Data blocks:** serialize JSON safely for HTML, escaping closing `</script>` breakouts.
12. **Uploads:** never trust client-sent extensions/MIME; isolate user content from the app origin.
13. **Downloads:** use `Content-Disposition: attachment` and appropriate download MIME types.
14. **Previews:** untrusted HTML/SVG runs in a separate origin or strict sandbox.
15. **CORS authorization:** servers authenticate users and check permissions; never treat CORS as auth.
16. **CORP/COEP:** select policies compatible with the resource embedding architecture.
17. **Headers:** prevent CDNs/proxies from unexpectedly overwriting `Content-Type` or security headers.
18. **Cache:** immutable assets have hashed filenames; MIME/security headers stay consistent across HIT/MISS.
19. **Monitoring:** log MIME mismatches, module load failures, and CSP/SRI reports without storing sensitive data.
20. **Testing:** run the matrix on target browsers/versions, including uploads and cross-origin cases.
21. **Release:** inspect build artifacts and post-deploy responses, not just config files.
22. **Incident response:** ability to roll back assets, purge caches, revoke publishers/dependencies, and investigate loaded scripts.

## 15. Self-check questions and key takeaways

**Q1.** What is the recommended MIME type for JavaScript?  
**Answer:** `text/javascript; charset=utf-8`.

**Q2.** Does `Content-Type` determine whether content is safe?  
**Answer:** No. It declares the representation type; it does not verify the publisher or source code.

**Q3.** What does `nosniff` do for scripts/styles?  
**Answer:** Prevents certain MIME sniffing paths and blocks responses whose MIME does not match `script`/`style` request destinations.

**Q4.** Do module scripts have strict MIME checking?  
**Answer:** Yes. Responses must have a JavaScript MIME type.

**Q5.** What do cross-origin module scripts require?  
**Answer:** A valid CORS response for the calling origin; every cross-origin dependency must also satisfy this.

**Q6.** Do cross-origin classic scripts require ACAO by default?  
**Answer:** Not in standard no-CORS mode; however, response access, `crossorigin` mode, and SRI have separate CORS requirements.

**Q7.** What does SRI verify?  
**Answer:** That downloaded bytes match the declared integrity hash.

**Q8.** Should JSON be returned as `text/javascript`?  
**Answer:** No. JSON should return `application/json` and be parsed as data.

**Q9.** Why does JSON inside a script data block still require escaping?  
**Answer:** The HTML parser still recognizes closing `</script>` and can terminate the element prematurely.

**Q10.** Does `nosniff` prevent XSS if a malicious script returns `text/javascript`?  
**Answer:** No. Valid MIME scripts can still execute; injection defenses, CSP, Trusted Types, and script source controls are needed.

**Q11.** Why do user uploads need a separate origin?  
**Answer:** So untrusted content does not execute under the main application's security principal/session.

**Q12.** Does `Content-Disposition: attachment` replace origin isolation?  
**Answer:** No. It assists download behavior but is not a complete security boundary.

**Q13.** How does `CORP: same-origin` affect CDN scripts?  
**Answer:** It can block resources embedded cross-origin in no-CORS mode; policies must align with the architecture.

**Q14.** Why inspect module dependencies?  
**Answer:** Each module is fetched independently, and one dependency with wrong MIME/CORS can break the entire module graph.

**Q15.** When Console reports a MIME mismatch, where should you fix it?  
**Answer:** Inspect the final response and fix the mapping/header at the origin, proxy, CDN, or object storage; never disable `nosniff` to hide the error.

Script MIME is part of the contract between the server and the browser. The server must accurately declare the representation, the browser validates based on script kind and request destination, and the application must protect content before it becomes executable code. `text/javascript` and `nosniff` are the required baseline; module scripts additionally require strict MIME and CORS when cross-origin.

Correct MIME does not make code safe. Combine CSP, SRI, Trusted Types, output encoding, authorization, and origin isolation for user content. Verify actual responses behind CDNs/proxies and across all dependencies in module graphs.

**The browser should only execute a resource when its content type, loading origin, and actual content all comply with the application's policy.**

### References

- [WHATWG — MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/).
- [WHATWG — HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element).
- [WHATWG — Fetch Standard](https://fetch.spec.whatwg.org/).
- [IETF RFC 9239 — Updates to ECMAScript Media Types](https://www.rfc-editor.org/rfc/rfc9239.html).
- [MDN — MIME types](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/MIME_types).
- [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Content-Type-Options).
- [MDN — JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules).
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity).
- [MDN — Cross-Origin Resource Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cross-Origin-Resource-Policy).
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
- [OWASP — Unrestricted File Upload](https://owasp.org/www-community/vulnerabilities/Unrestricted_File_Upload).
