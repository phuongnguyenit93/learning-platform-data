# Stored XSS

> **Chapter:** XSS and DOM  
> **Lesson:** Stored XSS — malicious code stored and executed when content is displayed  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyze the security boundary between the browser, origins, cookies, and web applications to understand Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and hands-on verification.

## Learning objectives

After this lesson, you can:

1. Define **Stored Cross-Site Scripting (Stored XSS)** and distinguish it from Reflected XSS and DOM-based XSS.
2. Describe the chain **untrusted data source → storage → retrieval → dangerous sink → execution in the browser**.
3. Identify where Stored XSS commonly appears: comments, user profiles, support tickets, rich text content, logs, admin pages, and third-party imported data.
4. Select appropriate handling per context: HTML text, HTML attribute, URL, JavaScript, CSS, and DOM.
5. Use safe DOM APIs, template auto-escaping, and an allowlist-based HTML sanitizer when rich text support is needed.
6. Explain the roles and limits of CSP, nonces, Trusted Types, HttpOnly, SameSite, and SOP.
7. Build a workflow for storing, displaying, testing, and remediating data injected with Stored XSS.

## 1. What is Stored XSS?

**Stored XSS** is a form of Cross-Site Scripting in which untrusted data is persisted somewhere in the system and later inserted into a web page in a way that causes the browser to interpret that data as executable code.

The storage source can be a database, cache, message queue, search engine, user profile, comments, support tickets, logs, data imported from CSV/API/webhooks, or browser-side storage such as `localStorage` and `IndexedDB` in a DOM-based persistent XSS variant.

For example, an application allows users to post comments. An attacker submits content containing HTML/event handlers. The server saves the comment. When someone else opens the comment page, the application inserts that content into HTML via a dangerous sink. The browser parses the HTML and can execute JavaScript in the application's origin.

**Key point:** data can be valid from a business perspective yet still unsafe when rendered. The fact that data already resides in a database, was submitted by a logged-in user, or was imported by an internal system does not turn it into trusted content.

### 1.1. General exploitation chain

```mermaid
flowchart TD
    A["Untrusted source<br/>Form, API, import, webhook"] --> B["Application receives data"]
    B --> C["Stored in database / queue / cache"]
    C --> D["Retrieved on user or admin page"]
    D --> E["Passed into dangerous sink<br/>innerHTML / raw template"]
    E --> F["Browser parses HTML"]
    F --> G["Unintended script runs<br/>in the application's origin"]
```

Stored XSS often affects many users accessing the same record. A single saved piece of content can appear on pages viewed by other users, support agents, moderators, or administrators. Consequently, a rendering bug on an admin page can be critical even if regular user pages handle the content safely.

### 1.2. Harmless illustrative example

Suppose a comment in a demo environment contains the string:

```html
<img src=x onerror="document.body.dataset.xss='executed'">
```

This is a local verification payload: if the browser treats it as HTML and the image error event fires, the `data-xss` attribute on `body` changes to `executed`. The example sends no data externally and accesses no accounts.

If the application renders the comment by assigning this string to `innerHTML`, the browser can process it as markup. If the application uses `textContent`, the string is displayed as text without creating an image element or running an event handler.

## 2. How does Stored XSS differ from Reflected XSS and DOM-based XSS?

The three terms describe different ways data enters and is executed. In practice, a single vulnerability can share characteristics of more than one category.

| Type | Common data source | How data reaches the sink | Characteristics |
|---|---|---|---|
| **Stored XSS** | Database, ticket, comment, profile, imported content | Server retrieves saved data and renders it into response or DOM | Content persists and can affect multiple loads/users |
| **Reflected XSS** | Query string, path, form, or current request | Server reflects request data unsafely into the response | Typically requires the victim to open a URL or send a crafted request |
| **DOM-based XSS** | URL fragment, `postMessage`, storage, runtime data | Client-side JavaScript places data into a dangerous DOM sink | Vulnerability lies in client-side DOM handling flow |

### 2.1. Server-side Stored XSS

Typical flow:

1. A user submits a comment.
2. The server saves the content to the database.
3. Another page fetches the comment from the database.
4. A template renders the content without escaping.
5. The browser executes unintended markup/script.

### 2.2. Stored DOM-based XSS

An application can save data in `localStorage` and re-render it when the user opens the page:

```js
const savedMessage = localStorage.getItem('saved-message');

// Unsafe if the data can be controlled:
document.querySelector('#message').innerHTML = savedMessage;
```

The data persists across multiple page loads in the browser and then flows into a DOM sink. This is commonly described as DOM-based persistent/stored XSS.

### 2.3. Finding sources and sinks

During review, trace:

- **Source:** where does the data come from, and who can control it?
- **Storage:** where is the data saved, and can it be modified via import/API/sync?
- **Transformation:** how is the data parsed, decoded, concatenated, or rendered from Markdown?
- **Sink:** which HTML, attribute, URL, JavaScript, CSS, or DOM API does the data enter?
- **Execution context:** if the browser interprets the data, which document/origin does it run in and with what privileges?

Do not merely search the database for suspicious strings. Trace the entire path from source to where the browser interprets the data.

## 3. Where does Stored XSS commonly hide?

Common surfaces go well beyond public comment boxes.

| Surface | Example data | Who can be affected? |
|---|---|---|
| Comments/reviews | Customer-entered content | Readers of the product page |
| User profiles | Display name, bio, website | Profile viewers, support staff |
| Support tickets | Subject, description, replies | Agents and administrators |
| Forums/wikis | Posts, signatures, rich text content | Members and moderators |
| Admin dashboards | Logs, device names, addresses, errors | Administrators |
| CSV imports | Names, descriptions, notes | Viewers of imported data |
| Partner webhooks/APIs | Product names, alerts, statuses | Users of the receiving application |
| Notifications/email previews | Notification body, subject | Viewers of the notification box or preview page |
| Search results | Keywords, snippets, document names | Viewers of the results page |
| Markdown/HTML editors | Links, images, tables, embeds | Readers of published content |

### 3.1. Admin pages are a high-value target

A support ticket can be created by a low-privilege account, then opened by a high-privilege staff member in a dashboard. If the ticket renders unsafely, unintended script executes in the dashboard's origin.

This can allow content submitted by one user to impact higher-privileged users. By design, **every piece of data from customers, partners, imports, and external systems** must be treated as untrusted at display time, even when the content author is authenticated.

### 3.2. "Internal" data can also be untrusted

Do not implicitly trust:

- Usernames synced by an internal service.
- Content imported by staff.
- Logs sent from another system.
- Filenames or upload metadata.
- Content generated by AI or webhooks.
- Legacy content stored years ago before new protection rules existed.

Data sources can change over time; the fact that a record has existed for a long time does not prove it is safe.

## 4. Why is Stored XSS dangerous?

JavaScript executed in a document generally receives the privileges of that document's origin. The browser does not distinguish application scripts from malicious scripts based on whether the code came from a database or user input.

When Stored XSS runs inside an application's origin, it can:

- Read and modify the DOM accessible to the current user.
- Read data displayed on the page and responses readable by same-origin scripts.
- Send same-origin requests using the current login session.
- Perform actions permitted to the current user.
- Read client-side stored data accessible to JavaScript.
- Display spoofed forms, notices, or content within the legitimate UI.
- Affect other pages in the same application as the user continues navigating.

### 4.1. SOP and CORS do not block XSS scripts in the same origin

Suppose the application runs at `https://app.example`. Once malicious script executes in this document, the browser treats it as a script of that document's origin. Same-Origin Policy cannot distinguish it from legitimate JavaScript based on origin alone.

CORS is also not an XSS defense. CORS governs whether JavaScript from another origin can read cross-origin responses; it does not prevent a malicious script already running in the application's origin from reading data that the application itself is permitted to read.

### 4.2. What HttpOnly helps with and what it does not

A session cookie can be set with:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

`HttpOnly` prevents JavaScript from reading the cookie value directly via `document.cookie`. This is a useful measure to reduce cookie theft in certain XSS scenarios.

However, an XSS script can still send same-origin requests; the browser can automatically attach eligible `HttpOnly` cookies. If the user is logged in, the script can perform actions permitted to that session or read responses accessible to the same-origin page.

**`HttpOnly` reduces direct cookie extraction; it does not neutralize XSS.**

### 4.3. SameSite is not an XSS countermeasure

`SameSite` regulates when the browser sends cookies in same-site/cross-site contexts, supporting CSRF defense. A script already running in the application's origin can issue same-origin requests. Thus, `SameSite` does not replace XSS prevention.


## 5. Root cause: passing untrusted data into a dangerous sink

A sink is where the browser or an API interprets data in a way that can produce HTML, scripts, URLs, or executable behavior.

Sinks to audit include:

| Sink/API | Risk |
|---|---|
| `element.innerHTML` | Parses string as HTML |
| `element.outerHTML` | Replaces element with parsed markup |
| `insertAdjacentHTML()` | Parses HTML string at a specified position |
| `document.write()` | Writes markup into the document |
| `iframe.srcdoc` | Parses content as an HTML document |
| `eval()` / `Function()` | Interprets string as JavaScript |
| `setTimeout(string)` | Can interpret strings as code in string-based API forms |
| `element.setAttribute()` with dangerous attributes | Can create event handlers or dangerous URLs |
| `location` / `href` / `src` | Can navigate/load unexpected URLs |
| Raw/unescaped template | Bypasses framework output escaping |

Not every use of an API in this table guarantees a vulnerability; the outcome depends on the data, context, and usage. However, these are the locations to prioritize for inspection.

### 5.1. Wrong example: rendering comments with innerHTML

```js
function renderComment(comment) {
  const container = document.querySelector('#comments');

  // Unsafe if comment.body is untrusted data.
  container.innerHTML = '<p>' + comment.body + '</p>';
}
```

If `comment.body` contains markup, the browser will parse it as HTML.

### 5.2. Correct example: rendering text with textContent

```js
function renderComment(comment) {
  const container = document.querySelector('#comments');
  const paragraph = document.createElement('p');

  paragraph.textContent = comment.body;
  container.replaceChildren(paragraph);
}
```

`textContent` places data into a text node. The browser displays the characters as text rather than interpreting them as markup.

When content only needs to be plain text, this is usually the simplest and safest choice.

### 5.3. Do not concatenate HTML strings to build structure

Instead of:

```js
container.innerHTML = '<h3>' + title + '</h3><p>' + body + '</p>';
```

Create nodes and set text:

```js
const heading = document.createElement('h3');
heading.textContent = title;

const paragraph = document.createElement('p');
paragraph.textContent = body;

container.replaceChildren(heading, paragraph);
```

This keeps HTML structure under program control while user data goes only into text nodes.

## 6. Output encoding must match the context

There is no single "XSS escape" function safe for every location. How data is encoded depends on the **output context**.

| Context | Example | Handling approach |
|---|---|---|
| HTML text | Content inside `<p>...</p>` | HTML text encoding or text node API |
| HTML attribute | Value inside `title="..."` | Attribute encoding; always quote attributes |
| URL | `href` or `src` value | Parse URL, allowlist scheme/host as needed, then encode for context |
| JavaScript | Data embedded inside script | Avoid inline interpolation; pass via JSON/API or safe serialization |
| CSS | Data inside style/property | Do not concatenate untrusted data into CSS; use DOM properties and allowlisted values |
| HTML rich text | Users allowed a subset of markup | Allowlist-based sanitizer, then pass only to a controlled sink |

### 6.1. HTML text and attributes

When manually rendering HTML text, special characters must be encoded, for example:

| Character | Common HTML form |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |
| `"` | `&quot;` |
| `'` | `&#x27;` |

Modern template engines usually enable auto-escaping. For example, in Handlebars templates:

```handlebars
<p>{{comment.body}}</p>
```

The `{{...}}` syntax escapes HTML by default. The triple-braces form:

```handlebars
<p>{{{comment.body}}}</p>
```

bypasses escaping and should only be used when the content is controlled, such as HTML already processed by a trusted sanitizer suited to the sink.

In React, standard text interpolation is escaped:

```jsx
function Comment({ body }) {
  return <p>{body}</p>;
}
```

Exercise caution with `dangerouslySetInnerHTML`, as it requires the application itself to guarantee that the input HTML is safe.

### 6.2. Attributes are not text nodes

Example:

```js
const link = document.createElement('a');
link.textContent = 'Open document';
link.setAttribute('title', untrustedTitle);
```

Setting values via DOM APIs and keeping attributes quoted in templates avoids markup string concatenation. However, **URL attributes** like `href` need separate scheme checks; not every syntactically valid string is safe for navigation.

### 6.3. URLs require scheme validation

If a user can supply a URL:

```js
function safeHttpUrl(value) {
  try {
    const url = new URL(value, window.location.origin);

    if (url.protocol !== 'https:' && url.protocol !== 'http:') {
      return null;
    }

    return url.href;
  } catch {
    return null;
  }
}

const href = safeHttpUrl(untrustedUrl);

if (href) {
  const link = document.createElement('a');
  link.href = href;
  link.textContent = 'Open link';
  container.append(link);
}
```

This is an HTTP/HTTPS scheme allowlist example. An application may need to restrict host, port, or path further. Do not rely on simple string prefix checks because URLs can contain userinfo, spoofed hosts, or obscure representations.

### 6.4. Avoid embedding data in JavaScript/CSS

Do not build inline scripts by concatenating data:

```html
<script>
  const comment = "USER_SUBMITTED_DATA";
</script>
```

Quotes, slashes, and script-closing sequences can cause context-mismatched escaping to fail. Prefer loading data via API or attaching data to the DOM using safe text nodes/attributes.

Similarly, do not put user content into `style` or CSS rules via string concatenation. Pick values from an allowed set and use the appropriate style API.

## 7. Template auto-escaping and frameworks

Frameworks reduce risk when using their default rendering mechanisms properly, but cannot protect every sink if a developer intentionally bypasses escaping.

| Technology | Usually safe way to render text | Requires special attention |
|---|---|---|
| React | `{value}` in JSX | `dangerouslySetInnerHTML`, URLs, script/style |
| Vue | `{{ value }}` | `v-html`, URL bindings, custom directives |
| Angular | Interpolation | `innerHTML`, bypass security APIs, direct DOM access |
| Handlebars | `{{value}}` | `{{{value}}}` |
| EJS | `<%= value %>` | `<%- value %>` unescaped |
| Django templates | `{{ value }}` with default autoescape | `safe`, `mark_safe`, disabling autoescape |
| Jinja | Autoescape when properly configured for HTML | `safe`, misconfigured autoescape |
| Razor | `@value` in HTML context | `Html.Raw()` |

Rules:

- Keep default auto-escaping enabled.
- Review every API that marks content as "safe", "raw", or disables escaping.
- Never allow user data to determine template structure or code.
- Do not treat a framework as a sanitizer for rich HTML.
- Check output in its exact context, especially when data passes through multiple templates/components.

## 8. When an application truly needs rich text

Some products require users to format content: bold text, lists, links, blockquotes, images. `textContent` displays markup as plain text, so it does not satisfy that requirement.

In this case, a parser- and allowlist-based **HTML sanitizer**, such as DOMPurify, is needed.

### 8.1. Sanitization vs. validation

- **Validation** checks whether data meets business rules, such as a title not exceeding 120 characters.
- **Sanitization** removes or normalizes dangerous structures from content that needs to be permitted as HTML.
- **Output encoding** ensures data is displayed as text within a specific context.

The three solve different goals. Do not replace output encoding with a regex filter; do not use an HTML sanitizer to protect every JavaScript, URL, or CSS context.

### 8.2. DOMPurify example with HTML profile

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  USE_PROFILES: { html: true },
});

container.innerHTML = cleanHtml;
```

The HTML profile restricts the allowed set of markup. Real-world configurations should examine:

- Keep only the tags and attributes the product actually needs.
- Restrict URL schemes; disallow dangerous protocols.
- Do not allow users to inject scripts, event handlers, iframes, or unnecessary embeds.
- If links open in a new tab, apply an appropriate `rel` policy such as `noopener`.
- Disallow SVG/MathML unless the product needs them.
- Update the sanitizer regularly to receive patches and updated rules.

Do not hand-roll a sanitizer with regex. HTML has nested syntax, entities, namespaces, and complex parser edge cases; regex replacement is not a reliable security boundary.

### 8.3. Sanitize at the right time

A safe flow can look like:

1. Receive content and check size/format limits.
2. Store raw data as untrusted data.
3. When displaying in an HTML context, sanitize according to the appropriate allowlist.
4. Pass the result into a controlled HTML sink.
5. Do not modify the string after sanitization by concatenating unsanitized content.

Some systems store both the original and sanitized versions for editing/display. If doing so, clearly track which version is trusted output, which sanitizer version generated it, and reprocess when policies change.

**Do not store HTML-encoded data as if it were canonical business data.** Encoding on write and again on display can cause users to see double-encoded entities. Maintain clear boundaries between raw data, sanitized rich text, and contextual output encoding.

### 8.4. Markdown also needs handling

Markdown can contain links, images, raw HTML, or extended syntax depending on the renderer. When rendering user-generated Markdown:

- Disable raw HTML if the product does not need it.
- Use a maintained renderer configured appropriately.
- Sanitize the HTML output after rendering if markup is allowed.
- Validate URLs in links/images.
- Do not pass Markdown output to `innerHTML` before processing.


## 9. CSP: a supplemental defense layer for Stored XSS

**Content Security Policy (CSP)** is a response header that helps the browser restrict resource loading origins and how scripts execute.

Example starting policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

In real deployments, `RANDOM_PER_RESPONSE` must be replaced with an unpredictable random nonce generated freshly for each HTML response. The nonce in the header must match the nonce on legitimate scripts:

```html
<script nonce="THIS_RESPONSE_NONCE" src="/assets/app.js"></script>
```

Ensure nonces are not statically reused or leaked via misconfigured caching. For HTML responses carrying nonces, caching must be designed so incompatible headers/content are never served across responses.

### 9.1. What does CSP help with?

- Blocks or restricts inline scripts lacking a valid nonce/hash.
- Limits allowed script loading sources.
- Can restrict objects/embeds and other resource sources.
- `base-uri 'none'` reduces the risk of base URL tampering.
- `frame-ancestors 'none'` prevents the page from being framed, helping defend against clickjacking.

CSP can reduce the impact of some Stored XSS payloads, but **does not fix dangerous sinks or remove malicious data**. A payload can still cause harm via HTML, URLs, or behaviors permitted by the policy; an overly broad CSP can also become ineffective.

### 9.2. Phased CSP rollout

1. Start with `Content-Security-Policy-Report-Only` to observe violations without blocking.
2. Classify script/style/connect/image sources actually needed.
3. Gradually eliminate `unsafe-inline` and `unsafe-eval` where the application permits.
4. Use nonces or hashes for legitimate scripts.
5. Inspect admin pages, editors, upload previews, and partner integrations.
6. Switch to enforcement after addressing legitimate violations.

Do not copy a sample policy into production without testing application features. An overly broad CSP reduces protection; an overly strict CSP can break functionality if not reviewed.

## 10. Trusted Types and DOM XSS

**Trusted Types** helps control string data entering certain DOM injection sinks on supporting browsers. When the appropriate CSP directive is applied, the browser can require values at sensitive sinks to be created via a registered Trusted Types policy.

Example header:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

A policy can integrate DOMPurify:

```js
const htmlPolicy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

function renderRichText(container, untrustedHtml) {
  container.innerHTML = htmlPolicy.createHTML(untrustedHtml);
}
```

In the `createHTML` callback, DOMPurify returns a sanitized string; the Trusted Types policy wraps the result into a `TrustedHTML`. Depending on CSP configuration, allowed policy names must match the `trusted-types` list.

Trusted Types:

- Helps detect and block many paths that pass untrusted strings into DOM sinks.
- Encourages centralizing trusted HTML creation logic.
- Does not sanitize content automatically if the `TrustedHTML`-creating policy fails to do so.
- Does not protect every URL/CSS context or every type of XSS.
- Requires checking browser support and existing libraries.

Prefer `textContent` when text is needed. Trusted Types is useful when an application genuinely needs HTML sinks and wants to manage those points centrally.

## 11. Supplemental defense layers

Stored XSS requires defense in multiple layers:

| Layer | Measure | Goal |
|---|---|---|
| Input | Business validation, size/format limits | Reduce anomalous data and abuse |
| Storage | Preserve provenance and metadata; edit/delete access control | Trace and remediate records |
| Text rendering | Auto-escaping, `textContent` | Do not interpret text as HTML |
| Rich HTML | Allowlist-based sanitizer | Keep only markup required by the product |
| DOM | Avoid `innerHTML`, `eval`, raw sinks | Reduce execution paths |
| Script | CSP nonces/hashes, avoid `unsafe-eval` when possible | Restrict script execution |
| DOM sinks | Trusted Types | Control values entering supported sinks |
| Session | HttpOnly, Secure, SameSite, and session rotation | Reduce certain session-related impacts |
| Server | Authentication/authorization, CSRF protection | Restrict business actions |
| Response | Accurate Content-Type, `X-Content-Type-Options: nosniff` | Avoid content type misinterpretation |
| Monitoring | Safe logging, CSP reporting, payload removal process | Detect and respond |

### 11.1. X-Content-Type-Options

For HTML responses, scripts, and uploaded files, set an accurate MIME type and consider:

```http
X-Content-Type-Options: nosniff
```

This header prevents the browser from sniffing MIME types in applicable contexts. It does not replace a sanitizer or output encoding.

### 11.2. File uploads and user-provided content

If the application permits uploading HTML/SVG or documents containing active content:

- Avoid serving untrusted content from the main application's origin whenever avoidable.
- Use a separate origin/site for user-uploaded content.
- Set accurate `Content-Type` and `X-Content-Type-Options: nosniff`.
- Prefer download over inline rendering when the business does not require a preview.
- For previews, use sandboxed iframes and restrict sources.
- Do not let uploaded files become trusted scripts in the main page.

Separating origins limits the privileges uploaded content receives. Design cookie scopes and CORS so the file-hosting origin does not share privileges with the main application.

### 11.3. CSRF and XSS solve different problems

CSRF causes the browser to send credentialed requests from an untrusted context; XSS causes unintended code to run in the application's origin. CSRF tokens and `SameSite` do not cure Stored XSS. Conversely, output encoding and CSP do not replace CSRF protection.

If XSS already executes inside the application's origin, the script can access CSRF tokens readable by page JavaScript and call APIs using the current session. Therefore, XSS prevention remains a foundational priority.

## 12. Incident response process when Stored XSS is found

When a record containing executable content is discovered, both the root cause and stored data must be addressed.

### 12.1. Containment and scoping

- Identify the data creation source: form, API, import, webhook, admin tool, or another service.
- Find all screens that render the record: public pages, profiles, search, notifications, admin dashboards, exports/previews.
- Identify the specific sink and context.
- Determine which roles/users can open the affected pages.
- Determine whether the data may have been cached, indexed, or synced to other systems.

### 12.2. Impact mitigation

- Temporarily pause or restrict the vulnerable rendering path if necessary.
- Enable or tighten CSP if tested, avoiding unnecessary outages.
- Clean malicious records in databases, queues, caches, and search indexes.
- Purge relevant HTML or CDN caches after fixing.
- Revoke sessions/tokens if evidence or assessment indicates compromised sessions.
- Monitor sensitive actions during the incident window.

Do not delete only one record if an import source or queue can reintroduce it.

### 12.3. Root-cause fix and verification

1. Replace dangerous sinks with safe APIs or an appropriate sanitizer.
2. Ensure template auto-escaping is not bypassed.
3. Add tests using a harmless payload across every display screen.
4. Reprocess legacy data under the new policy if needed.
5. Verify CSP/Trusted Types and headers on live responses.
6. Confirm different roles no longer receive executable content.
7. Document root cause, scope, remediated data, and recurrence prevention.

## 13. Lab A — Reproducing harmless Stored XSS in a local environment

The goal is to observe the difference between an HTML sink and a text sink. Use only a locally hosted demo page, dummy data, and a payload that sends no data externally.

### Step 1: Create test data

Use the content:

```html
<img src=x onerror="document.body.dataset.xss='executed'">
```

Simulate the application saving this content as a comment in a test database.

### Step 2: Unsafe rendering

```js
const comment = {
  body: "<img src=x onerror=\"document.body.dataset.xss='executed'\">",
};

document.querySelector('#comment').innerHTML = comment.body;
```

Inspect the DOM and the `document.body.dataset.xss` property. In a browser allowing event handlers and without a blocking CSP, the verification flag can change to `executed`.

### Step 3: Safe rendering

```js
const paragraph = document.createElement('p');
paragraph.textContent = comment.body;

document.querySelector('#comment').replaceChildren(paragraph);
```

The content appears as text. No new image is created and no event handler runs.

### Step 4: Check persistence

- Reload the page and fetch the test record again.
- Open the page using another profile/tab in the local environment.
- Verify the data persists yet no longer executes after fixing the renderer.
- Also check the admin page if the same data is displayed there.

## 14. Lab B — Rich text and sanitizer

In the demo application, allow a limited formatting set such as paragraphs, bold, lists, and links.

```js
const clean = DOMPurify.sanitize(untrustedHtml, {
  USE_PROFILES: { html: true },
});

container.innerHTML = clean;
```

Test the following cases:

- Allowed paragraphs and formatting tags still display.
- Event handlers are not preserved.
- Unnecessary scripts and embeds are stripped.
- Unsafe URL schemes are not accepted.
- SVG/MathML content is stripped if the policy permits only the HTML profile.
- The output remains safe after saving, retrieving, and re-rendering.

Check the actual sanitizer version and configuration. Do not test only the input string; inspect the final DOM built by the browser.

## 15. Lab C — Testing CSP and Trusted Types

On the demo page:

1. Deploy CSP in Report-Only mode first.
2. Observe violations when the page uses inline scripts or external sources.
3. Migrate legitimate scripts to nonces/hashes per design.
4. Enable enforcement and verify the test payload cannot execute.
5. On browsers supporting Trusted Types, enable `require-trusted-types-for 'script'`.
6. Locate sinks still passing strings and replace them with `textContent`, safe DOM APIs, or a sanitizer policy.
7. Verify editor/rich text features remain unbroken.

CSP/Trusted Types are defense-in-depth. Passing tests do not justify leaving unnecessary dangerous sinks in place.

## 16. Lab D — Auditing Stored XSS on admin pages

Use a demo application with two roles: ticket submitter and support agent.

1. Create a ticket with text data containing a harmless verification payload.
2. Verify the ticket is saved and appears in the list.
3. Open the ticket on the submitter view, agent view, and admin view.
4. Check which renderer and sink each view uses.
5. Fix all views to display safe text or sanitized rich HTML.
6. Look for copies of the data in search results, notifications, and log viewers.
7. Re-test across different accounts/roles.

This lab illustrates that one data source may be rendered in many places; fixing one page does not guarantee other pages are safe.

## 17. Stored XSS prevention checklist

| Item | Verification question |
|---|---|
| Source | Can data originate from users, imports, webhooks, logs, or other systems? |
| Storage | Are there secondary stores like caches, search indexes, queues, or `localStorage`? |
| Sink | Are there `innerHTML`, raw templates, `document.write`, `srcdoc`, `eval`, or URL sinks? |
| Text output | Is auto-escaping or `textContent` used? |
| HTML output | Is there a maintained, properly configured allowlist sanitizer? |
| URL | Is scheme/host allowlisted when required? |
| JavaScript/CSS | Is untrusted data concatenated into code or styles? |
| Framework | Are there escaping bypasses like raw/safe APIs? |
| Admin | Do support, moderation, log, and admin pages have the same protection level? |
| CSP | Are nonces/hashes and policies tested? |
| Trusted Types | Are DOM injection sinks controlled on supporting browsers? |
| Cookie | Are `HttpOnly`, `Secure`, and `SameSite` configured properly? |
| Cache | Were caches/responses holding old content purged after remediation? |
| Legacy data | Have old records been reviewed and reprocessed? |
| Tests | Are payloads tested across all render screens and roles? |

## 18. Self-check questions

**1.** What is the primary difference between Stored XSS and Reflected XSS?  
**Answer:** Stored XSS persists untrusted data before it is rendered, potentially affecting multiple loads and users. Reflected XSS typically reflects data from the current request into the response.

**2.** Why must data already stored in a database still be treated as untrusted?  
**Answer:** A database stores data; it does not prove the content is safe for HTML, JavaScript, URL, or CSS contexts.

**3.** If `textContent` is used, will a string containing an `img` tag execute?  
**Answer:** No. The content is created as a text node rather than parsed as HTML.

**4.** Why is there no single escape function for HTML, URL, JavaScript, and CSS?  
**Answer:** Each context has different parsing rules and special characters; encoding for the wrong context can still leave a vulnerability.

**5.** When should an HTML sanitizer be used?  
**Answer:** When the product genuinely needs to allow a subset of user-generated HTML/rich text. If only text is needed, use text nodes or auto-escaping.

**6.** Why should you not write an HTML sanitizer with regex?  
**Answer:** HTML has nested syntax, entities, namespaces, and complex parser rules; regex does not provide a reliable sanitization boundary.

**7.** Does CSP replace output encoding and sanitizers?  
**Answer:** No. CSP is a supplemental defense layer and neither fixes dangerous sinks nor makes stored data safe.

**8.** Does `HttpOnly` stop every impact of XSS?  
**Answer:** No. It stops JavaScript from reading the cookie directly, but scripts can still send requests using the active browser session.

**9.** Does CORS stop Stored XSS scripts running in the application's origin?  
**Answer:** No. A script already running in the application's origin does not need CORS to act on same-origin data the application is permitted to access.

**10.** If user-facing pages render safely, can admin pages still have Stored XSS?  
**Answer:** Yes. Every location that renders data must be reviewed individually; admin dashboards are often high-privilege surfaces.

**11.** Should data be HTML-encoded before saving to the database and then encoded again on display?  
**Answer:** Usually no. Store raw business data, then encode for the context on output; if rich HTML is required, sanitize with an allowlist. Avoid double-encoding.

**12.** When Stored XSS is discovered, is deleting the malicious record enough?  
**Answer:** Not yet. You must fix the sink, check every render location, clean copies in caches/indexes/queues, and re-test legacy data.

## Key takeaways

**Stored XSS occurs when untrusted data is persisted and later interpreted by the browser as executable content.** The security boundary is broken where data enters an unsafe sink or context, not merely because the data exists in a database.

Prefer template auto-escaping and `textContent` for text; when rich text is required, use a parser-based sanitizer with an allowlist; validate URLs and avoid concatenating data into JavaScript/CSS. CSP nonces and Trusted Types add defense layers for scripts/DOM, while `HttpOnly` and `SameSite` only reduce certain cookie-related impacts. Finally, audit every rendering location — especially admin pages, logs, imports, and notifications — because the same record may be displayed across multiple different contexts.
