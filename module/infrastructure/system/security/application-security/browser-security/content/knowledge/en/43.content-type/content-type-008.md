# Type confusion: when data is interpreted as a different type than what was checked

> **Chapter:** Content type  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and empirical behavior verification.

**Type confusion** in web applications occurs when one component validates or assumes data belongs to one type, while a subsequent component interprets that same data as a different type. A string treated as plain text can be fed into an HTML parser; a URL checked as a path can carry an executable scheme; a JSON field holding a string can be evaluated as a boolean; a file treated as an image by extension can actually contain HTML or active content.

These bugs typically appear at boundaries between layers: browser, HTTP, JavaScript, DOM, APIs, libraries, and servers. Each layer follows its own interpretation rules. If an application validates only the initial representation without checking type and context at the point of use, an attacker can craft data that passes checks and is subsequently processed dangerously.

This lesson builds a methodology for identifying type confusion across browsers and web applications. Key topics include JavaScript type coercion, JSON and schema validation, HTML/URL sinks, MIME and file uploads, `postMessage`, Trusted Types, and a two-origin Node.js lab to observe type mismatches and defenses.

## Learning Objectives

After this lesson, learners can:

1. Define type confusion and identify boundaries where data is reinterpreted.
2. Distinguish JavaScript types, wire data types, MIME types, and trusted types.
3. Recognize risks from truthiness, implicit coercion, loose equality, and incomplete `typeof` checks.
4. Validate runtime structure and types after `JSON.parse()`.
5. Distinguish plain text from HTML and select appropriate DOM sinks.
6. Parse URLs with the URL API and validate schemes and origins using allowlists.
7. Understand MIME/content-type confusion, browser sniffing, and the scope of `nosniff`.
8. Validate file uploads across multiple layers rather than trusting client-sent filenames or `Content-Type`.
9. Verify origin, source, and schema of messages received via `postMessage`.
10. Use Trusted Types and CSP as supplementary defense layers for DOM injection sinks.
11. Design API contracts and tests to catch type confusion before release.
12. Practice with a Node.js lab covering JSON type mismatches, script MIME mismatches, and cross-origin messages.

## 1. What is type confusion?

### 1.1 Data types and interpretation

A value may traverse multiple layers before producing behavior:

~~~text
Untrusted input
       |
       v
HTTP bytes / JSON / form / file
       |
       v
Parser produces a value
       |
       v
Validation checks type assumptions
       |
       v
Conversion / serialization / template
       |
       v
Browser or library interprets in a new context
       |
       v
DOM / URL / script / file parser / business privileges
~~~

Type confusion arises when an assumption at an earlier step no longer holds at a later step. Examples:

- The server checks a string that looks like an image, yet the browser handles the response as HTML.
- Code checks an `isAdmin` field via truthiness, yet JSON supplies the string `"false"`.
- The application checks that a URL starts with `https`, yet the actual value parses into a different URL or contains deceptive components.
- A parent receives a message and assumes `event.data` is always an object with a numeric `height` field.
- A string is validated as plain text, then assigned to `innerHTML`.

### 1.2 Type confusion vs. ordinary format errors

Malformed data usually causes a parser to reject it or the application to raise an error. Type confusion is more dangerous when the data is still accepted yet interpreted differently from the security intent.

Example:

~~~js
const isAdmin = Boolean(payload.isAdmin);
~~~

If the payload is:

~~~json
{"isAdmin":"false"}
~~~

`Boolean("false")` evaluates to `true` because any non-empty string is truthy. The application could grant admin privileges even though the API sent a string representing false.

The fix is checking the actual runtime type:

~~~js
if (typeof payload.isAdmin !== 'boolean') {
  throw new TypeError('isAdmin must be a boolean');
}

const isAdmin = payload.isAdmin;
~~~

Never automatically coerce input data into the desired type unless safe conversion rules have been explicitly defined.

### 1.3 Boundaries prone to type confusion

| Boundary | Common false assumption | Potential consequence |
|---|---|---|
| HTTP → browser | `Content-Type` is always accurate | Browser interprets content under a different MIME type |
| JSON → JavaScript | `JSON.parse()` validated the schema | Wrong types, wrong structure, or missing fields |
| String → DOM | All strings are just text | DOM XSS via HTML sinks |
| String → URL | URL string was checked with regex | `javascript:`, unexpected origins, or deceptive URLs |
| Message → application | `event.data` has the expected structure | Unintended function calls or state changes |
| File → parser | Client-declared extension or MIME is genuine | Malicious or polyglot file upload |
| TypeScript → runtime | Type annotations guarantee external data | Runtime still receives wrong types |

### 1.4 Type confusion is not the same as confused deputy

Type confusion is a bug in interpreting or validating data types. Confused deputy is a situation where a privileged component is tricked into performing an action on behalf of an unprivileged party. The two concepts can combine—for example, an API confuses the string `"false"` for `true` and then uses server privileges to access data—yet they are not the same class of bug.

## 2. Type confusion in JavaScript

### 2.1 Truthiness is not validation

JavaScript converts values to booleans inside `if` conditions, `!`, `&&`, `||` operators, and several other contexts.

| Value | `Boolean(value)` |
|---|---:|
| `false` | `false` |
| `0` | `false` |
| `-0` | `false` |
| `""` | `false` |
| `null` | `false` |
| `undefined` | `false` |
| `NaN` | `false` |
| `"false"` | `true` |
| `"0"` | `true` |
| `" "` | `true` |
| `[]` | `true` |
| `{}` | `true` |

Do not use truthiness to validate boolean fields:

~~~js
// Wrong: the string "false" is still treated as true.
if (payload.enabled) {
  enableFeature();
}
~~~

~~~js
// Right: require an actual boolean type.
if (typeof payload.enabled !== 'boolean') {
  throw new TypeError('enabled must be a boolean');
}

if (payload.enabled === true) {
  enableFeature();
}
~~~

If an API intentionally sends strings `"true"`/`"false"`, parse them with an explicit function accepting only those two defined values. Never use `Boolean(value)` for this purpose.

### 2.2 typeof has special edge cases

`typeof` is not a schema validator:

~~~js
typeof null;       // "object"
typeof [];         // "object"
typeof {};         // "object"
typeof NaN;        // "number"
typeof 1n;         // "bigint"
typeof undefined;  // "undefined"
~~~

When expecting a plain object, do not check only `typeof value === 'object'`. Exclude `null` and arrays, then verify the accepted structure.

~~~js
function isRecord(value) {
  return value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value);
}
~~~

If business logic requires objects without prototypes or only own properties, perform additional checks. Do not assume every object is a valid JSON record.

### 2.3 Loose equality can distort decisions

The `==` operator performs coercion before comparing:

~~~js
"0" == 0;       // true
"" == 0;        // true
false == 0;     // true
null == undefined; // true
[] == false;    // true
~~~

For permission checks, statuses, prices, or identifiers, prefer strict equality:

~~~js
if (account.role === 'admin') {
  showAdminControls();
}
~~~

Strict equality still does not replace schema validation. Confirm that `role` is a string belonging to the valid set of values.

### 2.4 Numeric conversions can accept unexpected input

Conversion functions have different semantics:

~~~js
Number('12');       // 12
Number('12px');     // NaN
parseInt('12px', 10); // 12
Number('');         // 0
Number('   ');      // 0
~~~

If an API accepts quantities, limits, or currency values, do not use `parseInt()` and ignore trailing characters. Check format, range, and finiteness:

~~~js
function parseQuantity(value) {
  if (typeof value !== 'number' ||
      !Number.isSafeInteger(value) ||
      value < 0 ||
      value > 10000) {
    throw new TypeError('invalid quantity');
  }

  return value;
}
~~~

If data originates from HTML inputs, values are typically strings. Parse against a defined grammar, then validate ranges afterward.

### 2.5 Do not use String(value) to mask wrong-type data

`String()` converts many different types into strings:

~~~js
String(null);       // "null"
String(undefined);  // "undefined"
String({});         // "[object Object]"
String([1, 2]);     // "1,2"
~~~

This is handy for debug output, yet not for validating data. An unexpected object coerced into a string can hide API contract bugs or corrupt URLs, logs, cache keys, and rendered text.

### 2.6 Checking own properties and untrusted objects

Do not assume a field exists simply because property access does not throw:

~~~js
const role = payload.role;
~~~

When a field is required, check that it is genuinely an own property:

~~~js
if (!Object.prototype.hasOwnProperty.call(payload, 'role')) {
  throw new TypeError('Missing role field');
}
~~~

For nested objects, validate each level before accessing properties. Avoid deep merging untrusted data into privileged config objects or objects with special prototypes. Use a schema allowlist and copy only permitted fields.

## 3. JSON is data, not a schema

### 3.1 JSON.parse() only parses syntax

`JSON.parse()` verifies that a string has valid JSON syntax and produces a JavaScript value. It does not guarantee:

- That the root value is an object instead of an array, string, number, boolean, or null.
- That required fields exist.
- That each field's type matches the contract.
- That values fall within business ranges.
- That the sender is authorized to perform the action.
- That string contents are safe when placed into HTML, URLs, or SQL.

Examples of valid JSON that are not objects:

~~~js
JSON.parse('null');
JSON.parse('"admin"');
JSON.parse('false');
JSON.parse('[1, 2, 3]');
~~~

Therefore, always validate runtime shape after parsing.

### 3.2 Schema validation using an allowlist

~~~js
function parseAccountPayload(value) {
  if (!isRecord(value)) {
    throw new TypeError('Payload must be an object');
  }

  const allowedRoles = new Set(['user', 'admin', 'support']);

  if (typeof value.id !== 'string' || value.id.length < 1) {
    throw new TypeError('invalid id');
  }

  if (typeof value.role !== 'string' ||
      !allowedRoles.has(value.role)) {
    throw new TypeError('invalid role');
  }

  if (typeof value.enabled !== 'boolean') {
    throw new TypeError('enabled must be a boolean');
  }

  return {
    id: value.id,
    role: value.role,
    enabled: value.enabled
  };
}
~~~

This code constructs a new object containing only permitted fields. That approach reduces the risk of extraneous data or unexpected fields leaking into sensitive logic.

### 3.3 Do not trust TypeScript types at runtime boundaries

TypeScript interfaces and type annotations are erased at compile time. They catch bugs inside type-checked code, yet never validate JSON from the network, `localStorage`, `postMessage`, files, or third-party JavaScript.

~~~ts
type Account = {
  id: string;
  role: 'user' | 'admin';
  enabled: boolean;
};

const account = await response.json() as Account;
~~~

Casting with `as Account` performs no data validation. Use a runtime validator or write a validating parser. Only after the parser returns the verified type should the rest of the application rely on that TypeScript type.

### 3.4 Distinguish parse, validate, and authorize

These three steps serve different purposes:

1. **Parse:** convert bytes/strings into data structures.
2. **Validate:** verify types, fields, formats, and ranges.
3. **Authorize:** determine whether the current principal has permission to perform the action on the resource.

A valid payload with role `"admin"` does not prove the sender is an admin. The server must derive identity from a verified session/token and enforce authorization server-side.

## 4. Strings and HTML: type confusion at DOM sinks

### 4.1 Plain text and markup are two different contexts

A string may contain HTML characters:

~~~js
const comment = '<img src=x onerror=alert(1)>';
~~~

If the goal is displaying it verbatim, the data must be handled as text:

~~~js
commentElement.textContent = comment;
~~~

Never pass untrusted strings into the HTML parser:

~~~js
// Dangerous with untrusted data.
commentElement.innerHTML = comment;
~~~

`innerHTML` interprets the string as markup. If an attacker controls the string, they can inject dangerous elements, attributes, or URLs and create DOM XSS.

### 4.2 Choose sinks by content type

| Intent | Appropriate API | Notes |
|---|---|---|
| Display plain text | `textContent`, `createTextNode` | Does not parse HTML |
| Update input value | `value` | Still validate business rules |
| Insert text at position | `insertAdjacentText` | Handled as text |
| Create fixed element | `createElement` with constant/allowlisted tag name | Never take arbitrary tag names from input |
| Assign rich HTML | Dedicated sanitizer before creating DOM | Do not rely on regex escaping alone |
| Assign URL | URL parser and scheme/origin allowlist | Validate before assigning `href`/`src` |
| Assign event handler | `addEventListener` with fixed function | Never assign strings to `onclick` |

No single encoding function suits every context. HTML text, HTML attributes, JavaScript strings, CSS, and URLs each have distinct grammars.

### 4.3 DOMParser is not a sanitizer

`DOMParser.parseFromString()` can construct a document from an HTML string, yet parsing does not make content trustworthy. Once nodes are moved into an active document, event handlers, URLs, and resource-loading elements still require control.

If only displaying text, use `textContent`. If rich HTML is required, sanitize using a maintained library with allowlist configuration and continue checking URLs/attributes before insertion.

### 4.4 Trusted Types preserve type boundaries at DOM sinks

Trusted Types lets browsers distinguish ordinary strings from values produced through an application-defined policy for supported injection sinks.

Enforcement can be enabled via CSP:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Example creating a policy after sanitization:

~~~js
const htmlPolicy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true }
    });
  }
});

target.innerHTML = htmlPolicy.createHTML(untrustedHtml);
~~~

Trusted Types does not sanitize data on its own. An overly broad policy or one returning raw input defeats the protection. Create policies only in controlled modules, use proper sanitizers, and restrict policy names with the `trusted-types` directive.

Trusted Types support varies across browsers. For browsers without native enforcement, safe sinks, sanitizers, and compatibility testing remain essential.

## 5. Strings and URLs: structural checks, not prefix checks

### 5.1 Why startsWith() string checks are insufficient

The following example can be bypassed by various URL forms:

~~~js
if (input.startsWith('https://trusted.example')) {
  location.href = input;
}
~~~

Strings can contain deceptive hostnames, userinfo, ports, encoded characters, or different schemes. URLs must be parsed using the browser's parser and checked component by component.

### 5.2 Use the URL API and allowlists

~~~js
function parseAllowedNavigation(raw) {
  if (typeof raw !== 'string') {
    throw new TypeError('URL must be a string');
  }

  const url = new URL(raw, window.location.origin);

  const allowedOrigins = new Set([
    window.location.origin,
    'https://docs.example.net'
  ]);

  if (url.protocol !== 'https:') {
    throw new TypeError('Only HTTPS is allowed');
  }

  if (!allowedOrigins.has(url.origin)) {
    throw new TypeError('Origin is not in allowlist');
  }

  if (url.username || url.password) {
    throw new TypeError('URLs with userinfo are not accepted');
  }

  return url;
}
~~~

The `URL` constructor normalizes URLs and exposes `protocol`, `hostname`, `port`, `origin`, `username`, and `password`. After parsing, check the exact scheme and origin required by business logic.

If relative URLs are permitted, pass an explicit base URL. If the application accepts only a specific hostname, check `url.hostname` against an allowlist rather than using substring comparisons.

### 5.3 Schemes must be permitted by purpose

Do not allow arbitrary schemes. Schemes carry different semantics:

- `https:`: generally appropriate for web navigations and resources.
- `http:`: can cause mixed content or insecure navigation.
- `javascript:`: can execute code in certain navigation contexts.
- `data:`: can embed content inline and has distinct origin rules.
- `blob:`: references browser-created data with its own lifetime.
- `file:`: accesses local resources per browser/OS rules.

If a feature only needs web links, allowlist `https:`. If `mailto:` is needed, handle it as a distinct type. Never automatically accept `data:`, `javascript:`, or `file:` simply because the URL parsed cleanly.

### 5.4 URL validation does not replace authorization

An allowlisted URL only indicates that the destination matches navigation policy. The destination server must still enforce access control. Never treat same-origin URLs as proof that the user is allowed to read or modify a resource.

## 6. MIME and Content-Type confusion

### 6.1 Content-Type is metadata, not proof of content

HTTP `Content-Type` describes the MIME type declared by the server for a representation. Browsers and parsers use this information together with request context to decide how to handle responses.

A file can be misdeclared:

~~~http
Content-Type: text/plain
~~~

while the body actually contains HTML or JavaScript. Depending on context and sniffing algorithms, the browser may detect content differently from the server-declared MIME. Sniffing behavior depends on request type; not every response goes through the same algorithm.

### 6.2 Browsers can interpret identical bytes by destination

Responses loaded as navigation, script, stylesheet, image, or download follow different processing rules. For example, HTML-like content embedded in a script context is not necessarily handled as an HTML page. Inspect MIME per destination rather than looking only at filenames.

### 6.3 X-Content-Type-Options: nosniff

Header:

~~~http
X-Content-Type-Options: nosniff
~~~

In critical browser MIME checks, `nosniff` prevents loading scripts if the MIME is not a valid JavaScript MIME type and prevents applying stylesheets if the MIME is not `text/css`. Do not describe `nosniff` as a kill switch for all MIME sniffing across every destination.

Send an accurate `Content-Type` for each resource and include `nosniff` as a defense layer. The header does not make a malicious file safe and does not replace isolating uploaded content.

### 6.4 Content-Type is not the same as JavaScript data types

A response with:

~~~http
Content-Type: application/json
~~~

can still contain JSON with wrong field types:

~~~json
{"enabled":"false","quota":"100"}
~~~

The right MIME type does not prove the schema is right. The browser parses JSON into JavaScript values; the application must check runtime types as covered in the JSON section.

Conversely, JSON with a valid schema returned with the wrong `Content-Type` can cause clients, proxies, or browsers to mishandle it. Verify both representation and schema.

### 6.5 Do not use client MIME as response MIME

When users upload files, both request `Content-Type` and client-supplied `File.type` can be spoofed. The server must determine the file type using a business allowlist, check normalized extensions, inspect signatures, and run appropriate parsers.

When serving user files, prefer a separate host/origin for uploaded content, set accurate `Content-Type`, `X-Content-Type-Options: nosniff`, and `Content-Disposition: attachment` if inline rendering is unnecessary. For files requiring previews, use a conversion/scanning pipeline and an isolated viewing environment.

## 7. File uploads and parser confusion

### 7.1 Three metadata types that cannot be trusted alone

| Component | Source | Why insufficient |
|---|---|---|
| Filename extension | User or client | Can be renamed, double extensions, Unicode characters, or encoding tricks |
| `File.type` / request `Content-Type` | Client | Can be declared arbitrarily |
| Magic bytes/signature | File content | Can be spoofed or polyglot files can carry multiple interpretations |

Use multiple verification layers without treating any single layer as absolute proof.

### 7.2 Business allowlisting

If a feature only accepts avatar images, allow only genuinely needed formats such as JPEG, PNG, or WebP. Limit file sizes, pixel dimensions, frame counts, and metadata. Decoding and re-encoding with an up-to-date image library reduces extraneous payloads, though the image parser itself must remain patched and resource-bounded.

### 7.3 Avoid serving uploaded files from the application origin

User-uploaded content should be served from a separate site, ideally a different registrable domain, lacking the application's session cookies. If a subdomain must be used, use host-only cookies or the `__Host-` prefix for session cookies and never set `Domain` to the parent domain to share sessions with the upload host.

If previews are needed, serve responses with accurate MIME types, appropriate sandboxes/iframes, and matching `Content-Disposition`. For files not needing inline rendering, use `attachment`. Never inject untrusted HTML/SVG into the DOM of the application origin.

### 7.4 Polyglot files

A polyglot is a file crafted to be interpreted by multiple formats or parsers. A file with an image-like header can still carry secondary content recognized by a different parser. Thus, signature checks alone are insufficient; parse using dedicated libraries, inspect structure, enforce resource limits, and convert to permitted formats where appropriate.

## 8. postMessage and structured clone: messages remain untrusted input

### 8.1 event.data has no guaranteed schema

`postMessage` transfers data across browsing contexts. Structured clone supports many data types such as objects, arrays, strings, numbers, `ArrayBuffer`, `Map`, and several others. The browser successfully cloning data does not mean it conforms to the application's contract.

Never assume `event.data` is always an object, always contains a `type` field, or that numeric fields are actually numbers.

### 8.2 Verify origin, source, and schema

~~~js
const expectedOrigin = 'https://widget.example.net';
const frame = document.querySelector('#widget');

window.addEventListener('message', event => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== frame.contentWindow) return;

  const data = event.data;

  if (
    data === null ||
    typeof data !== 'object' ||
    Array.isArray(data)
  ) {
    return;
  }

  if (data.type !== 'resize') return;

  if (
    typeof data.height !== 'number' ||
    !Number.isInteger(data.height) ||
    data.height < 0 ||
    data.height > 2000
  ) {
    return;
  }

  frame.style.height = data.height + 'px';
});
~~~

`origin` verifies the sender by scheme/host/port. `source` distinguishes specific windows when multiple frames share an origin. Schema validation verifies message contents. These three steps complement one another.

### 8.3 Send messages with a specific targetOrigin

~~~js
frame.contentWindow.postMessage(
  { type: 'resize', height: 480 },
  'https://widget.example.net'
);
~~~

Never use `*` when the exact target origin is known. If messaging an opaque origin requires `*`, treat the sent data as public and ensure it contains no secrets. The receiver must still check origin/source per design.

### 8.4 Validate types before mutating state

Never convert a string into a number simply because `Number()` can parse it. If the contract specifies `height` is a number, reject the string `"480"`. If the contract permits numeric strings, define an explicit grammar and conversion bounds.

## 9. API contracts, serialization, and defense layers

### 9.1 Define contracts on both client and server

Every API should specify:

- Type of each field.
- Required vs. optional fields.
- Value ranges, lengths, and precision.
- Enums/allowlists.
- Behavior for `null`, missing, and empty strings.
- Versioning rules.
- Handling of unrecognized fields.

The server enforces final validation and authorization. Client validation improves UX and reduces errors, yet is not a security boundary.

### 9.2 Do not conflate null, missing, and empty

The following values are not equivalent:

~~~js
const a = {};
const b = { name: undefined };
const c = { name: null };
const d = { name: '' };

Object.hasOwn(a, 'name'); // false
Object.hasOwn(b, 'name'); // true
Object.hasOwn(c, 'name'); // true
Object.hasOwn(d, 'name'); // true
~~~

APIs must explicitly define which case means no change, clearing a value, or setting an empty string. For `PATCH`, confusing missing with `null` can cause applications to inadvertently delete or retain data.

### 9.3 Avoid mass assignment

Never assign an entire payload onto a sensitive model:

~~~js
// Dangerous if payload contains role, ownerId, or isVerified.
Object.assign(userRecord, payload);
~~~

Pick permitted fields explicitly:

~~~js
const update = {
  displayName: validated.displayName,
  locale: validated.locale
};

Object.assign(userRecord, update);
~~~

Privileged fields such as `role`, `ownerId`, `balance`, `isAdmin`, or `isVerified` require separate business workflows and authorization.

### 9.4 Serialization can alter types or lose information

JSON cannot directly represent `undefined`, `BigInt`, functions, symbols, or cyclic object graphs. `JSON.stringify()` drops `undefined` properties in objects, converts `undefined` inside arrays to `null`, or throws on `BigInt`/circular references.

Do not rely on JSON round-trips to preserve every type. When representing dates, bytes, currencies, or large identifiers, define explicit formats, such as ISO 8601 for timestamps, decimal strings for large integers, and schema versions for payloads.

### 9.5 CSP and Trusted Types are supplementary layers

CSP can restrict script sources and Trusted Types can block strings from reaching certain DOM injection sinks. They do not replace:

- Runtime schema validation.
- URL allowlists.
- Accurate MIME types.
- File upload validation.
- `postMessage` origin/source checks.
- Server-side authorization.

Defense in depth works when each layer protects a distinct boundary.

## 10. Process for finding and fixing Type confusion

### 10.1 Trace data from source to sink

For each input, document:

1. Source: URL, form, JSON, cookie, storage, `postMessage`, file, or API.
2. Parser: URL, JSON, multipart, image/document parser.
3. Runtime type after parsing.
4. Validation: type, schema, allowlist, and range.
5. Conversions: `String()`, `Number()`, `Boolean()`, serialization, or templating.
6. Sink: DOM, URL, script, CSS, file system, or authorization logic.
7. Behavior on invalid data: reject, fallback, or proceed.

If any conversion occurs after validation, check whether the conversion invalidates security assumptions.

### 10.2 Search for risky code patterns

Search the source:

~~~bash
rg -n "innerHTML|outerHTML|insertAdjacentHTML|document.write|eval|new Function" src
rg -n "postMessage|addEventListener\\(['\"]message" src
rg -n "Boolean\\(|parseInt\\(|Number\\(|==[^=]" src
rg -n "Content-Type|file\\.type|filename|upload" src
~~~

Search results are only a starting point. An API like `innerHTML` may be safe if input was properly sanitized; `Number()` may be valid if the input grammar is strictly defined. Review data flows and sinks rather than merely counting occurrences.

### 10.3 Test edge cases and unexpected types

For each field, test:

- Missing field.
- `null`.
- Boolean in place of string or number.
- String in place of boolean or number.
- Empty string and whitespace.
- Array in place of object.
- Object in place of primitive.
- Negative numbers, oversized numbers, `NaN`, or `Infinity` at runtime.
- Long strings, Unicode, and control characters.
- URLs with schemes, userinfo, ports, or origins outside allowlists.
- MIME mismatching body.
- Messages from unexpected origins/sources.

The goal is confirming the system rejects wrong-type data at the exact boundary and never silently converts it into a higher-privilege value.

## 11. Practice: Type confusion lab with Node.js and two origins

The lab includes:

- Application at `localhost:3000`.
- Cross-origin widget at `localhost:3001`.
- API returning JSON with a boolean intentionally sent as a string.
- Script with JavaScript body yet wrong `Content-Type` and `nosniff`.
- `postMessage` sending a wrong-type message before sending a valid message.

The lab uses only demo data, grants no real privileges, and accepts no file uploads.

### 11.1 Directory structure

~~~text
type-confusion-lab/
  server.mjs
  public/
    index.html
    app.js
~~~

### 11.2 Create server.mjs

~~~js
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';

const appOrigin = 'http://localhost:3000';
const publicRoot = new URL('./public/', import.meta.url);

const appServer = createServer(async (req, res) => {
  const url = new URL(req.url || '/', appOrigin);

  if (url.pathname === '/api/mismatch') {
    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff'
    });

    return res.end(JSON.stringify({
      enabled: 'false',
      quota: '10',
      role: 'user'
    }));
  }

  if (url.pathname === '/api/typed') {
    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff'
    });

    return res.end(JSON.stringify({
      enabled: false,
      quota: 10,
      role: 'user'
    }));
  }

  if (url.pathname === '/wrong-script') {
    res.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store'
    });

    return res.end(
      'window.typeConfusionScriptRan = true;'
    );
  }

  if (url.pathname === '/right-script') {
    res.writeHead(200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store'
    });

    return res.end(
      'window.typeConfusionScriptRan = true;'
    );
  }

  if (url.pathname === '/app.js') {
    try {
      const body = await readFile(new URL('app.js', publicRoot));
      res.writeHead(200, {
        'Content-Type': 'text/javascript; charset=utf-8',
        'X-Content-Type-Options': 'nosniff',
        'Cache-Control': 'no-store'
      });
      return res.end(body);
    } catch {
      res.writeHead(500);
      return res.end('Cannot read app.js');
    }
  }

  if (url.pathname === '/') {
    try {
      const body = await readFile(new URL('index.html', publicRoot));
      res.writeHead(200, {
        'Content-Type': 'text/html; charset=utf-8',
        'X-Content-Type-Options': 'nosniff',
        'Cache-Control': 'no-store'
      });
      return res.end(body);
    } catch {
      res.writeHead(500);
      return res.end('Cannot read index.html');
    }
  }

  res.writeHead(404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'X-Content-Type-Options': 'nosniff'
  });
  res.end('Not found');
});

const widgetServer = createServer((req, res) => {
  if (req.url !== '/widget') {
    res.writeHead(404);
    return res.end('Not found');
  }

  const html = [
    '<!doctype html>',
    '<html lang="en">',
    '<head><meta charset="utf-8"><title>Widget origin</title></head>',
    '<body>',
    '<p>Widget origin localhost:3001</p>',
    '<script>',
    'const target = "http://localhost:3000";',
    'setTimeout(() => {',
    '  parent.postMessage({ type: "resize", height: "480" }, target);',
    '}, 150);',
    'setTimeout(() => {',
    '  parent.postMessage({ type: "resize", height: 320 }, target);',
    '}, 450);',
    '</script>',
    '</body></html>'
  ].join('\n');

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff'
  });
  res.end(html);
});

appServer.listen(3000, 'localhost', () => {
  console.log('App:    http://localhost:3000');
});

widgetServer.listen(3001, 'localhost', () => {
  console.log('Widget: http://localhost:3001/widget');
});
~~~

### 11.3 Create public/index.html

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Type confusion lab</title>
  <script src="/app.js" defer></script>
</head>
<body>
  <main>
    <h1>Type confusion lab</h1>

    <section>
      <h2>JSON runtime types</h2>
      <button id="load-mismatch" type="button">Read wrong-type JSON</button>
      <button id="load-typed" type="button">Read right-type JSON</button>
      <pre id="json-result">No data yet.</pre>
    </section>

    <section>
      <h2>DOM sink</h2>
      <p>Demo string displayed as plain text:</p>
      <pre id="text-output"></pre>
    </section>

    <section>
      <h2>MIME mismatch</h2>
      <button id="wrong-script" type="button">Load wrong-MIME script</button>
      <button id="right-script" type="button">Load right-MIME script</button>
      <p id="script-result">No script loaded yet.</p>
    </section>

    <section>
      <h2>postMessage schema</h2>
      <p id="message-result">Waiting for widget.</p>
      <iframe
        id="widget"
        data-src="http://localhost:3001/widget"
        title="Widget type confusion demo"></iframe>
    </section>

    <section>
      <h2>URL validation</h2>
      <button id="url-test" type="button">Test valid and invalid URLs</button>
      <pre id="url-result"></pre>
    </section>
  </main>
</body>
</html>
~~~

### 11.4 Create public/app.js

~~~js
const jsonResult = document.querySelector('#json-result');
const textOutput = document.querySelector('#text-output');
const scriptResult = document.querySelector('#script-result');
const messageResult = document.querySelector('#message-result');
const frame = document.querySelector('#widget');

function isRecord(value) {
  return value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value);
}

function validateFeaturePayload(value) {
  if (!isRecord(value)) {
    throw new TypeError('Payload must be an object');
  }

  if (typeof value.enabled !== 'boolean') {
    throw new TypeError('enabled must be a boolean');
  }

  if (
    typeof value.quota !== 'number' ||
    !Number.isSafeInteger(value.quota) ||
    value.quota < 0
  ) {
    throw new TypeError('quota must be a non-negative integer');
  }

  if (!['user', 'admin'].includes(value.role)) {
    throw new TypeError('invalid role');
  }

  return {
    enabled: value.enabled,
    quota: value.quota,
    role: value.role
  };
}

async function loadPayload(path) {
  const response = await fetch(path);

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  const raw = await response.json();

  // Illustrates bug: the string "false" is truthy.
  const unsafeEnabled = Boolean(raw.enabled);

  try {
    const safe = validateFeaturePayload(raw);

    jsonResult.textContent = JSON.stringify({
      raw,
      unsafeEnabled,
      validated: safe,
      result: 'PASS'
    }, null, 2);
  } catch (error) {
    jsonResult.textContent = JSON.stringify({
      raw,
      unsafeEnabled,
      validation: 'REJECTED',
      reason: error.message
    }, null, 2);
  }
}

document.querySelector('#load-mismatch').addEventListener('click', () => {
  loadPayload('/api/mismatch');
});

document.querySelector('#load-typed').addEventListener('click', () => {
  loadPayload('/api/typed');
});

const untrustedText = '<img src=x onerror=alert(1)>';

textOutput.textContent = untrustedText;

function loadScript(path) {
  window.typeConfusionScriptRan = false;

  const script = document.createElement('script');
  script.src = path;

  script.onload = () => {
    scriptResult.textContent = window.typeConfusionScriptRan
      ? 'Script was executed by the browser.'
      : 'Script loaded but did not set the demo flag.';
  };

  script.onerror = () => {
    scriptResult.textContent =
      'Browser rejected the script. Check Content-Type and nosniff in Console.';
  };

  document.head.append(script);
}

document.querySelector('#wrong-script').addEventListener('click', () => {
  loadScript('/wrong-script');
});

document.querySelector('#right-script').addEventListener('click', () => {
  loadScript('/right-script');
});

window.addEventListener('message', event => {
  if (event.origin !== 'http://localhost:3001') return;
  if (event.source !== frame.contentWindow) return;

  const data = event.data;

  if (!isRecord(data) || data.type !== 'resize') {
    messageResult.textContent = 'Message rejected: invalid schema.';
    return;
  }

  if (
    typeof data.height !== 'number' ||
    !Number.isInteger(data.height) ||
    data.height < 0 ||
    data.height > 1000
  ) {
    messageResult.textContent =
      'Message rejected: height must be an integer from 0 to 1000.';
    return;
  }

  frame.style.height = data.height + 'px';
  messageResult.textContent = 'Accepted valid height: ' + data.height;
});

// Attach listener before loading iframe so the first message is not missed.
frame.src = frame.dataset.src;

function parseAllowedUrl(raw) {
  if (typeof raw !== 'string') {
    throw new TypeError('URL must be a string');
  }

  const url = new URL(raw, window.location.origin);

  const allowedOrigins = new Set([
    window.location.origin,
    'https://docs.example.net'
  ]);

  if (url.protocol !== 'https:' && url.origin !== window.location.origin) {
    throw new TypeError('Disallowed scheme');
  }

  if (!allowedOrigins.has(url.origin)) {
    throw new TypeError('Origin is not in allowlist');
  }

  if (url.username || url.password) {
    throw new TypeError('URL must not contain userinfo');
  }

  return url.href;
}

document.querySelector('#url-test').addEventListener('click', () => {
  const values = [
    '/account',
    'https://docs.example.net/guide',
    'javascript:alert(1)',
    'https://docs.example.net.attacker.invalid/'
  ];

  const results = values.map(value => {
    try {
      return { input: value, accepted: parseAllowedUrl(value) };
    } catch (error) {
      return { input: value, rejected: error.message };
    }
  });

  document.querySelector('#url-result').textContent =
    JSON.stringify(results, null, 2);
});
~~~

### 11.5 Run the lab

From the `type-confusion-lab` directory:

~~~bash
node server.mjs
~~~

Open:

~~~text
http://localhost:3000
~~~

No external packages are needed. The two ports create two different origins; `localhost` is considered potentially trustworthy by browsers for development purposes.

### 11.6 Test JSON type mismatch

Click **Read wrong-type JSON**.

Observe:

- The API returns `enabled` as the string `"false"`.
- `Boolean(raw.enabled)` yields `true`.
- The runtime validator rejects it because `enabled` is not a boolean and `quota` is not a number.

Click **Read right-type JSON**. The validator accepts boolean `false` and number `10`. The lab demonstrates that successful JSON parsing does not imply the payload matches the schema.

### 11.7 Test DOM sink

The DOM sink section displays a markup-containing string via `textContent`. The browser displays the literal string and creates no `<img>` element. Contrast this with the `innerHTML` example in section 4; do not run payloads against the main page.

### 11.8 Test MIME mismatch

Click **Load wrong-MIME script**. The endpoint returns a JavaScript body while declaring `text/plain` and `X-Content-Type-Options: nosniff`. Modern browsers must reject the script in the script destination because the MIME is not a valid JavaScript MIME type.

Click **Load right-MIME script**. The endpoint returns a valid JavaScript MIME type and the script can execute. Open DevTools → Network to compare `Content-Type` and Console output.

### 11.9 Test postMessage type confusion

The widget on port `3001` first sends a message with `height` as the string `"480"`. The parent verifies origin and source yet rejects it due to schema mismatch. Next, the widget sends `height` as the number `320`; the parent accepts and updates the iframe height.

This demonstrates that origin checks do not replace validating `event.data`. A trusted origin can still send malformed data due to a bug or incompatible API version.

### 11.10 Stop the lab

Stop the Node servers with `Ctrl+C`. No personal data or real privileges are used.

## 12. Diagnosing Type confusion

| Symptom | Possible cause | Fix |
|---|---|---|
| Status `"false"` treated as enabled | `Boolean()` on a non-empty string | Require runtime boolean or explicit enum parsing |
| API returns valid JSON yet UI breaks | `JSON.parse` does not validate schema | Validate types, shapes, and ranges at runtime |
| Arrays slip past object checks | `typeof []` is `"object"` | Use `Array.isArray` and check record structure |
| `null` enters object branch | `typeof null` is `"object"` | Exclude `null` explicitly |
| URL passes prefix check yet redirects wrongly | Regex/`startsWith` does not parse URLs | Use URL API and origin/scheme allowlists |
| String renders as HTML | Using `innerHTML` for plain text | Use `textContent` or a sanitizer for rich HTML |
| Script blocked by browser | Non-JavaScript MIME or `nosniff` | Fix `Content-Type` on server |
| Uploaded image runs as active content | Trusting client-sent extension/MIME or serving same-origin | Multi-layer validation, file conversion, and separate origin |
| `postMessage` from right origin still causes errors | Not checking `source` or schema | Verify `origin`, `source`, and every field |
| TypeScript fails to catch bad payloads | Type assertions do not run at runtime | Use runtime schema validation |
| `PATCH` accidentally deletes data | Conflating missing, `undefined`, `null`, and empty strings | Define semantics and validate per field |
| Config object mutated unexpectedly | Merging entire untrusted input | Allowlist fields, avoid arbitrary deep merges |

## 13. Type confusion test matrix

| ID | Input | Expected result to verify |
|---|---|---|
| T01 | `enabled` is boolean `false` | Accepted and preserved as `false` |
| T02 | `enabled` is string `"false"` | Rejected |
| T03 | `quota` is string `"10"` | Rejected if contract requires number |
| T04 | `quota` negative or out of bounds | Rejected |
| T05 | Payload is `null` | Rejected before reading fields |
| T06 | Payload is an array | Rejected if contract requires a record |
| T07 | Payload missing `role` | Rejected |
| T08 | `role` outside enum | Rejected |
| T09 | URL uses `javascript:` | Rejected |
| T10 | URL has hostname containing allowlisted string but different origin | Rejected |
| T11 | HTML string displayed via `textContent` | Displayed literally, no markup parsed |
| T12 | HTML string passed to `innerHTML` | Review confirms used only after proper sanitizer |
| T13 | JavaScript script returns `text/plain` + `nosniff` | Browser blocks script load |
| T14 | JavaScript script returns valid MIME | Browser can execute |
| T15 | `postMessage` from outside allowlisted origins | Ignored |
| T16 | `postMessage` from different frame on same origin | Rejected if `source` mismatches |
| T17 | `postMessage` `height` is string | Rejected |
| T18 | `postMessage` `height` is negative or too large | Rejected |
| T19 | Uploaded file has declared MIME mismatching signature | Rejected or routed to verification pipeline |
| T20 | `PATCH` omits field | Preserved per defined semantics |
| T21 | `PATCH` field is `null` | Handled per explicit contract |
| T22 | JSON contains privilege field outside allowlist | Not merged into sensitive model |

## 14. Self-check questions

**Q1.** What is type confusion?

**Answer:** A flaw where data validated or assumed to be one type is subsequently interpreted by another component as a different type/context, leading to unexpected behavior.

**Q2.** Why is the string `"false"` truthy?

**Answer:** In JavaScript, every non-empty string is truthy. `Boolean("false")` returns `true`; check `typeof` and the actual boolean value.

**Q3.** Does `JSON.parse()` validate schemas?

**Answer:** No. It only parses JSON syntax and can return an object, array, string, number, boolean, or `null`.

**Q4.** Why is `typeof value === 'object'` insufficient?

**Answer:** `null` and arrays also have `typeof` equal to `"object"`. Exclude `null`, use `Array.isArray`, and check record structure.

**Q5.** Why is `innerHTML` a dangerous sink for plain strings?

**Answer:** `innerHTML` parses strings into markup. Attacker-controlled data can create dangerous elements/attributes and DOM XSS; use `textContent` when plain text is needed.

**Q6.** Does Trusted Types sanitize HTML automatically?

**Answer:** No. Trusted Types forces supported sinks to accept values created through a policy; the policy itself must perform proper sanitization/validation.

**Q7.** Why should URLs not be validated with `startsWith()`?

**Answer:** URL strings can contain deceptive userinfo, ports, schemes, or hostnames. Parse with the URL API and then check exact `protocol` and `origin`.

**Q8.** Is browser-sent upload `Content-Type` trustworthy?

**Answer:** No. Clients can spoof MIME types; servers need allowlists, signature checks, and appropriate parsers with resource limits.

**Q9.** What must `postMessage` check?

**Answer:** `event.origin`, `event.source`, and the schema of `event.data`. Checking origin alone does not verify message types or contents.

**Q10.** Do TypeScript assertions validate runtime JSON?

**Answer:** No. Assertions are stripped during compilation; network data requires runtime validation before use.

## 15. Type confusion prevention checklist

### Input and runtime types

- [ ] Identify the data source and parser for every input.
- [ ] Do not use truthiness as validation for booleans.
- [ ] Prefer strict equality over loose equality in security logic.
- [ ] Distinguish `null`, missing, `undefined`, and empty strings.
- [ ] Check objects, arrays, and primitives explicitly.
- [ ] Check numeric ranges, string lengths, and enums.
- [ ] Runtime-validate JSON, `postMessage`, storage, and file metadata.
- [ ] Never treat TypeScript assertions as runtime checks.

### DOM, URLs, and browser

- [ ] Use `textContent` for plain text.
- [ ] Never pass untrusted data to `innerHTML`/`document.write`/`eval`.
- [ ] If rich HTML is required, use a maintained sanitizer and allowlist.
- [ ] Enable Trusted Types enforcement where supported by target browsers.
- [ ] Parse URLs using the URL API.
- [ ] Allowlist schemes and origins; reject unnecessary userinfo.
- [ ] Check `origin` and `source` on `postMessage`.
- [ ] Validate `event.data` schema before modifying DOM/state.

### MIME, files, and server

- [ ] Send accurate `Content-Type` per resource.
- [ ] Enable `X-Content-Type-Options: nosniff`.
- [ ] Never trust client-sent filenames, extensions, or MIME types.
- [ ] Use format allowlists and check signatures alongside parsers.
- [ ] Limit size and resources when parsing files.
- [ ] Isolate uploaded content on a separate origin/site.
- [ ] Use appropriate `Content-Disposition` when serving files.
- [ ] Server validates schema and authorization on every request.

### Testing and operations

- [ ] Test wrong types, `null`, arrays, missing fields, and edge values.
- [ ] Test URL schemes/origins and deceptive hostnames.
- [ ] Test MIME/body mismatches against target browsers.
- [ ] Test messages from unexpected origins and sources.
- [ ] Review all conversions occurring after validation.
- [ ] Log errors by data type without logging secrets.
- [ ] Run regression tests when changing schemas or dependencies.

**Key takeaway:** Compile-time type safety does not protect runtime data boundaries. Validate exact types where data enters, preserve semantics across serialization, and select parsers and sinks matching the intended purpose. Browsers may apply MIME sniffing, URL handling, and DOM parsing according to their own rules; applications must maintain clear boundaries between data, markup, URLs, and code.

## References

- [WHATWG — MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/)
- [WHATWG — HTML Standard: DOM parsing and scripting](https://html.spec.whatwg.org/)
- [WHATWG — URL Standard](https://url.spec.whatwg.org/)
- [MDN — MIME type verification](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/MIME_types)
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html)
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html)
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API)
- [MDN — URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL)
