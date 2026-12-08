# Percent encoding in URLs

> **Chapter:** URLs and Encoding  
> **Topic:** Percent encoding  
> **Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyze security boundaries between browsers, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how percent encoding represents octets in URLs and why Unicode is typically encoded via UTF-8.
2. Distinguish reserved delimiter characters from data placed inside a URL component.
3. Choose appropriately between `encodeURI`, `encodeURIComponent`, `URL`, and `URLSearchParams` in JavaScript.
4. Distinguish the `%20` space from the `+` convention of `application/x-www-form-urlencoded`.
5. Identify multiple-decoding bugs, incorrect decoding order, and canonicalization risks such as path traversal, parameter confusion, and XSS.
6. Verify raw values on HTTP requests and parsed/decoded values using a local Node.js server.

## 1. What is percent encoding?

**Percent encoding** is a way of representing an octet in a URI/URL using three ASCII characters:

`%HH`

Where `%` is the prefix, and `HH` are two hexadecimal digits representing an octet value from `00` to `FF`. For example:

| Data character | Percent-encoded representation | Meaning |
|---|---|---|
| Space | `%20` | Octet `0x20` |
| `%` sign | `%25` | Octet `0x25` |
| `&` sign | `%26` | Octet `0x26` |
| `/` sign | `%2F` | Octet `0x2F` |
| Letter `é` in UTF-8 | `%C3%A9` | Two octets `C3 A9` |

Percent encoding allows representing data containing characters incompatible with URL syntax or characters with special meaning inside a URL component. It is **not secret encoding, not encryption, and not sanitization**. Anyone can decode a percent-encoded string.

### 1.1. Encoding Unicode via UTF-8

When placing Unicode text into a URL, the standard process is:

1. Encode the Unicode string into bytes using UTF-8.
2. For each byte that needs escaping, write `%` followed by two hex digits.

Example with `Đăng nhập`:

```text
Text:                Đăng nhập
UTF-8 bytes:         C4 90  C4 83 6E 67 20 6E 68 E1 BA AD 70
Percent-encoded:     %C4%90%C4%83ng%20nh%E1%BA%ADp
```

A single Unicode character can be represented by multiple UTF-8 bytes, so each Unicode character does not correspond to exactly one `%HH`. When decoding, the bytes must form a valid sequence under the specified encoding; for modern web URLs, UTF-8 is the standard choice.

## 2. URLs have structure: encode the right component

A URL typically has the form:

```text
https://user:pass@shop.example.test:8443/products/item?id=10&lang=vi#reviews
└─┬─┘   └──────┬──────┘ └────────┬────────┘ └─┬─┘ └────────┬────────┘ └──┬──┘
scheme       authority         host/port    path          query       fragment
```

Components have their own syntax and delimiters:

| Component | Example | Characters with structural meaning |
|---|---|---|
| Scheme | `https:` | `:` |
| Authority | `user@host:port` | `@`, `:` |
| Path | `/products/item` | `/` separates segments |
| Query | `id=10&lang=vi` | `?` starts query, `&` separates pairs, `=` separates name/value |
| Fragment | `#reviews` | `#` starts fragment |

Characters like `/`, `?`, `#`, `&` can be **delimiters**. If they are part of a value's data, they must be encoded within the proper component. For example, a search value `red & blue` must not be concatenated directly into a query in a way that turns `&` into a parameter separator.

### 2.1. Reserved and unreserved characters

RFC 3986 divides certain characters into groups:

- **Unreserved:** ASCII letters, digits, `-`, `.`, `_`, `~`. These characters can appear directly in many components.
- **Gen-delimiters:** `: / ? # [ ] @`.
- **Sub-delimiters:** `! $ & ' ( ) * + , ; =`.

Reserved characters can carry structural meaning depending on the component. Encoding a reserved character turns a delimiter into data; decoding too early can turn data into a delimiter. Therefore, **never encode or decode an entire URL with a single blanket operation**.

For example, `/` in a path usually separates segments:

```text
Path:        /files/a/b
Two segments: "a" and "b"

Path:        /files/a%2Fb
One represented segment: "a/b"
```

However, some proxies, web servers, or frameworks decode `%2F` before routing, turning it into `/`. This behavior depends on the deployment stack. Do not rely on `%2F` as a trusted security boundary if URL-processing layers are inconsistent.

### 2.2. Percent encoding does not change the origin

The origin of an HTTP(S) URL is determined by **scheme, host, and port**. Changing percent encoding in the path, query, or fragment does not change the origin:

- `https://app.example.test/a%2Fb`
- `https://app.example.test/a/b`
- `https://app.example.test/search?q=%26`

The URLs above share the same scheme/host/port and therefore have the same origin, even if the path/query is parsed or interpreted differently. When analyzing SOP/CORS, **percent encoding is not a way to cross origin boundaries**.

Fragments are handled on the client side by the browser and are **not sent in the HTTP request target**. For example, `https://example.test/page#section` sends a request for `/page`, without sending `#section` to the server.

## 3. Component-level encoding in JavaScript

### 3.1. `encodeURI()`: encoding an already-structured URI

`encodeURI()` is used when you already have a complete URI and want to escape unsuitable characters while keeping meaningful URI delimiters such as `:`, `/`, `?`, `&`, `=`, and `#`.

```js
const uri = 'https://example.test/search?q=red blue&sort=recent';
console.log(encodeURI(uri));
// https://example.test/search?q=red%20blue&sort=recent
```

Do not use `encodeURI()` on a query value before attaching it to a URL. If the value contains `&` or `#`, they remain as delimiters and can alter the URL structure.

### 3.2. `encodeURIComponent()`: encoding a component value

`encodeURIComponent()` is more appropriate when encoding a query value, a path segment, or data placed inside an individual component:

```js
const searchTerm = 'red & blue / Đà Nẵng';
const encoded = encodeURIComponent(searchTerm);

console.log(encoded);
// red%20%26%20blue%20%2F%20%C4%90%C3%A0%20N%E1%BA%B5ng
```

This function encodes characters that can act as delimiters such as `&`, `/`, `?`, `#`, and `=`. However, it leaves some characters such as `!`, `'`, `(`, `)`, `*` unencoded; if a protocol requires strict RFC 3986 escaping, you can normalize further:

```js
function encodeRFC3986Component(value) {
  return encodeURIComponent(value).replace(/[!'()*]/g, (char) => {
    return '%' + char.charCodeAt(0).toString(16).toUpperCase();
  });
}
```

Do not write a custom percent encoder by replacing a few common characters. Unicode, UTF-8 bytes, `%` signs, and reserved characters make homemade functions incompatible with standard parsers.

### 3.3. Quick comparison

| Function | Suitable input | Behavior |
|---|---|---|
| `encodeURI(uri)` | An already-structured URI | Preserves URI delimiters |
| `encodeURIComponent(value)` | An individual component/value | Encodes many delimiters as well |
| `decodeURI(uri)` | An encoded URI | Decodes some escapes, preserves escapes of reserved characters |
| `decodeURIComponent(value)` | An encoded component | Decodes percent escapes within the component |

Dangerous example:

```js
const value = 'admin&role=owner';

// Wrong: encodeURI keeps &, creating an extra query parameter.
const bad = 'https://app.example.test/search?q=' + encodeURI(value);

// Better: encode the individual value so & becomes data.
const good = 'https://app.example.test/search?q=' +
  encodeURIComponent(value);
```

The desired result is a single parameter `q` with value `admin&role=owner`, not two parameters `q=admin` and `role=owner`.

## 4. Use URL and URLSearchParams instead of string concatenation

For web applications, the `URL` and `URLSearchParams` APIs construct URLs structurally:

```js
const url = new URL('/search', 'https://app.example.test');
url.searchParams.set('q', 'red & blue / Đà Nẵng');
url.searchParams.set('page', '2');

console.log(url.href);
console.log(url.searchParams.get('q'));
console.log(url.origin);
```

`URLSearchParams` handles encoding/decoding of query names and values according to form-URL-encoded conventions. Use `.set()` to assign a value, `.append()` when repeated parameters are truly needed, `.get()` to retrieve the first value, and `.getAll()` to retrieve all values with the same name.

For paths, encode each **segment**, not the entire URL:

```js
const fileId = 'report 2026/phase 1';
const url = new URL('/files/' + encodeURIComponent(fileId),
  'https://files.example.test');

console.log(url.pathname);
// /files/report%202026%2Fphase%201
```

In this example, `/` in `fileId` is represented as segment data. However, before using this pattern in a real system, verify that the reverse proxy and framework preserve `%2F` up to the routing layer. If they automatically decode it, design routes and validation so they do not depend on inconsistent behavior.

### 4.1. Space `%20` and plus sign `+`

A common misconception is that `+` always means a space in every URL. In reality:

- In standard URIs, spaces are usually percent-encoded as `%20`.
- In `application/x-www-form-urlencoded` format (used by HTML forms and `URLSearchParams`), spaces are serialized as `+`.
- A literal plus sign in form data must be encoded as `%2B`.

Example:

```js
const params = new URLSearchParams();
params.set('q', 'C++ tutorial');

console.log(params.toString());
// q=C%2B%2B+tutorial

const parsed = new URLSearchParams('q=C%2B%2B+tutorial');
console.log(parsed.get('q'));
// C++ tutorial
```

`decodeURIComponent('C++')` returns `C++`; it does not turn plus signs into spaces. Conversely, `new URLSearchParams('q=C++').get('q')` returns `C  ` because the form-URL-encoded parser interprets `+` as a space. Choose the parser matching the data format.

### 4.2. Queries with repeated parameters

A URL can contain multiple parameters with the same name:

```text
/search?role=user&role=admin
```

Frameworks may choose the first value, the last value, a list, or reject it. If the proxy, middleware, and application apply different rules, **HTTP parameter pollution** or validation bypasses can occur. For parameters affecting permissions, identity, or routing, explicitly enforce a single value and reject unexpected duplicates.

## 5. Decode properly and the exact number of times

### 5.1. Decoding converts representation back to data

```js
const encoded = '%C4%90%C4%83ng%20nh%E1%BA%ADp';
console.log(decodeURIComponent(encoded));
// Đăng nhập
```

Decoding does not mean the string is safe to use in HTML, SQL, shell, filesystem paths, or JavaScript. It merely converts percent escapes back into the corresponding characters/bytes.

### 5.2. Do not decode multiple times

Consider a value encoded twice:

```text
Initial value:            ../private
Encoded once:             ..%2Fprivate
Encoded twice:            ..%252Fprivate
Decoded once:             ..%2Fprivate
Decoded twice:            ../private
```

If a gateway decodes once and the backend decodes again, `%2F` can turn into `/` at a downstream layer. Attackers can exploit differences between filtering layers and consuming layers to alter path or parameter boundaries.

**Rule:** parse according to one explicit convention, decode once at the layer that owns that component, and use the exact same canonical representation for validation, authorization, and data operations. Do not decode "just to be safe" in every middleware.

### 5.3. Handling malformed data

A valid percent escape must have exactly two hex digits after `%`. Strings like `%`, `%2`, `%GG` are invalid. `decodeURIComponent()` can throw a `URIError` if an escape is invalid or UTF-8 bytes do not form a valid string:

```js
try {
  const value = decodeURIComponent('%E0%A4%A');
  console.log(value);
} catch (error) {
  if (error instanceof URIError) {
    console.error('Invalid percent encoding');
  }
}
```

Do not ignore errors and fall back to using the original string in another branch. Reject requests with malformed encoding under a consistent policy and log safely without inserting untrusted data in a way that causes log injection.

Note that not all URL parsers throw errors for every invalid input. WHATWG-compliant APIs such as `URL`/`URLSearchParams` handle certain invalid percent escapes or invalid UTF-8 sequences tolerantly, whereas `decodeURIComponent()` throws in the corresponding cases. If an application requires a **reject malformed input** policy, it must explicitly define the layer inspecting the raw request target, apply the same parse/decode rules at every layer, and avoid placing a tolerant parser ahead of a strict parser or vice versa.

## 6. Canonicalization and security risks

**Canonicalization** is the process of converting different representations of the same data into a single canonical form for consistent comparison, validation, and usage. A URL can contain multiple representations:

- `%2f` and `%2F` represent the same octet; hex letters are case-insensitive.
- Some unreserved characters may appear literally or percent-encoded, e.g., `~` and `%7E`.
- Delimiters may appear literally or encoded, e.g., `/` and `%2F`, though the two forms are not always treated identically by every layer.
- Unicode data can have multiple Unicode normalization forms (e.g., precomposed characters and combining sequences); percent encoding itself does not dictate Unicode normalization policy.

When system components canonicalize differently, one layer may inspect one string while a subsequent layer uses a different string.

### 6.1. Path traversal via encoded separators

Suppose an application accepts a filename from the URL:

```text
/download?file=report.pdf
```

The backend concatenates the filename onto a data directory without checking the final path. An attacker might try variants containing encoded dots or separators:

```text
%2e%2e%2f
%2e%2e%5c
%252e%252e%252f
```

These strings can become `../` or an equivalent variant if one or more layers decode them. Defenses:

1. Prefer **identifiers/allowlists** instead of accepting arbitrary paths from clients.
2. Parse and decode under a single convention; reject malformed or unsupported encodings.
3. Normalize paths on the backend and confirm the final path remains inside the permitted root directory. When working with filesystems, inspect the canonical/real path and handle symlinks per OS requirements.
4. Do not rely on string checks like `includes('..')` or blocking only `../`; separators, encodings, and operating systems have many variants.
5. Align decode/routing behavior across CDN, reverse proxy, web server, framework, and application.

Node.js example illustrating application-level target directory checking:

```js
const path = require('node:path');

function resolveInside(rootDirectory, requestedName) {
  const root = path.resolve(rootDirectory);
  const candidate = path.resolve(root, requestedName);
  const relative = path.relative(root, candidate);

  if (
    relative === '..' ||
    relative.startsWith('..' + path.sep) ||
    path.isAbsolute(relative)
  ) {
    throw new Error('Path is outside the allowed directory');
  }
  return candidate;
}
```

This is one path-checking layer after the value has been parsed/decoded per application convention. In environments with symlinks or where files can be modified concurrently, additional filesystem operation controls are needed; do not treat this short snippet as a complete substitute for secure storage design.

### 6.2. Query parameter confusion

If an application concatenates an unencoded value into a query:

```js
const role = 'user&admin=true';
const url = '/profile?role=' + role;
```

The URL becomes `/profile?role=user&admin=true`, creating an extra `admin` parameter. Use `URLSearchParams.set()` so the value is component-encoded:

```js
const url = new URL('/profile', 'https://app.example.test');
url.searchParams.set('role', 'user&admin=true');
```

The server receives a single `role` parameter containing `&` as data. However, the backend must still authenticate and authorize; never use client-supplied query parameters as proof of admin privileges.

### 6.3. Percent encoding does not prevent XSS

A value like `<img src=x onerror=alert(1)>` can be percent-encoded when transmitted in a query. When the application reads the parameter, decodes it, and inserts the string into `innerHTML`, the XSS risk still arises. Percent encoding only protects URL transport syntax; it does not make data trustworthy.

If displaying content as text, use:

```js
const params = new URLSearchParams(location.search);
const message = params.get('message') || '';
document.querySelector('#message').textContent = message;
```

If HTML must be allowed, use an appropriate sanitizer and allowlist, and deploy CSP and Trusted Types where suitable. Never insert URLs or query values directly into HTML, JavaScript, CSS, or sensitive attributes without handling them according to the **exact output context**.

### 6.4. Dangerous schemes in URLs

Percent encoding does not turn a dangerous URL into a safe one. Before using untrusted data as a link target or navigation destination, parse the URL and check the scheme and target:

```js
function safeExternalUrl(input) {
  const url = new URL(input, location.origin);
  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('Scheme not allowed');
  }
  return url.href;
}
```

In real applications, also allowlist hostnames if links are only allowed to certain domains. Do not rely on prefix string checks like `startsWith('https://trusted.example')`, because a URL can contain userinfo or a confusing hostname.

## 7. Safe practical rules

| Scenario | Recommended approach |
|---|---|
| Building query strings | Use `URL` and `URLSearchParams` |
| Placing data into a query value | Use `URLSearchParams.set()` or `encodeURIComponent()` |
| Placing data into a path segment | Encode segment individually; verify stack preserves segment boundaries |
| Encoding a structured URI | Use `encodeURI()` when appropriate; do not use for individual values |
| Parsing queries | Use a parser matching the format; explicitly define duplicate parameter handling |
| Decoding | Decode once, at the right layer, and on the right component |
| Encountering malformed percent escapes | Reject under a consistent policy |
| Checking files/paths | Use identifier allowlists, canonical paths, and root containment checks |
| Rendering URL data | Use `textContent` or context-appropriate sanitizer |
| Using URLs as navigation targets | Parse with `URL`, restrict scheme and hostname |

Things to remember:

- `%2F` is not always equivalent to `/` across all layers.
- `+` is not a space in every URL context; it is a space in form-URL-encoded data.
- `decodeURIComponent()` does not replace `+` with a space.
- Percent encoding does not encrypt secrets, does not validate data, and does not prevent XSS.
- Same origin is still defined by scheme/host/port; changing path/query encoding does not change the origin.
- Do not let proxies, frameworks, and applications decode the same value using different rules.

## 8. Hands-on: observing raw URLs and parsed values

This lab uses Node.js with no external libraries. The goal is to input a string containing spaces, `&`, `+`, `/`, and Vietnamese characters, and observe:

1. The browser serializing the query value via `URLSearchParams`.
2. The HTTP server receiving the request target in percent-encoded form.
3. The `URL` parser returning the decoded query value.

### Step 1 — Create `percent-encoding-lab.cjs`

```js
const http = require('node:http');

const page = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Percent encoding lab</title>
</head>
<body>
  <h1>Percent encoding</h1>
  <label for="value">Query value:</label>
  <input id="value" value="A&B + C/Đà Nẵng" size="40">
  <button id="send">Send to server</button>
  <pre id="output"></pre>
  <script>
    document.querySelector('#send').addEventListener('click', async () => {
      const value = document.querySelector('#value').value;
      const url = new URL('/echo', location.origin);
      url.searchParams.set('q', value);

      const output = document.querySelector('#output');
      output.textContent = 'Request URL: ' + url.href + '\nSending...';

      try {
        const response = await fetch(url);
        const result = await response.json();
        output.textContent =
          'Browser generated URL:\n' + url.href +
          '\n\nServer received raw request target:\n' + result.rawTarget +
          '\n\nServer parsed q value:\n' + result.decodedValue;
      } catch (error) {
        output.textContent = 'Error: ' + error.message;
      }
    });
  </script>
</body>
</html>`;

http.createServer((req, res) => {
  if (req.url === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end(page);
  }

  if (req.url.startsWith('/echo?')) {
    // URL parser decodes query per URLSearchParams conventions.
    const parsed = new URL(req.url, 'http://localhost:3000');
    const decodedValue = parsed.searchParams.get('q');

    console.log('Raw request target:', req.url);
    console.log('Decoded q:', decodedValue);

    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end(JSON.stringify({
      rawTarget: req.url,
      decodedValue,
    }));
  }

  res.writeHead(404);
  res.end('Not found');
}).listen(3000, () => {
  console.log('Open http://localhost:3000');
});
```

Run:

```sh
node percent-encoding-lab.cjs
```

Open `http://localhost:3000`, open Developer Tools → **Network**, then click **Send to server**.

### Step 2 — Observe the results

With the default value `A&B + C/Đà Nẵng`, the request target typically looks like:

```text
/echo?q=A%26B+%2B+C%2F%C4%90%C3%A0+N%E1%BA%B5ng
```

Key observations:

- `&` becomes `%26` so it does not start another query parameter.
- Spaces become `+` because `URLSearchParams` uses form-URL-encoded conventions.
- Literal plus signs become `%2B`.
- `/` inside the value becomes `%2F`.
- Vietnamese characters are converted to UTF-8 bytes and then percent-encoded.
- The server parses the query and gets back the string `A&B + C/Đà Nẵng`.

Compare the three places: the URL shown on the page, **Request URL** in Network, and the terminal log. The browser and server may display a normalized form; the `rawTarget` field in the experiment shows the exact request target Node.js received.

### Step 3 — Try edge cases

Replace the input value in turn with:

| Input data | What to observe |
|---|---|
| `100%` | `%` must become `%25` |
| `C++` | Two literal plus signs must become `%2B%2B` |
| `red & blue` | `&` becomes `%26`, without creating a new parameter |
| `a/b` | `/` inside the value becomes `%2F` |
| `Đăng nhập` | Some Vietnamese characters produce multiple UTF-8 bytes |
| Empty string | Query value exists but is empty; distinguish from a missing parameter |

Then manually edit the request in a testing tool to send `%`, `%2`, `%GG`, or invalid UTF-8 bytes. Compare how parsers handle or reject these inputs. Never let a production application proceed with divergent parsing branches.

### Step 4 — Try multiple decodes

Open Console and run:

```js
const once = decodeURIComponent('%252e%252e%252f');
const twice = decodeURIComponent(once);

console.log(once);  // %2e%2e%2f
console.log(twice); // ../
```

Explain why a middleware decoding early can alter the meaning of data received by the backend. In real systems, do not solve this by decoding repeatedly until no `%` remains; enforce a single parse/decode at the appropriate layer and validate against the canonical form.

## 9. Diagnosing percent encoding bugs

When a server reads a query/path differently from what the user entered, check in order:

1. **Identify the component:** is the value in a path segment, query, fragment, form body, or header? Each has different rules.
2. **Check the encoder:** was `encodeURIComponent` used for a component or `URLSearchParams` for query/form? Was `encodeURI` accidentally used for a value?
3. **Check the format:** are spaces converted to `+` per form encoding? Are literal plus signs converted to `%2B`?
4. **Check decode count:** do CDN, proxy, web server, framework, or application decode an extra time?
5. **Check canonicalization:** are `%2f`/`%2F`, unreserved escapes, Unicode normalization, encoded dot segments, and slashes/backslashes handled uniformly?
6. **Check the parser:** how are duplicate parameters handled? Does the parser reject malformed `%` and invalid UTF-8?
7. **Check the final sink:** does decoded data enter the filesystem, SQL, HTML, JavaScript, or a navigation URL? Each sink needs its own validation/encoding.

### Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Encoding an entire URL with `encodeURIComponent` | Encodes `:`, `/`, `?`, `&`, breaking structure | Use a URL parser and encode each component |
| Using `encodeURI` for a query value | `&`, `=` can create unintended parameters | Use `URLSearchParams` or `encodeURIComponent` |
| Replacing spaces with `+` manually across all URLs | Can violate standard URL syntax or corrupt literal plus signs | Use APIs suited to the specific format |
| Double decoding | Data alters path/query boundaries after validation | Decode once and validate the canonical representation |
| Checking `../` on raw strings | Misses percent-encoded forms or other separators | Validate canonical paths and restrict to filesystem root |
| Believing percent-encoded HTML is safe | XSS still triggers after the application decodes and inserts into HTML sinks | Apply context-aware output encoding/sanitization |
| Allowing multiple query interpretations | Proxy and backend may enforce authorization on different values | Standardize the parser and reject invalid duplicate parameters |

## 10. Self-check questions

**1.** What does percent encoding `%C3%A9` represent?  
**Answer:** Two UTF-8 octets `C3 A9`, normally decoded to the character `é`.

**2.** Why is `encodeURIComponent('a&b')` more suitable than `encodeURI('a&b')` when constructing a query value?  
**Answer:** It encodes `&` as data `%26`; `encodeURI` preserves `&` as a delimiter and can create an extra parameter.

**3.** How does `URLSearchParams` serialize spaces and literal plus signs?  
**Answer:** Spaces become `+`; literal plus signs become `%2B`. The `URLSearchParams` parser converts `+` back into spaces.

**4.** What does `decodeURIComponent('a+b')` return?  
**Answer:** `a+b`. This function does not apply the plus-sign rule of `application/x-www-form-urlencoded`.

**5.** Why should URLs not be decoded across multiple middlewares?  
**Answer:** Each layer can alter delimiters or paths after a prior layer has checked them, causing double-decoding and canonicalization mismatches.

**6.** Does percent encoding make a malicious HTML string safe when assigned to `innerHTML`?  
**Answer:** No. After decoding, the string can still create HTML/script. Use context-aware output encoding or a sanitizer and appropriate XSS defenses.

**7.** Does replacing `%2F` with `/` always preserve URL meaning?  
**Answer:** No. `/` is a path delimiter; `%2F` can be data inside a segment. Proxies/servers/frameworks may decode at different times, so you must verify your stack.

**8.** Does changing percent encoding in a query change the origin?  
**Answer:** No. An HTTP(S) origin is based on scheme, host, and port; query/path are not part of that triple.

## Summary

Percent encoding represents octets using `%HH`, typically using UTF-8 to place Unicode data into URLs. Security depends on **encoding the right component, parsing according to the right format, and decoding exactly once**. Use `URL`/`URLSearchParams` instead of string concatenation, handle `%20` and `+` explicitly, synchronize canonicalization across layers, and validate paths after parsing. Percent encoding is solely a data representation: it does not encrypt secrets, does not grant permissions, does not replace server checks, and does not prevent XSS if decoded data enters a dangerous sink.
