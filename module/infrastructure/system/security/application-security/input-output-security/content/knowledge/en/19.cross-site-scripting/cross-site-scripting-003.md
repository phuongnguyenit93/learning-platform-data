# DOM XSS from client reading a source and using an unsafe sink

DOM-based Cross-Site Scripting (DOM XSS) occurs when browser-side JavaScript reads data that an attacker can control, processes it unsafely, and passes it into an API that causes the browser to interpret it as HTML, JavaScript, or a dangerous URL. The vulnerability can exist even when the server returns only a static HTML page and does not reflect input in the response. JavaScript on the page itself reads data from the URL, DOM, storage, or messages and passes that data into an unsafe sink.

Within `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **Cross-site scripting** chapter and focuses on the data flow from source to sink inside the browser. You must identify untrusted data sources, trace transformations, identify sinks that can interpret data as code, and choose APIs that are safe for the intended purpose. Server-side validation or encoding does not automatically protect a DOM XSS flow if the client later interprets the data as HTML or JavaScript.

## 1. How does DOM XSS differ from reflected or stored XSS?

XSS is a condition where untrusted content causes the browser to execute code in the application's origin or alter the page in a way that can harm users. It can be categorized by data path:

- **Reflected XSS:** input from a request is unsafely inserted by the server into the response; the browser receives a page containing dangerous content.
- **Stored XSS:** untrusted content is persisted and later unsafely rendered by the server or client to other users.
- **DOM XSS:** client-side JavaScript reads data from a source, transforms it, and passes it into a dangerous sink. The server does not necessarily insert that data into the HTML response.

These types can coexist in one application. A value stored in a database can be returned by an API and then passed by the client into `innerHTML`; this involves both stored data and an unsafe DOM sink. Vulnerability classifications help trace the data path, but remediation still requires addressing the source, transformation, and sink properly.

DOM XSS is often hard to detect by inspecting only the initial HTML response. Content may be generated after JavaScript runs, after a user clicks a link, receives a message, or opens a specific route. Therefore, both client code and DOM runtime behavior must be inspected.

## 2. The source → transformation → sink model

A practical analysis method is to trace three parts:

1. **Source:** where JavaScript receives data that may be externally controlled or derived from untrusted state.
2. **Transformation:** operations that parse, decode, concatenate, normalize, validate, or serialize data along the path.
3. **Sink:** an API used by the browser to interpret or execute data, such as an HTML parser, JavaScript engine, navigation, or CSS parser.

~~~mermaid
flowchart LR
    A["Untrusted source"] --> B["Parse / validate per semantics"]
    B --> C["Data transformation"]
    C --> D{"Final sink"}
    D -->|"textContent"| E["Display as text"]
    D -->|"innerHTML / eval"| F["Unsafe: interpreted as markup or code"]
    D -->|"href / location"| G["Check URL policy"]
    F --> H["DOM XSS may occur"]
    G --> I["Navigate per policy"]
~~~

Not every source is necessarily attacker-controlled in every application. You need to determine how an attacker could influence the value—via routes, links, storage, messages, API content, or another feature. By default, however, data crossing a trust boundary should be treated as untrusted until the application verifies its origin and semantics.

### 2.1. Common sources

| Client-side source | Example data | What to check |
|---|---|---|
| URL query | search term, filter, redirect target | Users can craft links with arbitrary values; the query parser may already decode values. |
| URL fragment | route state, tab, anchor, or client-side data | Fragments are typically not sent to the server, but JavaScript can read them directly. |
| Pathname | route or resource name | The router may already decode/normalize it; do not decode blindly a second time. |
| `document.referrer` | URL of the previous page | May be missing, truncated, or controlled by an external site. |
| `window.name` | data persisting across navigations in certain flows | Can carry values from another site; do not treat as trusted state. |
| `postMessage` `event.data` | message from another frame or window | Validate origin, source window, and message schema. |
| `localStorage` / `sessionStorage` | settings, drafts, saved content | Same-origin scripts can write to it; prior XSS can also poison stored data. |
| `IndexedDB` | client-side records | Data may come from APIs, imports, or same-origin scripts. |
| DOM attributes / form fields | `data-*` attribute, input value, element content | Can be modified by users, extensions, or other scripts. |
| API response | name, description, comment, rich text content | The server may store data submitted by other users; client output handling is still needed. |
| Clipboard / drag-and-drop / file metadata | text, filename, pasted content | External to the application; may contain arbitrary characters or markup. |

A source does not become safe merely because data is read from the DOM or storage. For example, content in a data attribute might have been populated from an untrusted API response; `localStorage` might hold data written in an earlier session; `postMessage` might arrive from an unauthorized origin.

### 2.2. Transformations do not automatically make data safe

Operations such as trim, lowercase, `decodeURIComponent`, `JSON.parse`, replace, or string concatenation usually only change representation or data type. They do not prove that a value is safe for HTML or JavaScript.

For example:

- `URLSearchParams` returns query values already decoded per form semantics; do not decode a second time without a specific contract.
- `JSON.parse` turns JSON text into data objects; it does not turn a string field into safe HTML.
- HTML entity decoding can restore syntactically meaningful characters; do not use it as a general cleaning step.
- Regexes stripping a few suspicious strings can miss alternative interpretations by the browser parser.
- Business allowlist validation may permit quotes or angle brackets in a display name; rendering still requires a text sink.

Identify what problem each transformation solves. Validation determines whether a value is allowed under the contract; canonicalization produces a consistent representation; a sanitizer removes or restricts content structure per policy; output encoding keeps data in a data role in the final context.

## 3. Identifying unsafe sinks in the DOM

An unsafe sink is an API that causes an input string or object to be interpreted under syntax that can create markup, execute code, or trigger navigation. Notable sinks include:

| Sink category | API or property | Risk |
|---|---|---|
| HTML parsing | `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Parser creates nodes and attributes from a string. |
| Document writing | `document.write`, `document.writeln` | Inserts strings into the HTML parser stream. |
| Fragment parsing | `Range.createContextualFragment` | Parses a string into a `DocumentFragment`. |
| HTML document source | `iframe.srcdoc` | Creates a nested HTML document. |
| JavaScript execution | `eval`, `Function`, `setTimeout(string)`, `setInterval(string)` | Interprets strings as source code. |
| Script content | assigning code to script text or creating scripts from strings | Can execute JavaScript. |
| Event handler | `setAttribute` with `on*` names or HTML containing `onclick` | Interprets values as event-handling code. |
| Navigation / resource URL | `location`, `window.open`, `href`, `src`, `formaction` | Can open URLs with disallowed schemes or destinations. |
| CSS parsing | `style.cssText`, `style` attribute, or stylesheet text | Interprets data as CSS; URLs inside CSS can introduce additional risks. |

Not every sink in the table leads directly to XSS in every situation. For example, assigning `href` may cause an open redirect or navigation to a dangerous scheme; impact depends on the browser and policy. However, these sinks require controls tailored to their semantics and cannot rely on generic HTML escaping.

### 3.1. Example of DOM XSS via `innerHTML`

Unsafe code:

~~~js
const params = new URLSearchParams(window.location.search);
const name = params.get("name") || "";
document.querySelector("#greeting").innerHTML = "Hello " + name;
~~~

The `name` value comes from the query string. An attacker can send a link containing data that the browser interprets as markup; `innerHTML` parses the concatenated string as HTML. If the markup creates elements or attributes with executable behavior, the page can suffer DOM XSS.

If the goal is simply to display a greeting, use `textContent`:

~~~js
const params = new URLSearchParams(window.location.search);
const name = params.get("name") || "";
document.querySelector("#greeting").textContent = "Hello " + name;
~~~

`textContent` sets the string as text without asking the HTML parser to interpret it as nodes. This is the right choice when content only needs to be displayed. There is no need to strip special characters from the name just to use `textContent`; still apply length limits and business validation.

### 3.2. Examples via `document.write` and `eval`

Do not use data from URLs or APIs in `document.write`:

~~~js
// Unsafe: data is fed into the HTML parser.
document.write("<h2>" + window.location.hash + "</h2>");
~~~

Do not use `eval` to interpret data:

~~~js
// Unsafe: string is executed as JavaScript source.
eval(localStorage.getItem("savedAction"));
~~~

If structured data is needed, use `JSON.parse` on JSON text received from an appropriate source and validate its schema. `JSON.parse` only parses data; it does not execute JavaScript. Do not replace `eval` with `Function` or string-based `setTimeout`, as those APIs still interpret strings as code.

## 4. Using safe sinks suited to the purpose

Prefer APIs that express intent explicitly:

| Need | API to use | Reason |
|---|---|---|
| Display text | `textContent` or `createTextNode` | Does not parse content as HTML. |
| Set form field content | `value` | Assigns a form value rather than building markup. |
| Create elements | `createElement` and `append`/`replaceChildren` | Separates DOM structure from data. |
| Set a fixed text attribute | `setAttribute` with an application-defined attribute name | Avoids concatenating data into HTML source; still consider attribute semantics. |
| Attach events | `addEventListener` with a function reference | Does not construct event handlers from strings. |
| Set URLs | `URL` API, validate policy, then assign appropriate property | Separates URL parsing/validation from HTML parsing. |
| Parse JSON | `response.json()` or `JSON.parse` | Converts JSON into data; then validate schema. |

Example building UI from data:

~~~js
function renderNotice(container, message, detailUrl) {
  const paragraph = document.createElement("p");
  paragraph.textContent = message;

  const link = document.createElement("a");
  const target = new URL(detailUrl, window.location.origin);
  if (
    target.origin !== window.location.origin ||
    target.protocol !== "https:"
  ) {
    throw new Error("Link destination is not allowed");
  }
  link.href = target.href;
  link.textContent = "View details";

  container.replaceChildren(paragraph, link);
}
~~~

This example assumes the application only allows same-origin HTTPS URLs. For applications running locally or using another scheme in development, the policy should be configured per environment. Using `setAttribute` or properties does not automatically validate semantics; URLs must still be parsed and checked before navigation.

## 5. When rich HTML display is truly needed

Some products allow users to enter formatted rich text such as paragraphs, links, or lists. In that case, `textContent` displays all markup as plain text. If the business truly requires rendering HTML, use a dedicated HTML sanitizer with an explicit allowlist of tags, attributes, and a URL policy.

A sanitizer must:

- Parse HTML according to an appropriate DOM model rather than removing a few strings with regex.
- Retain only permitted tags and attributes; strip scripts, event handlers, and dangerous constructs.
- Validate URLs in `href`/`src` against scheme and target policies.
- Handle namespaces, SVG, MathML, and nested contexts within the library's capabilities.
- Keep library versions updated and run regression tests when security patches are released.
- Never modify the sanitized string afterward with operations that could reintroduce dangerous markup.

Illustrative example with DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});
container.innerHTML = cleanHtml;
~~~

This is a controlled exception: content has been processed by an allowlist sanitizer before being passed to the HTML parser. Actual configuration must match the product; the example above does not cover every policy for URLs, `target`, `rel`, CSS, or embedded content. Do not use an HTML sanitizer for JavaScript, CSS, SQL, or shell contexts.

If the application supports Trusted Types, you can create a policy that issues `TrustedHTML` only after the sanitizer runs:

~~~js
const htmlPolicy = trustedTypes.createPolicy("app-rich-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
      ALLOWED_ATTR: ["href", "title"]
    });
  }
});

container.innerHTML = htmlPolicy.createHTML(untrustedRichText);
~~~

Trusted Types helps govern DOM XSS sinks by requiring trusted typed objects instead of arbitrary strings when the policy is enforced. It does not sanitize automatically; the policy creating `TrustedHTML` must include a proper sanitizer and must not blindly grant trust to raw input. Deploy CSP `require-trusted-types-for 'script'` according to browser support and test whether third-party libraries invoke sinks.

## 6. Validating `postMessage` and data from frames

`postMessage` is a legitimate mechanism for communication between browsing contexts, but `event.data` is data coming from another source. Do not pass `event.data` directly into `innerHTML`, `eval`, or URL sinks.

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.example.com") return;
  if (event.source !== expectedFrame.contentWindow) return;

  const message = event.data;
  if (
    message === null ||
    typeof message !== "object" ||
    message.type !== "show-status" ||
    typeof message.text !== "string"
  ) {
    return;
  }

  statusElement.textContent = message.text;
});
~~~

Checking `origin` and `source` verifies the sender against the application's trust model; schema validation verifies message structure. Neither makes `message.text` safe for HTML. If displaying plain text, use `textContent`; if rich HTML is required, a separate sanitizer must be applied.

When sending messages, specify a concrete `targetOrigin` instead of a wildcard whenever the target origin can be determined. Do not send tokens or sensitive data to unauthorized origins. If the application accepts multiple origins, use an exact allowlist and manage the lifecycle of trusted origins.

## 7. URL sources, fragments, and navigation sinks

DOM XSS does not only occur through the HTML parser. JavaScript can read `location.hash` or the query string and use the value as a target URL. Operations like `location.assign`, `window.open`, and assigning `href` or `src` require a URL policy:

1. Parse the value using the `URL` API with a trusted base if relative URLs are permitted.
2. Allowlist schemes; typically only allow HTTPS and clearly defined internal schemes.
3. Check `origin`/`hostname`/`port` as needed, without relying on string prefix checks.
4. Reject userinfo if there is no valid use case.
5. Account for redirects at the destination and validate every hop when the server performs a fetch.

A URL may not cause XSS directly yet still lead to an open redirect, phishing, or SSRF if the server fetches that URL. Distinguish client-side navigation sinks from server-side network connection sinks; each category has its own policy.

## 8. Frameworks do not eliminate all DOM XSS

Frameworks typically escape text content by default, yet still expose APIs for inserting raw HTML or manipulating the DOM directly. For example:

- React: `dangerouslySetInnerHTML`.
- Vue: `v-html`.
- Angular: security-trust bypass APIs or improper direct DOM manipulation.
- jQuery: `html()`, `append()` with markup strings, or HTML-parsing APIs.
- Web Components: `innerHTML` inside custom components or templates.

Do not assume a framework protects automatically when raw HTML or sanitizer-bypass APIs are used. Check documentation for the framework version in use, keep default escaping enabled, and review points that cast values to `TrustedHTML`/`SafeHtml`. Convenience wrappers can also hide unsafe sinks internally.

During source code review, search for dangerous APIs and trace data backward to its source. Static analysis or taint analysis can help identify source-to-sink flows, but findings must be verified against the actual context, sanitizer, and policy. An intermediate sanitization step does not prove a sink is safe if it is the wrong type of sanitizer or if data is transformed afterward.

## 9. Testing DOM XSS by data flow

Testing must verify behavior in the browser, not just string checks. For each source, determine how an attacker could control the data; for each sink, verify whether the browser treats the value as text or as markup/code.

### 9.1. Source and sink matrix

| Source | Flow to test | Expected outcome |
|---|---|---|
| `location.search` | Query value → render greeting | Appears only as a text node. |
| `location.hash` | Fragment → route/tab/message | Creates no HTML or JavaScript; routes are allowlisted. |
| `document.referrer` | Referrer → navigation content | Source URL is not trusted; validated before use. |
| `localStorage` | Stored value → component render | Data remains untrusted; safe sink used. |
| `postMessage` | `event.data` → status panel | Origin/source/schema checked; content displayed via `textContent`. |
| API response | Comment/title → card | Text fields use text APIs; rich text passes allowlist sanitizer. |
| DOM attribute | `data-*` → dynamic template | Provenance checked and never fed into raw HTML. |
| Clipboard/file metadata | Pasted content/filename → preview | Not parsed as markup; length bounded and semantics validated. |

### 9.2. Testing specific sinks

| Sink | How to test | What to verify |
|---|---|---|
| `innerHTML` / `outerHTML` | Feed strings containing markup and event-handler-like attributes into test sources. | No unintended nodes or handlers created; for rich HTML, sanitizer enforces allowlist. |
| `insertAdjacentHTML` / `document.write` | Trace data flows from sources to APIs. | No raw input enters the HTML parser. |
| `eval` / `Function` / string timers | Locate all call sites receiving dynamic data. | No input is interpreted as JavaScript source. |
| `href` / `location` / `window.open` | Test schemes, origins, userinfo, and relative URLs. | Only policy-permitted destinations are used. |
| `setAttribute` | Test both attribute names and values. | Attribute names are fixed; no `on*` or dangerous attributes created from input. |
| `style` / `cssText` | Test CSS values and URLs inside styles. | Only allowlisted properties/values are applied. |
| `srcdoc` | Test nested HTML data. | No raw content inserted; sandbox and sanitizer match design. |

### 9.3. Inspecting DOM and side effects

Browser tests should verify:

- Text data creates text nodes, without unexpected elements.
- No new event handlers are created from data.
- No out-of-policy scripts or resources are loaded.
- Navigation does not leave the permitted origin.
- Console shows no parser or sanitizer errors.
- Sanitizer preserves necessary tags/attributes and strips disallowed constructs.
- Unsafe flows do not appear in other routes, components, storage states, or messages.

Run tests across direct loading of URLs with queries/fragments, internal navigation, back/forward navigation, opening new tabs, and state restoration. Some sources are read only when a component mounts or when a specific event fires.

## 10. Defense-in-depth protections

The following controls reduce exploitability and assist in detecting flaws:

- **Content Security Policy:** restricts inline scripts, script sources, and unnecessary execution capabilities. CSP is defense in depth, not a replacement for safe sinks.
- **Trusted Types:** enforces issuing `TrustedHTML`/`TrustedScriptURL` types at supported sinks; policies must use appropriate sanitizers or validation.
- **Dependency management:** keep frameworks, sanitizers, and DOM manipulation libraries updated; track security advisories.
- **Code review / static analysis:** search for unsafe sinks and trace source-to-sink paths, including internal wrappers.
- **Least privilege:** minimize sensitive data in the DOM/storage and avoid exposing tokens to unnecessary scripts.
- **Cookie protection:** use appropriate `HttpOnly`, `Secure`, and `SameSite` flags to reduce certain session hijacking impacts; these attributes do not prevent XSS execution within the page.

Do not treat CSP, Trusted Types, or `HttpOnly` as excuses to keep passing raw input into unsafe sinks. The root control remains keeping data as data and choosing APIs aligned with the intended purpose.

## 11. Common design mistakes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Trusting query/hash because the server does not receive fragments | Client JavaScript still reads fragments and inserts them into the DOM. | Treat every URL source as untrusted; use safe sinks. |
| Trusting `localStorage` or DOM attributes | Data may have been written by users, APIs, or other scripts. | Track provenance; validate schema and handle output by context. |
| `JSON.parse` then assigning field to `innerHTML` | JSON parsing only creates data; it does not sanitize HTML. | Use `textContent` or a rich HTML sanitizer. |
| Using `replace`/regex to strip a few tags | Browser parsers have complex rules; variants can bypass filters. | Use a dedicated HTML sanitizer with an allowlist. |
| HTML-encoding then passing into `eval` | HTML encoding is not JavaScript encoding, and `eval` still executes code. | Never pass data into code execution sinks. |
| Checking `postMessage` schema without checking origin | Messages can originate from untrusted browsing contexts. | Validate origin/source and schema. |
| Checking origin but passing message to `innerHTML` | A valid origin can still send malicious data or be compromised. | Validate source and use a safe sink. |
| Assigning `href` without checking scheme | Can navigate to disallowed schemes or destinations. | Parse URL and enforce an allowlist. |
| Using framework raw HTML APIs | Bypasses default auto-escaping. | Keep default escaping; use controlled sanitization only. |
| Relying solely on CSP | Policies can have exceptions or fail to cover every sink. | Fix the data flow; CSP is only an extra layer. |

## 12. Design and review checklist

1. Have all client-side sources controllable by an attacker been identified?
2. Can every source be traced through transformations to its final sink?
3. Are URL, storage, DOM, API, and `postMessage` data treated as untrusted until checked?
4. Are `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, or string-based timers used?
5. Does display-only content use `textContent` or safe DOM APIs?
6. Are attribute names fixed; do event handlers use `addEventListener` instead of strings?
7. Do URL sinks parse and allowlist scheme/origin/host according to policy?
8. Is rich HTML truly necessary; does the sanitizer have an allowlist and stay up to date?
9. Does `postMessage` verify origin, source window, and schema?
10. Are any framework raw HTML or sanitizer-bypass APIs being used?
11. Do browser tests verify the actual DOM, event handlers, resource loads, and navigation?
12. Are CSP and Trusted Types used as defense in depth with safe policies?

DOM XSS is prevented by controlling the entire data path from source to sink. Data read from URLs, storage, the DOM, APIs, or messages remains untrusted data; parsing and validation do not automatically turn it into safe HTML or JavaScript. When only display is needed, use `textContent` and DOM APIs; when rich HTML is required, use a dedicated sanitizer with an allowlist; for URL or code execution sinks, apply specific policies or eliminate the sink. Test in the browser to confirm that data cannot alter DOM structure or trigger unintended execution.
