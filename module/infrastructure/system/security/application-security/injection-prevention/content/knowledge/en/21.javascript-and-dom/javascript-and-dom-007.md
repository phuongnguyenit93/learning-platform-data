# Script URL: preventing untrusted data from becoming JavaScript code via URLs

## 1. What is a Script URL and why is it dangerous?

In web applications, a **URL** normally points to a document or resource for the browser to fetch. However, there are contexts where a URL determines **which JavaScript code will execute**. When untrusted input enters those contexts without proper constraints, the application can introduce XSS or an unintended code execution path.

The term **Script URL** in this lesson must be understood in **two important yet distinct scenarios**:

1. **URLs using the `javascript:` scheme**: in browser-supported navigation contexts, everything after the scheme can be interpreted as JavaScript code rather than a normal web address.
2. **URLs pointing to script-containing resources**: e.g., the `src` attribute of `<script>`, dynamic `import()`, or a Worker creation URL. If an application lets external parties freely pick the code source, it can load and run untrusted code with the capabilities of the corresponding execution environment.

Example of a link with a special scheme:

~~~html
<!-- Illustrative mechanism example: never use this link pattern in apps. -->
<a href="javascript:console.log('demo')">Open</a>
~~~

This is **not** a normal `https://` link. In supported navigation contexts, the browser can interpret the part after `javascript:` as script, depending on security policies and browser behavior.

Second example:

~~~html
<!-- Fixed app-controlled script source: valid model. -->
<script src="/static/js/profile.js" defer></script>

<!-- NOT RECOMMENDED: client decides address of loaded code. -->
<script src="{{ user_supplied_script_url }}"></script>
~~~

In the second line, HTML attribute encoding only keeps the value inside quotes; it **cannot answer whether that JavaScript source is trustworthy to execute**.

The lesson **"Script URL"** belongs to the **"JavaScript and DOM"** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax, including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. Here, the boundary is **URL data → URL parser → navigation or JavaScript code loading**.

**Core principle:** do not treat a URL as a harmless text string merely because it was placed into an escaped HTML attribute or assigned via a DOM API. Identify **what the browser will use this URL for**, then apply a dedicated policy for the exact sink.

### Goals after this lesson

1. Understand the difference between `javascript:` navigation URLs and URLs loading JavaScript files.
2. Identify DOM sinks such as `a.href`, `location.assign`, `script.src`, dynamic `import()`, and Worker URLs.
3. Distinguish **HTML attribute encoding**, **URL component encoding**, **URL parsing/validation**, and **script-source authorization**.
4. Apply URL policies with **allowlists of schemes, hosts/origins, paths, and purposes**, rather than keyword denylists.
5. Apply safe patterns in JavaScript/TypeScript, React/Vue, and server templates.
6. Understand the supporting roles of Content Security Policy (CSP), Subresource Integrity (SRI), and Trusted Types.
7. Design tests confirming URLs cannot become unintended code or script sources.

## 2. Two kinds of script URLs that must not be confused

| Case | Example | Who interprets? | What to prevent |
| --- | --- | --- | --- |
| **JavaScript URL** | `javascript:...` in link/navigation | Browser in supported navigation contexts | User string becoming code running in the page |
| **Script resource URL** | `<script src="https://...">` | Browser fetches resource and executes as script if permitted | User URL picking untrusted code source |
| **Module specifier** | `import(url)` | Module loader / bundler / browser | User picking module to load and run |
| **Worker script URL** | `new Worker(url)` | Worker loader | Unapproved worker code |
| **Normal URL** | `https://docs.example.org/help` in `href` | Navigation/network stack | Off-policy scheme/destination, open redirect/phishing |
| **Text URL** | URL displayed via `textContent` | No code execution since it is text | Avoid turning text into active sink later |

The same string can have different impacts depending on **where it is used**. For example, putting `javascript:...` into `textContent` only displays literal characters. Putting that string into a user-activated `href` is a completely different situation.

**Not every API accepting a URL executes JavaScript URLs.** Sinks like `img.src`, `fetch()`, or `link.href` have different mechanisms, limits, and policies. Never infer that a payload active in `a.href` behaves identically across all attributes or browser versions.

## 3. Trust boundary model

~~~mermaid
flowchart TD
    A["Input: URL from request,<br/>DB, CMS, webhook, AI"] --> B["Parse schema + business intent"]
    B --> C{"Where is the URL used?"}
    C --> D["Display as text"]
    C --> E["Navigation: href / location"]
    C --> F["Code loading: script.src,<br/>import(), Worker"]
    D --> G["textContent / safe text binding"]
    E --> H["URL parser + allowlist<br/>scheme/origin/route"]
    F --> I["Server-controlled module/script ID<br/>mapping -> trusted asset"]
    H --> J["HTML attribute / DOM binding"]
    I --> K["Script loader + CSP/SRI<br/>per deployment"]
    J --> L["Browser navigation"]
    K --> M["JavaScript execution"]
    N["Authorization, source integrity,<br/>least privilege, tests"] -.-> H
    N -.-> I
~~~

Good design explicitly identifies the **action type** before accepting data:

- **View document**: user selects `document_id`, server builds an allowed document route.
- **Open help link**: user selects a `help_topic` in an enum; application maps to an approved URL.
- **Load report feature**: user selects `feature=reports`; code maps to a pre-built module.
- **Include third-party script**: only deployment workflows or privileged admins can change script sources, with integrity and vendor risk checks.

Do not use a single generic `url` field for navigation, script loading, iframe embedding, and opening documents when each sink has different trust requirements.

## 4. Mechanism of the javascript: scheme

Normal URLs include **schemes** like `https:`, `http:`, or `mailto:`. The `javascript:` scheme carries special meaning in supported navigation contexts: the remainder is interpreted as JavaScript code rather than performing a standard HTTPS request.

Harmless illustrative example:

~~~text
https://docs.example.org/guides/start
javascript:console.log('demo')
~~~

The first line points to an HTTPS resource. The second line carries **a code snippet** under a special scheme. If an app lets clients supply arbitrary URLs and puts the raw string into an activatable link, the client can select a behavior outside the goal of "opening a page".

### 4.1. Anti-pattern example

~~~javascript
function renderUserLinkUnsafe(container, rawUrl) {
  const link = document.createElement("a");
  link.textContent = "Open document";

  // Wrong per URL policy: DOM API does not automatically reject dangerous schemes.
  link.href = rawUrl;

  container.replaceChildren(link);
}
~~~

This function **avoids HTML string concatenation**, reducing attribute breakout risk. Yet assigning `link.href = rawUrl` **does not ensure `rawUrl` is a safe navigation URL**. If an external source controls the scheme, the application can place a script URL into a navigation sink.

### 4.2. Browser support and CSP affect behavior

Exact behavior of `javascript:` depends on navigation sink type, trigger situation, CSP policies, and browser implementation. A proper CSP can prevent execution of some JavaScript URLs, yet the presence of CSP is no excuse to skip validation.

**The root control is excluding `javascript:` from permitted navigation URLs**, except in extremely specialized systems with a purpose-built trust model. Standard business apps should use code-controlled event handlers instead of `javascript:` links.

### 4.3. Do not use javascript: as a "button"

Legacy code sometimes has:

~~~html
<!-- Legacy anti-pattern: using javascript: to represent an action. -->
<a href="javascript:void(0)">Save</a>
~~~

A better approach uses an element expressing proper semantics:

~~~html
<button id="save-button" type="button">Save</button>
~~~

And:

~~~javascript
document.getElementById("save-button").addEventListener(
  "click",
  () => saveThroughAuthorizedApi()
);
~~~

`saveThroughAuthorizedApi` is an illustrative app function; the backend API must authenticate and authorize the action. This approach **separates JavaScript behavior from URLs**, simplifying CSP, accessibility, and testing.

## 5. Why does HTML attribute encoding not stop javascript: URLs?

Suppose a template:

~~~html
<a href="{{ link_from_database }}">Open link</a>
~~~

With a template engine enabling HTML autoescaping, quotes or markup characters inside `link_from_database` may be encoded so they cannot break out of the `href` attribute. Yet if the value is `javascript:...`, the HTML encoder **does not know the app intends to permit only `https:` URLs**.

Distinguish three layers:

| Layer | Question | Example controls |
| --- | --- | --- |
| **HTML attribute encoding** | Does the value alter tag/attribute structure? | Quote value + autoescape or attribute encoder |
| **URL policy/validation** | Are scheme, host, route, and purpose permitted? | URL parser + allowlist |
| **Authorization/source policy** | Is the user permitted to open or execute this resource? | Resource ID or script ID checks |

For example, if `rawUrl` enters `href`:

1. Parse/validate URL per policy.
2. Retrieve the accepted URL value.
3. Pass into `href` via safe template/DOM binding.
4. When the URL leads to a protected resource, the target endpoint must still check authorization.

**URL validation does not replace HTML encoding, and HTML encoding does not replace URL validation.**

## 6. URL parser and canonicalization: inspect values after parsing

A common mistake is checking raw strings with a simplistic expression:

~~~javascript
// NOT RECOMMENDED: raw string check is too weak.
if (!rawUrl.toLowerCase().includes("javascript:")) {
  link.href = rawUrl;
}
~~~

This is a **denylist**. It fails to define genuinely permitted schemes, fails to block all encoding/whitespace variants, and can pass URLs that do not meet product requirements.

Sources of discrepancy to consider:

- Scheme names must not be handled via literal case-sensitive comparisons.
- URLs/HTML may undergo entity decoding or percent-encoding across different layers.
- URL parsers have normalization rules for dots, slashes, and control characters.
- Relative URLs resolve against a **base URL**; strings starting with `//` can point to another host.
- Strings resembling a trusted host may actually put that host in the path or userinfo.
- An initially accepted URL may redirect elsewhere.

### 6.1. Prefer scheme allowlisting

For external navigation links, permit only `https:` if the app requires no other schemes. For internal routes, it is best to build paths from resource IDs **whose permissions are verified by the backend**. There is no need to support `javascript:`, `data:`, `file:`, or arbitrary schemes.

Example policy for a public documentation site with a fixed host:

~~~javascript
const DOCS_HOST = "docs.example.org";

function validateDocsUrl(raw) {
  if (typeof raw !== "string" || raw.length === 0 ||
      raw.length > 2048 || raw !== raw.trim()) {
    throw new Error("Invalid URL input");
  }

  // Reject ASCII control chars before URL parser normalization.
  if (/[\u0000-\u001f\u007f]/u.test(raw)) {
    throw new Error("Control characters are not allowed");
  }

  let url;
  try {
    // No base provided: this example accepts absolute URLs only.
    url = new URL(raw);
  } catch {
    throw new Error("Invalid URL syntax");
  }

  if (url.protocol !== "https:") {
    throw new Error("Unsupported URL scheme");
  }
  if (url.hostname !== DOCS_HOST || url.port !== "") {
    throw new Error("Unsupported URL host/port");
  }
  if (url.username || url.password) {
    throw new Error("URL userinfo is not allowed");
  }
  if (!url.pathname.startsWith("/guides/")) {
    throw new Error("Unsupported document route");
  }

  return url.href;
}
~~~

**Scope of example:** this is solely a **URL policy for displaying documentation links**, not a universal safety validator for SSRF, `fetch`, iframes, or script loading. It must not be reused for `script.src` because **JavaScript sources have stricter trust requirements than an HTTPS link**.

For services with canonicalization differences between backend and browser, test against the system's actual URL parser. Path prefixes like `/guides/` are simple business filters; when protecting privileged resources, it is better for the server to construct URLs from **IDs and fixed routes**, with endpoints checking permissions.

### 6.2. Do not compare hostnames with arbitrary includes/endsWith

~~~javascript
// Wrong: a spoofed host can contain the trusted name as a substring.
if (rawUrl.includes("example.org")) {
  link.href = rawUrl;
}
~~~

Also avoid `endsWith("example.org")` without understanding domain label boundaries: a different domain can share the same character suffix. When subdomains must be permitted, use proper logic for **exact host or dot-separated label**, and only within a defined trust model.

A product needing only to open `docs.example.org` should use **exact host equality**, not all subdomains.

### 6.3. Do not use regex to replicate a full URL parser

URLs have complex interactions among scheme, authority, userinfo, host, port, path, fragment, and encoding. Use `new URL(...)` or your runtime's standard URL parser, then inspect **parsed fields**. Regex can help constrain ID/slug fields, yet short regexes should not serve as general-purpose URL parsers.

## 7. Building internal URLs from IDs instead of accepting a URL

If the feature is "open the user's document", the client should send `document_id`, not a self-selected `href`.

~~~json
{
  "document_id": "doc_123"
}
~~~

Backend checks actor/tenant and generates the internal route:

~~~python
from urllib.parse import quote

def document_path(actor, document_id, repository):
    if type(document_id) is not str:
        raise ValueError("Invalid document ID")
    if not 1 <= len(document_id) <= 64:
        raise ValueError("Invalid document ID")
    if not document_id.isascii() or not (
        document_id.replace("_", "").isalnum()
    ):
        raise ValueError("Invalid document ID")

    # Illustrative business interface: must verify tenant/owner.
    repository.require_can_view(actor, document_id)

    return "/documents/" + quote(document_id, safe="")
~~~

In the server template:

~~~html
<a href="{{ document_path }}">View document</a>
~~~

- `document_path` is a server-generated route without arbitrary schemes.
- The template engine must enable HTML autoescaping to protect quoted attributes.
- The `/documents/...` endpoint must still verify permissions on incoming requests.
- `require_can_view` is an illustrative helper; implement according to real data sources and policies.

**Do not treat an unpredictable route as authorization.** Script URL policy and object-level authorization are two separate controls.

## 8. Using DOM APIs properly when links must be created

~~~javascript
function createTrustedDocsLink(rawUrl, textLabel) {
  const approvedUrl = validateDocsUrl(rawUrl);

  const a = document.createElement("a");
  a.href = approvedUrl; // Passed URL policy.
  a.textContent = String(textLabel);
  a.rel = "noopener noreferrer";
  return a;
}
~~~

This function uses DOM APIs instead of building HTML source via string concatenation. `textContent` keeps the label as data; `href` receives a policy-approved URL.

### 8.1. DOM APIs do not replace URL policy

~~~javascript
// Sufficient to prevent HTML-string breakout, yet INSUFFICIENT for URL schemes.
anchor.setAttribute("href", userInput);
anchor.href = userInput;
window.location.assign(userInput);
~~~

All three can introduce unintended URLs into a **navigation sink**. The API not calling `innerHTML` does not make a URL trustworthy.

### 8.2. Real links vs action buttons

- **Navigation**: use `<a href="...">` with approved URLs.
- **In-page actions**: use `<button>` and code-defined handlers.
- **Server-side actions**: call authenticated/authorized APIs; never stuff commands or tokens into JavaScript URLs.

Do not use `javascript:void(0)` in place of a button; it mixes action and navigation semantics.

## 9. Script resource URL: script tag src is a code source

For:

~~~html
<script src="/static/js/app.js" defer></script>
~~~

The URL points to a **resource the browser will fetch and execute as JavaScript** if environmental controls allow. This is a different trust boundary from a help link: script contents are allowed to run in page context, not merely display.

### 9.1. Anti-pattern: letting the client pick the script source

~~~javascript
// NOT RECOMMENDED: request/DB/CMS value decides which code will execute.
function loadScriptUnsafe(rawScriptUrl) {
  const script = document.createElement("script");
  script.src = rawScriptUrl;
  document.head.appendChild(script);
}
~~~

Even though `script.src` is assigned via a DOM property without breaking HTML attributes, it can load code from a source the application did not approve. A URL starting with `https:` is **insufficient** to permit running code.

### 9.2. Impact of unintended scripts

A script loaded in the page can hold substantial capabilities in that **origin and context**: reading/modifying the DOM, calling same-origin APIs under browser privileges, manipulating page state, or sending network requests within browser policy limits. Cookie access depends on `HttpOnly`, `SameSite`, CSP, and other settings, yet an untrusted script on a page remains a serious issue.

**HTTPS only encrypts/verifies the channel and identifies the host via TLS**; it does not prove that code served by that host is authorized by the application to run.

## 10. Allowing scripts via IDs and fixed mappings

Instead of accepting arbitrary script URLs, the application should accept a **feature ID** mapped to an asset inside the build or an approved deployment source:

~~~javascript
const SCRIPT_ASSETS = Object.freeze({
  charts: "/static/js/charts-v3.js",
  tables: "/static/js/tables-v2.js",
});

function loadApprovedFeature(featureKey) {
  if (typeof featureKey !== "string" ||
      !Object.prototype.hasOwnProperty.call(
        SCRIPT_ASSETS, featureKey
      )) {
    throw new Error("Unsupported feature");
  }

  const script = document.createElement("script");
  script.src = SCRIPT_ASSETS[featureKey];
  script.async = true;
  document.head.appendChild(script);
}
~~~

Conditions:

- `SCRIPT_ASSETS` is a literal mapping managed by build/deployment.
- Users choose only among allowed features, **never choosing URLs**.
- If a feature has separate privileges, verify authorization before loading/initializing and keep enforcing on backend APIs.
- All JavaScript files in the mapping must come from trusted sources, protected from unintended uploads/modifications.
- Handle duplicate loading, lifecycle, errors, and resource limits in real applications.

**Never dynamically expand the mapping by reading filenames from an upload folder or customer-editable CMS table.** A mapping is safe only if **its entries are genuinely trusted**.

### 10.1. Dynamic module imports

Not recommended:

~~~javascript
// ANTI-PATTERN: request determines module URL/specifier.
async function loadModuleUnsafe(userSelectedModule) {
  return import(userSelectedModule);
}
~~~

Depending on bundler/runtime, dynamic imports may be constrained by build or loader, yet default constraints should not be treated as a **code-source security policy**.

A better approach maps to fixed import expressions:

~~~javascript
const FEATURE_LOADERS = Object.freeze({
  charts: () => import("./features/charts.js"),
  tables: () => import("./features/tables.js"),
});

async function loadFeature(featureKey) {
  if (!Object.prototype.hasOwnProperty.call(
    FEATURE_LOADERS, featureKey
  )) {
    throw new Error("Unsupported feature");
  }

  return FEATURE_LOADERS[featureKey]();
}
~~~

An untrusted `featureKey` may only pick **an already-permitted capability**, never becoming a code URL/specifier.

## 11. Worker and Service Worker URLs are also code-loading sinks

APIs such as:

~~~javascript
new Worker("/static/workers/report-worker.js");
navigator.serviceWorker.register("/service-worker.js");
~~~

involve **JavaScript code** executing in distinct environments and privilege contexts. Specifying a URL does not equate to "opening a link".

### 11.1. Never let external input choose worker scripts

~~~javascript
// NOT RECOMMENDED: user picks worker script URL.
const worker = new Worker(userProvidedWorkerUrl);
~~~

A Worker has a different environment from window/DOM, yet can still process data, run logic, and issue network requests per applicable policy. Service Workers also carry unique registration/scope and lifecycle mechanics and must be managed as part of application code.

**Good policy:** Worker/Service Worker script URLs are deployment-approved assets. Users choose business tasks, never executable code.

### 11.2. Do not confuse worker messages with worker source

Data sent via `worker.postMessage(data)` can be **data messages** if the worker parses them through an explicit schema. It differs from `new Worker(data)` receiving a user-controlled script URL. However, if the worker internally runs `eval` or dynamic `import()` on received data, the code/data boundary breaks at the downstream layer.

## 12. data:, blob:, and special URL schemes

`javascript:` is not the only scheme worth attention. Other schemes can represent or reference content:

| Scheme | High-level characteristics | Policy |
| --- | --- | --- |
| `https:` | Resource transmitted over TLS | Allow only origin/path per purpose; **never auto-trust scripts** |
| `http:` | Lacks TLS protection like HTTPS | Usually disallowed for links/code loading in sensitive environments |
| `javascript:` | Code in supported navigation contexts | Reject in URLs from external sources |
| `data:` | Content embedded directly in URL | Disallow arbitrary URLs; can hold active content in some sinks |
| `blob:` | URL pointing to a Blob in browser context | Do not treat as trusted code merely because app created the URL |
| `file:` | Tied to local filesystem in some environments | Never let users navigate/load scripts via this |
| `mailto:` / `tel:` | Mail/phone-specific actions | Allow only if business requires; validate separately |
| Unknown schemes | Custom protocol handlers or browser/OS schemes | Deny by default |

`data:` and `blob:` do not **automatically equate** to script execution in every sink. Impact depends on the URL consumer, resource type, CSP, and browser. The right principle is **never accepting arbitrary user URLs and assuming all schemes are fine**, especially at code-loading sites.

### 12.1. Blob URLs are not a trust guarantee

For example, a system creating a Blob URL for a file download can be completely valid. Yet if the same API is used to create **script source from user text** and load/execute it, the content remains untrusted code. Controls must be based on **content provenance, execution privileges, and sink**, not just scheme.

### 12.2. Data URLs are not just an encoded string

`data:` content can carry MIME types and payloads; execution varies by embedding context. A `data:` URL may help for controlled internal images/assets, yet should not be broadened to "allow data URLs in all links or script sinks".

**Separate policies by purpose:** image previews, navigation URLs, script sources, and iframes must not share a single scheme list.

## 13. URL content may be transformed across multiple layers

When a URL sits in HTML source, multiple layers may participate:

~~~text
Request URL/JSON
   -> server parse & validate
   -> template render
   -> HTML entity encoding
   -> browser HTML parser (entity decoding)
   -> DOM attribute/property
   -> URL parser / navigation or script loader
~~~

If the backend checks only the **raw string** while the browser receives a **decoded or reassembled value**, the security decision may not match the value actually used.

### 13.1. Encoding interaction between HTML and URLs

A string in a template can represent characters using HTML entities. The HTML parser decodes entities before handing the attribute to the URL consumer. Therefore:

- Do not enforce URL security via raw substring checks in HTML source.
- Do not write a custom HTML decoder and assume all URLs are equivalent.
- Do not pass a URL through two template rounds or an extra `innerHTML` pass.
- Verify scheme and origin on the **URL object parsed per the target environment's contract**.

### 13.2. Avoid validating first and transforming later

If an app validates a URL and then:

- calls `decodeURIComponent` again,
- concatenates ambiguous prefixes/suffixes,
- trims/normalizes differently,
- reads the URL from DOM and re-serializes as HTML,
- writes into another field with new URL parsing rules,

then the data **used after validation may no longer match what was checked**. Validation must apply to the final representation or directly used URL object, without arbitrary transformations after approval.

### 13.3. Never use a single "escape URL" function for every sink

`encodeURIComponent` is useful for encoding **components** such as query parameter values or a server-inserted path segment. It is not a `javascript:` checker and should not be applied blindly across an entire URL before determining scheme, origin, and semantics.

**URL parsing/validation** and **HTML output encoding** are two different steps; their order and enforcement points must be explicit.

## 14. HTTPS script sources require stronger trust policies than ordinary links

An app may allow documentation links to many websites, yet **script sources** must meet stricter standards:

- Assets belonging to the app's build or a controlled CDN.
- Script content is reviewed/versioned, never overwritable by user uploads.
- Specific origins/paths permitted.
- Controls over dependencies, releases, and script source changes.
- Appropriate Content Security Policy, considering Subresource Integrity for fixed external files.
- Restricting inline scripts and unintended dynamic script creation.
- Controls to detect supply-chain compromise.

### 14.1. Why is a valid CDN URL still insufficient?

If code receives:

~~~json
{"script_url": "https://cdn.example.org/user-chosen.js"}
~~~

and checks only that hostname equals `cdn.example.org`, that still does not prove **that path points only to an organization-approved script**. A CDN may host multiple tenants or permit content uploads. If a host can serve JavaScript controlled by other users, **a host allowlist can be too broad**.

The solution is usually **fixed asset mapping, version/hash pinning, and write permissions on storage**, rather than authorizing any script on the same hostname.

### 14.2. SRI for fixed external resources

Subresource Integrity (SRI) lets browsers verify the content hash of a subresource before using it under supported conditions:

~~~html
<!-- Hash is a placeholder only: replace with real hash from trusted pipeline. -->
<script
  src="https://static.example.org/lib/example.min.js"
  integrity="sha384-BASE64_HASH_FROM_BUILD_PIPELINE"
  crossorigin="anonymous"
  defer
></script>
~~~

This snippet is a **configuration template**, not containing a valid usable hash. For cross-origin resources, SRI generally requires proper CORS; check documentation and server responses.

SRI is particularly useful for **version-pinned** scripts, yet does not justify letting clients supply arbitrary URLs/hashes or solve all supply-chain risks. Hashes and script URLs must be managed by a trusted build/release pipeline.

## 15. CSP: an impact-reduction layer, not a replacement for URL policy

**Content Security Policy** can restrict script sources, inline scripts, and many resource loads. A proper policy can prevent JavaScript URLs or unlisted scripts from executing in many situations.

Illustrative directional example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

This is a **conceptual example**, not a complete production CSP. Real apps must consider nonces/hashes, module scripts, dynamic loads, third-party dependencies, report-only mode, and compatibility.

### 15.1. Do not assume `script-src 'self'` is always sufficient

If the application's own origin allows uploading JavaScript/HTML files that can be served as scripts, `'self'` may fail to distinguish **trusted application code** from **user-uploaded files**. Protect asset sources and configure origins/storage explicitly.

CSP also does not replace:

- Scheme/URL validation before creating links.
- Resource authorization.
- Protecting content integrity of permitted scripts.
- Controlling DOM sinks in application code.
- Correct output encoding in HTML.

### 15.2. Nonce, hash, and strict-dynamic

Modern apps may use **nonce/hash-based CSP** and `strict-dynamic` to govern script sources. This mechanism must be configured to match browsers and how the app loads scripts. Do not enable casually or assume every JS-created script will automatically be blocked/allowed under the same rules.

**CSP is defense in depth, not a reason to allow arbitrary URLs into code-loading sinks.**

## 16. Trusted Types: protecting some DOM code sinks

**Trusted Types** is a mechanism supported in certain browsers to restrict passing strings into sensitive DOM sinks. When configured/enforced properly, some locations require values created by a policy, such as `TrustedHTML`, `TrustedScript`, or `TrustedScriptURL`, depending on the sink.

Key points:

- `TrustedScriptURL` relates to places where script URLs are used per supported APIs/browsers.
- `TrustedHTML` relates to HTML injection sinks like `innerHTML` in supported environments.
- `TrustedScript` relates to corresponding script-content sinks.
- Trusted Types **do not automatically know which URLs are approved scripts**. Custom policies creating trusted values must still enforce **allowlists and review**.
- Browsers differ in support levels; server-side and code-side safeguards remain necessary.

### 16.1. Never create a policy that always returns input unchanged

A Trusted Types policy whose `TrustedScriptURL` creator performs no input check weakens the protective goal.

Instead of turning `rawUrl` into trusted just to avoid a `TypeError`, build a **mapping from feature ID to controlled assets**, and let the policy accept only those assets per contract.

### 16.2. Policy does not replace authorization

Even if a script URL is approved, a user is not necessarily authorized to enable every feature. Before activating a script/module, the system must verify business permissions; and backend APIs always verify permissions when called.

## 17. Framework bindings: React and Vue still need URL policy

React typically avoids creating raw HTML attributes from normal text, yet **framework escaping does not equate to validating all URLs**. Depending on version, frameworks may warn or block certain schemes, yet application security must not rely solely on default behaviors.

### 17.1. React: links with validated URLs

~~~jsx
function DocsLink({ rawUrl, label }) {
  let approvedUrl = null;

  try {
    approvedUrl = validateDocsUrl(rawUrl);
  } catch {
    return <span>Invalid link</span>;
  }

  return (
    <a href={approvedUrl} rel="noopener noreferrer">
      {label}
    </a>
  );
}
~~~

`validateDocsUrl` is the function from section 6. React data binding handles `label` content as text, yet **scheme/host policy must still be applied before creating the link**.

### 17.2. React: do not accept script URLs from arbitrary props

~~~jsx
// Not recommended if source comes from untrusted request/CMS:
// <script src={userSelectedScriptUrl} />
~~~

If the app needs to load a feature by role, use `FEATURE_LOADERS` with fixed module imports. Never expose a "load any script URL" component to external data.

### 17.3. Vue: bind a policy-checked value

~~~html
<template>
  <a :href="approvedDocsUrl" rel="noopener noreferrer">
    View document
  </a>
</template>
~~~

`approvedDocsUrl` must come from a trusted URL builder/validator. Never assume all schemes are allowed merely because `:href` is a data binding. Likewise, `v-html` is a separate HTML source sink; never use it with raw untrusted data.

## 18. Never build navigation URLs via unstructured concatenation

Some code manually concatenates URLs:

~~~javascript
// ANTI-PATTERN if pathOrUrl from external source is treated as full URL.
window.location.href = "/documents/" + userSuppliedPathOrUrl;
~~~

If `userSuppliedPathOrUrl` is an **arbitrary path fragment**, the app can still navigate to the wrong route, inject unintended queries/fragments, or link to unauthorized resources.

A better approach constructs URLs from validated components:

~~~javascript
function makeDocumentUrl(documentId) {
  if (typeof documentId !== "string" ||
      !/^[A-Za-z0-9_]{1,64}$/.test(documentId)) {
    throw new Error("Invalid document ID");
  }

  return "/documents/" + encodeURIComponent(documentId);
}
~~~

This function builds a **fixed relative route**, accepting no arbitrary schemes/hosts. Upon navigation, the backend still must verify the document belongs to the actor. `encodeURIComponent` is for **path segments**, not an authentication measure or universal URL allowlist.

### 18.1. Query parameters are also data

~~~javascript
function makeSearchUrl(term) {
  const url = new URL("/search", window.location.origin);
  url.searchParams.set("q", term);
  return url.pathname + url.search;
}
~~~

`URLSearchParams` encodes query values context-appropriately, avoiding manual query string concatenation. That does not replace input/length validation or backend query/injection controls.

## 19. Open redirect and Script URL: related yet distinct

An app may accept `return_url` after login. Allowing navigation to user-chosen URLs without policy introduces at least two risk classes:

1. **Dangerous URL schemes in navigation sinks**, such as `javascript:` where context/browser supports it.
2. **Open redirects** to external websites used to deceive users or disrupt authentication flows.

Blocking `javascript:` does not automatically fix open redirects. Conversely, blocking external domains while accepting any relative/special URL may still violate application policy.

### 19.1. Good pattern: return-to via enum or internal paths

~~~json
{"return_to": "orders"}
~~~

Backend mapping:

~~~python
RETURN_ROUTES = {
    "home": "/",
    "orders": "/orders",
    "profile": "/profile",
}

def safe_return_route(key):
    if type(key) is not str or key not in RETURN_ROUTES:
        return RETURN_ROUTES["home"]
    return RETURN_ROUTES[key]
~~~

This avoids **arbitrary URL parsing**, fitting when the product has only a few navigation targets. For OAuth/OIDC redirect URIs, also follow strict registered redirect URI rules per protocol; never apply a loose URL check.

## 20. Dynamic script sources in CMS, analytics, and tag managers

A common feature lets admins configure analytics pixels, tags, or vendor scripts.

### 20.1. Why is this a privileged operation?

Allowing an external script to run on a page grants that code capabilities inside the website's context. Therefore:

- Never let ordinary users or public CMS inputs control `script.src`.
- Distinguish **approved analytics vendor IDs** from arbitrary URLs.
- Identify who is responsible for approving code sources, which pages scripts may run on, and consent/privacy conditions.
- Configure CSP and versioning/SRI where appropriate.
- Restrict where scripts appear; consider isolation if main DOM access is unnecessary.
- Maintain a rapid revocation mechanism if a vendor is compromised.

### 20.2. Avoid "script URL in database = trusted"

Data in a DB can come from imports, support tooling, or a compromised account. When a URL string is read from the DB and assigned to `script.src`, it is **input with execution capability**, not mere text configuration. Ensure provenance, write permissions, validation, and approval workflows for that data.

## 21. Unit tests: javascript: must be rejected

Validators can be tested without running any JavaScript URLs.

Node.js test runner example:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function validateDocsUrl(raw) {
  if (typeof raw !== "string" || raw.length === 0 ||
      raw.length > 2048 || raw !== raw.trim() ||
      /[\u0000-\u001f\u007f]/u.test(raw)) {
    throw new Error("Invalid URL input");
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new Error("Invalid URL syntax");
  }

  if (url.protocol !== "https:" ||
      url.hostname !== "docs.example.org" ||
      url.port !== "" ||
      url.username || url.password ||
      !url.pathname.startsWith("/guides/")) {
    throw new Error("URL not allowed");
  }

  return url.href;
}

test("accepts an approved documentation URL", () => {
  assert.equal(
    validateDocsUrl("https://docs.example.org/guides/start"),
    "https://docs.example.org/guides/start"
  );
});

test("rejects JavaScript scheme", () => {
  assert.throws(() => validateDocsUrl(
    "javascript:console.log('test')"
  ));
  assert.throws(() => validateDocsUrl(
    "JaVaScRiPt:console.log('test')"
  ));
});

test("rejects unsupported schemes and hosts", () => {
  for (const raw of [
    "data:text/plain,hello",
    "http://docs.example.org/guides/start",
    "https://docs.example.org.evil.test/guides/start",
    "https://docs.example.org@evil.test/guides/start",
    "https://other.example.org/guides/start",
  ]) {
    assert.throws(() => validateDocsUrl(raw));
  }
});

test("rejects whitespace and control characters", () => {
  assert.throws(() => validateDocsUrl(
    " https://docs.example.org/guides/start "
  ));
  assert.throws(() => validateDocsUrl(
    "https://docs.example.org/guides/start\n"
  ));
});

test("rejects arbitrary paths", () => {
  assert.throws(() => validateDocsUrl(
    "https://docs.example.org/admin"
  ));
});
~~~

The test above verifies **a single URL policy for documentation links**. It does not prove `script.src` sources are safe; that is **a different policy** needing separate tests via trusted asset mapping.

### 21.1. Notes on normalization testing

Additional cases to include:

- Uppercase/lowercase scheme and hostname variations.
- Relative URLs and URLs starting with `//`.
- Userinfo/ports.
- Paths with `.`, `..`, and percent-encoding variations.
- Control characters ignored/normalized by URL parsers.
- Inputs from browser-decoded HTML entities.
- Redirects on valid targets if policy requires preventing outbound navigation.

No destructive payloads are needed; simply assert the **final parsed URL** belongs strictly to the permitted set.

## 22. DOM test: links have no dangerous schemes

A browser integration test can build links using synthetic data and inspect attributes/URL properties in the DOM.

Playwright example, assuming the test app has a page with an input fixture:

~~~javascript
import { test, expect } from "@playwright/test";

test("documentation link uses the approved URL", async ({ page }) => {
  await page.goto("/test/docs-link");

  const link = page.locator("#docs-link");
  await expect(link).toHaveCount(1);

  // Test page must set approved URL through real code path.
  await expect(link).toHaveAttribute(
    "href",
    "https://docs.example.org/guides/start"
  );

  const protocol = await link.evaluate(
    (element) => new URL(element.href).protocol
  );
  expect(protocol).toBe("https:");
});
~~~

**Limitation:** this is a test skeleton requiring a fixture that actually passes data through the production validator and UI component. Verifying a hardcoded link on a page does not prove user requests are safely handled.

### 22.1. Negative input testing does not require clicking script URLs

In tests with rejected URLs, assert that the UI **creates no active link**, or switches to text/placeholder per contract. You do not need to click `javascript:...` to prove the validator works.

### 22.2. Testing script loading via allowlist

Another regression test should confirm:

1. Valid `featureKey` creates only `script.src` in the approved asset list.
2. `featureKey` missing from the map is rejected.
3. Raw URLs cannot be supplied to override asset paths.
4. No scripts load from upload/user-controlled sources.
5. CSP and SRI configs apply properly to actual scripts.
6. No backend API privileges are granted merely because a script loaded.

## 23. Sink-based testing matrix

| Sink/scenario | Input or condition | Invariant to confirm |
| --- | --- | --- |
| `a.href` | `javascript:...` | Rejected, creates no active link |
| `window.location` | Request-chosen URL | Scheme/origin/route policy applied before navigation |
| `a.href` | `https://docs.example.org/guides/x` | Permitted per exact link policy |
| `a.href` | Allowlist-lookalike host | Exact host check, no substrings |
| `a.href` | URL with userinfo | Not fooled by host placed in username |
| `href` in HTML template | URL with quotes/`&` | Attribute encoding and URL validation independent |
| `a.href` from DOM | `data:`/`file:` | Rejected if outside contract |
| `script.src` | URL from request | Never assigned directly |
| `script.src` | Allowlisted feature ID | Loads only fixed script asset |
| `import()` | Dynamic specifier from request | Never passed raw; uses fixed import mapping |
| `new Worker(url)` | External worker URL | Uses only app-controlled worker scripts |
| Service Worker register | User-modifiable URL | Rejected |
| `blob:` / `data:` | Arbitrary script source | Never treated as trusted code by scheme alone |
| CSP | Out-of-policy script | Blocked in supporting browsers per configuration |
| SRI | Script file unexpectedly modified | Integrity check catches mismatch within supported scope |
| Trusted Types | String to restricted script sink | Policy creates trusted values only from allowlist |
| `innerHTML` | Database URL concatenated into HTML | Never parsed raw; uses safe DOM APIs |
| Open redirect | Return URL pointing to unknown website | Only approved routes/origins permitted |
| Multi-tenant | Document URL belonging to another tenant | Backend denies access |
| Output reuse | Validated URL transformed afterward | Re-check final representation/canonicalization |
| Third-party CDN | Valid host yet user-upload path | Arbitrary scripts blocked from running |
| Framework binding | React/Vue `href` | App policy does not rely entirely on framework defaults |

## 24. Case study: documentation page and support widget

Suppose a learning portal displays a link to documentation and lets users enable a chart widget.

### 24.1. Initial design

Client sends:

~~~json
{
  "document_url": "any string",
  "widget_script_url": "any string"
}
~~~

Frontend:

~~~javascript
function applySettingsUnsafe(settings) {
  const a = document.getElementById("document-link");
  a.href = settings.document_url;

  const script = document.createElement("script");
  script.src = settings.widget_script_url;
  document.head.appendChild(script);
}
~~~

Problems:

- `document_url` can contain off-policy schemes or destinations.
- `widget_script_url` delegates selection of **code running in the page** to external data.
- Assigning via DOM APIs avoids breaking HTML attributes, yet enforces no URL policy.
- No authorization checks for viewing the document or enabling the widget.
- If settings are saved in the DB, the bug can become **stored/second-order injection**.

### 24.2. Safer design

Client sends only **business IDs**:

~~~json
{
  "document_id": "doc_123",
  "widget": "charts"
}
~~~

Server:

1. Authenticate actor and tenant.
2. Verify `document_id` belongs to actor's permissions.
3. Construct internal path using fixed route/ID.
4. Check `widget` belongs to features the actor is authorized to use.
5. Return schema-bound data structure **containing no raw script URL**.

Frontend:

~~~javascript
const WIDGETS = Object.freeze({
  charts: () => import("./widgets/charts.js"),
  none: async () => null,
});

async function renderApprovedSettings(settings) {
  const link = document.getElementById("document-link");
  link.href = makeDocumentUrl(settings.document_id);
  link.textContent = "Open document";

  if (!Object.prototype.hasOwnProperty.call(
    WIDGETS, settings.widget
  )) {
    throw new Error("Unsupported widget");
  }

  await WIDGETS[settings.widget]();
}
~~~

`makeDocumentUrl` in section 18 only constructs the route; the backend still must verify permissions when the document is opened. Modules in `WIDGETS` are approved code sources, never fetched from request URL fields.

### 24.3. Test expectations

- `javascript:...` input is nowhere accepted as a document ID or navigation URL.
- Widget loads exact asset mapping without user-chosen script URLs.
- Tenant A actor cannot open tenant B documents.
- No new script tags point to hosts/paths outside trusted deployment sources.
- CSP/asset integrity operate per contract.
- Text and URLs are never extracted and concatenated back into raw HTML source.
- Errors never leak secrets/stack traces or cross-tenant data.

## 25. Common misconceptions

**"If the HTML attribute is autoescaped, `href` is definitely safe."** No. Autoescaping prevents attribute breakout, not the `javascript:` scheme or an out-of-policy navigation destination.

**"`link.href = userValue` is safe because `innerHTML` is not used."** No. DOM property binding avoids HTML serialization injection, yet still accepts a URL with distinct semantics.

**"Anything starting with https can be used as a script source."** No. External scripts must be trusted/approved at the asset/content level, not solely by TLS scheme.

**"Denylisting the string `javascript:` is enough."** No. It fails to define permitted schemes and breaks under normalization/parsing. Use a URL parser + allowlist.

**"CSP replaces URL validation."** No. CSP is defense in depth, dependent on configuration and browsers. URL policy remains the application's responsibility.

**"Enabling Trusted Types makes every script URL trustworthy."** No. Trusted Types policies can be overly broad; the policy itself must restrict code sources and actions.

**"`blob:` is always safe because the page created it."** No. If Blob contents or URL selection are influenced by external data, the code source remains untrusted.

**"`data:` is just an encoding format."** No. Depending on the sink, data URLs can represent active resources; policy must decide by context.

**"Letting users pick a JavaScript module is the same as picking a document link."** No. An imported module is **executed code**, requiring stricter controls than a navigation link.

**"Blocking `javascript:` fixes all XSS."** No. XSS also includes `innerHTML`, event handlers, script insertion, unsafe templates, and many other sinks. Review all data-to-code paths.

**"A script URL already in the database is trusted."** No. DB data may be entered/edited by lower-privileged actors. Trust must rely on provenance and write/approval permissions.

**"A same-origin URL needs no path checking."** No. If the same origin has untrusted upload areas or endpoints not meant to serve scripts, origin equality can be too broad.

**"Users cannot see the link/script tag, so it is not exploitable."** No. DOM/JS API data can be triggered by page logic, background jobs, or other interactions. Maintain privilege boundaries even when UI is hidden.

## 26. Code review checklist

1. **URL source:** Does the string come from HTTP, webhooks, database, CMS, file imports, query parameters, or AI output?
2. **Exact sink:** `a.href`, `location.assign`, `script.src`, `import()`, `Worker`, iframe, image, or text?
3. **Are navigation and code loading separated?** Do they avoid sharing one URL allowlist?
4. **URL policy:** Are scheme, origin/host, port, path, and purpose defined per operation?
5. **Parsed URL:** Is a standard URL parser used instead of `includes`/regex denylists on raw strings?
6. **Canonicalization:** Is there post-validation decoding/normalization/trimming, or parser discrepancies between backend and browser?
7. **Special schemes:** Are `javascript:`, `data:`, `blob:`, `file:`, or unknown protocols rejected per contract?
8. **Internal links:** Can resource IDs be accepted to build fixed routes instead of arbitrary URLs?
9. **Object authorization:** Does the backend verify tenant/owner/role on creation and when opening resources?
10. **HTML output:** Quoted attr + autoescape/DOM binding; no raw HTML source?
11. **Actions:** Are `javascript:` anchors replaced by `button` + trusted event handlers?
12. **Script loading:** Does any raw URL from client/CMS/DB reach `script.src` or dynamic `import()`?
13. **Asset integrity:** Are trusted scripts pinned/versioned and kept out of user upload zones?
14. **Workers:** Are Worker/Service Worker scripts chosen solely by deployment?
15. **CSP:** Are `script-src`, nonces/hashes/`strict-dynamic`, `base-uri`/`object-src` properly configured and tested?
16. **SRI:** Do fixed cross-origin resources have proper `integrity`/`crossorigin` configurations?
17. **Trusted Types:** Do policies use strict allowlists without passing through raw strings?
18. **Frameworks:** Do React/Vue link bindings have dedicated URL validation rather than relying solely on defaults?
19. **Third-party integrations:** Do analytics/tag manager/script widgets have approval and revocation processes?
20. **Tests:** Are there cases for negative URLs, misleading hosts, normalization, userinfo, script feature mappings, and tenants?
21. **Observability:** Do URL logs redact secrets/tokens and avoid creating XSS in dashboards?
22. **Subsequent sinks:** If a URL/text is read back and reused in HTML, JS, shell, SQL, or agents, is it re-evaluated per the new context?

## 27. Practice exercises

### Exercise 1 — Two URLs, two trust levels

An endpoint receives `redirect_url` and `script_url` entered by the same user.

**Task:** explain why navigation URLs and script-loading URLs cannot share the same policy. Redesign the API using `return_to` and `feature_id` with server-managed mappings.

### Exercise 2 — HTML-escaped URL

A Jinja template has:

~~~html
<a href="{{ raw_url }}">Open</a>
~~~

Autoescape is enabled.

**Task:** explain which boundary it protects, which boundary remains exposed if `raw_url` has a `javascript:` scheme, and where checks must run prior to rendering.

### Exercise 3 — DOM API is not a validator

Code:

~~~javascript
const link = document.createElement("a");
link.href = userProvidedUrl;
~~~

**Task:** replace with a scheme/origin check or route builder from ID. Why is `createElement` insufficient to decide whether a URL is trustworthy?

### Exercise 4 — Dynamic import

A dashboard uses `import(request.query.module)` to enable charts.

**Task:** design a mapping from `charts`/`tables` to fixed import expressions; add role-based permissions and test module IDs outside the enum.

### Exercise 5 — Scripts from a CDN

A team wants to allow any `https://cdn.example.org/...` as `script.src` because the CDN uses HTTPS.

**Task:** analyze why hostname/HTTPS does not prove content trust, especially when the CDN hosts upload directories. Propose asset version pinning, build allowlists, CSP, SRI where applicable, and source-modification permissions.

### Exercise 6 — Stored configuration

An admin panel writes widget URLs to the database. Viewers do not edit URLs directly, yet a worker reads the config and injects `script.src`.

**Task:** analyze trust sources and config write permissions, second-order injection risk, and how to switch to approved widget IDs.

## 28. Summary

**Script URL** is a critical topic in **JavaScript and DOM** because a string looking like a resource address can become **executed code**. The `javascript:` scheme can carry code in certain navigation contexts; `script.src`, `import()`, Worker, or Service Worker URLs can select **which JavaScript source gets loaded and executed**. Both groups require a data–code boundary, yet **their privilege levels and permit policies must differ**.

For defense, use a **URL parser with scheme/origin/route allowlists** for navigation, prefer **resource IDs and fixed routes** over arbitrary URLs, and **map feature/module IDs to trusted script assets** for code-loading sinks. HTML attribute encoding and DOM APIs remain essential, yet do not replace URL policies or script provenance controls. CSP, SRI, and Trusted Types add impact reduction; they are effective only when code sources and policies are strictly managed.

The overarching principle throughout the Injection Prevention module remains: **every time data reaches a new interpreter, identify the sink, keep structure controlled by the trusted system, and verify privileges in that context**. A URL safely stored in SQL or properly encoded as an HTML attribute does not automatically become safe for JavaScript execution, shell, templates, XPath, or AI tools.
