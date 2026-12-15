# Sanitizing rich text: cleaning formatted HTML to prevent XSS and HTML injection

An application letting users write product descriptions, comments, email bodies, support notes, or formatted documents often needs to support **bold, italic, lists, blockquotes, and links**. When storing only plain text, all content can be displayed safely using text nodes. Yet when rich text is required, the application may accept HTML or convert Markdown/editor documents into HTML for rendering.

HTML does more than describe presentation. Certain elements, attributes, URL schemes, and embedded constructs can trigger JavaScript, load external resources, manipulate forms, alter the DOM, or affect the UI. When user-controlled HTML enters a page without an appropriate processing policy, common risks are **Cross-Site Scripting (XSS)** or **HTML injection**.

**Sanitizing rich text** is the process of parsing an untrusted document or HTML fragment, **retaining only permitted structures**, removing or fixing dangerous elements, attributes, and values, and outputting content safe enough for the **intended display context**.

This lesson belongs to the **XSS and HTML injection** chapter of the injection prevention module. Its focus is choosing among **plain text, rich-text document models, and HTML**, designing an **allowlist policy**, using maintained HTML sanitizers, managing URLs/images/CSS, handling client-side and server-side paths, context-aware testing, and supplementary defenses like CSP and Trusted Types.

> **Core principle:** Never treat HTML strings from untrusted sources as privileged executable DOM. If a feature only needs text, render it as text. If formatting is required, permit only a **deliberate minimal markup subset**, sanitize with a real HTML parser, and verify where content enters the HTML sink.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the differences among **HTML escaping**, **HTML sanitization**, **Markdown rendering**, **URL validation**, and **context-aware output encoding**.
- Identify sinks such as **innerHTML**, **insertAdjacentHTML**, **document.write**, **dangerouslySetInnerHTML**, **v-html**, and other HTML-rendering APIs.
- Build a **rich-text allowlist** covering tags, attributes, URL schemes, media content, and size limits.
- Use maintained sanitizer libraries such as **DOMPurify** in the right environment and understand their limitations.
- Design pipelines ingesting data from editors, Markdown, pasted HTML, APIs, databases, queues, and emails without letting data be compiled or reparsed unintentionally.
- Distinguish risks of **stored XSS**, **reflected XSS**, **DOM-based XSS**, **mutation XSS**, **DOM clobbering**, **CSS/URL abuse**, and **second-order injection**.
- Test payloads with HTML, event handlers, URLs, SVG/MathML, DOM mutations, Unicode, encodings, links, and cross-tenant data on isolated fixtures.
- Pair sanitization with **CSP**, **Trusted Types**, upload controls, authorization, resource limits, and monitoring without mistaking those layers for sanitizer substitutes.

## 2. What is rich text and why is it risky?

**Plain text** is a character string not requiring the browser to interpret markup. For example:

~~~text
Hello, <b>Minh</b>!
~~~

If displayed via **textContent**, all characters, including less-than signs, appear literally as text.

**Rich text** describes both content and formatting:

~~~html
<p>Hello, <strong>Minh</strong>!</p>
<ul>
  <li>First item</li>
  <li>Second item</li>
</ul>
~~~

This is a useful HTML fragment for users. Yet when an application permits arbitrary HTML, data can include capabilities that a “formatted writing” feature never needed—such as scripts, event handlers, frames, forms, styles, or dangerous URLs.

### 2.1. Formatted content does not equal arbitrary HTML

| User need | Needed capability | Unneeded capability |
| --- | --- | --- |
| Writing comments | Paragraph, strong, em, list | Script, iframe, form, object |
| Internal documentation | Heading, list, quote, code, link | JavaScript event handlers |
| Product descriptions | Text formatting, policy-compliant links | Custom CSS and embedded scripts |
| Notification emails | Simple markup from trusted template | User-controlled raw HTML |
| Support notes | Inline formatting, code blocks | Arbitrary HTML network/file loads |
| CMS page authoring | Rich schema and managed assets | Exposing full DOM/runtime by default |

If business logic does not genuinely need custom HTML, **do not enable custom HTML**. An editor with bold and list toolbar buttons can store structured documents instead of accepting arbitrary HTML tags.

### 2.2. HTML stored in a database remains untrusted

A **descriptionHtml** database field may originate from users, partners, webhooks, or imported documents. Using prepared statements on save protects only the **SQL sink**; it does not make HTML safe when rendered later.

Example stored XSS flow:

~~~text
User creates post containing HTML
  → API saves string to database
  → staff member opens admin page
  → frontend assigns string into innerHTML
  → browser interprets HTML under page permissions
~~~

This is **stored XSS** if the markup can execute JavaScript in the browser. Saying “already stored in the system” is not a criterion for trust.

## 3. Distinguishing sanitize, escape, and encode

These three operations are often conflated in security reviews.

### 3.1. HTML escaping when formatting is not needed

If a field only displays a customer name, use a text node:

~~~javascript
const label = document.querySelector("#customer-name");
label.textContent = customerName;
~~~

The browser treats **customerName** as text, never parsing it as HTML.

In React:

~~~jsx
function CustomerName({ name }) {
  return <span>{name}</span>;
}
~~~

React normally escapes strings placed in JSX text content. There is no need to call an HTML sanitizer for a name field that only renders text. Using **innerHTML** just to display a name needlessly increases attack surface.

### 3.2. HTML sanitization when formatting must be preserved

Suppose the content is:

~~~html
<p>Hello <strong>Minh</strong>.</p>
~~~

If you escape the entire string, users see literal **<** and **>** characters and formatting is lost. For rich text, the application must parse HTML and keep permitted tags.

An appropriate sanitizer can retain **p** and **strong** while stripping scripts, event handlers, dangerous URLs, and disallowed structures.

**A sanitizer's job is not turning every input into an empty string or deleting all markup.** The goal is keeping the published formatting subset without granting execution capability.

### 3.3. Contextual output encoding

A value can enter many contexts:

| Target context | Example | Priority handling |
| --- | --- | --- |
| HTML text node | Content of span or p | **textContent** or template autoescape |
| HTML rich fragment | Article body with tags | HTML sanitizer + controlled sink |
| HTML attribute | Value of title or data-* | DOM `setAttribute` with fixed name and attribute type |
| URL | `href`/`src` attributes | URL parser, scheme/host policy, and proper encoding |
| JavaScript | Data inside scripts | Avoid interpolation; use safe JSON serialization/API |
| CSS | style or stylesheet | Avoid arbitrary CSS; map choices to classes |
| SQL | Persisting rich text data | Prepared statements/bind values |
| Shell | Asset filenames | Avoid shell; argument arrays and safe paths |

**A sanitized HTML fragment is not automatically safe in JavaScript strings, CSS, URLs, shells, or SQL text.** Every sink has its own boundaries and defenses.

### 3.4. Sanitization is not business validation

A script-free rich-text fragment can still be oversized, contain out-of-scope data, spoofed links, or spam. Also apply:

- Length, node count, and nesting depth limits;
- Verifying the user is permitted to edit the document;
- Content type and display-location checks;
- Moderation and link policies;
- Media/file limits and quotas;
- Context-specific output handling.

## 4. Trust boundaries and the rich-text pipeline

~~~mermaid
flowchart TD
    A["Editor, Markdown, pasted HTML,<br/>API, partner, or saved content"] --> B["Parse/schema validation<br/>size, type, ownership"]
    B --> C{"Display requirement?"}
    C --> D["Plain text<br/>textContent / JSX text"]
    C --> E["Rich-text JSON schema<br/>server/app-owned renderer"]
    C --> F["HTML fragment<br/>parse and allowlist-sanitize"]
    E --> G["Policy-safe DOM/HTML"]
    F --> G
    G --> H["Check URLs, assets,<br/>context, and CSP"]
    H --> I["Controlled HTML sink<br/>browser/email/PDF"]
    X["Risk: direct innerHTML,<br/>post-sanitize reparse/mutate"] -.-> I
~~~

In every pipeline, ask:

1. Who controls the **source**: user, partner, editor, imported data, AI-generated content, or developer?
2. Is content in **text**, **Markdown**, **editor JSON**, or **HTML**?
3. Does any operation turn it into HTML **after** the sanitize step?
4. Which tags/attributes/URLs are allowed by policy and why?
5. Where do the sanitizer and HTML parser run: browser, Node.js, email renderer, or PDF converter?
6. Do any editor helpers or plugins emit **raw HTML** themselves?
7. Is there **DOM mutation**, string concatenation, link rewriting, or syntax highlighting after sanitization?
8. Is data displayed across different tenants or user roles?
9. Could XSS appear when upgrading libraries, browsers, DOM implementations, or the sanitizer?

## 5. Designing an allowlist policy for rich text

The most effective defense selects a **minimal capability set** per business need, rather than stripping a few tag or attribute names commonly seen in payloads.

### 5.1. A minimal policy

Example for a notes app supporting only:

| Group | Allowed tags | Purpose |
| --- | --- | --- |
| Paragraph | **p**, **br** | Paragraphs and line breaks |
| Inline formatting | **strong**, **em**, **u**, **s** | Bold, italic, underline, strikethrough |
| Lists | **ul**, **ol**, **li** | Lists |
| Quotes | **blockquote** | Blockquotes |
| Code | **code**, **pre** | Non-executable code text |
| Links | **a** | `href` per URL policy only |
| Headings | **h2**, **h3** if needed | Subheadings |

An attribute allowlist might include only **href** and **title** for links. Exclude **style**, **on...**, **srcdoc**, **id/name**, or arbitrary custom attributes unless the product requires them.

**Note:** A tag allowlist is not safe by itself if attributes remain unrestricted. For example, **a** tags are relatively ordinary yet **href** still needs scheme checks. Permitted tags must also never carry event handlers.

### 5.2. Constructs to exclude from ordinary rich text

| Construct type | Why normally unneeded |
| --- | --- |
| **script** | Can execute JavaScript |
| **iframe** | Can embed external content/origins |
| **object**, **embed** | Embeds resources with complex behavior |
| **form**, **input**, **button** | Can create spoofed interactions, DOM clobbering |
| **style**, **link** | Alters CSS or loads external stylesheets |
| **svg**, **math** | Complex grammar/attributes/namespaces |
| **video**, **audio**, **source** | Large network/media attack surface |
| **img** | External resource requests, sizing/URL/metadata issues |
| Inline **style** | CSS can affect layout and UI |
| **onload**, **onclick**, event attributes | Connects markup to event handlers |
| **srcdoc**, **data:**, or out-of-policy URIs | Can embed/load unintended content |
| Uncontrolled **id**, **name** | Can cause DOM clobbering or collisions |
| Custom elements | Behavior depends on application JavaScript |

Not every tag in this table is dangerous in every browser/context. What matters is that **ordinary rich text needs none of these capabilities**, so omit them under least capability.

### 5.3. Tag/attribute allowlists vs blacklists

A blacklist like “strip **script** and any **onerror** string” fails easily because HTML parsers support encodings, entities, namespaces, attribute variants, malformed markup, and nested structures. Simple regexes cannot match browser parsers.

**Use a sanitizer with a real HTML parser** and an allowlist policy. Even if code uses a regex to spot suspicious keywords for telemetry, never treat it as a primary security layer.

### 5.4. Policies depend on the specific use case

A forum supporting only text formatting may exclude **img**. A documentation editor needing images can allow them via **server-issued asset IDs** instead of opening arbitrary **src** attributes.

An internal CMS needing custom embeds can use dedicated components—for instance, **videoId** from an allowlisted provider rendered by a controlled backend component. That does not mean letting all users write raw iframe HTML.

## 6. DOMPurify example: sanitizing HTML fragments in the browser

**DOMPurify** is a widely used HTML sanitizer for untrusted HTML/SVG/MathML content. In this scenario, we permit only a tiny HTML subset, leaving SVG/MathML disabled and disallowing custom CSS.

JavaScript example:

~~~javascript
import DOMPurify from "dompurify";

const RICH_TEXT_POLICY = Object.freeze({
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "u", "s",
    "ul", "ol", "li", "blockquote",
    "code", "pre", "h2", "h3", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
});

function sanitizeRichHtml(input) {
  if (typeof input !== "string") {
    throw new TypeError("rich text must be a string");
  }
  if (new TextEncoder().encode(input).length > 20_000) {
    throw new RangeError("rich text exceeds input budget");
  }

  return DOMPurify.sanitize(input, RICH_TEXT_POLICY);
}

const rawHtml = '<p>Hello <strong>Minh</strong></p>';
const cleanHtml = sanitizeRichHtml(rawHtml);

const container = document.querySelector("#article-content");
container.innerHTML = cleanHtml;
~~~

### 6.1. Why is this a sound approach?

- **Input is typed as string**; rejects arbitrary objects or implicit coercion to source.
- **Input size** is bounded prior to parsing to reduce resource exhaustion risks.
- **ALLOWED_TAGS** holds only required formatting tags.
- **ALLOWED_ATTR** keeps only link-related attributes, with no event handlers or styles.
- **DOMPurify** parses markup and evaluates attributes/URLs per sanitizer rules rather than custom regex.
- **innerHTML** receives only HTML sanitized under an explicit policy.

**Important limitation:** This example illustrates a DOMPurify configuration; it does not certify every possible HTML input or every browser/DOM implementation version as safe. Keep the library maintained, test policies, and layer additional controls per use case.

### 6.2. Do not mistake ALLOWED_ATTR for a complete URL policy

Allowing **href** does not make every **href** value valid. DOMPurify has URI-handling logic blocking unsafe schemes according to default configuration and library version.

If the product only permits **https://** to specific hosts, add a stricter URL policy. Never casually enable options allowing all URIs or relax protocols because legacy content fails to render properly.

**Separate responsibilities:**

- Sanitizer decides which HTML/attributes remain.
- URL policy decides whether destinations/schemes are business-valid.
- Routing and authorization decide whether the user may view/link to application resources.

### 6.3. Never alter output via HTML string concatenation after sanitization

An anti-pattern:

~~~javascript
const clean = sanitizeRichHtml(userHtml);

// UNSAFE: appending uncontrolled data
// into HTML string after sanitization.
container.innerHTML = clean + userProvidedFooterHtml;
~~~

After concatenation, the final output is no longer protected by the policy. If a user-supplied footer must be added, insert it in a separate **text node** or sanitize the entire composite fragment under the final policy.

Another dangerous variant is using a plugin to mutate sanitized DOM afterward, re-introducing forbidden attributes or assigning HTML from a new source. If a post-sanitization library can **reparse or mutate markup**, re-evaluate the entire pipeline.

### 6.4. Do not abuse DOMPurify hooks

DOMPurify supports advanced configs and hooks to customize sanitization decisions. Hooks can be useful yet can broaden policies if mishandled.

Review principles:

- Add hooks only when genuinely required by business contracts.
- Never use hooks to automatically mark raw markup as safe.
- Never re-enable event handlers or dangerous URI schemes.
- Never attach tenant/user stateful hooks onto a concurrently shared global instance without isolation.
- Thoroughly test tags, attributes, and encoded URL variants.
- Re-review after upgrading DOMPurify or the DOM implementation.

## 7. Server-side sanitization with DOMPurify and a DOM implementation

A Node.js application may need to sanitize **before saving**, **before returning server-rendered HTML**, or **before passing content to email/PDF**.

Running DOMPurify server-side requires a compatible **DOM implementation**, such as **jsdom**. This is not merely an incidental dependency: bugs in the DOM implementation can affect sanitizer outcomes.

JavaScript ESM example:

~~~javascript
import createDOMPurify from "dompurify";
import { JSDOM } from "jsdom";

const window = new JSDOM("").window;
const purifier = createDOMPurify(window);

const POLICY = Object.freeze({
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "u", "s",
    "ul", "ol", "li", "blockquote",
    "code", "pre", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
});

function sanitizeNoteHtml(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("note must be text");
  }
  if (Buffer.byteLength(raw, "utf8") > 20_000) {
    throw new RangeError("note is too long");
  }

  return purifier.sanitize(raw, POLICY);
}

const cleaned = sanitizeNoteHtml(
  "<p>Formatted <strong>note</strong></p>"
);

console.log(cleaned);
~~~

### 7.1. Assumptions of the example

- **Both DOMPurify and jsdom must be kept up to date with security advisories** and compatible with the running Node.js version.
- **POLICY** is configured for notes, not mechanically reusable for CMS pages needing media/iframes.
- **jsdom** provides a DOM for parsing; never use an unmaintained or mismatched DOM implementation.
- **Input size** is checked prior to parsing, yet depth/structure limits, request size limits, and application-tier resource quotas remain necessary.
- The illustrative snippet only returns cleaned HTML; **storage, caching, authorization, display, and email/PDF conversion** require additional design.

### 7.2. Server-side sanitization does not replace client-side safety

If the backend returns sanitized HTML and the frontend concatenates untrusted strings into HTML or feeds content through another renderer, vulnerabilities can reappear.

Conversely, sanitizing only client-side lets unsafe data be stored and later rendered by:

- Email services;
- Other admin dashboards;
- PDF generators;
- Mobile webviews;
- Internal search tools;
- Other integrations not sharing the same sanitizer.

**Common defensive choice:** validate inputs and sanitize per policy on write or acceptance of rich text, while ensuring **every final HTML sink** uses data matching its context and current policy. Never assume sanitizing once keeps all downstream consumers safe forever.

### 7.3. Sanitizer policy versioning

Content sanitized under an older policy version may need re-rendering under a new policy. If storing both raw and sanitized HTML:

- Raw input must sit in strictly permission-controlled storage, never rendered directly;
- Every render/publication must pass the current policy;
- Cache keys should include policy/engine version;
- When policies change, invalidate or migrate cached HTML;
- Never build a fallback “if sanitizer fails, return raw HTML.”

If business rules do not require preserving raw input, storing only the canonical sanitized representation reduces operational risk. Decide based on editing needs, data fidelity, and migration procedures.

## 8. React, Vue, Angular, and DOM sinks

### 8.1. React: default to JSX text

Safer for text:

~~~jsx
function CustomerComment({ commentText }) {
  return <p>{commentText}</p>;
}
~~~

When rich HTML is needed:

~~~jsx
import DOMPurify from "dompurify";

const RICH_TEXT_POLICY = {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "ul", "ol", "li",
    "blockquote", "code", "pre", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false
};

function RichComment({ html }) {
  const safeHtml = DOMPurify.sanitize(
    String(html ?? ""),
    RICH_TEXT_POLICY
  );

  return (
    <article
      className="rich-comment"
      dangerouslySetInnerHTML={{ __html: safeHtml }}
    />
  );
}
~~~

**Note:** **dangerouslySetInnerHTML** is an **HTML sink**, not a sanitization mechanism. This code is safer because it invokes the sanitizer right where data enters the sink. With SSR/hydration, account for server/client sanitizer environments and avoid differing policies causing markup mismatches.

Never use **dangerouslySetInnerHTML** merely to display paragraphs needing no formatting.

### 8.2. Vue: v-html needs sanitized HTML

In Vue, **v-html** inserts raw HTML. When values come from users, sanitize per policy before passing to **v-html**, or use a rich-text renderer component that builds only permitted nodes.

Do not assume Vue automatically sanitizes content passed through **v-html**. Ordinary interpolations such as **{{ message }}** are handled differently from raw HTML bindings.

### 8.3. Angular: built-in sanitizer has specific semantics

Angular handles certain HTML/URL/style security contexts automatically. However, calling APIs like **bypassSecurityTrustHtml** is an **assertion of trust**, not a sanitization operation. Never call bypass with user-controlled HTML just to silence warnings.

Understand Angular's **security contexts**, differences among HTML/URL/Resource URL, and exact behavior of your deployed Angular version. If the product needs a strict rich-text policy, apply an appropriate sanitizer/renderer before passing data into components.

### 8.4. DOM APIs requiring review

| Sink | Meaning | Preferred option |
| --- | --- | --- |
| **textContent** | Displays literal text | Use for plain text |
| **createTextNode** | Creates text node | Use for simple data |
| **innerHTML** | Parses HTML fragment | Only with sanitized/trusted HTML |
| **outerHTML** | Replaces node markup | Avoid with untrusted data |
| **insertAdjacentHTML** | Parses and inserts HTML into DOM | Only with controlled markup |
| `document.write` | Writes HTML to document | Avoid in modern apps |
| **dangerouslySetInnerHTML** | React raw HTML sink | Sanitize + clear policy |
| **v-html** | Vue raw HTML sink | Sanitize + clear policy |
| **iframe.srcdoc** | Embeds HTML document | Avoid for arbitrary rich text |

Also review Markdown/editor/notification plugins that call raw HTML sinks internally, even if **innerHTML** never appears in main application code.

## 9. URLs in rich text: protocols, hosts, and paths

A URL is not merely a display string. Placed in **href**, browsers process URLs by scheme and browsing environment.

### 9.1. Separate link text and link target

A document may contain:

~~~html
<a href="https://docs.example.org/guide">View guide</a>
~~~

**Link text** is displayed content. **href** determines navigation behavior. Both must be controlled independently.

A policy might specify:

- Allow only **http:** and **https:** for external links;
- Optionally allow internal relative URLs under a separate contract;
- Disallow schemes that can execute or access unintended resources;
- Disallow **data:** or **blob:** in user-content links if unnecessary;
- Enforce host allowlists for special features;
- When opening in a new tab, ensure appropriate **rel=noopener noreferrer**;
- Display text must never be treated as proof of a trusted destination host.

### 9.2. Use URL parsers instead of startsWith

Helper checking external absolute links:

~~~javascript
function approvedExternalHttpUrl(value) {
  if (typeof value !== "string" || value.length > 2048) {
    return null;
  }

  let url;
  try {
    url = new URL(value);
  } catch {
    return null;
  }

  if (url.protocol !== "https:" &&
      url.protocol !== "http:") {
    return null;
  }

  if (url.username || url.password) {
    return null;
  }

  return url.href;
}
~~~

This function **only illustrates a URL policy for absolute http/https links**. It performs no host allowlisting, no internal address classification, and is unsuitable as an **SSRF defense** for backend URL fetchers.

For links inside rich-text HTML, use a sanitizer with a verified URL policy. If the product requires strict host allowlists, it is easier to store **link targets as typed fields** and let the renderer build **href** attributes from validated values.

### 9.3. Do not let templates or sanitizers fetch URLs automatically

An HTML sanitizer's job is controlling markup, not fetching URLs by default to inspect them. If the backend later generates link previews or fetches images from user-supplied URLs, that introduces a new **SSRF/network boundary**.

A URL safe for users to click in a browser may be unsafe for the server to fetch. Both flows need independent policies covering DNS resolution, IP ranges, redirects, authentication, and egress.

### 9.4. URL-encoded and entity-encoded forms

Inputs can represent values through HTML entities, whitespace, control characters, or varied encodings. Never search only for **javascript:** using case-sensitive regex.

HTML and URL parsers interpret content before the browser decides navigation. Maintained sanitizers must be configured properly, and encoding variants tested. When writing URL policies for structured data fields, parse first and inspect the **URL object's protocol property** instead of raw string matching.

## 10. Images and media: pick asset IDs instead of raw HTML

Images are a common rich-text requirement. Simply adding **img** and **src** to the allowlist expands risk surface:

- Browsers fetch resources from external domains, enabling tracking;
- Large images, data URL payloads, or complex media;
- Abuse of URL/proxy endpoints;
- Uploaded files lacking content-type verification;
- SVGs rendered in inappropriate contexts;
- Resources swapped after the article is saved.

### 10.1. Design around managed assets

An editor can save:

~~~json
{
  "type": "image",
  "attrs": {
    "assetId": "asset_abc123",
    "alt": "Workflow diagram"
  }
}
~~~

Backend checks:

1. Is the user authorized to attach this asset to the document?
2. Does the asset belong to the appropriate tenant/owner?
3. Are media type and size verified, and necessary scanning/checks completed?
4. Does the image have a server-issued URL and proper caching policy?
5. Is **alt** rendered safely as text/attribute, never as HTML?
6. Are image counts and output sizes bounded by quotas?

The application-owned renderer then constructs **img** with **src** resolved from the asset ID, instead of accepting a raw user-submitted img tag.

### 10.2. SVG and MathML need separate policies

SVG and MathML carry namespaces, attributes, and behaviors far more complex than basic HTML subsets. A policy needing only paragraphs, bold, and lists should leave SVG/MathML disabled.

If vector graphics are needed, consider converting assets to controlled raster formats or using a dedicated, isolated, carefully tested SVG pipeline. Never just add **svg** to the allowlist because “it's just an image.”

### 10.3. Iframe embeds need server-owned components

If embedding video is required:

~~~json
{
  "type": "videoEmbed",
  "provider": "approvedProvider",
  "videoId": "exampleVideo123"
}
~~~

The renderer can map provider and videoId to a controlled iframe with host allowlist, proper sandbox/allow attributes, and Content Security Policy. Never let users submit raw iframes or arbitrary URLs hoping a sanitizer resolves all permission and content-origin risks.

## 11. CSS and the style attribute

CSS does not equal JavaScript, yet still creates security or UX impacts when users control arbitrary styles:

- Covering buttons or building spoofed overlays;
- Moving/hiding critical content;
- Creating confusing layouts;
- Triggering network requests via certain CSS constructs;
- Causing heavy rendering complexity;
- Affecting surrounding content if CSS is not isolated.

If only accent color and alignment are needed, use enums:

~~~json
{
  "alignment": "center",
  "tone": "neutral"
}
~~~

The renderer maps them to developer-controlled classes:

~~~javascript
const ALIGN_CLASS = {
  left: "rt-align-left",
  center: "rt-align-center",
  right: "rt-align-right"
};

const TONE_CLASS = {
  neutral: "rt-tone-neutral",
  subtle: "rt-tone-subtle"
};
~~~

Never accept raw **style="..."** from users to insert into the DOM. If the product genuinely needs advanced rich-text CSS, enforce dedicated CSS sanitization, restrict properties/values, and threat-model layout/network impacts. **An HTML sanitizer does not automatically prove arbitrary CSS is safe.**

## 12. DOM clobbering and scriptless HTML structures

**DOM clobbering** occurs when HTML elements or attributes (such as **id**, **name**) interfere with how JavaScript accesses properties on `document`/`window` or form collections, colliding with variables/objects expected by the application.

For instance, an app uses global variable names or unguarded DOM property lookups. If user HTML can create elements with arbitrary **id/name**, the app can be affected even though the sanitizer stripped **script**.

### 12.1. Shrink surface via the allowlist

A rich-text policy rarely needs **id**, **name**, **form**, **input**, **button**, or interactive controls. Removing them from the policy reduces DOM clobbering and UI spoofing risk.

Additional safeguards:

- Do not rely on global named properties of window/document to look up application objects;
- Use **querySelector** or explicit application-managed refs;
- Do not place arbitrary user HTML inside containers holding sensitive controls;
- Keep JavaScript code from trusting unvalidated values read from the DOM;
- Consider isolating content inside a sandboxed document/iframe if the threat model demands it, with strict origin and messaging policies.

### 12.2. Do not assume blocking scripts alone suffices

A web page's experience can be altered without executing JavaScript. HTML injection can spawn fake buttons, fake forms, obscure content, or insert phishing links. An allowlist restricted to text-formatting tags also reduces UI redressing inside rich-text regions.

## 13. Mutation XSS and HTML changes after sanitization

**Mutation XSS (mXSS)** involves cases where markup passes through parsing, serialization, or DOM mutations such that the final interpretation differs from the sanitizer layer's assumptions. Risk depends on browser, DOM implementation, sanitizer version, and input structure.

### 13.1. Signs requiring review

- Sanitizer runs under one DOM parser, yet output is parsed in a different environment;
- A library adds/edits attributes after sanitization;
- Code concatenates raw HTML onto sanitized strings;
- A syntax highlighter or Markdown plugin replaces content using **innerHTML**;
- The renderer switches across SVG/MathML/HTML namespaces;
- A template engine compiles content again after the sanitizer returns;
- HTML fragments are re-serialized multiple times through different constructs.

**Never write a manual regex sanitizer to deal with mXSS.** Use maintained libraries and regression tests against exact target browsers/DOM implementations.

### 13.2. Practical rules

- Sanitize **close to the final HTML sink** or maintain an explicit contract that output goes unmodified.
- Disallow post-sanitization mutations that build new HTML structures from raw user strings.
- If additional formatting is needed, use DOM APIs with text nodes and validated attributes, or rebuild markup from a structured document.
- Test the entire parse → sanitize → render → DOM serialization pipeline in target environments.
- Track security advisories for browsers, sanitizers, jsdom, editors, and Markdown renderers.

### 13.3. Browsers and servers can differ

An HTML snippet processed in jsdom and shipped to a browser can experience version-specific parser semantics. Never infer safety solely from a server unit test. Use real-browser integration tests for high-risk use cases.

## 14. Markdown is not inherently a safe format

Many products let users write Markdown instead of HTML. However, rendered Markdown ultimately produces HTML, and some Markdown parsers permit raw HTML or link/image extensions.

### 14.1. Proper pipeline

~~~text
User-submitted Markdown
  -> enforce size and type limits
  -> Markdown parser with restricted config
  -> HTML fragment
  -> allowlist-based HTML sanitizer
  -> controlled HTML sink
~~~

If the parser supports **disabling raw HTML**, enable that option when unneeded. Yet **disabling raw HTML alone is not absolute proof of safety**; link URLs, extensions, parser versions, and sinks must still be checked.

### 14.2. Do not sanitize Markdown source with an HTML sanitizer and stop there

An HTML sanitizer inspecting plain Markdown source has not yet seen the tags and attributes the Markdown renderer will generate. If you run the sanitizer **before Markdown converts to HTML**, then render Markdown afterward, the newly generated HTML bypasses the policy.

**Sanitize the form actually fed into the HTML sink**, or use an AST-based renderer with proven allowlists and encoding.

### 14.3. Link/image syntax and plugins

Markdown supports links and images; plugins can emit arbitrary HTML. Test:

- Links with special schemes and encodings;
- Image references and out-of-policy URLs;
- Embedded HTML if supported by parser;
- Fenced code blocks containing HTML;
- Tables/footnotes/extensions;
- HTML emitted by syntax highlighters or math renderers;
- Copy/paste from other editors.

A code sample in Markdown containing markup must display **as code**, never parsed as executable HTML in the browser.

## 15. Rich-text JSON/AST: an option reducing risk

Some editors like ProseMirror/Tiptap or similar systems can store a **structured document model** instead of arbitrary HTML.

Simple example:

~~~json
{
  "type": "doc",
  "content": [
    {
      "type": "paragraph",
      "content": [
        { "type": "text", "text": "Hello " },
        {
          "type": "text",
          "text": "Minh",
          "marks": [{ "type": "strong" }]
        }
      ]
    }
  ]
}
~~~

The backend can validate the schema: permitting only paragraph, text, strong, em, list, link, with depth, node count, and length limits. Application-owned renderers build DOM nodes or properly escaped HTML.

### 15.1. This is not automatic proof of safety

Editor JSON can contain custom nodes or attrs such as:

~~~json
{
  "type": "rawHtml",
  "attrs": {
    "html": "<div>...</div>"
  }
}
~~~

If the renderer trusts and inserts `attrs.html` verbatim into the DOM, the vulnerability persists. **Allowlist nodes/marks/attributes**, never trusting arbitrary structures merely because they are JSON.

### 15.2. Benefits of a document model

- Easy to limit rich-text features strictly to actual toolbar controls;
- Easy to check node types, depth, and counts;
- Avoids parsing arbitrary HTML in the main rendering path;
- Allows controlling link URLs as typed data;
- Media is referenced by asset ID rather than raw HTML;
- Can render to HTML, plain text, or other formats with separate renderers.

Still, when accepting pasted/imported HTML to convert into the model, **the import step still needs a safe parser and policy**; never implicitly trust clipboard content.

## 16. Pasting from Word, email, and external sources

Pasted HTML is an easily overlooked input flow. WYSIWYG editors let users paste content from:

- Other websites;
- HTML emails;
- Microsoft Word or office suites;
- Legacy CMSes;
- HTML files;
- Clipboards holding both text/html and text/plain.

Content may carry inline styles, classes, tracking images, Office-specific markup, HTML entities, or tags outside the editor schema.

### 16.1. Import policy

1. Prefer converting pasted content into a schema-validated **editor document model**.
2. Keep only published formats, e.g., bold/list/quote/link.
3. Strip styles, classes, event handlers, arbitrary IDs, and unnecessary Office markup.
4. Route images through controlled upload flows or asset IDs.
5. Never let the backend automatically fetch URLs from pasted text for previews without an SSRF policy.
6. When outputting HTML, the final sanitizer/renderer still enforces policy.
7. Verify output across browsers, emails/PDFs if content is reused in multiple places.

### 16.2. Watch out for multi-step data paths

A passage may be pasted → converted to Markdown → saved → rendered to HTML → emailed → copied to an admin panel. If each step has different policies, data harmless in one context can become markup in another.

Define a **canonical representation**, trust provenance, version, and sanitizer policy at output points.

## 17. Sanitization in HTML emails and PDFs

An application may send rich text via email or generate PDFs from HTML. Each environment has a different renderer and capability set from ordinary browsers.

### 17.1. HTML email

Email clients have inconsistent HTML/CSS support and may handle links/images differently. If email content includes user-entered sections:

- Keep email layouts/templates server-owned;
- Insert user text as plain text or separately sanitized rich fragments;
- Permit only essential tags/attributes;
- Disallow arbitrary raw iframes/forms/scripts/styles;
- Account for tracking pixels, remote images, and URL policies;
- Provide plain-text alternatives where appropriate.

A browser-targeted sanitizer does not guarantee all email clients parse identically. Test on target email environments and never create escaping bypass helpers.

### 17.2. PDF generators

Some HTML-to-PDF libraries can fetch remote URLs, open local files, or process CSS, JavaScript, and embedded assets depending on configuration. This creates a new threat surface beyond XSS.

A fragment sanitized for browsers does not prove safety for a PDF renderer. You should:

- Disable JavaScript or external resource loading when unnecessary;
- Use managed assets;
- Limit size and rendering time;
- Run the converter in a low-privilege worker with restricted filesystem/network access;
- Prevent users from controlling arbitrary file paths or URLs;
- Keep template layouts backend-owned;
- Test for resource exhaustion and accessed resources.

## 18. CSP and Trusted Types are supplementary defenses

### 18.1. Content Security Policy

**Content Security Policy (CSP)** can mitigate some XSS consequences by restricting script, object, resource origins, and embedding behavior. Yet CSP does not replace an HTML sanitizer.

Example directional policy to tailor to your application:

~~~text
Content-Security-Policy:
  default-src 'self';
  script-src 'self';
  object-src 'none';
  base-uri 'self';
  frame-ancestors 'self';
~~~

This is a guiding example, not a complete policy for every app. Apps using inline scripts may need nonces/hashes by design; never relax policies with **unsafe-inline** merely to mask an implementation flaw when the source can be fixed.

**What CSP helps mitigate:** restricts loading/executing certain resource types. A DOM injected with unintended HTML can still spoof UI, create malicious links, or leak content in ways CSP cannot fully prevent.

### 18.2. Trusted Types

**Trusted Types** is a browser mechanism requiring certain dangerous DOM sinks to accept values produced by declared policies rather than arbitrary strings. It helps centralize where HTML enters the DOM and lowers the risk of developers forgetting to sanitize.

However:

- Trusted Types is effective only on supporting browsers and sinks;
- The **createHTML** policy must genuinely sanitize or permit only trusted markup;
- Creating a policy that returns raw input unchanged is not a security solution;
- Never insert bypasses in render paths merely because migration is hard;
- Deploy corresponding CSP and test compatibility.

### 18.3. Principle-based Trusted Types integration example

An application can define a policy creating **TrustedHTML** via DOMPurify, then require HTML sinks to consume values through that policy. When combining DOMPurify and Trusted Types, pay attention to sanitizer modes returning **TrustedHTML**: inside a policy's **createHTML** callback, the callback must return the exact value type expected by the Trusted Types API rather than wrapping an incompatible nested TrustedHTML.

**Do not blindly copy old example configs without checking your browser, DOMPurify, and CSP versions.** Verify in the real app and keep HTML sinks inside a reviewed module.

## 19. Authentication and authorization: safe rich text can still violate permissions

Sanitization protects **markup**, not whether a user is allowed to read, edit, or publish content.

### 19.1. Another tenant's stored content

A comment belonging to tenant A may be completely valid script-free HTML. Yet if tenant B can read this comment due to missing authorization, that is data exposure.

Check:

- Is the caller permitted to view/edit/delete the post?
- Are tenant/owner derived from trusted identity?
- Do saved fragments and assets belong to the right tenant?
- Are internal links built only from resources the user is authorized to view?
- Do preview/share/export endpoints enforce the same permission policies?

### 19.2. Publish permissions differ from edit permissions

Someone allowed to create a draft is not automatically allowed to publish a page organization-wide. Sanitization does not grant moderation or content-approval authority.

Rich text can still hold phishing text or leak PII even when markup is safe. Content moderation, audit, and publishing workflows still need separate design.

### 19.3. Caching and cross-tenant policies

If the app caches sanitized HTML:

- Cache keys should factor in document ID, tenant/visibility, and policy version where appropriate;
- Never cache tenant A's data under a shared key accessible to tenant B;
- Never mix admin/user contexts during rendering;
- Never let one tenant alter global sanitizer policies for another tenant.

## 20. Test structure for sanitizing rich text

Testing must prove more than “script tags were removed.” Verify:

1. Valid markup **is preserved per contract**.
2. Out-of-policy markup **creates no unintended capabilities**.
3. Plain-text data **is not rendered as HTML** when unnecessary.
4. URLs and media **follow business policies**.
5. No post-sanitization mutations introduce dangerous markup.
6. Real output in browsers/emails/PDFs **is controlled**.
7. No cross-tenant data exposure occurs.
8. Resource usage stays within quotas.

### 20.1. Test oracle for valid data

Given input:

~~~html
<p>Hello <strong>Minh</strong>.</p>
<ul><li>A</li><li>B</li></ul>
~~~

Expected:

- Paragraph, strong, ul/li remain;
- Text content is not lost or altered outside policy;
- No unexpected attributes appear;
- Output renders properly when parsed into DOM;
- No side effects or external resource loads occur.

Given input containing a **script element**, expect **no script element remains** in the resulting DOM and no JavaScript executes in the test environment.

### 20.2. Test matrix

| ID | Category | Input / scenario | Expected result |
| --- | --- | --- | --- |
| RT-01 | Plain text | String containing less-than/greater-than signs | Renders as text, creates no tags |
| RT-02 | Formatting | Paragraph, strong, em | Preserves permitted markup |
| RT-03 | Lists | Valid ul/ol/li | Preserves list structure |
| RT-04 | Code | HTML-like text inside pre/code | Displays as code, does not execute |
| RT-05 | Script | HTML with script element | No script executes |
| RT-06 | Events | Tags with onload/onclick/onerror | Event handlers stripped |
| RT-07 | Form | form, input, button | Removed per policy |
| RT-08 | Iframe | iframe/srcdoc | No embed capability remains |
| RT-09 | Object | object/embed | Removed per policy |
| RT-10 | SVG | SVG element/namespace | No SVG if HTML-only policy |
| RT-11 | MathML | math namespace | No MathML if unsupported |
| RT-12 | Style | style tag and style attribute | Removed |
| RT-13 | Class/ID | Unpermitted id, name, class | Stripped from output |
| RT-14 | Valid link | https href | Link preserved if permitted by policy |
| RT-15 | Bad link scheme | href with script-like scheme | Dangerous URL not kept |
| RT-16 | URL encoding | URL using entities/control chars/whitespace | Does not bypass URI policy |
| RT-17 | Link text | Link text containing special HTML | Displays exact text per context |
| RT-18 | Target blank | Link opening new tab | Appropriate rel or target disallowed |
| RT-19 | Image | Arbitrary img/src | Removed if policy disallows images |
| RT-20 | Asset | Image node with valid assetId | Renderer uses server-managed URL only |
| RT-21 | Paste | Content from Word/email with styles | Converted to permitted subset |
| RT-22 | Markdown | Markdown with raw HTML | Raw HTML blocked or sanitized post-render |
| RT-23 | Nested markup | Deeply nested/malformed HTML | Sanitizer stays stable within quota |
| RT-24 | Large input | Content exceeding byte limit | Rejected before parsing |
| RT-25 | Long output | Fragment expanding to huge output | Blocked per quota |
| RT-26 | mXSS | Parse/serialize/reparse discrepancy | Creates no out-of-policy markup |
| RT-27 | Post-mutation | Plugin modifies HTML after sanitization | Final sink detected and guarded |
| RT-28 | Stored content | Rich HTML stored in DB | Rendered under current policy |
| RT-29 | Preview | Editor preview page | Same policy or explicit boundary |
| RT-30 | Admin | Admin page renders user comment | Sanitizer never skipped just because viewer is admin |
| RT-31 | Tenant | Tenant B accesses A's content/asset | Authorization denies |
| RT-32 | Email | Rich fragment placed in email | Matches HTML email policy |
| RT-33 | PDF | Renderer with external resource capability | Network/file policy blocks excess access |
| RT-34 | Browser | Real browser vs jsdom | No dangerous DOM mutations appear |
| RT-35 | Upgrade | DOMPurify/jsdom/browser upgraded | Regression suite continues to PASS |
| RT-36 | CSP | HTML sink meets out-of-policy content | CSP assists, not treated as sanitizer |
| RT-37 | Trusted Types | DOM injection sink on supporting browsers | Policy enforces appropriate TrustedHTML usage |
| RT-38 | Link sharing | User inserts link to out-of-scope record | Backend checks permission when accessing record |
| RT-39 | Race/cache | Two tenants render concurrently | No policy/context mixing |
| RT-40 | Failure | Sanitizer throws exception | Fails closed, never returns raw HTML |

### 20.3. Testing with DOMPurify

Illustrative unit test example:

~~~javascript
import assert from "node:assert/strict";
import createDOMPurify from "dompurify";
import { JSDOM } from "jsdom";

const window = new JSDOM("").window;
const sanitizer = createDOMPurify(window);

const policy = {
  ALLOWED_TAGS: [
    "p", "strong", "em", "ul", "ol", "li", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false
};

function clean(html) {
  return sanitizer.sanitize(html, policy);
}

const valid = clean("<p>Hello <strong>world</strong></p>");
const validHost = window.document.createElement("div");
validHost.innerHTML = valid;

assert.equal(validHost.querySelectorAll("p").length, 1);
assert.equal(validHost.querySelectorAll("strong").length, 1);

const untrusted = clean(
  '<p onclick="notAllowed()">Hello</p>'
);
const unsafeHost = window.document.createElement("div");
unsafeHost.innerHTML = untrusted;

assert.equal(unsafeHost.querySelectorAll("[onclick]").length, 0);

const blocked = clean(
  '<script>notAllowed()</script><p>Text</p>'
);
const blockedHost = window.document.createElement("div");
blockedHost.innerHTML = blocked;

assert.equal(blockedHost.querySelectorAll("script").length, 0);
~~~

**Note:** This example uses dummy function names to describe test data, without requiring malicious scripts to execute. Unit tests verify only select behaviors; they do not certify a sanitizer against all XSS variants. Test against target browsers and exact library versions in your deployment environment.

### 20.4. Testing URLs

Test valid **https** links and out-of-policy URI cases. For products allowing only http/https, links with other protocols must be stripped or neutralized.

Do not write tests comparing input and output strings character-for-character when a sanitizer may normalize HTML representations; instead, parse output and inspect the **DOM tree, tags, attributes, and URL protocols** post-sanitization.

### 20.5. Performance testing

Large inputs and malformed markup can make parsers/sanitizers consume high CPU or memory. Test:

- Request size;
- Node depth;
- Attribute count;
- Link count;
- Output size;
- Render duration;
- Number of concurrent sanitization jobs;
- Memory usage in Node.js/browser/worker.

Run stress tests in isolated environments with quotas. Never use extreme resource-exhaustion strings on production to prove DoS.

## 21. Common mistakes

### “Just use regex to strip script and onerror”

Insufficient. HTML is a language with complex parsing, encoding, namespaces, and semantics. Regex blacklists miss alternate execution forms. Use a maintained HTML sanitizer with a clear allowlist.

### “HTML-escaping still keeps rich text”

Escaping the entire fragment displays formatting tags as text. For features needing rich HTML, use an appropriate sanitizer or a document model rendered via a trusted renderer. For plain text, escaping/`textContent` is right.

### “Sanitized on save so no need to think on display”

Uncertain. Policies can change, content can be edited, other consumers may use different renderers, or the frontend might append HTML post-sanitization. Maintain an end-to-end security contract and guard final HTML sinks.

### “DOMPurify allows href so all URLs are safe”

No. URI policies must fit the product; navigation links, redirects, schemes, hosts, and server-side fetches need separate evaluation. Never relax allowed URI settings lightly.

### “An HTML sanitizer prevents SSRF when the server fetches links”

False. Sanitizers handle markup rendered in browsers, whereas SSRF concerns backend URL/network access. A URL fine to click may be unsafe for the server to fetch.

### “CSP blocks scripts so rendering raw HTML is fine”

No. CSP mitigates impact yet does not replace sanitization, and HTML injection can still spoof UI, create links, or alter DOM structure.

### “React/Vue auto-escape everything including raw HTML sinks”

No. JSX/Vue text interpolation differs from **dangerouslySetInnerHTML** and **v-html**. When using raw HTML sinks, developers must control markup sources and sanitizer policies.

### “Angular bypassSecurityTrustHtml is a sanitizer”

No. Bypass APIs assert the content is already trusted; using them with uncontrolled HTML can disable framework defenses.

### “Markdown is safe because users don't write HTML”

Not automatically. Markdown renderers can allow raw HTML, URLs, images, or plugins emitting HTML. Configure parsers and sanitize output, or use an allowlisted AST renderer.

### “HTML has only harmless tags so attributes don't need checking”

No. An ordinary tag can carry event handlers or inappropriate URLs. Allowlists must cover tags, attributes, and value semantics.

### “No script tags remain so there's definitely no XSS”

No. Event handlers, URL schemes, mutations, DOM clobbering, SVG/MathML, or other sinks can create risk. A comprehensive HTML fragment policy and environment-accurate testing are required.

### “Sanitizing first and concatenating raw HTML later is fine”

False. Any untrusted markup appended after sanitization can break boundaries. Keep new data in text nodes or pass the entire final fragment through policy.

### “Rich editors only output valid HTML so their output is trusted”

No. Users can intercept network requests, paste different HTML, or use modified editor builds. The server must validate received data, and output sinks must remain protected.

### “Running the sanitizer client-side suffices for all consumers”

No. Email/PDF/admin/mobile may render the same data in different environments. Policies must match each sink; stored data never becomes trusted HTML by default.

### “DOMPurify on Node always matches browsers”

Uncertain. Results depend on the DOM implementation and library version. Keep DOMPurify/jsdom updated, run regression tests, and verify in real browsers.

### “To allow images, just permit arbitrary img + src”

That expands content capabilities broadly. Better is policy-controlled asset uploads, storing asset IDs, and rendering via app-managed URLs with permission/size/media-type checks.

### “HTML-safe content is automatically authorized for publishing”

No. Owner, tenant, review, publish, moderation, and personal-data rules still apply. Sanitization does not replace authorization.

## 22. Pull request review checklist

- [ ] Identified which fields need plain text only vs genuinely needing rich text.
- [ ] Plain text rendered via `textContent`/JSX interpolation, never `innerHTML`.
- [ ] Rich text has schema/policy covering tags, attributes, URLs, media, depth, and size.
- [ ] No arbitrary HTML/CSS/JS accepted when business logic does not require it.
- [ ] Maintained HTML-parser-based sanitizer used, never regex blacklists as primary defense.
- [ ] Disallowed scripts, event handlers, arbitrary iframes/forms/objects/embeds/styles.
- [ ] SVG/MathML/custom elements disabled unless explicitly required.
- [ ] URL schemes and link destinations follow policy; HTML escaping is not treated as URL validation.
- [ ] Links opening in new tabs carry appropriate `rel` attributes if supported.
- [ ] Images/media managed via asset IDs, upload checks, and authorization.
- [ ] Disallowed unnecessary `id`/`name` or structural DOM to mitigate DOM clobbering.
- [ ] No misuse of `SafeString`, triple-stash, `bypassSecurityTrustHtml`, or raw HTML helpers.
- [ ] Markdown parsers, syntax highlighters, and rich editor plugins reviewed as HTML producers.
- [ ] Sanitized after Markdown converts to HTML, or using an allowlisted AST renderer.
- [ ] No raw HTML concatenation or risky mutations after sanitization.
- [ ] Final HTML sinks controlled; CSP/Trusted Types considered on supporting browsers.
- [ ] DOMPurify and jsdom pinned/updated to safe versions with security regression tests.
- [ ] Server/client/SSR/email/PDF policies explicitly defined with no fallback returning raw HTML.
- [ ] Byte input limits, size/depth/node/output bounds, and quotas enforced.
- [ ] Data from databases, queues, partners, and paste/clipboard treated as untrusted.
- [ ] Raw/sanitized storage policy and versioned cache invalidation defined if needed.
- [ ] Authorization verified when viewing/editing/publishing documents and attaching assets.
- [ ] No cross-tenant cache or render context mixing.
- [ ] Unit/integration tests cover event handlers, URLs, SVG, malformed HTML, mXSS, DOM clobbering, and rendering contexts.
- [ ] Error logs omit raw secrets and never return stack traces; sanitizer failures fail closed.
- [ ] Tracking updates to editors, sanitizers, DOM implementations, browsers, and HTML-to-PDF renderers.

## 23. Self-assessment questions

**Question 1.** When only displaying a customer's name, should `innerHTML` or `textContent` be used?

**Answer:** Prefer **textContent** or default template escaping. A name is text, needing neither an HTML parser nor a rich-text sanitizer; `innerHTML` opens unnecessary XSS surface.

**Question 2.** Why can't you just delete `<script>` tags to make HTML safe?

**Answer:** HTML also has event handlers, URL schemes, namespaces, DOM mutations, forms, styles, and other constructs. A context-aware sanitizer with a tag/attribute/value allowlist is required.

**Question 3.** What is the difference between HTML escaping and HTML sanitization?

**Answer:** Escaping renders special characters literally as text, suitable for plain text. Sanitization parses markup, preserves a policy-compliant HTML subset, and strips out-of-policy capabilities, suitable for rich text.

**Question 4.** Why can a Markdown editor still produce XSS?

**Answer:** Markdown renderers can turn links/images/raw HTML or plugin output into HTML. If emitted HTML is uncontrolled, the browser parses untrusted markup. Proper parser config and sanitizer/AST renderer are required.

**Question 5.** An API sanitized HTML on save. The frontend appends a request-supplied footer and calls `innerHTML`. Is this safe?

**Answer:** No. The unsanitized footer enters past the boundary and can become arbitrary markup. Use a text node or sanitize the entire final fragment per policy.

**Question 6.** Why do link URLs need a dedicated policy even when the `a` tag is allowlisted?

**Answer:** The `href` attribute governs navigation behavior. Scheme, host, and encoding carry different security semantics from tag names. Sanitizer URI policies and business URL validation are needed.

**Question 7.** Why does a worker generating PDFs from rich-text HTML need file/network access restrictions?

**Answer:** HTML-to-PDF renderers can load external URLs or open local resources depending on configuration. Browser sanitizers do not prevent backend renderers from accessing files/networks; converter sandboxing and resource-origin policies are required.

**Question 8.** Does Trusted Types replace an HTML sanitizer?

**Answer:** No. Trusted Types requires certain sinks to receive values created through policies, yet policies must actually sanitize/validate sources. A policy returning raw input unchanged remains unsafe.

**Question 9.** Does a rich-text JSON document automatically prevent XSS?

**Answer:** No. It helps through schema and controlled renderers, yet custom nodes/attributes like `rawHtml` or link URLs can still become dangerous sinks if unchecked.

**Question 10.** Why should users not control arbitrary CSS styles in posts?

**Answer:** CSS can alter layout, hide/overlay content, or trigger unintended remote resource loads. Map typed choices to application-owned classes instead.

**Question 11.** What makes DOM clobbering different from script-tag injection?

**Answer:** DOM clobbering leverages elements/attributes like `id`/`name` to alter how JavaScript accesses objects/DOM, even with no script in the fragment. Rich-text policies should exclude unnecessary constructs and apps should avoid relying on named global properties.

**Question 12.** Why can a post with zero XSS still be a security issue?

**Answer:** The post may belong to another tenant, be published without proper permissions, expose personal information, or contain phishing links. Sanitization does not replace authorization, moderation, or publishing workflows.

## Conclusion

**Sanitizing rich text means controlling the HTML language that untrusted data is allowed to generate, matching the display context.** If only text is needed, use **textContent or default escaping**. If formatting is needed, prefer a schema-validated document model or a maintained HTML sanitizer with an explicit **tag, attribute, URL, and asset allowlist**; never write DIY regex sanitizers.

A secure pipeline also keeps **final HTML sinks** controlled, avoids post-sanitization mutations, governs Markdown/editor/paste sources, keeps DOM implementations updated, tests in real browsers, and locks down email/PDF renderers. **CSP, Trusted Types, authorization, quotas, and least privilege** are supplementary defensive layers, never reasons to trust raw HTML. The desired outcome is preserving useful rich-text content without granting content authors control over browsers, backends, or out-of-scope data.
